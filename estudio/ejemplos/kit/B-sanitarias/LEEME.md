# B-sanitarias · Instalaciones sanitarias y gas · Condominio Parque Los Boldos (kit)

Licitación simple del kit de pruebas. Obra Condominio Parque Los Boldos (ficticio), región 08, especialidad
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
| 5.1 | `NB-SAN-APO-001` | Agua potable fría y caliente (PPR) por departamento | un | 12 | 55.8 |
| 5.2 | `NB-SAN-ALC-001` | Alcantarillado y ventilaciones (PVC sanitario) por departamento | un | 12 | 34.2 |
| 5.3 | `NB-SAN-ALL-001` | Aguas lluvias (bajadas, canaletas, drenes) | gl | 1 | 153 |
| 5.4 | `NB-SAN-GAS-001` | Red de gas natural interior y medidores | un | 12 | 21.6 |
| 5.5 | `NB-SAN-CAL-011` | Calefont ionizado 11 L tiro forzado | un | 12 | 8.55 |

## Cotizaciones y qué debería salir

| Archivo | Oferente | Formato | Qué tiene | Hallazgo esperado |
|---|---|---|---|---|
| `cot-1-andalue.xlsx` | Hidráulica Andalué Ltda. (76.941.203-4) | Excel | Excel ordenado, en pesos, neto con filas de neto, IVA y total. Condiciones normales. Es la oferta «limpia» de referencia. | nada (oferta limpia de referencia) |
| `cot-2-biobio-sur.csv` | Instalaciones Biobío Sur SpA (77.318.452-6) | CSV (;) | CSV separado por «;», precios CON IVA incluido (filas total neto, IVA y total) y descripciones con otro nombre (sinónimos registrados en el catálogo del kit). | IVA o moneda (IVA incluido, se descuenta) |
| `cot-3-lomas-coloradas.xlsx` | Gasfitería Lomas Coloradas SpA (76.502.817-5) | Excel (columnas en otro orden) | Excel con las columnas en otro orden (Total primero). No cotiza el calefont y lo excluye por escrito; excluye retiro de residuos; validez de 7 días y anticipo de 30 %. | omisión en 5.5 (NB-SAN-CAL-011); exclusión en 5.5 (NB-SAN-CAL-011); validez corta; anticipo alto |
| `cot-4-penco.pdf` | Termofusión Penco Ltda. (78.120.339-4) | PDF | PDF con tabla. Cotiza agua potable para 8 departamentos (el estudio pide 12) y el total neto declarado no cuadra con la suma de sus líneas (una línea mal multiplicada). | cantidad baja en 5.1 (NB-SAN-APO-001); avisos de lectura por la suma |
| `cot-5-correo-hualqui.xlsx` | Sanitarios Hualqui SpA (76.884.521-2) | correo (`correo-s5.json`) | Llega por correo (Postmark) como adjunto. Excel limpio, en pesos. | nada (oferta limpia de referencia) |

«Precio fuera de rango» solo aparece si antes cargaste `../historico-precios.csv` (sin
histórico de la región no hay contra qué comparar). Las demás no dependen del modelo.

Además, en `GET …/presupuesto` todas las ofertas quedan más de 10 % sobre el presupuesto en `NB-SAN-GAS-001`: sale en `alertas_presupuesto` (el presupuesto está bajo, no un oferente caro).
