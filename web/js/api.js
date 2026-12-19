/* Capa de datos. El resto del front no sabe si habla con la API o con el mock.
   Por defecto llama a /api/estudio/... (FastAPI: estudio/src/nextbrick_estudio/api.py) y a /api/cad/...
   (cad/src/nextbrick_cad/api.py). Con ?mock=1 en la URL lee ./mock/*.json (respuestas reales capturadas
   del backend recién reiniciado) y guarda decisiones, adjudicación y sinónimos en memoria. Nunca cae al mock solo.

   Contrato (forma de respuestas.py; el mock tiene exactamente la misma):

   GET  /licitaciones  →  [{id, nombre, obra, region, comuna, ficticio, n_cotizaciones, adjudicada, demo,
                            partidas, partidas_dudosas, especialidad, criterio_mandante, creada_en}]
     las que se pueden elegir en la cabecera: primero las demo (demo: true), luego las creadas desde la web
     (demo: false; partidas y partidas_dudosas son las de su itemizado). El mock trae solo la suya
   POST /licitaciones  multipart: nombre (3 a 120 caracteres), region ('01'…'16'), itemizado (xlsx o csv, hasta 4 MB)
                       y opcionales obra (hasta 120), especialidad y criterio_mandante (se guardan; hoy nada los usa)
     201 {id, nombre, obra, region, demo: false, partidas, partidas_dudosas, n_cotizaciones: 0, archivo_itemizado,
          itemizado: [{fila, texto, codigo, partida, unidad, cantidad, …}], dudosas: [{fila, texto, …}],
          precios: {con_historico, sin_historico, con_referencia_publica, nota}}
     Lee y ordena el itemizado sin modelo (es rápido); las cotizaciones se suman después con POST …/cotizaciones.
     400 (campo inválido o falta el itemizado), 413 (más de 4 MB), 422 (no trae un itemizado legible),
     409 (tope de licitaciones creadas), 429 (más de 5 por minuto por IP)
   DELETE /licitaciones/{id}  →  {ok: true, id}   borra una creada desde la web con todo lo suyo; 403 si es demo
   POST /licitaciones/{id}/copiar {nombre, obra?, region?, especialidad?, criterio_mandante?}  →  201 lo mismo que
     POST /licitaciones más {copiada_de, presupuesto_copiado}. Lo que no se manda se hereda de la original (demo o creada).
     Copia el itemizado y el presupuesto cargado; no copia cotizaciones, decisiones, adjudicación, consultas ni corridas.
     400 (campo inválido), 404 (la original no existe), 409 (tope de creadas), 429 (comparte el límite de crear)
   GET  /licitaciones/{id}/novedades?desde=ISO  →  {novedades: [{fecha, tipo, titulo, detalle, enlace}], hasta, no_vistas}
     lo que pasó después de desde (sin desde: todo), de la más antigua a la más nueva. tipo: licitacion_creada |
     cotizacion_recibida | corrida_agente | consulta_enviada | consulta_respondida | adjudicacion | cierre; titulo y
     detalle vienen listos para personas. hasta: la fecha de la última (null si no hay ninguna): el próximo desde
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
     de condiciones en una nota de su fila (condiciones.js); el texto es del backend y no se muestra tal cual
   GET  /licitaciones/{id}/condiciones  →  lo que pide cada oferente además del precio (Compi; la escena es condiciones.js)
     {licitacion, plazo_estudio_dias, adjudicacion_probable: 'aaaa-mm-dd' | null,
      umbrales: {validez_minima_dias, anticipo_maximo_pct}, nota,
      oferentes: [{oferente, oferente_corto, leidas (false: no se encontraron condiciones en su cotización),
                   plazo_dias, anticipo_pct, retencion_pct, garantia_pct: Dato (número; % o días),
                   forma_pago: Dato (texto), reajuste: Dato ('UF' | 'IPC' | 'ninguno' | texto), iva_incluido: Dato (bool),
                   validez: null | {dias: null | n, vence_el: 'aaaa-mm-dd' | null, texto, fuente},
                   exclusiones: [{texto, codigos, pide_el_itemizado: [codigo], interpretado_por, fuente}],
                   exclusiones_texto: [{texto, fuente}]   prosa que no se supo leer como exclusión
                   interpretado_por: null | codigo | modelo | texto, hallazgos: [{id, tipo}]   sus hallazgos de condiciones}]}
     Dato: null (la cotización no lo dice) | {valor, texto: lo que escribió el oferente, fuente: {archivo, hoja, fila}}.
     Solo lectura; 404 si la licitación no existe. El mock la trae (mock/condiciones.json, capturada de la API)
   GET  /licitaciones/{id}/cuadro.xlsx?criterio=precio|equilibrado|cumplimiento  →  descarga del cuadro comparativo
                   vs_presupuesto: null | {diferencia_clp, diferencia_pct, diferencia_ajustado_clp, diferencia_ajustado_pct},
                   alertas_comerciales: [{tipo, texto, impacto: alto|medio|bajo, puntos}]}]}
     integral pondera además el criterio condiciones (pesos.condiciones): las condiciones comerciales (anticipo, plazo,
     validez, retención y garantía, exclusiones) y el desvío contra el presupuesto. alertas_comerciales viene en todo
     preset; sus puntos (0 a 100) restan solo cuando el preset pondera condiciones (hoy, integral). texto, listo para personas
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
   Paso 11, cierre del contrato (estudio/src/nextbrick_estudio/cierre.py y cierre_api.py):
   POST /licitaciones/{id}/cierre {monto_final_clp (> 0), fecha_termino ('aaaa-mm-dd', no futura), atraso_dias (0 a 3650),
                                   aumentos: [{partida_codigo: null | código del contrato, descripcion, monto_clp, motivo}],
                                   ppc? (0 a 100: el % del plan semanal que cumplía; null si no se sabe), nota?}
     {aumento_obra_pct, cierre: {oferente, monto_adjudicado_clp, monto_final_clp, fecha_termino, atraso_dias, aumentos, nota,
                                 autor, registrado_en, uf: {valor_clp, fecha, aproximada}, avisos: [texto], n_precios,
                                 reemplaza_cierre_previo},
      ficha_antes | ficha_despues: {oferente, rut, ppc, sin_historia, destaca, contratos: [{obra, aumento_pct, atraso_dias,
                                    partidas_con_aumento}], indicadores: [{clave, pilar, puntaje 0–1, explicacion}]},
      precios_agregados: [{codigo, unidad, cantidad, pu_clp, pu_final_clp, aumento_clp, precio_uf, fecha, uf_aproximada}]}
     destaca: la ficha pasa a ser hallazgo en la próxima licitación. Cerrar de nuevo reemplaza el cierre anterior.
     409 (no está adjudicada), 400 (fecha futura, partida que no es del contrato), 422 (validación)
   GET  /licitaciones/{id}/cierre  →  lo mismo, sin reemplaza_cierre_previo; 404 si aún no tiene cierre.
     «Repetir la llegada» (POST …/reiniciar) lo borra, con lo que sumó a la ficha y al histórico.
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
   GET  /licitaciones/{id}/presupuesto  →  {partidas: [{codigo, partida, unidad, oferentes: [{oferente, estado: 'partida'|'global'|…}]}], …}
     partidas: las del itemizado de la licitación. El front la usa para las partidas con precio del adjudicado
     (partidasContrato), que son las del cierre, y para las que Uni ofrece al corregir una línea dudosa (partidasLicitacion).
   GET  /catalogo  →  {partidas: [{codigo, nombre, unidad, especialidad, …}], total, …}: el catálogo NextBrick; el front lo
     usa para las opciones de una línea dudosa del itemizado mismo (partidasCatalogo). POST …/decision valida codigo contra él.
   GET  /licitaciones/{id}/presupuesto  →  el presupuesto del estudio contra las ofertas (estudio/…/presupuesto.py):
     {total, origen: 'cargado'|'itemizado'|'demo_ficticio'|'mixto'|null, ficticio, partidas_con_presupuesto, partidas_itemizado,
      cargado: null | {archivo, autor, cargado_en}, notas: [texto], umbral_alerta_pct,
      oferentes: [{oferente, oferente_corto, ofertado, ajustado, vs_presupuesto, vs_presupuesto_ajustado}]   vs: null | {diferencia_clp, diferencia_pct}
      partidas: [{codigo, partida, unidad, cantidad, pu_estimado_clp, total_estimado_clp, origen, ficticio,
                  oferentes: [{oferente, oferente_corto, estado: 'partida'|'global'|'dudosa'|'no_cotizo', pu_clp, total_clp, desviacion_pct}]}],
      alertas_presupuesto: [{codigo, partida, n_oferentes, desviacion_min_pct, …}]}   partidas donde TODOS se pasan del umbral
     Lo cargado manda partida por partida; la base es la columna P.U. del itemizado (creadas) o un ficticio (demo). Billi
     (presupuesto.js) solo compara contra el de la persona (cargado, itemizado o mixto), nunca contra el ficticio. También da
     las partidas con precio del adjudicado (partidasContrato), que son las del cierre. GET /licitaciones/{id} trae el
     resumen {total, origen, ficticio} en `presupuesto`, y GET …/ranking trae vs_presupuesto por oferente.
   PUT  /licitaciones/{id}/presupuesto  multipart: archivo (xlsx o csv: código o descripción y «P.U. presupuesto», en $ o UF)
     o JSON [{codigo, pu_estimado_clp}]: reemplaza lo cargado; [] lo quita (vuelve a la base).
     → lo mismo que GET más {partidas_cargadas, ignoradas: [{fila, texto, codigo?, motivo}]}
     400 (falta el archivo, extensión), 413, 422 (no trae precios para partidas del itemizado), 429 (más de 5 por minuto), 503.
     «Repetir la llegada» (POST …/reiniciar) lo borra.
   Respaldo de una licitación completa (estudio/…/respaldo.py y api_respaldo.py):
   GET  /licitaciones/{id}/respaldo  →  {formato: 'nextbrick-respaldo', version: 1, generado_en, licitacion: {id, nombre, demo,
     definicion}, secciones: {cotizaciones_subidas, normalizaciones, versiones_y_rondas, sinonimos, decisiones, consultas_guardadas,
     consultas_oferente, presupuesto, adjudicacion, cierre, ciclo_e_invitados, corrida_agente, auditoria}}; va en un <a download>.
   POST /licitaciones/respaldo?sobre_demo=1 | ?reemplazar=1  cuerpo: ese JSON. El destino lo dice el archivo (licitacion.id): una
     demo se reinicia y carga la copia encima (sobre_demo); una creada vuelve con su mismo id (reemplazar: borra la que hubiera).
     201 {ok, id, origen, modo, secciones: {nombre: cuántos}, secciones_ignoradas}
     400 (no es un respaldo), 409 (demo sin sobre_demo, reemplazar sobre una demo), 413 (más de 5 MB), 422 (versión o datos), 429.
   Presupuesto y respaldo no están en el mock: presupuesto() y respaldo() dan null (no se ofrecen) y cargar o recuperar avisan.
   GET  /licitaciones/{id}/agente  →  última corrida del agente (404 si no hay); POST …?nueva=1 corre otra (~40 s). Se muestra en el panel de cada integrante, la pregunta del hallazgo y el párrafo de Dell (app.js + bitacora-frases.js)
     {corrida_id, creada_en, duracion_s, modo: modelo | guion, aviso_modelo (el modelo falló y corrió el guion), terminado_por:
      terminar | error_modelo | max_iteraciones | sin_terminar, alcance: licitacion | 'cotizacion:{oferente}' (la que la gatilló),
      pasos: [{n, personaje, herramienta, argumentos, pensamiento_corto, resultado_resumido, resultado}], preguntas: [{hallazgo_id,
      pregunta, personaje, estado}], resumen, recomendacion, …}   el agente no tiene herramientas para decidir, adjudicar ni enviar
     canal: subida (web) | correo | manual (POST …/agente) | null (las antiguas).
   GET  /licitaciones/{id}/corridas?limite=20  →  {total, corridas: [{corrida_id, creada_en, duracion_s, modo, alcance, canal,
     terminado_por, resumen, recomendacion, n_pasos, n_preguntas}]}, la más reciente primero. Reiniciar las borra.
   GET  /licitaciones/{id}/corridas/{corrida_id}  →  la corrida completa, como GET …/agente (404 si no es de ahí).
   «Lo que hice solo» (bitacora.js) arma las revisiones con bitacora(): la última, la lista y la auditoría (de ella sale
   solo quién subió la cotización: subir_cotizacion justo antes del correr_agente de esa corrida).

   A quién se invitó y el plazo (estudio/src/nextbrick_estudio/invitados.py y api_invitados.py; la escena es invitados.js):
   GET /licitaciones y GET /licitaciones/{id} traen además {estado: abierta | vencida | cerrada | adjudicada,
     fecha_cierre: ISO en -03:00 | null, dias_para_cierre: días de calendario (0 hoy, negativo pasó) | null,
     invitados_pendientes}. vencida: pasó la fecha y nadie la cerró (todavía recibe). Las demo parten con cierre en 7 días.
   PATCH /licitaciones/{id} {fecha_cierre?: 'aaaa-mm-dd' (cierra a las 18:00 de Chile) | null, estado?: abierta | cerrada}
     →  el detalle de la licitación. 422 (fecha o estado inválidos)
   Con la licitación cerrada o adjudicada, POST …/cotizaciones responde 409 (vencida todavía acepta).
   GET  /licitaciones/{id}/invitados  →  {estado, fecha_cierre, dias_para_cierre,
     invitados: [{id, nombre, rut, contacto, invitado_en, declino: null | {motivo, registrado_en}, recordatorios,
                  ultimo_recordatorio, ficticio, estado: invitado | cotizó | declinó, oferente_cotizacion}],
     resumen: {total, cotizaron, declinaron, faltan}, faltan: [nombre], cotizaron_sin_invitacion: [oferente]}
     cotizó calza por nombre, nombre corto o RUT. Las demo traen a los que cotizaron más uno ficticio que falta.
   POST /licitaciones/{id}/invitados [{nombre (2 a 120), rut?, contacto? (hasta 200)}]  →  201 lo mismo que GET más
     {agregados: [id], repetidos: [nombre]} (mismo nombre o RUT: no se duplica). 422, 429 (10 por minuto por IP)
   POST /licitaciones/{id}/invitados/{iid}/declino  →  el invitado con estado declinó (sin cuerpo: «Sin motivo informado»)
   DELETE /licitaciones/{id}/invitados/{iid}  →  {ok, id}
   POST /licitaciones/{id}/invitados/{iid}/recordatorio  →  borrador, no envía nada: {invitado_id, oferente, para, asunto,
     cuerpo, generado_por: plantilla | modelo, fecha_cierre, dias_para_cierre, enviado: false, registrado_en, recordatorios}
     queda como ultimo_recordatorio del invitado. 409 (cerrada, adjudicada, o ya cotizó o declinó), 429 (10 por minuto)
   El mock guarda en memoria la fecha, el estado y los invitados (parte de mock/invitados.json, con cierre en 7 días desde
   hoy); el recordatorio necesita la API (lo redacta el modelo o la plantilla del backend).

   Versiones de una cotización, ronda de mejor oferta y moneda/IVA a mano (estudio/src/nextbrick_estudio/api_versiones.py,
   versiones.py, rondas.py y api_normalizacion.py; el front: versiones.js y rondas.js). El oferente va en la ruta por su
   nombre (sin importar mayúsculas ni tildes) o su nombre corto. Las que escriben dejan un evento en la auditoría.
   GET  /licitaciones/{id}/cotizaciones/{oferente}/versiones  →  {licitacion_id, oferente, vigente,
          versiones: [{numero, origen: 'subida'|'correo'|'demo', ronda, creado_en, archivo, fuera_de_plazo, neto_ofertado,
                       total_declarado, partidas, vigente}]}   404 si el oferente no cotizó
   GET  …/versiones/diff?de=&a=  (por omisión la vigente contra la anterior; el front manda las dos)  →
          {oferente, de: {numero, origen, ronda, creado_en, archivo, neto_ofertado}, a: {…},
           total: {de, a, diferencia_clp (a − de), diferencia_pct}, resumen: {agregadas, quitadas, modificadas, sin_cambio},
           partidas: [{codigo, partida, descripcion, unidad, cambio: 'agregada'|'quitada'|'modificada', cantidad_de, cantidad_a,
                       diferencia_cantidad, pu_de, pu_a, diferencia_pu_pct, total_de, total_a, diferencia_total_clp}],
           hallazgos: {resueltos: [{id, tipo, codigo, partida, texto_original, diferencia_clp}], aparecidos: […],
                       se_mantienen, aviso?}}   404 si falta una versión (o hay una sola)
   POST …/versiones/{n}/vigente  →  lo mismo que GET …/versiones más vigente_anterior. 409 si está adjudicada. Recalcula hallazgos y ranking
   GET  /licitaciones/{id}/rondas  →  [Ronda]
     Ronda: {numero, estado: 'abierta'|'cerrada', oferentes: [nombre], fecha_limite: 'aaaa-mm-dd', nota, preset, abierta_en,
             cerrada_en, ranking_antes: [{oferente, posicion, puntaje, ofertado, ajustado, version}], ranking_despues,
             solicitud: {asunto, cuerpo, generado_por: 'plantilla'|'modelo', aviso_modelo},
             respuestas: [{oferente, version, creado_en, fuera_de_plazo}],
             resultado: null | {oferentes: [{oferente, respondio, posicion_antes, posicion_despues, ofertado_antes,
                                 ofertado_despues, version_antes, version_despues, ahorro_clp}], ahorro_total_clp,
                                mejor_oferta_antes_clp, mejor_oferta_despues_clp, ahorro_mejor_oferta_clp,
                                lider_antes, lider_despues, respondieron, invitados}}
     Mientras una está abierta, lo que suben sus oferentes queda como versión de esa ronda.
   POST /licitaciones/{id}/rondas {fecha_limite: 'aaaa-mm-dd', oferentes?, preset?, nota?}  →  la Ronda abierta, con el
     borrador de la solicitud (no envía nada). Sin oferentes, los 3 primeros con el criterio del mandante.
     400 (fecha pasada o inválida, oferente que no cotizó), 409 (ya hay una abierta), 429 (más de 10 por minuto)
   POST …/rondas/{n}/cerrar  →  la Ronda cerrada, con ranking_despues y resultado. 409 si ya estaba cerrada
   POST /licitaciones/{id}/cotizaciones/{oferente}/normalizacion {moneda?: 'CLP'|'UF', iva?: 'incluido'|'neto'|'exento'|
     'desconocido'}  →  la cotización como en GET /licitaciones/{id} (moneda_original, iva_original, factor_aplicado,
     uf_usada, normalizacion_manual, neto_ofertado…). La vuelve a llevar a neto en CLP y recalcula hallazgos y ranking.
     422 si no viene ninguna. El hallazgo iva_o_moneda trae lo mismo en moneda_iva.
   El mock no tiene versiones ni rondas (versiones() y rondas() dan null: no se ofrecen) y lo que escribe avisa con un error.

   Quién decidió qué (estudio/src/nextbrick_estudio/auditoria.py y api_auditoria.py):
   GET  /licitaciones/{id}/auditoria  →  [{fecha, licitacion_id, accion, objetivo, antes, despues, autor}], del más antiguo
     al más reciente. accion / objetivo / antes → despues:
       decidir_hallazgo   id del hallazgo / {estado} → {estado}
       corregir_codigo    texto_original de la partida dudosa / {codigo} → {codigo}   (va justo después de su decidir_hallazgo:
                          confirmar aprende el sinónimo, descartar lo olvida)
       adjudicar          oferente / {oferente: el adjudicado antes o null} → {oferente}
       reiniciar          id / {decisiones, adjudicacion, cotizaciones_subidas} → lo mismo en cero, más borro_cierre y, si
                          borró un cierre, cierre_oferente y aumento_obra_pct. La auditoría no se borra
       subir_cotizacion   oferente / {reemplazada} → {archivo, partidas_leidas, hallazgos_nuevos: n}
       correr_agente      corrida_id / null → {corrida_id, modo}   (solo corridas nuevas; tras una subida va justo después)
     agregar_sinonimo y borrar_sinonimo quedan con licitacion_id null: no salen aquí (sí en GET /auditoria, la global).
   Todo POST/DELETE manda el autor en la cabecera X-Autor (ver http()); sin él, la API anota «sin nombre».
   GET  /sinonimos  →  {aprendidos: [{id, texto_normalizado, codigo, partida_nombre, autor, creado_en, usos, origen}],
                        catalogo: [{texto_normalizado, codigo, partida_nombre, usos, origen}]}
   DELETE /sinonimos/{id}  →  {ok, id, texto_normalizado, codigo}   olvida un aprendido (404 si no existe o es de catálogo).
     El hallazgo sigue confirmado, pero su sinonimo_aprendido pasa a null.
   POST /sinonimos {texto (hasta 200), codigo}  →  201 {id, texto_normalizado, texto_original, codigo, partida_nombre, autor,
     creado_en, usos, origen: 'aprendido', licitacion_origen: null}   «Enseñarle uno» (catalogo.js): desde ahora ese texto se
     lleva a ese código al leer las cotizaciones que se suben. Si el texto ya llevaba a otro código, lo reemplaza. 422 (texto
     vacío o largo, código que no está en el catálogo)

   El catálogo de partidas (las que conoce Uni; estudio/src/nextbrick_estudio/catalogo.py y api_catalogo.py):
   GET  /catalogo  →  {partidas: [{codigo, nombre, unidad, especialidad, origen: 'base'|'agregada', n_sinonimos, tiene_historico,
                                   referencia_publica, autor, actualizado_en}], total, especialidades, unidades_validas, persistencia}
     acepta ?especialidad=&q=; el front lo pide entero (son unas decenas) y filtra al escribir. persistencia 'memoria': los
     cambios duran lo que dure la API. Las licitaciones demo se leen con el catálogo base: los cambios no las tocan
   POST   /catalogo {nombre (hasta 120), unidad (de unidades_validas), especialidad}  →  201 la partida, con su código generado
     (NB-<ESP>-<MAT>-<NNN>). 409 (código repetido), 422 (dato inválido)
   PATCH  /catalogo/{codigo} {nombre?, unidad?}  →  la partida. Las base solo cambian el nombre visible (403 si se les cambia la
     unidad); una agregada que ya se usa no cambia de unidad (409, detail {mensaje, usos}). 404, 422
   DELETE /catalogo/{codigo}  →  {ok, codigo, sinonimos_borrados}   solo las agregadas sin uso (borra sus sinónimos aprendidos).
     403 (es base), 404, 409 (se usa: detail {mensaje, usos: {lineas: [{licitacion_id, lineas}], itemizados: [id], historico: n}})
   Las escrituras: hasta 10 por minuto por IP (429) y 503 si no se pudo guardar. En modo ejemplo no hay catálogo: no se ofrece.

   Errores: {detail} con 404 (no existe) o 422 (preset, decisión o consulta inválida). El detail de un 422 viene en español,
   listo para personas (y errores con el detalle de cada campo): el front lo muestra tal cual.

   Histórico de la empresa (la memoria de Billi y Archi: estudio/src/nextbrick_estudio/historico_api.py). Hoy es de
   demostración (ficticio); la empresa puede cargar el suyo. Es de toda la API, no de una licitación: «Repetir la llegada»
   (POST …/reiniciar) no lo toca. Cargarlo o borrarlo recalcula los hallazgos (p. ej. uno de precio nuevo).

   POST /historico/precios?modo=sumar|reemplazar      multipart: archivo (xlsx o csv, hasta 4 MB)
     {modo, filas_leidas, filas_cargadas, precios_nuevos, n_filas_dudosas,
      filas_dudosas: [{fila, hoja, texto, motivo, codigo_sugerido}]   motivo: texto para personas, puede cambiar
      codigos_nuevos_cubiertos: [{codigo, region, partida_nombre, registros}]   los que ahora alcanzan historia suficiente
      uf_aproximada, uf_usada: {valor_clp, fecha, ficticio}}
     sumar agrega sin duplicar; reemplazar deja solo este archivo (sin la demo ni lo cargado antes)
   POST /historico/proveedores?modo=sumar|reemplazar  multipart: archivo
     {modo, filas_leidas, filas_cargadas, n_filas_dudosas, filas_dudosas, proveedores: [{rut, nombre, contratos, ppc, nuevo}]}
   GET  /historico
     {persistencia, min_registros_historia,
      precios: {modo, demo, cargados, vigentes, uf_aproximada,
                por_codigo_region: [{codigo, region, partida_nombre, demo, cargados, total, suficiente}]},
      proveedores: {modo, demo, cargados, lista: [{rut, nombre, contratos, ppc, origen: demo | cargado | demo+cargado}]}}
   DELETE /historico/cargado  →  {ok, precios_borrados, proveedores_borrados}   vuelve a la demo
     Errores: 400 (modo, archivo o encabezados), 413, 422 (ilegible; si ninguna fila sirvió, detail es un objeto
     {mensaje, filas_leidas, filas_dudosas}: llega en ErrorApi.datos), 429 (más de 5 escrituras por minuto), 503.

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
   POST /api/cad/comparar {vit, regimen, licitacion?, preset?}  →  {filas: [{lote, nombre, comuna, semaforo, veredicto,
     fuera_de_region, …}]}: todos los lotes, de todas las regiones. Cady lo pide solo si ningún lote de la región sirve
     para la vivienda elegida, para decir dónde sí (el mock no lo trae: null).
   GET  /api/cad/vit    →  [{id, nombre, fabricante, pisos, altura_total_m, unidades, huella_m, ficticio}]
     (Cady ofrece elegir la vivienda si hay más de una; el mock deja solo la que sabe verificar)
   GET  /api/cad/lotes  →  [{id, nombre, comuna, zona, ficticio, historia}]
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
   El mock de cad (mock/cad/) tiene la misma forma, recortada a lo que usa la escena, y solo un lote.

   Cady y AutoCAD: el puente local (cad/autocad/puente.py; contrato completo en cad/autocad/LEEME.md). Es otro origen,
   http://127.0.0.1:8765, y solo existe en el computador que tiene AutoCAD abierto: no pasa por la API y es igual con
   ?mock=1. Si no responde (no está, o el navegador bloquea https → http://127.0.0.1, como Safari), Cady no lo ofrece.

   GET  /autocad/estado  →  {ok, puente, autocad_cargado, ultimo: null | {vit, lote, regimen, veredicto, veredicto_txt, hora,
                             accion, no_cumple, linea, cambio, movimiento}, modo: 'manual'|'teclas'|'un_clic', escuchando,
                             estado_autocad?: 'cerrado'|'abierto_sin_nextbrick'|'cargado'|'escuchando', version_puente?, …}
     linea, cambio y movimiento («4 m a la izquierda»): solo tras mover la casa (NBMUEVE); si no, null. Desde la 1.4.
     modo 'teclas' es «dibuja y suelta»: el puente dibuja y AutoCAD queda libre (nunca escuchando).
     Un puente sin estado_autocad es de la versión anterior: no tiene /autocad/abrir y se usa /autocad/dibujar.
   POST /autocad/abrir {vit, lote, regimen}  →  {ok, pendiente_id, estado_autocad, instruccion, un_clic?, paso?, paso_txt?,
                             accion: 'abierto' (abrió AutoCAD con la lámina ya dibujada) | 'error_al_abrir' (no pudo
                             abrirlo) | 'pendiente' (AutoCAD lo dibuja con NBRUN o solo, si escucha) | 'un_clic' (el puente
                             carga NextBrick, lo dibuja y deja AutoCAD escuchando; los pasos van en /pendiente)}
   POST /autocad/dibujar {vit, lote, regimen}  →  {ok, pendiente_id, modo, instruccion}   (el puente anterior)
     instruccion: lo que hay que hacer en AutoCAD («Escribe NBRUN en AutoCAD»), o que ya lo toma solo (NBESCUCHA)
   POST /autocad/verificar, /autocad/mover  →  igual que dibujar, con la casa tal como quedó dibujada (el front no los usa)
   GET  /autocad/pendiente/{id}  →  {ok, id, estado: 'pendiente'|'dibujado'|'error', resultado, error, paso?, paso_txt?,
                             paso_fallido?, pasos?: [{id, estado: hecho|en_curso|error|pendiente|omitido}], modo?, escuchando?}
     paso (modo un clic): 'abriendo'|'cargando'|'dibujando'|'escuchando'|'dibujado'|'error'|'esperando'
     Desde la 1.4 (version_puente en /estado): paso_fallido dice qué paso falló, pasos en cuál va y escuchando si AutoCAD
     quedó atento; antes, solo el texto de paso_txt. En dibuja y suelta, pasos nunca trae 'escuchando'.

   Errores: {ok: false, error} con 400 (id fuera del catálogo), 403 (origen no permitido), 404 (pedido desconocido: el
   puente se reinició). */

