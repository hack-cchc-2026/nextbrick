# estudio · pasos 01–06

Motor del área de Estudios y Subcontratos: lee las cotizaciones, las lleva al código Brickies,
las compara contra las dos verdades (los demás oferentes y lo ya pagado en UF), arma la ficha del
proveedor y pondera con los criterios del mandante. **El modelo lee e interpreta; el código
calcula.** Toda alerta y todo número sale de código determinista y lleva fuente. El agente nunca
adjudica: la persona confirma, descarta y adjudica.

| Paso | Módulo | Qué hace |
|---|---|---|
| 01 | `pipeline.recibir` | Evento de llegada `{licitacion_id, oferente, archivo, hash, recibido_en}` |
| 02 | `lectura` | Excel/CSV → líneas; encabezado por heurística, sin modelo (si no aparece, 422 con las columnas esperadas); clasifica partida, subtotal, recargo, global; valida cantidad × P.U. y el neto |
| 03 | `normaliza` | Código `NB-SISTEMA-MATERIAL-DIMENSION`: código declarado → diccionario → dudosa para una persona (en cotizaciones subidas, el modelo puede sugerir un código que la persona confirma) |
| 04 | `comparar`, `ajuste` | Cantidad baja/alta (±25 % vs. mediana de los otros), omisión, global sin desglose, precio fuera de rango (±35 % vs. mediana histórica en UF); precio ajustado |
| 05 | `proveedores` | Ficha por RUT: PPC (ref. 80 %), CNC, contratos (aumento, atraso), accidentabilidad, F30-1, residuos |
| 06 | `ponderar` | Presets `precio`, `equilibrado`, `cumplimiento` sobre 4 criterios; debajo, pilares CChC |

Umbrales y pesos: `datos/config.json` (los mismos umbrales que el comparador externo, para poder contrastar resultados).

## API (`api.py`, montado en `/api/estudio`)

`GET /licitaciones` (listado), `GET /licitaciones/{id}`, `GET /licitaciones/{id}/hallazgos`, `POST /hallazgos/{id}/decision`,
`GET /licitaciones/{id}/ranking?preset=`, `POST /licitaciones/{id}/adjudicacion` (contrato de
`web/js/api.js`), más `GET /licitaciones/{id}/contexto-cad` (contrato con la extensión CAD).
Al arrancar se siembran solas las 4 obras base de la demo (`obras_base.py`, carpetas
`ejemplos/obras-base/*`): `base-aeropuerto-el-tepual`, `base-materiales-cet-copiapo`,
`base-cubiertas-rancagua` y `lota-807-respaldo`. `GET /demo/obras-base` dice cuáles existen y
`POST /demo/obras-base` crea las que falten. «Limpiar demo» es `GET/POST /demo/reiniciar`
(`reinicio_total.py`): vista previa y ejecución; deja las obras base en `inicial` y borra lo
creado durante la demo, incluida la licitación de Lota que llega por correo.

Diferencias con el mock, a propósito: `fuente` es el origen `{archivo, hoja, fila}` como en el
mock, y las citas `{texto, url}` van en `fuentes`. Se agregan `oferente_corto`, `partida_nombre`,
`diferencia_clp`, `cantidad_alta`, `omision`, `pilar` y, en el ranking, `posicion_ajustado`,
`por_criterio`, `por_pilar` y `pilares`.

## Enchufar otro comparador (p. ej. un comparador externo)

El paso 04 vive detrás de `comparar.Comparador`:

```python
def comparar(cotizaciones, itemizado, historicos, uf, config) -> tuple[Alerta, ...]
```

Un adaptador que traduzca las líneas de `Cotizacion` al formato del comparador externo y sus alertas a `Alerta`
se pasa como `procesar(carpeta, recursos, uf, comparador=adaptador)`. Ajuste, ficha, ranking y API
no cambian.

## Modelo (opcional)

**Principio: el modelo solo donde aporta criterio o lenguaje; el dato crudo lo procesa código.**
Usan modelo: el agente con herramientas (`agente*.py`), la redacción del borrador de consulta
(`consultas.py`), la lectura de un PDF de cotización sin tabla (`lectura_pdf.py`), el resumen de la
respuesta del oferente (`respuesta_oferente.py`) y la sugerencia de código para una línea dudosa de
una cotización subida (`interprete.py`: a lo más 20 por archivo, nunca se aplica sola). No usan
modelo: el encabezado de Excel/CSV, la carga del histórico y el armado de las licitaciones demo; son
datos estructurados o nuestros, y el código es gratis, repetible y auditable.

