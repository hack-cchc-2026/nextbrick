# Contratos de la API del estudio

<!-- Generado por scripts/contratos.py desde el OpenAPI. No editar a mano: edita estudio/src/nextbrick_estudio/contratos_rutas.py y regenera. -->

Cómo usar `/api/estudio` sin leer el código, en el orden del flujo: crear la licitación, recibir cotizaciones, revisar hallazgos, consultar al oferente, adjudicar, informe y cierre.

- **Swagger interactivo:** [`/api/estudio/docs`](https://nextbrick-tawny.vercel.app/api/estudio/docs) · OpenAPI: [`/api/estudio/openapi.json`](https://nextbrick-tawny.vercel.app/api/estudio/openapi.json) · toda la app (estudio, cad, salud): [`/api/docs`](https://nextbrick-tawny.vercel.app/api/docs)
- **Base:** `export API=https://nextbrick-tawny.vercel.app` (o `http://127.0.0.1:8000` en local).
- **Errores:** siempre JSON `{"detail": "mensaje en español"}` (en 422 de validación, `detail` es la lista de campos de FastAPI). 429 trae `Retry-After: 60`.
- **Autor:** las acciones que escriben aceptan `autor` (en el cuerpo o en la cabecera `X-Autor`) y dejan un evento en la auditoría.
- **Ejemplos:** respuestas reales de la demo en memoria, recortadas (listas a 2 elementos, textos largos cortados). Regenerar: `uv run python scripts/contratos.py --ejemplos`.
- **Ruta nueva:** dale resumen y área en `contratos_rutas.py` (o `summary=` y `tags=` en el decorador); `tests/test_contratos_api.py` lo exige.

## 1. Crear la licitación

### Listar licitaciones

`GET /api/estudio/licitaciones`

Las licitaciones de demo (`demo: true`) y las creadas, con su estado. Cada fila trae `origen`: de dónde vino (`correo`, `web` subida en la app, `api` creada por un script, `ejemplo` datos de demostración: las demo, el kit y obra-coigues). `cotizaciones_por_origen`: cuántas cotizaciones vigentes llegaron por cada origen, solo los que aparecen (p. ej. `{"correo": 2, "web": 3}`; `{}` sin cotizaciones).

- **Entrada:** nada
- **Salida (200):** lista de objetos con `adjudicada`, `comuna`, `creada_en`, `criterio_mandante`, `demo`, `dias_para_cierre`, `especialidad`, `estado`, `fecha_cierre`, `ficticio`, `id`, `invitados_pendientes`…

```bash
curl -s "$API/api/estudio/licitaciones"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "adjudicada": false,
    "comuna": "Valparaíso",
    "creada_en": null,
    "criterio_mandante": "equilibrado",
    "demo": true,
    "dias_para_cierre": 7,
    "especialidad": "Instalaciones sanitarias",
    "estado": "abierta",
    "fecha_cierre": "2026-12-26T18:00:00-03:00",
    "ficticio": true,
    "id": "mirador-sanitarias",
    "invitados_pendientes": 1,
    "n_cotizaciones": 5,
    "nombre": "Sanitarias",
    "obra": "Mirador del Puerto",
    "partidas": 15,
    "partidas_dudosas": 0,
    "region": "05"
  },
  {
    "adjudicada": false,
    "comuna": "Talca",
    "creada_en": null,
    "criterio_mandante": "equilibrado",
    "demo": true,
    "dias_para_cierre": 7,
    "especialidad": "Instalaciones eléctricas",
    "estado": "abierta",
    "fecha_cierre": "2026-12-26T18:00:00-03:00",
    "ficticio": true,
    "id": "alto-maule-electricas",
    "invitados_pendientes": 1,
    "n_cotizaciones": 4,
    "nombre": "Eléctricas",
    "obra": "Alto Maule",
    "partidas": 15,
    "partidas_dudosas": 0,
    "region": "07"
  }
]
```

</details>

### Crear una licitación con su itemizado

`POST /api/estudio/licitaciones`

Multipart: `nombre`, `obra`, `region` (01-16; también acepta «RM», «XIII» o el nombre, y guarda el código), `especialidad`, `criterio_mandante` (precio, equilibrado, cumplimiento o integral) e `itemizado` (xlsx o csv: código o descripción, unidad y cantidad; máx. 4 MB y 500 partidas). El itemizado se normaliza sin modelo; las partidas sin código confiable quedan dudosas. `origen` opcional: `web` (por omisión), `api` o `ejemplo` (`correo` lo pone solo la ingesta); sin él, los casos del kit y obra-coigues quedan `ejemplo` por su nombre. La respuesta trae `origen`. Máx. 5 por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** cuerpo multipart: `nombre`?, `obra`?, `region`?, `especialidad`?, `criterio_mandante`?, `itemizado`?, `autor`?, `origen`?
- **Salida (201):** objeto con `archivo_itemizado`, `comuna`, `creada_en`, `criterio_mandante`, `demo`, `dudosas`, `especialidad`, `ficticio`, `id`, `itemizado`, `n_cotizaciones`, `nombre`…
- **Errores:** `400` Faltan campos o el archivo no es xlsx/csv. · `409` Se alcanzó el tope de licitaciones creadas. · `413` El archivo supera el tamaño máximo. · `422` El itemizado no se pudo leer. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones" \
  -F "nombre=Edificio de prueba" \
  -F "obra=Obra de prueba" \
  -F "region=07" \
  -F "especialidad=sanitarias" \
  -F "criterio_mandante=equilibrado" \
  -F "itemizado=@estudio/ejemplos/itemizado-ejemplo.csv"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "archivo_itemizado": "itemizado-ejemplo.csv",
  "comuna": "",
  "creada_en": "2026-12-19T12:59:56+00:00",
  "criterio_mandante": "equilibrado",
  "demo": false,
  "dudosas": [
    {
      "cantidad": 300.0,
      "codigo_sugerido": null,
      "confianza": 0.0,
      "fila": 16,
      "metodo": "sin_codigo",
      "partida_sugerida": null,
      "texto": "Tubería sanitaria tipo pesado",
      "unidad": "m"
    }
  ],
  "especialidad": "sanitarias",
  "ficticio": false,
  "id": "edificio-de-prueba-c61b20",
  "itemizado": [
    {
      "cantidad": 820.0,
      "codigo": "NB-EXC-ZAN-000",
      "con_historico": false,
      "con_referencia_publica": true,
      "confianza": 1.0,
      "fila": 3,
      "metodo": "diccionario",
      "partida": "Excavación de zanjas",
      "texto": "Excavación de zanjas",
      "unidad": "m3"
    },
    {
      "cantidad": 760.0,
      "codigo": "NB-REL-ZAN-000",
      "con_historico": false,
      "con_referencia_publica": true,
      "confianza": 1.0,
      "fila": 4,
      "metodo": "diccionario",
      "partida": "Relleno compactado de zanjas",
      "texto": "Relleno compactado de zanjas",
      "unidad": "m3"
    }
  ],
  "n_cotizaciones": 0,
  "nombre": "Edificio de prueba",
  "obra": "Obra de prueba",
  "partidas": 13,
  "partidas_dudosas": 1,
  "precios": {
    "con_historico": 1,
    "con_referencia_publica": 8,
    "nota": "Sin histórico de la empresa en la región 07 para 12 de 13 partidas: esas no tienen hallazgo de precio (no hay contra qué comparar). Los hallazgos muestran el precio público MINVU/SERVIU como respaldo …",
    "sin_historico": 12
  },
  "region": "07"
}
```

</details>

### Borrar una licitación creada

`DELETE /api/estudio/licitaciones/{licitacion_id}`

Borra una licitación creada desde la web, con su cierre de contrato y lo que este sumó al histórico y a la ficha (`borro_cierre`). Su auditoría queda solo en `GET /auditoria`. Las de demo no se pueden borrar. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** objeto con `borro_cierre`, `id`, `ok`
- **Errores:** `403` Es una licitación de demo. · `404` La licitación no existe. · `422` Validation Error

```bash
curl -s -X DELETE "$API/api/estudio/licitaciones/<id_de_una_creada>"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "borro_cierre": false,
  "id": "edificio-de-prueba-c61b20",
  "ok": true
}
```

</details>

### Ver una licitación y el estado de sus pasos

`GET /api/estudio/licitaciones/{licitacion_id}`

Datos de la licitación, oferentes y el estado real de cada paso: `pasos` {02..11: pendiente | en_curso | listo} (07-10 CAD: listos al adjudicar; 11 cierre de contrato) y `pasos_detalle` {paso: {estado, motivo, nombre}}, calculados de cotizaciones, invitados que faltan, hallazgos sin decidir, consultas sin responder, adjudicación y cierre. Más `estado` (abierta, vencida, cerrada o adjudicada), `fecha_cierre`, `dias_para_cierre` e `invitados_pendientes`. Trae `demo` (bool) y `partidas` (int) con los mismos valores que `GET /licitaciones`, y `versiones_por_oferente: [{oferente, oferente_corto, n_versiones, vigente}]` (null si no se pudo leer). `origen`: de dónde vino (`correo`, `web` subida en la app, `api` creada por un script, `ejemplo` datos de demostración: las demo, el kit y obra-coigues). Cada elemento de `cotizaciones` trae también su `origen` (`ejemplo` para las de la carpeta de una demo). `cotizaciones_por_origen`: cuántas cotizaciones vigentes llegaron por cada origen, solo los que aparecen (p. ej. `{"correo": 2, "web": 3}`; `{}` sin cotizaciones).

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** objeto con `adjudicacion`, `comuna`, `cotizaciones`, `demo`, `dias_para_cierre`, `estado`, `fecha_cierre`, `ficticio`, `id`, `invitados_pendientes`, `n_cotizaciones`, `nombre`…
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "adjudicacion": null,
  "comuna": "Valparaíso",
  "cotizaciones": [
    {
      "archivo": "COT-SC-2026-118.xlsx",
      "aviso_normalizacion": null,
      "avisos_lectura": [],
      "evidencias_normalizacion": [
        {
          "texto": "COT-SC-2026-118.xlsx, hoja Cotización, fila 17: las partidas suman la fila «Total neto» (172.815.290)",
          "url": null
        },
        {
          "texto": "COT-SC-2026-118.xlsx, hoja Cotización, fila 27: «Valores netos, más IVA.» (IVA neto)",
          "url": null
        }
      ],
      "factor_aplicado": 1.0,
      "hash": "c49e42ee0f7eef34ee2ba258fc2a45e13facfd82b84156b9a044f52564c50173",
      "iva_original": "neto",
      "lineas_dudosas": 0,
      "moneda_original": "CLP",
      "n_lineas": 16,
      "neto_ofertado": 172815290,
      "normalizacion_manual": false,
      "oferente": "Sanitaria Cordillera",
      "oferente_corto": "Cordillera",
      "recibido_en": "2026-12-15T09:12:00-03:00",
      "rut": "76.111.111-1",
      "total_declarado": 172815290,
      "uf_usada": null
    },
    {
      "archivo": "HN-2291.csv",
      "aviso_normalizacion": null,
      "avisos_lectura": [],
      "evidencias_normalizacion": [
        {
          "texto": "HN-2291.csv, fila 25: «Precios fijos en pesos, sin reajuste.» (pesos)",
          "url": null
        },
        {
          "texto": "HN-2291.csv, fila 18: las partidas suman la fila «TOTAL NETO» (199.762.430)",
          "url": null
        }
      ],
      "factor_aplicado": 1.0,
      "hash": "292554d5b617dcb7f022162bc372d2af0078a01afc006c13a52869aecb7a68c3",
      "iva_original": "neto",
      "lineas_dudosas": 0,
      "moneda_original": "CLP",
      "n_lineas": 16,
      "neto_ofertado": 199762430,
      "normalizacion_manual": false,
      "oferente": "Hidro Norte",
      "oferente_corto": "Hidro Norte",
      "recibido_en": "2026-12-15T11:40:00-03:00",
      "rut": "77.222.222-2",
      "total_declarado": 199762430,
      "uf_usada": null
    }
  ],
  "demo": true,
  "dias_para_cierre": 7,
  "estado": "abierta",
  "fecha_cierre": "2026-12-26T18:00:00-03:00",
  "ficticio": true,
  "id": "mirador-sanitarias",
  "invitados_pendientes": 1,
  "n_cotizaciones": 5,
  "nombre": "Sanitarias",
  "obra": "Mirador del Puerto",
  "partidas": 15,
  "pasos": {
    "02": "en_curso",
    "03": "en_curso",
    "04": "en_curso",
    "05": "en_curso",
    "06": "en_curso",
    "07": "pendiente",
    "08": "pendiente",
    "09": "pendiente",
    "10": "pendiente",
    "11": "pendiente"
  },
  "pasos_detalle": {
    "02": {
      "estado": "en_curso",
      "motivo": "5 cotizaciones recibidas; falta Montajes Quebrada Verde; cierra en 7 días",
      "nombre": "Recepción de cotizaciones"
    },
    "03": {
      "estado": "en_curso",
      "motivo": "1 línea dudosa por decidir",
      "nombre": "Lectura y códigos"
    },
    "04": {
      "estado": "en_curso",
      "motivo": "10 hallazgos por decidir",
      "nombre": "Comparación"
    },
    "05": {
      "estado": "en_curso",
      "motivo": "2 fichas por decidir",
      "nombre": "Fichas de proveedores"
    },
    "06": {
      "estado": "en_curso",
      "motivo": "Antes de adjudicar: 13 hallazgos sin decidir",
      "nombre": "Ponderación y decisión"
    },
    "07": {
      "estado": "pendiente",
      "motivo": "Se abre cuando la licitación esté adjudicada",
      "nombre": "CAD: lote"
    },
    "08": {
      "estado": "pendiente",
      "motivo": "Se abre cuando la licitación esté adjudicada",
      "nombre": "CAD: vivienda tipo"
    },
    "09": {
      "estado": "pendiente",
      "motivo": "Se abre cuando la licitación esté adjudicada",
      "nombre": "CAD: emplazamiento"
    },
    "10": {
      "estado": "pendiente",
      "motivo": "Se abre cuando la licitación esté adjudicada",
      "nombre": "CAD: entrega"
    },
    "11": {
      "estado": "pendiente",
      "motivo": "Se registra cuando termine el contrato adjudicado",
      "nombre": "Cierre de contrato"
    }
  },
  "presupuesto": {
    "ficticio": true,
    "origen": "demo_ficticio",
    "total": 170305436
  },
  "region": "05",
  "uf_del_dia": {
    "fecha": "2026-12-18",
    "ficticio": true,
    "fuente": {
      "texto": "Valor de respaldo copiado a mano, por si el servicio de la UF no responde",
      "url": null
    },
    "valor_clp": 41574.08
  },
  "versiones_por_oferente": [
    {
      "n_versiones": 1,
      "oferente": "Sanitaria Cordillera",
      "oferente_corto": "Cordillera",
      "vigente": 1
    },
    {
      "n_versiones": 1,
      "oferente": "Hidro Norte",
      "oferente_corto": "Hidro Norte",
      "vigente": 1
    }
  ]
}
```

</details>

### Copiar una licitación

`POST /api/estudio/licitaciones/{licitacion_id}/copiar`

