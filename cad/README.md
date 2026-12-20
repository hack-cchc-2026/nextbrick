# nextbrick-cad · «VIT en el lote»

¿Cabe esta casa en este terreno? El motor toma una **Vivienda Industrializada Tipo (VIT)** ya aprobada
por el Minvu, la pone en un lote y revisa dos cosas:

1. **Lo que pide la comuna**: el plan regulador (uso de suelo, antejardín, distancia a los vecinos,
   rasantes, ocupación, constructibilidad, altura, densidad) y, donde el plan no dice nada, la OGUC.
2. **Lo que dice la aprobación de la VIT**: para qué zonas térmicas, zonas sísmicas, suelos, regiones y
   pisos fue aprobada. Si el lote pide más, no es un «no cabe» sino un **complemento** (aislación,
   fundación, conexión sanitaria), con alternativas y costo.

Cada resultado es una frase en castellano **con su fuente**. Hay tres salidas: un **SVG** para quien no
usa CAD (planta con norte arriba y la calle abajo, cortes, lista de chequeos), una **vista 3D** (SVG
isométrico con el volumen permitido y las rasantes) y un **DXF** en capas para quien sí usa CAD. Un DXF
editado en CAD se puede volver a verificar. Una **galería** HTML muestra todas las VIT en todos los lotes.

## Cómo probar en 5 minutos

```bash
cd cad
uv sync                                   # 1. instalar (Python ≥ 3.11)
uv run nextbrick-cad demo                 # 2. galería: abre demo/salida/index.html en el navegador
uv run nextbrick-cad recorrido            #    recorrido guiado: abre demo/salida/recorrido.html
uv run nextbrick-cad match                #    ¿en qué lote cabe esta casa?: abre demo/salida/match.html
uv run nextbrick-cad verificar --vit baumax-pequeno-condominio-3p --lote puerto-varas-01 \
    --regimen ambos --salida salida/      # 3. un caso: resultado.json, planos SVG (planta y 3D) y DXF
uv run nextbrick-cad sugerir --vit baumax-pequeno-condominio-3p --lote el-quisco-01 --regimen ambos
uv run nextbrick-cad casos                # 4. el motor contra 34 casos calculados a mano (sale con 1 si difiere)
uv run pytest -q                          # 5. todos los tests
```

En la galería, cada casilla es una VIT en un lote, con dos semáforos (norma general y art. 6.2.9). Un
clic abre la planta, la vista 3D, cada chequeo con su frase y su fuente, los complementos con su costo y
los DXF para abrir en AutoCAD. Las marcas «dimensiones inferidas» y «altura no publicada» avisan de VIT con
datos incompletos; «lote real (OpenStreetMap)», «polígono de proyecto Minvu (geoide)» y «lote ficticio» dicen de
dónde salió cada lote.

**Qué lotes hay (26):** 8 **ficticios** (casos de enseñanza, rotulados así), 4 **sitios mapeados en
OpenStreetMap** y 14 **polígonos de proyectos Minvu** de geoide.minvu.cl (`data/lotes/lotes-reales.json`), cada
uno con su fuente, cotejado contra geoide el 19-12-2026 y con lo que pasó de verdad (permiso, recepción o
aprobación). Estos 14 son **sitios de conjuntos completos, no lotes individuales**: el motor prueba una sola
vivienda en todo el sitio y lo dice en cada veredicto. En todos, el suelo y la factibilidad sanitaria son de
ejemplo. `data/casos/casos-documentados.json` compara los resultados reales con lo que dice el motor, sin decir
que lo «reproduce» cuando la regla que decidió el caso es otra (detalle en
`datawarehouse/notes/2026-12-19-predios-minvu-y-casos-documentados.md`).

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
uv run nextbrick-cad sugerir --vit promet-1-piso --lote puerto-varas-01 -n 5    # dónde ponerla, ordenado
uv run nextbrick-cad casos --caso pv01-baumax3p-ambos                           # un caso, con su cálculo
uv run nextbrick-cad demo --salida /tmp/galeria                                 # galería HTML + DXF
uv run nextbrick-cad ejemplos                     # respuestas reales de cada endpoint en cad/ejemplos/
```

`verificar` también escribe `plano-iso.svg` (vista 3D). Los planos llevan de fondo el **entorno real** del lote
(ver «Entorno de OpenStreetMap» más abajo); `--contexto false` los dibuja sin él. La posición manual acepta cualquier ángulo
(`--rotacion 30`); la automática prueba 0°, 90°, 180° y 270° respecto del frente.

Los datos se leen de `cad/data/` (o de la carpeta en la variable `NEXTBRICK_CAD_DATA`, o `--datos`).

## Recorrido guiado (para presentar)

`uv run nextbrick-cad recorrido` escribe `demo/salida/recorrido.html`: **una sola página**, sin internet ni
servidor (se abre con doble clic), que cuenta en 12 pasos qué hace el motor. Cada cifra sale del motor al
generarla (van en un JSON dentro de la página); nada está escrito a mano.

| Tecla | Hace |
|---|---|
| → · espacio · Enter · «Siguiente» | avanza (algunos pasos tienen varias fases) |
| ← · «Anterior» | retrocede |
| R · Inicio | vuelve al comienzo; Fin va al último paso |
| `?paso=6` (`&fase=2`) en la dirección | abre directo en ese paso |

Los pasos: la casa (VIT) → el lote → las reglas una por una → la rasante en 3D → la casa baja a su lugar →
**¿y si la corro 4 m?** (centrada cabe; corrida hacia un vecino no cabe, con la cota en rojo y la rasante
cortando la casa en 3D; el motor prueba posiciones y vuelve a la mejor, como `NBMEJOR`) → un sitio mapeado en
OpenStreetMap con la norma general y con el **art. 6.2.9** → otra vivienda en otro sitio mapeado → complementos
→ **¿dónde más cabe esta casa?** (los 12 lotes de la cartera, de mejor a peor; los 14 sitios de proyectos Minvu
no se comparan ahí, se ven en la página de match) → cierre con el DXF y los comandos de AutoCAD.
El Quisco es un **caso de enseñanza** (lote ficticio, rotulado así, en una ubicación ilustrativa); Puerto Varas
y Nueva Imperial son sitios mapeados en OpenStreetMap. Respeta «reducir movimiento» del sistema y se lee bien
de 1280×720 a 1920×1080. También se sirve en `GET /api/cad/recorrido`.

**Botón «Abrir en AutoCAD» (opcional).** Si el puente local de AutoCAD está corriendo en
`http://127.0.0.1:8765`, la página muestra arriba su estado y, en cada paso con un lote (y en cada tarjeta de
«¿dónde más cabe?»), un botón que pide a AutoCAD dibujar esa VIT en ese lote con ese régimen. Si el puente no
está, la página funciona igual y solo dice «AutoCAD: puente apagado». Contrato que usa el cliente (todo en el
objeto `Puente` de `activos_recorrido/recorrido.js`, para ajustarlo en un solo lugar):

