# Auditoría de reglas y geometría del motor «VIT en el lote» (2026-12-18)

Revisión independiente, solo lectura, del motor `cad/src/nextbrick_cad/`. Pregunta: ¿dónde se aparta el motor del texto de la OGUC o de la geometría correcta? Los hallazgos van ordenados por gravedad:

1. dan un veredicto equivocado;
2. muestran una frase o un número equivocado;
3. son conservadores pero defendibles;
4. quedan como dudas para un experto.

**Versión revisada.** Copia del código y los datos tomada a las 22:04. A las 22:20 se repitieron contra el código vivo (`uv run` en `cad/`) los hallazgos A1, A2, A3, A5, A6 y C1, y todos siguen igual. Entre una hora y otra cambió una sola regla, la subdivisión predial mínima bajo el art. 6.2.9: ahora queda «por confirmar» si el lote no la cumple (ver D8).

**Fuente primaria.** Se usó el texto de la OGUC en LeyChile (idNorma 8201), leído desde el servicio JSON de LeyChile, para el art. 1.1.2 y el art. 6.2.9 completo. Para los arts. 2.6.2, 2.6.3 y 2.1.22 se usó el texto literal de `cad/data/normativa/oguc.json`, que el coordinador ya cotejó con la copia PDF del Minvu.

## Cómo reproducir

Los casos de lote inventado usan este ayudante (correr con `PYTHONPATH=<carpeta del archivo> uv run python` dentro de `cad/`):

```python
import dataclasses
from nextbrick_cad.datos import cargar_datos
from nextbrick_cad.modelos import Lote, Zona, Regla, Fuente, Sanitario
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.verificar import verificar
D = cargar_datos(); NV = D.normativa(); V0 = D.vit("baumax-pequeno-condominio-3p")
def lote(poly, region="13", ancho=10.0):
    return Lote(id="t", nombre="t", poligono=poly, frente_arista=0, comuna="Santiago", region_codigo=region,
                zona="T", ancho_calle_m=ancho, sanitario=Sanitario(True, True), suelo_tipo="C")
def zona(**kw):
    b = dict(comuna="Santiago", zona="T", region_codigo="13", vivienda_permitida=True, antejardin_m=2.0,
             distanciamiento=Regla("oguc"), rasante=Regla("oguc"), fuente=Fuente("prueba", None)); b.update(kw)
    return Zona(**b)
rect = lambda w, d: [(0, 0), (w, 0), (w, d), (0, d)]
# ejemplo: verificar(V0, lote(rect(7, 30)), zona(), NV, regimen="art_6_2_9").veredicto
```

---

## A. Dan un veredicto equivocado

### A1. Una casa que queda fuera del lote, entera o en parte, sale «cabe». Grave: pasa también en modo automático

**Qué pasa.**
- La distancia a cada vecino se mide sin signo: `huella.distance(segmento)` en `emplazar.py:127`.
- Una huella que cruza un deslinde queda «a 0 m». Si esa fachada es ciega y se puede adosar, el motor la da por adosada (`emplazar.py:131`, `verificar.py:265-266`).
- Una huella que está entera al otro lado del deslinde queda «a 10 m» y cumple.
- El motor sí calcula que la casa no está dentro del área edificable (`Emplazamiento.cabe`, `emplazar.py:535`), pero ese dato no entra en el veredicto (`modelos.veredicto`).

**Cómo reproducirlo.**
- Lote real, régimen general, casa movida a mano: `uv run nextbrick-cad verificar --vit baumax-pequeno-condominio-3p --lote el-quisco-01 --x 30 --y 2 --rotacion 0 --salida /tmp/x`.
  - Resultado: `"veredicto": "cabe"` y `"cabe_en_area_edificable": false`. La casa queda entera fuera del lote, que mide 20 m de ancho. Pasa lo mismo con `--x -12` y con `--y 40`.
  - Por la API es igual (`POST /verificar` con `emplazamiento {x: 30, y: 2}`), y también al arrastrar la casa en la web.
- **Modo automático**, art. 6.2.9: `verificar(V0, lote(rect(7, 30)), zona(), NV, regimen="art_6_2_9")`.
  - Resultado: `cabe_sujeto_a_confirmacion`, en un lote de 7 m de ancho para una casa de 7,58 m.
  - Como ninguna posición cabe, el motor la deja centrada («mejor esfuerzo»). Sobresale 0,29 m por cada lado (5,3 m² fuera del lote), y la frase dice que «va pegada al deslinde de la derecha con un muro sin ventanas de 0,04 m (0 %)». Con 7,5 m de ancho pasa lo mismo.