Cuerpo JSON `{nombre, obra?, region?, especialidad?, criterio_mandante?, autor?}`. Crea una licitación nueva con el mismo itemizado (y el presupuesto si ya existe: la columna P.U. del itemizado y lo cargado; el ficticio de las demo no). Lo que no se manda se hereda. No copia cotizaciones, decisiones, adjudicación, consultas ni corridas. Copia los invitados (sin cotizó/declinó ni recordatorios) pero no la fecha de cierre: la copia arranca abierta. Devuelve lo mismo que crear, más `copiada_de`, `presupuesto_copiado` e `invitados_copiados`. Comparte el límite de 5 por minuto por IP con crear. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: (libre)
- **Salida (201):** JSON
- **Errores:** `400` Nombre, región, criterio u otro campo inválido. · `404` La licitación no existe. · `409` Se alcanzó el tope de licitaciones creadas. · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/copiar"
```

### ¿Tiene botón «Reiniciar demo»?

`GET /api/estudio/licitaciones/{licitacion_id}/reiniciar-demo`

`{id, disponible, tipo, punto_por_omision, puntos: [{punto, descripcion}]}`. `tipo`: `respaldo` (obra de demo con respaldos: Conjunto Los Coigües, puntos `antes_correo`, `cero` y `sin_licitacion`; Lota `licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`, puntos `sin_licitacion` (por omisión), `cero` y `completa`; responde aunque la licitación no exista), `demo_incorporada` (Mirador, Alto Maule: punto `inicial`) o null con `disponible: false` (obra real: no mostrar el botón).

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/reiniciar-demo"
```

### Reiniciar una obra de demo a un punto conocido

`POST /api/estudio/licitaciones/{licitacion_id}/reiniciar-demo`

`?punto=` (o cuerpo `{punto, autor}`): `antes_correo` (por omisión) deja la obra Coigües con las 3 cotizaciones subidas a mano (Cautín, Llaima, Toltén) y sin decisiones, adjudicación ni corridas del agente, lista para que lleguen por correo las de Ñielol e Imperial; `cero` la deja recién creada (itemizado, presupuesto e invitados, sin cotizaciones); `sin_licitacion` la BORRA con todo lo que cuelga de ella (cotizaciones, decisiones, adjudicación, invitados) para crearla en vivo mandando `itemizado-coigues.xlsx` por correo con `[NB:nueva]`: ese correo restaura `cero` con el mismo id y `origen: correo` (no crea otra). El botón funciona aunque la licitación no exista. Conserva el id (enlaces y `[NB:<id>]` siguen sirviendo) y olvida los sinónimos aprendidos con sus partidas dudosas. En Mirador y Alto Maule hace lo mismo que `/reiniciar` (punto `inicial`). Sin modelo; repetirlo deja lo mismo. Devuelve `{ok, id, punto, tipo, antes, despues, secciones}` (`antes`/`despues`: `{decisiones, adjudicacion, cotizaciones_subidas}`). Deja el evento `reiniciar_demo` en la auditoría. La bandeja de correo no se toca. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `punto` (query, ); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `409` No es una obra de demo (una obra real nunca se reinicia por aquí), o no se pudo restaurar el respaldo. · `422` Punto desconocido para esa obra. También: cuerpo o parámetros inválidos.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/climatizacion-y-envolvente-termica-conjunto-los-2518f1/reiniciar-demo" \
  -H 'Content-Type: application/json' \
  -d '{"punto": "antes_correo"}'
```

### Vista previa del botón «Reiniciar toda la demo»

`GET /api/estudio/demo/reiniciar`

No cambia nada. Devuelve `{ok, reiniciadas, borradas, correos_archivados}`, lo que haría `POST /demo/reiniciar` ahora: `reiniciadas` `[{id, nombre, punto, existe?}]` (Coigües y Lota a `sin_licitacion`; Mirador, Alto Maule y las de `origen: ejemplo`, como el kit, a `inicial`), `borradas` `[{id, nombre, origen}]` (las licitaciones creadas con `origen` `correo`, `web` o `api`) y `correos_archivados` `[{id, licitacion_id}]` (correos de la bandeja que apuntan a una licitación que se borra).

- **Entrada:** nada
- **Salida (200):** JSON

```bash
curl -s "$API/api/estudio/demo/reiniciar"
```

### Reiniciar toda la demo («sin nada»)

`POST /api/estudio/demo/reiniciar`

Un solo botón. Coigües y Lota vuelven a `sin_licitacion` (se borran, para crearlas en vivo por correo `[NB:nueva]` con el mismo id); Mirador y Alto Maule a su estado inicial; las licitaciones con `origen: ejemplo` (el kit) se reinician como con `/reiniciar` y NUNCA se borran; las demás creadas (`correo`, `web`, `api`) se BORRAN. Los correos de la bandeja que apuntaban a una licitación borrada quedan con `archivado: true`, `licitacion_id: null` y `licitacion_borrada: <id>`, y `GET /ingesta/bandeja` ya no los muestra (la bandeja no se borra). Devuelve la misma forma que el GET, con lo que hizo. Idempotente: repetirlo es seguro (la segunda vez `borradas` y `correos_archivados` vienen vacíos). Sin modelo. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `422` Validation Error · `500` No se pudo terminar; es seguro repetirlo.

```bash
curl -s -X POST "$API/api/estudio/demo/reiniciar"
```

### Reiniciar una licitación

`POST /api/estudio/licitaciones/{licitacion_id}/reiniciar`

Borra decisiones, adjudicación, sinónimos aprendidos, cotizaciones subidas y las corridas del agente: la licitación vuelve a como partió. No toca el histórico. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** objeto con `ok`
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/reiniciar"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "ok": true
}
```

</details>

### Respaldar una licitación

`GET /api/estudio/licitaciones/{licitacion_id}/respaldo`

JSON versionado (`formato: nextbrick-respaldo`, `version: 1`) con la definición (si es creada) o la referencia a la demo y una sección por módulo: cotizaciones subidas, sinónimos, decisiones, consultas, presupuesto cargado, adjudicación, cierre, ciclo e invitados (`ciclo_e_invitados`), versiones de cotización y rondas (`versiones_y_rondas`), corrida del agente y auditoría.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/respaldo"
```

### Restaurar una licitación desde su respaldo

`POST /api/estudio/licitaciones/respaldo`

Cuerpo: el JSON de `GET /respaldo`. Una creada vuelve con id nuevo (`?reemplazar=1`: mismo id). Una demo solo con `?sobre_demo=1` (la reinicia y carga el respaldo encima). Devuelve `{ok, id, origen, modo, secciones, secciones_ignoradas}`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `reemplazar` (query, boolean, por defecto `False`); `sobre_demo` (query, boolean, por defecto `False`)
- **Salida (201):** JSON
- **Errores:** `400` No es JSON o no es un respaldo de Brickies. · `409` Es una demo sin `sobre_demo=1`, `reemplazar` sobre una demo o tope de creadas. · `413` El respaldo pesa más de 5 MB. · `422` Versión de respaldo desconocida o una sección trae datos inválidos. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/respaldo"
```

### Ver el presupuesto del estudio contra las ofertas

`GET /api/estudio/licitaciones/{licitacion_id}/presupuesto`

Total del presupuesto, comparación por oferente y por partida, y `alertas_presupuesto` (ofertas bajo el presupuesto).

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** objeto con `alertas_presupuesto`, `cargado`, `ficticio`, `licitacion`, `notas`, `oferentes`, `origen`, `partidas`, `partidas_con_presupuesto`, `partidas_itemizado`, `total`, `umbral_alerta_pct`
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/presupuesto"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "alertas_presupuesto": [],
  "cargado": null,
  "ficticio": true,
  "licitacion": "mirador-sanitarias",
  "notas": [
    "Presupuesto FICTICIO de la demo: P.U. = mediana del histórico demo de la región (en UF, a la UF del día) × cantidad del estudio.",
    "El presupuesto suma partidas (costo directo); el monto ofertado incluye los recargos que declare el oferente (gastos generales, utilidades)."
  ],
  "oferentes": [
    {
      "ajustado": 172815290,
      "oferente": "Sanitaria Cordillera",
      "oferente_corto": "Cordillera",
      "ofertado": 172815290,
      "vs_presupuesto": {
        "diferencia_clp": 2509854,
        "diferencia_pct": 1.5
      },
      "vs_presupuesto_ajustado": {
        "diferencia_clp": 2509854,
        "diferencia_pct": 1.5
      }
    },
    {
      "ajustado": 199762430,
      "oferente": "Hidro Norte",
      "oferente_corto": "Hidro Norte",
      "ofertado": 199762430,
      "vs_presupuesto": {
        "diferencia_clp": 29456994,
        "diferencia_pct": 17.3
      },
      "vs_presupuesto_ajustado": {
        "diferencia_clp": 29456994,
        "diferencia_pct": 17.3
      }
    }
  ],
  "origen": "demo_ficticio",
  "partidas": [
    {
      "cantidad": 820,
      "codigo": "NB-EXC-ZAN-000",
      "ficticio": true,
      "oferentes": [
        {
          "desviacion_pct": 2.2,
          "estado": "partida",
          "oferente": "Sanitaria Cordillera",
          "oferente_corto": "Cordillera",
          "pu_clp": 14501,
          "total_clp": 11571798
        },
        {
          "desviacion_pct": 10.5,
          "estado": "partida",
          "oferente": "Hidro Norte",
          "oferente_corto": "Hidro Norte",
          "pu_clp": 15677,
          "total_clp": 13137326
        }
      ],
      "origen": "demo_ficticio",
      "partida": "Excavación de zanjas",
      "pu_estimado_clp": 14191,
      "todos_sobre_umbral": false,
      "total_estimado_clp": 11636620,
      "unidad": "m3"
    },
    {
      "cantidad": 760,
      "codigo": "NB-REL-ZAN-000",
      "ficticio": true,
      "oferentes": [
        {
          "desviacion_pct": 4.2,
          "estado": "partida",
          "oferente": "Sanitaria Cordillera",
          "oferente_corto": "Cordillera",
          "pu_clp": 12984,
          "total_clp": 9880824
        },
        {
          "desviacion_pct": 7.1,
          "estado": "partida",
          "oferente": "Hidro Norte",
          "oferente_corto": "Hidro Norte",
          "pu_clp": 13338,
          "total_clp": 10150218
        }
      ],
      "origen": "demo_ficticio",
      "partida": "Relleno compactado de zanjas",
      "pu_estimado_clp": 12457,
      "todos_sobre_umbral": false,
      "total_estimado_clp": 9467320,
      "unidad": "m3"
    }
  ],
  "partidas_con_presupuesto": 15,
  "partidas_itemizado": 15,
  "total": 170305436,
  "umbral_alerta_pct": 10.0
}
```

</details>

### Cargar el presupuesto del estudio

`PUT /api/estudio/licitaciones/{licitacion_id}/presupuesto`

Multipart `archivo` (xlsx o csv: código o descripción y «P.U. presupuesto» en $ o UF; `autor` opcional) o JSON `[{codigo, pu_estimado_clp}]`. Reemplaza lo cargado; `[]` lo borra (queda `cargado: null`, sin autor ni fecha). Devuelve `partidas_cargadas` e `ignoradas`. Máx. 5 por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `400` Falta el archivo, JSON inválido o extensión no válida. · `404` La licitación no existe. · `413` El archivo supera el tamaño máximo. · `422` Presupuesto inválido (códigos o precios). También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X PUT "$API/api/estudio/licitaciones/mirador-sanitarias/presupuesto" \
  -H 'Content-Type: application/json' \
  -d '[{"codigo": "<codigo_nb>", "pu_estimado_clp": 15900}]'
```

## 2. Invitar oferentes

### Cambiar la fecha de cierre o el estado

`PATCH /api/estudio/licitaciones/{licitacion_id}`

JSON `{fecha_cierre?: ISO|null, estado?: "abierta"|"cerrada"}`: solo cambia las claves presentes. `2026-12-24` cierra a las 18:00 de Chile; una hora sin zona se lee en -03:00. En demo queda como override. Devuelve el detalle de la licitación con `estado` (abierta, vencida, cerrada o adjudicada), `fecha_cierre`, `dias_para_cierre` e `invitados_pendientes`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: `fecha_cierre`?, `estado`?, `autor`?
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Fecha no ISO o estado distinto de abierta/cerrada. También: cuerpo o parámetros inválidos. · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X PATCH "$API/api/estudio/licitaciones/mirador-sanitarias"
```

### Ver los oferentes invitados y quién falta

`GET /api/estudio/licitaciones/{licitacion_id}/invitados`

Cada invitado con `estado` (invitado, cotizó o declinó; cotizó calza por nombre normalizado, nombre corto o RUT), más `resumen`, `faltan`, `cotizaron_sin_invitacion` y el estado de la licitación. Las demo se precargan con los que cotizaron más uno ficticio que falta.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/invitados"
```

### Invitar oferentes

`POST /api/estudio/licitaciones/{licitacion_id}/invitados`

JSON `[{nombre, rut?, contacto?}]` o `{invitados: [...], autor?}`. Los repetidos (mismo nombre normalizado o RUT) no se duplican: vuelven en `repetidos`; los nuevos en `agregados` (ids). Máx. 50 por pedido, 100 por licitación y 10 pedidos por minuto por IP. Responde 201 con la lista completa. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: (libre)
- **Salida (201):** JSON
- **Errores:** `404` La licitación no existe. · `422` Invitado sin nombre, RUT inválido o sobre el máximo. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/invitados"
```

### Registrar que un invitado declina

`POST /api/estudio/licitaciones/{licitacion_id}/invitados/{invitado_id}/declino`

JSON opcional `{motivo?, autor?}`. Devuelve el invitado con `estado: declinó`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `invitado_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` La licitación o el invitado no existe. · `422` Validation Error · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/invitados/{invitado_id}/declino"
```

### Quitar un invitado

`DELETE /api/estudio/licitaciones/{licitacion_id}/invitados/{invitado_id}`

Devuelve `{ok, id}`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `invitado_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación o el invitado no existe. · `422` Validation Error · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X DELETE "$API/api/estudio/licitaciones/mirador-sanitarias/invitados/{invitado_id}"
```

### Borrador del recordatorio a un invitado

`POST /api/estudio/licitaciones/{licitacion_id}/invitados/{invitado_id}/recordatorio`