- `GET /autocad/estado` → `{ok, puente, autocad_cargado, ultimo: {vit, lote, regimen, veredicto, veredicto_txt, hora} | null, modo}`
- `POST /autocad/dibujar` con `{vit, lote, regimen}` → `{ok, pendiente_id, modo, instruccion}`
- `GET /autocad/pendiente/{id}` → `{estado: "pendiente" | "dibujado" | "error", …}` (se consulta cada 0,8 s, hasta 2 min)

El puente debe responder CORS (`Access-Control-Allow-Origin`, y `Access-Control-Allow-Headers: Content-Type`
para el `OPTIONS` del POST; si la página se sirve por https, también `Access-Control-Allow-Private-Network: true`).
Para probar con otro puerto: `recorrido.html?puente=http://127.0.0.1:8799` (solo acepta 127.0.0.1 o localhost).

## Match casa ↔ lote: «¿en qué lote cabe esta casa?»

`uv run nextbrick-cad match` escribe `demo/salida/match.html` (≈ 1,6 MB, sin internet ni servidor) y los DXF en
`demo/salida/dxf/`; también se sirve en `GET /api/cad/match`. La galería y el último paso del recorrido la
enlazan. Tres columnas:

- **La casa**: «Pequeño Condominio 3 pisos» (Baumax) viene elegida y destacada, con sus cifras (pisos, altura,
  viviendas, superficie, huella, sistema) y la fuente de su aprobación; se puede cambiar a cualquiera de las 5 VIT.
- **Los lotes**: primero los 14 polígonos de proyectos Minvu (geoide), después los 4 sitios mapeados en
  OpenStreetMap y al final los lotes ficticios; cada fila con su origen, comuna, zona, superficie y un semáforo
  por régimen (norma general y art. 6.2.9). Filtros: comuna, «solo reales» y buscar.
- **El lote elegido**: el veredicto grande en los dos regímenes; lo que falla o falta confirmar, una línea por
  chequeo (cifra contra límite, con su fuente; «sin dato» cuando falta); «N chequeos cumplen» desplegable; los
  complementos con su costo y la etiqueta de precios (de ejemplo o reales, según `fuente_precios`); lo que el
  motor no revisa; planta y 3D con el entorno de OSM; descarga del DXF.

**Mover la casa** (con la API): flechas izquierda, derecha, fondo y calle (paso de 0,5 a 5 m), girar 15°,
«★ mejor posición» (`POST /emplazar/sugerir`) y «motor» (volver a donde la ubica el motor). Cada clic vuelve a
preguntarle al motor (`POST /verificar` con la posición) y la casa se anima a su nuevo lugar. Abierta como
archivo, la página muestra lo que el motor calculó al generarla y deja las flechas apagadas con una nota.

Enlaces directos: `?vit=…&lote=…&regimen=general|art_6_2_9`; con `&licitacion=…&preset=…` la página los pasa a
la API (precios y región de la licitación) y muestra la línea de la licitación arriba.

**AutoCAD.** Arriba, el estado del puente local (`http://127.0.0.1:8765`, en una sola constante: `PUENTE` de
`match.py`; `?puente=http://127.0.0.1:PUERTO` para probar, solo 127.0.0.1 o localhost). «Abrir en AutoCAD»:

- si AutoCAD está cargado y escuchando (NBESCUCHA), `POST /autocad/dibujar` y espera el pedido
  (`GET /autocad/pendiente/{id}`), mostrando la instrucción del puente;
- si no, abre en otra pestaña el enlace `GET /autocad/abrir?vit=…&lote=…&regimen=…[&posicion=x,y,giro]
  [&licitacion=…&preset=…][&volver=<esta página>]`, que abre AutoCAD si está cerrado o deja el pedido;
- si el puente es antiguo (sin `/autocad/abrir`: 404), usa el `POST` sin decir nada.

Debajo del botón va el enlace en texto, con «Copiar enlace» (sirve para un correo o una presentación). «AutoCAD
muestra ahora: …» dice qué dibujó AutoCAD por última vez, con «Traer lo que está en AutoCAD». Si AutoCAD muestra
la misma casa en el mismo lote, las flechas también la mueven allá (`POST /autocad/mover` con `{direccion,
metros}` o `{mejor: true}`); un puente sin esa ruta (404) simplemente no lo ofrece. Con el puente apagado, todo lo
demás funciona y arriba dice «AutoCAD: puente apagado».

## Entorno de OpenStreetMap bajo cada dibujo

La planta y la vista 3D muestran, de fondo y en tonos suaves, las calles con su nombre, los edificios vecinos,
el agua y las áreas verdes que hay alrededor del lote, sacados de OpenStreetMap como vectores (no como
imagen): la demo funciona sin internet y el dibujo sigue pareciendo un plano. En la vista 3D los vecinos son
cajas grises bajas (la altura de OSM, o 1 piso si OSM no la trae, y la leyenda lo dice). Es **solo una
referencia visual**: ningún chequeo lo usa y el veredicto es idéntico con o sin entorno.

- **Sitios mapeados en OpenStreetMap**: el entorno es el de su lugar exacto (el origen del polígono se recuperó ajustando la
  vía OSM, con error bajo 1 cm).
- **Polígonos de proyectos Minvu**: el entorno es el de su lugar exacto (el origen viene con el polígono). Las
  edificaciones del conjunto ya construido no se dibujan: el motor supone el sitio libre.
- **Lotes ficticios**: no existen, así que se dibujan en una **ubicación ilustrativa**: un lugar real dentro de
  su zona del plan regulador, con el frente sobre una calle real y sin edificios encima. Todo dibujo con
  entorno de un lote así dice **«ubicación ilustrativa: lote ficticio»**, y la flecha del norte gira con él.
- Todo dibujo con entorno lleva «© colaboradores de OpenStreetMap (ODbL)».
- `lo-barnechea-03` no tiene entorno: su zona no toca ninguna calle mapeada en OSM.

Se apaga con `contexto=false`: `--contexto false` en la CLI, `"contexto": false` en `POST /verificar`,
`&contexto=false` en `GET /svg` y `contexto: false` en la herramienta MCP `dibujar_svg`. Los datos están en
`data/contexto/` (forma en `ESQUEMAS.md`); para volver a bajarlos (una consulta a Overpass por lote, con
caché): `uv run python scripts/descargar_contexto.py`. Para el DXF, `Datos.contexto_de(lote_id)` entrega las
mismas geometrías en metros del lote.

## Usarlo desde Claude Code (MCP)