- 6.2.9 a mano, en un lote de 12 × 20 con la casa 1 m o 3 m dentro del predio vecino (`Posicion(-1, 2, 0)` o `Posicion(-3, 2, 0)`): también `cabe_sujeto_a_confirmacion`.

**Regla.** Construir dentro del propio predio es lo mínimo. Además, la OGUC (art. 1.1.2) define el distanciamiento como la distancia «entre el deslinde del predio y el punto más cercano de la edificación», y el adosamiento como la edificación «contigua a los deslindes» (art. 2.6.2; el art. 6.2.9, N° 4, lo pone «contiguo al muro de deslinde»). Ninguno de los dos admite pasar al otro lado.

**Arreglo.**
- Agregar un chequeo «dentro del lote» (`lote.buffer(TOL).contains(huella)`) que dé `no_cumple` y dibuje la parte que sobresale. O hacer que el veredicto lea `cabe_en_area_edificable`.
- Medir los retiros con signo: negativo cuando la huella cruza el deslinde.
- Aceptar el adosamiento solo si el muro queda por dentro del deslinde.

### A2. Un muro adosado según el art. 2.6.2 se reprueba por la rasante de ese mismo deslinde

**Qué pasa.** `chequeo_rasante` (`verificar.py:345-352`) mide la rasante también hacia el deslinde donde la casa va adosada. Ahí la distancia es 0, así que la rasante «permite 0 m» y el chequeo falla. La búsqueda de posición sí excluye ese deslinde (`distancia_ubicar` devuelve 0), de modo que el motor ubica la casa adosada y después la reprueba.

**Cómo reproducirlo.** Una VIT de 1 piso y 3,0 m, régimen general, lote de 9,5 × 30:

```python
verificar(dataclasses.replace(V0, pisos=1, altura_total_m=3.0, unidades=1), lote(rect(9.5, 30)), zona(), NV)
```

- El motor la adosa al deslinde izquierdo y el chequeo de distanciamientos dice que cumple el 2.6.2 (31 % del deslinde, 3,5 m de alto).
- La rasante sale `no_cumple` («Desde el deslinde de la izquierda la vivienda queda a 0 m, donde la rasante permite solo 0 m…»), y el veredicto es **`no_cabe`**.
- Con la VIT de la demo, bajo el 6.2.9, pasa lo mismo en un lote de 9,5 × 20: la rasante queda «por confirmar» con la frase «aquí no se cumplirían… faltan 2,99 m», y el muro adosado se pinta en rojo.

**Regla.** Art. 2.6.2, inciso final: los distanciamientos y rasantes del 2.6.3 «no serán aplicables a las partes de una construcción que se acojan a las disposiciones de este artículo». En lugar de la rasante, al adosamiento le corresponde la envolvente de 45° medida desde su altura máxima.

**Arreglo.** En el deslinde adosado (`adosado` y `adosable`), saltarse la rasante y el distanciamiento, o reemplazarlos por la envolvente de 45° desde la altura máxima de adosamiento. Vale igual para el 2.6.2 y para el 6.2.9.

### A3. En el DXF, empezar el dibujo de la huella en otra esquina cambia el veredicto

**Qué pasa.** `verificar_dxf` (`dxf.py:789-801`) supone que el vértice i dibujado es el vértice i de la VIT, y reparte las ventanas por número de arista. Si la polilínea parte en otra esquina (por ejemplo, porque se redibujó con RECTANG), las ventanas quedan en otras fachadas.

**Cómo reproducirlo.**
- Lote de 13 × 13,17 m con la zona y los datos de `el-quisco-01`, régimen 6.2.9, casa en `Posicion(2.71, 2, 0)`:
  - **Verificación directa:** `no_cabe`, porque el fondo queda a 2,0 m y la fachada trasera tiene ventanas, así que se exigen 2,5 m.
  - **Mismo rectángulo, mismo lugar, polilínea que parte en el vértice 1:** `cabe_sujeto_a_confirmacion`. La fachada trasera pasa a «sin ventanas» (pide 1,4 m) y los costados a «con ventanas».