Redacta el correo (modelo con tope de gasto, o plantilla: `generado_por`) con la fecha de cierre y lo que se pide. No se envía: queda `ultimo_recordatorio` en el invitado. Máx. 10 por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `invitado_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` La licitación o el invitado no existe. · `409` La licitación está cerrada o adjudicada, o el invitado ya cotizó o declinó. · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/invitados/{invitado_id}/recordatorio"
```

## 3. Recibir cotizaciones

### Subir la cotización de un oferente

`POST /api/estudio/licitaciones/{licitacion_id}/cotizaciones`

Multipart `archivo` (xlsx, csv o pdf; máx. 5 MB), `oferente` y `rut` opcional (formato 76.123.456-7; sin él, el del invitado que calza con el oferente). La lee, la suma (o reemplaza la del mismo oferente) y corre el agente; devuelve lo leído, los hallazgos nuevos (solo los que no estaban antes de esta subida) y la corrida del agente. Máx. 3 por minuto por IP. Cada subida es una versión nueva del oferente: `version` es su número y `version_anterior` el de la que regía (None si es la primera; en las demo, la de la carpeta es la v1). `ronda`: número de la ronda de mejor oferta abierta en que entró esta versión, o null. `origen` opcional: `web` (por omisión) o `api` (script); se ve en `cotizaciones[].origen` del detalle. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo multipart: `archivo`?, `oferente`?, `autor`?, `rut`?, `origen`?
- **Salida (200):** objeto con `aviso_rut`, `avisos_lectura`, `corrida_agente`, `hallazgos_nuevos`, `oferente`, `partidas_leidas`, `reemplazada`, `ronda`, `rut_valido`, `version`, `version_anterior`
- **Errores:** `400` Falta el archivo o el oferente, la extensión no es válida, el RUT no tiene forma de RUT o el `origen` no es web ni api. · `404` La licitación no existe. · `409` La licitación está cerrada o adjudicada. · `413` El archivo supera el tamaño máximo. · `422` El archivo no se pudo leer. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/cotizaciones" \
  -F "archivo=@estudio/ejemplos/cotizacion-ejemplo.csv" \
  -F "oferente=Montajes Quebrada Verde"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "aviso_rut": "El dígito verificador del RUT 79.121.212-1 no calza: revisa que esté bien escrito (se guardó igual).",
  "avisos_lectura": [],
  "corrida_agente": {
    "alcance": "cotizacion:Montajes Quebrada Verde",
    "aviso": null,
    "aviso_modelo": null,
    "canal": "subida",
    "corrida_id": "b9129c855360",
    "creada_en": "2026-12-19T12:59:56+00:00",
    "desde_cache": false,
    "duracion_s": 0.0,
    "licitacion_id": "mirador-sanitarias",
    "llamadas_modelo": 0,
    "llamadas_redactor": 0,
    "modelo": null,
    "modo": "guion",
    "pasos": [
      {
        "argumentos": {
          "licitacion_id": "mirador-sanitarias",
          "oferente": "Montajes Quebrada Verde"
        },
        "herramienta": "leer_cotizacion",
        "n": 1,
        "pensamiento_corto": "Leo la cotización recién subida de Montajes Quebrada Verde",
        "personaje": "uni",
        "resultado": {
          "archivo": "cotizacion-ejemplo.csv",
          "avisos_lectura": [],
          "cuadra": true,
          "lineas_dudosas": [],
          "n_lineas": 15,
          "neto_ofertado_clp": 183458800.0,
          "oferente": "Montajes Quebrada Verde",
          "tolerancia_pct": 1.0,
          "total_declarado_clp": 183458800.0
        },
        "resultado_resumido": "Montajes Quebrada Verde: 15 líneas, neto $183.458.800, cuadra, 0 dudosas"
      },
      {
        "argumentos": {
          "licitacion_id": "mirador-sanitarias",
          "oferente": "Montajes Quebrada Verde"
        },
        "herramienta": "comparar_con_oferentes",
        "n": 2,
        "pensamiento_corto": "Comparo a Montajes Quebrada Verde con los demás oferentes",
        "personaje": "compi",
        "resultado": {
          "alertas": [
            {
              "codigo": "NB-ALC-PVC-110",
              "delta_pct": -59.3,
              "diferencia_clp": 14861600,
              "estado": "pendiente",
              "fuente": {
                "archivo": "cotizacion-ejemplo.csv",
                "fila": 5
              },
              "hallazgo_id": "mirador-sanitarias-cantidad_baja-montajes-quebrada-verde-nb-alc-pvc-110",
              "partida": "Cañería PVC 110 mm alcantarillado",
              "referencia": 2409,
              "tipo": "cantidad_baja",
              "unidad": "ML",
              "valor": 980
            },
            {
              "codigo": "NB-RSE-ACE-100",
              "delta_pct": 155.7,
              "diferencia_clp": null,
              "estado": "pendiente",
              "fuente": {
                "archivo": "cotizacion-ejemplo.csv",
                "fila": 12
              },
              "hallazgo_id": "mirador-sanitarias-precio_fuera_de_rango-montajes-quebrada-verde-nb-rse-ace-100",
              "partida": "Red seca acero 100 mm",
              "referencia": 52004,
              "tipo": "precio_fuera_de_rango",
              "unidad": "ML",
              "valor": 133000
            }
          ],
          "fuente": "Paso 04: cantidades contra la mediana de los demás oferentes y precios contra lo ya pagado",
          "n_alertas": 2,
          "oferente": "Montajes Quebrada Verde"
        },
        "resultado_resumido": "Montajes Quebrada Verde: 2 alertas: cantidad baja, precio fuera de rango"
      }
    ],
    "preguntas": [],
    "proveedor": null,
    "recomendacion": "Revisa los hallazgos de esta cotización y el borrador de consulta antes de enviarlo. La adjudicación es tuya.",
    "resumen": "Revisé la cotización nueva de Montajes Quebrada Verde: 15 líneas, 2 alertas contra los demás oferentes y ninguna línea dudosa pendiente. Todas las cifras vienen de las cotizaciones y los datos cargado…",
    "terminado_por": "terminar"
  },
  "hallazgos_nuevos": [
    {
      "codigo": "NB-ALC-PVC-110",
      "comparacion": [
        {
          "cantidad": 2409,
          "oferente": "Sanitaria Cordillera",
          "oferente_corto": "Cordillera",
          "omitio": false
        },
        {
          "cantidad": 2568,
          "oferente": "Hidro Norte",
          "oferente_corto": "Hidro Norte",
          "omitio": false
        }
      ],
      "delta_pct": -59.3,
      "diferencia_clp": 14861600,
      "estado": "pendiente",
      "fuente": {
        "archivo": "cotizacion-ejemplo.csv",
        "fila": 5,
        "hoja": null
      },
      "fuentes": [
        {
          "texto": "Cotizaciones de la licitación: mediana de los otros 5 oferentes",
          "url": null
        }
      ],
      "id": "mirador-sanitarias-cantidad_baja-montajes-quebrada-verde-nb-alc-pvc-110",
      "oferente": "Montajes Quebrada Verde",
      "oferente_corto": "Montajes Quebrada Verde",
      "partida_nombre": "Cañería PVC 110 mm alcantarillado",
      "paso": "04",
      "pilar": "productividad",
      "referencia": 2409,
      "referencia_publica": {
        "codigo": "NB-ALC-PVC-110",
        "fuentes": [
          {
            "anio": 2026,
            "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
            "pagina": "página 14 del PDF",
            "proxy": false,
            "region": "03 Atacama",
            "uf_unidad": 0.3259,
            "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
          },
          {
            "anio": 2026,
            "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
            "pagina": "página 8 del PDF",
            "proxy": false,
            "region": "04 Coquimbo",
            "uf_unidad": 0.3564,
            "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
          }
        ],
        "incluye_proxy": false,
        "max_uf": 0.4821,
        "mediana_uf": 0.326,
        "min_uf": 0.1761,
        "n": 10,
        "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
        "unidad": "m"
      },
      "tipo": "cantidad_baja",
      "unidad": "ML",
      "valor": 980
    },
    {
      "codigo": "NB-RSE-ACE-100",
      "contratos_referencia": [
        "Condominio Los Aromos",
        "Torre Bahía"
      ],
      "delta_pct": 155.7,
      "estado": "pendiente",
      "fuente": {
        "archivo": "cotizacion-ejemplo.csv",
        "fila": 12,
        "hoja": null
      },
      "fuentes": [
        {
          "texto": "Contrato de subcontrato cerrado · Condominio Los Aromos, 15 de marzo de 2024 (dato sintético)",
          "url": null
        },
        {
          "texto": "Contrato de subcontrato cerrado · Torre Bahía, 15 de abril de 2025 (dato sintético)",
          "url": null
        }
      ],
      "id": "mirador-sanitarias-precio_fuera_de_rango-montajes-quebrada-verde-nb-rse-ace-100",
      "oferente": "Montajes Quebrada Verde",
      "oferente_corto": "Montajes Quebrada Verde",
      "origen_dato": "demo",
      "partida_nombre": "Red seca acero 100 mm",
      "paso": "04",
      "pilar": "productividad",
      "pu_historico_mediana": 52004,
      "pu_ofertado": 133000,
      "referencia": 52004,
      "referencia_publica": null,
      "tipo": "precio_fuera_de_rango",
      "unidad": "ML",
      "valor": 133000
    }
  ],
  "oferente": "Montajes Quebrada Verde",
  "partidas_leidas": 15,
  "reemplazada": false,
  "ronda": null,
  "rut_valido": false,
  "version": 1,
  "version_anterior": null
}
```

</details>

### Versiones de la cotización de un oferente

`GET /api/estudio/licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones`

v1, v2...: fecha, origen (`subida`, `correo`, `api` o `demo`), ronda, totales y cuál está vigente. El oferente va por nombre (sin importar mayúsculas ni tildes) o nombre corto.

- **Entrada:** `licitacion_id` (path, string); `oferente` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe o el oferente no cotizó. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/cotizaciones/{oferente}/versiones"
```

### Qué cambió entre dos versiones de una cotización

`GET /api/estudio/licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones/diff`

`?de=1&a=2` (por omisión, la vigente contra la anterior). Diferencias por código Brickies: cantidad, precio unitario, partidas agregadas o quitadas y total; y los hallazgos que se resolvieron o aparecieron con la nueva versión.

- **Entrada:** `licitacion_id` (path, string); `oferente` (path, string); `de` (query, ); `a` (query, )
- **Salida (200):** JSON
- **Errores:** `404` La licitación, el oferente o la versión no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/cotizaciones/{oferente}/versiones/diff"
```

### Volver a una versión anterior de la cotización

`POST /api/estudio/licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones/{numero}/vigente`

Deja vigente la versión `numero` (hallazgos y ranking se recalculan). Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `oferente` (path, string); `numero` (path, integer); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` La licitación, el oferente o la versión no existe. · `409` La licitación está adjudicada: la versión vigente ya no cambia. · `422` Validation Error

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/cotizaciones/{oferente}/versiones/{numero}/vigente"
```

### Corregir la moneda o el IVA detectados en una cotización

`POST /api/estudio/licitaciones/{licitacion_id}/cotizaciones/{oferente}/normalizacion`

Cuerpo `{moneda?: CLP|UF, iva?: incluido|neto|exento|desconocido}`; lo que no venga se mantiene. La cotización se vuelve a llevar a neto en CLP (UF del día de recepción), se recalculan hallazgos y ranking, y devuelve la cotización como en `GET /licitaciones/{id}` (`moneda_original`, `iva_original`, `factor_aplicado`, `uf_usada`). Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `oferente` (path, string); cuerpo JSON: `moneda`?, `iva`?, `autor`?
- **Salida (200):** JSON
- **Errores:** `404` No existe la licitación o ese oferente no cotizó en ella. · `422` Falta `moneda` e `iva`, o un valor no es válido. También: cuerpo o parámetros inválidos.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/cotizaciones/{oferente}/normalizacion"
```

### Recibir un correo con cotización o licitación (webhook)

`POST /api/estudio/ingesta/correo`

Webhook de correo entrante (formato propio, Postmark o CloudMailin «JSON Normalized»; se detecta por las claves o se fuerza con `?proveedor=propio|postmark|cloudmailin`). Exige el secreto en la cabecera `X-Ingesta-Secreto`, como contraseña de HTTP Basic o como `Authorization: Bearer <secreto>` o en `?secreto=` (para CloudMailin gratis). La licitación sale del asunto (`[NB:<id>]`) o de la dirección `cotizaciones+<id>@` (o `<buzón>+<id>@cloudmailin.net`). Si reconoce la licitación y el oferente, procesa los adjuntos como una cotización; si no, el correo queda en la bandeja. Si la licitación está cerrada o adjudicada no se carga: queda como `error` con motivo «Licitación cerrada: ...». Después corre una sola vez el agente enfocado en ese oferente (`alcance: "cotizacion:<oferente>"`, como la subida web; su id en `corrida_agente_id`). Antes se clasifica (`clasificacion` `{etiqueta: cotizacion|licitacion|otro|null, metodo: regla|heuristica|modelo|null, razon}`): regla (`[NB:<id>]` -> cotización; `[NB:nueva]`, `[NB:licitacion]` o `+nueva` -> licitación), heurística de los adjuntos (partidas sin precios -> licitación, con precios -> cotización) y, solo si sigue ambiguo, una llamada corta al modelo (con tope diario y cortacircuito). Solo la regla crea: una `licitacion` se crea con el itemizado adjunto (`origen: correo`; nombre del asunto; región y comuna del cuerpo si se encuentran) y el correo queda `procesado` con `licitacion_creada: true` y el id en `licitacion_id`; si el itemizado no se puede leer queda `error` sin crear nada. Una `licitacion` por heurística o modelo (sin `[NB:nueva]`) no crea nada: queda `por_clasificar` con la clasificación sugerida y el motivo «Parece una licitación; para crearla, reenvíala con [NB:nueva] en el asunto.». `otro` o sin modelo para decidir: `por_clasificar`. El mismo `message_id` nunca crea dos licitaciones. Máx. 20 por minuto por IP.

- **Entrada:** `proveedor` (query, ); cuerpo JSON: (libre)
- **Salida (200):** objeto con `adjuntos`, `asunto`, `corrida_agente_id`, `estado`, `fecha`, `id`, `id_mensaje`, `licitacion_id`, `motivo`, `oferente`, `procesado_en`, `recibido_en`…
- **Errores:** `400` `?proveedor=` desconocido. · `401` Secreto de ingesta inválido. · `422` Correo con formato inválido. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` Ingesta no configurada (falta INGESTA_SECRETO) o no se pudo procesar.

```bash
curl -s -X POST "$API/api/estudio/ingesta/correo" \
  -H "X-Ingesta-Secreto: $INGESTA_SECRETO" \
  -H 'Content-Type: application/json' \
  -d '{"de": "ventas@proveedor.cl", "asunto": "Cotización [NB:mirador-sanitarias]", "adjuntos": [{"nombre": "cotizacion.csv", "tipo": "text/csv", "contenido_base64": "<base64>"}]}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "adjuntos": [
    {
      "estado": "pendiente",
      "nombre": "cotizacion.csv",
      "tipo": "text/csv"
    }
  ],
  "asunto": "Cotización",
  "corrida_agente_id": null,
  "estado": "sin_licitacion",
  "fecha": "",
  "id": "c3910fb024d949e9",
  "id_mensaje": null,
  "licitacion_id": null,
  "motivo": "El correo no dice a qué licitación va: no trae el código de la licitación en el asunto ni en la dirección.",
  "oferente": null,
  "procesado_en": null,
  "recibido_en": "2026-12-19T12:59:56+00:00",
  "remitente": "ventas@desconocido.cl",
  "resumen": null
}
```

</details>

### Ver la bandeja de correos recibidos

`GET /api/estudio/ingesta/bandeja`