```bash
cd cad
claude mcp add nextbrick-cad -- uv run --directory "$(pwd)" nextbrick-cad-mcp
```

O copia `cad/.mcp.json.ejemplo` como `.mcp.json` en la raíz del proyecto (cambia la ruta). El servidor
`nextbrick-cad` (stdio) ofrece estas herramientas, todas con respuesta JSON:

| Herramienta | Para qué |
|---|---|
| `listar_vit`, `cargar_vit` | VIT disponibles y la ficha completa de una |
| `listar_lotes`, `buscar_lote` | lotes; un lote por id, o la zona del plan regulador en un punto (lon, lat) |
| `emplazar` | dónde queda la casa y a qué distancia de cada deslinde |
| `verificar` | todos los chequeos, el veredicto y los complementos |
| `complementar` | fichas de complemento con alternativas y costo |
| `comparar_lotes` | la misma VIT en varios lotes, ordenados |
| `buscar_zonas` | ¿en qué zonas cabría la VIT en un lote de este tamaño? |
| `sugerir_emplazamientos` | hasta n posiciones distintas donde la VIT cabe, verificadas y ordenadas |
| `dibujar_svg` (`vista`: `planta` o `isometrica`), `exportar_dxf` | escriben el plano y devuelven la ruta (`carpeta`, o `NEXTBRICK_CAD_SALIDA`, o `./nextbrick-cad-salida`) |
| `verificar_dxf` | vuelve a verificar un DXF editado |
| `generar_demo` | escribe la galería HTML (todas las VIT × lotes) y devuelve la ruta de `index.html` |
| `correr_casos` | el motor contra los casos calculados a mano, caso por caso |
| `inicio_licitacion` | cómo abre Cady para una licitación del estudio (ver «Partir de lo adjudicado») |

Todas aceptan `regimen` (`general`, `art_6_2_9` o `ambos`; los planos, uno a la vez). `verificar`,
`complementar`, `comparar_lotes`, `sugerir_emplazamientos`, `dibujar_svg` y `exportar_dxf` aceptan además
`licitacion` y `preset`.

Preguntas que se le pueden hacer a Claude con el servidor conectado:

1. «¿Cabe el Pequeño Condominio 3 pisos de Baumax en el lote puerto-varas-01? Compara la norma general con la densificación predial.»
2. «¿Qué le falta al lote nueva-imperial-01 para que la VIT de Promet se pueda construir, y cuánto cuesta?»
3. «Sugiere tres posiciones para la VIT urbana de Tecnopanel en el-quisco-01 y dibuja la mejor en 3D.»
4. «Ordena todos los lotes para el Pequeño Condominio según los pesos del mandante y dime por qué falla el último.»
5. «¿En qué zonas de los planes cargados cabría el Edificio 5 pisos en un terreno de 800 m² con calle de 12 m?»
6. «Corre los casos calculados a mano y explícame cualquier diferencia con el motor.»
7. «Parte de la licitación lota-807-respaldo: ¿qué lote me propones y con qué precios?»

## 3D y materiales: del juego de planos al edificio

Además de la VIT en su lote, el motor levanta un **edificio completo a 3D desde sus planos DXF**, le pone
**material a cada pieza**, lo cubica y lo contrasta con su presupuesto.

Los datos son los dos proyectos del paquete «Documentación tipo» que entregó la organización de la Hack 2026 CChC,
en `data/proyectos/`: **Edificio Mirador Los Aromos** (14 pisos y 2 subterráneos, Ñuñoa) y **Condominio Parque
Los Boldos** (3 pisos, San Pedro de la Paz). Son **ficticios** (lo dice su LEEME): nombres, direcciones,
empresas y cifras. Cada uno trae sus planos DXF por capas y su presupuesto con cubicaciones.

```bash
uv run python -c "from nextbrick_cad import servidor as s; print(s.dibujar_3d('parque-los-boldos')['ruta'])"
# abre ese HTML en el navegador; con la API corriendo: /api/cad/proyectos/parque-los-boldos/3d
```

**Qué hace**

1. **Lee los planos por capa** (`planos.py`): muros de hormigón (`A-MURO-HA`, `E-MURO`), recintos (`A-TABIQUE`),
   ventanas, puertas, shafts y escalera, agua fría y caliente, alcantarillado, artefactos, centros de luz,
   enchufes, tableros y el subterráneo. Las alturas salen del corte («PISO 2   NPT +2,50») y los espesores,
   de los rótulos del plano de estructura («L-1 e=14 cm», «M-1 e=15»).
2. **Lo levanta a 3D** (`modelo3d.py`): cada muro se parte en sus vanos (paño, antepecho, dintel, vidrio), los
   tabiques son los bordes de los recintos que no caen sobre hormigón, cada recinto lleva su piso (porcelanato
   en baños y cocinas, fotolaminado en el resto), y las redes van con su trazado. La planta tipo se guarda una
   vez y se repite en el NPT de cada nivel; la torre de Los Aromos va sobre su subterráneo.
3. **Cubica por material**: m³ de hormigón en muros y losas, m² de radier, tabique, ventana y pisos, metros de
   cada red, artefactos, centros de luz y enchufes, en total y nivel por nivel.
4. **Contrasta con el presupuesto**, de dos maneras:
   - *Parámetro por parámetro.* La hoja «Parámetros» del presupuesto dice de qué plano sale cada medida. El motor
     las vuelve a medir: en Los Boldos confirma 17 de 19 y en Los Aromos, 19 de 21 (largo, ancho, superficie,
     pisos, alturas, espesores, fachada, zonas húmedas y secas, perímetro de baños, baños, dormitorios…).
     No confirma dos: los **muros interiores de hormigón** (el presupuesto usa 62 m por piso y el plano dibuja
     36 m en Los Boldos; 140 contra 124 en Los Aromos) y los **tabiques** (122 contra 119,05; 208 contra 201,47).
   - *Partida por partida.* Recalcula el criterio de cubicación del propio presupuesto
     (`m_int*e_int*h_piso*pisos*f_vanos`) con las medidas del plano: en Los Boldos el costo directo baja
     502,1 UF (2,83 %) y en Los Aromos, 1.938,6 UF (0,99 %). El motor lo señala; decide la persona.
5. **Lo muestra**: una página 3D (`visor3d.py`) con un color por material, capas que se prenden y apagan,
   corte piso a piso, pisos separados, **Vista 2D / Vista 3D** y la comparación al lado; y un **DXF para
   AutoCAD** (`dxf3d.py`) con la planta en sus capas de origen y el edificio en capas `NB3D-*`, una por
   material, que se alterna con los comandos `NB2DMODE` y `NB3DMODE` (y `NBRAYOSX` para ver las instalaciones a través de los muros).