- El único aviso del DXF dice que la huella «no tiene las medidas de la VIT (difiere hasta 1,59 m)». Es falso: tiene exactamente sus medidas, solo que empieza en otro vértice.
- Además, una polilínea invertida con PEDIT se trata como un espejo (`n−2−j`), aunque la geometría sea la misma. Con esta VIT no hace daño, porque sus fachadas con y sin ventanas son simétricas; con otra VIT sí lo haría.
- Mover o girar la casa en CAD sin cambiar el orden de los vértices da el mismo veredicto que la verificación directa. Eso se probó con giros de 0°, 30° y 90°.

**Regla.** OGUC art. 2.6.3 y art. 6.2.9, N° 5: la distancia exigida depende de si la fachada que mira al deslinde tiene vanos.

**Arreglo.** Emparejar la huella dibujada con la VIT probando todos los desplazamientos cíclicos y los dos sentidos, y quedarse con el que calce en largos y ángulos. Si hay empate (formas simétricas), marcar «con ventanas» toda fachada que lo sea en alguno de los candidatos.

### A4. Una rasante del plan más permisiva que la de la OGUC se usa tal cual (no ocurre con los datos actuales)

**Qué pasa.** `emplazar.py:276-277` usa el ángulo del plan sin compararlo con el de la región. Con un plan de 80° en la región 10, donde la OGUC fija 60°, y un lote de 16 m:

```python
verificar(V0, lote(rect(16, 32), region="10"), zona(region_codigo="10", rasante=Regla("valor", grados=80)), NV)
```

- La rasante sale `cumple` («pide 1,45 m»), y el veredicto queda sin `no_cumple` (es `faltan_datos` solo porque a esta zona de prueba le faltan otros datos).
- Con la OGUC se piden 4,74 m por lado, o sea 17,06 m de ancho, y la casa no cabe.
- Ninguna zona de `indice.json` tiene hoy un ángulo mayor que el de su región: las de Lo Barnechea tienen 55°, 60° y 70°, en la región 13.

**Regla.** Art. 2.6.3: los planes reguladores «podrán disponer mayores exigencias que las señaladas en las tablas contenidas en el presente artículo». Solo en las regiones 15, 01, 02, 11 y 12 pueden disponer menores exigencias. La tabla de rasantes es una de esas tablas.

**Arreglo.** Usar el ángulo menor entre el del plan y el de la OGUC, salvo en esas cinco regiones. El README hoy lo presenta como «se usa tal cual».

### A5. Art. 6.2.9 con más de 4 viviendas (no ocurre con la VIT de la demo, que tiene 3)

Con `dataclasses.replace(V0, unidades=13)` en un lote de 30 × 30, régimen 6.2.9, el veredicto es `cabe_sujeto_a_confirmacion`. Pasan cuatro cosas:
- **Máximo de viviendas.** El artículo permite hasta 12 unidades, incluidas las existentes, solo en programas de densificación del Minvu y con densidad neta de hasta 220 viviendas por hectárea. El motor no tiene tope y no calcula esa densidad: la quita junto con la densidad del plan (`NO_APLICAN_629`).
- **Patio.** El motor exige 36 m² siempre («pide 36 m² hasta 4 viviendas», incluso con 6). Según `oguc.json`, el artículo pide 60 m² para 5 a 8 viviendas y 90 m² para 9 a 12.
- **Pisos.** Con más de 4 viviendas, la altura queda «por confirmar» aunque la VIT pase de 5 pisos más mansarda. Con 8 viviendas y 6 pisos, solo la reprobó el tope de pisos de la aprobación de la VIT.
- **Frase con la regla equivocada.** Con 5 viviendas en 186 m², la frase dice «en un predio de 150 m² a 200 m² el art. 6.2.9 permite solo 4». Esa tabla rige solo para condominios de hasta 4 unidades. Con 5 viviendas en más de 200 m², la frase dice «el artículo no da la tabla sobre 200 m2 para hasta 4 unidades», que tampoco corresponde.

**Arreglo.** Separar por cantidad de viviendas:
- hasta 4: lo que hay hoy;
- de 5 a 12: tope de 220 viviendas por hectárea de densidad neta, 5 pisos más mansarda, patio de 60 o 90 m² y «por confirmar» que el proyecto sea un programa Minvu;
- más de 12: `no_cumple`.

### A6. Lotes esquina (el formato de los datos no permite describirlos)

