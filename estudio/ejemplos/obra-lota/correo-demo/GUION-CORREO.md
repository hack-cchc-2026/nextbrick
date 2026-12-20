# Guion · crear la obra real de Lota con UN correo

Todo es real menos el formato y 3 descripciones editadas (ver `../LEEME.md`): licitación
3017-14-LE26 de la I. Municipalidad de Lota, con 6 oferentes.

0. Historial de adjudicaciones (lo que necesita Archi): ya viene cargado. Al sembrar o
   reiniciar la obra base `lota-807-respaldo` se suma `../historico-proveedores.csv` (modo
   `sumar`, no duplica), y el historial es de la empresa, no de una licitación. Solo en una
   instancia sin obras base hace falta cargarlo a mano (opcional, se puede repetir):

   ```bash
   curl -s -X POST "https://brickies.app/api/estudio/historico/proveedores?modo=sumar" \
     -F "archivo=@estudio/ejemplos/obra-lota/historico-proveedores.csv"
   ```

1. Mandar UN correo a `<buzón>@cloudmailin.net`:

   | | |
   |---|---|
   | Asunto | `[NB:nueva] Licitación Materiales proyecto 807 PMU-E · Lota` |
   | Texto | `Región del Biobío. Comuna: Lota.` (la app saca la región de aquí) |
   | Adjuntos (7) | `itemizado-lota.xlsx`, `cot-a-mosil.xlsx`, `cot-b-proac.csv`, `cot-c-osan.xlsx`, `cot-d-transportes-concepcion.xlsx`, `cot-e-multifer.csv`, `cot-f-nuevo-dia.csv` |

2. En «Tus obras» aparece «Licitación Materiales proyecto 807 PMU-E · Lota», llegada por correo,
   con **6 cotizaciones**.
3. Revisión, según la prueba local: Uni 1, Compi 6, Billi 16 y Archi 1. Dell deja primera a
   Comercializadora Nuevo Día, la misma empresa a la que Lota adjudicó.

## Limpiar para repetir la demo

La obra tiene id fijo `licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`. Antes de cada demo,
y al terminarla, usar «Limpiar demo»: borra esta licitación (y todo lo creado durante la demo) y
deja las obras base en `inicial`.

```bash
curl -s -X POST "https://brickies.app/api/estudio/demo/reiniciar"
```

(`GET` en la misma ruta muestra la vista previa sin cambiar nada.) Para mover solo esta obra a
un punto conocido existe además
`POST /api/estudio/licitaciones/licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac/reiniciar-demo?punto=...`.
Puntos: `sin_licitacion` (por omisión: la borra con todo lo que cuelga de ella), `cero` (solo
el itemizado, sin cotizaciones) y `completa` (con las 6 cotizaciones, sin decisiones). El
botón responde aunque la licitación no exista.

Después de «Limpiar demo» (o `sin_licitacion`), el correo de arriba vuelve a crearla con el **mismo id**: la app
reconoce `itemizado-lota.xlsx` (mismo nombre y mismas filas: ítem, descripción y cantidad;
este itemizado no trae códigos) y restaura el respaldo `cero` (nombre, región 08, comuna Lota,
origen `correo`); después carga las 6 cotizaciones del mismo correo. Se puede repetir cuantas
veces se quiera, mandando el correo de nuevo (otro message id). Si la licitación ya existe, el
correo no crea otra. Reenviar el mismo mensaje (mismo message id) no la duplica.

Los respaldos (`../respaldos/`) se regeneran con `uv run python scripts/generar_respaldos_lota.py`.
