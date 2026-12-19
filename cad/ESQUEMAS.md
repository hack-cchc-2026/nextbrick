# Esquemas de datos · `cad/`

Contrato entre los datos (`cad/data/`) y el motor (`cad/src/nextbrick_cad/`). Quien escriba datos o código respeta estos nombres. Si un esquema no alcanza, se amplía aquí primero.

## Reglas generales

- **`null` significa «sin dato»**, nunca cero. Un parámetro en `null` produce un chequeo `sin_dato`, no un incumplimiento. Los ceros sospechosos de geoide (p. ej. `COS = 0` en una zona edificable) se normalizan a `null` y se anotan en `observaciones`.
- **Toda cifra normativa lleva fuente**: `{"texto": "...", "url": "..."}`. Sin fuente no se muestra.
- **Lo ficticio se marca**: `"ficticio": true` más un `"nota_ficticio"` legible.
- Geometría de lotes y huellas en **metros, sistema local**: `x` al este, `y` al norte, polígonos como lista de `[x, y]` en sentido antihorario, sin repetir el primer punto.
- Texto visible en español. Claves en español, minúsculas, `snake_case`.

## `data/vit/<id>.json` — proyecto tipo

```json
{
  "id": "baumax-pequeno-condominio-3p",
  "nombre": "Pequeño Condominio 3 pisos",
  "fabricante": "Baumax",
  "programa": "DS49",
  "codigo_aprobacion": null,
  "huella": [[0,0],[8.2,0],[8.2,8.1],[0,8.1]],
  "fachadas": [
    {"arista": 0, "con_vano": true}, {"arista": 1, "con_vano": true},
    {"arista": 2, "con_vano": true}, {"arista": 3, "con_vano": false}
  ],
  "frente_arista": 0,
  "pisos": 3,
  "altura_piso_m": 2.5,
  "altura_total_m": 7.5,
  "unidades": 3,
  "sup_unidad_m2": 56.42,
  "sup_edificada_total_m2": 169.26,
  "habitantes_por_unidad": 4,
  "sistema_constructivo": "Muros y losas de hormigón prefabricado",
  "aprobacion": {
    "zonas_termicas": ["A","B","C","D"],
    "zona_sismica": 2,
    "suelo_tipo": "C",
    "cobertura_regiones": null,
    "fundacion_tipo": null
  },
  "fuentes": [{"texto": "...", "url": "..."}],
  "observaciones": ["qué medidas se leyeron de la ficha y cuáles son supuestas"]
}
```

`fachadas[i]` describe la arista que va de `huella[i]` a `huella[i+1]`. `frente_arista` es la que mira a la calle al emplazar.

## `data/zonas/<comuna>.geojson` — zonas del plan regulador (caché de geoide)

`FeatureCollection` en EPSG:4326. Cada `Feature.properties`:

```json
{
  "comuna": "El Quisco", "region_codigo": "05",
  "zona": "ZH1", "nombre": "Zona Habitacional 1",
  "usos_permitidos_txt": "...", "usos_prohibidos_txt": "...",
  "vivienda_permitida": true,
  "sdpm_m2": 300.0, "cos": 0.4, "cc": 1.2,
  "altura_max_m": 10.5, "altura_max_pisos": null,
  "antejardin_m": 3.0,
  "distanciamiento": {"tipo": "oguc"},
  "rasante": {"tipo": "oguc"},
  "agrupamiento": "aislado",
  "densidad_hab_ha": 240.0,
  "fuente": {"texto": "geoide.minvu.cl IPT/PRC_Valparaíso/MapServer/56 · interpretación de los planos oficiales · D.O. 22/05/2025", "url": "..."},
  "crudo": {"ZONA": "...", "CC": 1.2, "...": "..."},
  "observaciones": []
}
```

