# NextBrick en AutoCAD (Mac)

El motor de NextBrick dibuja en el AutoCAD abierto. Elige una VIT (vivienda industrializada) y un
lote, y AutoCAD dibuja una lámina de emplazamiento: la planta con el lote, el antejardín, los
distanciamientos, la casa y sus cotas; los cortes A-A y B-B con las rasantes; y un cuadro de rótulos
con el veredicto. Después puede mover o girar la casa con las herramientas de siempre y volver a
verificarla donde quedó: lo que no cumple aparece en rojo, y la línea de comandos dice por qué.

Lo usa quien nunca ha programado AutoCAD y también quien lo usa a diario: todo pasa por comandos
`NB…` escritos en la línea de comandos.

## Cómo funciona (en una frase)

AutoCAD para Mac no deja que otro programa lo maneje. Por eso `nextbrick.lsp`, un archivo AutoLISP
que AutoCAD carga, deja cada pedido en la carpeta `~/nextbrick-cad/`. El **puente** (`puente.py`),
un programa que corre en la Terminal, consulta al motor y devuelve el dibujo listo. Cada consulta
tarda menos de un segundo.

```
AutoCAD (nextbrick.lsp) ──pedido──▶ ~/nextbrick-cad/ ──▶ puente.py ──▶ motor NextBrick
        ▲                                                     │
        └──────────── dibujo en capas NB-* ◀──respuesta───────┘
```

## Puesta en marcha (una vez por sesión)

1. **Inicie el puente.** En la Terminal:

   ```
   cd <carpeta del repo>/cad
   uv run python autocad/puente.py
   ```

   Deje esa ventana abierta. Imprime la ruta exacta de `nextbrick.lsp` y una línea por cada
   consulta, por ejemplo:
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
     APPLOAD (opcional).

   Si todo va bien, la línea de comandos dice:
   `NextBrick 1.0 cargado. Escriba NBAYUDA para ver los comandos (puente corriendo).`

3. **Dibuje.** Abra un dibujo nuevo (mejor uno vacío), escriba `NBDIBUJA` y elija de las listas.

## Los comandos

| Comando | Qué hace | Qué se ve |
|---|---|---|
| `NBDIBUJA` | Pide la VIT, el lote y el régimen (General o Art629). El motor ubica la casa y dibuja todo. | Una lista numerada de VIT y otra de lotes: se contesta con el número o el id, y Enter acepta el valor entre `< >`. Luego «consultando el motor» y, en menos de un segundo, el dibujo completo encuadrado. En la línea de comandos queda el veredicto, por ejemplo `NextBrick [general] El Quisco · ZR1 …: CABE`, con una línea por cada cosa que no cumple. |
| `NBVERIFICA` | Lee la casa (capa NB-HUELLA) y el lote (NB-LOTE) tal como están dibujados, se los manda al motor y redibuja. **Es el centro de la demo.** | Si la casa quedó mal ubicada: achurado rojo (NB-FALLA) donde falla, la cota que no cumple en rojo, el cuadro de rótulos con el nuevo veredicto y una línea corta por falla («Distancia a los vecinos: a 2,21 m; mín. 4 m»). En la línea de comandos, la frase exacta: «queda a 2,21 m del vecino de la izquierda y se exigen 4 m: le faltan 1,79 m». Si en otra posición sí cabe, lo dice y sugiere NBMEJOR. |
| `NBREGIMEN` | Cambia entre la norma general (plan regulador + OGUC) y la densificación predial (OGUC art. 6.2.9), y vuelve a verificar la casa donde está. | `NextBrick: régimen → densificación predial (OGUC art. 6.2.9).` y el nuevo veredicto. |
| `NBLOTE` | Otro lote de la lista, con la misma VIT y el mismo régimen. | La lista de lotes y el dibujo nuevo. |
| `NBVIT` | Otra VIT de la lista, en el mismo lote. | La lista de VIT y el dibujo nuevo. |
| `NBMEJOR` | El motor busca la mejor posición válida y deja la casa allí. | El dibujo con la casa en su lugar y «La casa se movió 4 m hasta la mejor posición…». Si en ese lote no cabe en ninguna posición, la deja donde indica el motor (hoy, centrada sobre la línea de antejardín) y lo dice. |
| `NBDETALLE` | Muestra u oculta el detalle: cada chequeo con su estado, su frase y su fuente (OGUC, plan regulador, ficha de la VIT). | La primera vez: enciende la capa NB-DETALLE (un texto largo a la derecha de la lámina), encuadra lámina y detalle, y escribe el detalle en la línea de comandos (F2 para leerlo entero). La segunda: apaga la capa y vuelve a encuadrar la lámina. No dibuja ni borra nada. |
| `NBRUN` | Ejecuta lo que pidió un agente (Claude) con las herramientas MCP; ver más abajo. | «pedido del agente: dibujar», etc. Si no hay pedidos: «no hay pedidos pendientes del agente». |
| `NBAYUDA` | La ayuda. | La lista de comandos y si el puente está corriendo. |