const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
export const MOCK = params.get('mock') === '1';

/* Error con mensaje para personas. status: código HTTP (0 si no hubo respuesta).
   detalle: el detail que mandó el backend (null si la respuesta no lo traía, p. ej. un 413 de Vercel).
   datos: el detail cuando es un objeto (p. ej. {mensaje, filas_dudosas} al cargar un histórico sin filas válidas). */
export class ErrorApi extends Error {
  constructor(mensaje, status, detalle = null, datos = null) { super(mensaje); this.name = 'ErrorApi'; this.status = status; this.detalle = detalle; this.datos = datos; }
}

function detalle(cuerpo) {
  const d = cuerpo?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return 'Faltan datos o alguno no es válido. Revisa lo que escribiste y vuelve a intentarlo';   // la lista de FastAPI, en inglés
  if (typeof d?.mensaje === 'string') return d.mensaje;
  /* Jerga («módulo», «la API»), pero cady.mjs lo comprueba tal cual: se cambia junto con ese recorrido (rama de Cady). */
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

/* Lo que da GET …/corridas de una corrida completa (para el mock). */
const resumenCorrida = c => ({ corrida_id: c.corrida_id, creada_en: c.creada_en, duracion_s: c.duracion_s, modo: c.modo, alcance: c.alcance,
  canal: c.canal ?? null, terminado_por: c.terminado_por, resumen: c.resumen, recomendacion: c.recomendacion,
  n_pasos: (c.pasos || []).length, n_preguntas: (c.preguntas || []).length });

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
async function invitadoMock(id, iid) {
  const i = (await invitadosDe(id)).find(x => x.id === iid);
  if (!i) throw new ErrorApi('Ese invitado ya no está en la licitación.', 404);
  return i;
}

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
  /* El ranking del mock es el capturado sin decisiones: no recalcula al descartar cantidades. */
  async condiciones(id) { await licitacionMock(id); return leer('condiciones'); },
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
  /* En modo ejemplo no hay historia de la licitación: no hay novedades que contar. */
  novedades: async () => null,
  async borrarLicitacion(id) {
    await licitacionMock(id);
    throw new ErrorApi('Esta es una licitación de ejemplo: no se puede borrar.', 403);
  },
  async cierre(id) {
    await licitacionMock(id);
    throw new ErrorApi('Esta licitación aún no tiene cierre de contrato.', 404);
  },
  async cerrarContrato(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se puede cerrar el contrato: para eso hace falta la versión conectada.', 404);
  },
  async partidasContrato(id) { await licitacionMock(id); return []; },
  /* Sin presupuesto ni respaldos en modo ejemplo: no se ofrecen, y si se piden, avisan. */
  presupuesto: async () => null,
  async cargarPresupuesto(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se puede cargar el presupuesto: para eso hace falta la versión conectada.', 404);
  },
  async quitarPresupuesto(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se puede quitar el presupuesto: para eso hace falta la versión conectada.', 404);
  },
  respaldo: () => null,
  async restaurarRespaldo() {
    throw new ErrorApi('En modo ejemplo no se pueden recuperar copias: para eso hace falta la versión conectada.', 404);
  },
  /* Sin historia de subidas ni rondas: null (no se ofrecen); lo que escribe avisa que necesita la API. */
  versiones: async () => null,
  async diffVersiones(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no hay versiones que comparar: para eso hace falta la versión conectada.', 404);
  },
  async volverVersion(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se puede volver a otra versión: para eso hace falta la versión conectada.', 404);
  },
  rondas: async () => null,
  async abrirRonda(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se pueden abrir rondas de mejor oferta: para eso hace falta la versión conectada.', 404);
  },
  async cerrarRonda(id) {
    await licitacionMock(id);
    throw new ErrorApi('En modo ejemplo no se pueden cerrar rondas de mejor oferta: para eso hace falta la versión conectada.', 404);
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
  /* Sin el itemizado ni el catálogo en el mock: Uni no ofrece elegir otra partida (null). */
  async partidasLicitacion(id) { await licitacionMock(id); return null; },
  partidasCatalogo: async () => null,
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
  async auditoria(id) { await licitacionMock(id); return structuredClone(estado.eventos[id] || []); },
  /* Lo aprendido son las partidas dudosas confirmadas (y no olvidadas). El mock no trae el catálogo. */
  async sinonimos() {
    const hs = await leer('hallazgos'), id = (await leer('licitacion')).id;
    const aprendidos = hs.map(h => conDecision(h, id)).filter(h => h.sinonimo_aprendido).map(h => {
      const { texto_normalizado, codigo, partida_nombre } = h.sinonimo_aprendido;
      const e = (estado.eventos[id] || []).findLast(x => x.accion === 'corregir_codigo' && x.objetivo === h.texto_original);
      return { id: h.id, texto_normalizado, codigo, partida_nombre, autor: e?.autor || 'sin nombre', creado_en: e?.fecha || null,
        usos: 1, origen: 'aprendido' };
    });
    return { aprendidos, catalogo: [] };
  },
  async olvidarSinonimo(sid) {
    const h = (await leer('hallazgos')).find(x => x.id === sid);
    const s = h && conDecision(h, (await leer('licitacion')).id).sinonimo_aprendido;
    if (!s) throw new ErrorApi(`No existe el sinónimo aprendido ${sid}.`, 404);
    estado.olvidados.add(sid);
    return { ok: true, id: sid, texto_normalizado: s.texto_normalizado, codigo: s.codigo };
  },
  /* Solo la VIT que el mock sabe verificar: con una, Cady no ofrece elegir vivienda. */
  cadVit: async () => { const { vit } = await leer('cad/verificar'); return (await leer('cad/vit')).filter(v => v.id === vit); },
  cadLotes: () => leer('cad/lotes'),
  cadInicio: async () => null,
  cadComparar: async () => null,
  async verificar(vit, lote) {
    const r = await leer('cad/verificar');
    if (lote !== r.lote) throw new ErrorApi(`En modo ejemplo solo está El Quisco (${r.lote}): para ver los demás lotes hace falta la versión conectada.`, 404);
    if (vit !== r.vit) throw new ErrorApi(`En modo ejemplo solo está la VIT ${r.vit}.`, 404);
    return r;
  },
  plano: (vit, lote, regimen, vista) => `mock/cad/${vista}-${regimen}.svg`,
  dxf: () => null,
  async agente(id) { await licitacionMock(id); return leer('agente'); },
  /* Solo la corrida capturada: la lista tiene esa y nada más. */
  async corridas(id) { const c = await mock.agente(id); return { licitacion_id: id, total: 1, corridas: [resumenCorrida(c)] }; },
  async corrida(id, cid) {
    const c = await mock.agente(id);
    if (c.corrida_id !== cid) throw new ErrorApi('En modo ejemplo solo está la última revisión.', 404);
    return c;
  },
  async bitacora(id) {
    const ultima = await mock.agente(id);
    return { ultima, corridas: [resumenCorrida(ultima)], total: 1, eventos: await mock.auditoria(id) };
  },
  async correrAgente(id) { await new Promise(ok => setTimeout(ok, 1500)); return { ...(await mock.agente(id)), desde_cache: false }; },
  /* El histórico del mock es el de demostración (GET /historico capturado sin nada cargado): no se carga ni se borra. */
  async cargarHistorico() {
    throw new ErrorApi('En modo ejemplo no se puede cargar el histórico: para eso hace falta la versión conectada.', 404);
  },
  historico: () => leer('historico'),
  borrarHistorico: async () => ({ ok: true, precios_borrados: 0, proveedores_borrados: 0 }),
  invitados: id => listaMock(id),
  async invitar(id, lista) {
    const l = await licitacionMock(id), guardados = await invitadosDe(id), agregados = [], repetidos = [];
    for (const x of lista) {
      const nombre = String(x.nombre ?? '').split(/\s+/).filter(Boolean).join(' ').slice(0, 120);
      if (nombre.length < 2) throw new ErrorApi('Cada invitado necesita el nombre de la empresa, de al menos 2 letras.', 422);
      if (guardados.some(i => normalizar(i.nombre) === normalizar(nombre))) { repetidos.push(nombre); continue; }
      const base = normalizar(nombre).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'invitado';
      let iid = base;
      for (let k = 2; guardados.some(i => i.id === iid); k++) iid = `${base}-${k}`;
      guardados.push({ id: iid, nombre, rut: null, contacto: String(x.contacto ?? '').trim().slice(0, 200) || null,
        invitado_en: new Date().toISOString().slice(0, 19) + '+00:00', declino: null, recordatorios: 0, ultimo_recordatorio: null, ficticio: false });
      agregados.push(iid);
    }
    return { ...await listaMock(l.id), agregados, repetidos };
  },
  async declinarInvitacion(id, iid) {
    const i = await invitadoMock(id, iid);
    i.declino = { motivo: 'Sin motivo informado', registrado_en: new Date().toISOString().slice(0, 19) + '+00:00' };
    return vistaMock(structuredClone(i), (await licitacionMock(id)).cotizaciones);
  },
  async quitarInvitado(id, iid) {
    await invitadoMock(id, iid);
    invitadosM[id] = invitadosM[id].filter(i => i.id !== iid);
    return { ok: true, id: iid };
  },
  async recordatorio(id, iid) {
    await invitadoMock(id, iid);
    throw new ErrorApi('En modo ejemplo no se redactan recordatorios: para eso hace falta la versión conectada.', 404);
  },
  async cambiarCiclo(id, cambios) {
    await licitacionMock(id);
    const c = cicloDe(id);
    if ('estado' in cambios && !['abierta', 'cerrada'].includes(cambios.estado))
      throw new ErrorApi('La licitación solo puede quedar abierta o cerrada.', 422);
    if ('fecha_cierre' in cambios && cambios.fecha_cierre != null && !/^\d{4}-\d{2}-\d{2}$/.test(cambios.fecha_cierre))
      throw new ErrorApi(`La fecha de cierre no es válida: ${cambios.fecha_cierre}.`, 422);
    if ('fecha_cierre' in cambios) c.fecha_cierre = cambios.fecha_cierre ? cierreEl(cambios.fecha_cierre) : null;
    if ('estado' in cambios) c.estado = cambios.estado;
    return mock.getLicitacion(id);
  },
  /* El catálogo de partidas y enseñarle un sinónimo a Uni necesitan la API: catalogo.js no los ofrece en modo ejemplo. */
  async catalogo() { throw new ErrorApi('En modo ejemplo no está el catálogo de partidas: para eso hace falta la versión conectada.', 404); },
  async agregarPartida() { throw new ErrorApi('En modo ejemplo no se agregan partidas: para eso hace falta la versión conectada.', 404); },
  async corregirPartida() { throw new ErrorApi('En modo ejemplo no se corrigen partidas: para eso hace falta la versión conectada.', 404); },
  async quitarPartida() { throw new ErrorApi('En modo ejemplo no se quitan partidas: para eso hace falta la versión conectada.', 404); },
  async ensenarSinonimo() { throw new ErrorApi('En modo ejemplo no se le enseñan sinónimos a Uni: para eso hace falta la versión conectada.', 404); },
  cadMatch: () => null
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
  condiciones: id => estudio('GET', `/licitaciones/${enc(id)}/condiciones`),
  cuadro: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/cuadro.xlsx?${query({ criterio })}`,
  informe: (id, criterio) => `/api/estudio/licitaciones/${enc(id)}/informe.pdf?${query({ criterio })}`,
  adjudicar: (id, oferente, criterio) =>
    estudio('POST', `/licitaciones/${enc(id)}/adjudicacion`, { oferente, ...(criterio ? { criterio } : {}) }),
  reiniciar: id => estudio('POST', `/licitaciones/${enc(id)}/reiniciar`),
  reinicioDemo: id => estudio('GET', `/licitaciones/${enc(id)}/reiniciar-demo`),
  reiniciarDemo: (id, punto) => estudio('POST', `/licitaciones/${enc(id)}/reiniciar-demo`, punto ? { punto } : {}),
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
  borrarLicitacion: id => estudio('DELETE', `/licitaciones/${enc(id)}`),
  copiarLicitacion: (id, datos) => estudio('POST', `/licitaciones/${enc(id)}/copiar`, datos),
  novedades: (id, desde) => estudio('GET', `/licitaciones/${enc(id)}/novedades${desde ? `?${query({ desde })}` : ''}`),
  cierre: id => estudio('GET', `/licitaciones/${enc(id)}/cierre`),
  cerrarContrato: (id, cierre) => estudio('POST', `/licitaciones/${enc(id)}/cierre`, cierre),
  versiones: (id, oferente) => estudio('GET', `/licitaciones/${enc(id)}/cotizaciones/${enc(oferente)}/versiones`),
  diffVersiones: (id, oferente, de, a) =>
    estudio('GET', `/licitaciones/${enc(id)}/cotizaciones/${enc(oferente)}/versiones/diff?${query({ de, a })}`),
  volverVersion: (id, oferente, numero) =>
    estudio('POST', `/licitaciones/${enc(id)}/cotizaciones/${enc(oferente)}/versiones/${enc(numero)}/vigente`),
  rondas: id => estudio('GET', `/licitaciones/${enc(id)}/rondas`),
  abrirRonda: (id, ronda) => estudio('POST', `/licitaciones/${enc(id)}/rondas`, ronda),
  cerrarRonda: (id, numero) => estudio('POST', `/licitaciones/${enc(id)}/rondas/${enc(numero)}/cerrar`),
  corregirMoneda: (id, oferente, cambio) => estudio('POST', `/licitaciones/${enc(id)}/cotizaciones/${enc(oferente)}/normalizacion`, cambio),
  partidasContrato: async (id, oferente) => (await estudio('GET', `/licitaciones/${enc(id)}/presupuesto`)).partidas
    .filter(p => p.oferentes?.some(o => o.oferente === oferente && o.estado === 'partida')).map(p => ({ codigo: p.codigo, partida: p.partida })),
  presupuesto: id => estudio('GET', `/licitaciones/${enc(id)}/presupuesto`),
  cargarPresupuesto(id, archivo) {
    const f = new FormData();
    f.append('archivo', archivo, archivo.name);
    return estudio('PUT', `/licitaciones/${enc(id)}/presupuesto`, f);
  },
  quitarPresupuesto: id => estudio('PUT', `/licitaciones/${enc(id)}/presupuesto`, []),
  respaldo: id => `/api/estudio/licitaciones/${enc(id)}/respaldo`,
  restaurarRespaldo: (datos, demo) => estudio('POST', `/licitaciones/respaldo?${query(demo ? { sobre_demo: 1 } : { reemplazar: 1 })}`, datos),
  bandeja: () => estudio('GET', '/ingesta/bandeja'),
  asignarCorreo: (id, licitacion_id, oferente) => estudio('POST', `/ingesta/bandeja/${enc(id)}/asignar`, { licitacion_id, oferente }),
  partidasLicitacion: async id => (await estudio('GET', `/licitaciones/${enc(id)}/presupuesto`)).partidas
    .map(p => ({ codigo: p.codigo, partida: p.partida, unidad: p.unidad })),
  partidasCatalogo: async () => (await estudio('GET', '/catalogo')).partidas
    .map(p => ({ codigo: p.codigo, partida: p.nombre, unidad: p.unidad })),
  cadVit: () => cad('GET', '/vit'),
  cadLotes: () => cad('GET', '/lotes'),
  cadInicio: (licitacion, preset, vit) => cad('GET', `/inicio?${query({ licitacion, preset, ...(vit ? { vit } : {}) })}`),
  cadComparar: (vit, lic) => cad('POST', '/comparar', { vit, regimen: 'general', ...lic }),
  verificar: (vit, lote, lic) => cad('POST', '/verificar', { vit, lote, regimen: 'ambos', svg: false, isometrico: false, ...lic }),
  plano: (vit, lote, regimen, vista, lic) => `/api/cad/svg?${query({ vit, lote, regimen, vista, ...lic })}`,
  dxf: (vit, lote, regimen, lic) => `/api/cad/dxf?${query({ vit, lote, regimen, ...lic })}`,
  agente: id => estudio('GET', `/licitaciones/${enc(id)}/agente`),
  correrAgente: id => estudio('POST', `/licitaciones/${enc(id)}/agente?nueva=1`),
  corridas: (id, limite = 20) => estudio('GET', `/licitaciones/${enc(id)}/corridas?${query({ limite })}`),
  corrida: (id, cid) => estudio('GET', `/licitaciones/${enc(id)}/corridas/${enc(cid)}`),
  /* La última corrida manda (404: aún no hay, null; otro error se lanza); sin lista o sin auditoría, null en su lugar. */
  async bitacora(id) {
    const [ultima, lista, eventos] = await Promise.all([
      real.agente(id).catch(e => { if (e?.status === 404) return null; throw e; }),
      real.corridas(id).catch(() => null),
      real.auditoria(id).catch(() => null)
    ]);
    return { ultima, corridas: lista?.corridas ?? null, total: lista?.total ?? null, eventos };
  },
  auditoria: id => estudio('GET', `/licitaciones/${enc(id)}/auditoria`),
  sinonimos: () => estudio('GET', '/sinonimos'),
  olvidarSinonimo: sid => estudio('DELETE', `/sinonimos/${enc(sid)}`),
  cargarHistorico(tipo, archivo, modo) {
    const f = new FormData();
    f.append('archivo', archivo, archivo.name);
    return estudio('POST', `/historico/${enc(tipo)}?${query({ modo })}`, f);
  },
  historico: () => estudio('GET', '/historico'),
  borrarHistorico: () => estudio('DELETE', '/historico/cargado'),
  invitados: id => estudio('GET', `/licitaciones/${enc(id)}/invitados`),
  invitar: (id, lista) => estudio('POST', `/licitaciones/${enc(id)}/invitados`, lista),
  declinarInvitacion: (id, iid) => estudio('POST', `/licitaciones/${enc(id)}/invitados/${enc(iid)}/declino`),
  quitarInvitado: (id, iid) => estudio('DELETE', `/licitaciones/${enc(id)}/invitados/${enc(iid)}`),
  recordatorio: (id, iid) => estudio('POST', `/licitaciones/${enc(id)}/invitados/${enc(iid)}/recordatorio`),
  cambiarCiclo: (id, cambios) => estudio('PATCH', `/licitaciones/${enc(id)}`, cambios),
  catalogo: () => estudio('GET', '/catalogo'),
  agregarPartida: partida => estudio('POST', '/catalogo', partida),
  corregirPartida: (codigo, cambios) => estudio('PATCH', `/catalogo/${enc(codigo)}`, cambios),
  quitarPartida: codigo => estudio('DELETE', `/catalogo/${enc(codigo)}`),
  ensenarSinonimo: (texto, codigo) => estudio('POST', '/sinonimos', { texto, codigo }),
  cadMatch: (vit, lote, regimen, lic) => `/api/cad/match?${query({ vit, lote, regimen, ...lic })}`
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
/* Las condiciones comerciales de cada oferente (plazo, validez, pago, anticipo, retención, garantía, reajuste, IVA y
   exclusiones), cada dato con su celda. También en modo ejemplo. */
export const condiciones = id => fuente.condiciones(id);
/* URL del cuadro comparativo en Excel con ese criterio (para un <a download>); null en modo ejemplo. */
export const cuadro = (id, criterio) => fuente.cuadro(id, criterio);
/* URL del informe de adjudicación en PDF con ese criterio; null en modo ejemplo. */
export const informe = (id, criterio) => fuente.informe(id, criterio);
/* criterio: el preset a la vista en Dell (queda en la adjudicación y en su informe). */
export const adjudicar = (id, oferente, criterio = null) => fuente.adjudicar(id, oferente, criterio);
export const reiniciar = id => fuente.reiniciar(id);
/* «Reiniciar demo» (reinicio_demo.py): GET {disponible, tipo, punto_por_omision, puntos: [{punto, descripcion}]} dice si la
   obra lo tiene (una obra real: disponible false); POST {punto} la deja en ese punto con el mismo id y devuelve
   {ok, punto, antes, despues} (antes/despues: {decisiones, adjudicacion, cotizaciones_subidas}). 409 si no es de demo,
   422 si el punto no es de esa obra. */
export const reinicioDemo = id => fuente.reinicioDemo(id);
export const reiniciarDemo = (id, punto) => fuente.reiniciarDemo(id, punto);
/* archivo: un File (el front ya validó extensión y tamaño); rut: '' o ya validado (con dígito verificador) y con
   puntos. Tarda lo que tarda la corrida del agente. */
export const subirCotizacion = (id, archivo, oferente, rut = '') => fuente.subirCotizacion(id, archivo, oferente, rut);
/* datos: {nombre, obra, region} ya limpios; itemizado: un File (el front ya validó extensión y tamaño).
   Devuelve la licitación creada, vacía (su id va en ?licitacion=). En modo ejemplo no se puede: lanza ErrorApi. */
export const crearLicitacion = (datos, itemizado) => fuente.crearLicitacion(datos, itemizado);
/* Solo las creadas desde la web (demo: false en licitaciones()); una demo responde 403. */
export const borrarLicitacion = id => fuente.borrarLicitacion(id);
/* Copia la licitación id con datos {nombre, region?}: lo que no va se hereda. Devuelve la copia, vacía (su id va en
   ?licitacion=). En modo ejemplo no se puede: lanza ErrorApi. */
export const copiarLicitacion = (id, datos) => fuente.copiarLicitacion(id, datos);
/* Lo que pasó en la licitación después de desde (ISO; null: todo). null en modo ejemplo. */
export const novedades = (id, desde = null) => fuente.novedades(id, desde);
/* Hasta dónde vio las novedades de cada licitación este navegador (la fecha ISO que guardó, o null si nunca entró). */
const CLAVE_VISTO = id => `nextbrick.visto.${id}`;
export const ultimaVisita = id => { try { return almacen()?.getItem(CLAVE_VISTO(id)) || null; } catch { return null; } };
export function fijarUltimaVisita(id, hasta) {
  try { almacen()?.setItem(CLAVE_VISTO(id), hasta); } catch { /* sin localStorage: cada visita es la primera */ }
}
/* Cierre del contrato (Archi): el guardado (ErrorApi 404 si aún no hay) y registrarlo. cierre: {monto_final_clp,
   fecha_termino, atraso_dias, aumentos, ppc, nota}, ya validado. En modo ejemplo no hay cierres y cerrar lanza ErrorApi. */
export const cierre = id => fuente.cierre(id);
export const cerrarContrato = (id, cierre) => fuente.cerrarContrato(id, cierre);
/* Las partidas con precio unitario del adjudicado [{codigo, partida}]: a cuál se le puede cargar un aumento. [] en modo ejemplo. */
export const partidasContrato = (id, oferente) => fuente.partidasContrato(id, oferente);
/* El presupuesto del estudio (Billi): GET …/presupuesto (null en modo ejemplo), cargar una planilla (archivo: un File ya
   validado; reemplaza lo cargado) y quitar lo cargado. Cargar y quitar devuelven el presupuesto que queda. */
export const presupuesto = id => fuente.presupuesto(id);
export const cargarPresupuesto = (id, archivo) => fuente.cargarPresupuesto(id, archivo);
export const quitarPresupuesto = id => fuente.quitarPresupuesto(id);
/* La copia de la licitación (Archi): la URL de la descarga (null en modo ejemplo) y recuperarla. datos: el JSON ya leído
   del archivo; demo: la copia es de una demo (se reinicia y se carga encima); si no, vuelve con su mismo id. */
export const respaldo = id => fuente.respaldo(id);
export const restaurarRespaldo = (datos, demo) => fuente.restaurarRespaldo(datos, demo);
/* Versiones de la cotización de un oferente (null en modo ejemplo: no se ofrecen), qué cambió entre de y a, y dejar
   vigente la versión numero (recalcula hallazgos y ranking). */
export const versiones = (id, oferente) => fuente.versiones(id, oferente);
export const diffVersiones = (id, oferente, de, a) => fuente.diffVersiones(id, oferente, de, a);
export const volverVersion = (id, oferente, numero) => fuente.volverVersion(id, oferente, numero);
/* Rondas de mejor oferta (null en modo ejemplo: no se ofrecen). ronda: {fecha_limite, oferentes, preset}, ya validado. */
export const rondas = id => fuente.rondas(id);
export const abrirRonda = (id, ronda) => fuente.abrirRonda(id, ronda);
export const cerrarRonda = (id, numero) => fuente.cerrarRonda(id, numero);
/* Corregir la moneda o el IVA con que se leyó la cotización de un oferente. cambio: {moneda?, iva?}, solo lo que cambia. */
export const corregirMoneda = (id, oferente, cambio) => fuente.corregirMoneda(id, oferente, cambio);
/* Lo que llegó por correo (Uni): los últimos correos con su estado, y asignar a una licitación y un oferente uno que
   quedó sin_licitacion o con error (devuelve el correo como quedó; tarda lo que la subida). El autor va en X-Autor.
   En modo ejemplo la bandeja está vacía y asignar lanza ErrorApi. */
export const bandeja = () => fuente.bandeja();
export const asignarCorreo = (id, licitacion_id, oferente) => fuente.asignarCorreo(id, licitacion_id, oferente);
/* Las partidas del itemizado de la licitación [{codigo, partida, unidad}]: entre ellas, la que elige la persona para una
   línea dudosa. null en modo ejemplo (no se ofrece). */
export const partidasLicitacion = id => fuente.partidasLicitacion(id);
/* Las partidas del catálogo NextBrick, con la misma forma: las que se ofrecen para una línea dudosa del itemizado mismo
   (licitación creada). null en modo ejemplo. */
export const partidasCatalogo = () => fuente.partidasCatalogo();

/* Cady: lo que calcula el motor no cambia mientras corre la demo. Se guarda la promesa de cada pedido (también
   la que va en camino) y se olvida si falla, para que Reintentar vuelva a pedir. Un /verificar por lote trae
   los dos regímenes: cambiar de régimen o volver a un lote no pide nada. */
const memo = new Map();
function recordar(clave, pedir) {
  if (!memo.has(clave)) memo.set(clave, pedir().catch(e => { memo.delete(clave); throw e; }));
  return memo.get(clave);
}
export const cadVit = () => recordar('vit', fuente.cadVit);
export const cadLotes = () => recordar('lotes', fuente.cadLotes);
/* Cómo abre Cady para la licitación con ese criterio; null en modo ejemplo. No se recuerda: la adjudicación puede cambiar
   (app.js lo guarda mientras dure la escena). */
export const cadInicio = (licitacion, preset, vit = null) => fuente.cadInicio(licitacion, preset, vit);
/* Todos los lotes ordenados para esa vivienda, de todas las regiones (cada fila con fuera_de_region); null en modo ejemplo. */
export const cadComparar = (vit, lic = null) => fuente.cadComparar(vit, lic);
/* lic: {licitacion, preset} (lo que dio /inicio) o null (lo de siempre, sin licitación). */
export const verificar = (vit, lote, lic = null) =>
  recordar(`verificar|${vit}|${lote}|${lic?.licitacion ?? ''}|${lic?.preset ?? ''}`, () => fuente.verificar(vit, lote, lic));
/* URL del plano (para un <img>) y del DXF; null si no hay (el mock no trae DXF). */
export const plano = (vit, lote, regimen, vista, lic = null) => fuente.plano(vit, lote, regimen, vista, lic);
export const dxf = (vit, lote, regimen, lic = null) => fuente.dxf(vit, lote, regimen, lic);
/* Agente: última corrida guardada (no gasta) y corrida nueva (~40 s, gasta llamadas al modelo). */
export const agente = id => fuente.agente(id);
export const correrAgente = id => fuente.correrAgente(id);
/* Lo que hizo la cuadrilla sola: {ultima: la corrida o null, corridas: la lista resumida (GET …/corridas) o null, total,
   eventos: GET …/auditoria o null}. Lanza ErrorApi solo si la última no se pudo leer. En modo ejemplo, la corrida capturada. */
export const bitacora = id => fuente.bitacora(id);
/* Una revisión guardada, completa (como agente()); 404 si no es de esa licitación. */
export const corrida = (id, cid) => fuente.corrida(id, cid);
/* Quién decidió qué: los eventos de la licitación, del más antiguo al más reciente (en el mock, los de esta visita). */
export const auditoria = id => fuente.auditoria(id);
/* Lo que aprendió Uni ({aprendidos, catalogo}) y olvidar uno de los aprendidos por su id. */
export const sinonimos = () => fuente.sinonimos();
export const olvidarSinonimo = sid => fuente.olvidarSinonimo(sid);
/* Histórico de la empresa. tipo: 'precios' (Billi) | 'proveedores' (Archi); modo: 'sumar' | 'reemplazar';
   archivo: un File (el front ya validó extensión y tamaño). historico(): qué hay hoy, demo y cargado.
   borrarHistorico(): vuelve a la demo. En modo ejemplo, cargar avisa que necesita la API. */
export const cargarHistorico = (tipo, archivo, modo) => fuente.cargarHistorico(tipo, archivo, modo);
export const historico = () => fuente.historico();
export const borrarHistorico = () => fuente.borrarHistorico();
/* A quién se invitó y el plazo (Uni). invitados(): la lista con su resumen y el estado de la licitación. invitar(): lista
   [{nombre, contacto?}] ya limpia. recordatorio(): el borrador, que la persona copia y manda (en modo ejemplo avisa que
   necesita la API). cambiarCiclo(): {fecha_cierre?: 'aaaa-mm-dd', estado?: 'abierta' | 'cerrada'}; devuelve el detalle. */
export const invitados = id => fuente.invitados(id);
export const invitar = (id, lista) => fuente.invitar(id, lista);
export const declinarInvitacion = (id, iid) => fuente.declinarInvitacion(id, iid);
export const quitarInvitado = (id, iid) => fuente.quitarInvitado(id, iid);
export const recordatorio = (id, iid) => fuente.recordatorio(id, iid);
export const cambiarCiclo = (id, cambios) => fuente.cambiarCiclo(id, cambios);
/* Las partidas que conoce Uni (GET /catalogo entero), agregar una ({nombre, unidad, especialidad}), corregirla (solo lo que
   cambió: {nombre?, unidad?}) y quitarla; y enseñarle un sinónimo a mano. En modo ejemplo lanzan ErrorApi (no se ofrecen). */
export const catalogo = () => fuente.catalogo();
export const agregarPartida = partida => fuente.agregarPartida(partida);
export const corregirPartida = (codigo, cambios) => fuente.corregirPartida(codigo, cambios);
export const quitarPartida = codigo => fuente.quitarPartida(codigo);
export const ensenarSinonimo = (texto, codigo) => fuente.ensenarSinonimo(texto, codigo);
/* URL de la página de cruce de cad con lo que Cady tiene a la vista (para un <a target=_blank>); null en modo ejemplo. */
export const cadMatch = (vit, lote, regimen, lic = null) => fuente.cadMatch(vit, lote, regimen, lic);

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
/* Desde una página publicada (https), Chrome pregunta antes de dejarla hablar con este computador («acceso a la red
   local») y deja el pedido esperando hasta que la persona responde: la pregunta corta de arriba se rinde antes y cierra
   el aviso. Devuelve 'prompt' (va a preguntar), 'denied' (lo tiene bloqueado), 'granted', o null si no aplica: la app
   corre en este mismo computador, o el navegador no lo dice (entonces se pregunta como siempre). */
export async function autocadPermiso() {
  if (!globalThis.navigator?.permissions?.query || /^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname)) return null;
  for (const name of ['loopback-network', 'local-network-access', 'local-network']) {
    try { return (await navigator.permissions.query({ name })).state; } catch { /* nombre que este navegador no conoce */ }
  }
  return null;
}
export const autocadDibujar = (vit, lote, regimen) => puente('POST', '/dibujar', { vit, lote, regimen });
/* Con AutoCAD cerrado, el puente escribe la lámina y espera a que macOS abra AutoCAD: puede tardar unos segundos. */
export const autocadAbrir = (vit, lote, regimen) => puente('POST', '/abrir', { vit, lote, regimen }, 25000);
/* «Reiniciar demo»: el puente descarta los pedidos que esperan, suelta AutoCAD y olvida lo último. No borra el dibujo. */
export const autocadReiniciar = () => puente('POST', '/reiniciar', {});
export const autocadPendiente = id => puente('GET', `/pendiente/${enc(id)}`);
/* El enlace del puente (GET /autocad/abrir, cad/autocad/LEEME.md «El enlace»): la misma lámina, como dirección para un <a>.
   Deja la lámina en AutoCAD esté como esté (escuchando, abierto o cerrado) y su página ofrece volver a «volver». */
export function autocadEnlace(vit, lote, regimen, { licitacion, preset, volver } = {}) {
  const q = new URLSearchParams({ vit, lote, regimen });
  if (licitacion) q.set('licitacion', licitacion);
  if (preset) q.set('preset', preset);
  if (volver) q.set('volver', volver);
  return `${PUENTE}/abrir?${q}`;
}
