# estudio · pasos 01–06

Motor del área de Estudios y Subcontratos: lee las cotizaciones, las lleva al código NextBrick,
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

Umbrales y pesos: `datos/config.json` (los mismos umbrales que el motor de Gaba, para comparar).

## API (`api.py`, montado en `/api/estudio`)

`GET /licitaciones` (listado), `GET /licitaciones/{id}`, `GET /licitaciones/{id}/hallazgos`, `POST /hallazgos/{id}/decision`,
`GET /licitaciones/{id}/ranking?preset=`, `POST /licitaciones/{id}/adjudicacion` (contrato de
`web/js/api.js`), más `GET /licitaciones/{id}/contexto-cad` (contrato con la extensión CAD).
Las licitaciones demo (`mirador-sanitarias` y `alto-maule-electricas`, ver `config.LICITACIONES_DEMO`) se procesan al primer request.

Diferencias con el mock, a propósito: `fuente` es el origen `{archivo, hoja, fila}` como en el
mock, y las citas `{texto, url}` van en `fuentes`. Se agregan `oferente_corto`, `partida_nombre`,
`diferencia_clp`, `cantidad_alta`, `omision`, `pilar` y, en el ranking, `posicion_ajustado`,
`por_criterio`, `por_pilar` y `pilares`.

## Enchufar otro comparador (p. ej. `detectar.py` de Gaba)

El paso 04 vive detrás de `comparar.Comparador`:

```python
def comparar(cotizaciones, itemizado, historicos, uf, config) -> tuple[Alerta, ...]
```

Un adaptador que traduzca las líneas de `Cotizacion` al formato de Gaba y sus alertas a `Alerta`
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
  http://localhost:8000/api/estudio/licitaciones/mirador-sanitarias/cotizaciones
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
ficticios: con `estudio/ejemplos/historico-precios-ejemplo.csv`, Ohmnia pasa a tener un precio
fuera de rango en luminarias LED de `alto-maule-electricas`; con
`historico-proveedores-ejemplo.csv`, la ficha de Ohmnia se vuelve hallazgo.

```bash
curl -F archivo=@estudio/ejemplos/historico-precios-ejemplo.csv \
  http://localhost:8000/api/estudio/historico/precios
```

## Estado

`repositorio.py`: decisiones, adjudicación y sinónimos aprendidos detrás de `Repositorio`. Hoy en
memoria (se pierde al reiniciar); falta la implementación Postgres (Neon, `DATABASE_URL`).

## Demo (datos sintéticos)

`uv run python estudio/demo/generar.py` regenera las dos licitaciones y la memoria de la empresa
en `datos/` (catálogo, sinónimos, `precios_historicos.csv`,
`proveedores.json`). Todo va marcado `ficticio`.

| Licitación | Especialidad · región | Oferentes | Historia |
|---|---|---|---|
| `mirador-sanitarias` | Sanitarias · 05 Valparaíso | 5 (`demo/partidas.py`) | Redes del Pacífico mide menos; Hidro Norte cobra caro la red seca |
| `alto-maule-electricas` | Eléctricas · 07 Maule | 4 (`demo/partidas_electricas.py`) | Voltamar es la más barata en papel pero mide menos conductor y enchufes y omite la malla de tierra: con el precio ajustado gana Faradio. Ohmnia cobra el tablero +159 %; Ampere duplica luminarias y trae una línea dudosa |

Tests: `uv run pytest` desde la raíz.
