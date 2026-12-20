# Cotizaciones y licitaciones por correo: proveedor de buzón

El backend recibe correos en `POST /api/estudio/ingesta/correo` (`estudio/src/nextbrick_estudio/ingesta_api.py`).
El proveedor de correo (CloudMailin, Postmark u otro) recibe el mensaje y lo reenvía como JSON
a esa URL. Cambiar de proveedor es cambiar la URL de destino en su panel: el backend entiende
varios formatos.

Secreto: la variable `INGESTA_SECRETO` (sin ella la ruta responde 503). El backend lo acepta
de cualquiera de estas formas (comparación en tiempo constante): cabecera
`X-Ingesta-Secreto: <secreto>`, `Authorization: Bearer <secreto>`,
`Authorization: Basic base64(usuario:secreto)` (el usuario da igual) o `?secreto=<secreto>` en
la URL. Nunca escribas el secreto en el repo: va solo en las variables del despliegue y en el
panel del proveedor.

## Formatos que entiende

| Proveedor | Se detecta por | Forzar con |
|---|---|---|
| Propio | clave `de` | `?proveedor=propio` |
| Postmark inbound | clave `From` | `?proveedor=postmark` |
| CloudMailin «JSON Normalized» | claves `envelope` y `headers` | `?proveedor=cloudmailin` |

Con `?proveedor=` desconocido responde 400. Si el JSON no calza con el proveedor, 422.

## CloudMailin (gratis)

