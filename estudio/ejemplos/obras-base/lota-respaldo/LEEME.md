# Obra base · Materiales proyecto 807 PMU-E · Lota (respaldo)

El **respaldo** de la obra real de Lota (3017-14-LE26), por si falla el correo `[NB:nueva]` en
vivo. Id fijo `lota-807-respaldo`, `origen: ejemplo`. Es la misma licitación, con las mismas 6
cotizaciones, ya cargada; solo cambian el nombre y el id, así no choca con la que se crea por
correo (`licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`, que «Limpiar demo» sigue borrando
entera para poder mandarla otra vez).

«Limpiar demo» la deja con sus 6 cotizaciones, sin decisiones ni adjudicación, y nunca la borra.
Al crearla o reiniciarla se suma el historial de proveedores de Lota
(`../../obra-lota/historico-proveedores.csv`, modo `sumar`: no duplica), así Archi dice lo mismo que en
la del correo.

Qué es real, la fuente (archivo `lic-da/2026-3.zip` de ChileCompra, revisado el 19-12-2026) y qué
es nuestro: ver [`../../obra-lota/LEEME.md`](../../obra-lota/LEEME.md). Es el mismo respaldo que genera
`scripts/generar_respaldos_lota.py` (el mismo correo del guion), con otro nombre e id.

## Lo que dicen los Brickies (los mismos que la del correo)

| Brickie | Hallazgos |
|---|---|
| Uni | 1 |
| Compi | 6 |
| Billi | 16 |
| Archi | 1 |
| Dell | recomienda primero a Comercializadora Nuevo Día, la que adjudicó Lota |

Se regenera con `uv run python scripts/generar_obras_base.py`.