Correos recibidos con su estado (procesado, sin_licitacion, por_clasificar, sin_adjunto, error o descartado), motivo, `clasificacion` {etiqueta, metodo, razon} y `licitacion_creada` (true si el correo creó la licitación de `licitacion_id`). Es pública, así que el `remitente` va enmascarado (`v***@dominio.cl`), el `asunto` recortado a 80 caracteres y cada adjunto trae solo `{nombre, tipo, estado, resultado}` (`resultado`: «Licitación creada», «Cotización de X» o «No reconocido…»); nunca el cuerpo ni el contenido. Los procesados traen `resumen` `{adjuntos_cargados, partidas, hallazgos_nuevos}` (solo conteos; null en los demás). Para asignar se usa el `id` del correo. No muestra los correos archivados por `POST /demo/reiniciar`.

- **Entrada:** nada
- **Salida (200):** lista de objetos con `adjuntos`, `asunto`, `corrida_agente_id`, `estado`, `fecha`, `id`, `id_mensaje`, `licitacion_id`, `motivo`, `oferente`, `procesado_en`, `recibido_en`…

```bash
curl -s "$API/api/estudio/ingesta/bandeja"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "adjuntos": [
      {
        "estado": "pendiente",
        "nombre": "cotizacion.csv",
        "tipo": "text/csv"
      }
    ],
    "asunto": "Cotización",
    "corrida_agente_id": null,
    "estado": "sin_licitacion",
    "fecha": "",
    "id": "c3910fb024d949e9",
    "id_mensaje": null,
    "licitacion_id": null,
    "motivo": "El correo no dice a qué licitación va: no trae el código de la licitación en el asunto ni en la dirección.",
    "oferente": null,
    "procesado_en": null,
    "recibido_en": "2026-12-19T12:59:56+00:00",
    "remitente": "v***@desconocido.cl",
    "resumen": null
  }
]
```

</details>

### Asignar un correo a una licitación y oferente

`POST /api/estudio/ingesta/bandeja/{correo_id}/asignar`

Cuerpo `{licitacion_id, oferente, autor?}`: la persona rutea un correo `sin_licitacion`, `por_clasificar` o `error` y se procesa como cotización. Máx. 3 por minuto por IP.

- **Entrada:** `correo_id` (path, string); cuerpo JSON: `licitacion_id`, `oferente`, `autor`?
- **Salida (200):** objeto con `adjuntos`, `asunto`, `corrida_agente_id`, `estado`, `fecha`, `id`, `id_mensaje`, `licitacion_id`, `motivo`, `oferente`, `procesado_en`, `recibido_en`…
- **Errores:** `400` El adjunto no es una cotización válida. · `404` El correo o la licitación no existe. · `409` El correo ya fue procesado o la licitación está cerrada o adjudicada. · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/ingesta/bandeja/<correo_id>/asignar" \
  -H 'Content-Type: application/json' \
  -d '{"licitacion_id": "mirador-sanitarias", "oferente": "Montajes Quebrada Verde"}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "adjuntos": [
    {
      "estado": "cargado",
      "nombre": "cotizacion.csv",
      "tipo": "text/csv"
    }
  ],
  "asunto": "Cotización",
  "corrida_agente_id": "8748ebda7ca4",
  "estado": "procesado",
  "fecha": "",
  "id": "c3910fb024d949e9",
  "id_mensaje": null,
  "licitacion_id": "edificio-de-prueba-c61b20",
  "motivo": null,
  "oferente": "Montajes Quebrada Verde",
  "procesado_en": "2026-12-19T12:59:56+00:00",
  "recibido_en": "2026-12-19T12:59:56+00:00",
  "remitente": "v***@desconocido.cl",
  "resumen": {
    "adjuntos_cargados": 1,
    "hallazgos_nuevos": 0,
    "partidas": 15
  }
}
```

</details>

### Descartar un correo de la bandeja

`POST /api/estudio/ingesta/bandeja/{correo_id}/descartar`

Cuerpo opcional `{motivo?, autor?}`: la persona descarta un correo `sin_licitacion`, `por_clasificar` o `error` (spam, duplicado, no era una cotización). Queda `descartado` con `motivo`, `estado_anterior`, `motivo_anterior` y `descartado_en`; se borran sus adjuntos pendientes y deja el evento `descartar_correo` en la auditoría. Máx. 20 por minuto por IP.

- **Entrada:** `correo_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` El correo no existe. · `409` El correo no espera asignación (ya procesado, sin adjunto o descartado). · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/ingesta/bandeja/<correo_id>/descartar"
```

## 4. Revisar hallazgos

### Listar los hallazgos de una licitación

`GET /api/estudio/licitaciones/{licitacion_id}/hallazgos`

Hallazgos de cantidades, precios y proveedor (pasos 03, 04 y 05), cada uno con su evidencia, fuente y la decisión de la persona si ya la hay. Incluye los de condiciones comerciales: `exclusion`, `validez_corta`, `anticipo_alto` y `plazo_mayor`. En una licitación creada, cada línea dudosa del itemizado es un `codigo_dudoso` con `oferente` «Itemizado del estudio». Un `precio_fuera_de_rango` sin precios pagados de esa partida compara contra los otros oferentes (P.U. 3× sobre o 1/3 bajo su mediana, con 3 o más ofertas): trae `pu_mediana_oferentes` y no trae `pu_historico_mediana` ni `contratos_referencia`. Una `omision` puede citar primero la fila donde el oferente puso P.U. $1 o $0 («no oferta esta línea»). Una cotización en dólares da un `iva_o_moneda` con `motivo` `moneda_extranjera` (`moneda_original` USD, `referencia` null): no se convierte, no se compara y queda en `sin_datos` del ranking.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** lista de objetos con `codigo`, `codigo_sugerido`, `confianza`, `delta_pct`, `estado`, `fuente`, `fuentes`, `id`, `oferente`, `oferente_corto`, `partida_nombre`, `paso`…
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/hallazgos"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "codigo": "NB-ALC-PVC-075",
    "codigo_sugerido": "NB-ALC-PVC-075",
    "confianza": 0.43,
    "delta_pct": 3.7,
    "estado": "pendiente",
    "fuente": {
      "archivo": "AM_presup_v2.xlsx",
      "fila": 6,
      "hoja": "Detalle"
    },
    "fuentes": [
      {
        "texto": "Diccionario de sinónimos Brickies: sin coincidencia exacta; se propone la partida cuyo nombre más se parece al de la línea",
        "url": null
      }
    ],
    "id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
    "oferente": "Aqua Montaje",
    "oferente_corto": "Aqua",
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "paso": "03",
    "pilar": null,
    "referencia": 1344,
    "referencia_publica": {
      "codigo": "NB-ALC-PVC-075",
      "fuentes": [
        {
          "anio": 2026,
          "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
          "pagina": "página 14 del PDF",
          "proxy": false,
          "region": "03 Atacama",
          "uf_unidad": 0.2021,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
        },
        {
          "anio": 2026,
          "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
          "pagina": "página 8 del PDF",
          "proxy": false,
          "region": "04 Coquimbo",
          "uf_unidad": 0.2063,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
        }
      ],
      "incluye_proxy": false,
      "max_uf": 0.2925,
      "mediana_uf": 0.2042,
      "min_uf": 0.1452,
      "n": 10,
      "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
      "unidad": "m"
    },
    "sinonimo_aprendido": null,
    "texto_original": "Tubería sanitaria tipo pesado",
    "tipo": "codigo_dudoso",
    "unidad": "ML",
    "valor": 1394
  },
  {
    "codigo": "NB-ALC-PVC-110",
    "comparacion": [
      {
        "cantidad": 2409,
        "oferente": "Sanitaria Cordillera",
        "oferente_corto": "Cordillera",
        "omitio": false
      },
      {
        "cantidad": 2568,
        "oferente": "Hidro Norte",
        "oferente_corto": "Hidro Norte",
        "omitio": false
      }
    ],
    "delta_pct": -62.1,
    "diferencia_clp": 14115213,
    "estado": "pendiente",
    "fuente": {
      "archivo": "COT-RDP-0412.xlsx",
      "fila": 9,
      "hoja": "COT 0412"
    },
    "fuentes": [
      {
        "texto": "Cotizaciones de la licitación: mediana de los otros 5 oferentes",
        "url": null
      }
    ],
    "id": "mirador-sanitarias-cantidad_baja-redes-del-pacifico-nb-alc-pvc-110",
    "oferente": "Redes del Pacífico",
    "oferente_corto": "Redes",
    "partida_nombre": "Cañería PVC 110 mm alcantarillado",
    "paso": "04",
    "pilar": "productividad",
    "referencia": 2409,
    "referencia_publica": {
      "codigo": "NB-ALC-PVC-110",
      "fuentes": [
        {
          "anio": 2026,
          "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
          "pagina": "página 14 del PDF",
          "proxy": false,
          "region": "03 Atacama",
          "uf_unidad": 0.3259,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
        },
        {
          "anio": 2026,
          "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
          "pagina": "página 8 del PDF",
          "proxy": false,
          "region": "04 Coquimbo",
          "uf_unidad": 0.3564,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
        }
      ],
      "incluye_proxy": false,
      "max_uf": 0.4821,
      "mediana_uf": 0.326,
      "min_uf": 0.1761,
      "n": 10,
      "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
      "unidad": "m"
    },
    "tipo": "cantidad_baja",
    "unidad": "ML",
    "valor": 912
  }
]
```

</details>

### Cuadro de condiciones comerciales por oferente

`GET /api/estudio/licitaciones/{licitacion_id}/condiciones`

Plazo de ejecución, validez (días y fecha en que vence), forma de pago, anticipo, retención, boleta de garantía, reajuste, IVA y exclusiones de cada cotización, cada dato con su texto y su celda o página. Los números los lee el código; la prosa que no entiende queda en `exclusiones_texto` (`interpretado_por`: codigo, modelo o texto). Solo lectura.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/condiciones"
```

### Confirmar o descartar un hallazgo

`POST /api/estudio/hallazgos/{hallazgo_id}/decision`

Cuerpo `{decision: confirmar|descartar, codigo?, autor?}`. La decisión es de la persona; el agente nunca decide. Confirmar una línea dudosa (de una cotización o del itemizado) la deja con su código sugerido o con `codigo` (el que elige la persona, del catálogo), la suma a la comparación y aprende el sinónimo; el hallazgo sigue, confirmado y con ese `codigo`. Descartarla la vuelve dudosa. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `hallazgo_id` (path, string); cuerpo JSON: `decision`, `autor`?, `codigo`?
- **Salida (200):** objeto con `codigo`, `codigo_sugerido`, `confianza`, `delta_pct`, `estado`, `fuente`, `fuentes`, `id`, `oferente`, `oferente_corto`, `partida_nombre`, `paso`…
- **Errores:** `404` El hallazgo no existe. · `422` `codigo` no está en el catálogo o el hallazgo no es una línea dudosa. También: cuerpo o parámetros inválidos.

```bash
curl -s -X POST "$API/api/estudio/hallazgos/<hallazgo_id>/decision" \
  -H 'Content-Type: application/json' \
  -d '{"decision": "confirmar"}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "codigo": "NB-ALC-PVC-075",
  "codigo_sugerido": "NB-ALC-PVC-075",
  "confianza": 0.43,
  "delta_pct": 3.7,
  "estado": "confirmada",
  "fuente": {
    "archivo": "AM_presup_v2.xlsx",
    "fila": 6,
    "hoja": "Detalle"
  },
  "fuentes": [
    {
      "texto": "Diccionario de sinónimos Brickies: sin coincidencia exacta; se propone la partida cuyo nombre más se parece al de la línea",
      "url": null
    }
  ],
  "id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
  "oferente": "Aqua Montaje",
  "oferente_corto": "Aqua",
  "partida_nombre": "Cañería PVC 75 mm alcantarillado",
  "paso": "03",
  "pilar": null,
  "referencia": 1344,
  "referencia_publica": {
    "codigo": "NB-ALC-PVC-075",
    "fuentes": [
      {
        "anio": 2026,
        "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
        "pagina": "página 14 del PDF",
        "proxy": false,
        "region": "03 Atacama",
        "uf_unidad": 0.2021,
        "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
      },
      {
        "anio": 2026,
        "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
        "pagina": "página 8 del PDF",
        "proxy": false,
        "region": "04 Coquimbo",
        "uf_unidad": 0.2063,
        "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
      }
    ],
    "incluye_proxy": false,
    "max_uf": 0.2925,
    "mediana_uf": 0.2042,
    "min_uf": 0.1452,
    "n": 10,
    "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
    "unidad": "m"
  },
  "sinonimo_aprendido": {
    "codigo": "NB-ALC-PVC-075",
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "texto": "Tubería sanitaria tipo pesado",
    "texto_normalizado": "tuberia sanitaria tipo pesado"
  },
  "texto_original": "Tubería sanitaria tipo pesado",
  "tipo": "codigo_dudoso",
  "unidad": "ML",
  "valor": 1394
}
```

</details>

### Correr el agente (o devolver la última corrida)

`POST /api/estudio/licitaciones/{licitacion_id}/agente`