**Deshacer:** Cmd+Z (o `U`) deshace un comando NextBrick entero de una vez, incluido todo lo que
borró y dibujó.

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

Los colores se eligieron para leerse sobre el fondo oscuro de AutoCAD y también impresos en blanco.
Los grosores se ven con LWDISPLAY activado (botón «Grosor de línea»): NextBrick lo activa solo si el
dibujo es suyo y, si no, lo sugiere. Los tipos de línea (NB-TRAZOS, NB-EJE) y los estilos de cota se
crean si no existen.

Cada comando NextBrick borra primero todo lo que esté en capas `NB-*` del espacio modelo y vuelve a
dibujar. Lo suyo, en otras capas, no se toca. Si usted cambió el color de una capa NB-*, se respeta.

## Demo de 90 segundos

**Antes de subir:**
- el puente corriendo en la Terminal;
- AutoCAD con un dibujo nuevo, `nextbrick.lsp` cargado y la línea de comandos visible;
- una prueba de `NBDIBUJA`, para que todo esté «caliente».

| Tiempo | Acción | Qué decir |
|---|---|---|
| 0:00 | `NBDIBUJA` → `baumax-pequeno-condominio-3p` → `el-quisco-01` → Enter (General). Se puede escribir el número de la lista en vez del id (hoy, 2 y 1). | «Elegimos una vivienda industrializada aprobada y un lote real de El Quisco. El motor la ubica y dibuja el lote, el antejardín, los distanciamientos y los cortes: CABE.» |
| 0:20 | Clic en la casa (azul) y muévala 4 m a la izquierda: arrástrela, o escriba `M`, Enter, clic en la casa, Enter, Enter (Desplazamiento), `-4,0`, Enter. | «Ahora hago lo que haría un arquitecto: corro la casa hacia el vecino.» |
| 0:35 | `NBVERIFICA` | «El motor lee la casa donde la dejé: en rojo, el distanciamiento y la rasante. Le faltan 1,79 m al vecino de la izquierda, con el artículo de la OGUC que lo exige.» |
| 0:50 | `NBMEJOR` | «Y le pedimos la mejor posición válida: la devuelve a su lugar. CABE.» |
| 1:00 | `NBLOTE` → `lo-barnechea-02` (La Dehesa, lote angosto de 14 × 50 m; hoy es el 6). | «Otro lote, en Lo Barnechea: angosto. Con la norma general NO CABE por los distanciamientos.» |
| 1:15 | `NBREGIMEN` | «La misma casa, en el mismo lugar, con densificación predial (art. 6.2.9): CABE, sujeto a confirmar, y el cuadro de rótulos dice qué se confirma con la Dirección de Obras.» |
| 1:25 | `NBDETALLE` (y otra vez para ocultarlo) | «Y cada chequeo con su fuente: el artículo de la OGUC, el plan regulador, la ficha de la VIT.» |
| 1:35 | Fin. | |

Cmd+Z deshace cualquiera de estos pasos si algo sale distinto.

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
  AutoCAD al frente y escribe `NBRUN` por usted. Necesita dos cosas:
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
- **Solo un frente a la calle:** los sitios de esquina se tratan con un frente.
- **En 2D y en el espacio modelo:** se ignora la cota Z. Los SCP girados se convierten a
  coordenadas universales.
- **Solo local:** el intercambio es por archivos en `~/nextbrick-cad/` del mismo Mac. Quien pueda
  escribir en esa carpeta puede pedirle a AutoCAD que dibuje. Aun así, la respuesta solo puede
  llamar a las funciones de dibujo `nb:` de una lista blanca y con datos (nunca código), y solo
  toca las capas NB-*.
- **Sin ActiveX:** AutoCAD para Mac no lo tiene, y por eso todo va con entmake.

## Pruebas

```
cd <carpeta del repo>/cad
uv run pytest autocad/tests
```

Son dos grupos:
- `test_entmake.py`, `test_puente.py` y `test_mcp.py` corren sin AutoCAD, en unos segundos.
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
- el modo teclas.

## Archivos

- `nextbrick.lsp` · los comandos NB* (AutoLISP, sin ActiveX).
- `puente.py` · el puente: vigila la carpeta, llama al motor y escribe la respuesta.
- `vivo.py` · arma el dibujo en vivo: la lámina del DXF del motor, entidad por entidad, y el detalle.
- `entmake.py` · traduce entidades de ezdxf a listas de `entmake`.
- `mcp_autocad.py` · las herramientas MCP.
- `tests/` · las pruebas.
- `CREDITOS.md` · las ideas tomadas de otro proyecto y su licencia.
