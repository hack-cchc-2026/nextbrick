# Kit de pruebas de NextBrick

Cuatro licitaciones de punta a punta, de simple a compleja, para probar NextBrick de verdad:
crear la licitación, cargar presupuesto, invitar, subir cotizaciones en Excel, CSV y PDF, y
recibirlas por correo.

**Origen:** derivado de la Documentación Tipo Hack 2026 CChC, que es ficticia. Las partidas,
cantidades y P.U. en UF salen de los presupuestos de sus dos obras (A · Edificio Mirador Los
Aromos y B · Condominio Parque Los Boldos). **Todos los nombres y cifras son ficticios:**
oferentes, RUT, correos (dominio reservado `.example`), precios de las ofertas, condiciones e
histórico son inventados. Los archivos originales de la organización (planos, Gantt, memorias,
planillas) no están en el repo; solo lo derivado.

Se regenera con `uv run python scripts/generar_kit.py` (semilla fija: siempre los mismos
archivos). `estudio/tests/test_kit_pruebas.py` sube todo contra el backend en memoria y
comprueba que cada caso da lo que dice esta tabla.

## Qué hay

| Ruta | Para qué |
|---|---|
| `catalogo.csv` | Las 31 partidas del kit con su código NextBrick y un sinónimo. **Se carga primero.** |
| `historico-precios.csv` | 4 precios pagados por partida y región (en UF). Sin esto no hay «precio fuera de rango». |
| `historico-proveedores.csv` | Contratos cerrados de los oferentes del kit (aumento de obra, atraso, PPC): alimenta la ficha y el ranking. |
| `B-sanitarias/` (simple, 5 partidas) | Sanitarias y gas, obra B, región 08. |
| `B-electricas/` (simple, 4 partidas) | Eléctricas, obra B, región 08. |
| `A-sanitarias/` (media, 8 partidas) | Sanitarias y gas, obra A, región 13. |
| `A-terminaciones/` (compleja, 19 partidas) | Terminaciones, obra A, región 13. |
| `correo-sin-licitacion.json` | Correo sin código de licitación: debe quedar en la bandeja como `sin_licitacion`. |
| `casos.json` | Lo esperado por caso (lo usa el test). |

Cada carpeta trae `itemizado.csv`, `presupuesto.csv`, `invitados.json`, sus cotizaciones
(`cot-*`), uno o más `correo-*.json` y un `LEEME.md` con el detalle de cada cotización.

## Casos

