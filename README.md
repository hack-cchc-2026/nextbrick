<p align="center"><img src="docs/marca/nextbrick-logo.svg" alt="Brickies by NextBrick" width="480"></p>

<p align="center"><img src="docs/marca/nextbrick-marca.png" alt="Paleta y tipografías de Brickies by NextBrick" width="900"></p>

## Qué es

**Brickies** <sub>by NextBrick</sub> es un agente para el área de Estudios y Subcontratos de una constructora. Hack CChC 2026, Track 01: Agentes para el desarrollo del proyecto.

Cuando llega una cotización, el agente la lee tal como viene (Excel, CSV o PDF) y lleva cada línea a un código único de partidas, el código Brickies. Después la compara contra dos verdades: lo que cotizaron los demás oferentes (¿midió lo mismo?) y lo que la empresa ya pagó, en UF del día (¿el precio es real?). Suma la ficha del proveedor y pondera con los criterios del mandante. Cada hallazgo trae su fuente.

El agente decide solo qué revisar: usa herramientas (leer, comparar, consultar la ficha, rankear, redactar consultas al oferente) y deja una bitácora paso a paso con lo que pensó y lo que encontró. Esa bitácora es la que cuenta cada Brickie en el front. El modelo interpreta y decide qué mirar; **los números salen de código** y se pueden reproducir. **El agente no adjudica**: una persona confirma o descarta cada hallazgo y elige al oferente.

**Producción:** <https://nextbrick-tawny.vercel.app> · estado en [`/api/salud`](https://nextbrick-tawny.vercel.app/api/salud)