- `distanciamiento` y `rasante`: `{"tipo": "oguc"}` cuando el plan remite a la OGUC, `{"tipo": "valor", "metros": 8.0}` o `{"tipo": "valor", "grados": 60}` cuando fija uno propio, `null` sin dato.
- **Rasante y distanciamiento en `null` no son «sin dato» para el motor:** la OGUC (art. 2.6.3) rige siempre que el plan no fije algo propio, así que el motor aplica la OGUC y lo dice en la frase («geoide no trae un valor propio del plan; se aplica la OGUC»). El dato se guarda en `null` igual.
- `altura_max_pisos` suele venir en `null` (geoide no tiene ese campo). Si hay `altura_max_m`, el chequeo de altura se hace en metros y no cuenta como dato faltante.
- `densidad_hab_ha` es **densidad bruta** en las cuatro comunas.
- `vivienda_permitida`: `true`/`false` leyendo los usos; `null` si el texto no permite decidir.
- `crudo` conserva los atributos originales tal cual.

## `data/zonas/indice.json` — resumen por zona (sin geometría)

Lista de las mismas `properties`, una por zona distinta, para la búsqueda inversa sin cargar polígonos.

## `data/lotes/*.json` — lotes

El motor lee **todos** los `.json` de `data/lotes/` (un `id` repetido entre archivos es error): `lotes-ejemplo.json` (8 lotes ficticios y 4 sitios mapeados en OSM) y `lotes-reales.json` (14 polígonos de proyectos Minvu, ver abajo). Misma forma en los dos:

```json
{
  "lotes": [{
    "id": "quisco-01", "nombre": "Lote El Quisco · ZH1",
    "ficticio": true, "nota_ficticio": "Lote dibujado para la demo dentro de una zona real.",
    "comuna": "El Quisco", "region_codigo": "05",
    "centro": {"lon": -71.69, "lat": -33.39},
    "zona": "ZH1",
    "poligono": [[0,0],[15,0],[15,25],[0,25]],
    "frente_arista": 0,
    "ancho_calle_m": 12.0,
    "suelo": {"tipo": "D", "ficticio": true},
    "sanitario": {"agua_potable_red": true, "alcantarillado_red": false, "distancia_red_m": 180, "ficticio": true},
    "pendiente_pct": 3.0
  }]
}
```

`altitud_m` (opcional) resuelve la zona térmica en comunas donde depende de la altitud (Lo Barnechea: D bajo 2.000 m, H sobre).

`poligono` en metros locales; `centro` es el punto real (dentro del polígono de la zona en geoide) donde se ancla. `frente_arista` es la arista que da a la calle.

`origen_local` (opcional, lo escribe `scripts/descargar_contexto.py`): dónde queda el `(0, 0)` del `poligono` en el mundo, para dibujar el entorno.

```json
"origen_local": {"lon": -70.4951435, "lat": -33.3649755, "rotacion_grados": 0.0, "nota": "..."}
```

- **Lote real** (`ficticio: false`): el punto geográfico del `(0, 0)`, recuperado ajustando la vía OSM de su `fuente` al polígono (error bajo 1 cm). `rotacion_grados: 0`: x al este, y al norte, como dice la regla general.
- **Lote ficticio**: no tiene un lugar real. Lleva además `"ubicacion_ilustrativa": true` y un `origen_local` **ilustrativo**: un punto real dentro de su zona, con el frente sobre una calle real (`calle`). Ahí el eje x del lote está girado `rotacion_grados` (antihorario, desde el este): **solo en este caso** «y» no es el norte. El motor no usa la orientación; los dibujos con entorno giran la flecha del norte y dicen «ubicación ilustrativa: lote ficticio». Nunca se presenta un lote ficticio como un predio real.
- **Polígono de proyecto Minvu** (`lotes-reales.json`): `origen_local` es la esquina suroeste del rectángulo envolvente del polígono original de geoide (`rotacion_grados: 0`); `scripts/descargar_contexto.py` lo usa tal cual.

### `data/lotes/lotes-reales.json` — polígonos de proyectos Minvu (geoide)

14 sitios de conjuntos habitacionales (Catastro Nacional de Viviendas Sociales y Subsidios DS19 de geoide.minvu.cl), pasados a metros y cotejados el 19-12-2026 contra la geometría original. **Son sitios de conjuntos completos, no lotes individuales**: el motor prueba una sola vivienda tipo en todo el sitio. Claves además de las de arriba (el motor ignora las que no usa; quedan en `Lote.crudo`):