Sin `nueva` devuelve la corrida guardada si existe; con `?nueva=true` corre el agente de nuevo (máx. 3 por minuto por IP). Devuelve la bitácora paso a paso, las preguntas y la recomendación (el agente no adjudica). Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `nueva` (query, boolean, por defecto `False`); cuerpo JSON: (libre)
- **Salida (200):** objeto con `alcance`, `aviso`, `aviso_modelo`, `canal`, `corrida_id`, `creada_en`, `desde_cache`, `duracion_s`, `licitacion_id`, `llamadas_modelo`, `llamadas_redactor`, `modelo`…
- **Errores:** `404` La licitación no existe. · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/agente"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "alcance": "cotizacion:Montajes Quebrada Verde",
  "aviso": null,
  "aviso_modelo": null,
  "canal": "subida",
  "corrida_id": "b9129c855360",
  "creada_en": "2026-12-19T12:59:56+00:00",
  "desde_cache": true,
  "duracion_s": 0.0,
  "licitacion_id": "mirador-sanitarias",
  "llamadas_modelo": 0,
  "llamadas_redactor": 0,
  "modelo": null,
  "modo": "guion",
  "pasos": [
    {
      "argumentos": {
        "licitacion_id": "mirador-sanitarias",
        "oferente": "Montajes Quebrada Verde"
      },
      "herramienta": "leer_cotizacion",
      "n": 1,
      "pensamiento_corto": "Leo la cotización recién subida de Montajes Quebrada Verde",
      "personaje": "uni",
      "resultado": {
        "archivo": "cotizacion-ejemplo.csv",
        "avisos_lectura": [],
        "cuadra": true,
        "lineas_dudosas": [],
        "n_lineas": 15,
        "neto_ofertado_clp": 183458800.0,
        "oferente": "Montajes Quebrada Verde",
        "tolerancia_pct": 1.0,
        "total_declarado_clp": 183458800.0
      },
      "resultado_resumido": "Montajes Quebrada Verde: 15 líneas, neto $183.458.800, cuadra, 0 dudosas"
    },
    {
      "argumentos": {
        "licitacion_id": "mirador-sanitarias",
        "oferente": "Montajes Quebrada Verde"
      },
      "herramienta": "comparar_con_oferentes",
      "n": 2,
      "pensamiento_corto": "Comparo a Montajes Quebrada Verde con los demás oferentes",
      "personaje": "compi",
      "resultado": {
        "alertas": [
          {
            "codigo": "NB-ALC-PVC-110",
            "delta_pct": -59.3,
            "diferencia_clp": 14861600,
            "estado": "pendiente",
            "fuente": {
              "archivo": "cotizacion-ejemplo.csv",
              "fila": 5
            },
            "hallazgo_id": "mirador-sanitarias-cantidad_baja-montajes-quebrada-verde-nb-alc-pvc-110",
            "partida": "Cañería PVC 110 mm alcantarillado",
            "referencia": 2409,
            "tipo": "cantidad_baja",
            "unidad": "ML",
            "valor": 980
          },
          {
            "codigo": "NB-RSE-ACE-100",
            "delta_pct": 155.7,
            "diferencia_clp": null,
            "estado": "pendiente",
            "fuente": {
              "archivo": "cotizacion-ejemplo.csv",
              "fila": 12
            },
            "hallazgo_id": "mirador-sanitarias-precio_fuera_de_rango-montajes-quebrada-verde-nb-rse-ace-100",
            "partida": "Red seca acero 100 mm",
            "referencia": 52004,
            "tipo": "precio_fuera_de_rango",
            "unidad": "ML",
            "valor": 133000
          }
        ],
        "fuente": "Paso 04: cantidades contra la mediana de los demás oferentes y precios contra lo ya pagado",
        "n_alertas": 2,
        "oferente": "Montajes Quebrada Verde"
      },
      "resultado_resumido": "Montajes Quebrada Verde: 2 alertas: cantidad baja, precio fuera de rango"
    }
  ],
  "preguntas": [],
  "proveedor": null,
  "recomendacion": "Revisa los hallazgos de esta cotización y el borrador de consulta antes de enviarlo. La adjudicación es tuya.",
  "resumen": "Revisé la cotización nueva de Montajes Quebrada Verde: 15 líneas, 2 alertas contra los demás oferentes y ninguna línea dudosa pendiente. Todas las cifras vienen de las cotizaciones y los datos cargado…",
  "terminado_por": "terminar"
}
```

</details>

### Ver la última corrida del agente

`GET /api/estudio/licitaciones/{licitacion_id}/agente`

La última bitácora guardada, con `desde_cache: true` y `canal` (por dónde llegó lo que la gatilló: `subida`, `correo`, `manual`, o null si es anterior al campo).

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** objeto con `alcance`, `aviso`, `aviso_modelo`, `canal`, `corrida_id`, `creada_en`, `desde_cache`, `duracion_s`, `licitacion_id`, `llamadas_modelo`, `llamadas_redactor`, `modelo`…
- **Errores:** `404` La licitación no existe o el agente aún no la revisa (usa POST). · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/agente"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "alcance": "cotizacion:Montajes Quebrada Verde",
  "aviso": null,
  "aviso_modelo": null,
  "canal": "subida",
  "corrida_id": "b9129c855360",
  "creada_en": "2026-12-19T12:59:56+00:00",
  "desde_cache": true,
  "duracion_s": 0.0,
  "licitacion_id": "mirador-sanitarias",
  "llamadas_modelo": 0,
  "llamadas_redactor": 0,
  "modelo": null,
  "modo": "guion",
  "pasos": [
    {
      "argumentos": {
        "licitacion_id": "mirador-sanitarias",
        "oferente": "Montajes Quebrada Verde"
      },
      "herramienta": "leer_cotizacion",
      "n": 1,
      "pensamiento_corto": "Leo la cotización recién subida de Montajes Quebrada Verde",
      "personaje": "uni",
      "resultado": {
        "archivo": "cotizacion-ejemplo.csv",
        "avisos_lectura": [],
        "cuadra": true,
        "lineas_dudosas": [],
        "n_lineas": 15,
        "neto_ofertado_clp": 183458800.0,
        "oferente": "Montajes Quebrada Verde",
        "tolerancia_pct": 1.0,
        "total_declarado_clp": 183458800.0
      },
      "resultado_resumido": "Montajes Quebrada Verde: 15 líneas, neto $183.458.800, cuadra, 0 dudosas"
    },
    {
      "argumentos": {
        "licitacion_id": "mirador-sanitarias",
        "oferente": "Montajes Quebrada Verde"
      },
      "herramienta": "comparar_con_oferentes",
      "n": 2,
      "pensamiento_corto": "Comparo a Montajes Quebrada Verde con los demás oferentes",
      "personaje": "compi",
      "resultado": {
        "alertas": [
          {
            "codigo": "NB-ALC-PVC-110",
            "delta_pct": -59.3,
            "diferencia_clp": 14861600,
            "estado": "pendiente",
            "fuente": {
              "archivo": "cotizacion-ejemplo.csv",
              "fila": 5
            },
            "hallazgo_id": "mirador-sanitarias-cantidad_baja-montajes-quebrada-verde-nb-alc-pvc-110",
            "partida": "Cañería PVC 110 mm alcantarillado",
            "referencia": 2409,
            "tipo": "cantidad_baja",
            "unidad": "ML",
            "valor": 980
          },
          {
            "codigo": "NB-RSE-ACE-100",
            "delta_pct": 155.7,
            "diferencia_clp": null,
            "estado": "pendiente",
            "fuente": {
              "archivo": "cotizacion-ejemplo.csv",
              "fila": 12
            },
            "hallazgo_id": "mirador-sanitarias-precio_fuera_de_rango-montajes-quebrada-verde-nb-rse-ace-100",
            "partida": "Red seca acero 100 mm",
            "referencia": 52004,
            "tipo": "precio_fuera_de_rango",
            "unidad": "ML",
            "valor": 133000
          }
        ],
        "fuente": "Paso 04: cantidades contra la mediana de los demás oferentes y precios contra lo ya pagado",
        "n_alertas": 2,
        "oferente": "Montajes Quebrada Verde"
      },
      "resultado_resumido": "Montajes Quebrada Verde: 2 alertas: cantidad baja, precio fuera de rango"
    }
  ],
  "preguntas": [],
  "proveedor": null,
  "recomendacion": "Revisa los hallazgos de esta cotización y el borrador de consulta antes de enviarlo. La adjudicación es tuya.",
  "resumen": "Revisé la cotización nueva de Montajes Quebrada Verde: 15 líneas, 2 alertas contra los demás oferentes y ninguna línea dudosa pendiente. Todas las cifras vienen de las cotizaciones y los datos cargado…",
  "terminado_por": "terminar"
}
```

</details>

### Listar las corridas guardadas del agente

`GET /api/estudio/licitaciones/{licitacion_id}/corridas`

`?limite=20` (1 a 100). `{licitacion_id, total, corridas: [{corrida_id, creada_en, duracion_s, modo, alcance, canal, terminado_por, resumen, recomendacion, n_pasos, n_preguntas}]}`, la más reciente primero. `canal`: `subida` (web), `correo`, `manual` (POST /agente) o null en las antiguas. Reiniciar la licitación las borra.

- **Entrada:** `licitacion_id` (path, string); `limite` (query, integer, por defecto `20`)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` `limite` fuera de 1 a 100. También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/corridas"
```

### Ver una corrida guardada del agente

`GET /api/estudio/licitaciones/{licitacion_id}/corridas/{corrida_id}`

La corrida completa (pasos, preguntas, resumen, recomendación, `canal`), como `GET /agente`.

- **Entrada:** `licitacion_id` (path, string); `corrida_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe o no tiene esa corrida. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/corridas/{corrida_id}"
```

## 5. Consultar al oferente

### Redactar el borrador de consulta al oferente

`POST /api/estudio/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta`

Arma (con el modelo, o con plantilla si no hay) un borrador de consulta sobre el hallazgo y lo guarda. No envía nada. Máx. 10 por minuto por IP.

- **Entrada:** `licitacion_id` (path, string); `hallazgo_id` (path, string)
- **Salida (200):** objeto con `asunto`, `aviso_modelo`, `cifras_citadas`, `cuerpo`, `desde_cache`, `generado_por`, `hallazgo_id`, `oferente`
- **Errores:** `404` La licitación o el hallazgo no existe. · `422` Ese hallazgo no amerita consulta. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/hallazgos/<hallazgo_id>/consulta"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
  "aviso_modelo": null,
  "cifras_citadas": [
    {
      "etiqueta": "cantidad_cotizada",
      "texto": "1.394 ML",
      "valor": 1394
    }
  ],
  "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
  "desde_cache": false,
  "generado_por": "plantilla",
  "hallazgo_id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
  "oferente": "Aqua Montaje"
}
```

</details>

### Marcar la consulta como enviada

`POST /api/estudio/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/enviada`

Cuerpo opcional `{asunto?, cuerpo?}` con el texto final. Canal manual: la persona la envió por su cuenta; aquí solo se registra. Máx. 10 por minuto por IP.

- **Entrada:** `licitacion_id` (path, string); `hallazgo_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** objeto con `actualizado_en`, `asunto`, `borrador`, `canal`, `codigo`, `creado_en`, `cuerpo`, `enviada_en`, `envio`, `estado`, `hallazgo_id`, `licitacion_id`…
- **Errores:** `404` La licitación o el hallazgo no existe. · `409` La consulta no está en un estado que permita enviarla. · `422` No hay borrador para ese hallazgo. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/hallazgos/<hallazgo_id>/consulta/enviada"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "actualizado_en": "2026-12-19T12:59:56+00:00",
  "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
  "borrador": {
    "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
    "creado_en": "2026-12-19T12:59:56+00:00",
    "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
    "generado_por": "plantilla"
  },
  "canal": "manual",
  "codigo": "NB-ALC-PVC-075",
  "creado_en": "2026-12-19T12:59:56+00:00",
  "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
  "enviada_en": "2026-12-19T12:59:56+00:00",
  "envio": {
    "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
    "canal": "manual",
    "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
    "enviada_en": "2026-12-19T12:59:56+00:00"
  },
  "estado": "enviada",
  "hallazgo_id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
  "licitacion_id": "mirador-sanitarias",
  "oferente": "Aqua Montaje",
  "origen": {
    "archivo": "AM_presup_v2.xlsx",
    "fila": 6,
    "hoja": "Detalle"
  },
  "partida_nombre": "Cañería PVC 75 mm alcantarillado",
  "pu_original": null,
  "respuestas": [],
  "tipo": "codigo_dudoso",
  "ultima_respuesta": null,
  "unidad": "ML",
  "valor_original": 1394
}
```

</details>

### Registrar la respuesta del oferente

`POST /api/estudio/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/respuesta`

Cuerpo `{texto, cantidad_corregida?, precio_corregido?, adjunta_partida?, criterio?}`. Guarda la respuesta, aplica la corrección y devuelve el hallazgo y el ranking antes y después. `criterio` (o `preset`, como en GET /ranking; en el cuerpo o en la query) elige el ranking; por defecto `equilibrado`. Si la corrección deja la partida con un hallazgo de otro tipo (p. ej. de cantidad baja a alta), vuelve en `hallazgo_despues` con `hallazgo_cambio_id: true` e `id_nuevo`. `cerrado` dice si el hallazgo ya no aparece en GET /hallazgos. Máx. 10 por minuto por IP.

- **Entrada:** `licitacion_id` (path, string); `hallazgo_id` (path, string); `criterio` (query, ); `preset` (query, ); cuerpo JSON: `texto`, `cantidad_corregida`?, `precio_corregido`?, `adjunta_partida`?, `criterio`?, `preset`?, `autor`?
- **Salida (200):** objeto con `cerrado`, `consulta`, `hallazgo_antes`, `hallazgo_cambio_id`, `hallazgo_despues`, `id_nuevo`, `nota`, `ranking`
- **Errores:** `404` La licitación o el hallazgo no existe. · `409` La consulta aún no se marca como enviada. · `422` Corrección inválida, respuesta vacía o criterio desconocido. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/hallazgos/<hallazgo_id>/consulta/respuesta" \
  -H 'Content-Type: application/json' \
  -d '{"texto": "Texto de ejemplo"}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "cerrado": false,
  "consulta": {
    "actualizado_en": "2026-12-19T12:59:56+00:00",
    "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
    "borrador": {
      "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
      "creado_en": "2026-12-19T12:59:56+00:00",
      "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
      "generado_por": "plantilla"
    },
    "canal": "manual",
    "codigo": "NB-ALC-PVC-075",
    "creado_en": "2026-12-19T12:59:56+00:00",
    "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
    "enviada_en": "2026-12-19T12:59:56+00:00",
    "envio": {
      "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
      "canal": "manual",
      "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
      "enviada_en": "2026-12-19T12:59:56+00:00"
    },
    "estado": "respondida",
    "hallazgo_id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
    "licitacion_id": "mirador-sanitarias",
    "oferente": "Aqua Montaje",
    "origen": {
      "archivo": "AM_presup_v2.xlsx",
      "fila": 6,
      "hoja": "Detalle"
    },
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "pu_original": null,
    "respuestas": [
      {
        "adjunta_partida": false,
        "aviso_modelo": null,
        "correccion": null,
        "motivo_propuesta": null,
        "propone_resuelto": null,
        "recibida_en": "2026-12-19T12:59:56+00:00",
        "resumen": "Revisamos la cantidad: corresponde a lo del plano.",
        "resumen_por": "texto",
        "texto": "Revisamos la cantidad: corresponde a lo del plano."
      }
    ],
    "tipo": "codigo_dudoso",
    "ultima_respuesta": {
      "adjunta_partida": false,
      "aviso_modelo": null,
      "correccion": null,
      "motivo_propuesta": null,
      "propone_resuelto": null,
      "recibida_en": "2026-12-19T12:59:56+00:00",
      "resumen": "Revisamos la cantidad: corresponde a lo del plano.",
      "resumen_por": "texto",
      "texto": "Revisamos la cantidad: corresponde a lo del plano."
    },
    "unidad": "ML",
    "valor_original": 1394
  },
  "hallazgo_antes": {
    "codigo": "NB-ALC-PVC-075",
    "codigo_sugerido": "NB-ALC-PVC-075",
    "confianza": 0.43,
    "delta_pct": 3.7,
    "estado": "pendiente",
    "fuente": {
      "archivo": "AM_presup_v2.xlsx",
      "fila": 6,
      "hoja": "Detalle"
    },
    "fuentes": [
      {
        "texto": "Diccionario de sinónimos Brickies: sin coincidencia exacta; se propone la partida cuyo nombre más se parece al de la línea",
        "url": null
      }
    ],
    "id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
    "oferente": "Aqua Montaje",
    "oferente_corto": "Aqua",
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "paso": "03",
    "pilar": null,
    "referencia": 1344,
    "referencia_publica": {
      "codigo": "NB-ALC-PVC-075",
      "fuentes": [
        {
          "anio": 2026,
          "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
          "pagina": "página 14 del PDF",
          "proxy": false,
          "region": "03 Atacama",
          "uf_unidad": 0.2021,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
        },
        {
          "anio": 2026,
          "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
          "pagina": "página 8 del PDF",
          "proxy": false,
          "region": "04 Coquimbo",
          "uf_unidad": 0.2063,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
        }
      ],
      "incluye_proxy": false,
      "max_uf": 0.2925,
      "mediana_uf": 0.2042,
      "min_uf": 0.1452,
      "n": 10,
      "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
      "unidad": "m"
    },
    "sinonimo_aprendido": null,
    "texto_original": "Tubería sanitaria tipo pesado",
    "tipo": "codigo_dudoso",
    "unidad": "ML",
    "valor": 1394
  },
  "hallazgo_cambio_id": false,
  "hallazgo_despues": {
    "codigo": "NB-ALC-PVC-075",
    "codigo_sugerido": "NB-ALC-PVC-075",
    "confianza": 0.43,
    "delta_pct": 3.7,
    "estado": "pendiente",
    "fuente": {
      "archivo": "AM_presup_v2.xlsx",
      "fila": 6,
      "hoja": "Detalle"
    },
    "fuentes": [
      {
        "texto": "Diccionario de sinónimos Brickies: sin coincidencia exacta; se propone la partida cuyo nombre más se parece al de la línea",
        "url": null
      }
    ],
    "id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
    "oferente": "Aqua Montaje",
    "oferente_corto": "Aqua",
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "paso": "03",
    "pilar": null,
    "referencia": 1344,
    "referencia_publica": {
      "codigo": "NB-ALC-PVC-075",
      "fuentes": [
        {
          "anio": 2026,
          "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
          "pagina": "página 14 del PDF",
          "proxy": false,
          "region": "03 Atacama",
          "uf_unidad": 0.2021,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
        },
        {
          "anio": 2026,
          "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
          "pagina": "página 8 del PDF",
          "proxy": false,
          "region": "04 Coquimbo",
          "uf_unidad": 0.2063,
          "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
        }
      ],
      "incluye_proxy": false,
      "max_uf": 0.2925,
      "mediana_uf": 0.2042,
      "min_uf": 0.1452,
      "n": 10,
      "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
      "unidad": "m"
    },
    "sinonimo_aprendido": null,
    "texto_original": "Tubería sanitaria tipo pesado",
    "tipo": "codigo_dudoso",
    "unidad": "ML",
    "valor": 1394
  },
  "id_nuevo": null,
  "nota": null,
  "ranking": null
}
```

