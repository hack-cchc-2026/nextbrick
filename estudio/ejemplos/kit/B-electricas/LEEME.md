# B-electricas · Instalaciones eléctricas · Condominio Parque Los Boldos (kit)

Licitación simple del kit de pruebas. Obra Condominio Parque Los Boldos (ficticio), región 08, especialidad
electricas. Datos FICTICIOS derivados de la Documentación Tipo Hack 2026 CChC: todos
los nombres, RUT y cifras son inventados.

## Archivos

- `itemizado.csv`: para crear la licitación (código, descripción, unidad, cantidad).
- `presupuesto.csv`: P.U. de la organización en UF (`PUT …/presupuesto`, multipart).
- `invitados.json`: oferentes a invitar (`POST …/invitados`).
- `cot-*`: cotizaciones para subir desde la web o con curl.
- `correo-*.json`: el mismo tipo de cotización llegando por correo (Postmark inbound).

## Partidas (del presupuesto de la organización)

| Ítem | Código | Descripción | Unidad | Cantidad | P.U. (UF) |
|---|---|---|---|---|---|
| 6.1 | `NB-ELE-INT-001` | Instalación eléctrica interior por departamento (tablero, circuitos, artefactos) | un | 12 | 52.2 |
| 6.2 | `NB-ELE-SCO-001` | Servicios comunes: alumbrado, TDA, tablero general y fuerza | gl | 1 | 432 |
| 6.3 | `NB-ELE-CDE-001` | Corrientes débiles: citofonía IP, CCTV, datos y TV | un | 12 | 13.5 |
| 6.4 | `NB-ELE-EMP-001` | Empalme definitivo y medidores (incluye aporte a distribuidora) | gl | 1 | 342 |

## Cotizaciones y qué debería salir

| Archivo | Oferente | Formato | Qué tiene | Hallazgo esperado |
|---|---|---|---|---|
| `cot-1-pehuen-uf.xlsx` | Electro Pehuén SpA (76.733.904-6) | Excel en UF | Excel con precios en UF (P.U. (UF), Total (UF)), neto más IVA. | IVA o moneda (en UF, se pasa a pesos) |
| `cot-2-tumbes.xlsx` | Montajes Eléctricos Tumbes Ltda. (77.452.610-2) | Excel con subtotales y recargos | Excel con P.U. a costo directo, subtotales por grupo y filas de gastos generales (10 %) y utilidades (5 %) antes del neto. | nada (oferta limpia de referencia) |
| `cot-3-quiriquina.csv` | Instalaciones Quiriquina SpA (76.219.085-0) | CSV (,) | CSV separado por comas (con comillas). Cotiza la instalación interior como un global (1 gl) sin desglose por departamento. | global sin desglose en 6.1 (NB-ELE-INT-001) |
| `cot-4-hualpen.xlsx` | Redes y Corrientes Hualpén Ltda. (77.905.146-3) | Excel | Excel en pesos. Corrientes débiles a 2,4 veces el precio normal y una partida que el estudio no pide (arriendo de alzahombre). | precio fuera de rango en 6.3 (NB-ELE-CDE-001); partida dudosa (código) («Arriendo de alzahombre para trabajos en altura») |
| `cot-5-correo-chiguayante.xlsx` | Eléctrica Chiguayante SpA (76.640.277-1) | correo (`correo-e5.json`) | Llega por correo (Postmark) como adjunto. Excel limpio, en pesos. | nada (oferta limpia de referencia) |

«Precio fuera de rango» solo aparece si antes cargaste `../historico-precios.csv` (sin
histórico de la región no hay contra qué comparar). Las demás no dependen del modelo.