| Clave | Qué es |
|---|---|
| `origen` | `"minvu_geoide"`. `verificar.origen_lote` da entonces `tipo: "real_minvu"`, `etiqueta: "polígono de proyecto Minvu (geoide)"`. |
| `escala` | `"conjunto"`: el polígono es el sitio de un conjunto entero. `origen_lote` agrega `escala` y `nota_escala` («sitio de un conjunto completo, no un lote individual»); el veredicto suma una observación, y las frases de ocupación, constructibilidad y densidad dicen «una sola vivienda en todo el sitio del conjunto». |
| `licencia` | `{estado, texto}`. `estado: "sin_declarar"`: geoide publica sin licencia declarada; se cita al Minvu con el mismo criterio que `data/zonas/`. |
| `fecha_consulta` | Día en que se bajó y cotejó la geometría. |
| `zona_fuente` | `{texto, url}` de la consulta de zona en geoide (el punto `centro`). |
| `zonas_que_toca` | `[{zona, pct}]`: qué parte del polígono cae en cada zona (el resto son calles sin zona). El motor aplica `zona` a todo el sitio y no revisa en qué zona queda la casa. |
| `caso_real` | Lo que pasó de verdad: `tipo` (`construido_y_recepcionado`, `recepcionado`, `terminado`, `en_ejecucion`), `programa`, `n_viviendas`, `anio_permiso_edificacion`, `anio_recepcion_final`, `direccion_publica`, `pisos`/`huella_m2`/`altura_m` (`null` = la fuente no lo trae), `fuente {texto, url}` y `nota`. |
| `validacion` | `{fecha, desvio_max_vs_geoide_m, iou_vs_geoide, zona_geoide_en_centro, srtm30m_m, frente}`. `frente` dice qué calle de OSM queda frente a `frente_arista`, a qué distancia de su eje, y `arista_propuesta` si se cambió la que propuso el equipo de datos (regla en `observaciones`). |
| `ancho_calle_m` | **Estimado** como 2 × la distancia del medio del frente al eje de la calle en OSM (solo entre 2 y 15 m; el mismo método del equipo de datos); si no, `null`. `nota_ficticio` lo dice. |

Suelo y factibilidad sanitaria van `ficticio: true` (inventados). No se suben los predios del SIT municipal de Lo Barnechea (sin licencia declarada).

### `data/casos/casos-documentados.json` — resultados reales frente al motor

```json
{"nota": "…", "fecha": "2026-12-19", "fuente_general": "…", "casos": [{
  "id": "puerto-varas-r03-en_ejecucion", "lote": "puerto-varas-r03",
  "pedido": "…", "resultado_real": {"tipo": "aprobado_en_obra", "anio": null, "texto": "…", "fuente": {"texto": "…", "url": "…"}, "verificado": true},
  "regla_decisiva": null, "poligono_en_repo": true,
  "comparacion": "otra_regla",
  "motor": [{"vit": "baumax-pequeno-condominio-3p", "general": {"veredicto": "no_cabe", "no_cumple": ["altura_maxima"]}, "art_6_2_9": {"veredicto": "…", "no_cumple": []}}],
  "explicacion": "…"}]}
```

`comparacion`: `misma_regla` (el motor evalúa la regla que decidió el caso), `otra_regla` (se decidió con otro plan o régimen), `no_evalua` (el motor no modela esa regla, p. ej. el art. 6.1.8 o las áreas de riesgo) o `sin_edificio_comparable` (no se sabe qué se construyó). Un caso sin polígono en el repo lleva `lote: null` y, si hay, `punto`. `tests/test_lotes_reales.py` vuelve a calcular cada veredicto guardado. No es lo mismo que `casos-reales.json` (los 34 casos calculados a mano que corre `nextbrick-cad casos`).

## `data/contexto/<lote-id>.json` — entorno de OpenStreetMap (solo para dibujar)

