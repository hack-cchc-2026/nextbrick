/* Capa de datos. El resto del front no sabe si habla con la API o con el mock.
   Por defecto llama a /api/estudio/... (FastAPI: estudio/src/nextbrick_estudio/api.py) y a /api/cad/...
   (cad/src/nextbrick_cad/api.py). Con ?mock=1 en la URL lee ./mock/*.json (respuestas reales capturadas
   del backend recién reiniciado) y guarda decisiones, adjudicación y sinónimos en memoria. Nunca cae al mock solo.

   Contrato (forma de respuestas.py; el mock tiene exactamente la misma):

   GET  /licitaciones  →  [{id, nombre, obra, region, comuna, ficticio, n_cotizaciones, adjudicada, demo,
                            partidas, partidas_dudosas, especialidad, criterio_mandante, creada_en}]
     las de «Tus obras»: primero las demo (demo: true), luego las creadas desde la web
     (demo: false; partidas y partidas_dudosas son las de su itemizado). El mock trae solo la suya
   POST /licitaciones  multipart: nombre (3 a 120 caracteres), region ('01'…'16'), itemizado (xlsx o csv, hasta 4 MB)
                       y opcionales obra (hasta 120), especialidad y criterio_mandante (se guardan; hoy nada los usa)
     201 {id, nombre, obra, region, demo: false, partidas, partidas_dudosas, n_cotizaciones: 0, archivo_itemizado,
          itemizado: [{fila, texto, codigo, partida, unidad, cantidad, …}], dudosas: [{fila, texto, …}],
          precios: {con_historico, sin_historico, con_referencia_publica, nota}}
     Lee y ordena el itemizado sin modelo (es rápido); las cotizaciones se suman después con POST …/cotizaciones.
     400 (campo inválido o falta el itemizado), 413 (más de 4 MB), 422 (no trae un itemizado legible),
     409 (tope de licitaciones creadas), 429 (más de 5 por minuto por IP)
   POST /licitaciones/{id}/copiar {nombre, obra?, region?, especialidad?, criterio_mandante?}  →  201 lo mismo que
     POST /licitaciones más {copiada_de, presupuesto_copiado}. Lo que no se manda se hereda de la original (demo o creada).
     Copia el itemizado y el presupuesto cargado; no copia cotizaciones, decisiones, adjudicación, consultas ni corridas.
     400 (campo inválido), 404 (la original no existe), 409 (tope de creadas), 429 (comparte el límite de crear)
   GET  /licitaciones/{id}
     {id, nombre, obra, n_cotizaciones, region, comuna, ficticio,
      pasos: {'02'..'11': 'pendiente'|'en_curso'|'listo'}   desde #101, el avance del flujo (en_curso: hay algo por decidir),
             no la lectura: el backend lee síncrono. 'trabajando' (una lectura en curso) hace esperar la llegada
      uf_del_dia: {fecha, valor_clp, fuente: {texto, url}, ficticio},
      cotizaciones: [{oferente, oferente_corto, rut, archivo, recibido_en, hash, n_lineas, lineas_dudosas,
                      neto_ofertado, total_declarado, avisos_lectura}],
      adjudicacion: null | {licitacion, oferente, registrada_en}}

   GET  /licitaciones/{id}/hallazgos  →  [Hallazgo]
     Hallazgo: {id, paso, tipo, codigo, oferente, oferente_corto, partida_nombre,
                valor, referencia, delta_pct, unidad,
                fuente: {archivo, hoja, fila}        origen de la línea
                fuentes: [{texto, url}]              citas de «De dónde lo saqué»
                estado: 'pendiente'|'confirmada'|'descartada', pilar,
                referencia_publica: null | {codigo, unidad, min_uf, mediana_uf, max_uf, n, incluye_proxy, nota,
                                            fuentes: [{region, anio, uf_unidad, documento, url, pagina, proxy}]}}
     Según tipo (valor / referencia / unidad, y extras):
       codigo_dudoso          cantidad de la línea / mediana de los demás en ese código / unidad
                              + texto_original, confianza, sinonimo_aprendido: null | {texto, texto_normalizado,
                                codigo, partida_nombre}
       cantidad_baja|_alta    cantidad del oferente / mediana de los demás / unidad
                              + comparacion: [{oferente, oferente_corto, cantidad, omitio}], diferencia_clp
       omision                null / mediana de los demás / unidad
                              + comparacion (incluye al que omitió: cantidad 0, omitio: true), diferencia_clp
       global_sin_desglose    monto del global (CLP) / cantidad que pide el itemizado / unidad del itemizado
       precio_fuera_de_rango  P.U. ofertado / mediana histórica (CLP por unidad) / unidad
                              + pu_ofertado, pu_historico_mediana, contratos_referencia: [obra],
                                origen_dato: demo | cargado | mixto   (de dónde son esos precios pagados)
       ficha_proveedor        contratos con aumento / contratos anteriores / 'contratos'  (codigo: null)
                              + rut, ficticio, contratos: [{obra, aumento_pct, atraso_dias, partidas_con_aumento}],
                                ppc, semanas_registradas, cnc: [texto], cnc_detalle, indicadores: [{clave, pilar,
                                puntaje, explicacion, fuente}], origen_dato: demo | cargado | mixto
       Condiciones comerciales (paso 04, al final de la lista; no tocan el precio ajustado ni el ranking), con texto_original:
       exclusion              null / cantidad que pide el itemizado / unidad   (codigo: la partida que excluye)
       validez_corta          días que vale / días hasta la adjudicación probable (o el mínimo de la empresa) / 'DÍAS'
                              (codigo: null; contra cuál se midió lo dice fuentes[0].texto)
       anticipo_alto          % de anticipo / % máximo de la empresa / '%'   (codigo: null)
       plazo_mayor            días ofertados / días del estudio / 'DÍAS'   (codigo: null)
       iva_o_moneda (paso 02) motivo 'normalizada': neto como venía (en su moneda) / neto en CLP / 'CLP' | 'UF'
                              + diferencia_clp (el IVA, si venía incluido), moneda_iva: {moneda_original, iva_original:
                                incluido | neto | desconocido, factor_aplicado, uf_usada: null | {fecha, valor_clp, fuente}}
                              motivo 'sospecha_iva': neto declarado / sin IVA / 'CLP', delta_pct sobre los demás (no se cambió)
                              (las cotizaciones de GET /licitaciones/{id} traen moneda_original, iva_original,
                               factor_aplicado y uf_usada)
       En una licitación creada, cada línea dudosa del itemizado es un codigo_dudoso con oferente 'Itemizado del estudio'
       (codigo y partida_nombre null si no hay candidato; referencia null). Llega aunque aún no haya cotizaciones.

   POST /hallazgos/{hid}/decision {decision: 'confirmar'|'descartar', codigo?}  →  el Hallazgo con su nuevo estado
     (en codigo_dudoso confirmado trae sinonimo_aprendido: lo que entró al diccionario)
     codigo (solo en codigo_dudoso, al confirmar): la partida que eligió la persona, en vez de la sugerida. El hallazgo
     vuelve con ese codigo y su partida_nombre, y la línea entra a la comparación: puede haber hallazgos nuevos (el front
     relee GET …/hallazgos). 422 si el código no está en el catálogo o el hallazgo no es una línea dudosa
   POST /licitaciones/{id}/hallazgos/{hid}/consulta  →  borrador, no envía ni cambia nada
     {hallazgo_id, oferente, asunto, cuerpo, generado_por: 'plantilla'|'modelo', cifras_citadas: [..]}
     422 si el tipo no amerita consulta (ficha_proveedor, o una línea del itemizado: no tiene oferente)
   POST /licitaciones/{id}/hallazgos/{hid}/consulta/enviada {asunto, cuerpo}  →  Consulta con estado 'enviada'
     la persona la mandó desde su correo (canal 'manual'): NextBrick no le escribe a nadie. 409 si ya tiene respuesta
   POST /licitaciones/{id}/hallazgos/{hid}/consulta/respuesta {texto, cantidad_corregida?, precio_corregido?, adjunta_partida?,
                                                               criterio?}
     {consulta, hallazgo_antes, hallazgo_despues: Hallazgo | null, cerrado, hallazgo_cambio_id, id_nuevo, nota,
      ranking: null | {preset, criterio, antes, despues}}
     Con una cifra corregida cambia la línea del oferente y recalcula hallazgos y ranking (antes y despues:
     [{oferente, posicion, puntaje, ofertado, ajustado}], con el criterio que se mande; sin él, 'equilibrado').
     cerrado: con esa cifra el hallazgo ya no aparece en GET …/hallazgos (hallazgo_despues null). hallazgo_cambio_id: sigue,
     pero como otro tipo y con otro id (id_nuevo; p. ej. de cantidad baja a alta): no está cerrado. nota: lo mismo en una
     frase (nombra campos: el front no la muestra tal cual). Qué cifra acepta cada tipo: cantidad_baja|_alta la
     cantidad total de la partida; precio_fuera_de_rango el P.U.; global_sin_desglose la cantidad (el P.U. es opcional:
     si no viene, divide el monto); omision cantidad y P.U. juntos (adjunta_partida: el oferente mandó la partida que
     faltaba; solo se guarda); codigo_dudoso solo el texto. 409 si no se marcó como enviada, 422 si falta una cifra.
     enviada y respuesta suman juntas hasta 10 por minuto por IP (429)
   GET  /licitaciones/{id}/consultas  →  [Consulta]
     Consulta: {hallazgo_id, oferente, tipo, codigo, partida_nombre, unidad, estado: 'borrador'|'enviada'|'respondida',
                asunto, cuerpo, enviada_en, canal, respuestas: [Respuesta], ultima_respuesta: Respuesta | null,
                hallazgo_vigente}   hallazgo_vigente false: la corrección hizo desaparecer el hallazgo
     Respuesta: {texto, recibida_en, adjunta_partida, resumen, resumen_por: 'texto'|'modelo', propone_resuelto, motivo_propuesta,
                 correccion: null | {fuente, cantidad, precio}}   cantidad y precio: null | {original, anterior, corregida}
     El mock guarda en memoria las que se marcan como enviadas; registrar una respuesta necesita la API (recalcula).
   GET  /licitaciones/{id}/ranking?preset=precio|equilibrado|cumplimiento|integral
     {preset, pesos: {criterio: %}, pilares, nota_pilares, sin_datos: [..],
      oferentes: [{oferente, oferente_corto, ofertado, ajustado, puntaje, posicion, posicion_por_precio,
                   posicion_ajustado, historial, sin_historia, por_criterio, por_pilar,
                   alertas_comerciales: [{tipo, texto, impacto: bajo | medio | alto, puntos}]}]}
     alertas_comerciales, en todo preset: exclusion | validez_corta | anticipo_alto | plazo_mayor (de sus hallazgos de
     condiciones, sin los descartados) | retencion_baja | garantia_baja | sobre_presupuesto | baja_temeraria. Dell dice las
     de condiciones en una nota de su fila; el texto es del backend y no se muestra tal cual
   GET  /licitaciones/{id}/cuadro.xlsx?criterio=precio|equilibrado|cumplimiento|integral  →  descarga del cuadro comparativo
     (hojas Resumen, Partidas y Hallazgos); va en un <a download>. El mock no lo trae (cuadro() da null)
   GET  /licitaciones/{id}/informe.pdf?criterio=…  →  informe de adjudicación en PDF, para firmar (ranking, hallazgos con
     su decisión y bitácora del agente); también en un <a download>, y tampoco está en el mock (informe() da null)
   POST /licitaciones/{id}/adjudicacion {oferente, criterio?}  →  {licitacion, oferente, registrada_en}
     criterio: el preset con que se decidió (sin él, la API guarda equilibrado). Adjudicada, ya no recibe cotizaciones (409)
   POST /licitaciones/{id}/reiniciar  →  {ok: true}   borra decisiones, adjudicación, sinónimos aprendidos y las consultas
     enviadas con sus respuestas (y las cifras que corrigieron)
   POST /licitaciones/{id}/cotizaciones  multipart: archivo (xlsx, csv o pdf), oferente (1 a 80 caracteres) y rut opcional
     (76.123.456-0; sin él, la API usa el del invitado que calza con el oferente)
     {oferente, partidas_leidas, reemplazada, version, version_anterior, avisos_lectura: [texto], hallazgos_nuevos: [Hallazgo],
      corrida_agente: {…como GET /agente}}
     version: el número de esta versión del oferente; version_anterior: la que regía (null si es la primera; en las demo,
     la de la carpeta es la v1 y la primera subida de ese oferente es la v2). 409 si la licitación está adjudicada
     Lee el archivo, lo suma a la licitación (si el oferente ya cotizó, reemplaza su cotización: reemplazada true),
     recalcula los hallazgos sin tocar las decisiones y espera una corrida del agente: ~8 s sin modelo, hasta ~50 s con él.
     hallazgos_nuevos: solo los que no estaban antes de esta subida (al reemplazar, los de antes siguen con su decisión).
     La API acepta hasta 5 MB, pero Vercel corta los cuerpos sobre ~4,5 MB: el front no envía archivos de más de 4 MB.
     400 (falta oferente o archivo, formato no admitido, RUT sin forma de RUT: la API no revisa el dígito verificador; el
     front sí), 409 (la licitación está adjudicada o cerrada: ya no recibe cotizaciones), 413 (archivo grande), 422 (no se
     pudo leer una tabla de precios), 429 (más de 3 por minuto por IP). «Repetir la llegada» (POST …/reiniciar) borra lo subido.
   Cotizaciones que llegan por correo (estudio/src/nextbrick_estudio/ingesta_api.py e ingesta_correo.py). La bandeja es
   de toda la API, no de una licitación: «Repetir la llegada» no la toca. El webhook POST /ingesta/correo no es del front
   (lo llama el proveedor de correo con un secreto). La licitación sale de [NB:<id>] en el asunto (o cotizaciones+<id>@).
   GET  /ingesta/bandeja  →  los últimos 100 correos, del más reciente al más antiguo:
     [{id, recibido_en, remitente (enmascarado: 'v***@dominio.cl', o '***' sin correo), asunto, estado: procesado | sin_licitacion | sin_adjunto | error,
       motivo (texto para personas, null si no hay), licitacion_id, oferente (null si no se supo),
       adjuntos: [{nombre, tipo, estado: cargado | pendiente | omitido | error}] (la bandeja es pública: sin contenido ni
         números; un backend anterior trae además motivo, partidas_leidas y hallazgos_nuevos, que se usan si vienen),
       corrida_agente_id, procesado_en}]
     procesado con motivo: algún adjunto no se pudo leer. sin_licitacion y error guardan los adjuntos para asignarlos.
   POST /ingesta/bandeja/{id}/asignar {licitacion_id, oferente (1 a 80 caracteres)}  →  el correo como quedó (el mismo
     registro): procesado, o error con su motivo si ningún adjunto se pudo leer. Corre el agente como la subida (~8 a 50 s).
     404 (correo o licitación que no existe), 409 (ya estaba procesado o sin adjuntos pendientes), 400 (oferente),
     429 (más de 3 por minuto por IP)

   POST /licitaciones/{id}/cotizaciones/{oferente}/normalizacion {moneda?: 'CLP'|'UF', iva?: 'incluido'|'neto'|'exento'|
     'desconocido'}  →  la cotización como en GET /licitaciones/{id} (moneda_original, iva_original, factor_aplicado,
     uf_usada, normalizacion_manual, neto_ofertado…). La vuelve a llevar a neto en CLP y recalcula hallazgos y ranking.
     422 si no viene ninguna. El hallazgo iva_o_moneda trae lo mismo en moneda_iva.
   Todo POST/DELETE manda el autor en la cabecera X-Autor (ver http()); sin él, la API anota «sin nombre».

   Errores: {detail} con 404 (no existe) o 422 (preset, decisión o consulta inválida). El detail de un 422 viene en español,
   listo para personas (y errores con el detalle de cada campo): el front lo muestra tal cual.

   Cady, pasos 07–10 (contrato completo y un ejemplo por ruta en cad/ejemplos/LEEME.md):

   GET  /api/cad/inicio?licitacion=&preset=  →  cómo abre Cady para esta licitación (cad/README.md, «Partir de lo adjudicado»):
     {licitacion: {id, nombre, region, region_nombre, adjudicada, adjudicatario, adjudicacion_frase, encontrada, …},
      relacion: {frase, frase_corta, …}, proyecto_tipo: {vit: {id, nombre, fabricante, …}, frase, frase_corta},
      (frase_corta: en primera persona, para ir bajo el título; frase: la entera, para el panel)
      lotes: {hay_en_region, mensaje, lote_inicial, candidatos: [{lote, nombre, comuna, region_nombre, fuera_de_region, …}]},
      avisos: [texto], …}
     404 si el estudio no conoce la licitación. Con licitacion y preset, /verificar, /svg y /dxf usan su región, UF, pesos
     y precios, y cada /verificar trae {licitacion: {…, lote_fuera_de_region, aviso_region?}}. El mock no lo trae (null).
     Con vit (la vivienda que eligió la persona), los candidatos se ordenan y traen su semáforo para esa vivienda.
   POST /api/cad/verificar {vit, lote, regimen: 'ambos', svg: false, isometrico: false}
     {vit, lote, veredictos: {general, art_6_2_9}, comparacion,
      general | art_6_2_9: {regimen, comuna, zona, veredicto, titular,
        veredicto: cabe | cabe_con_complementos | cabe_sujeto_a_confirmacion | faltan_datos | no_cabe
        chequeos: [{id, titulo, frase, estado, valor, limite, unidad, fuente: {texto, url}}]
          estado: cumple | no_cumple | requiere_complemento | sin_dato | por_confirmar
        condiciones_regimen (solo art. 6.2.9): [{texto, frase, estado, valor, limite, unidad, fuente}]
        no_aplican (solo art. 6.2.9): [{titulo, motivo}]
        fichas: [{titulo, motivo: [texto], costo_minimo_uf, combinacion_mas_barata: [id], alternativas: [{id, titulo}]}]
        costo_complementos_uf, precios_ficticios, etiqueta_precios, origen_lote: {tipo, etiqueta}}}
     Sin svg la respuesta baja de ~210 KB a ~38 KB: el plano se pide aparte, como imagen.
   GET  /api/cad/svg?vit=&lote=&regimen=&vista=planta|isometrica  →  image/svg+xml (va en un <img>)
   GET  /api/cad/dxf?vit=&lote=&regimen=  →  descarga del DXF
   GET  /api/cad/match?vit=&lote=&regimen=&licitacion=&preset=  →  página HTML «¿en qué lote cabe esta casa?» (cad/README.md,
     «Match casa ↔ lote»): todas las VIT y los lotes, mover la casa y AutoCAD. Cady la abre en otra pestaña con lo que tiene a
     la vista («Probar otra vivienda u otro predio»). El mock no la trae (cadMatch() da null)

   Errores: {detail} con 404 (VIT o lote desconocido), 422 (régimen inválido) o 500 (datos mal formados). El detail
   viene en español, en una frase («No existe la vivienda tipo «x». Las que hay: …»): se muestra tal cual.
   Los textos para personas nombran la región («Región de Valparaíso»), nunca su código; la fila cobertura_regional
   trae además valor_texto y limite_texto (valor y limite siguen siendo códigos). /inicio trae pesos: {valores,
   usados, no_aplican: [{criterio, peso, motivo}], frase}: con el criterio «integral», frase dice que las condiciones
   comerciales no se miden en un lote y cómo quedan los pesos con que ordena los lotes.
   Si el módulo no cargó, toda ruta /api/cad responde 503 {estado: 'pendiente', modulo: 'cad'}.
   El mock de cad (mock/cad/) tiene la misma forma, recortada a lo que usa la página del lote, y solo un lote.

   Cady y AutoCAD: el puente local (cad/autocad/puente.py; contrato completo en cad/autocad/LEEME.md). Es otro origen,
   http://127.0.0.1:8765, y solo existe en el computador que tiene AutoCAD abierto: no pasa por la API y es igual con
   ?mock=1. Si no responde (no está, o el navegador bloquea https → http://127.0.0.1, como Safari), Cady no lo ofrece.

   GET  /autocad/estado  →  {ok, puente, autocad_cargado, ultimo: null | {vit, lote, regimen, veredicto, veredicto_txt, hora,
                             accion, no_cumple, linea, cambio, movimiento}, modo: 'manual'|'teclas'|'un_clic', escuchando,
                             estado_autocad?: 'cerrado'|'abierto_sin_nextbrick'|'cargado'|'escuchando', version_puente?, …}
     linea, cambio y movimiento («4 m a la izquierda»): solo tras mover la casa (NBMUEVE); si no, null. Desde la 1.4.
     modo 'teclas' es «dibuja y suelta»: el puente dibuja y AutoCAD queda libre (nunca escuchando).

   Errores: {ok: false, error} con 400 (id fuera del catálogo), 403 (origen no permitido), 404 (pedido desconocido: el
   puente se reinició). */