</details>

### Listar las consultas de una licitación

`GET /api/estudio/licitaciones/{licitacion_id}/consultas`

Cada consulta con su estado (borrador, enviada, respondida) y su historia.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** lista de objetos con `actualizado_en`, `asunto`, `borrador`, `canal`, `codigo`, `creado_en`, `cuerpo`, `enviada_en`, `envio`, `estado`, `hallazgo_id`, `hallazgo_vigente`…
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/consultas"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "actualizado_en": "2026-12-19T12:59:56+00:00",
    "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
    "borrador": {
      "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
      "creado_en": "2026-12-19T12:59:56+00:00",
      "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
      "generado_por": "plantilla"
    },
    "canal": "manual",
    "codigo": "NB-ALC-PVC-075",
    "creado_en": "2026-12-19T12:59:56+00:00",
    "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
    "enviada_en": "2026-12-19T12:59:56+00:00",
    "envio": {
      "asunto": "Consulta por la línea «Tubería sanitaria tipo pesado»",
      "canal": "manual",
      "cuerpo": "Estimados Aqua Montaje:\n\nEn su cotización (AM_presup_v2.xlsx, fila 6) aparece la línea «Tubería sanitaria tipo pesado» por 1.394 ML. ¿Nos confirman que corresponde a Cañería PVC 75 mm alcantarillado? …",
      "enviada_en": "2026-12-19T12:59:56+00:00"
    },
    "estado": "respondida",
    "hallazgo_id": "mirador-sanitarias-codigo_dudoso-aqua-montaje-nb-alc-pvc-075-2523e96b",
    "hallazgo_vigente": true,
    "licitacion_id": "mirador-sanitarias",
    "oferente": "Aqua Montaje",
    "origen": {
      "archivo": "AM_presup_v2.xlsx",
      "fila": 6,
      "hoja": "Detalle"
    },
    "partida_nombre": "Cañería PVC 75 mm alcantarillado",
    "pu_original": null,
    "respuestas": [
      {
        "adjunta_partida": false,
        "aviso_modelo": null,
        "correccion": null,
        "motivo_propuesta": null,
        "propone_resuelto": null,
        "recibida_en": "2026-12-19T12:59:56+00:00",
        "resumen": "Revisamos la cantidad: corresponde a lo del plano.",
        "resumen_por": "texto",
        "texto": "Revisamos la cantidad: corresponde a lo del plano."
      }
    ],
    "tipo": "codigo_dudoso",
    "ultima_respuesta": {
      "adjunta_partida": false,
      "aviso_modelo": null,
      "correccion": null,
      "motivo_propuesta": null,
      "propone_resuelto": null,
      "recibida_en": "2026-12-19T12:59:56+00:00",
      "resumen": "Revisamos la cantidad: corresponde a lo del plano.",
      "resumen_por": "texto",
      "texto": "Revisamos la cantidad: corresponde a lo del plano."
    },
    "unidad": "ML",
    "valor_original": 1394
  }
]
```

</details>

## 6. Negociar y adjudicar

### Ranking ponderado de oferentes

`GET /api/estudio/licitaciones/{licitacion_id}/ranking`

Ranking del paso 06 según `preset` (precio, equilibrado, cumplimiento o integral), con pesos, puntajes por criterio y por qué cada oferente queda donde queda. `integral` pondera además el criterio `condiciones` (condiciones comerciales y desvío contra el presupuesto). Cada oferente trae `alertas_comerciales: [{tipo, texto, impacto, puntos}]` en todo preset (`puntos` restan solo si el preset pondera `condiciones`). Trae `versiones_por_oferente` como `GET /licitaciones/{id}`.

- **Entrada:** `licitacion_id` (path, string); `preset` (query, string, por defecto `equilibrado`)
- **Salida (200):** objeto con `nota_pilares`, `oferentes`, `pesos`, `pilares`, `preset`, `sin_datos`, `versiones_por_oferente`
- **Errores:** `404` La licitación no existe. · `422` Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o integral). También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/ranking"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "nota_pilares": "Pilares CChC ponderados: productividad, cadena_de_valor, seguridad, trabajadores, medio_ambiente. Gobernanza no se pondera: es la trazabilidad (toda cifra con fuente). Comunidad queda fuera del estudi…",
  "oferentes": [
    {
      "ajustado": 172815290,
      "alertas_comerciales": [],
      "historial": "3 contratos · sin aumentos",
      "oferente": "Sanitaria Cordillera",
      "oferente_corto": "Cordillera",
      "ofertado": 172815290,
      "por_criterio": {
        "cumplimiento": 100.0,
        "plazo": 100.0,
        "precio_ajustado": 100.0,
        "seguridad_y_residuos": 98.8
      },
      "por_pilar": {
        "cadena_de_valor": 100.0,
        "medio_ambiente": 100.0,
        "productividad": 100.0,
        "seguridad": 97.5,
        "trabajadores": 100.0
      },
      "posicion": 1,
      "posicion_ajustado": 1,
      "posicion_por_precio": 2,
      "puntaje": 100,
      "puntos_condiciones": 0,
      "sin_historia": false,
      "vs_presupuesto": {
        "diferencia_ajustado_clp": 2509854,
        "diferencia_ajustado_pct": 1.5,
        "diferencia_clp": 2509854,
        "diferencia_pct": 1.5
      }
    },
    {
      "ajustado": 185272863,
      "alertas_comerciales": [
        {
          "impacto": "alto",
          "puntos": 20,
          "texto": "Pide 30 % de anticipo, sobre el máximo de 20 %",
          "tipo": "anticipo_alto"
        }
      ],
      "historial": "2 contratos · sin aumentos",
      "oferente": "Aqua Montaje",
      "oferente_corto": "Aqua",
      "ofertado": 189460722,
      "por_criterio": {
        "cumplimiento": 97.3,
        "plazo": 100.0,
        "precio_ajustado": 78.4,
        "seguridad_y_residuos": 95.0
      },
      "por_pilar": {
        "cadena_de_valor": 98.2,
        "medio_ambiente": 100.0,
        "productividad": 78.4,
        "seguridad": 90.0,
        "trabajadores": 100.0
      },
      "posicion": 2,
      "posicion_ajustado": 4,
      "posicion_por_precio": 5,
      "puntaje": 90,
      "puntos_condiciones": 0,
      "sin_historia": false,
      "vs_presupuesto": {
        "diferencia_ajustado_clp": 14967427,
        "diferencia_ajustado_pct": 8.8,
        "diferencia_clp": 19155286,
        "diferencia_pct": 11.2
      }
    }
  ],
  "pesos": {
    "cumplimiento": 30,
    "plazo": 20,
    "precio_ajustado": 40,
    "seguridad_y_residuos": 10
  },
  "pilares": {
    "cadena_de_valor": 44,
    "medio_ambiente": 5,
    "productividad": 40,
    "seguridad": 5,
    "trabajadores": 6
  },
  "preset": "equilibrado",
  "sin_datos": [],
  "versiones_por_oferente": [
    {
      "n_versiones": 1,
      "oferente": "Sanitaria Cordillera",
      "oferente_corto": "Cordillera",
      "vigente": 1
    },
    {
      "n_versiones": 1,
      "oferente": "Hidro Norte",
      "oferente_corto": "Hidro Norte",
      "vigente": 1
    }
  ]
}
```

</details>

### Adjudicar a un oferente

`POST /api/estudio/licitaciones/{licitacion_id}/adjudicacion`

Cuerpo `{oferente, criterio?, autor?}`: registra la decisión de la persona y el criterio (preset) con que se tomó; `preset` vale como sinónimo y sin ninguno se guarda `equilibrado`. `oferente` acepta el nombre o el corto, sin importar mayúsculas ni tildes; se guarda y devuelve el nombre completo. Con la licitación adjudicada ya no se reemplazan cotizaciones (409 en la subida, el correo y las versiones). Si había un cierre de contrato con otro oferente, se borra junto con lo que sumó a la memoria: la respuesta lo dice en `borro_cierre`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: `oferente`, `autor`?, `criterio`?, `preset`?
- **Salida (200):** objeto con `borro_cierre`, `licitacion`, `oferente`, `registrada_en`
- **Errores:** `404` La licitación o el oferente no existe. · `422` Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o integral). También: cuerpo o parámetros inválidos.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/adjudicacion" \
  -H 'Content-Type: application/json' \
  -d '{"oferente": "Montajes Quebrada Verde"}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "borro_cierre": false,
  "licitacion": "mirador-sanitarias",
  "oferente": "Sanitaria Cordillera",
  "registrada_en": "2026-12-19T12:59:56+00:00"
}
```

</details>

### Listar las rondas de mejor oferta

`GET /api/estudio/licitaciones/{licitacion_id}/rondas`

Cada ronda con sus oferentes, fecha límite, borrador de solicitud y quién respondió.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/rondas"
```

### Abrir una ronda de mejor oferta

`POST /api/estudio/licitaciones/{licitacion_id}/rondas`

Cuerpo `{oferentes?, fecha_limite, nota?, preset?, autor?}`. Por omisión invita a los 3 primeros del ranking con el criterio del mandante. Guarda la foto del ranking y un borrador de la solicitud (modelo o plantilla; no se envía). Mientras está abierta, las subidas de esos oferentes quedan como versión de la ronda. Máx. 10 por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: `oferentes`?, `fecha_limite`, `nota`?, `preset`?, `autor`?
- **Salida (200):** JSON
- **Errores:** `400` Fecha límite inválida o pasada, oferente que no cotizó o preset desconocido. · `404` La licitación no existe. · `409` Ya hay una ronda abierta. · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/rondas" \
  -H 'Content-Type: application/json' \
  -d '{"fecha_limite": "..."}'
```

### Cerrar una ronda de mejor oferta

`POST /api/estudio/licitaciones/{licitacion_id}/rondas/{numero}/cerrar`

Devuelve el ranking antes y después de la ronda, el ahorro por oferente y el ahorro total contra la ronda anterior. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); `numero` (path, integer); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `404` La licitación o la ronda no existe. · `409` La ronda ya está cerrada. · `422` Validation Error

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/rondas/{numero}/cerrar"
```

## 7. Informe y exportes

### Descargar el cuadro comparativo (Excel)

`GET /api/estudio/licitaciones/{licitacion_id}/cuadro.xlsx`

Hojas Resumen, Partidas y Hallazgos, según `criterio`. Responde el archivo como adjunto.

- **Entrada:** `licitacion_id` (path, string); `criterio` (query, string, por defecto `equilibrado`)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o integral). También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/cuadro.xlsx" \
  -o cuadro.xlsx
```

### Descargar el informe de adjudicación (PDF)

`GET /api/estudio/licitaciones/{licitacion_id}/informe.pdf`

Ranking, por qué la más barata no quedó primera, hallazgos con la decisión de la persona y bitácora del agente, según `criterio`.

- **Entrada:** `licitacion_id` (path, string); `criterio` (query, string, por defecto `equilibrado`)
- **Salida (200):** JSON
- **Errores:** `404` La licitación no existe. · `422` Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o integral). También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/informe.pdf" \
  -o informe.pdf
```

### Contexto de la licitación para CAD

`GET /api/estudio/licitaciones/{licitacion_id}/contexto-cad`

Contrato con `/api/cad` (pasos 07-10): adjudicación, precios de complementos y ranking según `preset`. `licitacion.especialidad` es el texto libre de la licitación; cada precio trae `origen` (`licitacion` o `complemento`); `adjudicacion.criterio` es el preset con que se adjudicó (null si la adjudicación es anterior) y `adjudicacion.preset` repite el del query.