Lo escribe `scripts/descargar_contexto.py` (Overpass, una consulta por lote, con caché). Lo lee `Datos.contexto_de(lote_id)` y lo devuelve como `contexto.Contexto`, con geometrías shapely **en metros del lote** (el mismo marco que `poligono`), o `None` si el lote no tiene archivo. **Ningún chequeo lo usa**: el resultado del motor es idéntico con o sin entorno (lo prueba `tests/test_contexto.py`). Datos © colaboradores de OpenStreetMap, licencia ODbL.

```json
{
  "type": "FeatureCollection",
  "lote": "puerto-varas-02",
  "coordenadas": "metros del lote: el mismo marco que «poligono» del lote (data/lotes/)",
  "ubicacion_ilustrativa": false,
  "origen": {"lon": -72.98, "lat": -41.31, "rotacion_grados": 0.0},
  "descargado": "2026-12-18",
  "radio_m": 120.0,
  "fuente": {"texto": "OpenStreetMap vía Overpass API. © colaboradores de OpenStreetMap (ODbL).", "url": "https://www.openstreetmap.org/copyright"},
  "licencia": "© colaboradores de OpenStreetMap (ODbL)",
  "notas": ["…"],
  "features": [
    {"type": "Feature", "properties": {"tipo": "calle", "nombre": "Turismo", "highway": "residential", "ancho_m": 8.0, "ancho_supuesto": true, "osm": "way/1"}, "geometry": {"type": "LineString", "coordinates": [[0, 0], [10, 0]]}},
    {"type": "Feature", "properties": {"tipo": "edificio", "niveles": 2, "altura_m": 6.0, "altura_supuesta": false, "nombre": null, "osm": "way/2"}, "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [5, 0], [5, 5], [0, 0]]]}},
    {"type": "Feature", "properties": {"tipo": "agua", "clase": "agua", "nombre": null, "osm": "way/3"}, "geometry": {"type": "Polygon", "coordinates": []}},
    {"type": "Feature", "properties": {"tipo": "verde", "clase": "park", "nombre": null, "osm": "way/4"}, "geometry": {"type": "Polygon", "coordinates": []}}
  ]
}
```

- Coordenadas en **metros del lote**, no en lon/lat (por eso la extensión es `.json`): se dibujan tal cual junto al `poligono`. Para volver al mundo: `origen` + `rotacion_grados` (plano tangente local WGS84).
- `tipo` ∈ `calle` (eje; `ancho_m` del tag `width` o, si falta, el típico de su clase, con `ancho_supuesto: true`), `edificio` (`altura_m` de `height`, o `building:levels` × 3 m, o **1 piso supuesto** con `altura_supuesta: true`), `agua` (polígono o línea: `clase` agua, playa, costa, río…) y `verde` (parques, pasto, bosque).
- Los edificios mapeados **dentro** del sitio no se guardan (el motor supone el sitio libre; `notas` lo dice). En los sitios de proyectos Minvu eso incluye el conjunto ya construido.
- Para el DXF: `Datos.contexto_de(lote_id)` entrega las mismas geometrías (`calles[i].geom` y su `ancho_m`, `edificios[i].geom` y su `altura_m`, `agua`, `verde`) listas para una capa `NB-CONTEXTO` (gris, solo referencia), sin transformar nada. `Contexto.atribucion` es el texto de licencia que debe acompañar el dibujo y `Contexto.etiqueta` el rótulo «ubicación ilustrativa: lote ficticio» (None en lotes reales).
- Lotes sin archivo (hoy `lo-barnechea-03`: su zona no tiene ninguna calle mapeada en OSM donde apoyar un lote ilustrativo) se dibujan sin entorno.

## `data/normativa/*.json`

- `oguc.json`: tabla de distanciamientos del art. 2.6.3 (por tramo de altura, con y sin vano), ángulo de rasante por región, habitantes por vivienda para densidad (art. 2.2.5), definiciones cortas para tooltips (antejardín, rasante, distanciamiento, coeficiente de constructibilidad, coeficiente de ocupación de suelo, adosamiento). Cada entrada con `fuente` y `version_norma`.
- `zonas-termicas.json`: comuna → zona térmica vigente, con la norma que la fija.
- `zonas-sismicas.json`: comuna → zona sísmica NCh433.