const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
export const MOCK = params.get('mock') === '1';

/* Error con mensaje para personas. status: código HTTP (0 si no hubo respuesta).
   detalle: el detail que mandó el backend (null si la respuesta no lo traía, p. ej. un 413 de Vercel).
   datos: el detail cuando es un objeto (p. ej. {mensaje, …}). */
export class ErrorApi extends Error {
  constructor(mensaje, status, detalle = null, datos = null) { super(mensaje); this.name = 'ErrorApi'; this.status = status; this.detalle = detalle; this.datos = datos; }
}

function detalle(cuerpo) {
  const d = cuerpo?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return 'Faltan datos o alguno no es válido. Revisa lo que escribiste y vuelve a intentarlo';   // la lista de FastAPI, en inglés
  if (typeof d?.mensaje === 'string') return d.mensaje;
  if (cuerpo?.estado === 'pendiente' && cuerpo.modulo) return `El módulo ${cuerpo.modulo} todavía no está disponible en la API`;
  return null;
}

/* Quién decide: un nombre corto que escribe la persona (no hay login). Vive en este navegador (localStorage) y va en
   todo lo que escribe; sin nombre, todo funciona igual y la API anota «sin nombre». */
export const MAX_AUTOR = 40;   // auditoria.MAX_AUTOR
const CLAVE_AUTOR = 'nextbrick.autor';
const almacen = () => { try { return globalThis.localStorage || null; } catch { return null; } };
/* Como lo guarda la API (auditoria.limpiar_autor): sin caracteres de control ni espacios de más, hasta MAX_AUTOR. */
const limpiarAutor = t => String(t ?? '').replace(/\p{C}/gu, ' ').split(/\s+/).filter(Boolean).join(' ').slice(0, MAX_AUTOR).trim();
let autorActual = (() => { try { return limpiarAutor(almacen()?.getItem(CLAVE_AUTOR)); } catch { return ''; } })();
export const autor = () => autorActual;
/* Guarda el nombre ('' lo borra) y lo devuelve como quedó. */
export function fijarAutor(t) {
  autorActual = limpiarAutor(t);
  try {
    if (autorActual) almacen()?.setItem(CLAVE_AUTOR, autorActual);
    else almacen()?.removeItem(CLAVE_AUTOR);
  } catch { /* sin localStorage: vale mientras dure la visita */ }
  return autorActual;
}
/* Una cabecera solo lleva latin-1: el nombre va en sus bytes UTF-8 y la API lo recupera (auditoria._de_cabecera). */
const cabeceraAutor = () => String.fromCharCode(...new TextEncoder().encode(autorActual));