- **Entrada:** `licitacion_id` (path, string); `preset` (query, string, por defecto `equilibrado`)
- **Salida (200):** objeto con `adjudicacion`, `licitacion`, `pesos_mandante`, `precios_uf`, `proyecto_tipo`, `uf_del_dia`
- **Errores:** `404` La licitación no existe. · `422` Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o integral). También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/contexto-cad"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "adjudicacion": {
    "criterio": "equilibrado",
    "fecha": "2026-12-19T12:59:56+00:00",
    "oferente": "Sanitaria Cordillera",
    "oferente_corto": "Cordillera",
    "preset": "equilibrado"
  },
  "licitacion": {
    "comuna": "Valparaíso",
    "especialidad": "Instalaciones sanitarias",
    "id": "mirador-sanitarias",
    "nombre": "Sanitarias",
    "region": "05"
  },
  "pesos_mandante": {
    "cadena_de_valor": 44,
    "medio_ambiente": 5,
    "productividad": 40,
    "seguridad": 5,
    "trabajadores": 6
  },
  "precios_uf": [
    {
      "codigo_nb": "NB-EXC-ZAN-000",
      "fecha": "2026-11-30",
      "ficticio": true,
      "fuentes": [
        {
          "texto": "Contrato de subcontrato cerrado · Condominio Los Aromos, 15 de marzo de 2024 (dato sintético)",
          "url": null
        },
        {
          "texto": "Contrato de subcontrato cerrado · Torre Bahía, 15 de abril de 2025 (dato sintético)",
          "url": null
        }
      ],
      "historia_insuficiente": false,
      "n_registros": 6,
      "nota": null,
      "origen": "licitacion",
      "region": "05",
      "uf_por_unidad": 0.3431,
      "unidad": "m3"
    },
    {
      "codigo_nb": "NB-REL-ZAN-000",
      "fecha": "2026-11-30",
      "ficticio": true,
      "fuentes": [
        {
          "texto": "Contrato de subcontrato cerrado · Condominio Los Aromos, 15 de marzo de 2024 (dato sintético)",
          "url": null
        },
        {
          "texto": "Contrato de subcontrato cerrado · Torre Bahía, 15 de abril de 2025 (dato sintético)",
          "url": null
        }
      ],
      "historia_insuficiente": false,
      "n_registros": 6,
      "nota": null,
      "origen": "licitacion",
      "region": "05",
      "uf_por_unidad": 0.3055,
      "unidad": "m3"
    }
  ],
  "proyecto_tipo": null,
  "uf_del_dia": {
    "fecha": "2026-12-18",
    "ficticio": true,
    "fuente": {
      "texto": "Valor de respaldo copiado a mano, por si el servicio de la UF no responde",
      "url": null
    },
    "valor_clp": 41574.08
  }
}
```

</details>

## 8. Cierre

### Registrar el cierre del contrato

`POST /api/estudio/licitaciones/{licitacion_id}/cierre`

Paso 11. Cuerpo `{monto_final_clp, fecha_termino, atraso_dias, aumentos?, ppc?, nota?, autor?}`. Compara lo adjudicado con lo pagado (en UF de cada fecha) y alimenta la ficha del proveedor y el histórico. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `licitacion_id` (path, string); cuerpo JSON: `monto_final_clp`, `fecha_termino`, `atraso_dias`, `aumentos`?, `ppc`?, `nota`?, `autor`?
- **Salida (200):** objeto con `aumento_obra_pct`, `cierre`, `ficha_antes`, `ficha_despues`, `precios_agregados`
- **Errores:** `400` Datos del cierre inválidos. · `404` La licitación no existe. · `409` La licitación aún no está adjudicada. · `422` Validation Error · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/licitaciones/mirador-sanitarias/cierre" \
  -H 'Content-Type: application/json' \
  -d '{"monto_final_clp": 1, "fecha_termino": "...", "atraso_dias": 1}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "aumento_obra_pct": -43.0,
  "cierre": {
    "atraso_dias": 12,
    "aumento_obra_pct": -43.0,
    "aumentos": [],
    "autor": "sin nombre",
    "avisos": [
      "Sin UF del 30 de noviembre: los precios se llevaron a UF con la del 18 de diciembre (aproximado)."
    ],
    "contrato": {
      "atraso_dias": 12,
      "aumento_pct": -43.0,
      "obra": "Mirador del Puerto · Sanitarias",
      "partidas_con_aumento": []
    },
    "fecha_termino": "2026-11-30",
    "licitacion_id": "mirador-sanitarias",
    "monto_adjudicado_clp": 172815290.0,
    "monto_final_clp": 98500000.0,
    "n_precios": 15,
    "nota": null,
    "obra": "Mirador del Puerto · Sanitarias",
    "oferente": "Sanitaria Cordillera",
    "origen": "cierre:mirador-sanitarias",
    "ppc": null,
    "reemplaza_cierre_previo": false,
    "region": "05",
    "registrado_en": "2026-12-19T12:59:56+00:00",
    "rut": "76.111.111-1",
    "uf": {
      "aproximada": true,
      "fecha": "2026-12-18",
      "valor_clp": 41574.08
    }
  },
  "ficha_antes": {
    "contratos": [
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Edificio Costanera",
        "partidas_con_aumento": []
      },
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Parque Quilpué",
        "partidas_con_aumento": []
      }
    ],
    "destaca": false,
    "indicadores": [
      {
        "clave": "ppc",
        "explicacion": "PPC 86 % (referencia 80 %); CNC: clima (2), falta de información (2)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      },
      {
        "clave": "aumentos_de_obra",
        "explicacion": "0 de 3 contratos con aumento de obra (promedio 0 %)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      }
    ],
    "oferente": "Sanitaria Cordillera",
    "ppc": 86.0,
    "rut": "76.111.111-1",
    "sin_historia": false
  },
  "ficha_despues": {
    "contratos": [
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Edificio Costanera",
        "partidas_con_aumento": []
      },
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Parque Quilpué",
        "partidas_con_aumento": []
      }
    ],
    "destaca": true,
    "indicadores": [
      {
        "clave": "ppc",
        "explicacion": "PPC 86 % (referencia 80 %); CNC: clima (2), falta de información (2)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      },
      {
        "clave": "aumentos_de_obra",
        "explicacion": "0 de 4 contratos con aumento de obra (promedio -10,8 %)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      }
    ],
    "oferente": "Sanitaria Cordillera",
    "ppc": 86.0,
    "rut": "76.111.111-1",
    "sin_historia": false
  },
  "precios_agregados": [
    {
      "aumento_clp": 0.0,
      "cantidad": 1324.0,
      "codigo": "NB-ALC-PVC-075",
      "fecha": "2026-11-30",
      "origen": "cierre:mirador-sanitarias",
      "precio_uf": 0.154567,
      "pu_clp": 6426.0,
      "pu_final_clp": 6426.0,
      "uf_aproximada": true,
      "unidad": "m"
    },
    {
      "aumento_clp": 0.0,
      "cantidad": 2409.0,
      "codigo": "NB-ALC-PVC-110",
      "fecha": "2026-11-30",
      "origen": "cierre:mirador-sanitarias",
      "precio_uf": 0.230095,
      "pu_clp": 9566.0,
      "pu_final_clp": 9566.0,
      "uf_aproximada": true,
      "unidad": "m"
    }
  ]
}
```

</details>

### Ver el cierre del contrato

`GET /api/estudio/licitaciones/{licitacion_id}/cierre`

El cierre guardado, con desvíos de monto y plazo.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** objeto con `aumento_obra_pct`, `cierre`, `ficha_antes`, `ficha_despues`, `precios_agregados`
- **Errores:** `404` La licitación no existe o aún no tiene cierre. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/cierre"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "aumento_obra_pct": -43.0,
  "cierre": {
    "atraso_dias": 12,
    "aumento_obra_pct": -43.0,
    "aumentos": [],
    "autor": "sin nombre",
    "avisos": [
      "Sin UF del 30 de noviembre: los precios se llevaron a UF con la del 18 de diciembre (aproximado)."
    ],
    "contrato": {
      "atraso_dias": 12,
      "aumento_pct": -43.0,
      "obra": "Mirador del Puerto · Sanitarias",
      "partidas_con_aumento": []
    },
    "fecha_termino": "2026-11-30",
    "licitacion_id": "mirador-sanitarias",
    "monto_adjudicado_clp": 172815290.0,
    "monto_final_clp": 98500000.0,
    "n_precios": 15,
    "nota": null,
    "obra": "Mirador del Puerto · Sanitarias",
    "oferente": "Sanitaria Cordillera",
    "origen": "cierre:mirador-sanitarias",
    "ppc": null,
    "region": "05",
    "registrado_en": "2026-12-19T12:59:56+00:00",
    "rut": "76.111.111-1",
    "uf": {
      "aproximada": true,
      "fecha": "2026-12-18",
      "valor_clp": 41574.08
    }
  },
  "ficha_antes": {
    "contratos": [
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Edificio Costanera",
        "partidas_con_aumento": []
      },
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Parque Quilpué",
        "partidas_con_aumento": []
      }
    ],
    "destaca": false,
    "indicadores": [
      {
        "clave": "ppc",
        "explicacion": "PPC 86 % (referencia 80 %); CNC: clima (2), falta de información (2)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      },
      {
        "clave": "aumentos_de_obra",
        "explicacion": "0 de 3 contratos con aumento de obra (promedio 0 %)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      }
    ],
    "oferente": "Sanitaria Cordillera",
    "ppc": 86.0,
    "rut": "76.111.111-1",
    "sin_historia": false
  },
  "ficha_despues": {
    "contratos": [
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Edificio Costanera",
        "partidas_con_aumento": []
      },
      {
        "atraso_dias": 0,
        "aumento_pct": 0.0,
        "obra": "Parque Quilpué",
        "partidas_con_aumento": []
      }
    ],
    "destaca": true,
    "indicadores": [
      {
        "clave": "ppc",
        "explicacion": "PPC 86 % (referencia 80 %); CNC: clima (2), falta de información (2)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      },
      {
        "clave": "aumentos_de_obra",
        "explicacion": "0 de 4 contratos con aumento de obra (promedio -10,8 %)",
        "pilar": "cadena_de_valor",
        "puntaje": 1.0
      }
    ],
    "oferente": "Sanitaria Cordillera",
    "ppc": 86.0,
    "rut": "76.111.111-1",
    "sin_historia": false
  },
  "precios_agregados": [
    {
      "aumento_clp": 0.0,
      "cantidad": 1324.0,
      "codigo": "NB-ALC-PVC-075",
      "fecha": "2026-11-30",
      "origen": "cierre:mirador-sanitarias",
      "precio_uf": 0.154567,
      "pu_clp": 6426.0,
      "pu_final_clp": 6426.0,
      "uf_aproximada": true,
      "unidad": "m"
    },
    {
      "aumento_clp": 0.0,
      "cantidad": 2409.0,
      "codigo": "NB-ALC-PVC-110",
      "fecha": "2026-11-30",
      "origen": "cierre:mirador-sanitarias",
      "precio_uf": 0.230095,
      "pu_clp": 9566.0,
      "pu_final_clp": 9566.0,
      "uf_aproximada": true,
      "unidad": "m"
    }
  ]
}
```

</details>

## Memoria de la empresa

### Resumen del histórico vigente

`GET /api/estudio/historico`

Cuánto viene de la demo, cuánto cargó la empresa y cuánto sumaron los cierres de contrato (`de_cierres`), por código y región y por proveedor, con `origen_dato` (demo, cargado o mixto).

- **Entrada:** nada
- **Salida (200):** objeto con `cierres`, `min_registros_historia`, `persistencia`, `precios`, `proveedores`
- **Errores:** `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s "$API/api/estudio/historico"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "cierres": {
    "lista": [
      {
        "atraso_dias": 12,
        "aumento_obra_pct": -43.0,
        "fecha_termino": "2026-11-30",
        "licitacion_id": "mirador-sanitarias",
        "oferente": "Sanitaria Cordillera",
        "precios": 15,
        "rut": "76.111.111-1"
      }
    ],
    "n": 1,
    "persistencia": "memoria",
    "precios": 15
  },
  "min_registros_historia": 3,
  "persistencia": "memoria",
  "precios": {
    "cargados": 0,
    "de_cierres": 15,
    "demo": 180,
    "modo": "sumar",
    "por_codigo_region": [
      {
        "cargados": 1,
        "codigo": "NB-ALC-PVC-075",
        "de_cierres": 1,
        "demo": 5,
        "origen_dato": "mixto",
        "partida_nombre": "Cañería PVC 75 mm alcantarillado",
        "region": "05",
        "suficiente": true,
        "total": 6
      },
      {
        "cargados": 0,
        "codigo": "NB-ALC-PVC-075",
        "de_cierres": 0,
        "demo": 1,
        "origen_dato": "demo",
        "partida_nombre": "Cañería PVC 75 mm alcantarillado",
        "region": "13",
        "suficiente": false,
        "total": 1
      }
    ],
    "uf_aproximada": true,
    "vigentes": 195
  },
  "proveedores": {
    "cargados": 0,
    "demo": 7,
    "lista": [
      {
        "contratos": 4,
        "nombre": "Sanitaria Cordillera",
        "origen": "demo+cargado",
        "origen_dato": "mixto",
        "ppc": 86,
        "rut": "76.111.111-1"
      },
      {
        "contratos": 3,
        "nombre": "Redes del Pacífico",
        "origen": "demo",
        "origen_dato": "demo",
        "ppc": 64,
        "rut": "76.333.333-3"
      }
    ],
    "modo": "sumar"
  }
}
```

</details>

### Cargar precios pagados

`POST /api/estudio/historico/precios`

Multipart `archivo` (csv o xlsx, máx. 4 MB) y `?modo=sumar|reemplazar`. Devuelve filas leídas, cargadas y dudosas. Máx. 5 escrituras por minuto por IP.

- **Entrada:** `modo` (query, string, por defecto `sumar`); cuerpo multipart: `archivo`?
- **Salida (200):** objeto con `codigos_nuevos_cubiertos`, `filas_cargadas`, `filas_dudosas`, `filas_leidas`, `modo`, `n_filas_dudosas`, `precios_nuevos`, `uf_aproximada`, `uf_usada`
- **Errores:** `400` Falta el archivo, extensión o modo inválido. · `413` El archivo supera el tamaño máximo. · `422` Ninguna fila se pudo cargar (no se cambió nada). También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/historico/precios" \
  -F "archivo=@estudio/ejemplos/historico-precios-ejemplo.csv"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "codigos_nuevos_cubiertos": [
    {
      "codigo": "NB-ENC-CEN-000",
      "partida_nombre": "Centro de enchufe",
      "region": "13",
      "registros": 3
    },
    {
      "codigo": "NB-TAB-DIS-000",
      "partida_nombre": "Tablero de distribución de departamento",
      "region": "13",
      "registros": 4
    }
  ],
  "filas_cargadas": 12,
  "filas_dudosas": [
    {
      "codigo_sugerido": null,
      "fila": 15,
      "hoja": null,
      "motivo": "Sin código: corrígelo o agrega el sinónimo (columna «código» o el nombre del catálogo).",
      "texto": "Trabajos varios de terminación"
    },
    {
      "codigo_sugerido": null,
      "fila": 16,
      "hoja": null,
      "motivo": "Sin precio unitario válido (mayor que cero).",
      "texto": "Centro de iluminación"
    }
  ],
  "filas_leidas": 14,
  "modo": "sumar",
  "n_filas_dudosas": 2,
  "precios_nuevos": 12,
  "uf_aproximada": true,
  "uf_usada": {
    "fecha": "2026-12-18",
    "ficticio": true,
    "valor_clp": 41574.08
  }
}
```

</details>

### Cargar fichas de proveedores

`POST /api/estudio/historico/proveedores`

Multipart `archivo` (csv o xlsx, máx. 4 MB) y `?modo=sumar|reemplazar`. Máx. 5 escrituras por minuto por IP.