**Terreno y barrio.** El modelo trae `entorno`: el terreno y, si está descargado (`contexto.json` en la carpeta
del proyecto), su entorno de OpenStreetMap en las mismas coordenadas: calles con nombre y ancho, edificios vecinos
con su altura, áreas verdes y agua. La página lo dibuja bajo el edificio (casilla «Terreno y barrio») y el DXF lo
trae en capas `NBCTX-…`. Dos supuestos que se declaran: el terreno es el rectángulo que tiene la superficie y el
perímetro del presupuesto (`a_terreno`, `p_terreno`; el paquete no trae su plano), y la ubicación es
**ilustrativa**, porque los proyectos son ficticios: el terreno se pone con su frente sobre una calle real de la
comuna, sin cruzar otras calles y con la menor superficie de edificios encima. Se descarga con
`uv run python scripts/descargar_contexto_proyecto.py` (una consulta a Overpass por proyecto, con caché); la demo
no necesita red. Datos © colaboradores de OpenStreetMap (ODbL).

**Lo que el plano no trae y se supone para dibujar** (el modelo lo declara en `supuestos` y la página lo
muestra): el alto de las ventanas (antepecho a 0,50 m y dintel a 2,10 m; no hay elevaciones), el alto de las
puertas (2,10 m), el espesor de los tabiques (0,09 m, del análisis de precio «TB»), la altura a la que corren
las instalaciones, y las verticales de los shafts y la escalera, que se dibujan pero no se cubican.

**Límites.** Lee este juego de planos, con estas capas y muros rectos en ángulo recto; otro estándar de capas
pide ajustar `planos.py`. La planta bruta se toma como el rectángulo que envuelve los ejes. Las cantidades de
materiales del modelo (muros entre losas, vanos descontados uno a uno) no tienen por qué coincidir con las del
presupuesto, que cubica con altura de piso y un factor de vanos: la comparación limpia es la de partidas.
No hay exportación a IFC ni a Revit.

Para cargar otro paquete: `uv run --with openpyxl python scripts/importar_proyecto.py <carpeta descomprimida>`.

## Cady: el detalle constructivo y sus alternativas

Cady toma **el detalle que el proyecto ya trae** y propone alternativas **más económicas o más ecológicas**. No
decide: muestra cada una con lo que gana, lo que cuesta, lo que arrastra hacia el resto del proyecto y su fuente,
y elige quien firma. La regla es una sola: **sin fuente pública verificada, no se muestra**.

Trabaja sobre los dos proyectos del paquete «Documentación tipo» de la Hack (los dos **ficticios**): Edificio
Mirador Los Aromos (Ñuñoa, zona térmica D) y Condominio Parque Los Boldos (San Pedro de la Paz, zona térmica E).
Los dos especifican lo mismo: muro de hormigón con EPS 40 mm y yeso-cartón por dentro, termopanel 4-12-4 en PVC
y hormigón H30. Son cuatro detalles:

| | Detalle | Lo que trae | Alternativas que se muestran |
|---|---|---|---|
| D1 | Muro perimetral y canto de losa | EPS 40 mm por dentro; la losa corta la aislación en cada piso | A · aislación continua por el exterior (EIFS, 60 mm). B · más espesor por dentro (55 mm en zona D, 60 mm en E) |
| D2 | Hormigón de la estructura | H30 sin exigencia de cemento | A · cemento con menos clínker en losas y muros. B · solo en fundaciones y radier |
| D3 | Ventanas | PVC con termopanel 4-12-4 | A · vidrio de baja emisividad |
| D4 | Cubierta | Losa con membrana; la ficha no rotula aislación | A · aislación sobre la losa (95 mm en zona D, 110 mm en E) |

Lo que el motor calcula (`detalles.py`, con los datos de `data/detalles/catalogo.json`):

- **Transmitancia del muro**, capa por capa (R = e/λ más las resistencias superficiales, método de NCh853), con
  los λ del Listado Oficial del MINVU. Da el U del muro, el de la franja del canto de losa y su promedio por
  área. En Los Aromos el muro actual da 0,79 W/m²K (la ficha oficial para ese muro da 0,77) y con 60 mm por
  fuera, 0,57, igual que la ficha oficial.
- **Si cumple la reglamentación térmica** (DS 15, art. 4.1.10 de la OGUC, para permisos ingresados desde el
  28-11-2025): el muro de Los Aromos cumple justo (0,79 contra 0,80 en zona D) y el de **Los Boldos no cumple**
  (0,81 contra 0,60 en zona E); las dos alternativas lo hacen cumplir. La cubierta se compara por el R100 del
  aislante (263 en zona D, 303 en E).
- **Carbono del cemento** por m³ de hormigón (206 kg CO₂/m³, cálculo propio con dos cifras de las hojas de ruta
  del sector) y lo que baja con menos clínker (10 %).
- **La mejor de cada detalle**: la más ecológica (la que más mejora) y la más económica (la de menor costo).

Lo que **no** se afirma, porque no se encontró fuente pública: el λ del yeso-cartón (se dibuja y no suma, así el
resultado queda del lado seguro), el U de la cubierta completa, el U de la ventana con su marco (los valores son
del vidrio solo), precios por m² para un edificio en altura (el costo va como «criterio del equipo, no un precio»,
con un precio de referencia para viviendas al lado), la resistencia al fuego de una fachada liviana (por eso esa
alternativa aparece como descartada) y si San Pedro de la Paz está en un plan de descontaminación (si lo está,
rigen las exigencias del plan). El promedio con el canto de losa es por área: una simplificación, no un cálculo de
puente térmico lineal. Las referencias de carbono y de puente térmico que no son chilenas se rotulan así.

Dónde se ve:

- **Página** `GET /api/cad/detalles?proyecto=<id>` (`pagina_detalles.py`): cada detalle con su corte dibujado, las
  cifras, las fuentes con su enlace, la óptima marcada (más ecológica o más económica) y «Elegir esta», que
  lista qué cambia aguas abajo (queda en el navegador). El botón **«Abrir en AutoCAD»** le pide al puente local
  que abra el proyecto **en planta (2D)**.
- **JSON** `GET /api/cad/proyectos/<id>/detalles` y la herramienta MCP `detalles_del_proyecto`.
- **AutoCAD**: el DXF del proyecto trae, a la derecha de la planta, la **hoja de detalles** (capas `NBDET-*`) y,
  apagadas, las **mejoras óptimas** sobre el dibujo (capas `NBOPT-ECO-*` y `NBOPT-UF-*`). Comandos de
  `nextbrick.lsp`: `NB3DMODE` pasa al edificio en 3D, `NBAESTHETIC` pone la versión visual, `NBOPTIMAL` muestra
  las mejores mejoras de material (ecológica, económica o apagar) y `NB2DMODE` vuelve a la planta. Detalle en
  [autocad/LEEME.md](autocad/LEEME.md).