El README ya dice que se usa un solo frente. Lo que no dice es que el error no siempre es conservador. La segunda calle se trata como un vecino:
- **Régimen general:** se exigen 4 m de la OGUC donde el plan pide, por ejemplo, 5 m de antejardín. El motor aprueba casas que el plan no admite.
- **Art. 6.2.9:** el artículo exige antejardín «por ambos frentes» en las esquinas (N° 6), con un mínimo de 2 m. El motor exige 1,4 m hacia una fachada ciega.
- La rasante se mide desde el borde del lote en vez de la mitad de la calle, y eso sí es conservador.

**Arreglo.** Aceptar una lista de aristas de frente, o al menos avisar que el resultado no vale para lotes esquina.

---

## B. Muestran una frase o un número equivocado

### B1. Bajo el art. 6.2.9, el veredicto y la frase comparativa esconden los complementos y los datos faltantes

**Qué pasa.**
- Bajo el 6.2.9 siempre hay condiciones «por confirmar» (beneficiarios, financiamiento, predio elegible), y en `modelos.veredicto` lo «por confirmar» se revisa antes que los complementos y que los datos faltantes. Por eso un lote 6.2.9 nunca sale «cabe con complementos» ni «faltan datos».
- `frase_comparacion` (`verificar.py:918-936`) enumera solo lo «por confirmar».

**Cómo reproducirlo.**
- `uv run nextbrick-cad verificar --vit baumax-pequeno-condominio-3p --lote puerto-varas-01 --regimen ambos --salida /tmp/pv` da: «…como densificación predial (art. 6.2.9) cabe, sujeto a confirmar cuántas viviendas…». No menciona que necesita el paquete térmico (zona G) ni una solución sanitaria. Con `nueva-imperial-01` (zona F) pasa lo mismo.
- En `comparar --regimen art_6_2_9` los cinco lotes salen en azul.
- Con un dato del plan faltante (por ejemplo, la región del lote en `null`, que deja la rasante sin dato), la frase no lo menciona.

**Arreglo.** Combinar los estados en la etiqueta, por ejemplo «cabe, sujeto a confirmación y con complementos», y que la frase liste también los complementos y lo que no se pudo verificar.

### B2. Una zona térmica sin dato no cambia el veredicto, y el lote de Farellones lo esconde

**Qué pasa.**
- `lo-barnechea-01` está en Farellones (zona PA1), un pueblo de alta montaña sobre los 2.000 msnm, así que su zona térmica real es H. La VIT está aprobada solo para A a D.
- El lote no trae `altitud_m`, así que la zona térmica queda «sin dato», y por diseño un dato faltante de la aprobación de la VIT no cambia el veredicto.

**Cómo reproducirlo.**
- Con la VIT de la demo, el 6.2.9 dice «cabe, sujeto a confirmar…» sin mencionar el paquete térmico.
- Con una VIT de 7,5 m de alto, el régimen general da **`cabe`** (verde) en ese lote.
- Con `altitud_m: 2400`, el motor sí dice «zona térmica H… necesita un paquete térmico».

**Regla.** Res. Ex. 59/2023, numeral 3.2, punto 2: el diseño higrotérmico de la VIT debe estar acorde con la zona térmica donde se emplaza.

**Arreglo.**
- Cargar `altitud_m` en los lotes de Lo Barnechea.
- Que la falta de zona térmica, zona sísmica o tipo de suelo impida el «cabe» verde: mostrar «faltan datos de la aprobación», por ejemplo.

### B3. El redondeo produce frases que se contradicen

`m()` redondea a 2 decimales y `m2()` a 1:
- **Lote de 15,579 m, régimen general:** «La vivienda queda a 4 m del vecino de la izquierda y se exigen 4 m…: le faltan 0 m», y el veredicto es `no_cabe`.
- **Región 10, lote de 17,059 m:** «queda a 4,74 m, donde la rasante permite solo 8,21 m… faltan 0 m», y la vivienda mide 8,21 m.
- **Art. 6.2.9, predio de 99,99 m²:** «El predio mide 100 m²; el art. 6.2.9 pide al menos 100 m²», marcado `no_cumple`.
- **Predio de 200,01 m²:** «en un predio de 200 m²: el artículo no da la tabla sobre 200 m2».

En la web, al arrastrar la casa, estos casos de borde aparecen a menudo.