Todas las llamadas al modelo pasan por `llm.py` (salida estructurada). El proveedor se elige con
`LLM_PROVIDER` (`anthropic` | `openai`); si no viene, el primero con clave: `ANTHROPIC_API_KEY`
(`claude-opus-5-5`) o `OPENAI_API_KEY` (modelo en `OPENAI_MODEL`, por defecto `gpt-6.3-astra`).
Sin clave, o si la llamada falla o el modelo se niega, la línea queda dudosa para una persona. La demo se arma siempre sin modelo.

Tope de gasto (`gasto.py`; la app es pública): cada llamada real reserva un cupo del día (UTC) en
el repositorio (tabla `estudio_llm_uso`, global entre instancias); el tope es
`LLM_MAX_LLAMADAS_DIA` (por defecto 200) y, al pasarlo, se sigue sin modelo. Las respuestas ya
pagadas se guardan (`estudio_llm_respuestas`) y los borradores de consulta escritos por el modelo
también (`estudio_consultas`; `reiniciar` no los borra). `/consulta` acepta 10 pedidos por minuto
por IP (en memoria de cada instancia; 429 al pasarse). `/api/salud` muestra `llm_llamadas_hoy` y
`llm_tope_dia`.

Costo (`costo.py`): cada llamada real (también los turnos del agente) suma los tokens que informa
el proveedor en `usage` a la tabla `estudio_llm_tokens` (por día UTC y modelo, UPSERT atómico; en
memoria sin Postgres). `entrada` son los tokens de entrada a precio completo, `cacheados` los
leídos de la caché del proveedor y `salida` los de salida (en OpenAI incluye razonamiento).
`/api/salud` suma `llm_tokens_hoy` (`entrada`, `salida`, `cacheados`, `por_modelo`),
`llm_costo_hoy_usd` y `llm_costo_total_usd` (desde que hay registro). El código no trae precios:
mientras no se configuren, los dos costos son `null` y salud agrega
`"costo": "sin precio configurado"`. Para configurarlos, en USD por millón de tokens según la
página de precios del proveedor para el modelo en uso:

```bash
LLM_PRECIO_ENTRADA_USD_MTOK=...   # entrada
LLM_PRECIO_SALIDA_USD_MTOK=...    # salida
LLM_PRECIO_CACHE_USD_MTOK=...     # opcional; sin él, los cacheados se cobran como entrada
```

Valen para todos los modelos (sirve mientras se use uno). Para precios distintos por modelo, se
agregan en `PRECIOS_POR_MODELO` de `costo.py`; las variables mandan sobre esa tabla. Es una
estimación: el número oficial está en el panel de uso del proveedor.

## Condiciones comerciales

`GET /api/estudio/licitaciones/{id}/condiciones`: cuadro por oferente con plazo de ejecución,
validez (días y fecha en que vence), forma de pago, anticipo, retención, boleta de garantía,
reajuste (UF/IPC/ninguno), IVA y exclusiones, cada dato con su texto y su celda o página. Lo lee
el código (`condiciones.py`) de las notas de la planilla y del texto del PDF; la prosa que ningún
patrón entiende queda en `exclusiones_texto` (`interpretado_por: "texto"`) y, al subir una
cotización con modelo, la interpreta `condiciones_modelo.py`. Suma cuatro hallazgos
(`condiciones_hallazgos.py`, sin tocar el ranking): `exclusion`, `validez_corta`, `anticipo_alto`
y `plazo_mayor`; umbrales en `config.json` → `condiciones`, plazo y fecha de adjudicación probable
en `licitacion.json` (`plazo_dias`, `adjudicacion_probable`). También van en la hoja
«Condiciones» del Excel, en una sección del informe PDF y en la herramienta
`condiciones_comerciales` del agente.

## Subir una cotización desde la web

`POST /api/estudio/licitaciones/{id}/cotizaciones` (multipart: `archivo` xlsx/csv/pdf de hasta 5 MB
y `oferente`). La lee con el mismo camino que la demo (`subida.py` → `pipeline.leer_y_normalizar`),
la suma a la licitación (si el oferente ya existe, reemplaza su cotización) y corre el agente de
nuevo. Lo leído se guarda en `estudio_cotizaciones_subidas` (o en memoria); `reiniciar` lo borra.
400 si falta algo o el formato no sirve, 413 si pesa más de 5 MB, 422 si no trae tabla de precios
(o es un PDF sin tabla y no hay modelo), 429 sobre 3 por minuto por IP. Ejemplo ficticio para
probar: `estudio/ejemplos/cotizacion-ejemplo.csv`.

