<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marca/brickies-logo-blanco.svg">
    <img src="docs/marca/brickies-logo.svg" alt="Brickies by NextBrick" width="420">
  </picture>
</p>

## El problema

Cuando una constructora licita una partida, recibe cotizaciones de subcontratistas y proveedores cada una en su formato (Excel, CSV o PDF), con nombres, unidades y desgloses distintos. Compararlas se hace a mano en planillas, y ahí se escapan cantidades mal medidas, partidas omitidas y precios fuera de mercado, que después se pagan como aumentos de obra.

Afecta al área de Estudios y Subcontratos, y sobre todo a las pymes: el 97 % de las constructoras de Chile son pymes ([evidencia](docs/evidencia/cifras-lamina-3/)), no tienen un área de estudios, y su jefe de proyectos hace este trabajo entre muchas otras tareas.

## Qué es

**Brickies** <sub>by NextBrick</sub> es un agente para el área de Estudios y Subcontratos de una constructora. Hack CChC 2026, Track 01: Agentes para el desarrollo del proyecto.

Cuando llega una cotización, el agente la lee tal como viene (Excel, CSV o PDF) y lleva cada línea a un código único de partidas, el código Brickies. Después la compara contra dos verdades: lo que cotizaron los demás oferentes (¿midió lo mismo?) y lo que la empresa ya pagó, en UF del día (¿el precio es real?). Suma la ficha del proveedor y pondera con los criterios del mandante. Cada hallazgo trae su fuente.

El agente decide solo qué revisar: usa herramientas (leer, comparar, consultar la ficha, rankear, redactar consultas al oferente) y deja una bitácora paso a paso con lo que pensó y lo que encontró. Esa bitácora es la que cuenta cada Brickie en el front. El modelo interpreta y decide qué mirar; **los números salen de código** y se pueden reproducir. **El agente no adjudica**: una persona confirma o descarta cada hallazgo y elige al oferente.

## Probarlo

<https://brickies.app> (también <https://nextbrick-tawny.vercel.app>) · estado en [`/api/salud`](https://brickies.app/api/salud)

1. **Tus obras** abre con cuatro obras base, todas licitaciones reales: Aeropuerto El Tepual (Puerto Montt), Materiales CET (Copiapó), Cubiertas de colegios (Rancagua) y una copia de respaldo de la obra de Lota.
2. Al abrir una obra, su ficha muestra la línea de tiempo: Cotizaciones → Revisión → Recomendación → Adjudicación → Lote. Cada pendiente de un Brickie se abre en su propia página, con su evidencia, «Confirmar» o «Descartar» y la opción de preguntarle al oferente; Dell recomienda y la persona adjudica. El botón «Tutorial» de la cabecera abre a Armando.
3. **Una licitación llega por correo en vivo**: un correo con asunto `[NB:nueva] …`, el itemizado y las cotizaciones como adjuntos crea la obra con sus cotizaciones y hallazgos. En la demo es la licitación real de Lota (3017-14-LE26, materiales). Detalle en [`docs/correo.md`](docs/correo.md) y guion en [`estudio/ejemplos/obra-lota/correo-demo/`](estudio/ejemplos/obra-lota/correo-demo/).
4. **Limpiar demo**, en «Tus obras», deja todo en su inicio: las obras base vuelven a su estado inicial y la obra que llegó por correo se borra para poder mandarla otra vez.

## Los Brickies

Cada Brickie es un paso del agente y muestra un hallazgo a la vez, con su evidencia y una decisión para la persona.

| Brickie | Qué hace | De dónde saca la información |
|---|---|---|
| **Uni** | Ordena y codifica: lleva cada línea al código Brickies y pide confirmar lo dudoso; pasa UF o IVA a pesos netos | El itemizado, las cotizaciones tal como llegan y el diccionario de partidas, que crece con cada corrección |
| **Compi** | Compara cantidades, omisiones y condiciones comerciales (plazo, validez, anticipo, exclusiones) entre oferentes | Las mismas cotizaciones y lo que pide el estudio; sirve desde la primera licitación |
| **Billi** | Compara precios unitarios y avisa los que se salen de rango | Lo que la empresa ya pagó, en UF de hoy; si no hay historia, la mediana de los otros oferentes |
| **Archi** | Recuerda al proveedor: aumentos, atrasos y readjudicaciones | Cierres de contratos anteriores y datos públicos de Mercado Público, con texto neutro |
| **Dell** | Pondera y recomienda, explicando por qué; nunca adjudica | Los hallazgos de los demás y los criterios del mandante |
| **Cady** | Verifica la vivienda en su lote y propone alternativas en el detalle constructivo, con planos y AutoCAD | Plan regulador, OGUC, catálogo Minvu y precios con su fuente |

**Armando** es el guía: un tutorial que recorre a los seis Brickies sobre la obra de Lota. Solo muestra; no decide nada.

## Qué hay detrás