Plan gratis: 10.000 correos al mes, hasta 512 KB por mensaje, sin tarjeta, dirección
`@cloudmailin.net` (fuente: https://www.cloudmailin.com/plans-and-pricing). Un correo más grande
que el límite lo rechaza CloudMailin antes de llamarnos.

1. Crear una cuenta gratis en https://www.cloudmailin.com. Nuestra dirección es
   `<buzón>@cloudmailin.net`.
2. Destino (target) de la dirección:
   `https://brickies.app/api/estudio/ingesta/correo?proveedor=cloudmailin&secreto=<INGESTA_SECRETO>`
   (reemplazar `<INGESTA_SECRETO>` por el valor real, solo en el panel). CloudMailin rechaza
   usuario y contraseña en la URL («Target cannot set username and password via URL, use the
   headers instead») y no permite cabeceras propias como `X-Ingesta-Secreto`.
3. Formato (POST format): **JSON (Normalized)**.
4. Alternativa más segura, si aparece en el panel: dejar el target sin `&secreto=...` y en
   **Authorization Settings** escribir `Bearer <secreto>` (o Basic con cualquier usuario y el
   secreto de contraseña). Así el secreto no queda en la URL, que puede aparecer en logs de
   CloudMailin y de Vercel. Según la documentación esa sección existe en todos los formatos
   (https://docs.cloudmailin.com/receiving_email/securing_your_email_url_target/ y
   https://www.cloudmailin.com/blog/changelog/26-08-authorization-headers del 9 ago 2026,
   leídas el 2026-12-19). Si se cambia, rotar el secreto que estuvo en la URL.
5. Probar mandando un correo con un Excel adjunto y `[NB:<id>]` en el asunto. En el panel de
   CloudMailin se ve el estado que devolvimos.

Qué hace CloudMailin con nuestra respuesta (https://docs.cloudmailin.com/receiving_email/http_status_codes/):
2xx entregado; 4xx (401, 422) rebota al remitente; 5xx (503) pide al servidor de origen que
reintente más tarde. Un reintento con el mismo `message_id` no se duplica en la bandeja.

Campos que usamos del «JSON Normalized»
(https://docs.cloudmailin.com/http_post_formats/json_normalized/, leída el 2026-12-19):
`headers.from`, `headers.subject`, `headers.date`, `headers.message_id` (cabeceras en minúscula;
si una se repite viene como lista y tomamos la primera), `envelope.to` (si falta,
`headers.to`) y `attachments[]` con `file_name`, `content_type` y `content` en base64. Si se
configura un attachment store, el adjunto llega como `url` sin `content` y queda en error: no
lo activen.

## Cambiar a Postmark (de pago)

1. En Postmark, servidor > Inbound: poner la Webhook URL
   `https://ingesta:<secreto>@<host>/api/estudio/ingesta/correo` (Postmark manda las credenciales
   de la URL como HTTP Basic; a diferencia de CloudMailin, las acepta en la URL). Se puede
   agregar `?proveedor=postmark` al final.
2. El formato es el JSON inbound de Postmark (no hay que elegir nada).
3. Apagar el destino en CloudMailin para no recibir dos veces.

## Agregar otro proveedor

En `estudio/src/nextbrick_estudio/ingesta_correo.py`:

1. Escribir `desde_<proveedor>(datos) -> CorreoEntrante` que convierta su JSON al formato propio
   (`de`, `para`, `asunto`, `fecha`, `id_mensaje`, `adjuntos[{nombre, tipo, contenido_base64}]`).
2. Agregarla a `ADAPTADORES` con su nombre: ya se puede forzar con `?proveedor=<nombre>`.
3. Si tiene claves inconfundibles, sumar la regla en `detectar_proveedor`.
4. Un test en `estudio/tests/test_ingesta_proveedores.py` con un JSON de ejemplo de su documentación.

Los límites (tamaño, máx. 10 adjuntos, solo xlsx/csv/pdf) se aplican después del adaptador,
igual para todos.

## A qué licitación va

- Asunto con `[NB:<id>]` (manda sobre la dirección). Sirve con cualquier proveedor.
- Dirección con el id después del `+`:
  - con dominio propio: `cotizaciones+<id>@<dominio>`;
  - con la dirección gratis de CloudMailin: `abc123+<id>@cloudmailin.net`. CloudMailin acepta
    cualquier texto después del `+` en su dirección (lo llama «disposable», ver
    https://docs.cloudmailin.com/getting_started/faqs/) y lo leemos de `envelope.to`.
- Si no trae ninguno, o el id no existe, el correo queda en la bandeja como `sin_licitacion`
  para que una persona lo asigne.

## Mandar una licitación por correo

Para crear una licitación nueva, el mandante (o alguien del equipo) manda el itemizado en
Excel o CSV (xlsx, xls o csv: descripción, unidad y cantidad, sin precios) con:

- `[NB:nueva]` o `[NB:licitacion]` en el asunto, o
- la dirección con `+nueva`: `cotizaciones+nueva@<dominio>` o `<buzón>+nueva@cloudmailin.net`.

Sin ese código no se crea nada, aunque el adjunto sea claramente un itemizado: la dirección
del buzón es pública y no queremos que cualquiera pueda crear licitaciones. Si la heurística o
el modelo dicen que parece una licitación, el correo queda `por_clasificar` con la
clasificación sugerida (`etiqueta: licitacion`, su `metodo` y `razon`) y el motivo «Parece una
licitación; para crearla, reenvíala con [NB:nueva] en el asunto.» (ver «Clasificación»).

Qué se crea (`estudio/src/nextbrick_estudio/licitacion_correo.py`), por el mismo camino que
`POST /licitaciones` (misma lectura del itemizado y mismos códigos locales sin catálogo):

- nombre: el asunto sin `[NB:…]` ni `RV:`, `RE:`, `FW:`, `FWD:`; si queda vacío, el nombre del
  archivo;
- región y comuna: del cuerpo, si aparecen como «Región del Maule», «Región: RM», «Región VIII»
  y «Comuna: Talca» / «comuna de Talca». Si no, quedan vacías;
- `origen: "correo"` (se ve en `GET /licitaciones` y en el detalle).

El correo queda `procesado` con `licitacion_creada: true` y el id nuevo en `licitacion_id`. Con
ese id los oferentes mandan después su oferta con `[NB:<id>]`. Si el itemizado no se puede leer
(o solo viene en PDF), el correo queda `error` con el motivo y no se crea nada. El mismo
`message_id` nunca crea dos licitaciones: la licitación guarda de qué mensaje salió.

**Varios adjuntos en un correo.** Cada adjunto se trata por separado. En un correo
`[NB:nueva]`, el itemizado (planilla sin precios) crea la licitación y cada adjunto con precios
queda como cotización de ella; otro itemizado sin precios queda `omitido` («no reconocido»). En
un correo `[NB:<id>]` todos van a esa licitación. Las cotizaciones se agrupan por oferente con
la razón social escrita en cada archivo (o, si no se lee, como en un PDF, por el nombre del
oferente en el nombre del archivo); los archivos de un mismo oferente se combinan en una sola
cotización, como antes. Con una sola razón social, todo es del oferente del correo. No hay
llamadas extra al modelo y el agente corre una vez por correo. Cada adjunto trae `resultado`
(«Licitación creada», «Cotización de X», «No reconocido…» o «No se cargó…»), también en la
bandeja pública. El mismo `message_id` no se procesa dos veces.

**Obra de demo (Lota, 3017-14-LE26).** Un correo con `[NB:nueva]` en el asunto y 7 adjuntos
(`estudio/ejemplos/obra-lota/correo-demo/itemizado-lota.xlsx` y las 6 cotizaciones de la misma
carpeta) crea la licitación real de Lota. Si el itemizado es el de la demo (mismo nombre de
archivo y mismas filas que el respaldo `cero`), no se arma una licitación distinta: se restaura
el respaldo `cero` (`reinicio_demo.crear_desde_correo`) con el id fijo
`licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac`, su nombre, región y `origen: "correo"`,
y después se cargan las 6 cotizaciones. Si esa licitación ya existe no se toca: para mandar el
correo otra vez, antes «Limpiar demo» (`POST /api/estudio/demo/reiniciar`), que la borra.
Guion: [`GUION-CORREO.md`](../estudio/ejemplos/obra-lota/correo-demo/GUION-CORREO.md).

## Clasificación

Cada correo con adjuntos se clasifica como `cotizacion`, `licitacion` u `otro`
(`estudio/src/nextbrick_estudio/clasificacion_correo.py`). La decisión queda en la bandeja como
`clasificacion: {etiqueta, metodo, razon}`:

1. `regla`: `[NB:<id>]` o `+<id>` -> cotización para esa licitación (como siempre);
   `[NB:nueva]`, `[NB:licitacion]` o `+nueva` -> licitación.
2. `heuristica`: se leen las planillas adjuntas. Partidas con descripción y sin precios ->
   licitación; con precios -> cotización. Si no coinciden, o son PDF, no decide.
3. `modelo`: solo si sigue ambiguo. Una llamada corta (asunto, primeros ~1.000 caracteres del
   cuerpo y un resumen de los adjuntos) que responde una etiqueta y una razón. Pasa por el tope
   diario (`LLM_MAX_LLAMADAS_DIA`) y el cortacircuito. El modelo no tiene herramientas; su
   respuesta es solo la etiqueta (cualquier otra cosa cuenta como `otro`) y nunca elige a qué
   licitación va una cotización. El cuerpo del correo se usa para clasificar y leer
   región/comuna, pero no se guarda.

Solo la `regla` crea una licitación. Una `licitacion` por `heuristica` o `modelo` es una
sugerencia: el correo queda `por_clasificar` sin crear nada, con la clasificación guardada para
que el equipo vea que parecía una licitación. Si el modelo no está configurado, está en pausa o
sin cupo, o responde `otro`, el correo también queda `por_clasificar` para una persona. Una cotización clasificada sin código queda `sin_licitacion`,
como antes.

## Estados de la bandeja

| Estado | Qué significa | Qué puede hacer una persona |
|---|---|---|
| `procesado` | Cotización cargada, o licitación creada (`licitacion_creada: true`) | nada |
| `sin_licitacion` | Cotización sin código o con un id que no existe | asignar o descartar |
| `por_clasificar` | No se supo si es licitación o cotización, o parece una licitación pero no trae `[NB:nueva]` | asignar (como cotización), descartar o reenviar con `[NB:nueva]` |
| `error` | Licitación cerrada, adjunto ilegible o itemizado que no se pudo leer | asignar o descartar |
| `sin_adjunto` | No trae xlsx, csv ni pdf | nada |
| `descartado` | Lo descartó una persona | nada |