**API para el front:** [`docs/contratos.md`](docs/contratos.md) (cada endpoint de `/api/estudio` por flujo de uso, con entrada, salida, errores y curl) · Swagger en [`/api/estudio/docs`](https://nextbrick-tawny.vercel.app/api/estudio/docs)

## Cómo está armado

| Carpeta | Qué tiene | Detalle |
|---|---|---|
| `web/` | El front «los Brickies»: cada Brickie es un paso del agente y muestra un hallazgo a la vez, con su evidencia y una decisión. **Uni** ordena y codifica (pasos 02–03), **Compi** compara cantidades y **Billi** precios (paso 04), **Archi** recuerda al proveedor (05), **Dell** pondera y recomienda (06) y **Cady** revisa la vivienda del proyecto en su lote y marca qué materiales o complementos pide (fundación, aislación, conexión sanitaria) (07–10); la licitación adjudica partidas, no la vivienda | HTML + JS estático, personajes 3D con Three.js en `web/vendor/` (sin CDN); banco de pruebas en `web/dev/mono.html` |
| `estudio/` | Motor y API de los pasos 01–06: lectura, código Brickies, las dos verdades, ficha del proveedor, ponderación y consulta al oferente | [`estudio/README.md`](estudio/README.md) |
| `cad/` | Pasos 07–10, «VIT en el lote»: pone una vivienda industrializada tipo (catálogo Minvu) en un lote y la verifica contra el plan regulador, la OGUC y el art. 6.2.9, con complementos (fundación, térmico, sanitario). Salidas SVG, vista 3D, DXF por capas, servidor MCP y puente con AutoCAD para Mac | [`cad/README.md`](cad/README.md) · [nota de diseño](datawarehouse/notes/2026-12-18-diseno-vit-en-el-lote.md) |
| `api/` | FastAPI que monta `/api/estudio` y `/api/cad` y sirve `web/` | sección *Correr y desplegar* |
| `datawarehouse/` | Notas de investigación y marca de la CChC | `notes/`, `assets/` |
| `docs/marca/` | Logo y marca de Brickies by NextBrick | |

## Estado

| Módulo | Estado | PR |
|---|---|---|
| Front «los Brickies» con personajes 3D, conectado a `/api/estudio` (con `?mock=1` para ensayar sin red) | En producción, con Cady conectada a `/api/cad` (veredicto, selector de lote y régimen, plano en planta o 3D, chequeos con fuente, complementos y descarga del DXF) y la bitácora del agente dentro de cada personaje («En esta licitación hice», su pregunta antes de los botones y la recomendación en Dell). Selector propio manejable con teclado; selector de licitación en la cabecera y «Descargar el cuadro comparativo (Excel)» en Dell. Probado en un ensayo completo en producción (6 fallas, arregladas en #41). «＋ Sumar una cotización» con Uni y «Descargar el informe de adjudicación (PDF)» en Dell. «＋ Crear una licitación» con Uni desde la cabecera y «Abrir en AutoCAD» en Cady (solo si el puente local responde). Criterio Integral en Dell; presupuesto con Billi; catálogo de partidas y sinónimos con Uni; condiciones comparadas con Compi; «Lo que hice solo», la bitácora de cada corrida del agente; registro de Archi con frase propia por acción; versiones y rondas; revisado a tamaño teléfono; Cady abre AutoCAD en un clic con el puente. Hallazgos de condiciones, moneda e IVA con frase propia de cada integrante; a quién se le pidió cotización y el plazo, con Uni; bandeja «Esto llegó por correo» con Asignar. «Desde tu última visita pasaron N cosas» al volver a una licitación y copiar una licitación desde la cabecera. Pantallas de respuesta del oferente («Ya la envié», «Llegó la respuesta»), histórico de la empresa (Billi y Archi), cierre de contrato con Archi (paso 11) y Cady que parte de la licitación adjudicada | #1, #4, #18, #21, #22, #24, #26, #29, #35, #41, #45, #46, #49, #50, #67, #71, #73, #76, #81, #84, #95, #96, #97, #105–#126 |
| Deploy (Vercel + FastAPI) | En producción | #2, #3, #6 |
| Motor de estudio, pasos 01–06 | En producción, con base de datos (Neon). Dos licitaciones de demo: `mirador-sanitarias` y `alto-maule-electricas` (`GET /api/estudio/licitaciones`) | #5, #19, #32 |
| Crear y borrar licitaciones con su itemizado (`POST/GET/DELETE /api/estudio/licitaciones`; ejemplo en `estudio/ejemplos/itemizado-ejemplo.csv`) | En producción, con pantalla «Crear una licitación» | #39, #67 |
| Informe de adjudicación en PDF: ranking, por qué la más barata no quedó primera, hallazgos con la decisión de la persona y bitácora del agente (`GET …/informe.pdf?criterio=`) | En producción, con botón en Dell | #40, #50 |
| Auditoría de quién decidió qué y administración de sinónimos aprendidos | En producción, con pantalla con Archi (línea de tiempo en frases, desde Dell y la cabecera) | #43, #55, #59 |
| Cierre de contrato (paso 11): monto final, aumentos y atraso del adjudicado alimentan la ficha del proveedor y el histórico de precios | API en producción; sin pantalla desde #227 | #61, #81 |
| Copiar una licitación y ver sus novedades; ciclo de vida con cierre, estado, invitados y recordatorios; catálogo de partidas administrable; `contexto-cad` con especialidad, origen de cada precio y criterio de adjudicación | API en producción; sin pantalla desde #227 | #58, #65, #77, #79 |
| Ingesta de cotizaciones por correo: webhook protegido con secreto, bandeja y asignación a licitación | En producción, cerrada (503 «no configurada») hasta configurar el secreto | #56 |
| Si el modelo falla, la app sigue: corte por flujo (PDF 45 s, turno del agente 20 s, consulta y resumen 12 s), un reintento, cortacircuito y `aviso_modelo`; `llm_estado` en `/api/salud` | En producción. Para la demo conviene subir Excel o CSV | #55, #62 |
| Subir una cotización (xlsx, csv o pdf) a una licitación y que el agente la revise al llegar (`POST …/licitaciones/{id}/cotizaciones`; ejemplo en `estudio/ejemplos/`) | En producción, con pantalla «Sumar una cotización» | #28, #49 |
| Cuadro comparativo en Excel, con hojas de resumen, partidas y hallazgos (`GET …/licitaciones/{id}/cuadro.xlsx?criterio=`) | En producción, con botón en Dell | #31, #45 |
| Monitoreo: `metricas_hoy` en `/api/salud` (requests, errores 5xx, rutas lentas), cabecera `X-Duracion-ms` y prueba de humo post-deploy (`scripts/humo.py`) | En producción | #36, #38 |
| Cerrar la consulta al oferente: marcarla enviada a mano y registrar su respuesta, con el hallazgo y el ranking antes y después (`POST …/hallazgos/{hid}/consulta/enviada` y `…/respuesta`) | En producción, con pantalla en cada hallazgo | #44, #76 |
| Tokens y costo estimado del modelo en `/api/salud`; adjudicación en `contexto-cad` para que Cady parta de lo adjudicado | En `main` | #48, #52 |
| Cargar el histórico de la empresa (precios pagados y fichas de proveedores) | API en producción; sin pantalla desde #227 | #42, #73 |
| Presupuesto del estudio: cada oferta contra el presupuesto, con alertas, en el Excel y el PDF; agente enfocado en la cotización subida; respaldo y restauración de una licitación (`GET …/respaldo`, `POST /licitaciones/respaldo`); contratos documentados en `/api/estudio/docs` y `docs/contratos.md`; conexiones a Postgres reutilizadas y arranque más rápido | API en producción; sin pantalla desde #227 | #60, #63, #64, #69, #72 |
| Condiciones comerciales y exclusiones de cada cotización (plazo, validez, anticipo, garantías), con hallazgos y en el cuadro: la demo pasa de 9 a 13 hallazgos en Sanitarias y de 7 a 13 en Eléctricas (con #82), sin cambiar los rankings | En producción | #78 |
| Moneda e IVA: cotizaciones en UF o con IVA incluido se llevan a CLP neto antes de comparar, con hallazgo `iva_o_moneda` | En producción | #82 |
| Cuarto criterio de Dell, `integral`, que pondera también condiciones comerciales y presupuesto; pasos del flujo con estado real del 02 al 11 (`pasos_detalle` con motivo); el agente usa presupuesto, condiciones, versiones, invitados y cierres; adjudicar por nombre corto y 409 si se sube después de adjudicar; bandeja de correo sin datos personales | API en `main`; sin pantalla desde #227 | #99, #100, #101, #103 |
| Versiones de cotización (v1, v2…, diferencias por código, volver a una anterior) y rondas de mejor oferta; líneas dudosas del itemizado como hallazgos de Uni; prueba del ciclo completo de Estudios y Subcontratos por la API | API en producción; sin pantalla desde #227 | #80, #83, #85, #87, #90, #92 |
| Memoria consistente: borrar una licitación creada o readjudicar borra su cierre, el histórico cuenta los cierres, UF compartida y respaldo con versiones y rondas | API en producción; sin pantalla desde #227 | #102 |
| Pruebas de flujo del front en `tests/web/` (26 recorridos en jsdom, modo ejemplo o contra el backend local) | Reemplazadas en #227 por una sola prueba de humo (`node tests/web/correr.mjs`, 22 checks) | #120, #125 |
| Corridas del agente (lista, detalle y canal de llegada), reiniciar las borra; evidencia de moneda e IVA sin celdas repetidas | API en producción; sin pantalla desde #227 («Lo que hice solo» y las corridas del agente) | #127, #128, #137 |
| Detalle de los errores 5xx en `/api/salud`, partidas con las dudosas confirmadas, agente enfocado en la cotización que llega por correo y fecha de cierre en hora de Chile | En producción | #132 |
| Repaso del camino de la demo a 1280×800 y 1440×900 (foco, scroll, «¿De dónde saca esto…?», «¿Quién decide?», Cady «La vivienda en el lote») | En producción | #143, #144 |
| Notas de backend de Felipe: nombre del oferente en el correo, resumen en la bandeja, RUT con dígito verificador (avisa sin rechazar), `codigo_sugerido` en líneas dudosas, `reemplazo` en sinónimos | En producción | #136 |
| Detalles del camino de la demo: nombres en Compi, frases de Cady, «alguien que no dejó su nombre», bitácora vacía tras adjudicar | En producción | #146 |
| Cady deja elegir la vivienda tipo junto al lote: al cambiarla se recalculan veredicto, normas, plano, 3D, DXF y AutoCAD; se ve el edificio de 5 pisos cabiendo en Quilpué | En producción | #148 |
| Entrada a la demo: llegada de los Brickies, portada «Tus obras» con la ficha de cada obra (`?obra=`), Armando (guía de primera visita), «Adjudicar» con aviso de pendientes y confirmación, lectura dudosa visible y menú «⋯» en teléfono | En producción | #140, #142 |
| Segunda pasada de textos: fechas «22 de diciembre a las 18:00» en hora de Chile, fuentes de Billi y Archi, porcentajes con coma; en `cad/`, la rasante dice la región con su nombre | En producción | #150, `ac1a61d` |
| Repaso de Felipe: Uni cuenta solo partidas (sin la fila «TOTAL NETO»), `puntos_condiciones` en el ranking (lo que le cuestan sus condiciones a cada oferente) y Billi con el precio pagado en pesos (`mediana_texto`) | En producción | #152 |
| Armando en versión demo: guion de 7 pasos en el orden de la demo, mono 3D como los Brickies; al entrar solo asoma y ofrece mostrarlos (siguen el botón y `?guia=1`) | En producción | #155 |
| Kit de prueba en `estudio/ejemplos/kit/`: licitaciones ficticias derivadas de la Documentación Tipo CChC, con itemizado, presupuesto, cotizaciones en Excel, CSV y PDF con problemas distintos (UF con IVA, partidas dudosas, omisiones, precios fuera de rango), correos de prueba y un LEEME con lo que debería salir | En el repo; fuera de la demo desde #260 | #156 |
| Vista de demo de Cady: solo los cruces vivienda–lote con todos sus datos, cada uno dice «cabe» o «no cabe» (48 cruces en 2 viviendas sobre 24 lotes); `GET /api/cad/vista-demo`, herramienta MCP `vista_demo` y `?demo=1` en la página de cruce | En producción | `39dc3f7` |
| Entrada por correo con proveedor intercambiable: CloudMailin (plan gratis), Postmark o formato propio; la cotización se asocia con `[NB:<id>]` en el asunto o con `buzón+<id>@cloudmailin.net`. Detalle en [`docs/correo.md`](docs/correo.md). En producción hay una licitación de prueba del kit, «Sanitarias Los Boldos (kit)» | En producción | #159 |
| Portada «Tus obras» en filas: decisiones pendientes, los Brickies con sus monos, una acción principal por obra y las demás siempre en el mismo lugar; de 390 a 1440 px | En producción | #160 |
| Consulta al oferente: no se ofrece tras decidir y el botón cierra el borrador si está abierto; portada «Tus obras» densa para empresas con muchas obras (filas de unos 87 px) | En producción | #162 |
| Todo el proceso con el aspecto nuevo: entrada con los Brickies en 3D y login simple (nombre y empresa, sin contraseña; sacado en #229), «Tus obras», ficha de la obra con la línea de tiempo cliqueable (Cotizaciones → Revisión → Recomendación → Adjudicación → Lote), sumar cotización en la ficha, una página por pendiente con «Preguntarle al oferente», Dell con la adjudicación al lado y el lote de Cady con plano, norma y DXF | En producción | #153, #154 |
| «Conectar con AutoCAD» desde la app publicada: si Chrome va a pedir permiso de red local, Cady lo ofrece y espera la respuesta (hasta 90 s) antes de mostrar «Abrir en AutoCAD»; en local y con el permiso ya dado no cambia nada | En producción | #164 |
| AutoCAD desde brickies.app: el puente local acepta `https://brickies.app` y `https://www.brickies.app` (antes respondía 403); en la página del Lote vuelve «Conectar con AutoCAD» cuando Chrome pide permiso de red local (después de un clic, nunca al cargar), y con el puente a la vista aparecen «Abrir en AutoCAD» y «Reiniciar AutoCAD». Quien tenga el puente encendido debe reiniciarlo | En producción | #244 |
| «La cuadrilla» pasa a llamarse «los Brickies» en todos los textos de la app (un integrante es «un Brickie»); no cambian identificadores, clases ni la API | En producción | #168 |
| Portada con buscador de obras (sin tildes ni mayúsculas, acepta un error de tipeo; por obra, comuna, oferente y estado), orden por fecha de cierre y «Crear una licitación» junto al título; sale «Copiar» | En producción | #167 |
| Casos borde en `estudio/ejemplos/bordes/`: 61 casos **ficticios** (archivos raros, contenido raro, correo y escala) con su corredor `scripts/probar_bordes.py` y su test; 4 arreglos del backend (CSV en latin-1, montos «$ 1.234.567.-» y «1,2 MM», Excel con contraseña) | En producción | #172 |
| Licitaciones reales para probar: 43 de MOP, salud, FF.AA. y educación más 46 de suma alzada, de datos abiertos de Mercado Público; las personas naturales (incluidas E.I.R.L. y sociedades con nombre de persona) van anonimizadas. Resultados de la prueba local en `estudio/ejemplos/reales/` | En producción (solo datos y scripts) | #169 |
| Licitaciones reales municipales del sur (Ñuble a Magallanes): 21 más, con la misma anonimización de personas naturales y su prueba contra el backend local | En producción (solo datos y scripts) | #170 |
| Más licitaciones reales: municipales del norte, O'Higgins y Maule, y la tanda de Mercado Público limpia (reemplaza a #166); 61 en total, con las personas naturales anonimizadas | En producción (solo datos) | #171, #179 |
| 27 licitaciones reales de materiales de la Municipalidad de Lota (PMU-E 2026, datos abiertos de ChileCompra): 11.088 ofertas por línea en `estudio/datos/publicos/licitaciones/lota-pmu-2026/`, con lo que encontraría cada Brickie (nombres distintos para el mismo producto, 118 líneas a $1, cantidades fuera de proporción, la misma línea en 11 a 25 licitaciones). Personas naturales y empresas individuales anonimizadas | En `main`; todavía nada lo carga | #237 |
| Unidades sin equivalente (saco, par, tineta) ya no rompen `/hallazgos`; lo necesita la obra real de Lota | En producción | #247 |
| Demo solo con datos reales: cuatro **obras base** protegidas (Aeropuerto El Tepual, Puerto Montt; Materiales CET, Copiapó; Cubiertas de colegios, Rancagua; y una copia de respaldo de Lota con sus 6 cotizaciones), en `estudio/ejemplos/obras-base/`. Salen de la demo las ficticias (Mirador, Alto Maule, Los Coigües y el kit de Los Boldos): sus archivos quedan en el repo, pero no se cargan | En producción | #259, #260 |
| Obra real de Lota (3017-14-LE26, materiales PMU-E) que llega por correo en vivo, con «Reiniciar demo» (id fijo; `sin_licitacion`, `cero` o `completa`). Archi trae readjudicaciones desde datos públicos con texto neutro («3 de sus 13 adjudicaciones se readjudicaron a otro proveedor»), nunca «incumplió» | En producción | #250, #253, #257 |
| «Limpiar demo» en «Tus obras»: deja toda la demo en su inicio (`GET /api/estudio/demo/reiniciar` explica qué pasa; `POST` lo hace). Las obras base vuelven a su estado inicial y nunca se borran; la Lota del correo se borra para mandarla de nuevo; las licitaciones creadas durante la demo se borran | En producción | #254, #255, #257, #259, #260 |
| Textos con datos reales de Lota: Billi mide contra la mediana de los otros oferentes cuando no hay precio pagado, nombres cortos, omisiones, líneas no reconocidas que proponen la partida «no cotizada» más parecida, partidas sin unidad como «unidades» | En producción | #257; `ac40333` y `d4bce09` (directo a `main`) |
| Cady pasa al **detalle constructivo** de los dos edificios ficticios del paquete (Mirador Los Aromos y Parque Los Boldos): propone alternativas más económicas o más ecológicas, cada una con lo que gana, lo que cuesta y su fuente; sin fuente, no se muestra. Página `/api/cad/detalles?proyecto=<id>`; en AutoCAD, `NB3DMODE`, `NBAESTHETIC` y `NBOPTIMAL`. Mover una vivienda en un lote queda como patio de pruebas. En una compra de materiales como Lota, la etapa de Cady lleva a esos dos edificios | En producción | #256, #263 |
| Tutorial de Armando sobre la obra real de Lota (la del correo o su copia de respaldo); en su versión corta parte en Uni y da un solo globo por Brickie (seis pasos), con las flechas del teclado. Solo lee: ningún POST | En producción | #261, #262, #264 |
| Arreglos encontrados con licitaciones reales: P.U. de $0 o $1 se toma como «no oferta esta línea»; «bruto» en una partida ya no se lee como IVA incluido; precio extremo entre oferentes sin histórico; oferta en dólares se avisa y no se compara; varios adjuntos de un oferente en un correo se combinan; nombres de partida de hasta 500 caracteres; descripción repetida ya no da omisiones falsas | En producción | #178 |
| El botón de Armando en la cabecera es una píldora amarilla «Tutorial» con su retrato (en teléfono sigue en el menú) | En producción | #181 |
| Armando en las páginas nuevas (Tus obras, ficha, pendiente, recomendación y lote), con un guion corto por página | Reemplazado en #238 (siguen los de Crear y Correos) | #175 |
| Presentación en `/presentacion/`: Armando cuenta la historia de Jorge, jefe de proyectos en una empresa pequeña, y «Un proyecto de Jorge» en 7 pasos, uno por Brickie, que avanzan solos (uno cada 0,85 s), solo con la animación de los Brickies yendo hacia Jorge (sin la línea de pasos, las tarjetas ni el globo de Armando), hasta «Jorge licita como una empresa grande.»; avanzar durante la animación salta al cierre. Láminas de datos: 97 % de las constructoras son pymes («Para ellas es Brickies») y se llevan el 35 % de lo que compra el Estado; «Las pymes se demoran más que las empresas grandes.» (9 de 10 obras públicas las gana una pyme; días de plazo por cada 100 m² edificados: 83 una pyme, 34 una grande; Mercado Público 2024–2025). Lámina de Armando «Solo armando mejores soluciones, vamos a poder construir mejor.». El botón «Abrir Brickies» a brickies.app está en «Un proyecto de Jorge.», donde empieza la demo. Jorge en 3D en su escritorio; los Brickies llegan en fila, meten sus papeles al computador y celebran con él (`jorge3d.js`; sin WebGL queda la casa que se construye; al recargar ya no asoma el Armando plano mientras carga el 3D). Sin rótulos de sección, sin la lámina final de Jorge, QR del cierre a brickies.app, favicon de la app y notas de fuente en 16 px | En producción | #174, #185, #186, #193, #196, #197, #200, #202, #205, #212, #215, #222, #225, #226, #228, #232, #234, #241, #242, #246, #248, #251; frase de Armando en `e13df53` (directo a `main`) |
| «Reiniciar demo» para AutoCAD, en la página de cruce y junto a «Abrir en AutoCAD» en la escena de Cady: descarta pedidos cruzados en el puente sin borrar el dibujo (`POST /autocad/reiniciar`; hay que reiniciar el puente local para tener la ruta) | En producción | #183 |
| Lectura de CSV separados por «;» con comas en la descripción, y partidas reales que empiezan con «VALOR NETO…» ya no se descartan como subtotal | En producción | #184 |
| Página de calce casa ↔ lote (`/api/cad/match`) con el aspecto de la app y Cady, usable en teléfono, y su entrada «Probar otra vivienda u otro lote →» desde el Lote; «Abrir en AutoCAD» desde esa página, como en Cady | En producción | #187, #189 |
| Obra de demo **ficticia** Conjunto Los Coigües: cinco oferentes cuyas cotizaciones hacen trabajar a los seis Brickies (Uni, Compi, Billi, Archi, Dell y Cady), con sus scripts de generación y carga | En el repo; fuera de la demo desde #260 | #188 |
| Lectura de planillas .xls y de formularios públicos (columna «Ítem», títulos como «OBRAS CIVILES», filas en blanco y varias hojas) | En producción | #191 |
| Lectura de PDF digitales con tablas sin bordes | En producción | #195 |
| Lectura de itemizados públicos reales que antes se rechazaban: formularios sin columna de unidad, hojas que declaran un millón de filas, `.xls` que xlrd no abre (reintento con calamine) y «Descripción» antes que «Partidas»; 9 archivos de licitaciones públicas pasan a cargar y la demo lee igual | En producción | #204 |
| Licitaciones cuyo itemizado no calza con el catálogo: las partidas sin candidato reciben un código local (`NB-LOC-…`) y las ofertas se emparejan por número de ítem o por descripción con la misma unidad, citando la evidencia en cada hallazgo; hasta 2.500 partidas. En 13 licitaciones reales las líneas comparables pasan de 0 a 5.313; la demo da los mismos hallazgos | En producción | #206 |
| Página de calce más limpia: «Los lotes» como sidebar agrupado por comuna, el lote elegido como título, las normas en un switch bajo el plano con su porqué en un colapsable, Planta/3D y zoom (+ obra completa, − la casa) sobre el mapa, sin buscador ni «Solo reales» | En producción | #210 |
| Licitaciones por correo: cada correo se clasifica como licitación, cotización u otro (reglas `[NB:<id>]` / `[NB:nueva]`, después los adjuntos y solo si hay duda una consulta corta al modelo); un correo de licitación la crea con su itemizado. Cada licitación y cotización guarda su `origen` (`correo`, `web`, `api`, `ejemplo`) y el listado trae `cotizaciones_por_origen`. Detalle en [`docs/correo.md`](docs/correo.md) | En producción | #213 |
| Solo `[NB:nueva]`, `[NB:licitacion]` o la dirección `+nueva` crean una licitación por correo (el buzón es público); si no, el correo queda `por_clasificar` con la clasificación sugerida | En producción | #217 |
| «Reiniciar demo» de la obra Conjunto Los Coigües: vuelve al punto `antes_correo` (3 cotizaciones subidas a mano) `cero` (recién creada) o `sin_licitacion` (sin la licitación, que llega por correo con `[NB:nueva]` y el itemizado, con el mismo id) con el mismo id, para repetir la demo del correo en vivo (`POST /api/estudio/licitaciones/{id}/reiniciar-demo`; guion en `estudio/ejemplos/obra-coigues/correo-demo/`) | En el repo; fuera de la demo desde #260 | #216, #233 |
| «Reiniciar demo» en la ficha de la obra y en «Tus obras» (solo en obras de demo, con selector de punto y confirmación propia); origen de las cotizaciones (`correo`, `web`…) en «Tus obras» y la ficha; la bandeja trata `por_clasificar` como «esperando» | En producción | #220 |
| Cady, Armando y la lámina de Cady: la licitación adjudica partidas, no la vivienda; mover la casa o probar otra VIT u otro lote queda como estudio anterior al permiso | En producción | #219 |
| Sin vista antigua, primera parte: «Corregir la moneda o el IVA» se resuelve en la página del pendiente; «Crear una licitación» es una página con aspecto de ficha (desde un itemizado o copiando una obra); `?licitacion=<id>` redirige a `?obra=<id>`. La vista antigua ya no se alcanza desde la app, incluida su bandeja de correo hasta que entre la segunda parte | En producción | #223 |
| Sin vista antigua, segunda parte: se borró del front (77 archivos) y la bandeja de correo pasó a la estructura nueva (botón «Correos» en «Tus obras» o `?correos=1`). Sin pantalla quedan: «Es otra», «Lo que hice solo» y las corridas del agente; catálogo y sinónimos, presupuesto, carga del histórico y respaldo; invitados y recordatorios, rondas de mejor oferta, versiones de cotización y condiciones comerciales; cierre de contrato, criterio integral explicado, novedades, registro de decisiones y borrar una licitación. El backend y sus endpoints siguen | En producción | #227 |
| Sin login: la app abre directo en «Tus obras» con la sesión «Demo · NextBrick»; sale también «Salir» | En producción | #229 |
| Un correo con varios adjuntos se separa por oferente, y `[NB:nueva]` crea la licitación con sus cotizaciones | En producción | #235 |
| Tutorial de Armando para la presentación: recorre a los seis Brickies sobre Conjunto Los Coigües (Tus obras → ficha → un pendiente real de Uni, Compi, Billi y Archi → Dell → Cady → cierre; 22 pasos con cinco cotizaciones), con los datos de la pantalla; si un Brickie no tiene pendientes, lo explica desde su tarjeta. Se avanza con → / Espacio / Enter / AvPág y se retrocede con ← / RePág, también al cambiar de página. Solo lee: no decide ni adjudica | Reemplazado en #261, #262 y #264 | #238 |
| El producto se llama **Brickies** <sub>by NextBrick</sub> en todo lo que ve la persona (títulos, logos, textos, exportación); lo interno no cambia (paquetes `nextbrick_*`, rutas, variables, complemento de AutoCAD `nextbrick.lsp`) | En producción | #199 |
| Logo con los ojos moviéndose de lado a lado en la app, la presentación y la página de calce | En producción | #201 |
| Dominio [brickies.app](https://brickies.app) (y `www`): apunta al mismo despliegue de Vercel; `nextbrick-tawny.vercel.app` sigue funcionando | En producción | — |
| CAD: el edificio en 3D con sus materiales, desde los planos DXF de dos proyectos **ficticios** (Parque Los Boldos y Mirador Los Aromos) sobre su terreno y su barrio de OpenStreetMap; cubicación contra el presupuesto (17 de 19 y 19 de 21 parámetros confirmados); MCP `listar_proyectos`, `modelo_3d`, `cubicar_materiales`, `dibujar_3d`, `exportar_dxf_3d`; API `GET /api/cad/proyectos` y por proyecto `/modelo3d`, `/cubicacion`, `/3d`, `/dxf3d`; en AutoCAD `NB3DMODE`, `NB2DMODE` y `NBRAYOSX` (`nextbrick.lsp` 1.5) | En producción | 741fb03 |
| En curso: archivos reales de obras fuera de Mercado Público (Nico); prueba con un correo real a CloudMailin. Pendientes del front que anotó Nico: en la página de pendiente «Preguntarle al oferente» no alterna el borrador; el enlace «Abrir en AutoCAD» de la página del lote todavía no usa `api.autocadPermiso()`, así que en producción no aparece; `monos3d.js` importado dos veces | En curso | — |
| UF real desde mindicador.cl, con respaldo rotulado si falla | En producción; además UF por fecha para convertir el histórico (`GET /uf?fecha=`) | #27, #30, #33, #70 |
| Agente con herramientas: recorre la licitación solo, pregunta lo dudoso, redacta consultas y recomienda sin adjudicar; deja bitácora (`GET /api/estudio/licitaciones/{id}/agente`) | En producción; se muestra en el front | #17, #22, #24 |
| Precios públicos MINVU/SERVIU como respaldo (sanitarias y eléctricas DS27) | En producción; no entran al cálculo | #7, #37 |
| Partida dudosa en la demo (el agente pregunta y aprende) | En producción | #8, #12 |
| Borrador de consulta al oferente | En `main`; una persona lo aprueba, nada se envía solo | #9 |
| Proveedor del modelo configurable (Anthropic u OpenAI), con caché y tope de gasto diario | En producción | #10, #13 |
| CAD, pasos 07–10 («VIT en el lote») | En producción (`/api/cad`), 473 tests del motor y 447 del puente con AutoCAD. 31 lotes: el edificio Baumax de 5 pisos cabe en 5 sitios reales, todos con el régimen general (Quilpué ZR2, 3 sitios DS19; Nueva Imperial ZM2, 2 sitios); con el art. 6.2.9 no cabe nunca (admite hasta 12 viviendas por predio y el edificio tiene 20). La licitación de Valparaíso ve 9 lotes en su región. Lo que necesita para caber: `datawarehouse/notes/2026-12-19-lotes-en-altura.md`. Frente a 17 decisiones reales de DOM y SEREMI: 1 coincide, 1 no (riesgo de tsunami, sin esa capa) y 15 no son comparables, con su razón (`datawarehouse/notes/2026-12-19-reglas-casos-reales.md`). Parte de la licitación adjudicada: `GET /api/cad/inicio?licitacion=…` y `licitacion`/`preset` en `/verificar`, `/svg` y `/dxf` (sin lotes en una región, lo dice). Demo guiada de 12 pasos (`GET /api/cad/recorrido` o `uv run nextbrick-cad recorrido`), con el entorno real de OpenStreetMap como fondo solo visual («ubicación ilustrativa» en los lotes ficticios). Precios de complementos desde `contexto-cad` (163, cada uno con `ficticio` y fecha; 9 públicos del SERVIU). El DXF y AutoCAD entregan una lámina de emplazamiento (planta, cortes A-A y B-B, viñeta con el veredicto y los chequeos que fallan, norte y escala); `NBDETALLE` muestra todos los chequeos con su fuente. El puente informa el estado real de AutoCAD (cerrado, abierto, cargado o escuchando) y qué hacer. `NBDEMO` recorre 9 escenas dentro de AutoCAD con Enter, `NBMUEVE` mueve la vivienda con una letra (I, D, F, C, G gira, M mejor posición) y recalcula en cada paso, y «Abrir en AutoCAD» (galería) con `NBESCUCHA` hace ida y vuelta con el puente local (solo en el equipo con AutoCAD). En producción desde `3f0def2`, y Cady en el front lo muestra (#139): `NBESCUCHA` ya no deja AutoCAD tomado (sale sola a los 60 s sin pedidos, al apagarse el puente o con `POST /autocad/soltar`, botón «Soltar AutoCAD»); modo «dibuja y suelta» (`puente.py --teclas`), el recomendado para la demo, que nunca escribe `NBESCUCHA`; con el criterio «integral» Cady ordena con los cinco pesos que aplican al lote, reescalados a 100, y lo dice (`pesos.usados`, `pesos.no_aplican`); regiones con su nombre oficial y errores de la API en una frase en español. Sin probar con la ventana real de AutoCAD | merge directo `6c774c3`, `6e68d3a`, `680e4c8`, `c652175`, `9e2c170`, `c0b4b14`, `e5ca14c`, `2af17a7` y `f1fc35c`, #14, #16, #133, #139 |

**Datos.** Desde #260 la demo parte solo de licitaciones **reales** de Mercado Público (las cuatro obras base y la Lota del correo), con las personas naturales y empresas individuales anonimizadas. Las licitaciones ficticias anteriores (Edificio Mirador del Puerto, sanitarias; Alto Maule, eléctricas; Los Coigües y el kit), con sus oferentes y RUT ficticios, quedan en el repo para las pruebas. La UF es la real del día. En `cad/` hay 31 lotes. Los reales son sitios mapeados en OpenStreetMap o sitios de conjuntos del Minvu (DS19 y catastro) en su ubicación real; no son predios inscritos, y los del Minvu ya tienen edificios, así que van con «sitio de un conjunto completo, no un lote individual» (muestran que la norma admite el edificio, no que el terreno esté libre). Las cifras de Quilpué salen del Diario Oficial (26-07-2019) leídas de tablas en imagen. Los demás lotes son ficticios y, cuando se dibujan sobre calles reales, llevan «ubicación ilustrativa: lote ficticio». El suelo y la factibilidad sanitaria son ficticios y van rotulados. Los precios de los complementos los entrega el estudio: 9 son públicos del SERVIU y el resto sintéticos, y todo costo que los mezcla dice «precios de ejemplo (ficticios)». Los precios públicos son reales, cada uno con su URL, pero son precios de vivienda social sin gastos generales ni utilidades: se muestran como referencia, no como precio de mercado.

## Equipo

| Nombre | GitHub |
|---|---|
| Felipe Mellado | [@Phiripp](https://github.com/Phiripp) |
| Gabriela Morales | [@GabaMV](https://github.com/GabaMV) |
| Nico del Valle | [@nico-del-valle](https://github.com/nico-del-valle) |
| Vicente Alvear Miranda | [@Vicente-Alvear](https://github.com/Vicente-Alvear) |

## Paleta de color

| Color | HEX | Uso |
|---|---|---|
| Terracota | `#C4502F` | Color de marca: «Brick» y acentos |
| Grafito | `#1E2227` | Textos y fondos oscuros |
| Mortero | `#F4EFE8` | Fondo claro |
| Alerta | `#F2B134` | Señales y avisos |
| Plano | `#2F6FDE` | Enlaces y detalle técnico |

## Tipografías

| Uso | Fuente | Dónde |
|---|---|---|
| Logo y títulos | **JetBrains Mono ExtraBold** | [Google Fonts](https://fonts.google.com/specimen/JetBrains+Mono) · licencia OFL |
| Textos | **Inter** | [Google Fonts](https://fonts.google.com/specimen/Inter) · licencia OFL |

El logo está en trazos (`docs/marca/`): se ve igual aunque la fuente no esté instalada.

## Correr y desplegar

Un solo proyecto en Vercel: FastAPI en `/api/...` (`api/index.py`) y el frontend estático en `/` (carpeta `web/`). Python 3.12 con [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn api.index:app --reload   # http://127.0.0.1:8000 y http://127.0.0.1:8000/api/salud
uv run pytest
```

- `/api/estudio/...` monta `router` de `estudio/src/nextbrick_estudio/api.py` (pasos 01–06) y `/api/cad/...` monta `router` de `cad/src/nextbrick_cad/api.py` (pasos 07–10). Ambos son un `APIRouter()` sin prefijo. Mientras un módulo no exista, su ruta responde `{"estado": "pendiente", "modulo": ...}` (503) y `/api/salud` lo marca en `false`.
- `GET /api/salud` muestra qué módulos cargaron, la versión y si hay base de datos configurada.
- El frontend tiene que ser estático (HTML+JS o el build de Vite) dentro de `web/`, consumiendo `/api`.
- Variables de entorno (en Vercel, nunca en el repo): `DATABASE_URL` (Neon) y la clave del modelo: `ANTHROPIC_API_KEY` u `OPENAI_API_KEY` (opcionales `LLM_PROVIDER` y `OPENAI_MODEL`). Para tenerlas en local: `vercel env pull` (crea `.env.local`, ignorado por git).

Deploy en Vercel (equipo `nextbrick-hack`, proyecto `nextbrick`):

```bash
vercel link --yes --project nextbrick --scope nextbrick-hack   # una vez por checkout
vercel deploy --scope nextbrick-hack                           # preview
vercel deploy --prod --scope nextbrick-hack -e NEXTBRICK_VERSION=$(git rev-parse --short HEAD)   # producción
```

No hay previews automáticas por rama: el repo no está conectado a Vercel (conectarlo requiere un admin de la organización en GitHub). Cada deploy se hace a mano con los comandos de arriba.

Como el repo no está conectado a Vercel, Vercel no conoce el commit: sin el flag `-e NEXTBRICK_VERSION=...` el deploy a producción queda con `/api/salud` mostrando `version: "dev"`.

### Regla de deploy

- Producción (`vercel deploy --prod --scope nextbrick-hack -e NEXTBRICK_VERSION=$(git rev-parse --short HEAD)`) solo desde `main` actualizado: `git switch main && git pull` antes. Nunca desde una rama ni con cambios sin commit: el último deploy pisa al anterior y lo que se sube es la copia local, no GitHub.
- Ramas en desarrollo: solo preview (`vercel deploy --scope nextbrick-hack`); la URL se comparte en el hilo del aviso en Slack.
- Después de cada deploy a producción, avisar en el canal con el commit (`/api/salud` lo muestra); si muestra `version: "dev"`, faltó el flag `-e NEXTBRICK_VERSION`).
- Después de deployar, correr `uv run python scripts/humo.py` (prueba de humo contra producción, solo lectura; sale con error si algo falla).

### Pruebas del front

Una prueba de humo del camino principal en jsdom, en modo ejemplo (`?mock=1`): «Tus obras» sin rastros de la vista antigua, la ficha, un pendiente, «Corregir la moneda o el IVA» y la recomendación, sin controles nativos ni errores en la consola. Detalle en [`tests/web/LEEME.md`](tests/web/LEEME.md). Los 26 recorridos anteriores se borraron con la vista antigua (#227).

```bash
npm --prefix tests/web ci
node tests/web/correr.mjs          # o: npm --prefix tests/web run humo
```