- Un agente con herramientas que recorre la licitación solo, pregunta lo dudoso, redacta consultas al oferente y deja una bitácora de cada paso.
- Los números (comparaciones, rankings, conversiones a UF y pesos netos) salen de código y se pueden reproducir; el modelo solo interpreta.
- La persona decide: confirma o descarta cada hallazgo, aprueba las consultas (nada se envía solo) y adjudica.
- Si el modelo falla o tarda, la app sigue: cortes por tiempo, un reintento y aviso en pantalla.
- Licitaciones y cotizaciones también entran por correo y se clasifican solas.
- Cuadro comparativo en Excel e informe de adjudicación en PDF, exportables desde Dell.
- CAD: la vivienda industrializada tipo (VIT) en su lote, verificada contra la norma, y el detalle constructivo de dos edificios con alternativas más económicas o más ecológicas; salida en SVG, 3D, DXF y AutoCAD.

## Qué tenemos y qué falta

**Hecho:** en producción en [brickies.app](https://brickies.app), probado con 191 cotizaciones de 42 licitaciones reales de Mercado Público. En la demo, una licitación real de la Municipalidad de Lota llega por correo con sus 6 cotizaciones y el agente la deja revisada, con ranking, cuadro comparativo en Excel e informe de adjudicación en PDF. Revisar una licitación completa cuesta unos 45 pesos de modelo (US$0,046 por corrida con GPT-6.2 Sol, medido en producción el 20-12-2026).

**Falta:** un piloto con una constructora y sus cotizaciones privadas para medir la precisión contra su equipo de Estudios; login y separación de datos por empresa; pantallas para funciones que ya están en la API (histórico, versiones, cierre de contrato); y leer cotizaciones en foto o por WhatsApp.

## Datos

La demo parte solo de licitaciones **reales** de Mercado Público (las cuatro obras base y la de Lota que llega por correo), con las personas naturales y empresas individuales anonimizadas. Las licitaciones ficticias anteriores, con sus oferentes y RUT ficticios, quedan en el repo solo para pruebas. La UF es la real del día.

En `cad/` hay 31 lotes. Los reales son sitios mapeados en OpenStreetMap o sitios de conjuntos del Minvu en su ubicación real; no son predios inscritos, y los del Minvu ya tienen edificios, así que van rotulados como «sitio de un conjunto completo, no un lote individual». Los demás lotes son ficticios y, sobre calles reales, dicen «ubicación ilustrativa: lote ficticio». Los dos edificios del detalle constructivo (Parque Los Boldos y Mirador Los Aromos) son ficticios. El suelo y la factibilidad sanitaria son ficticios y van rotulados. De los precios de complementos, 9 son públicos del SERVIU y el resto sintéticos; todo costo que los mezcla dice «precios de ejemplo (ficticios)». Los precios públicos son reales, con su URL, pero son de vivienda social sin gastos generales ni utilidades: se muestran como referencia, no como precio de mercado.

## Cómo está armado

| Carpeta | Qué tiene | Detalle |
|---|---|---|
| `web/` | El front «los Brickies» y la presentación (`web/presentacion/`) | HTML + JS estático, personajes 3D con Three.js en `web/vendor/` (sin CDN) |
| `estudio/` | Motor y API de los pasos 01–06: lectura, código Brickies, las dos verdades, ficha del proveedor, ponderación y consulta al oferente | [`estudio/README.md`](estudio/README.md) |
| `cad/` | Pasos 07–10: la vivienda en el lote verificada contra el plan regulador, la OGUC y el art. 6.2.9, y el detalle constructivo. SVG, 3D, DXF por capas, servidor MCP y puente con AutoCAD para Mac | [`cad/README.md`](cad/README.md) · [nota de diseño](datawarehouse/notes/2026-12-18-diseno-vit-en-el-lote.md) |
| `api/` | FastAPI que monta `/api/estudio` y `/api/cad` y sirve `web/` | sección *Correr y desplegar* |
| `datawarehouse/` | Notas de investigación y marca de la CChC | `notes/`, `assets/` |
| `docs/` | Contratos de la API, correo, historial por PR y marca | |

**API para el front:** [`docs/contratos.md`](docs/contratos.md) (cada endpoint de `/api/estudio` por flujo de uso, con entrada, salida, errores y curl) · Swagger en [`/api/estudio/docs`](https://brickies.app/api/estudio/docs)

## Correr y desplegar

Un solo proyecto en Vercel: FastAPI en `/api/...` (`api/index.py`) y el frontend estático en `/` (carpeta `web/`). Python 3.12 con [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn api.index:app --reload   # http://127.0.0.1:8000 y http://127.0.0.1:8000/api/salud
uv run pytest
```

- `/api/estudio/...` monta `router` de `estudio/src/nextbrick_estudio/api.py` (pasos 01–06) y `/api/cad/...` monta `router` de `cad/src/nextbrick_cad/api.py` (pasos 07–10). Ambos son un `APIRouter()` sin prefijo. Mientras un módulo no exista, su ruta responde `{"estado": "pendiente", "modulo": ...}` (503) y `/api/salud` lo marca en `false`.
- `GET /api/salud` muestra qué módulos cargaron, la versión y si hay base de datos configurada.
- El frontend tiene que ser estático (HTML+JS o el build de Vite) dentro de `web/`, consumiendo `/api`.
- Variables de entorno (en Vercel, nunca en el repo): `DATABASE_URL` (Neon), la clave del modelo: `ANTHROPIC_API_KEY` u `OPENAI_API_KEY` (opcionales `LLM_PROVIDER` y `OPENAI_MODEL`), e `INGESTA_SECRETO` para la entrada por correo (ver [`docs/correo.md`](docs/correo.md)). Para tenerlas en local: `vercel env pull` (crea `.env.local`, ignorado por git).

Deploy en Vercel (equipo `nextbrick-hack`, proyecto `nextbrick`):

```bash
vercel link --yes --project nextbrick --scope nextbrick-hack   # una vez por checkout
vercel deploy --scope nextbrick-hack                           # preview
vercel deploy --prod --scope nextbrick-hack -e NEXTBRICK_VERSION=$(git rev-parse --short HEAD)   # producción
```

No hay previews automáticas por rama: el repo no está conectado a Vercel (conectarlo requiere un admin de la organización en GitHub). Cada deploy se hace a mano con los comandos de arriba. El dominio `brickies.app` (y `www`) apunta al mismo proyecto.

Como el repo no está conectado a Vercel, Vercel no conoce el commit: sin el flag `-e NEXTBRICK_VERSION=...` el deploy a producción queda con `/api/salud` mostrando `version: "dev"`.

### Regla de deploy

- Producción (`vercel deploy --prod --scope nextbrick-hack -e NEXTBRICK_VERSION=$(git rev-parse --short HEAD)`) solo desde `main` actualizado: `git switch main && git pull` antes. Nunca desde una rama ni con cambios sin commit: el último deploy pisa al anterior y lo que se sube es la copia local, no GitHub.
- Ramas en desarrollo: solo preview (`vercel deploy --scope nextbrick-hack`); la URL se comparte en el hilo del aviso en Slack.
- Después de cada deploy a producción, avisar en el canal con el commit (`/api/salud` lo muestra; si muestra `version: "dev"`, faltó el flag `-e NEXTBRICK_VERSION`).
- Después de deployar, correr `uv run python scripts/humo.py` (prueba de humo contra producción, solo lectura; sale con error si algo falla).

### Pruebas del front

Una prueba de humo del camino principal en jsdom, en modo ejemplo (`?mock=1`): «Tus obras», la ficha, un pendiente, «Corregir la moneda o el IVA» y la recomendación, sin controles nativos ni errores en la consola. Detalle en [`tests/web/LEEME.md`](tests/web/LEEME.md).

```bash
npm --prefix tests/web ci
node tests/web/correr.mjs          # o: npm --prefix tests/web run humo
```

## Equipo

| Nombre | GitHub |
|---|---|
| Felipe Mellado | [@Phiripp](https://github.com/Phiripp) |
| Gabriela Morales | [@GabaMV](https://github.com/GabaMV) |
| Nico del Valle | [@nico-del-valle](https://github.com/nico-del-valle) |
| Vicente Alvear Miranda | [@Vicente-Alvear](https://github.com/Vicente-Alvear) |

## Paleta de color

| Color | HEX | Uso |
|---|---|---|
| Tinta | `#101014` | Textos, Dell y el ladrillo oscuro del logo |
| Texto suave | `#4B4B55` | Textos secundarios y «by NextBrick» |
| Fondo | `#F2F1EC` | Fondo de la app |
| Blanco | `#FFFFFF` | Tarjetas y ojos del logo |
| Naranjo | `#FF5A36` | Uni (ordena y codifica) |
| Amarillo | `#F2A900` | Compi (compara cantidades) y avisos |
| Verde | `#149E5C` | Billi (compara precios) |
| Azul | `#2F6BFF` | Archi (recuerda al proveedor) |
| Rojo | `#C8102E` | Cady (dibuja y verifica el lote) |
| Terracota | `#C4502F` | Armando, el guía del tutorial |

Los seis ladrillos del logo usan los colores de los Brickies (Uni, Compi, Billi, Archi, Cady y Dell).

## Tipografías

| Uso | Fuente | Dónde |
|---|---|---|
| Logo y títulos | **JetBrains Mono ExtraBold** | [Google Fonts](https://fonts.google.com/specimen/JetBrains+Mono) · licencia OFL |
| Textos y «by NextBrick» | **Instrument Sans** | [Google Fonts](https://fonts.google.com/specimen/Instrument+Sans) · licencia OFL |

El logo está en `docs/marca/` (`brickies-logo.svg` para fondo claro y `brickies-logo-blanco.svg` para fondo oscuro), con el texto en trazos: se ve igual aunque la fuente no esté instalada.

---

Registro de cambios por PR: [`docs/historial.md`](docs/historial.md)
