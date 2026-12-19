# Guion · crear la obra real de Lota con UN correo (Camino B)

Todo es real menos el formato y 3 descripciones editadas (ver `../LEEME.md`): licitación
3017-14-LE26 de la I. Municipalidad de Lota, con 6 oferentes.

0. Una vez, antes del correo: cargar el historial de adjudicaciones (sin esto, Archi no habla):

   ```bash
   curl -s -X POST "https://nextbrick-tawny.vercel.app/api/estudio/historico/proveedores?modo=sumar" \
     -F "archivo=@estudio/ejemplos/obra-lota/historico-proveedores.csv"
   ```

1. Mandar UN correo a `bea451aa98e9d8257ebc@cloudmailin.net`:

   | | |
   |---|---|
   | Asunto | `[NB:nueva] Licitación Materiales proyecto 807 PMU-E · Lota` |
   | Texto | `Región del Biobío. Comuna: Lota.` (la app saca la región de aquí) |
   | Adjuntos (7) | `itemizado-lota.xlsx`, `cot-a-mosil.xlsx`, `cot-b-proac.csv`, `cot-c-osan.xlsx`, `cot-d-transportes-concepcion.xlsx`, `cot-e-multifer.csv`, `cot-f-nuevo-dia.csv` |

2. En «Tus obras» aparece «Licitación Materiales proyecto 807 PMU-E · Lota», llegada por correo,
   con **6 cotizaciones**.
3. Revisión, según la prueba local: Uni 1, Compi 6, Billi 16 y Archi 1. Dell deja primera a
   Comercializadora Nuevo Día, la misma empresa a la que Lota adjudicó.

Cada correo crea una licitación nueva con otro id, así que se puede repetir. Esta obra no tiene
«Reiniciar demo». Reenviar el mismo mensaje (mismo message id) no la duplica.
