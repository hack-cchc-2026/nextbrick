# nextbrick-cad · «VIT en el lote»

¿Cabe esta casa en este terreno? El motor toma una **Vivienda Industrializada Tipo (VIT)** ya aprobada
por el Minvu, la pone en un lote y revisa dos cosas:

1. **Lo que pide la comuna**: el plan regulador (uso de suelo, antejardín, distancia a los vecinos,
   rasantes, ocupación, constructibilidad, altura, densidad) y, donde el plan no dice nada, la OGUC.
2. **Lo que dice la aprobación de la VIT**: para qué zonas térmicas, zonas sísmicas, suelos, regiones y
   pisos fue aprobada. Si el lote pide más, no es un «no cabe» sino un **complemento** (aislación,
   fundación, conexión sanitaria), con alternativas y costo.

Cada resultado es una frase en castellano **con su fuente**. Hay dos salidas: un **SVG** para quien no
usa CAD (planta con norte arriba y la calle abajo, cortes, lista de chequeos) y un **DXF** en capas para
quien sí lo usa. Un DXF editado en CAD se puede volver a verificar.

## Instalar y correr

Requiere Python 3.11 o más nuevo y [uv](https://docs.astral.sh/uv/).

```bash
cd cad
uv sync                      # instala el motor (y pytest, fastapi, httpx para los tests)
uv run nextbrick-cad listar  # VIT y lotes disponibles
```

Verificar una VIT en un lote (escribe `resultado.json`, `plano.svg` y `plano.dxf`):

```bash
uv run nextbrick-cad verificar --vit baumax-pequeno-condominio-3p --lote el-quisco-01 --salida salida/
uv run nextbrick-cad verificar --vit baumax-pequeno-condominio-3p --lote lo-barnechea-01 --salida salida/ --regimen ambos
```

Con `--regimen ambos` se escriben `plano-general.*` y `plano-art_6_2_9.*`, y una frase que compara los
dos regímenes. Para mover la casa a mano: `--x 6 --y 3 --rotacion 0` (metros del lote, grados
antihorarios). `--modo-distanciamiento conservador` exige la distancia de «con ventanas» en todos los
lados.

Otros comandos:

```bash
uv run nextbrick-cad comparar --vit baumax-pequeno-condominio-3p                 # tabla con semáforo y puntaje
uv run nextbrick-cad comparar --vit baumax-pequeno-condominio-3p --regimen ambos
uv run nextbrick-cad buscar-zonas --vit baumax-pequeno-condominio-3p --superficie 600 --ancho-calle 10
uv run nextbrick-cad verificar-dxf salida/plano.dxf --salida salida/revisado/   # DXF editado en CAD
```

Los datos se leen de `cad/data/` (o de la carpeta en la variable `NEXTBRICK_CAD_DATA`, o `--datos`).

## Usarlo desde Claude Code (MCP)

```bash
cd cad
claude mcp add nextbrick-cad -- uv run --directory "$(pwd)" nextbrick-cad-mcp
```

El servidor `nextbrick-cad` (stdio) ofrece estas herramientas, todas con respuesta JSON:

| Herramienta | Para qué |
|---|---|
| `listar_vit`, `cargar_vit` | VIT disponibles y la ficha completa de una |
| `listar_lotes`, `buscar_lote` | lotes; un lote por id, o la zona del plan regulador en un punto (lon, lat) |
| `emplazar` | dónde queda la casa y a qué distancia de cada deslinde |
| `verificar` | todos los chequeos, el veredicto y los complementos |
| `complementar` | fichas de complemento con alternativas y costo |
| `comparar_lotes` | la misma VIT en varios lotes, ordenados |
| `buscar_zonas` | ¿en qué zonas cabría la VIT en un lote de este tamaño? |
| `dibujar_svg`, `exportar_dxf` | escriben el plano y devuelven la ruta (`carpeta`, o `NEXTBRICK_CAD_SALIDA`, o `./nextbrick-cad-salida`) |
| `verificar_dxf` | vuelve a verificar un DXF editado |

Todas aceptan `regimen` (`general`, `art_6_2_9` o `ambos`; los planos, uno a la vez).

## API para la web

`nextbrick_cad.api.router` es un `APIRouter` de FastAPI sin prefijo; la web lo monta en `/api/cad`:

```python
from fastapi import FastAPI
from nextbrick_cad.api import router

app = FastAPI()
app.include_router(router, prefix="/api/cad")
```

Se instala con el extra `api` (`uv sync --extra api` o `pip install "nextbrick-cad[api]"`). No escribe
nada a disco.

| Método y ruta | Qué hace |
|---|---|
| `GET /vit` | VIT disponibles |
| `GET /lotes`, `GET /lotes/{id}` | lotes; un lote con su zona y su `historia` |
| `POST /verificar` | `{vit, lote, emplazamiento?, regimen?, modo_distanciamiento?, incluir_verdes?}` → el resultado del motor **y el SVG regenerado en `svg`**, en la misma respuesta (con `ambos`, uno en `general.svg` y otro en `art_6_2_9.svg`) |
| `POST /comparar` | `{vit, lotes?, regimen?, pesos?}` → filas ordenadas |
| `GET /zonas/buscar` | `?vit=&superficie_m2=` (o `frente_m` y `fondo_m`) `&ancho_calle_m=&comuna=&regimen=` |
| `GET /dxf` | `?vit=&lote=&regimen=` (y opcional `x`, `y`, `rotacion_grados`) → descarga del DXF |

`emplazamiento` es `{"x": metros, "y": metros, "rotacion_grados": grados}`: lleva el (0,0) de la huella
de la VIT al punto (x, y) del lote. El resultado trae el mismo par en `emplazamiento.origen` y
`emplazamiento.rotacion_grados`, así que la web puede arrastrar la casa y volver a pedir. Errores: id
desconocido → 404; pedido inválido → 422 (mensaje en castellano).

El SVG está hecho para incrustarse: el `<svg>` raíz lleva solo `viewBox` (sin ancho ni alto en
píxeles, escala con su contenedor), el lienzo es transparente (los paneles tienen borde pero no
relleno) y cada parte tiene `id`/`class`/`data-*` para tooltips (`#huella`, `#antejardin`,
`#distanciamiento`, `.nb-falla`, `.nb-por-confirmar`, `.nb-adosamiento`, `#chequeo-<id>` con
`data-estado`, y `data-veredicto`/`data-regimen` en la raíz). Los textos son oscuros: pensado para
fondo claro.

## Qué revisa

| Chequeo (`id`) | Qué mira | De dónde sale la regla |
|---|---|---|
| `uso_suelo` | si la zona permite vivienda | plan regulador |
| `subdivision_predial_minima` | tamaño mínimo del lote | plan regulador |
| `antejardin` | distancia de la casa a la reja de la calle | plan regulador |
| `distanciamientos` | distancia a cada vecino, fachada por fachada | el mayor entre el plan y la OGUC art. 2.6.3 |
| `rasante` | que la casa quede bajo la línea inclinada que nace en cada deslinde | plan regulador u OGUC art. 2.6.3 |
| `ocupacion_suelo` (COS), `constructibilidad` (CC), `altura_maxima`, `densidad` | lo de siempre | plan regulador; densidad bruta según OGUC art. 2.1.22 |
| `cobertura_regional`, `zona_termica`, `zona_sismica`, `suelo`, `pisos` | lo que permite la aprobación de la VIT | ficha de la VIT, tablas térmica (MINVU) y sísmica (NCh433) |
| `sanitario` | agua potable y alcantarillado de red | ficha del lote |

Estados de cada chequeo: `cumple`, `no_cumple`, `requiere_complemento`, `sin_dato` y `por_confirmar`.

**Veredicto**, en este orden: algún `no_cumple` → **no cabe**; algún `por_confirmar` → **cabe, sujeto a
confirmación**; algún `requiere_complemento` → **cabe con complementos**; algún `sin_dato` del plan
regulador → **faltan datos**; si no, **cabe**. Un dato que falta en la aprobación de la VIT no cambia el
veredicto (se informa).

Reglas de la OGUC que el motor aplica (de `data/normativa/oguc.json`):

- **Distanciamiento** según la altura de la casa: hasta 3,5 m → 3 m con ventanas / 1,4 m sin; hasta 7 m →
  3 m / 2,5 m; sobre 7 m → 4 m por cualquier lado. Se mira cada fachada contra el deslinde que tiene
  enfrente. Si el plan fija su propio distanciamiento, se exige el mayor de los dos.
- **Rasante**: 80° en las regiones 01, 02, 03 y 15; 70° en 04 a 09, 13 y 16; 60° en 10, 11, 12 y 14. Hacia
  la calle nace en el eje de la calle; hacia los vecinos, en el deslinde a nivel de suelo. Con 8,21 m de
  alto pide 1,45 / 2,99 / 4,74 m. Se informan las dos cosas, distanciamiento y rasante, y se exigen las dos.
- Cuando geoide no trae un valor propio del plan (rasante o distanciamiento nulos o «según OGUC»), se
  aplica la OGUC y la frase lo dice.
- **Densidad bruta**: habitantes = viviendas × 2,8; superficie = lote + frente × mín(ancho de calle / 2,
  30 m). El detalle muestra la neta y la bruta.

### Dos regímenes

- **`general`**: plan regulador + OGUC.
- **`art_6_2_9`** (densificación predial, para viviendas de programas del Estado): antejardín mín(plan,
  2 m); distanciamiento 2,5 m con ventanas y 1,4 m sin ventanas, solo hacia los vecinos; se puede adosar
  una fachada ciega si la casa no pasa la altura de su número de pisos (3,5 / 6 / 9 m para 1 / 2 / 3
  pisos) y el muro no pasa el 60 % del deslinde; hasta 3 pisos en vez de la altura del plan; no rigen COS,
  CC, densidad ni subdivisión predial mínima del plan. Sus condiciones van en `condiciones_regimen`: las
  que el motor puede medir (uso residencial, predio ≥ 100 m², viviendas según superficie, patio ≥ 36 m²)
  y las que no (beneficiarios, financiamiento, predio elegible) quedan `por_confirmar`.
- **`ambos`**: los dos, lado a lado, con una frase que los compara.

En el régimen general, el adosamiento sigue la OGUC art. 2.6.2 (40 % del deslinde, 3,5 m de alto): una
casa de 8,21 m nunca se adosa.

## DXF: convención de capas

R2010, en metros (`$INSUNITS = 6`). La planta va con norte arriba y los cortes al lado.

| Capa | Color ACI | Contenido |
|---|---|---|
| `NB-LOTE` | 7 (blanco/negro) | una polilínea cerrada: el lote |
| `NB-ANTEJARDIN` | 30 (naranjo) | franja de antejardín, rayada |
| `NB-DISTANCIAMIENTO` | 3 (verde) | franja de distancia a los vecinos, área edificable, muros adosados |
| `NB-RASANTE` | 6 (magenta) | cortes: rasantes, altura máxima y volumen de la casa |
| `NB-HUELLA` | 5 (azul) | una polilínea cerrada: la casa |
| `NB-FALLA` | 1 (rojo) | lo que no cumple, rayado |
| `NB-COTA` | 4 (cian) | cotas reales (DIMENSION) de lados y retiros |
| `NB-NOTA` | 8 (gris) | calle, norte, escala, rótulos y el bloque de notas (MTEXT) |

Para volver a verificar: mover la polilínea de `NB-HUELLA` en CAD y pasar el archivo a
`verificar-dxf`. La VIT, el lote y el régimen van en variables del encabezado (`NB_VIT`, `NB_LOTE`,
`NB_FRENTE_ARISTA`, `NB_REGIMEN`, `NB_ANCHO_CALLE`).

## Comparar lotes: el puntaje

    puntaje = 100 × Σ (peso × indicador) / Σ peso

El **semáforo manda**: primero verde (cabe), luego amarillo (con complementos), azul (sujeto a
confirmación), gris (faltan datos) y rojo (no cabe); el puntaje ordena dentro de cada color. Los pesos
vienen del mandante (archivo de traspaso; suman 100) o son 20 cada uno. Cada indicador va de 0 a 1 y se
calcula solo con datos del lote:

| Pilar | Indicador |
|---|---|
| productividad | 1 − (fichas de complemento obligatorias) / 3 |
| cadena de valor | 1 sin complementos; 1 − costo / mayor costo de la comparación; 0,5 si no hay precio |
| seguridad | 1 si la fundación tipo sirve para el suelo y la zona sísmica; si no, 0,5 |
| trabajadores | 1 − mín(pendiente, 30 %) / 30 % |
| medio ambiente | promedio de: la envolvente aprobada sirve para la zona térmica (1 o 0,5) y hay red sanitaria (1 o 0,5) |

Con `--regimen ambos`, cada lote toma el mejor de los dos regímenes.

## Complementos y costos

El catálogo es `data/complementos/alternativas.json`. Cada alternativa dice cuándo aplica (`aplica_si`,
todas las condiciones a la vez). Si falta el dato del lote o la condición es nueva, la alternativa
**se muestra con la nota «falta dato»**: nunca se descarta ni se da por cumplida en silencio. Las
alternativas «más verdes» que sirven para cualquier lote aparecen solo dentro de una ficha ya gatillada
(o en todos los lotes con `incluir_verdes`). Una alternativa sin fuente no se muestra y queda en
`descartadas` con el motivo.

**Precios**: solo del archivo de traspaso de los pasos 01–06 (`data/handoff/`). Si la historia de precios
es insuficiente, el costo queda nulo y dice «historia de precios insuficiente». Sin archivo de traspaso,
todos los costos son nulos.

## Datos

Todo se lee por un solo módulo, `nextbrick_cad.datos`, con nombres de campo explícitos: un archivo con
una forma desconocida da un error claro (`ErrorDatos`), no una suposición. Un archivo que falta deja un
aviso y sus chequeos quedan sin dato. El contrato está en `ESQUEMAS.md`.

## Límites (lo que el motor no hace, o simplifica)

- **La casa es una caja**: se usa la altura total (8,21 m) en todo el contorno, para la rasante y el
  distanciamiento. No se modela el techo, así que la rasante puede salir más exigente de lo real.
- **Un solo frente por lote**: los lotes esquina se tratan con una sola calle. El terreno se supone plano
  (la pendiente solo entra al puntaje).
- **Posición automática**: prueba la casa girada 0°, 90°, 270° y 180° respecto del frente, lo más cerca
  posible de la calle y centrada. No prueba otros ángulos.
- **Rasante del plan**: si la zona fija su propio ángulo, se usa tal cual (no se compara con la OGUC). Las
  excepciones regionales de rasante no se modelan: se usa la tabla por región.
- **Art. 6.2.9**: el artículo no menciona las rasantes, así que se calculan pero quedan **por confirmar
  con la DOM**. Tampoco nombra la subdivisión predial mínima; la dejamos fuera (nuestra lectura: el
  artículo excluye las normas del plan que no nombra). Sobre 200 m² el artículo no da la tabla de
  viviendas por superficie: queda por confirmar. El **patio** se mide como lote − casa − antejardín, sin
  contar las franjas de menos de 1,4 m de ancho (apertura morfológica); también se informa la cifra que
  incluye el antejardín.
- **Ventanas**: la VIT no informa su superficie de ventanas por orientación. Las alternativas que dependen
  de eso quedan «falta dato», y la superficie de fachada se calcula como perímetro × altura (sin restar
  ventanas).
- **Cantidades de obra**: excavación, pilotes, hormigón, acero, drenes y cámaras las define el proyecto de
  ingeniería; esas partidas quedan sin costo, con nota.
- **Zona térmica** por comuna; si la comuna depende de la altitud y el lote no la informa
  (`altitud_m`), queda sin dato. Zona sísmica nula en la tabla → sin dato.
- **Datos de geoide**: los parámetros del plan vienen de geoide.minvu.cl, con correcciones anotadas
  donde se cotejaron con la ordenanza. En El Quisco el campo DIST de geoide es la distancia de
  adosamiento a la línea oficial, no el distanciamiento a los vecinos; por eso ahí se aplica la OGUC.
- **Lotes, suelos y factibilidad sanitaria de ejemplo son ficticios** (lo dicen sus fichas y cada frase).
- El veredicto es una ayuda para decidir, no un permiso: la Dirección de Obras Municipales tiene la última
  palabra.

## Tests

```bash
uv run pytest
```

Casos calculables a mano en `tests/fixtures/` (los genera `tests/fixtures/generar_fixtures.py`, con las
cuentas en su encabezado), un caso que falla por cada chequeo, casos sin dato y por confirmar, ida y
vuelta del DXF, SVG válido (con norte arriba y la calle abajo), API, CLI y MCP, y pruebas sobre los
datos reales de `cad/data/`.