## AutoCAD (Mac)

El motor también dibuja en el AutoCAD abierto: `uv run python autocad/puente.py` y, en AutoCAD,
`APPLOAD` → `autocad/nextbrick.lsp`. Para presentar, `NBDEMO` recorre la demo con Enter. La galería
(`uv run nextbrick-cad demo`) y la app web tienen un botón «Abrir en AutoCAD» que habla con el puente en
`http://127.0.0.1:8765`. Todo está en [autocad/LEEME.md](autocad/LEEME.md).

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
| `GET /inicio` | `?licitacion=&preset=` (y opcional `vit`, `regimen`) → cómo abre Cady para esa licitación: ver «Partir de lo adjudicado» |
| `GET /vit` | VIT disponibles |
| `GET /lotes`, `GET /lotes/{id}` | lotes; un lote con su zona y su `historia` |
| `POST /verificar` | `{vit, lote, emplazamiento?, regimen?, modo_distanciamiento?, incluir_verdes?, isometrico?, contexto?}` → el resultado del motor **y los SVG regenerados en `svg` (planta) y `svg_isometrico` (3D)**, en la misma respuesta (con `ambos`, dentro de `general` y `art_6_2_9`) |
| `POST /emplazar/sugerir` | `{vit, lote, regimen?, n?}` → hasta `n` (1–20) posiciones donde cabe, ordenadas, cada una con su `emplazamiento` listo para `POST /verificar` |
| `POST /comparar` | `{vit, lotes?, regimen?, pesos?}` → filas ordenadas (con `titular` y `tambien`) |
| `GET /zonas/buscar` | `?vit=&superficie_m2=` (o `frente_m` y `fondo_m`) `&ancho_calle_m=&comuna=&regimen=` |
| `GET /svg` | `?vit=&lote=&regimen=&vista=planta\|isometrica` (y opcional `x`, `y`, `rotacion_grados`, `contexto=false`) → el SVG solo, `image/svg+xml`, para un `<img>` |
| `GET /dxf` | `?vit=&lote=&regimen=` (y opcional `x`, `y`, `rotacion_grados`) → descarga del DXF |
| `GET /casos` | el motor contra los casos calculados a mano (404 si no hay archivo de casos) |
| `GET /demo` | la galería HTML; pide el detalle de cada casilla a esta misma API |
| `GET /recorrido` | el recorrido guiado (HTML autocontenido); su enlace a la galería apunta a `GET /demo` de esta API |
| `GET /match` | «¿en qué lote cabe esta casa?» (HTML autocontenido); mueve la casa con `POST /verificar` y `/emplazar/sugerir` de esta API; acepta `?vit=&lote=&regimen=&licitacion=&preset=` |
| `GET /vista-demo` | `?regimen=general\|art_6_2_9&solo_reales=&con_complementos=` → solo los cruces vivienda–lote con todos sus datos: dicen «cabe», «cabe con complementos» o «no cabe». Por vivienda: `lotes` (con `veredicto`, `cabe`, `titular`, `origen`), `caben`, `no_caben`; y `excluidos` con el motivo de cada cruce que quedó fuera. Es un filtro sobre `/comparar`: no cambia ningún veredicto. La página `GET /match?demo=1` muestra solo esos cruces |

`POST /verificar`, `/emplazar/sugerir`, `/comparar` y `GET /svg`, `/dxf` aceptan además `licitacion` y
`preset` (en el cuerpo o como parámetro): ver «Partir de lo adjudicado».

`cad/ejemplos/` tiene una respuesta real de cada endpoint (`uv run nextbrick-cad ejemplos` la regenera).

### Partir de lo adjudicado (paso 06 → 07)

Cady ya no parte de un ejemplo fijo: cada pedido puede traer la licitación del estudio (pasos 01–06).

`lota-807-respaldo` es una de las obras base que la app siembra al arrancar (Lota, Región del Biobío).
Las licitaciones ficticias `mirador-sanitarias` y `alto-maule-electricas` solo existen en los tests del
estudio; la app no las carga.

```http
GET  /api/cad/inicio?licitacion=lota-807-respaldo&preset=equilibrado
POST /api/cad/verificar  {"vit": "…", "lote": "…", "regimen": "ambos", "licitacion": "lota-807-respaldo", "preset": "equilibrado"}
GET  /api/cad/svg?vit=…&lote=…&regimen=general&licitacion=lota-807-respaldo&preset=equilibrado
```

- **Qué toma Cady de la licitación**: región, UF del día, pesos del mandante y precios de partidas. **La
  vivienda tipo y el lote se eligen en Cady.** El estudio manda `proyecto_tipo: null` a propósito (no sabe qué
  VIT se va a construir): `inicio` lo dice («la licitación no nombra una vivienda tipo: se elige aquí») y
  propone la VIT por omisión. Las licitaciones de la demo son paquetes de subcontrato o compras de
  materiales, no proyectos de vivienda: `inicio.relacion` lo dice tal cual.
- **`GET /inicio`** (lee de nuevo cada vez): la licitación (nombre, obra, región, comuna, especialidad, y si
  está adjudicada y a quién: de `contexto-cad.adjudicacion` cuando viene, si no del detalle
  `GET /licitaciones/{id}`), la VIT propuesta, los lotes candidatos de su región ordenados como `/comparar`,
  la UF, los pesos que se usarán y `fuente_precios` (cuántos precios son reales —tablas públicas SERVIU— y
  cuántos de ejemplo). Si la región no tiene lotes cargados (p. ej. la 08, Biobío, la de Lota) lo dice («No hay lotes
  cargados para la Región del Biobío: se muestran lotes de otras regiones como referencia, y los precios de
  los complementos no corresponden a la región») y cada lote va con `fuera_de_region: true`. Si la región
  sí tiene lotes, solo se muestran esos: las regiones nunca se mezclan calladas.
- **Cada resultado con licitación** trae `licitacion` {id, nombre, region, comuna, preset, adjudicada,
  adjudicatario, fuente, encontrada, lote_fuera_de_region} (y `aviso_region` si el lote está en otra región);
  en `/comparar`, cada fila dice `fuera_de_region`. `fuente_precios.ruta` dice de qué licitación salieron.
- **De dónde se lee**, por pedido: el estudio en el mismo proceso (la app de la raíz monta los dos; sin salto
  HTTP), si no `NEXTBRICK_CAD_HANDOFF_URL` con `{licitacion}` y `{preset}` (o con el tramo
  `/licitaciones/<id>/contexto-cad` y `preset=` reemplazados), si no el archivo de ejemplo, diciendo en
  `avisos` que no se pudo leer la licitación (`encontrada: false`). Caché por (licitación, preset) de 60 s
  (`NEXTBRICK_CAD_LICITACION_TTL`): una licitación nunca ve los precios de otra.