/* Lo que ve la persona cuando no hubo respuesta, o cuando la respuesta no trae un detail (un 413, 429 o 5xx de la
   plataforma, o un cuerpo que no es JSON): en palabras y con qué puede hacer, sin códigos ni rutas. */
export const SIN_RED = 'No logro conectarme: revisa tu conexión a internet y vuelve a intentarlo.';
export const FALLO_NUESTRO = 'Algo falló de este lado y no alcancé a terminar. Vuelve a intentarlo en un momento.';
function sinDetalle(status) {
  if (status === 413) return 'El archivo pesa demasiado para subirlo.';
  if (status === 429) return 'Hubo demasiados pedidos seguidos. Espera un minuto y vuelve a intentarlo.';
  if (status >= 500) return FALLO_NUESTRO;
  if (status === 404) return 'No encontré lo que buscaba: puede que ya no exista.';
  return 'No pude hacerlo. Vuelve a intentarlo en un momento.';
}

/* cuerpo: un objeto (va como JSON) o un FormData (multipart: el navegador pone el Content-Type con su boundary). */
async function http(metodo, ruta, cuerpo) {
  const form = cuerpo instanceof FormData;
  const headers = cuerpo && !form ? { 'Content-Type': 'application/json' } : {};
  if (metodo !== 'GET' && autorActual) headers['X-Autor'] = cabeceraAutor();
  let r;
  try {
    r = await fetch(ruta, {
      method: metodo,
      headers: Object.keys(headers).length ? headers : undefined,
      body: form ? cuerpo : cuerpo ? JSON.stringify(cuerpo) : undefined
    });
  } catch (e) {
    throw Object.assign(new ErrorApi(SIN_RED, 0), { cause: e });   // la causa, para la consola
  }
  if (!r.ok) {
    let d = null, datos = null;
    try {
      const c = await r.json();
      d = detalle(c);
      if (c?.detail && typeof c.detail === 'object' && !Array.isArray(c.detail)) datos = c.detail;
    } catch { /* cuerpo no JSON */ }
    throw new ErrorApi(d ? `${d}.`.replace(/\.\.$/, '.') : sinDetalle(r.status), r.status, d, datos);
  }
  return r.status === 204 ? null : r.json();
}
const estudio = (metodo, ruta, cuerpo) => http(metodo, '/api/estudio' + ruta, cuerpo);
const cad = (metodo, ruta, cuerpo) => http(metodo, '/api/cad' + ruta, cuerpo);

