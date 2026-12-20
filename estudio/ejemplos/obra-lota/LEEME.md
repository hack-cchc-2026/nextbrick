# Obra de demo REAL · Lota, materiales del proyecto 807 PMU-E (3017-14-LE26)

Una licitación de verdad, armada con los datos abiertos de ChileCompra que reunió el equipo en
`estudio/datos/publicos/licitaciones/lota-pmu-2026/`. Sirve para decirle al jurado «esta demo es
real»: el mandante, las líneas, las cantidades, los oferentes y los precios son los de Mercado
Público. Lo nuestro es el formato de los archivos y **3 descripciones editadas** (ver abajo).

## Qué es real (con fuente)

Fuente: datos abiertos de ChileCompra, archivo `lic-da/2026-3.zip`
(<https://transparenciachc.blob.core.windows.net/lic-da/2026-3.zip>), bajado y revisado el
19-12-2026 (ver el LEEME de `lota-pmu-2026`). Ficha:
<https://www.mercadopublico.cl/fichaLicitacion.html?idLicitacion=3017-14-LE26>.

- Licitación **3017-14-LE26**, «COMPRA DE MATERIALES PROYECTO 807 PMU-E», I. Municipalidad de
  Lota (Biobío). Publicada el 10-03-2026, cerró el 20-03-2026 y se adjudicó el 21-04-2026.
  Monto estimado: $13.004.734.
- Las **69 líneas** del itemizado: el número de ítem (correlativo), la descripción, la unidad y
  la cantidad pedida, tal como están en la fuente.
- Los **6 oferentes** y sus filas: razón social, RUT (son empresas, ya públicos en la fuente),
  la cantidad ofertada y el precio unitario de cada línea. No se cambió ningún número.
- Lota adjudicó las 68 líneas que adjudicó a **Comercializadora Nuevo Día SpA**. Dell también
  la deja primera.
- `historico-proveedores.csv`: las adjudicaciones de los 6 oferentes en las **otras 26
  licitaciones de la misma campaña** de Lota (PMU, marzo-abril de 2026; varias se adjudicaron
  después que esta). Hay una fila por licitación ganada (al menos una línea «Seleccionada»).
  Dice `readjudicada = sí` cuando el oferente ganó la original y Lota la readjudicó a otro en la
  versión «-R1». Transportes Logísticos Concepción ganó 13 y 3 se readjudicaron (3017-18,
  3017-29 y 3017-30); Mosil ganó 6 y Nuevo Día 5, sin readjudicaciones. **No hay datos de
  aumento de obra, atraso ni del motivo de la readjudicación**: no se inventaron. Por eso
  Archi dice «se readjudicaron a otro proveedor (el motivo no está en el dato público)» y nunca
  «incumplió».

## Qué es nuestro

- **Descripciones editadas por nosotros en 3 líneas; cantidades y precios reales.** Lo
  pidió el equipo para que Uni tenga qué leer: la fuente solo trae el texto de la ficha, igual
  para todos los oferentes. Cada archivo lo dice en sus notas.
  - PROAC, ítem 61: «FLEXOMETRO 8 M STANLEY» → «Huincha de medir Stanley 8 m».
  - Multifer, ítem 18: «HUAIPE SIMUNIZADO» → «Trapo industrial (wipe) simunizado».
  - OSAN, ítem 26: «MASCARILLA KN 95 DESECHABLE KIT 50 UNID.» → «Respirador desechable KN95
    caja x50».
- El formato de cada archivo: membrete, nombres de columnas, el cierre (total neto, IVA 19 % y
  total, que salen de sumar las líneas reales) y el pie. Va la nota «Valores netos, más IVA»,
  porque Mercado Público registra la oferta sin IVA.
- El contacto del membrete dice «oferta en Mercado Público 3017-14-LE26»: la fuente no trae
  correos de los oferentes, así que no se inventaron.
- Los formatos se alternan entre xlsx y csv. **No hay PDF a propósito.** En una licitación nueva
  creada por correo (`[NB:nueva]`), la app saca el oferente de un PDF del remitente del correo,
  porque no hay invitados para reconocerlo por el nombre del archivo. En la prueba, dos PDF
  quedaron juntos en una sola oferta.
- Filas que se limpiaron: se descartan las que el CSV de origen trae corridas (en 3017-14 no hay
  ninguna). Además, 3 oferentes repiten una línea con la misma cantidad y el mismo precio
  (PROAC ítem 4, Mosil ítem 30, Nuevo Día ítem 30): se dejó una sola fila de cada una.
- **Las «cantidades imposibles» del LEEME de Lota no son reales:** las filas «malla 27 → 55.000»
  (3017-15) y «asfalto 1 → 292.522» (3017-29-R1) son filas que el archivo de origen trae corridas
  (estado «Acep27;Peso Chileno», razón social con el nombre de la licitación). No son errores de
  los oferentes y no se usan.

## Lo que dicen los Brickies (prueba local: historial cargado y un solo correo `[NB:nueva]`)

| Brickie | Hallazgos | Qué |
|---|---|---|
| Uni | 1 | PROAC «Huincha de medir Stanley 8 m» (descripción editada): no la empareja con seguridad con el ítem 61 y la deja para una persona. Las otras 2 editadas sí las empareja por número de ítem. |
| Compi | 6 | 5 omisiones reales: PROAC y Transportes Logísticos Concepción no ofertan los guantes de descarne (ítem 30); Multifer y Nuevo Día no ofertan la cinta de advertencia (ítem 4); Nuevo Día no oferta el cemento (ítem 20). La sexta, la del flexómetro de PROAC, sale porque Uni no emparejó la línea editada. |
| Billi | 16 | Precios a 3 veces o más de la mediana de los otros oferentes (o a un tercio o menos). Por ejemplo, Multifer cobra $40.000/m³ por el asfalto CA-24 frente a una mediana de $292.825 (los 6 P.U. reales son 40.000, 238.000, 239.500, 292.825, 297.160 y 400.000); PROAC, $250.000 por tineta de sello asfáltico frente a $40.000; Mosil, $5.857 por el arriendo del rodillo frente a $43.060. |
| Archi | 1 | Transportes Logísticos Concepción: «3 de sus 13 adjudicaciones se readjudicaron a otro proveedor (el motivo no está en el dato público)». |
| Dell | sin hallazgos (por diseño) | Recomienda primero a Nuevo Día ($5,30 M ofertado, $5,36 M ajustado por su omisión), la misma empresa a la que Lota adjudicó. En el ranking, el historial dice «3 de 13 adjudicaciones readjudicadas a otro» o «N adjudicaciones, ninguna readjudicada». |

Billi compara contra los otros oferentes y no contra precios pagados, porque una licitación
nueva no trae histórico de precios. Algunos de estos «fuera de rango» pueden ser unidades
distintas (por ejemplo, arriendo por hora o por día). Para eso está el hallazgo: lo revisa una
persona.

## Cómo probarla

1. Historial: ya viene cargado, porque se suma al sembrar la obra base `lota-807-respaldo`. Solo en
   una instancia sin obras base hace falta cargarlo a mano (modo «sumar»: no toca lo que ya hay):

   ```bash
   curl -s -X POST "https://brickies.app/api/estudio/historico/proveedores?modo=sumar" \
     -F "archivo=@estudio/ejemplos/obra-lota/historico-proveedores.csv"
   ```

2. Mandar el correo: [`correo-demo/GUION-CORREO.md`](correo-demo/GUION-CORREO.md).

Los archivos se regeneran con `uv run python scripts/generar_obra_lota.py` (determinista, sin
red). El test `estudio/tests/test_obra_lota.py` revisa los mínimos por Brickie.