Forma común: `{"version": "...", "fuente": {...}, "datos": {...}}`.

## `data/complementos/alternativas.json`

```json
{
  "fichas": [{
    "id": "termico", "titulo": "Paquete térmico",
    "se_gatilla_si": "zona térmica del lote fuera de las aprobadas para la VIT",
    "base": {"titulo": "...", "descripcion": "..."},
    "alternativas": [{
      "id": "eifs", "titulo": "Aislación continua por el exterior",
      "tipo": "envolvente", "mas_verde": true,
      "que_cambia": "...",
      "gana": {"eje": "energia_en_uso", "texto": "...", "orden_de_magnitud": "..."},
      "cuesta": {"texto": "...", "partidas_nb": [{"codigo_nb": "NB-TER-EIFS-000", "unidad": "m2", "cantidad_por": "m2_fachada"}]},
      "fuente": {"texto": "...", "url": "..."},
      "aplica_si": {"zona_termica_lote": ["E","F","G","H","I"]}
    }]
  }]
}
```

`gana.eje` ∈ `energia_en_uso`, `carbono_incorporado`, `agua_en_uso`, `plazo`, `riesgo`.

Claves de `aplica_si`: `zona_termica_lote`, `suelo_tipo_lote`, `alcantarillado_red_lote`, `agua_potable_red_lote`, `pct_ventanas_vit_supera_maximo_zona`. Cómo se leen desde el lote está en `convenciones.aplica_si_campos_lote` del propio archivo. El archivo trae además claves extra por ficha (`lo_que_agrega_el_lote`, `advertencias`, `exigencias_por_zona`, `alternativas_excluyentes`, …), listadas en `datawarehouse/notes/2026-12-18-complementos-fuentes.md` §6. Una alternativa sin `fuente.url` verificable no entra al archivo.

## `data/handoff/ejemplo-pasos-01-06.json` — lo que viene de los pasos 01–06

Forma acordada con Nico el 18-dic (su diseño de los pasos 01–06; la versión cerrada quedará en `docs/contrato-pasos-01-06.json`). Los datos de ejemplo son ficticios.

```json
{
  "licitacion": { "id": "…", "nombre": "…", "region": "05", "comuna": "El Quisco" },
  "proyecto_tipo": { "codigo_vit": "…", "nombre": "Pequeño Condominio 3 pisos", "unidades": 3 },
  "uf_del_dia": { "fecha": "2026-12-18", "valor_clp": 0.0, "fuente": "mindicador.cl" },
  "precios_uf": [
    { "codigo_nb": "NB-FUN-…", "region": "05", "unidad": "m3",
      "uf_por_unidad": 0.0, "n_registros": 5, "historia_insuficiente": false,
      "fuentes": ["cotización / contrato …"] }
  ],
  "pesos_mandante": { "productividad": 40, "cadena_de_valor": 30, "seguridad": 10,
                      "trabajadores": 10, "medio_ambiente": 10 },
  "adjudicacion": { "oferente": "…", "oferente_corto": "…", "fecha": "2026-12-19T04:10:00+00:00",
                    "preset": "equilibrado" }
}
```

- `precios_uf` es una lista, un precio por código y región. `uf_por_unidad` es la mediana histórica.
- Con `historia_insuficiente: true` (menos de 3 registros) **no se costea** con ese precio: el costo queda en `null` y se dice «historia de precios insuficiente».
- `proyecto_tipo`: hoy el estudio lo manda en `null` **a propósito** (no sabe qué VIT se va a construir; se elige en
  Cady). Es el caso normal, no un dato faltante: Cady propone la VIT por omisión y lo dice («la licitación no nombra
  una vivienda tipo: se elige aquí»). Si algún día trae `codigo_vit`, Cady parte de esa VIT.
