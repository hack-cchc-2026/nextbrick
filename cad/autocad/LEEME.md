# NextBrick en AutoCAD (Mac)

El motor de NextBrick dibuja en el AutoCAD abierto. Elige una VIT (vivienda industrializada) y un
lote, y AutoCAD dibuja una lámina de emplazamiento: la planta con el lote, el antejardín, los
distanciamientos, la casa y sus cotas; los cortes A-A y B-B con las rasantes; y un cuadro de rótulos
con el veredicto. Después puede mover la casa con `NBMUEVE` (I, D, F o C y Enter: un metro a la
izquierda, a la derecha, al fondo o hacia la calle), y el motor la verifica en cada paso; o moverla y
girarla con las herramientas de siempre y verificarla con `NBVERIFICA`. Lo que no cumple aparece en
rojo, y la línea de comandos dice por qué.

Lo usa quien nunca ha programado AutoCAD y también quien lo usa a diario: todo pasa por comandos
`NB…` escritos en la línea de comandos. Para presentar, `NBDEMO` recorre la demo escena por escena con
Enter; y la app web puede pedirle a AutoCAD que dibuje lo que se está mirando en ella (ida y vuelta).

## Cómo funciona (en una frase)

AutoCAD para Mac no deja que otro programa lo maneje. Por eso `nextbrick.lsp`, un archivo AutoLISP
que AutoCAD carga, deja cada pedido en la carpeta `~/nextbrick-cad/`. El **puente** (`puente.py`),
un programa que corre en la Terminal, consulta al motor y devuelve el dibujo listo. Cada consulta
tarda menos de un segundo.

```
AutoCAD (nextbrick.lsp) ──pedido──▶ ~/nextbrick-cad/ ──▶ puente.py ──▶ motor NextBrick
        ▲                                                     │
        └──────────── dibujo en capas NB-* ◀──respuesta───────┘

app web (navegador) ──HTTP 127.0.0.1:8765──▶ puente.py ──pendiente──▶ NBRUN / NBESCUCHA en AutoCAD
        ▲                                        │
        └──── «AutoCAD muestra ahora: … CABE» ◀──┘
```

## Puesta en marcha (una vez por sesión)

1. **Inicie el puente.** En la Terminal:

   ```
   cd <carpeta del repo>/cad
   uv run python autocad/puente.py
   ```

   Deje esa ventana abierta. Imprime la ruta exacta de `nextbrick.lsp`, la dirección para la app
   web (`http://127.0.0.1:8765/autocad/estado`) y una línea por cada consulta, por ejemplo:
   `verificar  huella dibujada en el-quisco-01 · general → NO CABE · falla: distancia a los vecinos`.
   Para cerrarlo: Ctrl+C.

2. **Cargue el LISP en AutoCAD.** Escriba `APPLOAD` y Enter, busque
   `<carpeta del repo>/cad/autocad/nextbrick.lsp`, pulse **Cargar** y cierre la ventana.
   - Si AutoCAD muestra un aviso de seguridad, elija cargarlo.
   - Si no aparece ningún aviso y la línea de comandos dice «Carga de archivos cancelada», la
     seguridad de AutoCAD (SECURELOAD) lo bloqueó. Agregue la carpeta `cad/autocad` a las
     ubicaciones de confianza (Preferencias de AutoCAD, Archivos de aplicación, Ubicaciones de
     confianza; es la variable `TRUSTEDPATHS`) y repita el paso.
   - Para no repetir APPLOAD en cada dibujo, agregue `nextbrick.lsp` al «Conjunto de inicio» de
     APPLOAD (opcional; ver «Cargar NextBrick al abrir AutoCAD»).

   Si todo va bien, la línea de comandos dice:
   `NextBrick 1.1 cargado. Escriba NBAYUDA para ver los comandos (puente corriendo).`

3. **Dibuje.** Abra un dibujo nuevo (mejor uno vacío), escriba `NBDIBUJA` y elija de las listas.

## Los comandos

| Comando | Qué hace | Qué se ve |
|---|---|---|
| `NBDIBUJA` | Pide la VIT, el lote y el régimen (General o Art629). El motor ubica la casa y dibuja todo. | Una lista numerada de VIT y otra de lotes: se contesta con el número o el id, y Enter acepta el valor entre `< >`. Luego «consultando el motor» y, en menos de un segundo, el dibujo completo encuadrado. En la línea de comandos queda el veredicto, por ejemplo `NextBrick [general] El Quisco · ZR1 …: CABE`, con una línea por cada cosa que no cumple. |
| `NBMUEVE` (también `MOVEBUILDING` o `NBMOVER`) | Mueve la casa por pasos, con el teclado, y el motor la verifica en cada paso. **Es el centro de la demo.** Pregunta `Mover la vivienda (S sale): [Izquierda/Derecha/Fondo/Calle/Girar/Paso/Mejor/cLic/Salir] <Izquierda>:` y se contesta con una letra y Enter: `I` izquierda, `D` derecha, `F` fondo, `C` calle (un paso, 1 m por omisión); `G` la gira 90° en torno a su centro; `P` cambia el paso (`0,5`, `1`, `2`, `4`; con coma o punto); `M` la mejor posición (como NBMEJOR); `L` un clic donde quiere el centro de la casa; `S` o Esc termina. **Enter solo repite el último movimiento.** Izquierda y derecha van a lo largo del frente del lote (como se ve desde la calle), fondo y calle perpendiculares a él: en un lote girado siguen al lote, no a los ejes X e Y; en uno de esquina, el frente principal. | Después de cada paso, el dibujo al día (en rojo lo que falla) y **una sola línea**: `CABE · a 4,21 m del vecino más cercano (mín. 4 m)` o `NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m; también rasantes · quedó a 4 m a la izquierda de la mejor posición`. No cambia el zoom, salvo que la casa se salga de la vista. Cada paso se deshace con un `U`. |
| `NBVERIFICA` | Lee la casa (capa NB-HUELLA) y el lote (NB-LOTE) tal como están dibujados, se los manda al motor y redibuja. Para cuando movió o giró la casa a mano (MOVE, ROTATE, arrastrando). | Si la casa quedó mal ubicada: achurado rojo (NB-FALLA) donde falla, la cota que no cumple en rojo, el cuadro de rótulos con el nuevo veredicto y una línea corta por falla («Distancia a los vecinos: a 2,21 m; mín. 4 m»). En la línea de comandos, la frase exacta: «queda a 2,21 m del vecino de la izquierda y se exigen 4 m: le faltan 1,79 m». Si en otra posición sí cabe, lo dice y sugiere NBMEJOR. |
| `NBREGIMEN` | Cambia entre la norma general (plan regulador + OGUC) y la densificación predial (OGUC art. 6.2.9), y vuelve a verificar la casa donde está. | `NextBrick: régimen → densificación predial (OGUC art. 6.2.9).` y el nuevo veredicto. |
| `NBLOTE` | Otro lote de la lista, con la misma VIT y el mismo régimen. | La lista de lotes y el dibujo nuevo. |
| `NBVIT` | Otra VIT de la lista, en el mismo lote. | La lista de VIT y el dibujo nuevo. |
| `NBMEJOR` | El motor busca la mejor posición válida y deja la casa allí. | El dibujo con la casa en su lugar y «La casa se movió 4 m hasta la mejor posición…». Si en ese lote no cabe en ninguna posición, la deja donde indica el motor (hoy, centrada sobre la línea de antejardín) y lo dice. |
| `NBDETALLE` | Muestra u oculta el detalle: cada chequeo con su estado, su frase y su fuente (OGUC, plan regulador, ficha de la VIT). | La primera vez: enciende la capa NB-DETALLE (un texto largo a la derecha de la lámina), encuadra lámina y detalle, y escribe el detalle en la línea de comandos (F2 para leerlo entero). La segunda: apaga la capa y vuelve a encuadrar la lámina. No dibuja ni borra nada. |
| `NBRUN` | Ejecuta lo que se pidió desde la app web («Abrir en AutoCAD») o desde un agente (Claude, MCP); ver más abajo. | «pedido pendiente (app web o agente): dibujar», etc. Si no hay: «no hay pedidos pendientes de la app web ni de un agente». |
| `NBESCUCHA` | AutoCAD queda escuchando a la app web: cada «Abrir en AutoCAD» se dibuja solo, sin NBRUN. Esc para salir. | «escuchando la app... (Esc para salir)» y, por cada pedido, el dibujo y el veredicto. Al salir: «dejé de escuchar a la app (N pedido(s) atendidos)». |
| `NBDEMO` | La demo guiada: Enter avanza escena por escena (ver «Demo guiada»). `NBDEMO` y luego `4` parte en la escena 4. | Arriba de la lámina, una franja naranja «DEMO NEXTBRICK · ESCENA N DE 9» con qué mirar; en la línea de comandos, una sola línea que termina en «Enter sigue · S sale». |
| `NBAYUDA` | La ayuda. | La lista de comandos y si el puente está corriendo. |