**Arreglo.** En un `no_cumple`, redondear de modo que la frase siga siendo cierta: el retiro hacia abajo y lo exigido hacia arriba. O decir «le faltan menos de 1 cm», o mostrar milímetros.

### B4. El muro adosado se informa con 2 cm de más

`Emplazamiento.adosamientos` (`emplazar.py:139`) mide la intersección del contorno de la casa con una franja de ±2 cm alrededor del deslinde. Eso suma los arranques de los muros perpendiculares: la frase dice «muro sin ventanas de 9,19 m (46 % del deslinde)», pero el muro mide 9,17 m (45,85 %). La decisión de si se puede adosar usa el largo correcto; solo la frase y el SVG muestran el número inflado. Con la casa fuera del lote (A1), el mismo cálculo da «0,04 m (0 %)».

**Arreglo.** Medir el tramo de las aristas de la huella que van paralelas al deslinde, o restar los 2 cm de la franja.

### B5. Las «historias» de `lotes-ejemplo.json` contradicen al motor y se sirven a los usuarios

`servicios.py:81` y `servicios.py:94` (y la herramienta MCP `listar_lotes`) entregan el campo `historia` de cada lote. Esas historias se escribieron con una VIT anterior: 8,2 × 8,1 m, 7,5 m de alto, 4 habitantes por vivienda, suelo C. Algunos casos:
- **lo-barnechea-01:** dice «Debería caber… Altura 7,5 m ≤ 8 m». El motor dice no cabe, porque 8,21 m > 8 m.
- **el-quisco-01:** dice que el suelo D «queda fuera del suelo C aprobado». La VIT está aprobada hasta el suelo D.
- **nueva-imperial-01:** dice «120 hab/ha… 101 hab/ha». El motor calcula 70,7 hab/ha.
- **puerto-varas-01:** dice que distanciamiento y rasante «quedan sin dato». El motor aplica la OGUC.

La nota de cabecera del archivo repite las cifras viejas.

**Arreglo.** Reescribir las historias con las cifras actuales, o dejar de servirlas.

### B6. «Cabe» no avisa lo que no se revisó

El veredicto `cabe` del régimen general (por ejemplo, `el-quisco-01`) no menciona normas urbanísticas que el motor no revisa: dotación de estacionamientos, cierros, ochavos y adosamiento según el agrupamiento. Frente a reguladores, «cabe» se lee como «cumple todo».

**Arreglo.** Agregar al resultado una lista fija de «no revisado».

### B7. El adosamiento del régimen general cita el art. 2.6.3 en vez del 2.6.2

Cuando hay un adosamiento en el régimen general, la frase nombra el art. 2.6.2, pero la `fuente` del chequeo apunta al enlace del art. 2.6.3 (`verificar.py:320-324`). Es menor: conviene unir la fuente del 2.6.2 (`ReglaAdosamiento.fuente`).

---

## C. Conservadores pero defendibles (pueden dar «no cabe» de más)

**C1. Muro a 0,5 m del deslinde, art. 6.2.9.**
- El artículo (N° 4) permite, en proyectos de hasta 4 unidades, construir el muro de adosamiento «a una distancia máxima de 0,5 m del deslinde», cerrando ese espacio con elementos F-60 de 2 m o más.
- El motor cuenta como adosado solo lo que queda a 1 cm o menos (`ADOSADO_TOL`).
- En un lote de 12 × 20 con `Posicion(0.3, 2, 0)` da `no_cabe` («queda a 0,3 m… se exigen 1,4 m»). A 0,005 m da `cabe_sujeto`; a 0,02 m, `no_cabe`.
- **Arreglo:** bajo el 6.2.9, con hasta 4 viviendas, tratar como adosado todo muro ciego a 0,5 m o menos del deslinde.

**C2. El patio del art. 6.2.9 no cuenta el antejardín.**
- Texto en LeyChile, letra B: el patio es la suma del antejardín y las áreas comunes. Se descuentan los estacionamientos, las terrazas y azoteas, los distanciamientos de menos de 1,4 m y las circulaciones interiores.
- El motor compara con 36 m² la cifra sin antejardín (`verificar.py:809-818`), aunque calcula la otra y la frase admite que «el artículo admite» contar el antejardín.
- Con la VIT de la demo no encontré un lote de 100 a 200 m² donde esto cambie el veredicto (barrido de lotes rectangulares).
- **Arreglo:** comparar `patio_con_antejardin_m2`, menos los estacionamientos si se conocen.

