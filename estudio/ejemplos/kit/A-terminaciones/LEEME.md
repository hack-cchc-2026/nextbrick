# A-terminaciones · Terminaciones · Edificio Mirador Los Aromos (kit)

Licitación compleja del kit de pruebas. Obra Edificio Mirador Los Aromos (ficticio), región 13, especialidad
terminaciones. Datos FICTICIOS derivados de la Documentación Tipo Hack 2026 CChC: todos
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
| 4.1 | `NB-TER-TAB-001` | Tabiquería metalcon/volcometal con yeso-cartón (RH en zonas húmedas) | m2 | 6598.8 | 0.6977 |
| 4.2 | `NB-TER-ENL-001` | Enlucido de losas y pintura látex cielos | m2 | 5823.23 | 0.48 |
| 4.3 | `NB-TER-CFA-001` | Cielo falso yeso-cartón RH en baños y cocinas | m2 | 1790.78 | 1.15 |
| 4.4 | `NB-TER-POR-060` | Porcelanato 60x60 en zonas húmedas | m2 | 1790.78 | 1.75 |
| 4.5 | `NB-TER-PFL-001` | Piso fotolaminado sobre manto acústico en recintos secos | m2 | 4905.23 | 1.15 |
| 4.6 | `NB-TER-POR-001` | Porcelanato en pasillos y hall de acceso | m2 | 952 | 1.75 |
| 4.7 | `NB-TER-CER-001` | Revestimiento cerámico muros de baños h=2,0 m | m2 | 3570.21 | 1.45 |
| 4.8 | `NB-TER-PIN-001` | Pintura interior muros (esmalte al agua) | m2 | 20938.5 | 0.27 |
| 4.9 | `NB-TER-FAC-001` | Fachada: pasta, imprimante y pintura elastomérica | m2 | 2598.96 | 0.95 |
| 4.10 | `NB-TER-VEN-001` | Ventanas PVC termopanel con quincallería | m2 | 835.38 | 6.8 |
| 4.11 | `NB-TER-PAC-001` | Puerta de acceso departamento (madera sólida, cerradura de seguridad) | un | 108 | 10.5 |
| 4.12 | `NB-TER-PIT-001` | Puertas interiores (MDF, marco y quincallería) | un | 405 | 4.8 |
| 4.13 | `NB-TER-MCO-001` | Muebles de cocina (base + mural, cubierta cuarzo) | ml | 324 | 10 |
| 4.14 | `NB-TER-CLO-001` | Closets en dormitorios | un | 216 | 14 |
| 4.15 | `NB-TER-ART-001` | Artefactos sanitarios y grifería (set por baño) | un | 189 | 15 |
| 4.16 | `NB-TER-IMP-001` | Impermeabilización de cubierta y terrazas (membrana asfáltica) | m2 | 703.8 | 1.35 |
| 4.17 | `NB-TER-BAR-001` | Barandas metálicas de escaleras y terrazas | ml | 628.8 | 2.6 |
| 4.18 | `NB-TER-SEN-001` | Demarcación y señalética estacionamientos | un | 68 | 1.2 |
| 4.20 | `NB-TER-AIS-040` | Aislación térmica interior muros perimetrales (EPS 40 mm + yeso-cartón) | m2 | 2598.96 | 1.05 |

## Cotizaciones y qué debería salir

| Archivo | Oferente | Formato | Qué tiene | Hallazgo esperado |
|---|---|---|---|---|
| `cot-1-nunoa-multihoja.xlsx` | Terminaciones Ñuñoa SpA (76.829.547-6) | Excel de dos hojas | Excel con dos hojas (Resumen y Detalle). El detalle va por capítulos con subtotales, gastos generales 12 %, utilidades 6 %, total neto, IVA y total. Oferta limpia de referencia. | nada (oferta limpia de referencia) |
| `cot-2-quilin.csv` | Revestimientos Quilín Ltda. (77.543.019-2) | CSV (;) | CSV con descripciones propias (sinónimos registrados), unidades escritas distinto (m², m en vez de ml, und) y los artefactos sanitarios como un global sin desglose. | global sin desglose en 4.15 (NB-TER-ART-001) |
| `cot-3-penalolen-uf.xlsx` | Acabados Peñalolén SpA (76.390.872-0) | Excel en UF | Excel en UF con un error de suma: una línea no da cantidad × P.U. y el total neto no cuadra. | IVA o moneda (en UF, se pasa a pesos); avisos de lectura por la suma |
| `cot-4-vitacura.pdf` | Obras Finas Vitacura Ltda. (77.812.664-8) | PDF | PDF de dos páginas (la tabla sigue en la segunda sin encabezado). No dice si trae IVA y sus precios quedan ~19 % sobre los demás; validez de 10 días. | IVA o moneda (sospecha: no declara IVA y queda ~19 % sobre los demás); validez corta |
| `cot-5-interiores-macul.xlsx` | Interiores Macul SpA (76.152.938-2) | Excel | Excel en pesos. No cotiza ventanas ni muebles de cocina (los excluye por escrito), cubica 14.000 m² de pintura (el estudio pide 20.938,5) y el porcelanato de zonas húmedas viene a la mitad del precio normal. | omisión en 4.10 (NB-TER-VEN-001); omisión en 4.13 (NB-TER-MCO-001); exclusión en 4.10 (NB-TER-VEN-001); exclusión en 4.13 (NB-TER-MCO-001); cantidad baja en 4.8 (NB-TER-PIN-001); precio fuera de rango en 4.4 (NB-TER-POR-060) |
| `cot-6-correo-providencia.xlsx` | Terminaciones Providencia SpA (76.504.713-7) | correo (`correo-t6.json`) | Llega por correo (Postmark) como adjunto. Excel limpio, en pesos. | nada (oferta limpia de referencia) |

«Precio fuera de rango» solo aparece si antes cargaste `../historico-precios.csv` (sin
histórico de la región no hay contra qué comparar). Las demás no dependen del modelo.
