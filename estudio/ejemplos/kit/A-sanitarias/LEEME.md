# A-sanitarias · Instalaciones sanitarias y gas · Edificio Mirador Los Aromos (kit)

Licitación media del kit de pruebas. Obra Edificio Mirador Los Aromos (ficticio), región 13, especialidad
sanitarias. Datos FICTICIOS derivados de la Documentación Tipo Hack 2026 CChC: todos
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
| 5.1 | `NB-SAN-APO-001` | Agua potable fría y caliente (PPR) por departamento | un | 108 | 70 |
| 5.2 | `NB-SAN-ALC-001` | Alcantarillado y ventilaciones (PVC sanitario) por departamento | un | 108 | 42 |
| 5.3 | `NB-SAN-ALL-001` | Aguas lluvias (bajadas, canaletas, drenes) | gl | 1 | 560 |
| 5.4 | `NB-SAN-GAS-001` | Red de gas natural interior y medidores | un | 108 | 24 |
| 5.5 | `NB-SAN-CAL-011` | Calefont ionizado 11 L tiro forzado | un | 108 | 9.5 |
| 5.6 | `NB-SAN-BOM-001` | Sala de bombas: estanque acumulación + equipo presurizador | gl | 1 | 2600 |
| 5.7 | `NB-SAN-INC-001` | Red húmeda y red seca contra incendio | gl | 1 | 1700 |
| 5.8 | `NB-SAN-PEL-001` | Planta elevadora de aguas servidas subterráneo | gl | 1 | 620 |

## Cotizaciones y qué debería salir

| Archivo | Oferente | Formato | Qué tiene | Hallazgo esperado |
|---|---|---|---|---|
| `cot-1-cordillera.xlsx` | Sanitarias Cordillera Ltda. (76.358.014-8) | Excel con código NB | Excel con columna «Código NB» (el código manda sobre el texto), en pesos y neto. Oferta limpia de referencia. | nada (oferta limpia de referencia) |
| `cot-2-macul-uf-iva.xlsx` | Aguas y Gas Macul SpA (77.066.312-1) | Excel en UF | Excel en UF y con IVA incluido (filas total neto, IVA y total): hay que convertir a pesos y sacar el IVA. | IVA o moneda (en UF, se pasa a pesos; IVA incluido, se descuenta) |
| `cot-3-presion-andina.pdf` | Presión Andina Ltda. (76.987.431-3) | PDF | PDF con tabla y condiciones completas (plazo, forma de pago, retención, boleta de garantía, reajuste UF). Agrega una partida que el estudio no pide (sello cortafuego). | partida dudosa (código) («Sello cortafuego en pasadas de shafts») |
| `cot-4-nuble-norte.xlsx` | Instalaciones Ñuble Norte SpA (77.201.598-4) | Excel | Excel en pesos. Llama a la sala de bombas con un nombre que el catálogo no conoce (hasta que alguien confirme su código, la sala de bombas figura omitida) y cotiza alcantarillado para 140 departamentos (el estudio pide 108). | partida dudosa (código) («Equipo hidropack con estanque de acumulación»); omisión en 5.6 (NB-SAN-BOM-001); cantidad alta en 5.2 (NB-SAN-ALC-001) |
| `cot-5-maipo.csv` | Fluidos Maipo Ltda. (76.615.229-5) | CSV (;) | CSV en pesos. Calefont a 2,3 veces el precio normal, deja el retiro de residuos por cuenta del mandante y pide 25 % de anticipo. | precio fuera de rango en 5.5 (NB-SAN-CAL-011); anticipo alto |
| `cot-6-correo-pudahuel.xlsx` | Hidráulica Pudahuel SpA (76.473.186-7) | correo (`correo-as6.json`) | Llega por correo (Postmark) como adjunto. Excel limpio, en pesos. | nada (oferta limpia de referencia) |

«Precio fuera de rango» solo aparece si antes cargaste `../historico-precios.csv` (sin
histórico de la región no hay contra qué comparar). Las demás no dependen del modelo.
