# Informe de casos borde

Modo: backend en memoria (TestClient). Casos: 61 · pasan 53 · fallan 8.
Regenerar: `uv run python scripts/probar_bordes.py`.

| Caso | Esperado | Obtenido | |
|---|---|---|---|
| `oferta-limpia` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `tres-versiones` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=2, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=3, hallazgos_nuevos=0 (0.1 s) | ✅ |
| `rut-invalido` | subir 200/400 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `oferente-sin-nombre` | subir 400 | 400 Falta el nombre del oferente (campo «oferente»). (0.0 s) | ✅ |
| `oferente-solo-emojis` | subir 200/400 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `precio-negativo` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=1 (0.1 s) | ✅ |
| `precio-cero` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=2 (0.1 s) | ✅ |
| `pu-por-cantidad-no-cuadra` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `precio-10x` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=2 (0.2 s) | ✅ |
| `partida-duplicada` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=20, version=1, hallazgos_nuevos=1 (0.1 s) | ❌ |
| `unidades-mezcladas` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.1 s) | ✅ |
| `cantidades-decimales-absurdos` | subir 200; subir 200; subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 · 200 partidas_leidas=19, version=1, hallazgos_nuevos=1 (0.1 s) | ❌ |
| `mayusculas-sin-tildes` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `partidas-extra` | subir 200 | 200 partidas_leidas=22, version=1, hallazgos_nuevos=3 (0.0 s) | ✅ |
| `cotiza-1-de-19` | subir 200 | 200 partidas_leidas=1, version=1, hallazgos_nuevos=18 (0.0 s) | ✅ |
| `oferta-usd` | subir 200/422 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=19 (0.0 s) | ❌ |
| `oferta-uf-otra-fecha` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=1 (0.9 s) | ✅ |
| `montos-con-texto` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `validez-vencida` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=1 (0.0 s) | ✅ |
| `anticipo-100-contradictorio` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ❌ |
| `correo-sin-adjuntos` | correo 200 | 200 estado=sin_adjunto, motivo=El correo no trae adjuntos xlsx, csv ni pdf. (0.0 s) | ✅ |
| `correo-adjunto-no-soportado` | correo 200 | 200 estado=sin_adjunto, motivo=El correo no trae adjuntos xlsx, csv ni pdf. (0.0 s) | ✅ |
| `correo-codigo-inexistente` | correo 200 | 200 estado=sin_licitacion, motivo=El código «no-existe-999» no corresponde a ninguna licitación. (0.0 s) | ✅ |
| `correo-dos-codigos` | correo 200 | 200 estado=sin_licitacion, motivo=El código «otra-licitacion-borde» no corresponde a ninguna licitación. (0.0 s) | ✅ |
| `correo-asunto-emojis` | correo 200 | 200 estado=procesado (0.0 s) | ✅ |
| `correo-remitente-mayusculas` | correo 200 | 200 estado=procesado (0.0 s) | ✅ |
| `correo-adjunto-nombre-raro` | correo 200 | 200 estado=procesado (0.0 s) | ✅ |
| `correo-repetido` | correo 200; correo 200 | 200 estado=procesado · 200 estado=procesado, duplicado=True (0.0 s) | ✅ |
| `correo-base64-invalido` | correo 200 | 200 estado=error, motivo=oferta.xlsx: El contenido no es base64 válido. (0.0 s) | ✅ |
| `correo-cinco-adjuntos` | correo 200 | 200 estado=procesado (0.1 s) | ❌ |
| `correo-cloudmailin-codigo-en-direccion` | correo 200 | 200 estado=procesado (0.0 s) | ✅ |
| `correo-sobre-512kb` | correo 200 | 200 estado=procesado (1.2 s) | ✅ |
| `pdf-escaneado` | subir 422 | 422 No pude leer el PDF pdf-escaneado.pdf: no trae una tabla legible y no hay clave del modelo (ANTHROPIC_API_KEY u OPENAI_API_KEY). Pide la cot (0.1 s) | ✅ |
| `pdf-tabla-en-tres-paginas` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.3 s) | ✅ |
| `excel-con-contrasena` | subir 400 | 400 El Excel está protegido con contraseña y no se puede leer. Quítale la contraseña (Archivo › Información › Proteger libro) y vuelve a subirlo (0.0 s) | ✅ |
| `excel-combinadas-encabezado-fila-7` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `excel-buena-en-tercera-hoja` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `excel-antiguo-xls` | subir 400 | 400 Formato no admitido (.xls). Sube un archivo xlsx, csv, pdf. (0.0 s) | ✅ |
| `csv-latin1` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `csv-bom` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `csv-coma-decimal` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `csv-punto-decimal` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `csv-filas-de-distinto-ancho` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (0.0 s) | ✅ |
| `csv-solo-encabezado` | subir 422 | 422 No se encontró una tabla de precios en solo-encabezado.csv. Se espera una tabla con encabezados de descripción, cantidad, unidad y precio un (0.0 s) | ✅ |
| `archivo-vacio-xlsx` | subir 400 | 400 El archivo viene vacío. (0.0 s) | ✅ |
| `archivo-vacio-csv` | subir 400 | 400 El archivo viene vacío. (0.0 s) | ✅ |
| `pdf-renombrado-xlsx` | subir 400 | 400 El archivo dice ser Excel (.xlsx) pero su contenido no lo es. Si es un .xls antiguo o un CSV renombrado, guárdalo como .xlsx o súbelo con su (0.0 s) | ✅ |
| `foto-jpg` | subir 400 | 400 Formato no admitido (.jpg). Sube un archivo xlsx, csv, pdf. (0.0 s) | ✅ |
| `zip` | subir 400 | 400 Formato no admitido (.zip). Sube un archivo xlsx, csv, pdf. (0.0 s) | ✅ |
| `zip-renombrado-xlsx` | subir 400 | 400 El archivo es un zip pero no un Excel (.xlsx) válido. (0.0 s) | ✅ |
| `escala-200-partidas-15-oferentes` | catalogo 200; crear_licitacion 201; subir 200; subir 200; subir 200; subir 200; subir 2… | 21 pasos, HTTP [200, 201], 6.8 s | ✅ |
| `cotizacion-1000-filas` | subir 200 | 200 partidas_leidas=1000, version=1, hallazgos_nuevos=1006 (8.4 s) | ❌ |
| `tope-bajo-vercel` | subir 200 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (11.8 s) | ✅ |
| `tope-entre-vercel-y-backend` | subir 413 | 200 partidas_leidas=19, version=1, hallazgos_nuevos=0 (12.5 s) | ❌ |
| `tope-sobre-backend` | subir 413 | 413 El archivo pesa más de 5 MB. Sube uno más liviano. (0.0 s) | ✅ |
| `itemizado-codigos-repetidos` | crear_licitacion 201/422 | 201 partidas=20, partidas_dudosas=0 (0.0 s) | ❌ |
| `itemizado-vacio` | crear_licitacion 422 | 422 No se encontró un itemizado en itemizado-vacio.csv: se necesita una fila de encabezado con código o descripción, unidad y cantidad. (0.0 s) | ✅ |
| `presupuesto-partidas-fuera` | presupuesto 200 | 200 partidas=[{'codigo': 'NB-TER-TAB-001', 'partida': 'Tabiquería metalcon/volcometal con yeso-cartón (RH en zonas húmedas)', 'unidad': 'm2', 'cantidad': 6598.8, 'pu_estimado_clp': 29006.24, 'total_estimado_clp': 191406377, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-ENL-001', 'partida': 'Enlucido de losas y pintura látex cielos', 'unidad': 'm2', 'cantidad': 5823.23, 'pu_estimado_clp': 19955.56, 'total_estimado_clp': 116205816, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-CFA-001', 'partida': 'Cielo falso yeso-cartón RH en baños y cocinas', 'unidad': 'm2', 'cantidad': 1790.78, 'pu_estimado_clp': 47810.19, 'total_estimado_clp': 85617532, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-POR-060', 'partida': 'Porcelanato 60x60 en zonas húmedas', 'unidad': 'm2', 'cantidad': 1790.78, 'pu_estimado_clp': 72754.64, 'total_estimado_clp': 130287554, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-PFL-001', 'partida': 'Piso fotolaminado sobre manto acústico en recintos secos', 'unidad': 'm2', 'cantidad': 4905.23, 'pu_estimado_clp': 47810.19, 'total_estimado_clp': 234519978, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-POR-001', 'partida': 'Porcelanato en pasillos y hall de acceso', 'unidad': 'm2', 'cantidad': 952, 'pu_estimado_clp': 72754.64, 'total_estimado_clp': 69262417, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-CER-001', 'partida': 'Revestimiento cerámico muros de baños h=2,0 m', 'unidad': 'm2', 'cantidad': 3570.21, 'pu_estimado_clp': 60282.42, 'total_estimado_clp': 215220899, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-PIN-001', 'partida': 'Pintura interior muros (esmalte al agua)', 'unidad': 'm2', 'cantidad': 20938.5, 'pu_estimado_clp': 11225, 'total_estimado_clp': 235034662, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-FAC-001', 'partida': 'Fachada: pasta, imprimante y pintura elastomérica', 'unidad': 'm2', 'cantidad': 2598.96, 'pu_estimado_clp': 39495.38, 'total_estimado_clp': 102646913, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-VEN-001', 'partida': 'Ventanas PVC termopanel con quincallería', 'unidad': 'm2', 'cantidad': 835.38, 'pu_estimado_clp': 282703.74, 'total_estimado_clp': 236165050, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-PAC-001', 'partida': 'Puerta de acceso departamento (madera sólida, cerradura de seguridad)', 'unidad': 'un', 'cantidad': 108, 'pu_estimado_clp': 436527.84, 'total_estimado_clp': 47145007, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-PIT-001', 'partida': 'Puertas interiores (MDF, marco y quincallería)', 'unidad': 'un', 'cantidad': 405, 'pu_estimado_clp': 199555.58, 'total_estimado_clp': 80820010, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-MCO-001', 'partida': 'Muebles de cocina (base + mural, cubierta cuarzo)', 'unidad': 'm', 'cantidad': 324, 'pu_estimado_clp': 415740.8, 'total_estimado_clp': 134700019, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-CLO-001', 'partida': 'Closets en dormitorios', 'unidad': 'un', 'cantidad': 216, 'pu_estimado_clp': 582037.12, 'total_estimado_clp': 125720018, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-ART-001', 'partida': 'Artefactos sanitarios y grifería (set por baño)', 'unidad': 'un', 'cantidad': 189, 'pu_estimado_clp': 623611.2, 'total_estimado_clp': 117862517, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-IMP-001', 'partida': 'Impermeabilización de cubierta y terrazas (membrana asfáltica)', 'unidad': 'm2', 'cantidad': 703.8, 'pu_estimado_clp': 56125.01, 'total_estimado_clp': 39500782, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-BAR-001', 'partida': 'Barandas metálicas de escaleras y terrazas', 'unidad': 'm', 'cantidad': 628.8, 'pu_estimado_clp': 108092.61, 'total_estimado_clp': 67968633, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-SEN-001', 'partida': 'Demarcación y señalética estacionamientos', 'unidad': 'un', 'cantidad': 68, 'pu_estimado_clp': 49888.9, 'total_estimado_clp': 3392445, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}, {'codigo': 'NB-TER-AIS-040', 'partida': 'Aislación térmica interior muros perimetrales (EPS 40 mm + yeso-cartón)', 'unidad': 'm2', 'cantidad': 2598.96, 'pu_estimado_clp': 43652.78, 'total_estimado_clp': 113451829, 'origen': 'cargado', 'ficticio': False, 'oferentes': [], 'todos_sobre_umbral': False}] (0.1 s) | ✅ |
| `region-inexistente` | crear_licitacion 400 | 400 La región debe ser un código entre 01 y 16 (campo «region»). (0.0 s) | ✅ |
| `region-texto` | crear_licitacion 201/400 | 400 La región debe ser un código entre 01 y 16 (campo «region»). (0.0 s) | ✅ |
| `nombre-licitacion-vacio` | crear_licitacion 400/413/415/422 | 400 El nombre de la licitación debe tener entre 3 y 120 caracteres (campo «nombre»). (0.0 s) | ✅ |

## Qué falló

- `partida-duplicada` — Se lee sin 500 y la partida duplicada queda marcada (cantidad del doble o aviso); no se suma en silencio.
  - subir: hallazgo cantidad_baja en ofertas limpias: Revestimientos Tope SpA (NB-TER-PFL-001), Terminaciones Límite Ltda. (NB-TER-PFL-001)
- `cantidades-decimales-absurdos` — Los decimales de más no generan hallazgos; la cantidad 0,000001 sí da cantidad baja en su partida.
  - subir: hallazgo cantidad_alta en ofertas limpias: Revestimientos Tope SpA (NB-TER-PAC-001), Terminaciones Límite Ltda. (NB-TER-PAC-001)
- `oferta-usd` — NextBrick no convierte dólares: debería avisar la moneda (hallazgo de moneda) o rechazar con un mensaje claro; nunca leer los dólares como pesos.
  - subir: falta hallazgo iva_o_moneda
- `anticipo-100-contradictorio` — Sale el hallazgo de anticipo alto; la contradicción no rompe la lectura.
  - subir: falta hallazgo anticipo_alto
- `correo-cinco-adjuntos` — Los 5 se cargan y la oferta queda con las 19 partidas (o al menos un aviso); no debería quedarse solo con el último archivo y marcar 15 omisiones.
  - correo: 16 hallazgo(s) omision que no deberían estar
- `cotizacion-1000-filas` — Lee las 1.000 filas en un tiempo razonable. Cada fila es una partida del itemizado con «· Piso NN» al final: debería reconocerse (sin 1.000 códigos dudosos) y, como las cantidades suman lo del itemizado, sin hallazgos de cantidad ni omisiones.
  - subir: 18 hallazgo(s) omision que no deberían estar
  - subir: 988 hallazgo(s) codigo_dudoso que no deberían estar
- `tope-entre-vercel-y-backend` — En producción Vercel corta todo cuerpo sobre 4,5 MB con su propio 413 en inglés (FUNCTION_PAYLOAD_TOO_LARGE) antes de llegar al backend, que acepta hasta 5 MB: entre 4,5 y 5 MB el usuario ve el error de Vercel. Debería: el front avisar antes de subir y el backend alinear su tope bajo 4,5 MB. En memoria responde 200 (documenta la brecha).
  - subir: tardó 12.5 s (máximo 10 s)
  - subir: HTTP 200 (se esperaba [413]): {"oferente":"Acabados Borde SpA","partidas_leidas":19,"reemplazada":false,"version":1,"version_anterior":null,"ronda":null,"avisos_lectura":[],"hallazgos_nuevos":[],"corrida_agente":{"corrida_id":"b27
- `itemizado-codigos-repetidos` — Se crea, pero el código repetido queda marcado como dudoso (o se rechaza con mensaje claro); nunca se pisa una partida con la otra en silencio.
  - crear_licitacion: partidas_dudosas=0 (se esperaba ≥ 1)