/* ---------- mock ---------- */

const cache = {};
const estado = { decisiones: {}, adjudicacion: {}, eventos: {}, olvidados: new Set(), consultas: {} };

async function leer(nombre) {
  if (!cache[nombre]) {
    const NO = 'No pude abrir los datos de ejemplo. Vuelve a intentarlo.';
    const r = await fetch(`mock/${nombre}.json`).catch(e => { throw Object.assign(new ErrorApi(NO, 0), { cause: e }); });
    if (!r.ok) throw new ErrorApi(NO, r.status);
    cache[nombre] = await r.json();
  }
  return structuredClone(cache[nombre]);
}

const normalizar = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
const sinonimo = h => ({ texto: h.texto_original, texto_normalizado: normalizar(h.texto_original),
  codigo: h.codigo, partida_nombre: h.partida_nombre });

/* El hallazgo como lo devolvería la API después de las decisiones guardadas (y de los sinónimos olvidados). */
function conDecision(h, id) {
  const e = estado.decisiones[id]?.[h.id] || h.estado;
  const out = { ...h, estado: e };
  if (h.tipo === 'codigo_dudoso') out.sinonimo_aprendido = e === 'confirmada' && h.codigo && !estado.olvidados.has(h.id) ? sinonimo(h) : null;
  return out;
}

