# Ejemplos de la API del motor CAD (`/api/cad`)

Respuestas reales del motor con los datos de `cad/data`, para construir la web sin levantar el motor. Se regeneran con:

```bash
cd cad && uv run nextbrick-cad ejemplos --salida ejemplos
```

Los ejemplos usan la VIT `baumax-pequeno-condominio-3p` y el lote `el-quisco-01` (el primer par donde la norma general y el art. 6.2.9 dan veredictos distintos). Los precios de los complementos son ficticios (de ejemplo): mientras lo sean, cada costo viene con `precios_ficticios: true` y la web debe mostrar la etiqueta «precios de ejemplo (ficticios)».

Todas las rutas van bajo `/api/cad`. Errores: id desconocido → 404; pedido inválido → 422 (con `detail` en palabras); datos mal formados → 500.

## Palabras que conviene saber

- **VIT**: vivienda industrializada tipo, aprobada por el Minvu; se repite sin volver a aprobarla.
- **Régimen**: con qué reglas se revisa. «general» = plan regulador de la comuna + OGUC; «art_6_2_9» = densificación predial (OGUC art. 6.2.9), con reglas propias.
- **Veredicto**: `cabe`, `cabe_con_complementos` (cabe si se agrega, p. ej., aislación), `cabe_sujeto_a_confirmacion` (cabe, pero algo lo tiene que confirmar la Dirección de Obras), `faltan_datos` o `no_cabe`.
- **Emplazamiento**: dónde queda la vivienda en el lote: `x`, `y` (metros, del (0,0) de la huella) y `rotacion_grados` (giro antihorario; cualquier ángulo).

## VIT disponibles — `GET /api/cad/vit`

Lista las viviendas industrializadas tipo (VIT) que el motor conoce.

Ejemplo: [`vit.json`](vit.json)

Pedido:

```http
GET /api/cad/vit
```

Respuesta:

| campo | qué es |
|---|---|
| `id` | identificador para los otros endpoints |
| `nombre, fabricante` | cómo se llama y quién la hace |
| `pisos, altura_total_m, unidades` | pisos, alto total (m) y viviendas que tiene |
| `huella_m` | [ancho, fondo] de la huella en metros |
| `sup_edificada_total_m2` | superficie construida total |
| `ficticio` | true si es un dato de prueba |

## Lotes disponibles — `GET /api/cad/lotes`

Lista los lotes de ejemplo (dibujados dentro de zonas reales de planes reguladores).

Ejemplo: [`lotes.json`](lotes.json)

Pedido:

```http
GET /api/cad/lotes
```

Respuesta:

| campo | qué es |
|---|---|
| `id` | identificador |
| `nombre, comuna, region_codigo, zona` | dónde está y en qué zona del plan regulador |
| `centro` | [lon, lat] aproximado |
| `ancho_calle_m` | ancho de la calle del frente |
| `ficticio` | true si el lote (o parte de sus datos) es inventado |
| `historia` | para qué sirve este lote en la demo |

## Un lote con su zona — `GET /api/cad/lotes/{id}`

El lote completo y las normas de la zona del plan regulador donde cae.

Ejemplo: [`lote.json`](lote.json)

Pedido:

```http
GET /api/cad/lotes/el-quisco-01
```

Respuesta:

| campo | qué es |
|---|---|
| `lote` | polígono (metros), frente, calle, suelo, servicios sanitarios, altitud… |
| `zona` | normas de la zona: antejardín, distanciamiento, COS, CC, altura, densidad, subdivisión mínima, con su fuente |
| `historia` | la historia del lote en la demo |

## Verificar (norma general) — `POST /api/cad/verificar`

¿Cabe esta VIT en este lote con el plan regulador y la OGUC? Devuelve el veredicto, cada chequeo en palabras y los planos. Con `emplazamiento` se prueba una posición dada (cualquier ángulo); sin él, el motor busca la mejor.

Ejemplo: [`verificar-general.json`](verificar-general.json)

Pedido:

```http
POST /api/cad/verificar
Content-Type: application/json

{"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "regimen": "general"}
```

Cuerpo:

| campo | qué es |
|---|---|
| `vit, lote` | ids (obligatorios) |
| `regimen` | «general» (plan regulador + OGUC), «art_6_2_9» (densificación predial) o «ambos» |
| `emplazamiento` | opcional: {x, y, rotacion_grados} — dónde va el (0,0) de la huella y cuánto gira |
| `modo_distanciamiento` | «por_fachada» (mira qué fachadas tienen ventanas) o «conservador» |
| `incluir_verdes` | agrega alternativas más verdes opcionales |
| `svg / isometrico` | incluir la planta (y la vista 3D) en la respuesta; por omisión, sí |

Respuesta:

