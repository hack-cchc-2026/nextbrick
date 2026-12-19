# Cotizaciones por correo: proveedor de buzón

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
   `bea451aa98e9d8257ebc@cloudmailin.net`.
2. Destino (target) de la dirección:
   `https://nextbrick-tawny.vercel.app/api/estudio/ingesta/correo?proveedor=cloudmailin&secreto=<INGESTA_SECRETO>`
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