- `adjudicacion`: `{oferente, oferente_corto, fecha, preset}` o `null` (sin adjudicar); la agregó el estudio en main
  el 19-dic. Si la respuesta no trae la clave (versiones anteriores), Cady lee la adjudicación del detalle
  `GET /licitaciones/{id}` (`adjudicacion: {licitacion, oferente, registrada_en}`), y si tampoco, de `adjudicada`
  en el listado (sabe que sí, no a quién). Las dos formas se aceptan.
- `licitacion` trae `id, nombre, region, comuna`; la `obra`, `n_cotizaciones`, `especialidad` (null en las demo: Cady
  usa el nombre y lo dice) y `criterio_mandante` se leen del detalle y del listado del estudio.
- `pesos_mandante`: los pilares CChC, pendiente de decisión del equipo. El motor acepta cualquier conjunto de claves que sume 100.
  Una clave sin indicador a nivel de lote no se usa para ordenar lotes: el preset `integral` trae `condiciones: 15`
  (las condiciones comerciales de las ofertas, que no dependen del lote); se deja fuera, los demás se reescalan a 100
  y la respuesta lo dice (ver «Pesos recibidos y usados» más abajo). Lo mismo con cualquier clave que no se reconozca.
- Código NextBrick: `NB-SISTEMA-MATERIAL-DIMENSIÓN` (p. ej. `NB-ALC-PVC-110`). **Unidades con un solo vocabulario: `m`, `m2`, `m3`, `un`, `kg`, `gl`.** Esto vale también para `partidas_nb` en `alternativas.json`.

### La licitación en cada pedido (`licitacion`, `preset`)

Con `licitacion` (id) y `preset` (por omisión `equilibrado`), `/verificar`, `/comparar`, `/emplazar/sugerir`,
`/svg` y `/dxf` usan el traspaso de esa licitación (leído del estudio en el mismo proceso, o de
`NEXTBRICK_CAD_HANDOFF_URL` con el id, o del archivo de ejemplo avisando). Caché por (licitación, preset) de 60 s.
Licitación desconocida → 404; preset desconocido → 422. Sin `licitacion` nada cambia. La respuesta lleva:

```json
"licitacion": {
  "id": "alto-maule-electricas", "nombre": "Eléctricas", "region": "07", "comuna": "Talca",
  "preset": "equilibrado", "adjudicada": false, "adjudicatario": null,
  "fuente": "estudio", "encontrada": true,
  "lote_fuera_de_region": true,
  "aviso_region": "El lote está en la Región de Valparaíso y la licitación en la Región del Maule: los precios de los complementos son los de la Región de Valparaíso, no los de la licitación."
}
```

- `adjudicada`: `true`, `false` o `null` (el estudio no lo informa: no es lo mismo que «sin adjudicar»).
- `fuente`: `estudio` (mismo proceso), `url` o `archivo`; `encontrada: false` = no se pudo leer la licitación y los
  precios, la UF y los pesos son los del ejemplo (ficticios); `avisos` dice por qué.
- En `/comparar` cada fila trae además `region_codigo` y `fuera_de_region`.

#### Errores

`detail` es siempre una frase en español (texto). 404: «No existe la vivienda tipo «x». Las que hay: a, b y c.» o
«No existe el lote «x». Los que hay: …, y 18 más.» (más de 8 ids: los primeros 8 y cuántos faltan); licitación
desconocida, «No existe la licitación «x» en el estudio (pasos 01–06).». 422 de pedido inválido (régimen, preset,
medidas): la frase del motor. 422 de validación (falta un campo, un número que no es número, JSON mal formado), como
el estudio: `{"detail": "vit: es obligatorio; n: debe ser menor o igual que 20", "errores": [la lista de FastAPI]}`.
500: «Los datos cargados tienen una forma que no esperaba: …».

#### Regiones en los textos

Todo texto para personas nombra la región por su nombre oficial, con su artículo («Región de Valparaíso», «Región
Metropolitana de Santiago», «Región del Maule»; `formato.region_oficial`). El código («05») queda solo en campos para
máquinas (`region`, `region_codigo`, `region_nombre` es el nombre corto). Los textos del motor («la región 05») se
nombran en la capa de presentación (`servicios.para_personas`), y la fila `cobertura_regional` trae además
`valor_texto` y `limite_texto` (su `valor` y `limite` siguen siendo códigos).