- **Errores**: licitación desconocida → 404 «No existe la licitación «x» en el estudio (pasos 01–06).»;
  preset desconocido o id inválido → 422.
- **Sin `licitacion`, todo es como antes** (byte a byte: `tests/test_licitacion.py`); `preset` solo no hace
  nada.
- CLI: `nextbrick-cad inicio --licitacion ID [--preset P]` y `--licitacion/--preset` en `verificar`,
  `comparar` y `sugerir`. MCP: `inicio_licitacion` y `licitacion`/`preset` en las herramientas del motor.

Además del `veredicto`, cada resultado trae:

- `titular`: el veredicto en una línea que no esconde nada («Cabe, sujeto a confirmar …; además necesita
  paquete térmico»). Bajo el art. 6.2.9 siempre hay condiciones por confirmar, que tapan los complementos
  y los datos faltantes en el veredicto: el titular los nombra.
- `tambien`: `{complementos: [...], faltan_datos: [...], no_revisado: [...]}`.
- `no_revisado`: lista fija de lo que el motor no revisa (estacionamientos, cierros y ochavos, envolvente
  de 45° del adosamiento, accesibilidad, cálculo y especialidades, etc.). «Cabe» no es «cumple todo».
- `avisos_vit` (`dimensiones inferidas`, `altura no publicada`) y `origen_lote` (`lote real
  (OpenStreetMap)` o `lote ficticio`, con su fuente).

`emplazamiento` es `{"x": metros, "y": metros, "rotacion_grados": grados}`: lleva el (0,0) de la huella
de la VIT al punto (x, y) del lote. El resultado trae el mismo par en `emplazamiento.origen` y
`emplazamiento.rotacion_grados`, así que la web puede arrastrar la casa y volver a pedir. Errores: id
desconocido → 404; pedido inválido → 422 (mensaje en castellano).

El SVG está hecho para incrustarse: el `<svg>` raíz lleva solo `viewBox` (sin ancho ni alto en
píxeles, escala con su contenedor), el lienzo es transparente (los paneles tienen borde pero no
relleno) y cada parte tiene `id`/`class`/`data-*` para tooltips (`#huella`, `#antejardin`,
`#distanciamiento`, `.nb-falla`, `.nb-por-confirmar`, `.nb-adosamiento`, `#chequeo-<id>` con
`data-estado`, y `data-veredicto`/`data-regimen` en la raíz). El color de los textos se hereda del
anfitrión (`currentColor`, clase raíz `nb-svg`), y se puede ajustar con variables CSS: `--nb-tinta`
(texto), `--nb-halo` (contorno de los rótulos) y `--nb-panel` (borde de los paneles). Los rótulos que caen
sobre el lote o la calle usan tinta oscura fija, para que se lean también en modo oscuro.

## Qué revisa

| Chequeo (`id`) | Qué mira | De dónde sale la regla |
|---|---|---|
| `dentro_del_lote` | que la casa quede entera dentro del lote (1 mm de tolerancia); si no, se dibuja lo que sobresale | OGUC art. 1.1.2 (se construye en el propio predio) |
| `uso_suelo` | si la zona permite vivienda | plan regulador |
| `subdivision_predial_minima` | tamaño mínimo del lote | plan regulador |
| `antejardin` | distancia de la casa a la reja de cada calle (todas, en un lote esquina) | plan regulador |
| `distanciamientos` | distancia a cada vecino, fachada por fachada, con signo (negativa si la casa cruza el deslinde) | el mayor entre el plan y la OGUC art. 2.6.3 (salvo regiones de excepción) |
| `rasante` | que la casa quede bajo la línea inclinada que nace en cada deslinde (no en el deslinde donde va adosada) | el más exigente entre el plan y la OGUC art. 2.6.3 (salvo regiones de excepción) |
| `ocupacion_suelo` (COS), `constructibilidad` (CC), `altura_maxima`, `densidad` | lo de siempre | plan regulador; densidad bruta según OGUC art. 2.1.22 |
| `cobertura_regional`, `zona_termica`, `zona_sismica`, `suelo`, `pisos` | lo que permite la aprobación de la VIT | ficha de la VIT, tablas térmica (MINVU) y sísmica (NCh433) |
| `sanitario` | agua potable y alcantarillado de red | ficha del lote |

Estados de cada chequeo: `cumple`, `no_cumple`, `requiere_complemento`, `sin_dato` y `por_confirmar`.

**Veredicto**, en este orden: algún `no_cumple` → **no cabe**; algún `por_confirmar` → **cabe, sujeto a
confirmación**; algún `requiere_complemento` → **cabe con complementos**; algún `sin_dato` del plan
regulador, o de la zona térmica, la zona sísmica, el suelo o el sanitario del lote → **faltan datos**; si
no, **cabe**. Las regiones de la aprobación (`cobertura_regional`) sin dato quedan como nota. En
`buscar-zonas` el lote es supuesto: los datos del sitio no cambian el veredicto y se listan en
`datos_del_sitio_pendientes`.

Reglas de la OGUC que el motor aplica (de `data/normativa/oguc.json`):

- **Distanciamiento** según la altura de la casa: hasta 3,5 m → 3 m con ventanas / 1,4 m sin; hasta 7 m →
  3 m / 2,5 m; sobre 7 m → 4 m por cualquier lado. Se mira cada fachada contra el deslinde que tiene
  enfrente. Si el plan fija su propio distanciamiento, se exige el mayor de los dos; en las regiones 15,
  01, 02, 11 y 12 el art. 2.6.3 deja que el plan pida menos, y ahí manda el plan.
- **Rasante**: 80° en las regiones 01, 02, 03 y 15; 70° en 04 a 09, 13 y 16; 60° en 10, 11, 12 y 14. Hacia
  la calle nace en el eje de la calle; hacia los vecinos, en el deslinde a nivel de suelo. Con 8,21 m de
  alto pide 1,45 / 2,99 / 4,74 m. Se informan las dos cosas, distanciamiento y rasante, y se exigen las dos.
  Un ángulo del plan solo se usa si es más exigente que el de la OGUC (o en esas cinco regiones).
- **Adosamiento** (art. 2.6.2): un muro sin ventanas pegado al deslinde, por dentro del lote; la parte
  adosada no lleva distanciamiento ni rasante en ese deslinde (inciso final).