<!-- casos -->
| Licitación | Cotización | Formato | Qué debería salir |
|---|---|---|---|
| B-sanitarias | `cot-1-andalue.xlsx` | Excel | nada (oferta limpia de referencia) |
| B-sanitarias | `cot-2-biobio-sur.csv` | CSV (;) | IVA o moneda (IVA incluido, se descuenta) |
| B-sanitarias | `cot-3-lomas-coloradas.xlsx` | Excel (columnas en otro orden) | omisión en 5.5 (NB-SAN-CAL-011); exclusión en 5.5 (NB-SAN-CAL-011); validez corta; anticipo alto |
| B-sanitarias | `cot-4-penco.pdf` | PDF | cantidad baja en 5.1 (NB-SAN-APO-001); avisos de lectura por la suma |
| B-sanitarias | `cot-5-correo-hualqui.xlsx` | correo | nada (oferta limpia de referencia) |
| B-electricas | `cot-1-pehuen-uf.xlsx` | Excel en UF | IVA o moneda (en UF, se pasa a pesos) |
| B-electricas | `cot-2-tumbes.xlsx` | Excel con subtotales y recargos | nada (oferta limpia de referencia) |
| B-electricas | `cot-3-quiriquina.csv` | CSV (,) | global sin desglose en 6.1 (NB-ELE-INT-001) |
| B-electricas | `cot-4-hualpen.xlsx` | Excel | precio fuera de rango en 6.3 (NB-ELE-CDE-001); partida dudosa (código) («Arriendo de alzahombre para trabajos en altura») |
| B-electricas | `cot-5-correo-chiguayante.xlsx` | correo | nada (oferta limpia de referencia) |
| A-sanitarias | `cot-1-cordillera.xlsx` | Excel con código NB | nada (oferta limpia de referencia) |
| A-sanitarias | `cot-2-macul-uf-iva.xlsx` | Excel en UF | IVA o moneda (en UF, se pasa a pesos; IVA incluido, se descuenta) |
| A-sanitarias | `cot-3-presion-andina.pdf` | PDF | partida dudosa (código) («Sello cortafuego en pasadas de shafts») |
| A-sanitarias | `cot-4-nuble-norte.xlsx` | Excel | partida dudosa (código) («Equipo hidropack con estanque de acumulación»); omisión en 5.6 (NB-SAN-BOM-001); cantidad alta en 5.2 (NB-SAN-ALC-001) |
| A-sanitarias | `cot-5-maipo.csv` | CSV (;) | precio fuera de rango en 5.5 (NB-SAN-CAL-011); anticipo alto |
| A-sanitarias | `cot-6-correo-pudahuel.xlsx` | correo | nada (oferta limpia de referencia) |
| A-terminaciones | `cot-1-nunoa-multihoja.xlsx` | Excel de dos hojas | nada (oferta limpia de referencia) |
| A-terminaciones | `cot-2-quilin.csv` | CSV (;) | global sin desglose en 4.15 (NB-TER-ART-001) |
| A-terminaciones | `cot-3-penalolen-uf.xlsx` | Excel en UF | IVA o moneda (en UF, se pasa a pesos); avisos de lectura por la suma |
| A-terminaciones | `cot-4-vitacura.pdf` | PDF | IVA o moneda (sospecha: no declara IVA y queda ~19 % sobre los demás); validez corta |
| A-terminaciones | `cot-5-interiores-macul.xlsx` | Excel | omisión en 4.10 (NB-TER-VEN-001); omisión en 4.13 (NB-TER-MCO-001); exclusión en 4.10 (NB-TER-VEN-001); exclusión en 4.13 (NB-TER-MCO-001); cantidad baja en 4.8 (NB-TER-PIN-001); precio fuera de rango en 4.4 (NB-TER-POR-060) |
| A-terminaciones | `cot-6-correo-providencia.xlsx` | correo | nada (oferta limpia de referencia) |
<!-- /casos -->

«Precio fuera de rango» necesita el histórico cargado. «Plazo mayor» no sale en estas
licitaciones: la creación desde la web no pide plazo del estudio (el plazo de cada oferta sí se
ve en el cuadro de condiciones).

## Probarlo en la app (UI)

1. **Catálogo (una vez, con curl):** la UI todavía no tiene botón para importar un catálogo, así
   que este paso va por API (ver abajo, paso 1). Sin él, todas las partidas del itemizado quedan
   dudosas. Agrega 31 partidas al catálogo de la empresa (códigos `NB-SAN-*`, `NB-ELE-*`,
   `NB-TER-*`); importarlo de nuevo no duplica nada.
2. **Histórico:** en la pantalla del histórico, «Cargar lo que has pagado» con
   `historico-precios.csv` y «Cargar cómo les fue a tus proveedores» con
   `historico-proveedores.csv`.
3. **Crear la licitación:** «Pásame el itemizado y armo la licitación», con el nombre, la obra y
   la región del LEEME de la carpeta (08 para B, 13 para A) y su `itemizado.csv`.
4. **Presupuesto:** «Sube tu presupuesto» con `presupuesto.csv` (viene en UF; el backend lo pasa
   a pesos con la UF del día).
5. **Invitados (opcional):** «Invitar a otro oferente» con los nombres y RUT de `invitados.json`.
6. **Cotizaciones:** «Sumar una cotización», una por archivo `cot-*`, con el oferente (y RUT) que
   indica el LEEME de la carpeta. Máximo 3 por minuto.