#### Pesos recibidos y usados (`/comparar`, `/inicio`)

`/comparar` trae `pesos` (los recibidos, sumando 100, como siempre), `pesos_usados` (los que ordenan los lotes: solo
los criterios con indicador a nivel de lote, reescalados a 100), `pesos_no_aplican` `[{criterio, peso, motivo}]` y,
en `notas`, la frase que lo explica. Cada `detalle_puntaje[criterio]` trae `peso` (el usado; 0 si no aplica) y
`peso_recibido`; con los usados sumando 100, el `puntaje` es la suma de los `aporte`. Con el preset `integral`:

```json
"pesos": {"productividad": 35, "cadena_de_valor": 35, "trabajadores": 5, "seguridad": 5, "medio_ambiente": 5, "condiciones": 15},
"pesos_usados": {"productividad": 41.18, "cadena_de_valor": 41.18, "trabajadores": 5.88, "seguridad": 5.88, "medio_ambiente": 5.88},
"pesos_no_aplican": [{"criterio": "condiciones", "peso": 15.0, "motivo": "Las condiciones comerciales de las ofertas: no dependen del lote."}],
"notas": ["El criterio «integral» da 15 % a las condiciones comerciales de las ofertas: eso no depende del lote, así que ordeno los lotes con los otros cinco, reescalados a 100."]
```

`/inicio` trae lo mismo dentro de `pesos`: `valores` (recibidos), `usados`, `no_aplican`, `notas`, `fuente` y `frase`
(una frase para la persona: con qué pesos ordeno los lotes y, si algo no aplica, por qué). Si ningún criterio
aplica, se usan pesos iguales (20 % cada pilar) y la nota lo dice.

`GET /inicio?licitacion=&preset=` (forma completa en `cad/ejemplos/inicio-*.json`): `licitacion` (más `obra`,
`region_nombre`, `especialidad` con `especialidad_fuente`, `adjudicatario_corto`, `adjudicada_en`,
`adjudicacion_fuente`, `adjudicacion_frase`), `que_usa_cady`, `relacion` {es_proyecto_de_vivienda, ficha_parecida,
frase, frase_corta}, `proyecto_tipo` {de_la_licitacion, vit, elegida_por, frase, frase_corta}, `lotes` {region, hay_en_region, mensaje,
candidatos[] con `fuera_de_region` y `misma_comuna`, lote_inicial, otras_regiones}, `uf_del_dia`, `pesos`,
`fuente_precios` {precios, reales, reales_publicos, ficticios, historia_insuficiente, complementos.por_region,
region_licitacion, frase}, `avisos` y `siguiente` (el /verificar para abrir y los parámetros a repetir).
`frase_corta` es la versión para pantalla: una o dos oraciones en la voz de Cady, sin ofrecer cambiar la vivienda;
`frase` es la explicación completa. Ningún texto para personas nombra rutas de la API.

## Resultados del motor

```json
{
  "vit": "baumax-pequeno-condominio-3p", "lote": "quisco-01",
  "emplazamiento": {"huella": [[x,y]], "rotacion_grados": 0, "retiros_m": {"frente": 3.0, "fondo": 13.9, "izquierda": 3.4, "derecha": 3.4}},
  "chequeos": [{
    "id": "altura_maxima", "grupo": "plan_regulador",
    "titulo": "Altura máxima",
    "frase": "La vivienda mide 7,5 m de alto; aquí se permiten 10,5 m.",
    "valor": 7.5, "limite": 10.5, "unidad": "m",
    "estado": "cumple",
    "fuente": {"texto": "...", "url": "..."},
    "geometria_falla": null
  }],
  "veredicto": "cabe_con_complementos",
  "fichas": [],
  "costo_complementos_uf": null
}
```