| campo | qué es |
|---|---|
| `veredicto` | cabe · cabe_con_complementos · cabe_sujeto_a_confirmacion · faltan_datos · no_cabe |
| `chequeos[]` | un chequeo por norma: `id`, `titulo`, `frase` (en palabras), `estado` (cumple, no_cumple, requiere_complemento, sin_dato, por_confirmar), `valor` y `limite` (con `unidad`), `fuente` {texto, url} y `geometria_falla` (GeoJSON en metros del lote, si falla) |
| `emplazamiento` | dónde quedó la vivienda: `huella` (polígono), `origen` [x, y] y `rotacion_grados` (para volver a pedir la misma posición), `retiros_m` por lado, `adosamientos` y `area_edificable` |
| `fichas[]` | complementos que el lote le agrega a la VIT (térmico, fundación, sanitario…), con alternativas, partidas y costo en UF |
| `costo_complementos_uf / _clp` | suma de la alternativa más barata de cada ficha (null si falta algún precio) |
| `precios_ficticios / etiqueta_precios` | true y «precios de ejemplo (ficticios)» mientras se usen los precios de ejemplo: la web debe mostrar esa etiqueta junto a cada costo |
| `cantidades_estimadas` | qué cantidades se estimaron con un supuesto (ver `supuesto` en cada partida) |
| `fuente_precios` | de dónde salieron los precios: `origen` (`archivo`, `url` o `estudio`), `ruta` y `codigos_de_respaldo` (códigos que el estudio no trae, tomados del archivo de ejemplo) |
| `observaciones` | notas del motor en palabras (qué se supuso, qué falta) |
| `svg / svg_isometrico` | la planta con cortes y chequeos, y la vista 3D, como texto SVG listo para insertar (escalan con el contenedor; colores de texto por `currentColor`) |
| `lote_poligono, lote_frente_arista, ancho_calle_m` | geometría del lote para dibujarlo en la web |

## Verificar (art. 6.2.9) — `POST /api/cad/verificar`

Lo mismo con el régimen de densificación predial (art. 6.2.9 de la OGUC): antejardín y distanciamientos menores, adosamiento, tope de pisos, y condiciones propias del artículo.

Ejemplo: [`verificar-art_6_2_9.json`](verificar-art_6_2_9.json)

Pedido:

```http
POST /api/cad/verificar
Content-Type: application/json

{"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "regimen": "art_6_2_9"}
```

Respuesta:

| campo | qué es |
|---|---|
| `veredicto` | cabe · cabe_con_complementos · cabe_sujeto_a_confirmacion · faltan_datos · no_cabe |
| `chequeos[]` | un chequeo por norma: `id`, `titulo`, `frase` (en palabras), `estado` (cumple, no_cumple, requiere_complemento, sin_dato, por_confirmar), `valor` y `limite` (con `unidad`), `fuente` {texto, url} y `geometria_falla` (GeoJSON en metros del lote, si falla) |
| `emplazamiento` | dónde quedó la vivienda: `huella` (polígono), `origen` [x, y] y `rotacion_grados` (para volver a pedir la misma posición), `retiros_m` por lado, `adosamientos` y `area_edificable` |
| `fichas[]` | complementos que el lote le agrega a la VIT (térmico, fundación, sanitario…), con alternativas, partidas y costo en UF |
| `costo_complementos_uf / _clp` | suma de la alternativa más barata de cada ficha (null si falta algún precio) |
| `precios_ficticios / etiqueta_precios` | true y «precios de ejemplo (ficticios)» mientras se usen los precios de ejemplo: la web debe mostrar esa etiqueta junto a cada costo |
| `cantidades_estimadas` | qué cantidades se estimaron con un supuesto (ver `supuesto` en cada partida) |
| `fuente_precios` | de dónde salieron los precios: `origen` (`archivo`, `url` o `estudio`), `ruta` y `codigos_de_respaldo` (códigos que el estudio no trae, tomados del archivo de ejemplo) |
| `observaciones` | notas del motor en palabras (qué se supuso, qué falta) |
| `svg / svg_isometrico` | la planta con cortes y chequeos, y la vista 3D, como texto SVG listo para insertar (escalan con el contenedor; colores de texto por `currentColor`) |
| `lote_poligono, lote_frente_arista, ancho_calle_m` | geometría del lote para dibujarlo en la web |
| `condiciones_regimen[]` | condiciones del art. 6.2.9 (uso, tamaño del predio, viviendas, patio, beneficiarios, financiamiento…), cada una con estado |
| `no_aplican[]` | normas del plan regulador que este régimen deja fuera, con el motivo |

## Verificar con los dos regímenes — `POST /api/cad/verificar`

Los dos regímenes lado a lado y una frase que los compara.

Ejemplo: [`verificar-ambos.json`](verificar-ambos.json)

Pedido:

```http
POST /api/cad/verificar
Content-Type: application/json

{"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "regimen": "ambos"}
```

Respuesta:

| campo | qué es |
|---|---|
| `veredictos` | {general, art_6_2_9} |
| `comparacion` | frase en palabras: qué cambia entre uno y otro |
| `general, art_6_2_9` | cada uno con la misma forma que la respuesta de un régimen (incluye svg) |

## Sugerir dónde ponerla — `POST /api/cad/emplazar/sugerir`

Hasta `n` posiciones distintas donde la VIT cabe, ya verificadas y ordenadas (mejor veredicto, menos cosas por confirmar, la posición más simple primero).

Ejemplo: [`emplazar-sugerir.json`](emplazar-sugerir.json)

Pedido:

```http
POST /api/cad/emplazar/sugerir
Content-Type: application/json

{"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "regimen": "ambos", "n": 3}
```

Cuerpo:

| campo | qué es |
|---|---|
| `vit, lote` | ids |
| `regimen` | «general», «art_6_2_9» o «ambos» (una lista por régimen) |
| `n` | cuántas posiciones, de 1 a 20 (por omisión 5) |

Respuesta:

| campo | qué es |
|---|---|
| `sugerencias[]` | cada una con `rango`, `emplazamiento` {x, y, rotacion_grados} (mándelo a /verificar para ver el plano), `descripcion` en palabras, `veredicto`, `por_confirmar`, `patio_m2`, `retiros_m`, `adosada` y `huella` |
| `veredicto_automatico` | lo que da /verificar sin emplazamiento |
| `revisadas` | cuántas posiciones se probaron |
| `nota` | si no cabe en ninguna: por qué |

## La misma VIT en varios lotes — `POST /api/cad/comparar`

¿En cuál de estos lotes me conviene poner esta VIT? Semáforo, puntaje y costo por lote.

Ejemplo: [`comparar.json`](comparar.json)

Pedido:

```http
POST /api/cad/comparar
Content-Type: application/json

{"vit": "baumax-pequeno-condominio-3p", "regimen": "ambos"}
```

Cuerpo:

| campo | qué es |
|---|---|
| `vit` | id |
| `lotes` | ids (opcional: por omisión, todos) |
| `regimen` | «general», «art_6_2_9» o «ambos» (elige el mejor régimen por lote) |
| `pesos` | opcional: pesos del mandante para el puntaje |

Respuesta:

| campo | qué es |
|---|---|
| `filas[]` | un lote por fila, del mejor al peor: `semaforo`, `veredicto`, `puntaje` (0 a 100) y `detalle_puntaje`, `no_cumple`, `por_confirmar`, `sin_dato`, `fichas` con su costo, `retiros_m`; con «ambos», además `mejor_regimen`, `veredictos` y `comparacion` |
| `formula, pesos` | cómo se calcula el puntaje y con qué pesos del mandante |
| `notas, pilares_sin_indicador` | advertencias del puntaje en palabras |

## ¿En qué zonas cabe? — `GET /api/cad/zonas/buscar`

Búsqueda al revés: para un lote rectangular supuesto, en qué zonas de los planes reguladores cargados cabe la VIT.

Ejemplo: [`zonas-buscar.json`](zonas-buscar.json)

Pedido:

```http
GET /api/cad/zonas/buscar?vit=baumax-pequeno-condominio-3p&superficie_m2=500&regimen=general
```

Parámetros:

| parámetro | qué es |
|---|---|
| `vit` | id |
| `superficie_m2` | m² del lote supuesto (proporción 1:2), o bien frente_m y fondo_m |
| `regimen` | «general» o «art_6_2_9» |
| `comuna` | opcional: solo esa comuna |
| `incluir_no_cabe` | incluir también las zonas donde no cabe |

Respuesta:

| campo | qué es |
|---|---|
| `lote_supuesto` | frente, fondo y superficie que se supusieron |
| `resultados[]` | una zona por fila: `comuna`, `zona`, `semaforo`, `veredicto` y por qué |
| `zonas_revisadas` | cuántas zonas se revisaron |

## Otros endpoints

| método | ruta | qué hace |
|---|---|---|
| GET | `/api/cad/svg?vit=&lote=&regimen=&vista=planta|isometrica` | el SVG solo (image/svg+xml), para usar en un <img> |
| GET | `/api/cad/dxf?vit=&lote=&regimen=` | descarga el DXF por capas para abrir en AutoCAD, BricsCAD o LibreCAD |
| GET | `/api/cad/casos` | los casos reales calculados a mano contra el motor (OK / DIFIERE) |
| GET | `/api/cad/demo` | galería HTML de todas las VIT × lotes; pide los planos a esta misma API |

Para probar desde la terminal (con la API corriendo):

```bash
curl -s -X POST localhost:8000/api/cad/verificar -H 'Content-Type: application/json' \
  -d '{"vit": "baumax-pequeno-condominio-3p", "lote": "el-quisco-01", "regimen": "ambos", "svg": false}'
```