```bash
curl -F oferente="Montajes Quebrada Verde" -F archivo=@estudio/ejemplos/cotizacion-ejemplo.csv \
  http://localhost:8000/api/estudio/licitaciones/lota-807-respaldo/cotizaciones
```

## Recibir cotizaciones por correo

Detalle completo (formatos, ruteo, proveedores y cómo probarlo) en [`docs/correo.md`](../docs/correo.md). En producción el correo entra por CloudMailin.

Módulos `ingesta_correo.py` (ruteo y carga), `ingesta_bandeja.py` (tabla `estudio_ingesta_correos`
o memoria) e `ingesta_api.py` (rutas). Cada adjunto pasa por `carga_cotizacion.cargar`, el mismo
camino de `POST /cotizaciones`; el agente corre una vez por correo.

- `POST /api/estudio/ingesta/correo`: webhook de correo entrante. Exige la variable
  `INGESTA_SECRETO`: sin ella responde **503** ("Ingesta no configurada"); con ella, el secreto va
  en la cabecera `X-Ingesta-Secreto` o como contraseña de HTTP Basic (`https://x:SECRETO@host/...`,
  para proveedores que no permiten cabeceras). Si no calza: **401**. 20 correos por minuto por IP.
  Cuerpo JSON propio:
  `{de, para?, asunto, texto?, fecha?, id_mensaje?, adjuntos: [{nombre, tipo, contenido_base64}]}`
  (máx. 10 adjuntos, 5 MB cada uno). También acepta tal cual el JSON de **CloudMailin**
  («JSON Normalized», el de producción) y el de **Postmark Inbound** (se reconocen por sus claves
  o se fuerza con `?proveedor=propio|postmark|cloudmailin`). Responde 200 con el registro de la bandeja
  aunque el correo no se haya podido rutear (así el proveedor no reintenta); con el mismo
  `id_mensaje` devuelve el registro existente (`duplicado: true`) sin volver a cargar.
- Licitación: `[NB:<id>]` en el asunto (p. ej. `[NB:lota-807-respaldo]`) o la dirección
  `cotizaciones+<id>@tu-dominio`. Oferente: el remitente comparado con los oferentes que ya
  cotizaron (por nombre o dominio, p. ej. `@hidronorte.cl` → "Hidro Norte"); si no calza, el
  nombre del remitente o su dominio. Adjuntos que no son xlsx/csv/pdf (firmas, logos) se omiten.
  Varios adjuntos del mismo oferente: cada uno reemplaza al anterior (queda el último).
- `GET /api/estudio/ingesta/bandeja`: los últimos 100 correos con `estado` (`procesado`,
  `sin_licitacion`, `sin_adjunto`, `error`), `motivo`, licitación, oferente y resumen por adjunto.
  No se guarda el cuerpo del correo ni más datos personales que el remitente; los archivos solo se
  guardan mientras el correo espera asignación y se borran al procesarse.
- `POST /api/estudio/ingesta/bandeja/{id}/asignar` con `{licitacion_id, oferente, autor?}`: la
  persona rutea un correo `sin_licitacion` o `error` y se procesa (404 si no existe, 409 si ya se
  procesó, 3 por minuto por IP). Cada correo y cada asignación quedan en la auditoría
  (`ingesta_correo`, `asignar_correo`).

Conectar un proveedor (después de definir `INGESTA_SECRETO` en el entorno):
- **CloudMailin** (producción): pasos en [`docs/correo.md`](../docs/correo.md).
- **Postmark**: Inbound stream → webhook URL `https://ingesta:<SECRETO>@<host>/api/estudio/ingesta/correo`.
- **SendGrid Inbound Parse / Mailgun / Cloudflare Email Workers**: envían otro formato; poner un
  Worker o función chica que traduzca al JSON propio y llame al webhook con `X-Ingesta-Secreto`.
- Pedir a los oferentes que respondan con el código `[NB:<id>]` en el asunto, o darles la
  dirección `cotizaciones+<id>@...` (alias con "+" del buzón que recibe el proveedor).