- **VIT sin altura publicada**: lo que depende de la altura (distanciamiento por tramo de la OGUC, rasante,
  altura en metros) queda `sin_dato` y lo dice; nunca se supone un tramo ni se estima la altura por pisos.
  Se responde lo que no depende de ella (un tope en pisos, el 2,5 / 1,4 m del art. 6.2.9, o un plan que
  pide al menos 4 m). La vista 3D dibuja una «altura estimada (no publicada)» solo para el dibujo.
- **Lotes esquina**: `frentes_aristas` lista las aristas que dan a una calle (cada una con su
  `ancho_calle_m` opcional); `frente_arista` es la principal. Cada frente lleva antejardín y rasante desde
  el eje de su calle, y la densidad bruta suma la franja de cada calle. Un lote con `"esquina": true` sin
  `frentes_aristas` da un aviso visible: el resultado no vale para ese lote.
- Cuando geoide no trae un valor propio del plan (rasante o distanciamiento nulos o «según OGUC»), se
  aplica la OGUC y la frase lo dice.
- **Densidad bruta**: habitantes = viviendas × 2,8; superficie = lote + frente × mín(ancho de calle / 2,
  30 m). El detalle muestra la neta y la bruta.

### Dos regímenes

- **`general`**: plan regulador + OGUC.
- **`art_6_2_9`** (densificación predial, para viviendas de programas del Estado): antejardín mín(plan,
  2 m), por todos los frentes; distanciamiento 2,5 m con ventanas y 1,4 m sin ventanas, solo hacia los
  vecinos; se puede adosar una fachada ciega si la casa no pasa la altura de su número de pisos (3,5 / 6 /
  9 m para 1 / 2 / 3 pisos) y el muro no pasa el 60 % del deslinde (con hasta 4 viviendas, el muro puede
  quedar hasta a 0,5 m del deslinde, N° 4); hasta 3 pisos en vez de la altura del plan; rigen las rasantes
  de la OGUC; no rigen COS, CC, densidad ni subdivisión predial mínima del plan. Sus condiciones van en
  `condiciones_regimen`: las que el motor puede medir (uso residencial, predio ≥ 100 m², viviendas según
  superficie, patio) y las que no (beneficiarios, financiamiento, predio elegible) quedan `por_confirmar`.
  - **Hasta 4 viviendas**: tabla por superficie (100–150 m² → 2; 150–200 m² → 4; sobre 200 m², el tope de
    4 viviendas nuevas del inciso primero); patio de 36 m².
  - **De 5 a 12 viviendas** (programas de densificación del Minvu, `por_confirmar`): densidad neta de hasta
    220 viv/ha, hasta 5 pisos más mansarda, patio de 60 m² (5 a 8) o 90 m² (9 a 12).
  - **Más de 12**: no cumple.
  - Los números salen de `oguc.json`: tope de 12, 220 viv/ha, 0,5 m y el tope de 4 viviendas nuevas del
    texto literal del artículo; 5 pisos y 60 / 90 m² del resumen del artículo en el mismo archivo (el
    literal cargado está cortado en esa parte). `normativa().regimen_6_2_9.origen_valores` dice de dónde
    salió cada uno; si faltaran, quedan los valores fijos del código.
- **`ambos`**: los dos, lado a lado, con una frase que los compara.

En el régimen general, el adosamiento sigue la OGUC art. 2.6.2 (40 % del deslinde, 3,5 m de alto): una
casa de 8,21 m nunca se adosa.

## DXF: convención de capas

R2010, en metros (`$INSUNITS = 6`), como una lámina de emplazamiento: planta con norte arriba, cortes
A-A y B-B al lado y cuadro de rótulos con el veredicto. La escala de lámina (1:250, 1:300…, variable
`NB_ESCALA`) solo fija el tamaño de letras, trazos y achurados en mm de papel; la geometría es 1:1.

| Capa | Color ACI | Grosor | Contenido |
|---|---|---|---|
| `NB-LOTE` | 7 (blanco/negro) | 0,50 | una polilínea cerrada: el lote |
| `NB-ANTEJARDIN` | 42 (ocre) | 0,13 | franja de antejardín, achurada |
| `NB-DISTANCIAMIENTO` | 93 (verde) | 0,13 | franja de distancia a los vecinos, área edificable (trazos), muros adosados |
| `NB-RASANTE` | 200 (violeta) | 0,18 | cortes: rasantes, altura máxima y volumen de la casa |
| `NB-HUELLA` | 150 (azul) | 0,35 | una polilínea cerrada: la casa (y su tinte y rótulo) |
| `NB-FALLA` | 1 (rojo) | 0,25 | lo que no cumple, achurado |
| `NB-COTA` | 8 (gris) | 0,13 | cotas reales (DIMENSION, estilo `NB-METROS-<escala>`: trazo oblicuo, coma decimal) |
| `NB-NOTA` | 7 | 0,18 | calle, norte, escala, rótulos, cuadro de rótulos (veredicto, lo que falla, notas) y marco |
| `NB-DETALLE` | 8, apagada | 0,13 | el detalle de cada chequeo con su frase y su fuente (MTEXT) |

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

**Precios**: del archivo de traspaso de los pasos 01–06 en `data/handoff/`. Mientras no llegue el real,
`data/handoff/ejemplo-pasos-01-06.json` trae **precios de ejemplo (ficticios)**: cada costo que sale de
ahí lo dice (`precios_ficticios: true`, la etiqueta «precios de ejemplo (ficticios)» en el resultado, en el
SVG y en la galería). Para usar otro archivo: `NEXTBRICK_CAD_HANDOFF=/ruta/al/traspaso.json`.

**Traspaso en vivo desde el estudio** (`GET /api/estudio/licitaciones/{id}/contexto-cad?preset=…`). Si no
se fija un archivo, el motor busca, en este orden:

1. `NEXTBRICK_CAD_HANDOFF_URL`: la URL completa de ese endpoint (por ejemplo, cuando el motor corre aparte
   del estudio, como servidor MCP en un computador);
2. el módulo `nextbrick_estudio` en el mismo proceso, si se puede importar (así es en la app de la raíz,
   que monta los dos): licitación `NEXTBRICK_CAD_LICITACION` (por omisión, la de la demo) y preset
   `NEXTBRICK_CAD_PRESET` (por omisión `equilibrado`); `NEXTBRICK_CAD_HANDOFF_ESTUDIO=0` lo apaga;
3. el archivo de ejemplo.

Eso es el traspaso **por omisión** del proceso. Con `licitacion` en el pedido manda la licitación pedida
(ver «Partir de lo adjudicado»), con el estudio en el mismo proceso primero.