**Deshacer:** Cmd+Z (o `U`) deshace un comando NextBrick entero de una vez, incluido todo lo que
borró y dibujó. Excepciones: `NBMUEVE` deshace **un paso** por cada U (la casa vuelve a la posición
anterior, con su veredicto); `NBDEMO` y `NBESCUCHA` dibujan varias veces dentro de un mismo comando, y
U los deshace por partes (una escena o un pedido a la vez, y a veces solo un encuadre). Para volver al
dibujo de antes de NBMUEVE o de la demo: `DESHACER` → **Retorno** (en inglés `UNDO` → `Back`): los dos
dejan una marca al empezar.

### Qué hay en el dibujo

Una lámina, como la que entregaría una oficina de arquitectura, y la misma que baja la web (el DXF
del motor):

- **Planta de emplazamiento** a la izquierda: el lote con línea gruesa, el antejardín y la banda de
  distanciamiento con achurados suaves, el área edificable en trazos, la casa con su contorno y un
  tinte, las cotas de los lados del lote y de la casa a cada deslinde (la que no cumple, en rojo),
  el nombre de cada deslinde, la calle con su eje y su ancho, el norte y la escala gráfica.
- **Cortes A-A y B-B** a la derecha de la planta (las marcas A y B de la planta dicen por dónde
  pasan y hacia dónde se mira): el terreno, la casa con su altura, la altura máxima, las rasantes en
  trazos con su ángulo, y en rojo lo que las sobrepasa.
- **Cuadro de rótulos** en la columna derecha: VIT, lote y régimen; el **veredicto** grande y en su
  color (CABE, NO CABE, CABE CON COMPLEMENTOS, CABE, SUJETO A CONFIRMAR, FALTAN DATOS); solo lo que
  falla o queda pendiente, una línea cada uno (qué es, lo medido y lo exigido); «N chequeos cumplen
  · detalle: NBDETALLE»; el otro régimen; la simbología; las notas sobre datos ficticios o supuestos
  (en letra chica, pero siempre a la vista); la escala y los comandos.
- **Detalle** (capa NB-DETALLE, apagada): cada chequeo con su frase y su fuente. Lo muestra
  `NBDETALLE`.

**Escala de lámina.** El dibujo sigue en metros a escala real (1 unidad = 1 m, norte arriba). La
escala (1:250, 1:300, 1:400…, según el tamaño del lote) solo decide el tamaño de letras, trazos,
flechas de cota y achurados, que se miden en milímetros de papel: con la lámina entera en pantalla
se lee igual un lote de 14 m que uno de 100 m.

| Capa | Color (ACI) | Grosor | Qué es |
|---|---|---|---|
| NB-LOTE | 7 (blanco sobre fondo oscuro, negro al imprimir) | 0,50 mm | el lote: una polilínea cerrada |
| NB-ANTEJARDIN | 42 (ocre) | 0,13 mm | la franja de antejardín (no se construye), achurada |
| NB-DISTANCIAMIENTO | 93 (verde) | 0,13 mm | la banda de distanciamiento a los vecinos y el área edificable (trazos) |
| NB-HUELLA | 150 (azul) | 0,35 mm | la casa: polilínea, tinte y rótulo, agrupados (un clic la toma entera) |
| NB-FALLA | 1 (rojo) | 0,25 mm | lo que no cumple, achurado |
| NB-RASANTE | 200 (violeta) | 0,18 mm | los cortes: rasantes, altura máxima y la casa en corte |
| NB-COTA | 8 (gris) | 0,13 mm | las cotas (estilo NB-METROS-<escala>: trazo oblicuo, coma decimal) |
| NB-NOTA | 7 | 0,18 mm | rótulos, calle, norte, escala, títulos, cuadro de rótulos y marco |
| NB-DETALLE | 8, **apagada** | 0,13 mm | el detalle de cada chequeo con su fuente |
| NB-DEMO | 30 (naranja) | 0,25 mm | solo durante `NBDEMO`: la franja de la escena y las miniaturas; se borra al terminar o con Esc |

Los colores se eligieron para leerse sobre el fondo oscuro de AutoCAD y también impresos en blanco.
Los grosores se ven con LWDISPLAY activado (botón «Grosor de línea»): NextBrick lo activa solo si el
dibujo es suyo y, si no, lo sugiere. Los tipos de línea (NB-TRAZOS, NB-EJE) y los estilos de cota se
crean si no existen.

Cada comando NextBrick borra primero todo lo que esté en capas `NB-*` del espacio modelo y vuelve a
dibujar. Lo suyo, en otras capas, no se toca. Si usted cambió el color de una capa NB-*, se respeta.

## Demo guiada (NBDEMO)

Para presentar sin acordarse de nada: escriba `NBDEMO` y Enter, y después **solo Enter**. Cada escena
se dibuja con el motor (nada está escrito a mano: las cifras y los veredictos salen de la evaluación),
encuadra la lámina y pone arriba una franja naranja «DEMO NEXTBRICK · ESCENA N DE 9» con lo que hay que
mirar. La línea de comandos muestra una sola línea, por ejemplo
`[2/9] NO CABE. Mire lo rojo: distancia a los vecinos: a 2,21 m; mín. 4 m. Enter sigue · S sale:`.
Cada línea dice cómo salir; la primera dice además que un número salta a esa escena.

| Tecla | Qué hace |
|---|---|
| Enter | la escena siguiente |
| un número (`4`, Enter) | salta a esa escena; también al empezar: `NBDEMO`, `4` |
| `S` y Enter, o Esc | sale de la demo, en cualquier escena (también en «Hazlo tú»): borra la franja, deja la lámina de la última escena y la encuadra |

