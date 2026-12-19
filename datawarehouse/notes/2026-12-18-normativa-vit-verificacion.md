# Verificación de normativa para «VIT en el lote» (2026-12-18)

Qué se verificó para los archivos de `cad/data/normativa/` y `cad/data/vit/`, con sus fuentes, y qué quedó sin verificar. Todo se revisó el 18-dic-2026 contra fuentes primarias. LeyChile se leyó con un navegador real, porque WebFetch solo ve la pantalla de carga. Cada cifra se contrastó además con la copia PDF de la OGUC que publica el Minvu.

## Lo más importante

1. **La VIT mide 8,21 m, no 7,5 m.** «+750 CUBIERTA» es el nivel de la losa de techo. La elevación frontal acota 821 cm desde el terreno hasta el coronamiento.
2. **Con la regla general, la VIT pide 4,0 m a cada deslinde.** La tabla del art. 2.6.3 de la OGUC exige 4,0 m para todo lo que supera 7,0 m de altura, con o sin ventanas. Con 7,5 m pasaría lo mismo.
3. **La VIT está diseñada para otro régimen: el condominio de densificación predial (OGUC art. 6.2.9).** Lo indican cuatro rasgos de la ficha:
   - va adosada a un deslinde (nota «ADOSAMIENTO CONFORME A ART 6.2.9 OGUC 50%»);
   - deja 1,40 m al otro deslinde, donde está la escalera abierta (el 6.2.9 permite 1,4 m para escaleras abiertas);
   - dibuja un patio común de 40,11 m² (el 6.2.9 exige 36 m² hasta 4 viviendas);
   - tiene 3 viviendas en 3 pisos.

   Bajo el 6.2.9 no rigen el coeficiente de ocupación de suelo, el de constructibilidad, la altura ni la densidad del plan regulador. Rigen sus propias reglas: distanciamientos de 2,5 m con ventanas y 1,4 m sin ventanas, solo hacia los vecinos; adosamiento del 60% hasta 9 m; antejardín rebajable a 2 m.
4. **La conversión de densidad cambió el 02-10-2026.** El art. 2.1.22 de la OGUC divide ahora por 2,8 habitantes por vivienda (antes 4), o por 1,4 cerca de metro, tren o vías expresas y troncales. Lo cambió el D.S. 68.
5. **La VIT tiene aprobación propia.** Es el ORD N° 2105 de Ditec, del 06-12-2023, con código `00 – DITEC – BAUMAX– 01 – 56.42`. Registra:
   - zonas térmicas A-B-C-D;
   - suelo tipo D y zona sísmica 3;
   - 3 pisos con 1 vivienda por piso;
   - 56,42 m² por vivienda, 169,26 m² en total más áreas comunes.
6. **Las letras de zona térmica (A–I) son las de la nueva reglamentación térmica**, vigente desde el 28-11-2025 (D. 15). El ORD 2105 dice que la VIT queda obsoleta si cambia una norma aplicable. No encontré un oficio que la revalide después de ese cambio.

## Qué se verificó

### OGUC (`cad/data/normativa/oguc.json`)

Fuente: Decreto 47 de 1992, LeyChile idNorma 8201, «Última Versión - 02-OCT-2026» (D.S. 68): https://www.bcn.cl/leychile/navegar?idNorma=8201. Contrastada con la copia del Minvu: https://www.minvu.gob.cl/wp-content/uploads/2019/05/OGUC-Octubre-2026-D.S.-N°68-D.O.-02-10-2026_JCB_RLP-22-10-26.pdf