/* La auditoría del mock: en memoria, con la misma forma que la de la API. */
function anotar(id, accion, objetivo, antes, despues) {
  (estado.eventos[id] ??= []).push({ fecha: new Date().toISOString().slice(0, 19) + '+00:00', licitacion_id: id, accion,
    objetivo, antes, despues, autor: autorActual || 'sin nombre' });
}

async function licitacionMock(id) {
  const l = await leer('licitacion');
  if (id !== l.id) throw new ErrorApi('No encontré esa licitación: puede que la hayan borrado o que el enlace esté incompleto.', 404);
  return l;
}

/* Fecha de cierre, estado e invitados del mock: en memoria, como la API recién reiniciada (invitados.py). Las fechas van
   en la hora de Chile (-03:00) y la demo cierra en 7 días desde hoy, a las 18:00. */
const ciclos = {}, invitadosM = {};
const CHILE_MS = 3 * 3600e3;
const diaChile = (t = Date.now()) => new Date(t - CHILE_MS).toISOString().slice(0, 10);
const cierreEl = dia => `${dia}T18:00:00-03:00`;
const cicloDe = id => (ciclos[id] ??= { estado: 'abierta', fecha_cierre: cierreEl(diaChile(Date.now() + 7 * 864e5)) });
/* Los invitados guardados (sin su estado, que se calcula con las cotizaciones). */
const invitadosDe = async id => (invitadosM[id] ??= (await leer('invitados')).invitados
  .map(({ estado: _e, oferente_cotizacion: _o, ...i }) => i));
const rutPlano = r => String(r ?? '').toUpperCase().replace(/[^0-9K]/g, '');
/* cotizó si calza con una cotización por nombre, nombre corto o RUT; si no, declinó o sigue invitado. */
function vistaMock(i, cotizaciones) {
  const c = cotizaciones.find(x => [x.oferente, x.oferente_corto].some(n => n && normalizar(n) === normalizar(i.nombre))
    || (i.rut && rutPlano(x.rut) === rutPlano(i.rut)));
  return { ...i, estado: c ? 'cotizó' : i.declino ? 'declinó' : 'invitado', oferente_cotizacion: c?.oferente ?? null };
}
async function listaMock(id) {
  const l = await licitacionMock(id);
  const vistos = (await invitadosDe(id)).map(i => vistaMock(i, l.cotizaciones));
  const invitados = new Set(vistos.map(v => v.oferente_cotizacion).filter(Boolean));
  const n = e => vistos.filter(v => v.estado === e).length;
  return { licitacion_id: id, ...derivarMock(id), invitados: structuredClone(vistos),
    resumen: { total: vistos.length, cotizaron: n('cotizó'), declinaron: n('declinó'), faltan: n('invitado') },
    faltan: vistos.filter(v => v.estado === 'invitado').map(v => v.nombre),
    cotizaron_sin_invitacion: l.cotizaciones.map(c => c.oferente).filter(o => !invitados.has(o)).sort() };
}
function derivarMock(id) {
  const c = cicloDe(id), f = c.fecha_cierre ? Date.parse(c.fecha_cierre) : null;
  return { estado: estado.adjudicacion[id] ? 'adjudicada' : c.estado === 'cerrada' ? 'cerrada' : f != null && f <= Date.now() ? 'vencida' : 'abierta',
    fecha_cierre: c.fecha_cierre, dias_para_cierre: f == null ? null : Math.round((Date.parse(diaChile(f)) - Date.parse(diaChile())) / 864e5) };
}
/* Las claves que suman GET /licitaciones y su detalle. */
const cicloMock = async id => ({ ...derivarMock(id), invitados_pendientes: (await listaMock(id)).resumen.faltan });