| # | Escena | Qué se ve (hoy, con los datos del repo) |
|---|---|---|
| 1 | La casa tipo en el lote de ejemplo de El Quisco (ficticio, en la zona ZR1 real), norma general | CABE · a 6,21 m del vecino más cercano (mín. 4 m) |
| 2 | La misma casa corrida 4 m a la izquierda | NO CABE en rojo · «distancia a los vecinos: a 2,21 m; mín. 4 m» y la rasante |
| 3 | `NBMEJOR` la devuelve | «El motor la movió 4 m»: CABE |
| 4 | **Hazlo tú**: la casa se mueve como en `NBMUEVE`: `I`, `D`, `F` o `C` y Enter (izquierda, derecha, fondo, calle; 1 m), Enter repite, `G` la gira, `P` cambia el paso, `M` la mejor posición, `L` con un clic. El motor la verifica en cada paso y la franja se queda arriba. `A` (Avanzar, o Enter sin haberla movido) sigue con la demo; `S` sale de la demo, como en las otras escenas. El prompt lo dice: `Mover la vivienda (A sigue la demo, S sale): […/Avanzar/Salir] <Avanzar>:` | en cada paso, una línea: «CABE · a 5,21 m…», «CABE · a 4,21 m…», «NO CABE · distancia a los vecinos: a 3,21 m; mín. 4 m · quedó a 3 m a la izquierda de la mejor posición»; al seguir, el veredicto donde quedó |
| 5 | La misma casa en otro lote de ejemplo, La Dehesa (ZHP-3.1, ficticio, angosto), norma general | NO CABE · a 3,21 m; mín. 4 m |
| 6 | El mismo lugar con densificación predial (OGUC art. 6.2.9) | CABE, SUJETO A CONFIRMAR · 3 puntos por confirmar con la DOM |
| 7 | ¿Dónde más cabe? Una hoja con la misma casa en los 12 lotes, en el orden de `comparar`: cada miniatura con el lote, la calle (línea gris doble), la casa en el color de su veredicto, la etiqueta «lote de ejemplo, ficticio» o «sitio mapeado en OpenStreetMap» (y «esquina») y el motivo. Enter abre a tamaño completo la mejor que aún no se vio | 1 cabe, 2 caben con complementos, 1 con datos faltantes, 8 no caben; luego Nueva Imperial (sitio mapeado en OpenStreetMap): CABE CON COMPLEMENTOS · complemento térmico |
| 8 | Un sitio mapeado en OpenStreetMap en Lo Barnechea, con otra VIT (edificio de 5 pisos) | NO CABE · a 1,83 m; mín. 8 m, y la rasante |
| 9 | `NBDETALLE`: cada chequeo con su fuente; la franja lista lo que el motor **no** revisa | los 11 temas de `no_revisado` |

Qué decir, en corto: 1 «el motor ubica la casa y verifica la norma»; 2 «la corro hacia el vecino y el
motor dice exactamente cuánto le falta»; 3 «y encuentra dónde sí cabe»; 4 «háganlo ustedes: I y Enter,
un metro a la izquierda; Enter otra vez, otro metro; al tercero ya no cabe, y dice por qué»; 5–6 «en otro
lote no cabe con la norma general, pero sí con el 6.2.9, con lo que hay que confirmar»; 7 «¿dónde más
cabe? el motor revisa todos los lotes y abre la mejor alternativa»; 8 «un sitio real del mapa»; 9 «cada
regla con su fuente, y lo que no revisamos».

- **Los lotes se nombran por lo que son:** los de ejemplo dicen «lote de ejemplo, ficticio» (están en
  zonas reales, pero el polígono es inventado); los de OpenStreetMap, «sitio mapeado en
  OpenStreetMap». Ninguna franja llama real a un lote ficticio.
- **Las escenas son datos:** la lista `ESCENAS` de `demo.py` (tipo, VIT, lote, régimen, corrimiento y
  los textos con campos como `{veredicto}`, `{motivo}`, `{falla}`). Si un lote o una VIT no existe en
  los datos, la escena se salta con un aviso y la demo sigue.
- **Esquinas:** las escenas que verifican lo dibujado (4, 6 y 9) usan lotes con una sola calle. La 7
  abre un lote de esquina (Nueva Imperial), pero lo dibuja el motor; y `NBVERIFICA` en lotes de
  esquina también calza con el motor (ver «Qué NO hace»).
- **Ensayo sin AutoCAD abierto:** `uv run pytest autocad/tests/test_accore_guiado.py` corre la demo
  entera en AutoCAD sin ventana (unos 10 s).

## Demo de 90 segundos (a mano)

La misma historia con los comandos sueltos (`NBDEMO` la hace sola).

**Antes de subir:**
- el puente corriendo en la Terminal;
- AutoCAD con un dibujo nuevo, `nextbrick.lsp` cargado y la línea de comandos visible;
- una prueba de `NBDIBUJA`, para que todo esté «caliente».

| Tiempo | Acción | Qué decir |
|---|---|---|
| 0:00 | `NBDIBUJA` → `baumax-pequeno-condominio-3p` → `el-quisco-01` → Enter (General). Se puede escribir el número de la lista en vez del id (hoy, 2 y 1). | «Elegimos una vivienda industrializada aprobada y el lote de ejemplo de El Quisco (ficticio, en la zona ZR1 real). El motor la ubica y dibuja el lote, el antejardín, los distanciamientos y los cortes: CABE.» |
| 0:20 | `NBMUEVE`, luego `I` y Enter, y tres Enter más (cada Enter repite: un metro más a la izquierda). | «Ahora hago lo que haría un arquitecto: corro la casa hacia el vecino, de a un metro. El motor la verifica en cada paso: CABE a 5,21 m, a 4,21 m… y al tercer metro, NO CABE.» |
| 0:35 | Se mira la línea del cuarto paso: `NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m; también rasantes · quedó a 4 m a la izquierda de la mejor posición`. | «En rojo, el distanciamiento y la rasante: le faltan 1,79 m al vecino de la izquierda, con el artículo de la OGUC que lo exige (NBDETALLE).» |
| 0:50 | `M` y Enter (sigue en NBMUEVE), y `S` para terminar. | «Y le pedimos la mejor posición válida: la devuelve a su lugar. CABE.» |
| 1:00 | `NBLOTE` → `lo-barnechea-02` (La Dehesa, lote angosto de 14 × 50 m; hoy es el 6). | «Otro lote, en Lo Barnechea: angosto. Con la norma general NO CABE por los distanciamientos.» |
| 1:15 | `NBREGIMEN` | «La misma casa, en el mismo lugar, con densificación predial (art. 6.2.9): CABE, sujeto a confirmar, y el cuadro de rótulos dice qué se confirma con la Dirección de Obras.» |
| 1:25 | `NBDETALLE` (y otra vez para ocultarlo) | «Y cada chequeo con su fuente: el artículo de la OGUC, el plan regulador, la ficha de la VIT.» |
| 1:35 | Fin. | |

Cmd+Z deshace cualquiera de estos pasos si algo sale distinto (en NBMUEVE, un paso a la vez). Sin
NBMUEVE, la versión de siempre: mover la casa con MOVE (`-4,0`) y luego `NBVERIFICA`, y `NBMEJOR`.

## La app web y AutoCAD (ida y vuelta)

El puente abre un pequeño servidor solo para este Mac (`127.0.0.1`, puerto 8765). Con él, la app web
(o la galería de `uv run nextbrick-cad demo`) puede:
- **pedir un dibujo**: el botón «Abrir en AutoCAD» de la casilla abierta deja el pedido, y AutoCAD lo
  dibuja con `NBRUN` (o solo, si está en `NBESCUCHA`);
- **mover la casa dibujada** y verificarla ahí (`POST /autocad/mover`, igual que un paso de `NBMUEVE`);
- **ver lo que AutoCAD muestra ahora**: después de `NBDIBUJA`, `NBVERIFICA`, `NBMUEVE`, `NBMEJOR`,
  `NBREGIMEN` o `NBDEMO`, la app lee «AutoCAD muestra ahora: Pequeño Condominio 3 pisos en El Quisco …, norma general:
  NO CABE». Una casa movida a mano se refleja cuando se verifica (`NBVERIFICA`, o el pedido
  `POST /autocad/verificar` de la app).