Del estudio salen la UF, los pesos del mandante y los precios que traiga. Los códigos que el estudio no
trae se completan con el archivo de ejemplo, que sigue marcado ficticio; los precios que el estudio marca
«(dato sintético)» también cuentan como de ejemplo. Si el estudio falla, se usa el archivo y queda un aviso.
Cada resultado dice de dónde salieron sus precios en `fuente_precios` (`origen`: `archivo`, `url` o
`estudio`, y `codigos_de_respaldo`). Si la
historia de precios es insuficiente, el costo queda nulo y dice «historia de precios insuficiente». Las
cantidades que el lote no fija (ventanas, excavación, hormigón, pilotes, drenes, cámaras) se estiman con
supuestos simples, marcados `cantidad_estimada` con su `supuesto`.

## Datos

Todo se lee por un solo módulo, `nextbrick_cad.datos`, con nombres de campo explícitos: un archivo con
una forma desconocida da un error claro (`ErrorDatos`), no una suposición. Un archivo que falta deja un
aviso y sus chequeos quedan sin dato. El contrato está en `ESQUEMAS.md`.

## Límites / criterios adoptados

Cada criterio lleva la lectura alternativa, para discutirlo con la DOM.

- **Rasantes bajo el art. 6.2.9: rigen.** El artículo deja fuera normas del plan regulador y la rasante es
  de la OGUC. Si la casa las pasa, `no_cumple`, con la nota «el art. 6.2.9 no exime de rasantes; criterio
  a confirmar con la DOM». *Otra lectura*: como el artículo fija distanciamientos propios «en toda la
  altura», las rasantes no aplicarían; con ella, varias casas angostas cabrían.
- **Muro a 0,5 m del deslinde (art. 6.2.9 N° 4)**: con hasta 4 viviendas, un muro ciego a 0,5 m o menos
  cuenta como adosado, como dice el texto literal. *Otra lectura*: exigirlo contiguo siempre (1 cm).
- **Patio del art. 6.2.9**: se compara con la cifra que suma el antejardín (letra B: «suma de antejardín y
  áreas comunes»), sin franjas de menos de 1,4 m; se informan las dos cifras. Los estacionamientos y
  terrazas que el proyecto agregue se descuentan después. *Otra lectura*: sin antejardín (más exigente).
- **Viviendas sobre 200 m² con el art. 6.2.9**: la tabla llega a 200 m²; sobre eso rige el tope de 4
  viviendas nuevas del inciso primero → `cumple` (límite 4), con nota. *Otra lectura*: sin tabla no hay
  cifra y queda por confirmar.
- **Subdivisión predial mínima bajo el 6.2.9**: el artículo no la nombra; la dejamos fuera y queda por
  confirmar. *Otra lectura*: rige la del plan.
- **Antejardín bajo el 6.2.9** cuando el plan pide menos de 2 m: se usa el del plan (mín(plan, 2 m)), y si
  el plan no pide antejardín, no se pide. *Otra lectura*: 2 m como mínimo absoluto.
- **Altura**: se compara la altura total hasta el coronamiento (8,21 m en la VIT de Baumax); la frase dice
  que la losa de cubierta está a 7,50 m cuando la ficha da ese nivel. *Otra lectura*: medir a la losa (con
  ella, un tope de 8 m sí se cumpliría).
- **Superficie edificada**: la declarada en la aprobación (169,26 m²); la frase recuerda que el art. 5.1.11
  la mide hasta la cara exterior de los muros, lo que puede dar algo más.
- **Plan vs OGUC**: un plan solo puede ser más exigente que las tablas del art. 2.6.3 (ángulo de rasante y
  distanciamiento), salvo en las regiones 15, 01, 02, 11 y 12, donde manda el plan. La lista sale del
  texto del art. 2.6.3 en `oguc.json` (o de una constante que cita el artículo).
- **La casa es una caja**: se usa la altura total en todo el contorno, para la rasante y el
  distanciamiento. No se modela el techo, así que la rasante puede salir más exigente de lo real. No se
  revisa la envolvente de 45° del adosamiento.
- **Terreno plano** (la pendiente solo entra al puntaje).
- **Posición automática**: prueba la casa girada 0°, 90°, 270° y 180° respecto del frente, lo más cerca
  posible de la calle y centrada; si no cabe en ninguna, la muestra centrada («mejor esfuerzo») con
  `no_cabe`, y dice si el lote es más angosto que la casa. Nunca da por buena una posición fuera del lote.
  A mano se puede usar cualquier ángulo.
- **Redondeo**: las frases de «no cumple» muestran los decimales necesarios para que las cifras no se
  contradigan («3,9995 m contra 4 m: le faltan menos de 1 mm»).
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
- **Los polígonos de proyectos Minvu son sitios de conjuntos, no predios del SII**: la ocupación de suelo, la
  constructibilidad y la densidad son las de una sola vivienda en todo el sitio. El motor aplica la zona del
  centro a todo el sitio y no revisa en qué zona queda la casa (varios tocan áreas verdes o equipamiento).
  Su ancho de calle es una estimación desde OSM (7, rotulada «ESTIMADO») o sin dato (7). No modela el tope DFL 2 del art. 6.1.8
  ni las áreas de riesgo del plan (art. 2.1.17).
- El veredicto es una ayuda para decidir, no un permiso: la Dirección de Obras Municipales tiene la última
  palabra.

## Tests

```bash
uv run pytest
```

Casos calculables a mano en `tests/fixtures/` (los genera `tests/fixtures/generar_fixtures.py`, con las
cuentas en su encabezado), un caso que falla por cada chequeo, casos sin dato y por confirmar, ida y
vuelta del DXF (también con la polilínea redibujada desde otra esquina o invertida), SVG válido (norte
arriba, calle abajo, rótulos que no se montan en ningún par real VIT × lote), vista 3D, galería, API, CLI y
MCP, y pruebas sobre los datos reales de `cad/data/`:

- `tests/test_licitacion.py`: una licitación por pedido (dos en un proceso no se mezclan, la caché vence),
  404/422, sin licitación byte a byte igual que antes (`tests/fixtures/compat/`), región sin lotes, `inicio`
  de las dos licitaciones demo con respuestas reales del estudio (`tests/fixtures/estudio/produccion/`), las
  dos formas de la adjudicación, por URL, CLI, MCP y el router en Python 3.12 sin `mcp` ni el estudio.
  `tests/test_licitacion_integracion.py` monta los dos routers como `api/index.py`; necesita las
  dependencias del estudio: `PYTHONPATH=cad/src uv run pytest cad/tests/test_licitacion_integracion.py`
  desde la raíz (en `cad/` se salta).
- `tests/test_casos_reales.py`: cada caso de `data/casos/casos-reales.json` (calculado a mano por el
  equipo de datos) contra el motor. También con `uv run nextbrick-cad casos`.
- `tests/test_auditoria.py`: una regresión por cada hallazgo de la auditoría de reglas
  (`datawarehouse/notes/2026-12-18-auditoria-reglas-cad.md`), con el mismo caso que la reprodujo.