const mock = {
  async licitaciones() {
    const { id, nombre, obra, region, comuna, ficticio, n_cotizaciones } = await leer('licitacion');
    return [{ id, nombre, obra, region, comuna, ficticio, n_cotizaciones, adjudicada: !!estado.adjudicacion[id], demo: true, origen: 'ejemplo',
      cotizaciones_por_origen: n_cotizaciones ? { ejemplo: n_cotizaciones } : {}, ...await cicloMock(id) }];
  },
  async getLicitacion(id) {
    const l = await licitacionMock(id);
    return { ...l, adjudicacion: estado.adjudicacion[id] || null, ...await cicloMock(id) };
  },
  async getHallazgos(id) {
    await licitacionMock(id);
    return (await leer('hallazgos')).map(h => conDecision(h, id));
  },
  async decidir(hallazgoId, decision, id, codigo) {
    if (decision !== 'confirmar' && decision !== 'descartar')
      throw new ErrorApi('La decisión tiene que ser confirmar o descartar.', 422);
    if (codigo) throw new ErrorApi('En modo ejemplo no se puede elegir otra partida: para eso hace falta la versión conectada.', 404);
    const h = (await leer('hallazgos')).find(x => x.id === hallazgoId);
    if (!h) throw new ErrorApi('Ese hallazgo ya no está en la licitación.', 404);
    const previo = conDecision(h, id);
    (estado.decisiones[id] ??= {})[hallazgoId] = decision === 'confirmar' ? 'confirmada' : 'descartada';
    estado.olvidados.delete(hallazgoId);   // confirmar de nuevo vuelve a aprender
    const r = conDecision(h, id);
    anotar(id, 'decidir_hallazgo', hallazgoId, { estado: previo.estado }, { estado: r.estado });
    const cod = x => x.sinonimo_aprendido?.codigo ?? null;
    if (h.tipo === 'codigo_dudoso' && cod(previo) !== cod(r))
      anotar(id, 'corregir_codigo', h.texto_original, { codigo: cod(previo) }, { codigo: cod(r) });
    return r;
  },
  async consulta(id, hallazgoId) {
    await licitacionMock(id);
    const h = (await leer('hallazgos')).find(x => x.id === hallazgoId);
    if (!h) throw new ErrorApi('Ese hallazgo ya no está en la licitación.', 404);
    const c = (await leer('consultas'))[hallazgoId];
    if (!c) throw new ErrorApi('Este hallazgo no amerita una consulta al oferente.', 422);
    return c;
  },
  async consultas(id) {
    await licitacionMock(id);
    return Object.values(estado.consultas[id] || {}).map(k => structuredClone(k));
  },
  /* Como la API: guarda lo que se mandó (o el borrador) con canal 'manual'. */
  async marcarConsultaEnviada(id, hallazgoId, asunto, cuerpo) {
    const c = await mock.consulta(id, hallazgoId);   // 404 y 422 como la API
    if (estado.consultas[id]?.[hallazgoId]?.estado === 'respondida')
      throw new ErrorApi('La consulta ya tiene respuesta del oferente: no se reenvía.', 409);
    const h = (await leer('hallazgos')).find(x => x.id === hallazgoId);
    const k = { hallazgo_id: h.id, oferente: h.oferente, tipo: h.tipo, codigo: h.codigo, partida_nombre: h.partida_nombre,
      unidad: h.unidad, estado: 'enviada', asunto: asunto || c.asunto, cuerpo: cuerpo || c.cuerpo,
      enviada_en: new Date().toISOString().slice(0, 19) + '+00:00', canal: 'manual', respuestas: [], ultima_respuesta: null,
      hallazgo_vigente: true };
    (estado.consultas[id] ??= {})[hallazgoId] = k;
    return structuredClone(k);
  },
  async responderConsulta(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se registran respuestas del oferente: para eso hace falta la versión conectada.', 404);
  },
  async getRanking(id, preset) {
    await licitacionMock(id);
    const todos = await leer('ranking');
    if (!todos[preset]) throw new ErrorApi(`No conozco el criterio «${preset}». Elige uno de estos: ${Object.keys(todos).join(', ')}.`, 422);
    return todos[preset];
  },
  cuadro: () => null,
  informe: () => null,
  async adjudicar(id, oferente) {
    const l = await licitacionMock(id);
    if (!l.cotizaciones.some(c => c.oferente === oferente)) throw new ErrorApi(`${oferente} no cotizó en esta licitación.`, 404);
    anotar(id, 'adjudicar', oferente, { oferente: estado.adjudicacion[id]?.oferente ?? null }, { oferente });
    estado.adjudicacion[id] = { licitacion: id, oferente, registrada_en: new Date().toISOString().slice(0, 19) + '+00:00' };
    return { ...estado.adjudicacion[id] };
  },
  async subirCotizacion(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se pueden subir cotizaciones: para eso hace falta la versión conectada.', 404);
  },
  async crearLicitacion() {
    throw new ErrorApi('En modo ejemplo no se pueden crear licitaciones: para eso hace falta la versión conectada.', 404);
  },
  async copiarLicitacion(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se pueden copiar licitaciones: para eso hace falta la versión conectada.', 404);
  },
  async corregirMoneda(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se puede corregir la moneda ni el IVA: para eso hace falta la versión conectada.', 404);
  },
  /* En modo ejemplo no llega correo: la bandeja está vacía y no hay nada que asignar. */
  bandeja: async () => [],
  async asignarCorreo() {
    throw new ErrorApi('En modo ejemplo no llegan correos: para eso hace falta la versión conectada.', 404);
  },
  async reiniciar(id) {
    await licitacionMock(id);
    const antes = { decisiones: Object.keys(estado.decisiones[id] || {}).length, adjudicacion: estado.adjudicacion[id]?.oferente ?? null, cotizaciones_subidas: 0 };
    delete estado.decisiones[id];
    delete estado.adjudicacion[id];
    estado.olvidados.clear();
    anotar(id, 'reiniciar', id, antes, { decisiones: 0, adjudicacion: null, cotizaciones_subidas: 0, borro_cierre: false });
    delete estado.consultas[id];
    delete ciclos[id];
    delete invitadosM[id];
    return { ok: true };
  },
  /* «Reiniciar demo»: la obra del mock es una demo de la carpeta, con un solo punto (como Mirador en la API). */
  async reinicioDemo(id) {
    await licitacionMock(id);
    return { id, disponible: true, tipo: 'demo_incorporada', punto_por_omision: 'inicial',
      puntos: [{ punto: 'inicial', descripcion: 'Como viene la demo: sus cotizaciones, sin decisiones ni adjudicación.' }] };
  },
  async reiniciarDemo(id, punto) {
    await licitacionMock(id);
    if (punto && punto !== 'inicial') throw new ErrorApi(`Punto desconocido para esta obra: ${punto}.`, 422, `Punto desconocido para esta obra: ${punto}`);
    const antes = { decisiones: Object.keys(estado.decisiones[id] || {}).length, adjudicacion: estado.adjudicacion[id]?.oferente ?? null, cotizaciones_subidas: 0 };
    await mock.reiniciar(id);
    return { ok: true, id, punto: 'inicial', tipo: 'demo_incorporada', antes, despues: { decisiones: 0, adjudicacion: null, cotizaciones_subidas: 0 } };
  },
  cadInicio: async () => null,
  /* «Limpiar demo» (toda la demo) no existe en el modo ejemplo: null y el enlace no aparece. */
  demoTotal: async () => null,
  limpiarDemo: async () => null,
  async verificar(vit, lote) {
    const r = await leer('cad/verificar');
    if (lote !== r.lote) throw new ErrorApi(`En modo ejemplo solo está El Quisco (${r.lote}): para ver los demás lotes hace falta la versión conectada.`, 404);
    if (vit !== r.vit) throw new ErrorApi(`En modo ejemplo solo está la VIT ${r.vit}.`, 404);
    return r;
  },
  plano: (vit, lote, regimen, vista) => `mock/cad/${vista}-${regimen}.svg`,
  dxf: () => null,
  cadMatch: () => null,
  cadDetalles: () => null, cadPatio: () => null, cadProyectos: async () => ({ proyectos: [] })
};

/* ---------- API real ---------- */