**C3. Distanciamiento propio del plan en las regiones 15, 01, 02, 11 y 12.**
- El motor siempre exige el mayor entre el plan y la OGUC (`emplazar.py:328`). En esas cinco regiones el art. 2.6.3 permite que el plan exija menos.
- Región 12, plan de 3 m, lote de 14,5 m: el motor exige 4 m y da `no_cabe`.
- **Arreglo:** usar el valor del plan cuando sea menor en esas regiones (ver A4).

**C4. Otras simplificaciones del lado seguro**, ya declaradas o inocuas:
- La rasante hacia la calle siempre se aplica, aunque la calle mida más de 100 m entre líneas oficiales o no tenga línea oficial al frente.
- No se usa el coeficiente de 1,4 habitantes por vivienda cerca de transporte (art. 2.1.22).
- El COS cuenta la huella completa, con la escalera y el hall abiertos, que según el art. 5.1.11 cuentan al 50 % o no cuentan.
- Las zonas pareadas o continuas se verifican como aisladas.
- Solo se prueban 4 giros de la casa.
- La caja de 8,21 m pide 4 m en todo el muro. Para un muro vertical es correcto: la parte sobre 7 m está a la misma distancia del deslinde.

---

## D. Dudas para un experto (DOM, Seremi o un abogado)

**D1. ¿Rigen las rasantes bajo el art. 6.2.9?**
- El artículo deja fuera «las normas urbanísticas del respectivo Instrumento de Planificación Territorial». Las rasantes del art. 2.6.3 son de la OGUC, no del plan, y el 6.2.9 solo reemplaza los distanciamientos (N° 5) y el adosamiento (N° 4).
- Cuando la OGUC quiere eximir de rasantes lo dice expresamente, como en el art. 7.2.3 para las zonas de catástrofe.
- Por eso la lectura más fuerte es que las rasantes de la OGUC **sí rigen**. Hoy el motor las deja «por confirmar», sin bloquear el veredicto. Si rigen, debería marcar `no_cumple`.

**D2. ¿Rige el distanciamiento del art. 2.6.3 hacia la calle?**
- La OGUC define la línea oficial como «deslinde entre propiedades particulares y bienes de uso público» (art. 1.1.2), y el 2.6.3 exige distanciamientos «a los deslindes».
- El 6.2.9 aclara que los suyos se aplican «solo» hacia los vecinos, lo que sugiere que la regla general podría alcanzar la calle.
- El motor aplica hacia la calle solo el antejardín y la rasante. Si el 2.6.3 rige ahí, en El Quisco (antejardín de 2 m) la VIT tendría que quedar a 4 m de la línea oficial.

**D3. ¿Con qué altura se compara la altura máxima?**
- El motor usa 8,21 m, hasta el coronamiento y el antepecho. La losa de cubierta está a 7,50 m.
- En `lo-barnechea-01` (PA1, 8 m, un valor entero de geoide no cotejado con la ordenanza) el veredicto general depende de esto: 8,21 m no cabe y 7,50 m sí.
- El art. 1.1.2 mide hasta «un plano paralelo superior» sin excluir antepechos. Habría que revisar la ordenanza local.

**D4. ¿Qué superficie cuenta para la constructibilidad?**
- El motor usa 169,26 m², la suma de las tres unidades del ORD 2105.
- El art. 5.1.11 mide la superficie edificada desde la cara exterior de los muros perimetrales. La huella es 69,51 m² por piso, o sea 208,53 m² en total. Las áreas comunes rotuladas suman 17,30 m², de modo que quedan unos 20 m² que parecen muros y que, de ser así, contarían.
- Hace falta confirmar si 56,42 m² es superficie edificada o superficie útil. Importa cuando la constructibilidad máxima × la superficie del lote queda entre 170 y 209 m².

**D5. ¿La fachada derecha de la VIT tiene vano?**
- `cad/data/vit/` la marca sin ventanas, pero en el primer piso tiene la abertura de acceso al hall. La OGUC (art. 1.1.2) cuenta las puertas en la «fachada con vano».
- Hoy, bajo el 6.2.9, el motor acepta la casa adosada a la derecha (`Posicion(4.42, 2, 0)` en un lote de 12 × 20 da `cabe_sujeto`), con el acceso contra el muro del vecino.
- Puede que la excepción de escalera abierta a 1,4 m (6.2.9, N° 5) cubra los 1,4 m, pero no el adosamiento. Habría que marcar esa fachada con vano, o modelar tramos con y sin vano.