- **Entrada:** `modo` (query, string, por defecto `sumar`); cuerpo multipart: `archivo`?
- **Salida (200):** objeto con `filas_cargadas`, `filas_dudosas`, `filas_leidas`, `modo`, `n_filas_dudosas`, `proveedores`
- **Errores:** `400` Falta el archivo, extensión o modo inválido. · `413` El archivo supera el tamaño máximo. · `422` Ninguna fila se pudo cargar (no se cambió nada). También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/historico/proveedores" \
  -F "archivo=@estudio/ejemplos/historico-proveedores-ejemplo.csv"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "filas_cargadas": 4,
  "filas_dudosas": [
    {
      "codigo_sugerido": null,
      "fila": 6,
      "hoja": null,
      "motivo": "El dígito verificador del RUT 11.111.111-2 no calza.",
      "texto": "Fila con RUT mal escrito"
    }
  ],
  "filas_leidas": 5,
  "modo": "sumar",
  "n_filas_dudosas": 1,
  "proveedores": [
    {
      "contratos": 3,
      "nombre": "Ohmnia Eléctrica",
      "nuevo": false,
      "ppc": 64.0,
      "rut": "77.707.707-7"
    },
    {
      "contratos": 2,
      "nombre": "Electro Andes SpA (FICTICIO)",
      "nuevo": true,
      "ppc": 88.0,
      "rut": "76.123.456-0"
    }
  ]
}
```

</details>

### Borrar el histórico cargado

`DELETE /api/estudio/historico/cargado`

Borra lo que cargó la empresa y vuelve a la demo.

- **Entrada:** nada
- **Salida (200):** objeto con `ok`, `precios_borrados`, `proveedores_borrados`
- **Errores:** `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X DELETE "$API/api/estudio/historico/cargado"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "ok": true,
  "precios_borrados": 12,
  "proveedores_borrados": 2
}
```

</details>

### Listar sinónimos

`GET /api/estudio/sinonimos`

`{aprendidos: [...], catalogo: [...]}`: los aprendidos se pueden borrar.

- **Entrada:** nada
- **Salida (200):** objeto con `aprendidos`, `catalogo`

```bash
curl -s "$API/api/estudio/sinonimos"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "aprendidos": [
    {
      "autor": "Ana",
      "codigo": "NB-ALC-PVC-075",
      "creado_en": "2026-12-19T12:59:56+00:00",
      "id": "356be1547ab9",
      "licitacion_origen": "mirador-sanitarias",
      "origen": "aprendido",
      "partida_nombre": "Cañería PVC 75 mm alcantarillado",
      "texto_normalizado": "tuberia sanitaria tipo pesado",
      "texto_original": "Tubería sanitaria tipo pesado",
      "usos": 1
    }
  ],
  "catalogo": [
    {
      "codigo": "NB-RSE-ACE-100",
      "origen": "catalogo",
      "partida_nombre": "Red seca acero 100 mm",
      "texto_normalizado": "acero galvanizado 100 red seca",
      "usos": 1
    },
    {
      "codigo": "NB-ALI-CU-016",
      "origen": "catalogo",
      "partida_nombre": "Alimentador cobre 16 mm²",
      "texto_normalizado": "alimentador 16 mm2",
      "usos": 1
    }
  ]
}
```

</details>

### Agregar un sinónimo

`POST /api/estudio/sinonimos`

Cuerpo `{texto, codigo, autor?}`: desde ahora esa descripción se lleva a ese código. Si ese texto ya llevaba a otro código, lo reemplaza y lo dice en `reemplazo` (`{antes}`; null si era nuevo). Máx. 10 por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** cuerpo JSON: `texto`, `codigo`, `autor`?
- **Salida (201):** objeto con `autor`, `codigo`, `creado_en`, `id`, `licitacion_origen`, `origen`, `partida_nombre`, `reemplazo`, `texto_normalizado`, `texto_original`, `usos`
- **Errores:** `422` El código no está en el catálogo o el texto es inválido. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After).

```bash
curl -s -X POST "$API/api/estudio/sinonimos" \
  -H 'Content-Type: application/json' \
  -d '{"texto": "Texto de ejemplo", "codigo": "<codigo_nb>"}'
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "autor": "sin nombre",
  "codigo": "NB-RSE-ACE-100",
  "creado_en": "2026-12-19T12:59:56+00:00",
  "id": "1ed316c6ef0e",
  "licitacion_origen": null,
  "origen": "aprendido",
  "partida_nombre": "Red seca acero 100 mm",
  "reemplazo": null,
  "texto_normalizado": "zanja excavada a mano",
  "texto_original": "zanja excavada a mano",
  "usos": 0
}
```

</details>

### Borrar un sinónimo aprendido

`DELETE /api/estudio/sinonimos/{sinonimo_id}`

Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `sinonimo_id` (path, string); cuerpo JSON: (libre)
- **Salida (200):** objeto con `codigo`, `id`, `ok`, `texto_normalizado`
- **Errores:** `404` No existe o es de catálogo. · `422` Validation Error

```bash
curl -s -X DELETE "$API/api/estudio/sinonimos/<sinonimo_id>"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "codigo": "NB-RSE-ACE-100",
  "id": "1ed316c6ef0e",
  "ok": true,
  "texto_normalizado": "zanja excavada a mano"
}
```

</details>

### Valor de la UF de una fecha

`GET /api/estudio/uf`

`?fecha=AAAA-MM-DD`: `{fecha, valor_clp, fuente, aproximada}` (mindicador.cl, con caché). `aproximada` es true si no había valor para ese día exacto.

- **Entrada:** `fecha` (query, string)
- **Salida (200):** JSON
- **Errores:** `422` Fecha inválida o fuera de rango. También: cuerpo o parámetros inválidos.

```bash
curl -s "$API/api/estudio/uf"
```

### Códigos con precios públicos

`GET /api/estudio/precios-publicos`

Códigos Brickies con precios públicos MINVU/SERVIU. Son respaldo: no entran al cálculo.

- **Entrada:** nada
- **Salida (200):** objeto con `codigos`, `nota`

```bash
curl -s "$API/api/estudio/precios-publicos"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "codigos": [
    "NB-ALC-CAM-000",
    "NB-ALC-PVC-075"
  ],
  "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades"
}
```

</details>

### Precio público de un código

`GET /api/estudio/precios-publicos/{codigo}`

Rango y fuentes públicas (con URL) de un código Brickies.

- **Entrada:** `codigo` (path, string)
- **Salida (200):** objeto con `codigo`, `fuentes`, `incluye_proxy`, `max_uf`, `mediana_uf`, `min_uf`, `n`, `nota`, `unidad`
- **Errores:** `404` Sin precios públicos para ese código. · `422` Validation Error

```bash
curl -s "$API/api/estudio/precios-publicos/<codigo_nb>"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
{
  "codigo": "NB-ALC-CAM-000",
  "fuentes": [
    {
      "anio": 2026,
      "documento": "SERVIU Región de Atacama, Res. Ex. N°2953 del 04-09-2026, Tabla de Precios Referenciales DS27 2026",
      "pagina": "página 14 del PDF",
      "proxy": false,
      "region": "03 Atacama",
      "uf_unidad": 5.1745,
      "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf"
    },
    {
      "anio": 2026,
      "documento": "SERVIU Región de Coquimbo, Tabla de Precios Referenciales DS27 2026 (publicada en minvu.gob.cl en 07-2026)",
      "pagina": "página 8 del PDF",
      "proxy": false,
      "region": "04 Coquimbo",
      "uf_unidad": 5.8447,
      "url": "https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf"
    }
  ],
  "incluye_proxy": false,
  "max_uf": 5.8447,
  "mediana_uf": 4.5774,
  "min_uf": 2.7226,
  "n": 10,
  "nota": "Precio referencial MINVU/SERVIU DS27 de vivienda social, costo directo sin GG ni utilidades",
  "unidad": "u"
}
```

</details>

## Auditoría

### Auditoría de una licitación

`GET /api/estudio/licitaciones/{licitacion_id}/auditoria`

Eventos de esa licitación (quién, qué, cuándo), en orden cronológico.

- **Entrada:** `licitacion_id` (path, string)
- **Salida (200):** lista de objetos con `accion`, `antes`, `autor`, `despues`, `fecha`, `licitacion_id`, `objetivo`
- **Errores:** `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/auditoria"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "accion": "subir_cotizacion",
    "antes": {
      "reemplazada": false,
      "version": null
    },
    "autor": "sin nombre",
    "despues": {
      "archivo": "cotizacion-ejemplo.csv",
      "hallazgos_nuevos": 2,
      "partidas_leidas": 15,
      "version": 1
    },
    "fecha": "2026-12-19T12:59:56+00:00",
    "licitacion_id": "mirador-sanitarias",
    "objetivo": "Montajes Quebrada Verde"
  },
  {
    "accion": "correr_agente",
    "antes": null,
    "autor": "sin nombre",
    "despues": {
      "alcance": "cotizacion:Montajes Quebrada Verde",
      "corrida_id": "b9129c855360",
      "modo": "guion"
    },
    "fecha": "2026-12-19T12:59:56+00:00",
    "licitacion_id": "mirador-sanitarias",
    "objetivo": "b9129c855360"
  }
]
```

</details>

### Auditoría global

`GET /api/estudio/auditoria`

Los últimos 500 eventos de todas las licitaciones y de los sinónimos.

- **Entrada:** nada
- **Salida (200):** lista de objetos con `accion`, `antes`, `autor`, `despues`, `fecha`, `licitacion_id`, `objetivo`

```bash
curl -s "$API/api/estudio/auditoria"
```

<details><summary>Respuesta de ejemplo (recortada)</summary>

```json
[
  {
    "accion": "crear_licitacion",
    "antes": null,
    "autor": "sin nombre",
    "despues": {
      "archivo_itemizado": "itemizado-ejemplo.csv",
      "nombre": "Edificio de prueba",
      "partidas": 13,
      "region": "07"
    },
    "fecha": "2026-12-19T12:59:56+00:00",
    "licitacion_id": "edificio-de-prueba-c61b20",
    "objetivo": "edificio-de-prueba-c61b20"
  },
  {
    "accion": "subir_cotizacion",
    "antes": {
      "reemplazada": false,
      "version": null
    },
    "autor": "sin nombre",
    "despues": {
      "archivo": "cotizacion-ejemplo.csv",
      "hallazgos_nuevos": 2,
      "partidas_leidas": 15,
      "version": 1
    },
    "fecha": "2026-12-19T12:59:56+00:00",
    "licitacion_id": "mirador-sanitarias",
    "objetivo": "Montajes Quebrada Verde"
  }
]
```

</details>

## Salud

### Estado del servicio

`GET /api/salud`

Módulos cargados, versión, base de datos, proveedor y uso del modelo (llamadas, tokens y costo del día) y métricas de hoy.

- **Entrada:** nada
- **Salida (200):** JSON

```bash
curl -s "$API/api/salud"
```

## Otras rutas

### Listar el catálogo de partidas

`GET /api/estudio/catalogo`

Filtros opcionales `especialidad` y `q` (texto en nombre o código). Cada partida: `codigo`, `nombre`, `unidad`, `especialidad`, `origen` (base o agregada), `n_sinonimos`, `tiene_historico`, `referencia_publica`. Trae también `especialidades`, `unidades_validas` y `persistencia`.

- **Entrada:** `especialidad` (query, ); `q` (query, )
- **Salida (200):** JSON
- **Errores:** `422` Validation Error

```bash
curl -s "$API/api/estudio/catalogo"
```

### Agregar una partida al catálogo

`POST /api/estudio/catalogo`

Cuerpo `{codigo?, nombre, unidad, especialidad, sinonimos?, autor?}`. Sin código se genera `NB-<ESP>-<MAT>-<NNN>` (abreviatura de la especialidad, 3 letras del material y medida del nombre o 000, el siguiente libre si existe). Desde ese momento se usa al normalizar cotizaciones subidas, itemizados creados e histórico. Máx. 10 cambios por minuto por IP. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** cuerpo JSON: `codigo`?, `nombre`?, `unidad`?, `especialidad`?, `sinonimos`?, `autor`?
- **Salida (201):** JSON
- **Errores:** `409` El código ya existe. · `422` Nombre, unidad, especialidad o código inválidos. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/catalogo"
```

### Importar partidas desde una planilla

`POST /api/estudio/catalogo/importar`

Multipart `archivo` (csv/xlsx, máx. 4 MB y 500 filas) con columnas código (opcional), nombre, unidad, especialidad y sinónimos separados por `;`. Un código o nombre existente se actualiza; el resto se agrega. Responde `{agregadas, actualizadas, dudosas: [{fila, motivo}], ...}`. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** cuerpo multipart: `archivo`?, `autor`?
- **Salida (200):** JSON
- **Errores:** `400` Falta el archivo, no es csv/xlsx o trae demasiadas filas. · `413` El archivo supera el tamaño máximo. · `422` No se encontró la tabla del catálogo. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X POST "$API/api/estudio/catalogo/importar"
```

### Ver una partida del catálogo

`GET /api/estudio/catalogo/{codigo}`

- **Entrada:** `codigo` (path, string)
- **Salida (200):** JSON
- **Errores:** `404` La partida no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/catalogo/<codigo_nb>"
```

### Ajustar una partida del catálogo

`PATCH /api/estudio/catalogo/{codigo}`

Cuerpo `{nombre?, unidad?, autor?}`. Las partidas base solo cambian su nombre visible. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `codigo` (path, string); cuerpo JSON: `nombre`?, `unidad`?, `autor`?
- **Salida (200):** JSON
- **Errores:** `403` Se intentó cambiar la unidad de una partida base. · `404` La partida no existe. · `409` La partida agregada ya se usa: no cambia de unidad. · `422` Datos inválidos. También: cuerpo o parámetros inválidos. · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X PATCH "$API/api/estudio/catalogo/<codigo_nb>"
```

### Borrar una partida agregada

`DELETE /api/estudio/catalogo/{codigo}`

Solo agregadas sin uso; borra también sus sinónimos aprendidos. Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento en la auditoría.

- **Entrada:** `codigo` (path, string); cuerpo JSON: (libre)
- **Salida (200):** JSON
- **Errores:** `403` Es una partida del catálogo base. · `404` No existe la partida agregada. · `409` Se usa en líneas, itemizados o histórico (`detail.usos`). · `422` Validation Error · `429` Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After). · `503` La base de datos no respondió; reintenta en un momento.

```bash
curl -s -X DELETE "$API/api/estudio/catalogo/<codigo_nb>"
```

### Novedades de una licitación

`GET /api/estudio/licitaciones/{licitacion_id}/novedades`

`?desde=ISO` opcional (sin zona = UTC). Lo que pasó después de `desde`, de la más antigua a la más nueva: `licitacion_creada`, `cotizacion_recibida` (web o correo), `corrida_agente` (resumen y hallazgos nuevos; las corridas sin hallazgos nuevos no salen), `consulta_enviada`, `consulta_respondida`, `adjudicacion`, `cierre`. Cada item `{fecha, licitacion_id, tipo, titulo, detalle, enlace: {hallazgo_id?|corrida_id?}}`. Devuelve también `no_vistas` y `hasta` (guárdalo como próximo `desde`). Se deriva de lo guardado.

- **Entrada:** `licitacion_id` (path, string); `desde` (query, )
- **Salida (200):** JSON
- **Errores:** `400` `desde` no es una fecha ISO. · `404` La licitación no existe. · `422` Validation Error

```bash
curl -s "$API/api/estudio/licitaciones/mirador-sanitarias/novedades"
```

### Novedades de todas las licitaciones

`GET /api/estudio/novedades`

Las últimas 50 de todas las licitaciones (cronológicas), mismo formato; `no_vistas` cuenta todas las posteriores a `desde`.

- **Entrada:** `desde` (query, )
- **Salida (200):** JSON
- **Errores:** `400` `desde` no es una fecha ISO. · `422` Validation Error

```bash
curl -s "$API/api/estudio/novedades"
```