- `estado` ∈ `cumple`, `no_cumple`, `sin_dato`, `requiere_complemento`, `por_confirmar`.
- **Régimen normativo.** Todo resultado lleva `regimen`: `general` (plan regulador + OGUC art. 2.6.3) o `art_6_2_9` (densificación predial, para la que está diseñada la VIT: no aplican COS, constructibilidad, altura ni densidad del plan, y rigen distanciamientos y adosamiento propios). Con `regimen: "ambos"` el motor devuelve los dos resultados y una frase que los compara.
- Bajo `art_6_2_9` el resultado trae `condiciones_regimen`: las condiciones para acogerse al artículo, cada una `cumple`, `no_cumple` o `por_confirmar` («a confirmar con la Dirección de Obras Municipales»). Las rasantes rigen igual que en la norma general (el artículo solo deja fuera normas del plan y la rasante es de la OGUC): si la vivienda las pasa, `no_cumple`, con la nota «criterio a confirmar con la DOM»; las partes adosadas al deslinde no la levantan. Otra lectura (el artículo no las menciona, así que no se exigirían) queda anotada en `normativa/oguc.json` y en el README.
- `grupo` ∈ `plan_regulador`, `aprobacion_vit`.
- `veredicto` ∈ `cabe`, `cabe_con_complementos`, `cabe_sujeto_a_confirmacion`, `no_cabe`, `faltan_datos`. Sin `no_cumple` pero con algún `por_confirmar` → `cabe_sujeto_a_confirmacion`. Regla: algún `no_cumple` → `no_cabe`; si no, algún `requiere_complemento` → `cabe_con_complementos`; si no, algún `sin_dato` en un chequeo de `plan_regulador` → `faltan_datos`; si no → `cabe`.
- `geometria_falla`: polígono o línea (metros locales) para dibujar en rojo.

### Vista de demo (`GET /vista-demo`, herramienta MCP `vista_demo`)

Los cruces vivienda–lote que se pueden mostrar sin asteriscos. Entra un cruce si su veredicto es `cabe`,
`cabe_con_complementos` o `no_cabe` **y** no tiene ningún chequeo `sin_dato` ni `por_confirmar`. Quedan fuera
`faltan_datos` y `cabe_sujeto_a_confirmacion`. Es un filtro sobre el resultado de `comparar`: no cambia veredictos.

```json
{"regimen": "general", "solo_reales": false, "con_complementos": true,
 "criterio": "Solo los cruces con todos sus datos: …", "resumen": "48 cruces en 2 viviendas tipo; 107 quedaron fuera.",
 "viviendas": [{"id": "baumax-edificio-5p", "nombre": "…", "pisos": 5, "caben": 5, "no_caben": 19,
                "lotes": [{"lote": "quilpue-r02", "nombre": "…", "comuna": "Quilpué", "zona": "ZR2",
                           "region_codigo": "05", "region": "Región de Valparaíso", "ficticio": false,
                           "origen": "polígono de proyecto Minvu (geoide)", "veredicto": "cabe", "cabe": true,
                           "titular": "Cabe.", "fallas": [], "costo_complementos_uf": 0.0}]}],
 "lotes": ["…ids de todos los lotes que aparecen…"],
 "excluidos": {"total": 107, "por_motivo": {"faltan datos del lote o de la zona": 41, "…": 66},
               "detalle": [{"vit": "…", "lote": "…", "veredicto": "faltan_datos", "motivo": "…"}]}}
```

Dentro de cada vivienda los lotes van primero los que caben; las viviendas, primero las que tienen de los dos.
Una vivienda sin ningún cruce completo no aparece (hoy, las de 1 y 2 pisos: a todas les falta algún dato en
cada lote). `regimen` es uno solo («general» o «art_6_2_9»); con el art. 6.2.9 hoy no queda ninguno, porque
todos dependen de una confirmación.

## Capas DXF

`NB-LOTE`, `NB-ANTEJARDIN`, `NB-DISTANCIAMIENTO`, `NB-RASANTE`, `NB-HUELLA`, `NB-FALLA`, `NB-COTA`, `NB-NOTA`, `NB-DETALLE` (apagada). Unidades en metros. Pendiente: `NB-CONTEXTO` (entorno OSM, gris) desde `Datos.contexto_de(lote_id)`; ver arriba.