const enc = encodeURIComponent;
const query = o => new URLSearchParams(o).toString();
const real = {
  licitaciones: () => estudio('GET', '/licitaciones'),
  getLicitacion: id => estudio('GET', `/licitaciones/${enc(id)}`),
  getHallazgos: id => estudio('GET', `/licitaciones/${enc(id)}/hallazgos`),
  decidir: (hallazgoId, decision, id, codigo) =>
    estudio('POST', `/hallazgos/${enc(hallazgoId)}/decision`, { decision, ...(codigo ? { codigo } : {}) }),
  consulta: (id, hallazgoId) => estudio('POST', `/licitaciones/${enc(id)}/hallazgos/${enc(hallazgoId)}/consulta`),
  consultas: id => estudio('GET', `/licitaciones/${enc(id)}/consultas`),
  marcarConsultaEnviada: (id, hallazgoId, asunto, cuerpo) =>
    estudio('POST', `/licitaciones/${enc(id)}/hallazgos/${enc(hallazgoId)}/consulta/enviada`, { asunto, cuerpo }),
  responderConsulta: (id, hallazgoId, respuesta) =>
    estudio('POST', `/licitaciones/${enc(id)}/hallazgos/${enc(hallazgoId)}/consulta/respuesta`, respuesta),
  getRanking: (id, preset) => estudio('GET', `/licitaciones/${enc(id)}/ranking?preset=${enc(preset)}`),
  cuadro: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/cuadro.xlsx?${query({ criterio })}`,
  informe: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/informe.pdf?${query({ criterio })}`,
  adjudicar: (id, oferente, criterio) =>
    estudio('POST', `/licitaciones/${enc(id)}/adjudicacion`, { oferente, ...(criterio ? { criterio } : {}) }),
  reiniciar: id => estudio('POST', `/licitaciones/${enc(id)}/reiniciar`),
  reinicioDemo: id => estudio('GET', `/licitaciones/${enc(id)}/reiniciar-demo`),
  reiniciarDemo: (id, punto) => estudio('POST', `/licitaciones/${enc(id)}/reiniciar-demo`, punto ? { punto } : {}),
  demoTotal: () => estudio('GET', '/demo/reiniciar'),
  limpiarDemo: () => estudio('POST', '/demo/reiniciar', {}),
  subirCotizacion(id, archivo, oferente, rut) {
    const f = new FormData();
    f.append('oferente', oferente);
    if (rut) f.append('rut', rut);
    f.append('archivo', archivo, archivo.name);
    return estudio('POST', `/licitaciones/${enc(id)}/cotizaciones`, f);
  },
  crearLicitacion({ nombre, obra, region }, itemizado) {
    const f = new FormData();
    f.append('nombre', nombre);
    f.append('region', region);
    if (obra) f.append('obra', obra);
    f.append('itemizado', itemizado, itemizado.name);
    return estudio('POST', '/licitaciones', f);
  },
  copiarLicitacion: (id, datos) => estudio('POST', `/licitaciones/${enc(id)}/copiar`, datos),
  corregirMoneda: (id, oferente, cambio) => estudio('POST', `/licitaciones/${enc(id)}/cotizaciones/${enc(oferente)}/normalizacion`, cambio),
  bandeja: () => estudio('GET', '/ingesta/bandeja'),
  asignarCorreo: (id, licitacion_id, oferente) => estudio('POST', `/ingesta/bandeja/${enc(id)}/asignar`, { licitacion_id, oferente }),
  cadInicio: (licitacion, preset, vit) => cad('GET', `/inicio?${query({ licitacion, preset, ...(vit ? { vit } : {}) })}`),
  verificar: (vit, lote, lic) => cad('POST', '/verificar', { vit, lote, regimen: 'ambos', svg: false, isometrico: false, ...lic }),
  plano: (vit, lote, regimen, vista, lic) => `/api/cad/svg?${query({ vit, lote, regimen, vista, ...lic })}`,
  dxf: (vit, lote, regimen, lic) => `/api/cad/dxf?${query({ vit, lote, regimen, ...lic })}`,
  cadMatch: (vit, lote, regimen, lic) => `/api/cad/match?${query({ vit, lote, regimen, ...lic })}`,
  /* La demostración de Cady: los detalles constructivos de un proyecto del paquete de la Hack (página servida por
     cad), el patio de pruebas (mover una vivienda en un lote) y la lista de esos proyectos. */
  cadDetalles: (proyecto, volver) => `/api/cad/detalles?${query({ proyecto, ...(volver ? { volver } : {}) })}`,
  cadPatio: volver => `/api/cad/match${volver ? `?${query({ volver })}` : ''}`,
  cadProyectos: () => cad('GET', '/proyectos')
};

const fuente = MOCK ? mock : real;

export const licitaciones = () => fuente.licitaciones();
export const getLicitacion = id => fuente.getLicitacion(id);
export const getHallazgos = id => fuente.getHallazgos(id);
/* id de la licitación: la API no lo necesita (el id del hallazgo basta); el mock lo usa para guardar.
   codigo: al confirmar una línea dudosa, la partida que eligió la persona (el mock no lo admite: lanza ErrorApi). */
export const decidir = (hallazgoId, decision, id, codigo = null) => fuente.decidir(hallazgoId, decision, id, codigo);
export const consulta = (id, hallazgoId) => fuente.consulta(id, hallazgoId);
/* El ciclo de la consulta: en qué va cada una (para pintarlo al volver o al recargar), «Ya la envié» con el asunto y
   el cuerpo del borrador, y lo que respondió el oferente ({texto, cantidad_corregida?, precio_corregido?,
   adjunta_partida?}). responderConsulta no existe en modo ejemplo: el mock avisa con un error. */
export const consultas = id => fuente.consultas(id);
export const marcarConsultaEnviada = (id, hallazgoId, asunto, cuerpo) => fuente.marcarConsultaEnviada(id, hallazgoId, asunto, cuerpo);
export const responderConsulta = (id, hallazgoId, respuesta) => fuente.responderConsulta(id, hallazgoId, respuesta);
export const getRanking = (id, preset) => fuente.getRanking(id, preset);
/* URL del cuadro comparativo en Excel con ese criterio (para un <a download>); null en modo ejemplo. */
export const cuadro = (id, criterio) => fuente.cuadro(id, criterio);
/* URL del informe de adjudicación en PDF con ese criterio; null en modo ejemplo. */
export const informe = (id, criterio) => fuente.informe(id, criterio);
/* criterio: el preset a la vista en Dell (queda en la adjudicación y en su informe). */
export const adjudicar = (id, oferente, criterio = null) => fuente.adjudicar(id, oferente, criterio);
/* «Reiniciar demo» (reinicio_demo.py): GET {disponible, tipo, punto_por_omision, puntos: [{punto, descripcion}]} dice si la
   obra lo tiene (una obra real: disponible false); POST {punto} la deja en ese punto con el mismo id y devuelve
   {ok, punto, antes, despues} (antes/despues: {decisiones, adjudicacion, cotizaciones_subidas}). 409 si no es de demo,
   422 si el punto no es de esa obra. */