7. **Correo:** ver «Probar la ingesta por correo».

## Con curl contra un backend local

```bash
# backend local en memoria (sin DATABASE_URL), en un puerto libre
INGESTA_SECRETO=algo-local uv run uvicorn api.index:app --port 8765
```

En otra terminal, desde la raíz del repo:

```bash
API=http://127.0.0.1:8765/api/estudio
KIT=estudio/ejemplos/kit

# 1. catálogo e histórico
curl -s -F archivo=@$KIT/catalogo.csv $API/catalogo/importar
curl -s -F archivo=@$KIT/historico-precios.csv $API/historico/precios
curl -s -F archivo=@$KIT/historico-proveedores.csv $API/historico/proveedores

# 2. crear la licitación (guarda el id)
L=B-sanitarias
ID=$(curl -s -F nombre="Sanitarias Los Boldos (kit)" -F obra="Condominio Parque Los Boldos" \
  -F region=08 -F especialidad=sanitarias -F itemizado=@$KIT/$L/itemizado.csv \
  $API/licitaciones | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')

# 3. presupuesto e invitados
curl -s -X PUT -F archivo=@$KIT/$L/presupuesto.csv $API/licitaciones/$ID/presupuesto
curl -s -H 'Content-Type: application/json' -d @$KIT/$L/invitados.json \
  $API/licitaciones/$ID/invitados

# 4. una cotización (oferente y RUT: ver el LEEME de la carpeta)
curl -s --form-string oferente="Hidráulica Andalué Ltda." --form-string rut="76.941.203-4" \
  -F archivo=@$KIT/$L/cot-1-andalue.xlsx $API/licitaciones/$ID/cotizaciones

# 5. ver lo que salió
curl -s $API/licitaciones/$ID/hallazgos
curl -s $API/licitaciones/$ID/condiciones
curl -s $API/licitaciones/$ID/presupuesto
```

El límite de subidas es 3 por minuto por IP: para subir todas, espera ~20 s entre una y otra.

## Probar la ingesta por correo

Los `correo-*.json` están en formato Postmark inbound (`From`, `FromName`, `Subject`,
`TextBody`, `Attachments` con el adjunto en base64). El asunto trae `[NB:{{LICITACION_ID}}]`:
`scripts/enviar_correo_prueba.py` reemplaza esa marca por el id real y hace el POST a
`/api/estudio/ingesta/correo` con la cabecera `X-Ingesta-Secreto`. El secreto se lee **solo**
de la variable de entorno `INGESTA_SECRETO` (nunca va en el repo ni como argumento).

Contra el backend local (levantado con el mismo `INGESTA_SECRETO`):

```bash
INGESTA_SECRETO=algo-local uv run python scripts/enviar_correo_prueba.py \
  http://127.0.0.1:8765 estudio/ejemplos/kit/B-sanitarias/correo-s5.json --licitacion $ID
# estado: procesado · resumen: {"adjuntos_cargados": 1, "partidas": 5, ...}

INGESTA_SECRETO=algo-local uv run python scripts/enviar_correo_prueba.py \
  http://127.0.0.1:8765 estudio/ejemplos/kit/correo-sin-licitacion.json
# estado: sin_licitacion (queda en GET /api/estudio/ingesta/bandeja para asignarlo a mano)
```

Contra producción: lo mismo con la URL pública de la app y el secreto real en la variable
(pídeselo a quien administra el deploy; no lo pegues en Slack ni en el repo). En
producción la licitación, el catálogo y el histórico quedan guardados en la base compartida:
borra la licitación de prueba al terminar.

```bash
read -s INGESTA_SECRETO && export INGESTA_SECRETO
uv run python scripts/enviar_correo_prueba.py https://<app> \
  estudio/ejemplos/kit/B-sanitarias/correo-s5.json --licitacion <id>
```

Cada envío lleva un `MessageID` nuevo; con `--mismo-id` se reenvía el del archivo y el segundo
envío vuelve marcado como duplicado.
