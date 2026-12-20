"""Metadatos de cada ruta de `/api/estudio` para el OpenAPI y `docs/contratos.md`.

Solo documentación: nada de aquí cambia lo que hace una ruta ni la forma de su respuesta.
Cada ruta nueva necesita un resumen y un área (tag). Hay dos formas de dárselos:

1. Agregar una entrada aquí: `"MÉTODO /ruta": Ruta(area, resumen, descripcion, errores)`,
   con la ruta tal como queda bajo `/api/estudio` (sin el prefijo).
2. Ponerlos en el decorador: `@router.post("/x", summary="...", tags=["cotizaciones"])`.

`tests/test_contratos_api.py` falla si una ruta no tiene ni lo uno ni lo otro, o si su área
no está en `AREAS`. Después corre `uv run python scripts/contratos.py` para regenerar el doc.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType

# Áreas en el orden del flujo de uso; el doc para el front las recorre en este orden.
AREAS: MappingProxyType[str, str] = MappingProxyType({
    "licitaciones": "Crear, listar, ver, reiniciar y borrar licitaciones.",
    "presupuesto": "Presupuesto del estudio (P.U. estimado) para comparar las ofertas.",
    "invitados": "Oferentes invitados a cotizar, plazos y recordatorios.",
    "cotizaciones": "Subir la cotización de un oferente; el agente la revisa al llegar.",
    "ingesta": "Cotizaciones y licitaciones que llegan por correo: webhook, clasificación, "
               "bandeja y asignación.",
    "hallazgos": "Lo que encontró el agente (cantidades, precios, proveedor) y la decisión de "
                 "la persona.",
    "consultas": "Consulta al oferente sobre un hallazgo: borrador, envío y respuesta.",
    "agente": "Corrida del agente con herramientas y su bitácora.",
    "adjudicación": "Ranking ponderado y la adjudicación que decide la persona.",
    "exportes": "Cuadro comparativo, informe de adjudicación y contrato con CAD.",
    "cierre": "Cierre del contrato y estado final de la licitación.",
    "histórico": "Precios pagados y fichas de proveedores de la empresa (la memoria).",
    "novedades": "Qué pasó en cada licitación (llegadas, corridas, consultas, adjudicación).",
    "auditoría": "Quién decidió qué y cuándo.",
    "sinónimos": "Sinónimos aprendidos que llevan una descripción a un código Brickies.",
    "catálogo": "Catálogo de partidas Brickies administrable: agregar, ajustar, borrar e "
                "importar partidas sin tocar código.",
    "referencias": "Precios públicos MINVU/SERVIU, solo como respaldo.",
    "salud": "Estado del servicio, del modelo y métricas del día.",
})

# Errores que se repiten; cada ruta los cita por código.
E404_LICITACION = "La licitación no existe."
E404_HALLAZGO = "La licitación o el hallazgo no existe."
E429 = "Demasiados pedidos desde tu conexión; reintenta en un minuto (cabecera Retry-After)."
E422_CRITERIO = ("Criterio o preset desconocido (usa precio, equilibrado, cumplimiento o "
                 "integral).")
E413 = "El archivo supera el tamaño máximo."
E503_BASE = "La base de datos no respondió; reintenta en un momento."
ORIGEN = ("`origen`: de dónde vino (`correo`, `web` subida en la app, `api` creada por un "
          "script, `ejemplo` datos de demostración: las demo, el kit y obra-coigues).")
POR_ORIGEN = ("`cotizaciones_por_origen`: cuántas cotizaciones vigentes llegaron por cada "
              "origen, solo los que aparecen (p. ej. `{\"correo\": 2, \"web\": 3}`; `{}` sin "
              "cotizaciones).")
AUTOR = ("Acepta `autor` opcional (en el cuerpo o en la cabecera `X-Autor`) y deja un evento "
         "en la auditoría.")


@dataclass(frozen=True)
class Ruta:
    area: str
    resumen: str
    descripcion: str = ""
    errores: MappingProxyType[int, str] = field(default_factory=lambda: MappingProxyType({}))


def _r(area: str, resumen: str, descripcion: str = "", **errores: str) -> Ruta:
    """Atajo: los errores van como `e404="..."`."""
    return Ruta(area, resumen, descripcion,
                MappingProxyType({int(k[1:]): v for k, v in errores.items()}))


RUTAS: MappingProxyType[str, Ruta] = MappingProxyType({
    # --- licitaciones ---
    "GET /licitaciones": _r(
        "licitaciones", "Listar licitaciones",
        "Las licitaciones de demo (`demo: true`) y las creadas, con su estado. Cada fila trae "
        + ORIGEN + " " + POR_ORIGEN),
    "POST /licitaciones": _r(
        "licitaciones", "Crear una licitación con su itemizado",
        "Multipart: `nombre`, `obra`, `region` (01-16; también acepta «RM», «XIII» o el nombre, y "
        "guarda el código), `especialidad`, `criterio_mandante` "
        "(precio, equilibrado, cumplimiento o integral) e `itemizado` (xlsx o csv: código o "
        "descripción, unidad y cantidad; máx. 4 MB y 500 partidas). El itemizado se normaliza "
        "sin modelo; las partidas sin código confiable quedan dudosas. `origen` opcional: `web` (por "
        "omisión), `api` o `ejemplo` (`correo` lo pone solo la ingesta); sin él, los casos del "
        "kit y obra-coigues quedan `ejemplo` por su nombre. La respuesta trae `origen`. "
        "Máx. 5 por minuto por IP. " + AUTOR,
        e400="Faltan campos o el archivo no es xlsx/csv.", e409="Se alcanzó el tope de "
        "licitaciones creadas.", e413=E413, e422="El itemizado no se pudo leer.", e429=E429,
        e503=E503_BASE),
    "GET /licitaciones/{licitacion_id}": _r(
        "licitaciones", "Ver una licitación y el estado de sus pasos",
        "Datos de la licitación, oferentes y el estado real de cada paso: `pasos` "
        "{02..11: pendiente | en_curso | listo} (07-10 CAD: listos al adjudicar; 11 cierre de "
        "contrato) y `pasos_detalle` {paso: {estado, motivo, nombre}}, calculados de "
        "cotizaciones, invitados que "
        "faltan, hallazgos sin decidir, consultas sin responder, adjudicación y cierre. "
        "Más `estado` "
        "(abierta, vencida, cerrada o adjudicada), `fecha_cierre`, `dias_para_cierre` e "
        "`invitados_pendientes`. Trae `demo` (bool) y `partidas` (int) con los mismos valores "
        "que `GET /licitaciones`, y `versiones_por_oferente: [{oferente, oferente_corto, "
        "n_versiones, vigente}]` (null si no se pudo leer). " + ORIGEN + " Cada elemento de "
        "`cotizaciones` trae también su `origen` (`ejemplo` para las de la carpeta de una "
        "demo). " + POR_ORIGEN,
        e404=E404_LICITACION),
    "DELETE /licitaciones/{licitacion_id}": _r(
        "licitaciones", "Borrar una licitación creada",
        "Borra una licitación creada desde la web, con su cierre de contrato y lo que este "
        "sumó al histórico y a la ficha (`borro_cierre`). Su auditoría queda solo en "
        "`GET /auditoria`. Las de demo no se pueden borrar. " + AUTOR,
        e403="Es una licitación de demo.", e404=E404_LICITACION),
    "POST /licitaciones/{licitacion_id}/reiniciar": _r(
        "licitaciones", "Reiniciar una licitación",
        "Borra decisiones, adjudicación, sinónimos aprendidos, cotizaciones subidas y las "
        "corridas del agente: la licitación vuelve a como partió. No toca el histórico. " + AUTOR,
        e404=E404_LICITACION),
    "GET /licitaciones/{licitacion_id}/reiniciar-demo": _r(
        "licitaciones", "¿Tiene botón «Reiniciar demo»?",
        "`{id, disponible, tipo, punto_por_omision, puntos: [{punto, descripcion}]}`. "
        "`tipo`: `respaldo` (obra de demo con respaldos: Conjunto Los Coigües, puntos "
        "`antes_correo`, `cero` y `sin_licitacion`; Lota "
        "`licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`, puntos `sin_licitacion` (por "
        "omisión), `cero` y `completa`; responde aunque la licitación no exista), "
        "`demo_incorporada` (Mirador, Alto Maule: punto `inicial`) o null con `disponible: "
        "false` (obra real: no mostrar el botón).",
        e404=E404_LICITACION),
    "GET /demo/reiniciar": _r(
        "licitaciones", "Vista previa del botón «Reiniciar toda la demo»",
        "No cambia nada. Devuelve `{ok, reiniciadas, borradas, correos_archivados}`, lo que "
        "haría `POST /demo/reiniciar` ahora: `reiniciadas` `[{id, nombre, punto, base?, "
        "existe?}]` (las 4 obras base, `base: true`, a `inicial`; Lota del correo y Coigües a "
        "`sin_licitacion`, o sea borradas), `borradas` `[{id, nombre, origen}]` (TODAS las "
        "demás licitaciones creadas, también el kit y las de `origen: ejemplo`) y "
        "`correos_archivados` `[{id, licitacion_id}]` (correos de la bandeja que apuntan a una "
        "licitación que se borra)."),
    "POST /demo/reiniciar": _r(
        "licitaciones", "Reiniciar toda la demo (solo las obras base)",
        "Un solo botón. Deja SOLO las 4 obras base (3 reales y el respaldo de Lota) en "
        "`inicial`, con todas sus cotizaciones (se crean si faltan, NUNCA se borran). Lota del "
        "correo vuelve a `sin_licitacion` (se borra, para crearla en vivo por correo "
        "`[NB:nueva]` con el mismo id) y TODAS las demás licitaciones creadas se BORRAN (las "
        "ficticias, como Coigües y el kit, y las creadas en la demo). "
        "Los correos de la bandeja que apuntaban a una licitación borrada quedan con "
        "`archivado: true`, `licitacion_id: null` y `licitacion_borrada: <id>`, y "
        "`GET /ingesta/bandeja` ya no los muestra (la bandeja no se borra; si después llega el "
        "mismo correo, se procesa como nuevo y se ve). Devuelve la misma "
        "forma que el GET, con lo que hizo. Idempotente: repetirlo es seguro (la segunda vez "
        "`borradas` y `correos_archivados` vienen vacíos). Sin modelo. " + AUTOR,
        e500="No se pudo terminar; es seguro repetirlo."),
    "GET /demo/obras-base": _r(
        "licitaciones", "Obras base de la demo",
        "No cambia nada. Devuelve `{ok, obras: [{id, nombre, existe}]}`: las obras protegidas "
        "de `ejemplos/obras-base/` (3 obras reales de Mercado Público y el respaldo de Lota) "
        "y si ya están creadas."),
    "POST /demo/obras-base": _r(
        "licitaciones", "Crear las obras base que falten",
        "Crea las obras base que no existen restaurando su respaldo `inicial` (mismo id, todas "
        "sus cotizaciones; la de Lota suma su historial de proveedores sin duplicar). Con "
        "`?reiniciar=1` también deja en `inicial` las que ya están. Devuelve `{ok, obras: "
        "[{id, accion}]}` con `accion` `creada`, `reiniciada` o `ya_estaba`. Idempotente. Sin "
        "modelo. Se corre solo al arrancar el servicio.",
        e409="No se pudo restaurar un respaldo; es seguro repetirlo."),
    "POST /licitaciones/{licitacion_id}/reiniciar-demo": _r(
        "licitaciones", "Reiniciar una obra de demo a un punto conocido",
        "`?punto=` (o cuerpo `{punto, autor}`): `antes_correo` (por omisión) deja la obra "
        "Coigües con las 3 cotizaciones subidas a mano (Cautín, Llaima, Toltén) y sin "
        "decisiones, adjudicación ni corridas del agente, lista para que lleguen por correo las "
        "de Ñielol e Imperial; `cero` la deja recién creada (itemizado, presupuesto e "
        "invitados, sin cotizaciones); `sin_licitacion` la BORRA con todo lo que cuelga de ella "
        "(cotizaciones, decisiones, adjudicación, invitados) para crearla en vivo mandando "
        "`itemizado-coigues.xlsx` por correo con `[NB:nueva]`: ese correo restaura `cero` con el "
        "mismo id y `origen: correo` (no crea otra). El botón funciona aunque la licitación no "
        "exista. Conserva el id (enlaces y `[NB:<id>]` siguen sirviendo) "
        "y olvida los sinónimos aprendidos con sus partidas dudosas. En Mirador y Alto Maule "
        "hace lo mismo que `/reiniciar` (punto `inicial`). Sin modelo; repetirlo deja lo mismo. "
        "Devuelve `{ok, id, punto, tipo, antes, despues, secciones}` (`antes`/`despues`: "
        "`{decisiones, adjudicacion, cotizaciones_subidas}`). Deja el evento `reiniciar_demo` "
        "en la auditoría. La bandeja de correo no se toca. " + AUTOR,
        e404=E404_LICITACION,
        e409="No es una obra de demo (una obra real nunca se reinicia por aquí), o no se pudo "
             "restaurar el respaldo.",
        e422="Punto desconocido para esa obra."),
    "GET /licitaciones/{licitacion_id}/respaldo": _r(
        "licitaciones", "Respaldar una licitación",
        "JSON versionado (`formato: nextbrick-respaldo`, `version: 1`) con la definición (si es "
        "creada) o la referencia a la demo y una sección por módulo: cotizaciones subidas, "
        "sinónimos, decisiones, consultas, presupuesto cargado, adjudicación, cierre, ciclo e "
        "invitados (`ciclo_e_invitados`), versiones de cotización y rondas "
        "(`versiones_y_rondas`), corrida del agente y auditoría.", e404=E404_LICITACION),
    "POST /licitaciones/respaldo": _r(
        "licitaciones", "Restaurar una licitación desde su respaldo",
        "Cuerpo: el JSON de `GET /respaldo`. Una creada vuelve con id nuevo (`?reemplazar=1`: "
        "mismo id). Una demo solo con `?sobre_demo=1` (la reinicia y carga el respaldo "
        "encima). Devuelve `{ok, id, origen, modo, secciones, secciones_ignoradas}`. " + AUTOR,
        e400="No es JSON o no es un respaldo de Brickies.",
        e409="Es una demo sin `sobre_demo=1`, `reemplazar` sobre una demo o tope de creadas.",
        e413="El respaldo pesa más de 5 MB.",
        e422="Versión de respaldo desconocida o una sección trae datos inválidos.", e429=E429),
    "POST /licitaciones/{licitacion_id}/copiar": _r(
        "licitaciones", "Copiar una licitación",
        "Cuerpo JSON `{nombre, obra?, region?, especialidad?, criterio_mandante?, autor?}`. "
        "Crea una licitación nueva con el mismo itemizado (y el presupuesto si ya existe: la "
        "columna P.U. del itemizado y lo cargado; el ficticio de las demo no). Lo que no se "
        "manda se hereda. No copia cotizaciones, decisiones, adjudicación, consultas ni "
        "corridas. Copia los invitados (sin cotizó/declinó ni recordatorios) pero no la fecha "
        "de cierre: la copia arranca abierta. Devuelve lo mismo que crear, más `copiada_de`, "
        "`presupuesto_copiado` e `invitados_copiados`. "
        "Comparte el límite de 5 por minuto por IP con crear. " + AUTOR,
        e400="Nombre, región, criterio u otro campo inválido.", e404=E404_LICITACION,
        e409="Se alcanzó el tope de licitaciones creadas.", e429=E429, e503=E503_BASE),
    # --- presupuesto ---
    "GET /licitaciones/{licitacion_id}/presupuesto": _r(
        "presupuesto", "Ver el presupuesto del estudio contra las ofertas",
        "Total del presupuesto, comparación por oferente y por partida, y "
        "`alertas_presupuesto` (ofertas bajo el presupuesto).", e404=E404_LICITACION),
    "PUT /licitaciones/{licitacion_id}/presupuesto": _r(
        "presupuesto", "Cargar el presupuesto del estudio",
        "Multipart `archivo` (xlsx o csv: código o descripción y «P.U. presupuesto» en $ o UF; "
        "`autor` opcional) o JSON `[{codigo, pu_estimado_clp}]`. Reemplaza lo cargado; `[]` lo "
        "borra (queda `cargado: null`, sin autor ni fecha). Devuelve `partidas_cargadas` e `ignoradas`. Máx. 5 por minuto por IP. " + AUTOR,
        e400="Falta el archivo, JSON inválido o extensión no válida.", e404=E404_LICITACION,
        e413=E413, e422="Presupuesto inválido (códigos o precios).", e429=E429,
        e503=E503_BASE),
    # --- invitados (ciclo de vida de la licitación) ---
    "PATCH /licitaciones/{licitacion_id}": _r(
        "invitados", "Cambiar la fecha de cierre o el estado",
        "JSON `{fecha_cierre?: ISO|null, estado?: \"abierta\"|\"cerrada\"}`: solo cambia las "
        "claves presentes. `2026-12-24` cierra a las 18:00 de Chile; una hora sin zona se lee "
        "en -03:00. En demo queda como override. Devuelve el detalle de la licitación con "
        "`estado` (abierta, vencida, cerrada o adjudicada), `fecha_cierre`, `dias_para_cierre` "
        "e `invitados_pendientes`. " + AUTOR,
        e404=E404_LICITACION, e422="Fecha no ISO o estado distinto de abierta/cerrada.",
        e503=E503_BASE),
    "GET /licitaciones/{licitacion_id}/invitados": _r(
        "invitados", "Ver los oferentes invitados y quién falta",
        "Cada invitado con `estado` (invitado, cotizó o declinó; cotizó calza por nombre "
        "normalizado, nombre corto o RUT), más `resumen`, `faltan`, "
        "`cotizaron_sin_invitacion` y el estado de la licitación. Las demo se precargan con "
        "los que cotizaron más uno ficticio que falta.", e404=E404_LICITACION),
    "POST /licitaciones/{licitacion_id}/invitados": _r(
        "invitados", "Invitar oferentes",
        "JSON `[{nombre, rut?, contacto?}]` o `{invitados: [...], autor?}`. Los repetidos "
        "(mismo nombre normalizado o RUT) no se duplican: vuelven en `repetidos`; los nuevos "
        "en `agregados` (ids). Máx. 50 por pedido, 100 por licitación y 10 pedidos por minuto "
        "por IP. Responde 201 con la lista completa. " + AUTOR,
        e404=E404_LICITACION, e422="Invitado sin nombre, RUT inválido o sobre el máximo.",
        e429=E429, e503=E503_BASE),
    "POST /licitaciones/{licitacion_id}/invitados/{invitado_id}/declino": _r(
        "invitados", "Registrar que un invitado declina",
        "JSON opcional `{motivo?, autor?}`. Devuelve el invitado con `estado: declinó`. " + AUTOR,
        e404="La licitación o el invitado no existe.", e503=E503_BASE),
    "DELETE /licitaciones/{licitacion_id}/invitados/{invitado_id}": _r(
        "invitados", "Quitar un invitado",
        "Devuelve `{ok, id}`. " + AUTOR,
        e404="La licitación o el invitado no existe.", e503=E503_BASE),
    "POST /licitaciones/{licitacion_id}/invitados/{invitado_id}/recordatorio": _r(
        "invitados", "Borrador del recordatorio a un invitado",
        "Redacta el correo (modelo con tope de gasto, o plantilla: `generado_por`) con la fecha "
        "de cierre y lo que se pide. No se envía: queda `ultimo_recordatorio` en el invitado. "
        "Máx. 10 por minuto por IP. " + AUTOR,
        e404="La licitación o el invitado no existe.",
        e409="La licitación está cerrada o adjudicada, o el invitado ya cotizó o declinó.",
        e429=E429, e503=E503_BASE),
    # --- cotizaciones ---
    "POST /licitaciones/{licitacion_id}/cotizaciones": _r(
        "cotizaciones", "Subir la cotización de un oferente",
        "Multipart `archivo` (xlsx, csv o pdf; máx. 5 MB), `oferente` y `rut` opcional "
        "(formato 76.123.456-7; sin él, el del invitado que calza con el oferente). La lee, la "
        "suma (o reemplaza la del mismo oferente) y corre el agente; devuelve lo leído, los "
        "hallazgos nuevos (solo los que no estaban antes de esta subida) y la corrida del "
        "agente. Máx. 3 por minuto por IP. Cada subida es una versión "
        "nueva del oferente: `version` es su número y `version_anterior` el de la que regía "
        "(None si es la primera; en las demo, la de la carpeta es la v1). `ronda`: número de "
        "la ronda de mejor oferta abierta en que entró esta versión, o null. `origen` opcional: "
        "`web` (por omisión) o `api` (script); se ve en `cotizaciones[].origen` del detalle. "
        + AUTOR,
        e400="Falta el archivo o el oferente, la extensión no es válida, el RUT no tiene "
             "forma de RUT o el `origen` no es web ni api.",
        e404=E404_LICITACION, e409="La licitación está cerrada o adjudicada.", e413=E413,
        e422="El archivo no se pudo leer.", e429=E429,
        e503=E503_BASE),
    "GET /licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones": _r(
        "cotizaciones", "Versiones de la cotización de un oferente",
        "v1, v2...: fecha, origen (`subida`, `correo`, `api` o `demo`), ronda, totales y cuál está "
        "vigente. El oferente va por nombre (sin importar mayúsculas ni tildes) o nombre corto.",
        e404="La licitación no existe o el oferente no cotizó."),
    "GET /licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones/diff": _r(
        "cotizaciones", "Qué cambió entre dos versiones de una cotización",
        "`?de=1&a=2` (por omisión, la vigente contra la anterior). Diferencias por código "
        "Brickies: cantidad, precio unitario, partidas agregadas o quitadas y total; y los "
        "hallazgos que se resolvieron o aparecieron con la nueva versión.",
        e404="La licitación, el oferente o la versión no existe."),
    "POST /licitaciones/{licitacion_id}/cotizaciones/{oferente}/versiones/{numero}/vigente": _r(
        "cotizaciones", "Volver a una versión anterior de la cotización",
        "Deja vigente la versión `numero` (hallazgos y ranking se recalculan). " + AUTOR,
        e404="La licitación, el oferente o la versión no existe.",
        e409="La licitación está adjudicada: la versión vigente ya no cambia."),
    "POST /licitaciones/{licitacion_id}/cotizaciones/{oferente}/normalizacion": _r(
        "cotizaciones", "Corregir la moneda o el IVA detectados en una cotización",
        "Cuerpo `{moneda?: CLP|UF, iva?: incluido|neto|exento|desconocido}`; lo que no venga se "
        "mantiene. La cotización se vuelve a llevar a neto en CLP (UF del día de recepción), se "
        "recalculan hallazgos y ranking, y devuelve la cotización como en "
        "`GET /licitaciones/{id}` (`moneda_original`, `iva_original`, `factor_aplicado`, "
        "`uf_usada`). " + AUTOR,
        e404="No existe la licitación o ese oferente no cotizó en ella.",
        e422="Falta `moneda` e `iva`, o un valor no es válido."),
    # --- ingesta por correo ---
    "POST /ingesta/correo": _r(
        "ingesta", "Recibir un correo con cotización o licitación (webhook)",
        "Webhook de correo entrante (formato propio, Postmark o CloudMailin «JSON "
        "Normalized»; se detecta por las claves o se fuerza con "
        "`?proveedor=propio|postmark|cloudmailin`). Exige el secreto en la "
        "cabecera `X-Ingesta-Secreto`, como contraseña de HTTP Basic o como "
        "`Authorization: Bearer <secreto>` o en `?secreto=` (para CloudMailin gratis). La "
        "licitación sale "
        "del asunto (`[NB:<id>]`) o de la dirección `cotizaciones+<id>@` (o "
        "`<buzón>+<id>@cloudmailin.net`). Si reconoce la "
        "licitación y el oferente, procesa los adjuntos como una cotización; si no, el correo "
        "queda en la bandeja. Si la licitación está cerrada o adjudicada no se carga: queda "
        "como `error` con motivo «Licitación cerrada: ...». Después corre una sola vez el "
        "agente enfocado en ese oferente (`alcance: \"cotizacion:<oferente>\"`, como la "
        "subida web; su id en `corrida_agente_id`). Antes se clasifica (`clasificacion` "
        "`{etiqueta: cotizacion|licitacion|otro|null, metodo: regla|heuristica|modelo|null, "
        "razon}`): regla (`[NB:<id>]` -> cotización; `[NB:nueva]`, `[NB:licitacion]` o "
        "`+nueva` -> licitación), heurística de los adjuntos (partidas sin precios -> "
        "licitación, con precios -> cotización) y, solo si sigue ambiguo, una llamada corta al "
        "modelo (con tope diario y cortacircuito). Solo la regla crea: una `licitacion` se crea con "
        "el itemizado adjunto (`origen: correo`; nombre del asunto; región y comuna del cuerpo si se "
        "encuentran) y el correo queda `procesado` con `licitacion_creada: true` y el id en "
        "`licitacion_id`; si el itemizado no se puede leer queda `error` sin crear nada. "
        "Una `licitacion` por heurística o modelo (sin `[NB:nueva]`) no crea nada: queda "
        "`por_clasificar` con la clasificación sugerida y el motivo «Parece una licitación; "
        "para crearla, reenvíala con [NB:nueva] en el asunto.». "
        "`otro` o sin modelo para decidir: `por_clasificar`. El mismo `message_id` nunca crea "
        "dos licitaciones. El correo entra a la bandeja como `procesando` apenas llega; un "
        "reintento con el mismo `message_id` es duplicado, salvo que el anterior esté archivado "
        "por «Limpiar demo» (se procesa como correo nuevo) o lleve más de 5 minutos en "
        "`procesando` (quedó a medias: se procesa de nuevo). Máx. 20 por minuto por IP.",
        e400="`?proveedor=` desconocido.",
        e401="Secreto de ingesta inválido.", e422="Correo con formato inválido.", e429=E429,
        e503="Ingesta no configurada (falta INGESTA_SECRETO) o no se pudo procesar."),
    "GET /ingesta/bandeja": _r(
        "ingesta", "Ver la bandeja de correos recibidos",
        "Correos recibidos con su estado (procesando, procesado, sin_licitacion, "
        "por_clasificar, sin_adjunto, error o descartado), motivo, `clasificacion` {etiqueta, metodo, razon} y "
        "`licitacion_creada` (true si el correo creó la licitación de `licitacion_id`). Es "
        "pública, así que el `remitente` va enmascarado (`v***@dominio.cl`), el `asunto` "
        "recortado a 80 caracteres y cada adjunto trae solo `{nombre, tipo, estado, resultado}` "
        "(`resultado`: «Licitación creada», «Cotización de X» o «No reconocido…»); nunca "
        "el cuerpo ni el contenido. Los procesados traen `resumen` "
        "`{adjuntos_cargados, partidas, hallazgos_nuevos}` (solo conteos; null en los demás; "
        "`hallazgos_nuevos`: los que aparecieron en la licitación con este correo, también los "
        "de un oferente que recién se pudieron comparar con las ofertas que trajo). "
        "Para asignar se usa el `id` del correo. No muestra los correos archivados por "
        "`POST /demo/reiniciar`."),
    "POST /ingesta/bandeja/{correo_id}/asignar": _r(
        "ingesta", "Asignar un correo a una licitación y oferente",
        "Cuerpo `{licitacion_id, oferente, autor?}`: la persona rutea un correo "
        "`sin_licitacion`, `por_clasificar` o `error` y se procesa como cotización. Máx. 3 por "
        "minuto por IP.",
        e400="El adjunto no es una cotización válida.", e404="El correo o la licitación no "
        "existe.", e409="El correo ya fue procesado o la licitación está cerrada o adjudicada.",
        e429=E429),
    "POST /ingesta/bandeja/{correo_id}/descartar": _r(
        "ingesta", "Descartar un correo de la bandeja",
        "Cuerpo opcional `{motivo?, autor?}`: la persona descarta un correo `sin_licitacion`, "
        "`por_clasificar` o `error` (spam, duplicado, no era una cotización). Queda `descartado` con `motivo`, "
        "`estado_anterior`, `motivo_anterior` y `descartado_en`; se borran sus adjuntos "
        "pendientes y deja el evento `descartar_correo` en la auditoría. Máx. 20 por minuto "
        "por IP.",
        e404="El correo no existe.",
        e409="El correo no espera asignación (ya procesado, sin adjunto o descartado).",
        e429=E429),
    # --- hallazgos ---
    "GET /licitaciones/{licitacion_id}/hallazgos": _r(
        "hallazgos", "Listar los hallazgos de una licitación",
        "Hallazgos de cantidades, precios y proveedor (pasos 03, 04 y 05), cada uno con su "
        "evidencia, fuente y la decisión de la persona si ya la hay. Incluye los de condiciones "
        "comerciales: `exclusion`, `validez_corta`, `anticipo_alto` y `plazo_mayor`. En una "
        "licitación creada, cada línea dudosa del itemizado es un `codigo_dudoso` con "
        "`oferente` «Itemizado del estudio». Un `precio_fuera_de_rango` sin precios pagados de "
        "esa partida compara contra los otros oferentes (P.U. 3× sobre o 1/3 bajo su mediana, "
        "con 3 o más ofertas): trae `pu_mediana_oferentes` y no trae `pu_historico_mediana` ni "
        "`contratos_referencia`. Una `omision` puede citar primero la fila donde el oferente puso "
        "P.U. $1 o $0 («no oferta esta línea»). Una cotización en dólares da un `iva_o_moneda` "
        "con `motivo` `moneda_extranjera` (`moneda_original` USD, `referencia` null): no se "
        "convierte, no se compara y queda en `sin_datos` del ranking.",
        e404=E404_LICITACION),
    "GET /licitaciones/{licitacion_id}/condiciones": _r(
        "hallazgos", "Cuadro de condiciones comerciales por oferente",
        "Plazo de ejecución, validez (días y fecha en que vence), forma de pago, anticipo, "
        "retención, boleta de garantía, reajuste, IVA y exclusiones de cada cotización, cada "
        "dato con su texto y su celda o página. Los números los lee el código; la prosa que no "
        "entiende queda en `exclusiones_texto` (`interpretado_por`: codigo, modelo o texto). "
        "Solo lectura.",
        e404=E404_LICITACION),
    "POST /hallazgos/{hallazgo_id}/decision": _r(
        "hallazgos", "Confirmar o descartar un hallazgo",
        "Cuerpo `{decision: confirmar|descartar, codigo?, autor?}`. La decisión es de la "
        "persona; el agente nunca decide. Confirmar una línea dudosa (de una cotización o del "
        "itemizado) la deja con su código sugerido o con `codigo` (el que elige la persona, "
        "del catálogo), la suma a la comparación y aprende el sinónimo; el hallazgo sigue, "
        "confirmado y con ese `codigo`. Descartarla la vuelve dudosa. " + AUTOR,
        e404="El hallazgo no existe.",
        e422="`codigo` no está en el catálogo o el hallazgo no es una línea dudosa."),
    # --- consultas al oferente ---
    "POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta": _r(
        "consultas", "Redactar el borrador de consulta al oferente",
        "Arma (con el modelo, o con plantilla si no hay) un borrador de consulta sobre el "
        "hallazgo y lo guarda. No envía nada. Máx. 10 por minuto por IP.",
        e404=E404_HALLAZGO, e422="Ese hallazgo no amerita consulta.", e429=E429),
    "POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/enviada": _r(
        "consultas", "Marcar la consulta como enviada",
        "Cuerpo opcional `{asunto?, cuerpo?}` con el texto final. Canal manual: la persona la "
        "envió por su cuenta; aquí solo se registra. Máx. 10 por minuto por IP.",
        e404=E404_HALLAZGO, e409="La consulta no está en un estado que permita enviarla.",
        e422="No hay borrador para ese hallazgo.", e429=E429),
    "POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/respuesta": _r(
        "consultas", "Registrar la respuesta del oferente",
        "Cuerpo `{texto, cantidad_corregida?, precio_corregido?, adjunta_partida?, criterio?}`. "
        "Guarda la respuesta, aplica la corrección y devuelve el hallazgo y el ranking antes y "
        "después. `criterio` (o `preset`, como en GET /ranking; en el cuerpo o en la query) "
        "elige el ranking; por defecto `equilibrado`. Si la corrección deja la partida con un "
        "hallazgo de otro tipo (p. ej. de cantidad baja a alta), vuelve en `hallazgo_despues` "
        "con `hallazgo_cambio_id: true` e `id_nuevo`. `cerrado` dice si el hallazgo ya no "
        "aparece en GET /hallazgos. Máx. 10 por minuto por IP.",
        e404=E404_HALLAZGO, e409="La consulta aún no se marca como enviada.",
        e422="Corrección inválida, respuesta vacía o criterio desconocido.", e429=E429),
    "GET /licitaciones/{licitacion_id}/consultas": _r(
        "consultas", "Listar las consultas de una licitación",
        "Cada consulta con su estado (borrador, enviada, respondida) y su historia.",
        e404=E404_LICITACION),
    # --- agente ---
    "POST /licitaciones/{licitacion_id}/agente": _r(
        "agente", "Correr el agente (o devolver la última corrida)",
        "Sin `nueva` devuelve la corrida guardada si existe; con `?nueva=true` corre el agente "
        "de nuevo (máx. 3 por minuto por IP). Devuelve la bitácora paso a paso, las preguntas "
        "y la recomendación (el agente no adjudica). " + AUTOR,
        e404=E404_LICITACION, e429=E429),
    "GET /licitaciones/{licitacion_id}/agente": _r(
        "agente", "Ver la última corrida del agente",
        "La última bitácora guardada, con `desde_cache: true` y `canal` (por dónde llegó lo "
        "que la gatilló: `subida`, `correo`, `manual`, o null si es anterior al campo).",
        e404="La licitación no existe o el agente aún no la revisa (usa POST)."),
    "GET /licitaciones/{licitacion_id}/corridas": _r(
        "agente", "Listar las corridas guardadas del agente",
        "`?limite=20` (1 a 100). `{licitacion_id, total, corridas: [{corrida_id, creada_en, "
        "duracion_s, modo, alcance, canal, terminado_por, resumen, recomendacion, n_pasos, "
        "n_preguntas}]}`, la más reciente primero. `canal`: `subida` (web), `correo`, `manual` "
        "(POST /agente) o null en las antiguas. Reiniciar la licitación las borra.",
        e404=E404_LICITACION, e422="`limite` fuera de 1 a 100."),
    "GET /licitaciones/{licitacion_id}/corridas/{corrida_id}": _r(
        "agente", "Ver una corrida guardada del agente",
        "La corrida completa (pasos, preguntas, resumen, recomendación, `canal`), como "
        "`GET /agente`.",
        e404="La licitación no existe o no tiene esa corrida."),
    # --- adjudicación ---
    "GET /licitaciones/{licitacion_id}/ranking": _r(
        "adjudicación", "Ranking ponderado de oferentes",
        "Ranking del paso 06 según `preset` (precio, equilibrado, cumplimiento o integral), con "
        "pesos, puntajes por criterio y por qué cada oferente queda donde queda. `integral` "
        "pondera además el criterio `condiciones` (condiciones comerciales y desvío contra el "
        "presupuesto). Cada oferente trae `alertas_comerciales: [{tipo, texto, impacto, puntos}]` "
        "en todo preset (`puntos` restan solo si el preset pondera `condiciones`). Trae "
        "`versiones_por_oferente` como `GET /licitaciones/{id}`. Un criterio sin dato no se "
        "inventa: queda null y se explica en `criterios_sin_dato` `{criterio: texto}`, a nivel "
        "del ranking (nadie tiene dato) y de cada oferente (a él le falta y a otros no).",
        e404=E404_LICITACION, e422=E422_CRITERIO),
    "POST /licitaciones/{licitacion_id}/rondas": _r(
        "adjudicación", "Abrir una ronda de mejor oferta",
        "Cuerpo `{oferentes?, fecha_limite, nota?, preset?, autor?}`. Por omisión invita a los "
        "3 primeros del ranking con el criterio del mandante. Guarda la foto del ranking y un "
        "borrador de la solicitud (modelo o plantilla; no se envía). Mientras está abierta, las "
        "subidas de esos oferentes quedan como versión de la ronda. Máx. 10 por minuto por "
        "IP. " + AUTOR,
        e400="Fecha límite inválida o pasada, oferente que no cotizó o preset desconocido.",
        e404=E404_LICITACION, e409="Ya hay una ronda abierta.", e429=E429),
    "GET /licitaciones/{licitacion_id}/rondas": _r(
        "adjudicación", "Listar las rondas de mejor oferta",
        "Cada ronda con sus oferentes, fecha límite, borrador de solicitud y quién respondió.",
        e404=E404_LICITACION),
    "POST /licitaciones/{licitacion_id}/rondas/{numero}/cerrar": _r(
        "adjudicación", "Cerrar una ronda de mejor oferta",
        "Devuelve el ranking antes y después de la ronda, el ahorro por oferente y el ahorro "
        "total contra la ronda anterior. " + AUTOR,
        e404="La licitación o la ronda no existe.", e409="La ronda ya está cerrada."),
    "POST /licitaciones/{licitacion_id}/adjudicacion": _r(
        "adjudicación", "Adjudicar a un oferente",
        "Cuerpo `{oferente, criterio?, autor?}`: registra la decisión de la persona y el "
        "criterio (preset) con que se tomó; `preset` vale como sinónimo y sin ninguno se guarda "
        "`equilibrado`. `oferente` acepta el nombre o el corto, sin importar mayúsculas ni "
        "tildes; se guarda y devuelve el nombre completo. Con la licitación adjudicada ya no "
        "se reemplazan cotizaciones (409 en la subida, el correo y las versiones). Si había "
        "un cierre de contrato con otro oferente, se borra junto con lo que sumó a la memoria: "
        "la respuesta lo dice en `borro_cierre`. " + AUTOR,
        e404="La licitación o el oferente no existe.", e422=E422_CRITERIO),
    # --- exportes ---
    "GET /licitaciones/{licitacion_id}/cuadro.xlsx": _r(
        "exportes", "Descargar el cuadro comparativo (Excel)",
        "Hojas Resumen, Partidas y Hallazgos, según `criterio`. Responde el archivo como "
        "adjunto.", e404=E404_LICITACION, e422=E422_CRITERIO),
    "GET /licitaciones/{licitacion_id}/informe.pdf": _r(
        "exportes", "Descargar el informe de adjudicación (PDF)",
        "Ranking, por qué la más barata no quedó primera, hallazgos con la decisión de la "
        "persona y bitácora del agente, según `criterio`.",
        e404=E404_LICITACION, e422=E422_CRITERIO),
    "GET /licitaciones/{licitacion_id}/contexto-cad": _r(
        "exportes", "Contexto de la licitación para CAD",
        "Contrato con `/api/cad` (pasos 07-10): adjudicación, precios de complementos y "
        "ranking según `preset`. `licitacion.especialidad` es el texto libre de la licitación; "
        "cada precio trae `origen` (`licitacion` o `complemento`); `adjudicacion.criterio` es el "
        "preset con que se adjudicó (null si la adjudicación es anterior) y "
        "`adjudicacion.preset` repite el del query.", e404=E404_LICITACION, e422=E422_CRITERIO),
    # --- cierre ---
    "POST /licitaciones/{licitacion_id}/cierre": _r(
        "cierre", "Registrar el cierre del contrato",
        "Paso 11. Cuerpo `{monto_final_clp, fecha_termino, atraso_dias, aumentos?, ppc?, nota?, "
        "autor?}`. Compara lo adjudicado con lo pagado (en UF de cada fecha) y alimenta la "
        "ficha del proveedor y el histórico. " + AUTOR,
        e400="Datos del cierre inválidos.", e404=E404_LICITACION,
        e409="La licitación aún no está adjudicada.", e503=E503_BASE),
    "GET /licitaciones/{licitacion_id}/cierre": _r(
        "cierre", "Ver el cierre del contrato",
        "El cierre guardado, con desvíos de monto y plazo.",
        e404="La licitación no existe o aún no tiene cierre."),
    # --- histórico ---
    "GET /historico": _r(
        "histórico", "Resumen del histórico vigente",
        "Cuánto viene de la demo, cuánto cargó la empresa y cuánto sumaron los cierres de "
        "contrato (`de_cierres`), por código y región y por proveedor, con `origen_dato` "
        "(demo, cargado o mixto).",
        e503=E503_BASE),
    "POST /historico/precios": _r(
        "histórico", "Cargar precios pagados",
        "Multipart `archivo` (csv o xlsx, máx. 4 MB) y `?modo=sumar|reemplazar`. Devuelve "
        "filas leídas, cargadas y dudosas. Máx. 5 escrituras por minuto por IP.",
        e400="Falta el archivo, extensión o modo inválido.", e413=E413,
        e422="Ninguna fila se pudo cargar (no se cambió nada).", e429=E429, e503=E503_BASE),
    "POST /historico/proveedores": _r(
        "histórico", "Cargar fichas de proveedores",
        "Multipart `archivo` (csv o xlsx, máx. 4 MB) y `?modo=sumar|reemplazar`. Máx. 5 "
        "escrituras por minuto por IP.",
        e400="Falta el archivo, extensión o modo inválido.", e413=E413,
        e422="Ninguna fila se pudo cargar (no se cambió nada).", e429=E429, e503=E503_BASE),
    "DELETE /historico/cargado": _r(
        "histórico", "Borrar el histórico cargado",
        "Borra lo que cargó la empresa y vuelve a la demo.", e429=E429, e503=E503_BASE),
    # --- novedades ---
    "GET /licitaciones/{licitacion_id}/novedades": _r(
        "novedades", "Novedades de una licitación",
        "`?desde=ISO` opcional (sin zona = UTC). Lo que pasó después de `desde`, de la más "
        "antigua a la más nueva: `licitacion_creada`, `cotizacion_recibida` (web o correo), "
        "`corrida_agente` (resumen y hallazgos nuevos; las corridas sin hallazgos nuevos no "
        "salen), `consulta_enviada`, "
        "`consulta_respondida`, `adjudicacion`, `cierre`. Cada item `{fecha, licitacion_id, "
        "tipo, titulo, detalle, enlace: {hallazgo_id?|corrida_id?}}`. Devuelve también "
        "`no_vistas` y `hasta` (guárdalo como próximo `desde`). Se deriva de lo guardado.",
        e400="`desde` no es una fecha ISO.", e404=E404_LICITACION),
    "GET /novedades": _r(
        "novedades", "Novedades de todas las licitaciones",
        "Las últimas 50 de todas las licitaciones (cronológicas), mismo formato; "
        "`no_vistas` cuenta todas las posteriores a `desde`.",
        e400="`desde` no es una fecha ISO."),
    # --- auditoría ---
    "GET /licitaciones/{licitacion_id}/auditoria": _r(
        "auditoría", "Auditoría de una licitación",
        "Eventos de esa licitación (quién, qué, cuándo), en orden cronológico.",
        e404=E404_LICITACION),
    "GET /auditoria": _r(
        "auditoría", "Auditoría global",
        "Los últimos 500 eventos de todas las licitaciones y de los sinónimos."),
    # --- sinónimos ---
    "GET /sinonimos": _r(
        "sinónimos", "Listar sinónimos",
        "`{aprendidos: [...], catalogo: [...]}`: los aprendidos se pueden borrar."),
    "POST /sinonimos": _r(
        "sinónimos", "Agregar un sinónimo",
        "Cuerpo `{texto, codigo, autor?}`: desde ahora esa descripción se lleva a ese código. "
        "Si ese texto ya llevaba a otro código, lo reemplaza y lo dice en `reemplazo` "
        "(`{antes}`; null si era nuevo). Máx. 10 por minuto por IP. "
        + AUTOR, e422="El código no está en el catálogo o el texto es inválido.", e429=E429),
    "DELETE /sinonimos/{sinonimo_id}": _r(
        "sinónimos", "Borrar un sinónimo aprendido",
        AUTOR, e404="No existe o es de catálogo."),
    # --- catálogo ---
    "GET /catalogo": _r(
        "catálogo", "Listar el catálogo de partidas",
        "Filtros opcionales `especialidad` y `q` (texto en nombre o código). Cada partida: "
        "`codigo`, `nombre`, `unidad`, `especialidad`, `origen` (base o agregada), "
        "`n_sinonimos`, `tiene_historico`, `referencia_publica`. Trae también "
        "`especialidades`, `unidades_validas` y `persistencia`."),
    "GET /catalogo/{codigo}": _r(
        "catálogo", "Ver una partida del catálogo", e404="La partida no existe."),
    "POST /catalogo": _r(
        "catálogo", "Agregar una partida al catálogo",
        "Cuerpo `{codigo?, nombre, unidad, especialidad, sinonimos?, autor?}`. Sin código se "
        "genera `NB-<ESP>-<MAT>-<NNN>` (abreviatura de la especialidad, 3 letras del material y "
        "medida del nombre o 000, el siguiente libre si existe). Desde ese momento se usa al "
        "normalizar cotizaciones subidas, itemizados creados e histórico. Máx. 10 cambios por "
        "minuto por IP. " + AUTOR,
        e409="El código ya existe.", e422="Nombre, unidad, especialidad o código inválidos.",
        e429=E429, e503=E503_BASE),
    "PATCH /catalogo/{codigo}": _r(
        "catálogo", "Ajustar una partida del catálogo",
        "Cuerpo `{nombre?, unidad?, autor?}`. Las partidas base solo cambian su nombre visible. "
        + AUTOR,
        e403="Se intentó cambiar la unidad de una partida base.", e404="La partida no existe.",
        e409="La partida agregada ya se usa: no cambia de unidad.", e422="Datos inválidos.",
        e429=E429, e503=E503_BASE),
    "DELETE /catalogo/{codigo}": _r(
        "catálogo", "Borrar una partida agregada",
        "Solo agregadas sin uso; borra también sus sinónimos aprendidos. " + AUTOR,
        e403="Es una partida del catálogo base.", e404="No existe la partida agregada.",
        e409="Se usa en líneas, itemizados o histórico (`detail.usos`).", e429=E429,
        e503=E503_BASE),
    "POST /catalogo/importar": _r(
        "catálogo", "Importar partidas desde una planilla",
        "Multipart `archivo` (csv/xlsx, máx. 4 MB y 500 filas) con columnas código (opcional), "
        "nombre, unidad, especialidad y sinónimos separados por `;`. Un código o nombre "
        "existente se actualiza; el resto se agrega. Responde `{agregadas, actualizadas, "
        "dudosas: [{fila, motivo}], ...}`. " + AUTOR,
        e400="Falta el archivo, no es csv/xlsx o trae demasiadas filas.", e413=E413,
        e422="No se encontró la tabla del catálogo.", e429=E429, e503=E503_BASE),
    # --- referencias ---
    "GET /uf": _r(
        "referencias", "Valor de la UF de una fecha",
        "`?fecha=AAAA-MM-DD`: `{fecha, valor_clp, fuente, aproximada}` (mindicador.cl, con "
        "caché). `aproximada` es true si no había valor para ese día exacto.",
        e422="Fecha inválida o fuera de rango."),
    "GET /precios-publicos": _r(
        "referencias", "Códigos con precios públicos",
        "Códigos Brickies con precios públicos MINVU/SERVIU. Son respaldo: no entran al "
        "cálculo."),
    "GET /precios-publicos/{codigo}": _r(
        "referencias", "Precio público de un código",
        "Rango y fuentes públicas (con URL) de un código Brickies.",
        e404="Sin precios públicos para ese código."),
})