```bash
curl -X POST http://localhost:8000/api/estudio/ingesta/correo \
  -H "X-Ingesta-Secreto: $INGESTA_SECRETO" -H "Content-Type: application/json" \
  -d "{\"de\": \"Montajes Quebrada Verde <ventas@quebradaverde.cl>\",
       \"asunto\": \"Cotización [NB:lota-807-respaldo]\",
       \"adjuntos\": [{\"nombre\": \"cotizacion.csv\", \"tipo\": \"text/csv\",
         \"contenido_base64\": \"$(base64 < estudio/ejemplos/cotizacion-ejemplo.csv | tr -d '\n')\"}]}"
```

## Cargar el histórico real de la empresa

La «memoria» del producto: lo que la constructora ya pagó y cómo le fue con cada proveedor.
Módulos `historico_*.py`; se guarda en `estudio_historico_precios`, `estudio_historico_proveedores`
y `estudio_historico_estado` (o en memoria). `reiniciar` de una licitación no lo borra.

- `POST /api/estudio/historico/precios?modo=sumar|reemplazar` (multipart `archivo`, csv/xlsx, máx.
  4 MB, 5000 filas). Columnas: fecha, región (`07`, `VII`, `Maule`, `RM`), descripción y/o código
  NB, unidad, precio unitario en UF (`precio unitario uf`) o en pesos (`precio unitario`, con
  `moneda` UF/CLP opcional); RUT del proveedor y obra opcionales. Cada descripción pasa por la
  misma normalización del motor; los pesos se pasan a UF con la UF del día (`uf_aproximada`).
  Responde `{modo, filas_leidas, filas_cargadas, precios_nuevos, filas_dudosas[], n_filas_dudosas,
  codigos_nuevos_cubiertos[], uf_aproximada, uf_usada}`. Un mismo contrato subido dos veces no
  cuenta doble.
- `POST /api/estudio/historico/proveedores?modo=...`: una fila por contrato cerrado: RUT, razón
  social, obra, aumento de obra %, atraso en días, PPC y semanas (opcionales). Solo se guardan RUT
  y razón social de la empresa; otras columnas se ignoran.
- `GET /api/estudio/historico`: resumen (registros por código y región, demo vs. cargado,
  proveedores con su origen).
- `DELETE /api/estudio/historico/cargado`: borra lo cargado y vuelve a la demo.

`sumar` (por defecto) agrega al histórico de demo; `reemplazar` deja solo lo cargado (para ese
tipo). 400 si el archivo o el modo no sirven, 413 sobre 4 MB, 422 si no hay encabezado o ninguna
fila se pudo cargar (no cambia nada), 429 sobre 5 escrituras por minuto por IP. Ejemplos
ficticios: `estudio/ejemplos/historico-precios-ejemplo.csv` y `historico-proveedores-ejemplo.csv`.
Están pensados para la licitación ficticia `alto-maule-electricas` (solo existe en los tests, la
app no la carga): con el primero, Ohmnia pasa a tener un precio fuera de rango en luminarias LED;
con el segundo, su ficha se vuelve hallazgo.

```bash
curl -F archivo=@estudio/ejemplos/historico-precios-ejemplo.csv \
  http://localhost:8000/api/estudio/historico/precios
```

## Catálogo de partidas administrable

El catálogo base (`datos/catalogo.json`, con `especialidad` por partida) no se toca: la empresa
agrega partidas o ajusta nombres por API y los cambios se guardan en `estudio_catalogo_partidas`
(o en memoria). Módulos `catalogo*.py` y `api_catalogo.py`. Desde que se guarda, una partida
agregada (y su nombre y sinónimos) se usa al normalizar cotizaciones subidas o por correo,
itemizados de licitaciones creadas e histórico cargado; las licitaciones demo se procesan con el
catálogo base y no cambian. Cada cambio queda en la auditoría; escrituras: máx. 10 por minuto por IP.

- `GET /api/estudio/catalogo?especialidad=&q=` → `{partidas: [{codigo, nombre, unidad,
  especialidad, origen: base|agregada, n_sinonimos, tiene_historico, referencia_publica, autor,
  actualizado_en}], total, especialidades, unidades_validas, persistencia}`.