**D6. Antejardín del art. 6.2.9 cuando el plan pide menos de 2 m.** El texto («podrá aumentarse o rebajarse… hasta un mínimo de 2 m») puede leerse como un piso de 2 m. El motor exige el menor entre el plan y 2 m. Ninguna zona de los datos pide entre 0 y 2 m.

**D7. Predios de más de 200 m² bajo el art. 6.2.9.** Que el motor lo deje «por confirmar» es honesto. Lo probable es que el tope sea 4 viviendas, por el inciso 2°.

**D8. Subdivisión predial mínima bajo el art. 6.2.9.** Excluirla es defendible:
- el numeral 1 del artículo solo trae del plan el uso de suelo residencial;
- un condominio tipo A no subdivide el predio.

El código vivo ya la deja «por confirmar» cuando el lote no la cumple, y eso es honesto.

**D9. Rasante frente a un área verde pública.** El art. 2.6.3 manda aplicarla en el deslinde con el área verde, no en la mitad de la calle. Los datos del lote no permiten describir ese caso.

---

## Revisado y correcto

- **Tabla de distanciamientos (art. 2.6.3) y sus bordes.** 3,5 m cae en el primer tramo; 3,5000001 m, en el segundo; 7,0 m, en el segundo; 7,0000001 m, en el tercero. Una fachada sin dato de ventanas se trata como con ventanas.
- **Ventanas según la fachada que mira a cada deslinde.** Correcto con el frente del lote en cada una de sus 4 aristas y con la casa girada 90° y 30°.
- **Ángulos de rasante.** Los de las 16 regiones coinciden con la tabla. La rasante parte del deslinde a nivel del suelo natural; hacia la calle, de la mitad entre líneas oficiales (circular DDU 109). Se aplica al punto de la caja más cercano a cada deslinde.
- **Régimen general.** Exige distanciamiento y rasante a la vez, tanto al ubicar la casa como en los chequeos. Lo verifiqué en lotes al límite: 15,58 m en la región 13 y 17,07 m en la 10.
- **Distanciamiento propio del plan.** Fuera de las 5 regiones de excepción, exigir el mayor entre el plan y la OGUC es lo correcto.
- **Ubicación automática.** Calcula exactamente las posiciones posibles para cada giro. Las casas caen dentro del lote en lotes en L, trapecios, triángulos y lotes girados 37°. La tolerancia es de 0,01 mm o menos.
- **Densidad.** Calcula la densidad bruta como el lote más el frente × el menor entre la mitad de la calle y 30 m (art. 1.1.2), y divide por 2,8 (art. 2.1.22, D.S. 68). Sin ancho de calle usa la densidad neta, que es más exigente. La frase «caben N viviendas» está bien calculada.
- **COS.** Usa la huella del primer piso, del lado seguro. La constructibilidad estima huella × pisos solo cuando falta el dato.
- **Art. 6.2.9:**
  - deja fuera del plan el COS, la constructibilidad, la altura y la densidad, y conserva el uso de suelo, como manda el numeral 1;
  - pide 2,5 / 1,4 m en toda la altura y solo hacia los vecinos;
  - permite adosar el 60 % del deslinde con alturas de 3,5 / 6 / 9 m, y no deja adosar en el antejardín;
  - rebaja el antejardín del plan hasta 2 m, y no exige ninguno si el plan no lo pide;
  - permite 3 pisos más mansarda con hasta 4 viviendas;
  - aplica bien los bordes de superficie del predio: 100, 150, 150,01, 200 y 200,01 m².
- **Art. 2.6.2 en el régimen general.** 40 % del deslinde y 3,5 m de alto, así que la VIT de 8,21 m nunca se adosa.
- **Agregación del veredicto.** Ningún `sin_dato` ni `por_confirmar` puede ocultar un `no_cumple`. Lo que sí se oculta está en B1 y B2.
- **DXF.** Mover o girar la huella sin cambiar el orden de sus vértices da el mismo veredicto que la verificación directa. Un lote dibujado en sentido horario se invierte con el índice de frente bien recalculado.