export const reinicioDemo = id => fuente.reinicioDemo(id);
export const reiniciarDemo = (id, punto) => fuente.reiniciarDemo(id, punto);
/* «Limpiar demo» (reinicio_total.py): GET /demo/reiniciar no cambia nada y dice lo que haría el POST:
   {ok, reiniciadas: [{id, nombre, punto, existe?}], borradas: [{id, nombre, origen}], correos_archivados: [{id, licitacion_id}]}
   (punto sin_licitacion: la obra se borra hasta que llegue su correo del guion; existe false: ya no estaba). El POST lo hace
   y devuelve lo mismo con lo hecho; es idempotente y un 500 se puede repetir. En el modo ejemplo, null. */
export const demoTotal = () => fuente.demoTotal();
export const limpiarDemo = () => fuente.limpiarDemo();
/* archivo: un File (el front ya validó extensión y tamaño); rut: '' o ya validado (con dígito verificador) y con
   puntos. Tarda lo que tarda la corrida del agente. */
export const subirCotizacion = (id, archivo, oferente, rut = '') => fuente.subirCotizacion(id, archivo, oferente, rut);
/* datos: {nombre, obra, region} ya limpios; itemizado: un File (el front ya validó extensión y tamaño).
   Devuelve la licitación creada, vacía (su id va en ?obra=). En modo ejemplo no se puede: lanza ErrorApi. */
export const crearLicitacion = (datos, itemizado) => fuente.crearLicitacion(datos, itemizado);
/* Copia la licitación id con datos {nombre, region?}: lo que no va se hereda. Devuelve la copia, vacía (su id va en
   ?obra=). En modo ejemplo no se puede: lanza ErrorApi. */
export const copiarLicitacion = (id, datos) => fuente.copiarLicitacion(id, datos);
/* Corregir la moneda o el IVA con que se leyó la cotización de un oferente (POST …/normalizacion, arriba). cambio: {moneda?, iva?}, solo lo que cambia. */
export const corregirMoneda = (id, oferente, cambio) => fuente.corregirMoneda(id, oferente, cambio);
/* Lo que llegó por correo (Uni): los últimos correos con su estado, y asignar a una licitación y un oferente uno que
   quedó sin_licitacion o con error (devuelve el correo como quedó; tarda lo que la subida). El autor va en X-Autor.
   En modo ejemplo la bandeja está vacía y asignar lanza ErrorApi. */
export const bandeja = () => fuente.bandeja();
export const asignarCorreo = (id, licitacion_id, oferente) => fuente.asignarCorreo(id, licitacion_id, oferente);

/* Cady: lo que calcula el motor no cambia mientras corre la demo. Se guarda la promesa de cada pedido (también
   la que va en camino) y se olvida si falla, para que Reintentar vuelva a pedir. Un /verificar por lote trae
   los dos regímenes: cambiar de régimen o volver a un lote no pide nada. */
const memo = new Map();
function recordar(clave, pedir) {
  if (!memo.has(clave)) memo.set(clave, pedir().catch(e => { memo.delete(clave); throw e; }));
  return memo.get(clave);
}
/* Cómo abre Cady para la licitación con ese criterio; null en modo ejemplo. No se recuerda: la adjudicación puede cambiar. */
export const cadInicio = (licitacion, preset, vit = null) => fuente.cadInicio(licitacion, preset, vit);
/* lic: {licitacion, preset} (lo que dio /inicio) o null (lo de siempre, sin licitación). */
export const verificar = (vit, lote, lic = null) =>
  recordar(`verificar|${vit}|${lote}|${lic?.licitacion ?? ''}|${lic?.preset ?? ''}`, () => fuente.verificar(vit, lote, lic));
/* URL del plano (para un <img>) y del DXF; null si no hay (el mock no trae DXF). */
export const plano = (vit, lote, regimen, vista, lic = null) => fuente.plano(vit, lote, regimen, vista, lic);
export const dxf = (vit, lote, regimen, lic = null) => fuente.dxf(vit, lote, regimen, lic);
/* URL de la página de cruce de cad con lo que Cady tiene a la vista (para un <a target=_blank>); null en modo ejemplo. */
export const cadMatch = (vit, lote, regimen, lic = null) => fuente.cadMatch(vit, lote, regimen, lic);
export const cadDetalles = (proyecto, volver = null) => fuente.cadDetalles(proyecto, volver);
export const cadPatio = (volver = null) => fuente.cadPatio(volver);
export const cadProyectos = () => fuente.cadProyectos();

/* ---------- AutoCAD: el puente local (otro origen; no depende del backend ni del mock) ---------- */

const PUENTE = 'http://127.0.0.1:8765/autocad';
/* Si no hay respuesta en ms (no está, o el navegador lo bloqueó): ErrorApi con status 0. Si responde mal, su error. */
async function puente(metodo, ruta, cuerpo, ms = 3000) {
  let r, j = null;
  try {
    r = await fetch(PUENTE + ruta, { method: metodo, signal: AbortSignal.timeout(ms),
      headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined, body: cuerpo ? JSON.stringify(cuerpo) : undefined });
    j = await r.json();
  } catch {
    if (!r) throw new ErrorApi('AutoCAD no responde.', 0);
  }
  if (!r.ok || !j?.ok) throw new ErrorApi(j?.error || `AutoCAD respondió ${r.status}.`, r.status, j?.error ?? null);
  return j;
}
/* Una pregunta corta: si no contesta en menos de un segundo, se da por que no está. */
export const autocadEstado = (ms = 800) => puente('GET', '/estado', undefined, ms);
/* Desde una página publicada (https), Chrome pregunta antes de dejarla hablar con 127.0.0.1 («acceso a la red local»),
   y mientras la persona no contesta la llamada queda esperando: el sondeo corto se rinde antes. Esto dice en qué está ese
   permiso: 'granted', 'prompt' o 'denied'; null si el navegador no lo sabe o la página ya corre en este computador. */
export async function autocadPermiso() {
  if (!navigator.permissions?.query || /^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname)) return null;
  for (const name of ['loopback-network', 'local-network-access', 'local-network']) {
    try { return (await navigator.permissions.query({ name })).state; } catch { /* este navegador no conoce ese nombre */ }
  }
  return null;
}
/* Deja el puente como recién encendido: descarta lo que esperaba, olvida la última lámina y suelta AutoCAD. */
export const autocadReiniciar = () => puente('POST', '/reiniciar', {});
/* El enlace del puente (GET /autocad/abrir, cad/autocad/LEEME.md «El enlace»): la misma lámina, como dirección para un <a>.
   Deja la lámina en AutoCAD esté como esté (escuchando, abierto o cerrado) y su página ofrece volver a «volver». */
export function autocadEnlace(vit, lote, regimen, { licitacion, preset, volver } = {}) {
  const q = new URLSearchParams({ vit, lote, regimen });
  if (licitacion) q.set('licitacion', licitacion);
  if (preset) q.set('preset', preset);
  if (volver) q.set('volver', volver);
  return `${PUENTE}/abrir?${q}`;
}