- `POST /api/estudio/catalogo` con `{codigo?, nombre, unidad, especialidad, sinonimos?, autor?}` →
  201. Sin código se genera `NB-<ESP>-<MAT>-<NNN>`: ESP es la abreviatura de la especialidad en
  `config.json` (`catalogo.abreviaturas_especialidad`) o sus 3 primeras letras; MAT, las 3 primeras
  letras de la primera palabra significativa del nombre; NNN, la primera medida del nombre (3
  dígitos) o 000, y si ya existe el siguiente libre («Porcelanato 60x60 piso», terminaciones →
  `NB-TER-POR-060`). La unidad se valida contra `catalogo.unidades_validas` (`ml` se guarda como
  `m`, igual que al leer cotizaciones). 422 datos inválidos, 409 código repetido.
- `PATCH /api/estudio/catalogo/{codigo}` con `{nombre?, unidad?}`: las base solo cambian el nombre
  visible (403 si se cambia su unidad); una agregada en uso no cambia de unidad (409).
- `DELETE /api/estudio/catalogo/{codigo}`: solo agregadas sin líneas, itemizados ni histórico que
  la usen; si no, 409 con `usos: {lineas, itemizados, historico}`. Base: 403.
- `POST /api/estudio/catalogo/importar` (multipart `archivo`, csv/xlsx, máx. 500 filas): columnas
  código (opcional), nombre, unidad, especialidad y sinónimos separados por `;`. Un código o
  nombre ya existente se actualiza; el resto se agrega → `{agregadas, actualizadas,
  sinonimos_agregados, codigos_agregados, codigos_actualizados, dudosas: [{fila, motivo}],
  n_dudosas}`.

```bash
curl -X POST http://localhost:8000/api/estudio/catalogo -H 'Content-Type: application/json' \
  -d '{"nombre": "Porcelanato 60x60 piso", "unidad": "m2", "especialidad": "terminaciones",
       "sinonimos": ["Porcelanato rectificado 60x60 piso baños"]}'
```

## Estado

`repositorio.py`: decisiones, adjudicación, licitaciones creadas y sinónimos aprendidos detrás de
`Repositorio`. `repositorio_factory.py` elige: con `DATABASE_URL` usa Postgres
(`repositorio_pg.py`, Neon en producción); sin ella, memoria (se pierde al reiniciar).

## Demo

La app parte solo de obras reales:

- Las 4 obras base (`ejemplos/obras-base/*`): tres licitaciones reales de Mercado Público
  (`base-aeropuerto-el-tepual`, `base-materiales-cet-copiapo`, `base-cubiertas-rancagua`) y
  `lota-807-respaldo`, el respaldo de la licitación de Lota (3017-14-LE26) con sus 6
  cotizaciones, por si falla el correo en vivo. Se siembran solas al arrancar y «Limpiar demo»
  las deja en `inicial`, nunca las borra.
- La licitación de Lota real, que se crea en vivo al mandar un correo con `[NB:nueva]` en el
  asunto (id fijo `licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`). «Limpiar demo» la
  borra para poder mandarla otra vez. Guion en
  [`ejemplos/obra-lota/correo-demo/GUION-CORREO.md`](ejemplos/obra-lota/correo-demo/GUION-CORREO.md).

Producción no procesa licitaciones de carpeta (`config.LICITACIONES_PRODUCCION = ()`).

Las licitaciones ficticias (`mirador-sanitarias` y `alto-maule-electricas`, en `demo/`, y
Conjunto Los Coigües y el kit de `ejemplos/`) quedan en el repo solo para los tests y la
extensión CAD; la app no las carga. `uv run python estudio/demo/generar.py` regenera las dos
de `demo/` y la memoria de la empresa en `datos/` (catálogo, sinónimos,
`precios_historicos.csv`, `proveedores.json`). Todo va marcado `ficticio`.

| Licitación (ficticia, solo tests) | Especialidad · región | Oferentes | Historia |
|---|---|---|---|
| `mirador-sanitarias` | Sanitarias · 05 Valparaíso | 5 (`demo/partidas.py`) | Redes del Pacífico mide menos; Hidro Norte cobra caro la red seca |
| `alto-maule-electricas` | Eléctricas · 07 Maule | 4 (`demo/partidas_electricas.py`) | Voltamar es la más barata en papel pero mide menos conductor y enchufes y omite la malla de tierra: con el precio ajustado gana Faradio. Ohmnia cobra el tablero +159 %; Ampere duplica luminarias y trae una línea dudosa |

Tests: `uv run pytest` desde la raíz.