- **Distanciamientos, art. 2.6.3** (https://www.bcn.cl/leychile/navegar?idNorma=8201&idParte=100008850):

  | Altura de la edificación | Fachada con vano | Fachada sin vano |
  |---|---|---|
  | Hasta 3,5 m (incluye 3,5) | 3,0 m | 1,4 m |
  | Sobre 3,5 m y hasta 7,0 m (incluye 7,0) | 3,0 m | 2,5 m |
  | Sobre 7,0 m | 4,0 m | 4,0 m |

  Cuentan como «con vano» las puertas, ventanas, balcones, terrazas y escaleras y pasillos exteriores. No cuentan las ventanas cuyo borde inferior está a más de 1,8 m del piso.
- **Rasantes, art. 2.6.3.** La tabla nombra las 16 regiones:

  | Ángulo | Regiones |
  |---|---|
  | 80° | Arica y Parinacota, Tarapacá, Antofagasta, Atacama |
  | 70° | Coquimbo, Valparaíso, Metropolitana, O'Higgins, Maule, Ñuble, Biobío, Araucanía |
  | 60° | Los Ríos, Los Lagos, Aysén, Magallanes |

  - Hacia los vecinos, la rasante se levanta en el deslinde, al nivel del suelo natural.
  - Hacia la calle, se levanta en el punto medio entre las líneas oficiales, que no siempre es el eje de la calzada (circular DDU 109).
  - Con 60°, un edificio de 8,21 m necesita 4,74 m al deslinde para quedar bajo la rasante.
- **Adosamiento, art. 2.6.2:** hasta el 40% del deslinde y 3,5 m de alto en el deslinde. Por eso un muro ciego de 3 pisos no cabe con esta regla.
- **Definiciones para los tooltips (art. 1.1.2):** antejardín, coeficientes de constructibilidad y de ocupación de suelo, altura de edificación, densidad (bruta y neta), rasante, distanciamiento y superficie edificada. Cada una trae una frase simple y el texto legal.
- **Densidad, art. 2.1.22:** la densidad se calcula como densidad bruta, es decir el predio más la superficie hasta el eje del espacio público que enfrenta, con un máximo de 30 m. El «4 habitantes por vivienda» del art. 2.2.5 sirve solo para las cesiones de un loteo.
- **Excepciones para vivienda social:**
  - 6.2.9: condominio de densificación predial.
  - 6.1.8: conjuntos de viviendas económicas de hasta 4 pisos. No rigen el coeficiente de constructibilidad, el de ocupación de suelo ni la altura del plan regulador; la densidad sube 25%.
  - 6.1.10, 6.2.4, 6.1.5 y 6.2.5.

### Zonas térmicas (`cad/data/normativa/zonas-termicas.json`)

- **La norma vigente es el Decreto 15 (V. y U.) de 2021.** Se publicó en el Diario Oficial el 27-05-2024 y rige desde el 28-11-2025. Reemplazó el art. 4.1.10 de la OGUC y creó las zonas A–I.
  - Decreto: https://www.diariooficial.interior.gob.cl/publicaciones/2024/05/27/43860/01/2494861.pdf
  - Art. 4.1.10 en LeyChile: https://www.bcn.cl/leychile/navegar?idNorma=8201&idParte=100015833
- **El decreto no trae el listado de comunas; remite a los planos de la NCh1079.** El listado por comuna está en dos documentos, que coinciden:
  - la tabla del Minvu: https://www.calificacionenergetica.cl/media/TABLA-ZT_REGIONES_PROVINCIAS-Y-COMUNAS.pdf
  - el Anexo 1 de la Res. Ex. 1.802 de 2025: https://www.diariooficial.interior.gob.cl/publicaciones/2025/12/03/44315/01/2735266.pdf
- **Las letras de las VIT son esa misma zonificación.** En 2023 Ditec ya la aplicaba a través de su «Estándar Higrotérmico para Viviendas Industrializadas», cuyo listado adjunto es idéntico a la tabla vigente: https://www.minvu.gob.cl/wp-content/uploads/2023/04/Zonas-Termicas-DITEC.pdf

| Comuna | Zona | ¿Cabe la VIT A–D? |
|---|---|---|
| Lo Barnechea | D bajo 2.000 msnm, H sobre esa cota | Sí, bajo 2.000 m |
| El Quisco | C | Sí |
| Puerto Varas | G | No |
| Nueva Imperial | F | No |
| Valparaíso | C | Sí |
| Santiago | D (antes zona 3) | Sí |
| Temuco | F (además rige el plan de descontaminación) | No |
| Punta Arenas | I | No |
| Antofagasta | A en la costa (al oeste de 70°), B en el interior bajo 3.000 msnm, H sobre esa cota | Sí, en A o B |

### Zonas sísmicas (`cad/data/normativa/zonas-sismicas.json`)

- **Para las regiones IV a IX y la Metropolitana manda la tabla por comunas de la NCh433** (Tabla 4.1). Para las demás se lee el mapa.
- **El DS 61 no cambia las zonas.** LeyChile: https://www.bcn.cl/leychile/navegar?idNorma=1034101

| Comuna | Zona | Origen |
|---|---|---|
| Lo Barnechea | 2 | Tabla |
| Santiago | 2 | Tabla |
| El Quisco | 3 | Tabla |
| Valparaíso | 3 | Tabla |
| Nueva Imperial | 3 | Tabla |
| Temuco | 2 | Tabla |
| Antofagasta | 3 | Mapa |
| Puerto Varas | 2 | Mapa (lectura aproximada) |
| Punta Arenas | sin dato | El límite entre zonas 1 y 2 pasa sobre la ciudad |

**Tipos de suelo del DS 61 (art. 6°):**

| Tipo | Descripción | Vs30 |
|---|---|---|
| A | Roca o suelo cementado | ≥ 900 m/s |
| B | Roca blanda o suelo muy denso | ≥ 500 m/s |
| C | Suelo denso o firme | ≥ 350 m/s |
| D | Suelo medianamente denso o firme | ≥ 180 m/s |
| E | Suelo de compacidad o consistencia mediana | < 180 m/s |
| F | Suelos especiales: licuables, colapsables, orgánicos, turba | Requiere estudio especial |

### VIT (`cad/data/vit/baumax-pequeno-condominio-3p.json`)

- **Aprobación:** ORD 2105, dentro de la ficha N° 14 del Minvu: https://www.minvu.gob.cl/wp-content/uploads/2025/10/14-Ficha-Baumax-departamento-pequeno-condominio-2025.pdf. Listado de fichas VIT: https://www.minvu.gob.cl/construccion-industrializada/
- **Planos:** ficha Baumax: https://baumax.cl/wp-content/uploads/2025/01/Ficha-Pequeno-Condominio-1.pdf
- **Medidas:**
  - Huella rectangular de 7,58 × 9,17 m; la escalera y el hall común quedan dentro.
  - Altura de piso de 2,50 m y 8,21 m de altura total.
  - Ventanas en la fachada frontal y en la posterior.
  - Costado izquierdo ciego, para adosar.
  - Costado derecho sin ventanas, con el acceso lateral en el 1er piso.
- **Referencia, no es esta VIT:** el ORD 810 aprueba la «VIT Valle Verde», otro edificio con sistema Baumax, de 5 pisos, zona térmica D, suelo C y zona sísmica 2: https://www.minvu.gob.cl/wp-content/uploads/2025/10/13-VI-Ficha-BAUMAX-2025.pdf
- **Lo que revisa el Serviu al emplazar una VIT:** la Res. Ex. 59/2023, numeral 3.2, puntos 1 a 8. Son el itemizado, la zona térmica, la topografía, el estudio de suelos, la fundación, la factibilidad sanitaria y eléctrica, la solución sanitaria particular y el presupuesto. El plan regulador y la OGUC los revisa la Seremi (numeral 3.3 b). Fuente: https://www.minvu.gob.cl/wp-content/uploads/2026/03/Resolucion-EX-N-59_MOD-596_MOD-190.pdf (LeyChile idNorma 1188149).

## Qué NO se pudo verificar

- **Rasantes en el régimen 6.2.9:** el artículo no las menciona y no encontré una circular que lo aclare. Conviene chequearlas igual y marcarlas «a confirmar con la DOM».
- **Densidad en el 6.2.9 para predios de más de 200 m²:** la tabla llega solo hasta 200 m². Leída al pie de la letra, 3 viviendas exigen un predio de más de 150 m².
- **Si un bloque de 3 viviendas cuenta como «conjunto» (art. 6.1.8) o como «vivienda unifamiliar»:** el techo de las viviendas unifamiliares solo cuenta para el distanciamiento donde tiene ventanas. Ninguno de los dos términos está definido.
- **Distanciamiento por tramos de altura:** medirlo por tramo es la lectura natural del texto, pero el texto no lo dice explícitamente.
- **Vigencia de la VIT tras la nueva reglamentación térmica:** no encontré un oficio de Ditec que revalide el ORD 2105 después del 28-11-2025.
- **Contenido del ORD 2105:** no trae cobertura regional, tipo de fundación ni valor del kit, aunque la Res. 59 los pide. Quedan como `null`.
- **Elevaciones laterales y cortes de la VIT:** no están publicados. Las ventanas de los costados se dedujeron de las plantas.
- **Zona sísmica de Punta Arenas:** queda `null`. Puede ser 1 o 2; lo prudente es 2.
- **Zona sísmica de Puerto Varas y Antofagasta:** se leyeron en el mapa. En el interior de esas comunas la zona podría ser otra, así que conviene usar las coordenadas del lote.
- **Texto oficial de la NCh433:** es una norma pagada del INN. Usé la edición INN 2012 (refundida con el DS 61) desde un espejo no oficial; no la comparé con la edición 2009 declarada oficial.
- **NCh433:2026:** fue declarada oficial el 10-08-2026 y rige desde febrero de 2027. No pude ver si cambia zonas o tipos de suelo, así que hay que revisar el archivo antes de esa fecha.
- **Zonas térmicas antiguas (1 a 7) por comuna:** no hay listado oficial. Solo Santiago (zona 3) tiene equivalencia publicada.
- **Planes de descontaminación:** no verifiqué si Puerto Varas está en el de Los Lagos.
- **Lo Barnechea y Antofagasta:** la zona térmica depende de la cota o la longitud del lote, así que el motor necesita la altitud del punto.
- **Vigencia del D.S. 68 para el art. 2.1.22:** no verifiqué si la nueva conversión de densidad tiene vigencia diferida.
