# NextBrick en AutoCAD (Mac)

El motor de NextBrick dibuja en el AutoCAD abierto. Elige una VIT (vivienda industrializada) y un
lote, y AutoCAD dibuja el lote, el antejardín, los distanciamientos, la casa, las cotas, los cortes
y un panel con el veredicto. Después puede mover o girar la casa con las herramientas de siempre y
volver a verificarla donde quedó: lo que no cumple aparece en rojo, y la línea de comandos dice por
qué.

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
| `NBVERIFICA` | Lee la casa (capa NB-HUELLA) y el lote (NB-LOTE) tal como están dibujados, se los manda al motor y redibuja. **Es el centro de la demo.** | Si la casa quedó mal ubicada, zonas rojas (NB-FALLA) donde falla, el panel con el nuevo veredicto y la frase exacta, por ejemplo «queda a 2,21 m del vecino de la izquierda y se exigen 4 m: le faltan 1,79 m». Si en otra posición sí cabe, lo dice y sugiere NBMEJOR. |
| `NBREGIMEN` | Cambia entre la norma general (plan regulador + OGUC) y la densificación predial (OGUC art. 6.2.9), y vuelve a verificar la casa donde está. | `NextBrick: régimen → densificación predial (OGUC art. 6.2.9).` y el nuevo veredicto. |
| `NBLOTE` | Otro lote de la lista, con la misma VIT y el mismo régimen. | La lista de lotes y el dibujo nuevo. |
| `NBVIT` | Otra VIT de la lista, en el mismo lote. | La lista de VIT y el dibujo nuevo. |
| `NBMEJOR` | El motor busca la mejor posición válida y deja la casa allí. | El dibujo con la casa en su lugar y «La casa se movió 4 m hasta la mejor posición…». Si en ese lote no cabe en ninguna posición, la deja donde indica el motor (hoy, centrada sobre la línea de antejardín) y lo dice. |
| `NBRUN` | Ejecuta lo que pidió un agente (Claude) con las herramientas MCP; ver más abajo. | «pedido del agente: dibujar», etc. Si no hay pedidos: «no hay pedidos pendientes del agente». |
| `NBAYUDA` | La ayuda. | La lista de comandos y si el puente está corriendo. |

**Deshacer:** Cmd+Z (o `U`) deshace un comando NextBrick entero de una vez, incluido todo lo que
borró y dibujó.

### Qué hay en el dibujo

El dibujo está en metros a escala real: 1 unidad = 1 m, con el norte hacia arriba. Usa estas capas
(los mismos colores que el DXF del motor):

| Capa | Color | Qué es |
|---|---|---|
| NB-LOTE | blanco | el lote |
| NB-ANTEJARDIN | naranjo | la franja de antejardín (no se puede construir) |
| NB-DISTANCIAMIENTO | verde | la banda de distanciamiento a los vecinos |
| NB-HUELLA | azul | la casa: polilínea, achurado y rótulo, agrupados (un clic la toma entera) |
| NB-FALLA | rojo | lo que no cumple |
| NB-RASANTE | magenta | las rasantes, en los cortes |
| NB-COTA | cian | las cotas |
| NB-NOTA | gris | los textos y los dos paneles |

- A la derecha va el **panel principal**: el veredicto en grande y con su color, el otro régimen y
  lo que hay que mirar, con cada frase y su fuente.
- Bajo el dibujo va el **detalle**: lo que cumple y las notas.
- Junto a la planta van los **cortes**: «de la calle al fondo» y «de lado a lado».
- La letra se calcula según el tamaño del lote, para que el panel se lea con el dibujo entero en
  pantalla.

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
| 1:15 | `NBREGIMEN` | «La misma casa, en el mismo lugar, con densificación predial (art. 6.2.9): CABE, sujeto a confirmar, y el panel dice qué se confirma con la Dirección de Obras.» |
| 1:30 | Fin. | |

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
  - prueba U, NBMEJOR, NBREGIMEN, NBLOTE, NBVIT y NBRUN;
  - prueba los errores del usuario: casa copiada, abierta, con otro número de vértices, en líneas o
    borrada, y el puente apagado.

  Corre con un perfil aislado (`/isolate`), así que no cambia la configuración de su AutoCAD. Para
  conservar los DXF y lo que imprimió AutoCAD, agregue `NEXTBRICK_ACCORE_SALIDA=/una/carpeta`.

**Lo que solo se puede probar con AutoCAD abierto:**
- el aviso de seguridad de APPLOAD;
- que la línea de comandos se refresque durante la espera;
- Cmd+Z en la ventana (en AcCoreConsole se probó U);
- la selección del grupo con un clic;
- cómo se lee en el proyector;
- el modo teclas.

## Archivos

- `nextbrick.lsp` · los comandos NB* (AutoLISP, sin ActiveX).
- `puente.py` · el puente: vigila la carpeta, llama al motor y escribe la respuesta.
- `vivo.py` · arma el dibujo en vivo a partir de la escena y el DXF del motor (panel incluido).
- `entmake.py` · traduce entidades de ezdxf a listas de `entmake`.
- `mcp_autocad.py` · las herramientas MCP.
- `tests/` · las pruebas.
- `CREDITOS.md` · las ideas tomadas de otro proyecto y su licencia.
