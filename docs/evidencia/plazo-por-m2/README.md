# Evidencia: días de plazo por cada 100 m² (lámina 4)

De aquí salen las cifras de la lámina 4 de la presentación: **83 días por cada 100 m² cuando una pyme edifica, contra 34 cuando edifica una empresa grande**.

## Fuente

Datos abiertos de Mercado Público (ChileCompra): descarga masiva de licitaciones de 2024 y 2025, mes a mes (`https://transparenciachc.blob.core.windows.net/lic-da/AAAA-M.zip`).

## Cómo se armó

1. **Obras.** De la descarga masiva quedan solo las licitaciones de obras o de servicios de construcción.
2. **m².** Se sacan del nombre y la descripción de cada licitación, por ejemplo «construcción sala multiuso 150 m2». Quedan solo las obras adjudicadas en pesos a un solo proveedor, de 15 a 60.000 m², con monto adjudicado y entre 0,5 y 300 UF por m².
3. **Plazo.** Es el campo de duración del contrato de la licitación (`TiempoDuracionContrato`), en días o en meses × 30. Quedan los plazos de 7 a 730 días.
4. **Pyme o grande.** Según el tamaño del adjudicado en el SII (empresas personas jurídicas, año comercial 2024). Micro, pequeña y mediana cuentan como pyme.
5. **Cálculo.** Días de plazo ÷ m² × 100, y la mediana por grupo.

## Resultado en edificación

| | Obras | Mediana de días por 100 m² | Plazo típico | Tamaño típico |
|---|---|---|---|---|
| Pyme | 99 | **82,5 → 83** | 120 días | 166 m² |
| Grande | 6 | **34** | 453 días | 1.540 m² |

En espacio público, las pymes tienen 12 días por cada 100 m² y las grandes 3,7. En total quedan 303 obras con plazo y m².

## Límites del dato

- **No es lo que se demoraron.** Es el plazo que fijó el organismo en las bases, no el tiempo real de ejecución. «Les dan más plazo por m²» es más exacto que «se demoran más».
- **Las grandes son solo 6 obras**, así que ese 34 es frágil.
- **Las obras chicas tienen más días por m² por escala.** Una obra de 166 m² igual necesita su tiempo mínimo, aunque la haga cualquiera. Parte de la diferencia es tamaño de obra y no tamaño de empresa.

## Archivos

| Archivo | Qué es |
|---|---|
| `dias-por-m2-mercado-publico-2024-2025.csv` | Una fila por obra: código y enlace a la licitación, tipo de obra, pyme o grande, m², plazo, días por 100 m². Sin RUT ni nombres de proveedores |
| `baja.sh` | Baja los meses de 2024 y 2025 a `raw/` y los filtra con `filtra.py` |
| `filtra.py` | Deja solo las licitaciones de obras o servicios de construcción |
| `kpi.py` | Saca los m², cruza con el SII y la UF y arma la muestra válida |
| `plazo.py` | Suma el plazo del contrato y calcula los días por 100 m² |

## Cómo reproducirlo

En una carpeta de trabajo (los datos crudos pesan varios GB y no van al repo):

1. `./baja.sh`, con una carpeta `raw/` creada al lado.
2. Deja en esa carpeta `sii/PUB_EMPRESAS_PJ_2024.txt` (SII, estadísticas de empresas personas jurídicas) y la UF diaria en `uf2024.json` y `uf2025.json`.
3. `uv run --with duckdb python -I kpi.py <carpeta>`
4. `uv run --with duckdb python -I plazo.py <carpeta>`