**Ida y vuelta, paso a paso:**
1. Terminal: `cd cad && uv run python autocad/puente.py` (dice «app web: http://127.0.0.1:8765/…»).
2. AutoCAD: `APPLOAD` → `nextbrick.lsp`; luego `NBESCUCHA` (o deje `NBRUN` para cada pedido).
3. App web o galería: abra una casilla y pulse **Abrir en AutoCAD**. La pastilla pasa de «puente
   listo» a «esperando NBRUN» (o «enviado a AutoCAD») y a «dibujado: CABE».
4. En AutoCAD, Esc sale de `NBESCUCHA`; mueva la casa con `NBMUEVE` (o a mano y `NBVERIFICA`), y la app lo ve
   en unos segundos.

**Con un enlace** (sin botón ni NBRUN): `http://127.0.0.1:8765/autocad/abrir?vit=…&lote=…` abre la
lámina en AutoCAD, esté como esté (ver «El enlace "Abrir en AutoCAD"» más abajo).

Tres maneras de que AutoCAD tome el pedido:

| Modo | Cómo | Límites |
|---|---|---|
| Manual (por omisión) | se escribe `NBRUN` en AutoCAD | un paso más por pedido |
| `NBESCUCHA` (**recomendado para la demo**) | AutoCAD revisa la carpeta 4 veces por segundo hasta Esc y dibuja cada pedido solo | mientras escucha, la línea de comandos está ocupada: para usar otros comandos, Esc y después `NBESCUCHA` otra vez. Usa el comando DELAY de AutoCAD (si no responde, NBESCUCHA no parte y lo dice). Probado en AutoCAD sin ventana; en la ventana falta ver que Esc y el refresco respondan bien |
| Teclas (opcional) | `uv run python autocad/puente.py --teclas` (o `NEXTBRICK_AUTOCAD_TECLAS=1`): el puente trae AutoCAD al frente y escribe `NBRUN` | necesita permiso de Accesibilidad para la Terminal; pulsa Esc dos veces antes (cancela lo que estuviera a medias, también NBDEMO); no se probó en vivo |

### Contrato HTTP (estable)

Base `http://127.0.0.1:8765` (`--puerto N` lo cambia; `--sin-http` lo apaga). Todo es JSON.

| Pedido | Respuesta |
|---|---|
| `GET /autocad/estado` | `{ok, puente: true, autocad_cargado, ultimo: {vit, lote, regimen, veredicto, veredicto_txt, hora, …} \| null, modo: "manual" \| "teclas", escuchando, pendiente}` |
| `POST /autocad/dibujar` con `{vit, lote, regimen?, posicion?}` | `{ok, pendiente_id, modo, instruccion}`; en modo manual `instruccion` es «Escribe NBRUN en AutoCAD» |
| `POST /autocad/verificar` (sin cuerpo o `{}`) | igual que dibujar: verifica la casa tal como está dibujada |
| `POST /autocad/mover` con `{direccion, metros?}`, `{dx_m, dy_m}` o `{mejor: true}` | igual que dibujar: mueve la casa dibujada y la verifica donde queda, como un paso de `NBMUEVE` |
| `GET /autocad/abrir?vit=…&lote=…&regimen=…[&posicion=x,y,giro][&volver=URL]` | un enlace: la lámina en AutoCAD según su estado (ver «El enlace»). Con `Accept: text/html` (un clic en el navegador), una página; con `Accept: application/json` o `&formato=json`, JSON como el de abajo |
| `POST /autocad/abrir` con `{vit, lote, regimen?, posicion?}` | `{ok, pendiente_id, modo, instruccion, estado_autocad: "escuchando" \| "cargado" \| "cerrado", accion: "pendiente" \| "teclas" \| "abierto" \| "error_al_abrir", archivo, vit, lote, regimen, vit_nombre, lote_nombre, veredicto, veredicto_txt, repetido?, nota?}` |
| `GET /autocad/pendiente/{id}` | `{ok, id, accion, estado: "pendiente" \| "dibujado" \| "error", resultado: {vit, lote, regimen, veredicto, veredicto_txt, no_cumple, hora, linea?} \| null, error}` |

- `regimen`: `general` (por omisión) o `art_6_2_9`. `posicion`: `{x, y, rotacion_grados}` en metros y
  grados, en las coordenadas del lote; sin ella, el motor ubica la casa.
- `mover`, una sola de tres formas: `{direccion: "izquierda" | "derecha" | "fondo" | "calle", metros}`
  (por omisión 1 m; las direcciones siguen el frente del lote, como en `NBMUEVE`); `{dx_m, dy_m}` (en
  metros, en los ejes X e Y del dibujo); o `{mejor: true}` (la mejor posición). Hasta 500 m. Si AutoCAD
  no tiene una casa de NextBrick dibujada, el pedido termina en `error` («Primero dibuje con
  NBDIBUJA…»). Su `resultado` trae además `linea`, la misma línea que imprime NBMUEVE.
- `ultimo` trae además `accion`, `no_cumple`, `dibujado`, `vit_nombre` y `lote_nombre`; `estado` trae
  además `actividad_autocad_hace_s`. `autocad_cargado` dice que `nextbrick.lsp` se cargó alguna vez con
  esta carpeta (o que AutoCAD está escuchando), no que AutoCAD siga abierto.
- Hay un solo pedido pendiente: uno nuevo reemplaza al anterior, que queda en `error` («Lo reemplazó
  un pedido más nuevo…»). Tras reiniciar el puente, los ids viejos dan 404.
- Errores: `{ok: false, error}` con 400 (id fuera del catálogo, campo desconocido, posición inválida, no
  es JSON), 403 (origen u Host no permitido), 404, 405 o 413 (más de 4 KB). Un pedido rechazado no deja
  nada en la carpeta.

- `abrir`: `posicion` va como `x,y,giro` (tres números con punto decimal). `licitacion` y `preset` se
  aceptan pero el puente todavía no los usa (lo dice en `nota`). El mismo enlace dos veces en 3 s cuenta
  una vez (`repetido: true`, el mismo `pendiente_id`). `volver` solo se muestra si es http(s) de un origen
  permitido (abajo). Un `<img>` o `<script>` que apunte al enlace se rechaza (403, por `Sec-Fetch-Dest`).

**Navegadores (CORS):** se aceptan `https://nextbrick-tawny.vercel.app`, `http://localhost:*`,
`http://127.0.0.1:*` y `null` (una página abierta como archivo, como la galería). Responde el preflight
`OPTIONS` y, si el navegador lo pide, `Access-Control-Allow-Private-Network: true`.
- **Chrome:** la página publicada (https) puede llamar a `http://127.0.0.1` (Chrome lo considera
  seguro). Las versiones recientes piden permiso para el «acceso a la red local» la primera vez:
  acéptelo. Probado: la galería abierta como archivo en Chromium, con AutoCAD sin ventana, de punta a
  punta («dibujado: NO CABE»).
- **Safari:** puede bloquear una página https que llama a `http://127.0.0.1` (contenido mixto). No se
  probó. Si pasa, use Chrome, o la galería local (`uv run nextbrick-cad demo`), o la app en
  `http://localhost`.
- **Firefox:** trata `127.0.0.1` como seguro; no se probó.

**Seguridad:** solo escucha en 127.0.0.1 (no se ve desde la red); rechaza un Host que no sea
`127.0.0.1` o `localhost` (contra el «DNS rebinding»); valida cada id contra el catálogo; no recibe
rutas ni código, y lo único que hace es dejar un pedido que AutoCAD ejecuta cuando alguien escribe
`NBRUN` (o está en `NBESCUCHA`). Aceptar el origen `null` permite que cualquier archivo HTML local o
iframe aislado pida un dibujo: es el precio de que funcione la galería abierta como archivo. Con
`--teclas`, eso incluye traer AutoCAD al frente y escribir NBRUN: por eso viene apagado.

### El enlace «Abrir en AutoCAD»

Una dirección que se puede poner en cualquier parte del Mac del presentador: una página, una lámina de
Keynote o PowerPoint, un correo. Por ejemplo:

```
http://127.0.0.1:8765/autocad/abrir?vit=baumax-pequeno-condominio-3p&lote=el-quisco-01&regimen=general
```

Al hacer clic, el navegador muestra «Enviado a AutoCAD: Pequeño Condominio 3 pisos en El Quisco … · CABE»,
en qué quedó AutoCAD y qué hacer si no pasa nada; cuando AutoCAD lo dibuja, cambia a «Ya está dibujado».
Lo que hace depende de AutoCAD (el puente tiene que estar corriendo):

| AutoCAD | Qué hace el enlace | Sin «Cargar al inicio» | Con «Cargar al inicio» |
|---|---|---|---|
| en `NBESCUCHA` | deja el pedido, como «Abrir en AutoCAD» | se dibuja solo | igual |
| abierto, con `nextbrick.lsp` cargado | deja el pedido | hay que escribir `NBRUN` (con `--teclas`, lo escribe el puente) | igual |
| cerrado, o abierto sin `nextbrick.lsp` | arma la lámina en un DXF (`~/nextbrick-cad/abrir/`) y se lo pasa a AutoCAD (`open -a`) | AutoCAD se abre con la lámina dibujada (es la de la web: se ve, se imprime, se mide). Con `APPLOAD` → `nextbrick.lsp` queda viva: `NBMUEVE`, `NBVERIFICA` y `NBMEJOR` funcionan sin redibujar, porque el DXF trae la VIT, el lote, el régimen y la marca de la casa | además, `nextbrick.lsp` atiende solo el pedido del enlace en ese dibujo: queda viva sin escribir nada y la página dice «Ya está dibujado». Para seguir atendiendo la app: `NBESCUCHA` |

- AutoCAD se busca en `/Applications/Autodesk` (la versión más nueva); otra app: `puente.py
  --autocad-app "/ruta/AutoCAD 2027.app"` o `NEXTBRICK_AUTOCAD_APP`. «Abierto» se sabe con `ps`; «con
  nextbrick.lsp» quiere decir que se cargó después de abrir AutoCAD (lo anota `lisp.txt`).
- El pedido que deja el enlace con AutoCAD cerrado lleva una nota (`abrir.txt`): `nextbrick.lsp` lo
  atiende solo si se carga en **ese** dibujo y antes de 3 minutos. En otro dibujo, o más tarde, queda para
  `NBRUN`. Para apagarlo: `(setq nb:*no-atender-al-cargar* T)` antes de cargar.
- **AutoCAD no puede quedar escuchando solo:** en AutoCAD para Mac no hay reactores ni ActiveX (probado
  en AcCoreConsole: `vl-load-com` falla y `vlr-*`, `vla-*` no existen), y un bucle al cargar congelaría la
  línea de comandos. Por eso `nextbrick.lsp` solo atiende el pedido que ya está y dice «escriba
  NBESCUCHA».
- **Seguridad:** el enlace hace algo con un GET, así que solo responde en 127.0.0.1, solo acepta ids del
  catálogo (nunca rutas de archivo), no se dispara como imagen o script, y el mismo enlace dos veces en 3 s
  cuenta una. Aun así, **cualquier página abierta en este Mac puede usarlo**: lo peor que logra es abrir
  AutoCAD y dibujar un par VIT × lote del catálogo.
- En la galería y en el recorrido, el botón «Abrir en AutoCAD» usa el pedido de siempre si AutoCAD está en
  `NBESCUCHA`, y si no, `abrir`. Debajo del botón, «o copie este enlace» trae la dirección.

### Cargar NextBrick al abrir AutoCAD

Es un ajuste de su AutoCAD (NextBrick no lo cambia por usted). Se hace una vez:

1. En AutoCAD, escriba `APPLOAD` y Enter.
2. En la ventana «Cargar/descargar aplicaciones», busque el **Conjunto de inicio** (en inglés, *Startup
   Suite*; en Mac puede aparecer como un botón «Contenido…» o «Conjunto de inicio»).
3. Agregue `<carpeta del repo>/cad/autocad/nextbrick.lsp` (botón «Agregar…» o «+») y cierre.
4. Si la carpeta no es de confianza, AutoCAD preguntará al abrir cada dibujo (o dirá «Carga de archivos
   cancelada»): agregue `cad/autocad` a las ubicaciones de confianza (paso 2 de «Puesta en marcha»).
5. Pruebe: cierre AutoCAD, ábralo con un dibujo nuevo; la línea de comandos debe decir
   `NextBrick 1.1 cargado…`.

Otra forma, para quien ya usa archivos de inicio: un `acaddoc.lsp` en una carpeta de la ruta de soporte
con la línea `(load "<carpeta del repo>/cad/autocad/nextbrick.lsp")`.

### Cliente de referencia

El mismo código que usa la galería (`CLIENTE_AUTOCAD_JS` en `src/nextbrick_cad/galeria.py`). Se pega
en cualquier página; `NBAutoCAD.montar(elemento, () => ({vit, lote, regimen}))` pone el botón, la
pastilla de estado y la línea «AutoCAD muestra ahora: …». Si el puente está apagado, solo dice «puente
apagado» y el botón queda desactivado.

```js
/* NextBrick · cliente del puente local de AutoCAD (cad/autocad/puente.py, http://127.0.0.1:8765).
   Autocontenido: se pega tal cual en cualquier página. Otra dirección: window.NB_AUTOCAD_URL = '...'.
   NBAutoCAD.montar(elemento, () => ({vit, lote, regimen})) pone el botón «Abrir en AutoCAD», el estado
   del puente y la línea «AutoCAD muestra ahora: …». Si el puente está apagado, solo dice «puente apagado».
   Mientras AutoCAD trabaja, muestra cada paso (paso_txt: «Abriendo AutoCAD… → Cargando NextBrick… →
   Dibujando… → Ya está dibujado · AutoCAD quedó escuchando», con puente.py --un-clic). */
(function(g){
'use strict';
var VER = {cabe:'CABE', cabe_con_complementos:'CABE CON COMPLEMENTOS', cabe_sujeto_a_confirmacion:'CABE, SUJETO A CONFIRMAR',
           no_cabe:'NO CABE', faltan_datos:'FALTAN DATOS'};
var REG = {general:'norma general', art_6_2_9:'densificación predial (art. 6.2.9)'};
function base(){ return String(g.NB_AUTOCAD_URL || 'http://127.0.0.1:8765').replace(/\/+$/, ''); }
function pedir(metodo, ruta, cuerpo){
  var ctl = typeof AbortController === 'function' ? new AbortController() : null;
  var t = ctl ? setTimeout(function(){ ctl.abort(); }, 3000) : null;
  var op = {method: metodo, signal: ctl ? ctl.signal : undefined};
  if(cuerpo !== undefined){ op.headers = {'Content-Type': 'application/json'}; op.body = JSON.stringify(cuerpo); }
  return fetch(base() + ruta, op).then(function(r){
    return r.json().then(function(j){ if(!r.ok || !j.ok) throw new Error(j.error || ('HTTP ' + r.status)); return j; });
  }).finally(function(){ if(t) clearTimeout(t); });
}
var A = {
  estado: function(){ return pedir('GET', '/autocad/estado'); },
  dibujar: function(vit, lote, regimen, posicion){
    var c = {vit: vit, lote: lote};
    if(regimen) c.regimen = regimen;
    if(posicion) c.posicion = posicion;
    return pedir('POST', '/autocad/dibujar', c);
  },
  verificar: function(){ return pedir('POST', '/autocad/verificar', {}); },
  mover: function(m){ return pedir('POST', '/autocad/mover', m); },
  /* abrir: como dibujar, pero si AutoCAD no está escuchando lo abre con la lámina (ver «El enlace»). */
  abrir: function(vit, lote, regimen, posicion){
    var c = {vit: vit, lote: lote};
    if(regimen) c.regimen = regimen;
    if(posicion) c.posicion = posicion;
    return pedir('POST', '/autocad/abrir', c);
  },
  /* enlace: lo mismo como dirección, para un <a href>, una presentación o un correo (GET /autocad/abrir). */
  enlace: function(vit, lote, regimen){
    var u = base() + '/autocad/abrir?vit=' + encodeURIComponent(vit) + '&lote=' + encodeURIComponent(lote);
    if(regimen) u += '&regimen=' + encodeURIComponent(regimen);
    if(/^https?:/.test(String(g.location && g.location.href))) u += '&volver=' + encodeURIComponent(g.location.href);
    return u;
  },
  pendiente: function(id){ return pedir('GET', '/autocad/pendiente/' + encodeURIComponent(id)); },
  /* esperar: hasta que AutoCAD lo dibuje (o falle); alPaso(p) recibe cada vuelta, con p.paso y p.paso_txt. Si ya
     está dibujado pero el puente todavía deja AutoCAD escuchando (paso «escuchando»), sigue un poco más. */
  esperar: function(id, max, alPaso){
    var t0 = Date.now();
    return new Promise(function(ok, mal){
      (function vuelta(){
        A.pendiente(id).then(function(p){
          if(alPaso) alPaso(p);
          if(p.estado !== 'pendiente' && p.paso !== 'escuchando') ok(p);
          else if(Date.now() - t0 > (max || 300000)) mal(new Error(p.paso_txt || 'AutoCAD todavía no lo toma'));
          else setTimeout(vuelta, 800);
        }, mal);
      })();
    });
  },
  veredicto: function(v){ return VER[v] || v || ''; },
  texto: function(u){
    return (u.vit_nombre || u.vit) + ' en ' + (u.lote_nombre || u.lote) + ', ' + (REG[u.regimen] || u.regimen) +
           ': ' + A.veredicto(u.veredicto);
  },
  montar: function(el, obtener){
    if(!el) return null;
    el.innerHTML = '<button type="button" class="boton nb-acad-abrir" disabled>Abrir en AutoCAD</button> ' +
      '<span class="nb-acad-pill" data-estado="apagado" title="Inicie el puente: cd cad &amp;&amp; uv run python autocad/puente.py">puente apagado</span>' +
      '<span class="nb-acad-ahora" aria-live="polite"></span>' +
      '<a class="nb-acad-enlace" hidden target="_blank" rel="noopener">o copie este enlace</a>';
    var boton = el.querySelector('.nb-acad-abrir'), pill = el.querySelector('.nb-acad-pill');
    var ahora = el.querySelector('.nb-acad-ahora'), enlace = el.querySelector('.nb-acad-enlace');
    var esperando = null, escuchando = false;
    function pill_(estado, txt){ pill.setAttribute('data-estado', estado); pill.textContent = txt; }
    function poner_enlace(){
      var q = obtener && obtener();
      enlace.hidden = !q;
      if(q) enlace.href = A.enlace(q.vit, q.lote, q.regimen);
    }
    function refrescar(){
      if(document.hidden || el.offsetParent === null) return;
      A.estado().then(function(s){
        boton.disabled = false; escuchando = !!s.escuchando; poner_enlace();
        if(!esperando) pill_(s.ultimo ? 'dibujado' : 'listo', s.ultimo ? 'dibujado: ' + A.veredicto(s.ultimo.veredicto) : 'puente listo');
        pill.title = s.que_hacer || '';
        ahora.textContent = (s.desactualizado ? s.que_hacer + ' ' : '') + (s.ultimo ? 'AutoCAD muestra ahora: ' + A.texto(s.ultimo) :
          (s.autocad_cargado ? 'AutoCAD todavía no muestra nada de NextBrick.' :
           (s.que_hacer || 'Falta cargar nextbrick.lsp en AutoCAD (APPLOAD).')));
      }, function(){
        boton.disabled = true; esperando = null; pill_('apagado', 'puente apagado'); ahora.textContent = '';
        enlace.hidden = true;
      });
    }
    boton.addEventListener('click', function(){
      var q = obtener && obtener();
      if(!q) return;
      boton.disabled = true;
      /* AutoCAD escuchando: el pedido de siempre; si no, abrir (que abre AutoCAD con la lámina si hace falta) */
      (escuchando ? A.dibujar : A.abrir)(q.vit, q.lote, q.regimen, q.posicion).then(function(r){
        var abierto = r.accion === 'abierto', solo = !!r.un_clic;  /* abrió la lámina / el puente carga NextBrick */
        esperando = r.pendiente_id;
        pill_('esperando', solo ? 'enviado a AutoCAD' : abierto ? 'abriendo AutoCAD' :
              (/NBESCUCHA|Enviado/.test(r.instruccion) ? 'enviado a AutoCAD' :
               (r.estado_autocad === 'cargado' ? 'esperando NBRUN' : 'falta NextBrick')));
        ahora.textContent = String(r.paso_txt || r.instruccion).replace(/\.?$/, '.');
        boton.disabled = false;
        return A.esperar(r.pendiente_id, abierto && !solo ? 90000 : 300000, function(p){
          if(esperando !== r.pendiente_id || !p.paso_txt) return;
          if(p.paso === 'error') pill_('error', 'no se pudo');
          ahora.textContent = p.paso_txt;
        }).then(function(p){
          if(esperando !== r.pendiente_id) return;
          esperando = null;
          if(p.estado === 'dibujado'){
            pill_('dibujado', 'dibujado: ' + A.veredicto((p.resultado || {}).veredicto));
            if(p.paso_txt) ahora.textContent = p.paso_txt + '.';
          }
          else { pill_('error', 'no se dibujó'); ahora.textContent = p.error || ''; }
          setTimeout(refrescar, 4000);
        }, function(e){
          if(esperando !== r.pendiente_id) return;
          esperando = null;
          if(!abierto || solo){ pill_('error', 'no se pudo'); ahora.textContent = e.message; return; }
          pill_('dibujado', 'abierto en AutoCAD');
          ahora.textContent = 'AutoCAD abrió la lámina (' + A.veredicto(r.veredicto) + '). Para moverla y verificarla ahí, ' +
            'cargue nextbrick.lsp (APPLOAD), escriba NBESCUCHA y use NBMUEVE.';
        });
      }).catch(function(e){ boton.disabled = false; esperando = null; pill_('error', 'error'); ahora.textContent = e.message; });
    });
    refrescar();
    setInterval(refrescar, 4000);
    return {refrescar: refrescar};
  }
};
g.NBAutoCAD = A;
})(window);
```

## El agente (MCP)

`mcp_autocad.py` le da a Claude estas herramientas:
- `autocad_dibujar(vit, lote, regimen)`
- `autocad_verificar()`
- `autocad_leer_huella()`
- `autocad_estado()`

```
claude mcp add nextbrick-autocad -- uv run --directory <carpeta del repo>/cad python autocad/mcp_autocad.py
```

- **Modo manual** (por omisión): el agente deja el pedido y le pide escribir `NBRUN` en AutoCAD.
  Después, `autocad_estado` trae el resultado: veredicto, frases y coordenadas de la huella. Si el
  puente no está corriendo, el propio servidor MCP atiende los pedidos.
- **Modo teclas** (opcional): con la variable `NEXTBRICK_AUTOCAD_TECLAS=1`, el servidor trae
  AutoCAD al frente y escribe `NBRUN` por usted (el código está en `teclas.py`, el mismo que usa
  `puente.py --teclas`). Necesita dos cosas:
  - que macOS dé permiso de Accesibilidad a la app que corre el servidor (Ajustes del Sistema →
    Privacidad y seguridad → Accesibilidad);
  - aceptar que antes de escribir pulsa Esc dos veces, lo que cancela el comando que estuviera a
    medias.

  No se probó en vivo (ver abajo).

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| «el motor no respondió en 15 s. ¿Está corriendo el puente?» | Inicie el puente (paso 1) y repita el comando. Si estaba corriendo, mire su ventana: ahí aparece cualquier error del motor. |
| «Comando desconocido "NBDIBUJA"» | El LISP no está cargado en **este** dibujo: APPLOAD (paso 2). Cada dibujo nuevo lo necesita, salvo que esté en el Conjunto de inicio. |
| «Carga de archivos cancelada» al cargar | La seguridad de AutoCAD lo bloqueó: ubicaciones de confianza (paso 2). |
| «no encuentro la vivienda» | No hay polilínea en NB-HUELLA (se borró o se cambió de capa): `NBMEJOR` la vuelve a poner, o `NBDIBUJA`. |
| «hay 2 polilíneas cerradas en NB-HUELLA» | Se copió la casa: borre la copia y repita. |
| «la polilínea de NB-HUELLA está abierta» | Ciérrela: PEDIT → Cerrar, o en Propiedades, Cerrada = Sí. |
| «líneas o polilíneas antiguas» | La casa quedó en líneas sueltas (por ejemplo, se descompuso): únalas con JUNTAR (JOIN), ciérrela y repita. |
| «ojo, este dibujo declara INSUNITS = …» | NextBrick dibuja en metros. Si su dibujo está en milímetros, use un dibujo nuevo (o uno en metros) para NextBrick. En un dibujo vacío, NextBrick pone INSUNITS = 6 (metros). |
| La línea de comandos no muestra los puntos de «consultando el motor» mientras espera | En Mac la línea de comandos a veces no se refresca durante la espera; el resultado aparece al terminar (menos de un segundo con el puente corriendo). |
| Al hacer clic en la casa solo se selecciona una parte | La selección de grupos está desactivada (variable PICKSTYLE = 0). Da igual: NBVERIFICA lee solo la polilínea azul y redibuja el resto. |
| Está en una presentación (layout) | NextBrick pasa solo al espacio modelo. |
| La app dice «puente apagado» | El puente no corre, o corre con `--sin-http` o en otro puerto (`window.NB_AUTOCAD_URL`). Si al iniciarlo dice «no pude abrir el puerto 8765», ya hay otro puente: ciérrelo o use `--puerto`. |
| La app dice «esperando NBRUN» y no avanza | Escriba `NBRUN` en AutoCAD, o deje AutoCAD en `NBESCUCHA`. |
| «NBESCUCHA necesita el comando DELAY» | Use `NBRUN` por cada pedido. |
| Quedó la franja naranja de NBDEMO | `NBDEMO` y `S`: la borra. O cualquier `NBDIBUJA`. |
| El enlace dice «Abriendo AutoCAD…» y AutoCAD no aparece | Mire la Terminal del puente (dice qué app abrió). Abra a mano el archivo que muestra la página (`~/nextbrick-cad/abrir/…dxf`), o indique la app con `--autocad-app`. |
| AutoCAD abrió la lámina, pero NBMUEVE dice «Comando desconocido» | Falta cargar `nextbrick.lsp` en ese dibujo: `APPLOAD` (o déjelo en «Cargar al inicio»). Después NBMUEVE funciona sobre esa misma lámina. |
| La página del enlace se queda en «Abriendo AutoCAD…» | Normal sin «Cargar al inicio»: la lámina está en AutoCAD, pero nadie le avisa al puente. Con NextBrick cargado, `NBRUN` la deja viva y la página pasa a «Ya está dibujado». |
| NBMUEVE: «Primero dibuje con NBDIBUJA» | El dibujo no tiene una lámina de NextBrick (o se abrió uno nuevo): `NBDIBUJA` y después `NBMUEVE`. |
| NBMUEVE: «el puente no da señales» | El puente no corre: iniciarlo (paso 1) y repetir `NBMUEVE`. Si se apaga a mitad, el paso espera unos segundos, lo dice y NBMUEVE termina; la casa queda donde estaba. |
| NBMUEVE: «no encuentro la vivienda» o «hay 2 polilíneas…» | La casa se borró o se copió: `M` (Mejor) dentro de NBMUEVE la vuelve a poner, y desde ahí se puede mover. |
| NBMUEVE: «… fuera del lote; «Mejor» la devuelve» | La casa salió del lote (por ejemplo, con un paso largo). El motor igual la verifica; `M` la devuelve a la mejor posición, o `U` vuelve un paso. |
| NBMUEVE: U deshizo más de lo esperado | Cada paso es un U; si escribió `U` después de terminar, el primero deshace el último paso. Para volver a antes de NBMUEVE: `DESHACER` → Retorno. |

## Qué NO hace

- **Arcos:** si la casa tiene arcos, se verifica con sus cuerdas y se avisa.
- **Solo polilíneas (LWPOLYLINE):** la casa y el lote deben serlo. Las POLYLINE antiguas y las
  líneas sueltas se rechazan con un mensaje.
- **Una casa por dibujo:** una sola polilínea cerrada en NB-HUELLA.
- **Una VIT no se rediseña:** si cambia la forma de la casa (por ejemplo, con un vértice más), se
  verifica tal como está dibujada y se avisa que ya no es la planta aprobada.
- **Fachadas con ventanas:** el motor sabe qué fachada tiene ventanas gracias a una marca invisible
  (XDATA) en la polilínea de la casa. Mover, girar o reflejar la conserva. Una casa redibujada a
  mano no la tiene: el motor la reconoce por su forma y, si es simétrica (un rectángulo), supone
  ventanas donde alguna orientación las tenga, y lo avisa.
- **El lote:** se puede editar NB-LOTE, pero el lado de la calle sigue siendo el mismo número de
  arista. Conserve el orden de los vértices.
- **Sitios de esquina:** `NBVERIFICA` conserva todas las calles del lote del catálogo (se probó con
  los tres lotes de esquina contra el motor, también en AutoCAD sin ventana), porque cada calle se
  identifica por su número de arista. Si el lote dibujado queda con otra cantidad de vértices, las
  calles pueden no calzar: NextBrick lo avisa y `NBLOTE` lo redibuja.
- **En 2D y en el espacio modelo:** se ignora la cota Z. Los SCP girados se convierten a
  coordenadas universales.
- **Solo local:** el intercambio es por archivos en `~/nextbrick-cad/` del mismo Mac y por el
  servidor de 127.0.0.1 (ver «La app web y AutoCAD»). Quien pueda escribir en esa carpeta puede
  pedirle a AutoCAD que dibuje. Aun así, la respuesta solo puede llamar a las funciones de dibujo
  `nb:` de una lista blanca y con datos (nunca código), y solo toca las capas NB-*.
- **Sin ActiveX:** AutoCAD para Mac no lo tiene, y por eso todo va con entmake.

## Pruebas

```
cd <carpeta del repo>/cad
uv run pytest autocad/tests
```

Son dos grupos:
- `test_entmake.py`, `test_puente.py`, `test_mcp.py`, `test_demo.py` (cada escena de NBDEMO contra el
  motor; ningún lote ficticio llamado real), `test_http.py` (contrato, CORS, validación, 127.0.0.1,
  modo teclas con osascript simulado) y `test_mover.py` (las direcciones de NBMUEVE salen del frente
  del lote, también girado o de esquina; cada paso da lo mismo que el motor en esa posición; la línea;
  `POST /autocad/mover`) corren sin AutoCAD, en unos segundos.
- `test_accoreconsole.py` corre AutoCAD de verdad sin ventana (AcCoreConsole), unos 25 s, y se
  salta si AutoCAD 2027 no está instalado. Hace esto:
  - carga el LISP con el puente corriendo y ejecuta los comandos como un usuario;
  - guarda el dibujo después de cada paso y lo compara con el motor: capas, colores, cantidad de
    entidades, lote, casa, cotas y veredicto;
  - mueve la casa 4 m, ejecuta NBVERIFICA y exige el mismo veredicto que el motor calcula para esa
    posición; lo mismo con la casa girada 180°;
  - exige que lleguen los estilos de cota (trazo oblicuo, coma decimal), los tipos de línea y la capa
    NB-DETALLE apagada, y que el detalle guardado en el dibujo sea el del motor;
  - prueba U, NBMEJOR, NBREGIMEN, NBLOTE, NBVIT, NBDETALLE (enciende y apaga) y NBRUN;
  - prueba los errores del usuario: casa copiada, abierta, con otro número de vértices, en líneas o
    borrada, y el puente apagado.
- `test_accore_guiado.py`, también en AutoCAD sin ventana (unos 20 s):
  - recorre NBDEMO entera con Enter (y en «Hazlo tú» mueve la casa 3 m con `I` y dos Enter: cada paso
    se compara con el motor y la franja sigue arriba), guarda cada escena y la
    compara con el motor: veredicto, casa, franja sobre la lámina sin pisarla, 12 miniaturas en el
    orden de `comparar`; al terminar no queda nada en NB-DEMO; `NBDEMO` `5` `S` salta y sale;
    `DESHACER Retorno` vuelve a antes de la demo;
  - deja AutoCAD en NBESCUCHA y, por HTTP como la app, pide dos dibujos y una verificación: los tres
    se dibujan solos (menos de un segundo cada uno) y `/autocad/estado` dice lo que AutoCAD muestra;
  - verifica en AutoCAD una casa movida en un lote de esquina (dos calles).
- `test_abrir.py` (sin AutoCAD; el «abrir AutoCAD» es un grabador): los tres estados, la validación y sus
  400, HTML o JSON, la repetición en 3 s, `volver`, `Sec-Fetch-Dest`, y que el DXF es la lámina del motor
  con el estado de NextBrick.
- `test_accore_abrir.py`, en AutoCAD sin ventana (unos 20 s): AcCoreConsole abre el DXF del enlace y
  carga `nextbrick.lsp` (AcCoreConsole no hace la carga de inicio, así que la carga el guion): el pedido
  se atiende solo, la lámina queda como la de NBDIBUJA y NBMUEVE la mueve; con la nota vieja o en otro
  dibujo no se atiende, pero NBMUEVE igual funciona sobre el DXF.
- `test_accore_mueve.py`, también en AutoCAD sin ventana (unos 30 s):
  - NBMUEVE en El Quisco: `I` y tres Enter (cada paso, una línea, y al cuarto el veredicto del motor
    con la casa 4 m a la izquierda); U después de dos pasos vuelve uno, y dos U vuelven dos; `M`, `G`,
    `P` con `0,5` y con `1.5`; los alias `MOVEBUILDING` y `NBMOVER`; `L` con un punto; el zoom del
    usuario se conserva y solo cambia si la casa se sale de la vista; `DESHACER Retorno` vuelve a antes
    de NBMUEVE;
  - los errores: dibujo vacío, casa borrada o copiada (`M` la repone), puente apagado y puente mudo;
  - un sitio de OpenStreetMap girado (Lo Barnechea) y un lote de esquina: los pasos siguen el frente;
  - AutoCAD en NBESCUCHA y la app pidiendo `POST /autocad/mover` (izquierda 4 m, `dx_m` 4, `mejor`).

  Corre con un perfil aislado (`/isolate`), así que no cambia la configuración de su AutoCAD. Para
  conservar los DXF y lo que imprimió AutoCAD, agregue `NEXTBRICK_ACCORE_SALIDA=/una/carpeta`.

**Lo que solo se puede probar con AutoCAD abierto:**
- el aviso de seguridad de APPLOAD;
- que la línea de comandos se refresque durante la espera;
- Cmd+Z en la ventana (en AcCoreConsole se probó U);
- la selección del grupo con un clic;
- cómo se lee en el proyector (sobre todo las líneas del cuadro de rótulos);
- los grosores de línea en pantalla (LWDISPLAY) y la máscara bajo los rótulos;
- que NBDETALLE encuadre bien en la ventana;
- el modo teclas;
- en NBDEMO: «Hazlo tú» con el mouse (`L`: la línea elástica desde el centro de la casa), el tamaño de
  la franja en el proyector, Esc a media escena;
- en NBMUEVE: que el dibujo se refresque en cada paso (en AcCoreConsole no hay pantalla), que las
  opciones del prompt se puedan pulsar con el mouse, Cmd+Z en la ventana (un paso por vez, como U) y
  Esc a mitad de una consulta;
- en NBESCUCHA: que Esc corte enseguida, que el dibujo se refresque mientras escucha y que se pueda
  hacer zoom con la rueda;
- la app publicada (https) llamando al puente en Chrome y en Safari;
- el enlace: que `open -a` abra AutoCAD cuando está cerrado y que, abierto, traiga el DXF como un dibujo
  más; que «Cargar al inicio» cargue `nextbrick.lsp` en ese dibujo y que `S::STARTUP` lo atienda solo
  (AcCoreConsole no hace la carga de inicio); el aviso de seguridad al abrir el DXF; el enlace desde
  Keynote o PowerPoint y desde Safari.

## Archivos

- `nextbrick.lsp` · los comandos NB* (AutoLISP, sin ActiveX).
- `puente.py` · el puente: vigila la carpeta, llama al motor y escribe la respuesta.
- `demo.py` · las escenas de NBDEMO (la lista `ESCENAS`), la franja y la hoja de miniaturas.
- `mover.py` · NBMUEVE del lado del puente: las direcciones del lote, el paso, la línea y `POST /autocad/mover`.
- `abrir.py` · el enlace `/autocad/abrir`: el estado de AutoCAD, el DXF con estado, `open -a` y la página.
- `servidor_local.py` · el servidor HTTP de 127.0.0.1 para la app web.
- `teclas.py` · el modo teclas (osascript), compartido por el puente y el MCP.
- `vivo.py` · arma el dibujo en vivo: la lámina del DXF del motor, entidad por entidad, y el detalle.
- `entmake.py` · traduce entidades de ezdxf a listas de `entmake`.
- `mcp_autocad.py` · las herramientas MCP.
- `tests/` · las pruebas.
- `CREDITOS.md` · las ideas tomadas de otro proyecto y su licencia.
