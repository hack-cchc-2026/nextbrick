"""Herramientas del agente: envoltorios finos sobre lo que el motor ya calcula.

Ninguna reimplementa lógica: leen el `Resultado` de los pasos 01–05, el ranking del paso 06,
los históricos y el borrador de consulta. Cada una devuelve un JSON chico, con cifras y fuentes.
No existe herramienta para confirmar, descartar ni adjudicar: eso lo hace la persona.
Cada herramienta pide además `motivo` (una frase): es el «pensamiento corto» de la bitácora.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from nextbrick_estudio import invitados, precios_publicos, respuesta_oferente, versiones
from nextbrick_estudio.consultas import RedactorLLM, SinConsulta
from nextbrick_estudio.historicos import precio_uf, registros_de
from nextbrick_estudio.licitaciones_creadas import OFERENTE_ITEMIZADO
from nextbrick_estudio.numeros import mediana
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.subida import partidas_leidas
from nextbrick_estudio.textos import (
    frente_al_presupuesto, plural, porcentaje_dato, precio_por_unidad, tipo_hallazgo, variacion,
)

Json = dict[str, Any]

PERSONAJE_DE_TIPO = {
    "codigo_dudoso": "uni", "cantidad_baja": "compi", "cantidad_alta": "compi",
    "omision": "compi", "global_sin_desglose": "compi", "precio_fuera_de_rango": "billi",
    "ficha_proveedor": "archi", "exclusion": "compi", "validez_corta": "dell",
    "anticipo_alto": "dell", "plazo_mayor": "dell",
}
PERSONAJE_FIJO = {
    "listar_cotizaciones": "uni", "leer_cotizacion": "uni", "comparar_con_oferentes": "compi",
    "precio_historico": "billi", "ficha_proveedor": "archi", "ranking": "dell", "terminar": "dell",
    "consultas_registradas": "dell", "presupuesto": "billi", "condiciones_comerciales": "dell",
    "versiones_cotizacion": "uni",
}
PROHIBIDAS = ("confirmar", "descartar", "adjudicar", "decidir", "aprobar", "enviar")
MAX_FUENTES = 3
ETIQUETA_CONDICION = {"exclusion": "exclusión", "validez_corta": "validez corta",
                      "anticipo_alto": "anticipo alto", "plazo_mayor": "plazo mayor"}
MAX_PARTIDAS_DIFF = 10


MAX_CONSULTAS_FOCO = 1
NOMBRES_FOCO = ("leer_cotizacion", "comparar_con_oferentes", "precio_historico",
                "ficha_proveedor", "condiciones_comerciales", "versiones_cotizacion",
                "redactar_consulta", "terminar")


class ErrorHerramienta(ValueError):
    """Argumentos inválidos o dato inexistente: se le devuelve al modelo como `error`."""


def _texto(nombre: str, descripcion: str) -> Json:
    return {"type": "string", "description": descripcion}


def _spec(nombre: str, descripcion: str, props: dict[str, Json]) -> Json:
    """Esquema neutro (JSON Schema estricto: todo requerido, sin propiedades extra)."""
    props = {"motivo": _texto("motivo", "En una frase corta: por qué usas esta herramienta ahora"),
             **props}
    return {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": props, "required": list(props),
        "additionalProperties": False}}


LIC = {"licitacion_id": _texto("licitacion_id", "Id de la licitación")}
OF = {"oferente": _texto("oferente", "Nombre del oferente tal como lo entrega listar_cotizaciones")}
HID = {"hallazgo_id": _texto("hallazgo_id", "Id exacto del hallazgo")}

ESPECIFICACIONES: tuple[Json, ...] = (
    _spec("listar_cotizaciones", "Oferentes que cotizaron, con su neto ofertado y archivo, más "
          "el ciclo de la licitación: estado, fecha de cierre, días para el cierre e invitados "
          "que faltan por cotizar, y las líneas dudosas del itemizado del estudio (no son de "
          "ningún oferente: su código lo confirma la persona).", LIC),
    _spec("leer_cotizacion", "Resumen de la cotización de un oferente: n.º de líneas, totales, "
          "si cuadra con su total declarado y líneas dudosas (paso 03).", {**LIC, **OF}),
    _spec("comparar_con_oferentes", "Alertas del paso 04 (cantidades, omisiones, globales, "
          "precios) de ese oferente contra los demás.", {**LIC, **OF}),
    _spec("condiciones_comerciales", "Condiciones comerciales de cada oferente leídas de sus "
          "notas (plazo, validez, anticipo, retención, boleta de garantía, reajuste, IVA, "
          "exclusiones) y sus hallazgos (exclusión, validez corta, anticipo alto, plazo mayor). "
          "En una revisión enfocada, solo los del oferente de la cotización nueva. "
          "Solo lectura.", LIC),
    _spec("precio_historico", "Mediana en UF de lo que la empresa ya pagó por un código NB en "
          "una región, y la referencia pública MINVU/SERVIU si existe.",
          {"codigo": _texto("codigo", "Código NB, p. ej. NB-RSE-ACE-100"),
           "region": _texto("region", "Región en dos dígitos, p. ej. 05")}),
    _spec("ficha_proveedor", "Ficha del oferente (paso 05): PPC, contratos anteriores con "
          "aumentos y atrasos, certificados, y los cierres de contrato reales registrados en "
          "NextBrick (cómo terminaron sus obras adjudicadas).", {**LIC, **OF}),
    _spec("redactar_consulta", "Borrador de consulta al oferente por un hallazgo. No se envía: "
          "lo revisa la persona.", {**LIC, **HID}),
    _spec("consultas_registradas", "Consultas al oferente ya registradas (borrador, enviada o "
          "respondida) con el resumen de cada respuesta y las cifras que el oferente corrigió. "
          "Solo lectura.", LIC),
    _spec("presupuesto", "Cada oferta contra el presupuesto del estudio: total presupuestado, "
          "diferencia del monto ofertado y ajustado por oferente ($ y %) y partidas donde todos "
          "se pasan (presupuesto bajo). Dice si el presupuesto es ficticio. Solo lectura.", LIC),
    _spec("versiones_cotizacion", "Versiones de la cotización de un oferente (v1, v2...: "
          "cotizaciones corregidas o de una ronda de mejor oferta) y qué cambió en la vigente "
          "contra la anterior, por código: cantidades, precios, partidas agregadas o quitadas, "
          "total y hallazgos resueltos o nuevos. Solo lectura.", {**LIC, **OF}),
    _spec("preguntar_a_la_persona", "Deja una pregunta pendiente para la persona sobre un "
          "hallazgo. No bloquea: sigue trabajando.",
          {**LIC, **HID, "pregunta": _texto("pregunta", "La pregunta, breve y concreta")}),
    _spec("ranking", "Ranking del paso 06 con el preset del mandante (precio ajustado y "
          "puntaje).", {**LIC, "preset": {"type": "string", "enum": [
              "precio", "equilibrado", "cumplimiento", "integral"],
              "description": "Preset de pesos"}}),
    _spec("terminar", "Cierra la revisión con un resumen y una recomendación para la persona "
          "(nunca una adjudicación).",
          {"resumen": _texto("resumen", "Qué revisaste y qué encontraste, con cifras citadas"),
           "recomendacion": _texto("recomendacion", "Qué debería mirar o decidir la persona")}),
)
NOMBRES = tuple(e["name"] for e in ESPECIFICACIONES)
ESPECIFICACIONES_FOCO = tuple(e for e in ESPECIFICACIONES if e["name"] in NOMBRES_FOCO)


def _fuente(h: Json) -> Json:
    f = h.get("fuente") or {}
    return {"archivo": f.get("archivo"), "fila": f.get("fila")}


def _dudosa(h: Json) -> Json:
    return {"hallazgo_id": h["id"], "texto_original": h.get("texto_original"),
            "codigo_sugerido": h.get("codigo"), "confianza": h.get("confianza"),
            "cantidad": h.get("valor"), "unidad": h.get("unidad"), "fuente": _fuente(h),
            "estado": h["estado"]}


@dataclass
class Herramientas:
    """Una caja de herramientas por corrida. `preguntas` junta lo que queda para la persona.

    Con `foco` (el oferente de una cotización recién subida) la caja solo deja usar
    `NOMBRES_FOCO`, sobre ese oferente, y a lo más `MAX_CONSULTAS_FOCO` borradores de consulta.
    El resultado de los pasos 01–05 y los hallazgos se calculan una vez por corrida: dentro de
    una corrida nada de lo que hace el agente los cambia (no decide ni sube nada)."""

    servicio: Servicio
    redactor: RedactorLLM | None = None
    preguntas: list[Json] = field(default_factory=list)
    llamadas_redactor: int = 0
    foco: str | None = None
    consultas_redactadas: int = 0
    _cache: dict[tuple[str, str], Any] = field(default_factory=dict, repr=False)

    def ejecutar(self, nombre: str, argumentos: Json) -> Json:
        """Corre la herramienta. Errores de datos vuelven como {"error": ...}; nunca lanza."""
        funcion: Callable[..., Json] | None = getattr(self, f"_h_{nombre}", None)
        if nombre not in NOMBRES or funcion is None:
            return {"error": f"No existe la herramienta {nombre}"}
        args = {k: v for k, v in argumentos.items() if k != "motivo"}
        try:
            self._validar_foco(nombre, args)
            return funcion(**args)
        except (ErrorHerramienta, NoEncontrado, SinConsulta, TypeError, KeyError,
                versiones.VersionNoEncontrada) as e:
            return {"error": str(e).strip("'") or type(e).__name__}

    def _validar_foco(self, nombre: str, args: Json) -> None:
        """En una corrida enfocada, solo la cotización nueva (lanza `ErrorHerramienta`)."""
        if self.foco is None:
            return
        if nombre not in NOMBRES_FOCO:
            raise ErrorHerramienta(f"En esta revisión enfocada en {self.foco} no se usa "
                                   f"{nombre}. Usa: {', '.join(NOMBRES_FOCO)}")
        lic = str(args.get("licitacion_id", ""))
        if "oferente" in args:
            pedido = self._cotizacion(lic, str(args["oferente"])).oferente
            if pedido != self._cotizacion(lic, self.foco).oferente:
                raise ErrorHerramienta(f"Esta revisión es solo de la cotización de {self.foco}")
        if nombre == "redactar_consulta":
            h = self._hallazgo(lic, str(args.get("hallazgo_id", "")))
            if h["oferente"] != self._cotizacion(lic, self.foco).oferente:
                raise ErrorHerramienta(f"Esta revisión es solo de la cotización de {self.foco}")
            if self.consultas_redactadas >= MAX_CONSULTAS_FOCO:
                raise ErrorHerramienta("Ya redactaste la consulta de esta cotización: termina")

    def personaje(self, nombre: str, argumentos: Json) -> str:
        if nombre in PERSONAJE_FIJO:
            return PERSONAJE_FIJO[nombre]
        h = self._hallazgo_o_none(argumentos.get("licitacion_id"), argumentos.get("hallazgo_id"))
        return PERSONAJE_DE_TIPO.get(h["tipo"], "dell") if h else "dell"

    # --- apoyo ---------------------------------------------------------------

    def _memo(self, clase: str, licitacion_id: str, calcular: Callable[[str], Any]) -> Any:
        clave = (clase, licitacion_id)
        if clave not in self._cache:
            self._cache = {**self._cache, clave: calcular(licitacion_id)}
        return self._cache[clave]

    def resultado(self, licitacion_id: str) -> Any:
        return self._memo("resultado", licitacion_id, self.servicio.resultado)

    def hallazgos(self, licitacion_id: str) -> list[Json]:
        return self._memo("hallazgos", licitacion_id, self.servicio.hallazgos)

    _hallazgos = hallazgos

    def _hallazgo_o_none(self, licitacion_id: Any, hallazgo_id: Any) -> Json | None:
        try:
            return next((h for h in self._hallazgos(str(licitacion_id))
                         if h["id"] == hallazgo_id), None)
        except NoEncontrado:
            return None

    def _hallazgo(self, licitacion_id: str, hallazgo_id: str) -> Json:
        h = self._hallazgo_o_none(licitacion_id, hallazgo_id)
        if h is None:
            raise ErrorHerramienta(f"No existe el hallazgo {hallazgo_id} en {licitacion_id}")
        return h

    def _cotizacion(self, licitacion_id: str, oferente: str) -> Any:
        r = self.resultado(licitacion_id)
        cot = next((c for c in r.cotizaciones
                    if oferente in (c.oferente, c.recepcion.corto)), None)
        if cot is None:
            nombres = ", ".join(c.oferente for c in r.cotizaciones)
            raise ErrorHerramienta(f"{oferente} no cotizó en {licitacion_id}. Oferentes: {nombres}")
        return cot

    def dudosas_itemizado(self, licitacion_id: str) -> list[Json]:
        """Líneas dudosas del itemizado de una licitación creada (oferente «Itemizado...»)."""
        return [_dudosa(h) for h in self._hallazgos(licitacion_id)
                if h["tipo"] == "codigo_dudoso" and h["oferente"] == OFERENTE_ITEMIZADO]

    def cierres_de(self, oferente: str, rut: str | None = None) -> list[Json]:
        """Cierres de contrato reales del oferente (por RUT o nombre), del más nuevo atrás."""
        try:
            cierres = self.servicio.cierres.cierres()
        except Exception:
            return []
        propios = [c for c in cierres if c.oferente == oferente or (rut and c.rut == rut)]
        return [{"licitacion_id": c.licitacion_id, "obra": c.obra,
                 "aumento_obra_pct": c.aumento_obra_pct, "atraso_dias": c.atraso_dias,
                 "fecha_termino": c.fecha_termino, "ppc": c.ppc}
                for c in sorted(propios, key=lambda c: c.fecha_termino, reverse=True)]

    # --- herramientas -----------------------------------------------------------

    def _h_listar_cotizaciones(self, licitacion_id: str) -> Json:
        r = self.resultado(licitacion_id)
        return {"licitacion": r.licitacion.id, "obra": r.licitacion.obra,
                "region": r.licitacion.region, "cotizaciones": [
                    {"oferente": c.oferente, "corto": c.recepcion.corto,
                     "neto_ofertado_clp": c.neto_ofertado, "archivo": c.recepcion.archivo,
                     "version": versiones.numero_vigente(self.servicio, licitacion_id,
                                                         c.oferente)}
                    for c in r.cotizaciones],
                "ciclo": invitados.resumen_agente(self.servicio, licitacion_id),
                "itemizado_dudosas": self.dudosas_itemizado(licitacion_id)}

    def _h_leer_cotizacion(self, licitacion_id: str, oferente: str) -> Json:
        cot = self._cotizacion(licitacion_id, oferente)
        tol = self.servicio.recursos.config.tolerancia_total_pct
        dec = cot.total_declarado
        cuadra = None if not dec else abs(cot.neto_ofertado - dec) / dec * 100 <= tol
        dudosas = [_dudosa(h) for h in self._hallazgos(licitacion_id)
                   if h["tipo"] == "codigo_dudoso" and h["oferente"] == cot.oferente]
        return {"oferente": cot.oferente, "archivo": cot.recepcion.archivo,
                # Partidas reales, sin «TOTAL NETO» ni subtotales: la misma cifra que
                # `partidas_leidas` de la subida (Uni dice lo mismo en la escena y la bitácora).
                "n_lineas": partidas_leidas(cot), "neto_ofertado_clp": cot.neto_ofertado,
                "total_declarado_clp": dec, "cuadra": cuadra, "tolerancia_pct": tol,
                "avisos_lectura": list(cot.avisos_lectura), "lineas_dudosas": dudosas}

    def _h_comparar_con_oferentes(self, licitacion_id: str, oferente: str) -> Json:
        cot = self._cotizacion(licitacion_id, oferente)
        alertas = [{"hallazgo_id": h["id"], "tipo": h["tipo"], "codigo": h.get("codigo"),
                    "partida": h.get("partida_nombre"), "valor": h.get("valor"),
                    "referencia": h.get("referencia"), "delta_pct": h.get("delta_pct"),
                    "unidad": h.get("unidad"), "diferencia_clp": h.get("diferencia_clp"),
                    "fuente": _fuente(h), "estado": h["estado"]}
                   for h in self._hallazgos(licitacion_id)
                   if h["paso"] == "04" and h["oferente"] == cot.oferente]
        return {"oferente": cot.oferente, "n_alertas": len(alertas), "alertas": alertas,
                "fuente": "Paso 04: cantidades contra la mediana de los demás oferentes y "
                          "precios contra lo ya pagado"}

    def _h_condiciones_comerciales(self, licitacion_id: str) -> Json:
        cuadro = self.servicio.condiciones(licitacion_id)
        foco = self._cotizacion(licitacion_id, self.foco).oferente if self.foco else None

        def valor(d: Json | None) -> Any:
            return d["valor"] if d else None

        return {"licitacion": cuadro["licitacion"],
                "plazo_estudio_dias": cuadro["plazo_estudio_dias"],
                "adjudicacion_probable": cuadro["adjudicacion_probable"],
                "oferentes": [{
                    "oferente": o["oferente"], "plazo_dias": valor(o["plazo_dias"]),
                    "validez": o["validez"] and {k: o["validez"][k] for k in ("dias", "vence_el")},
                    "anticipo_pct": valor(o["anticipo_pct"]),
                    "retencion_pct": valor(o["retencion_pct"]),
                    "garantia_pct": valor(o["garantia_pct"]), "reajuste": valor(o["reajuste"]),
                    "iva_incluido": valor(o["iva_incluido"]),
                    "exclusiones": [{"texto": e["texto"], "fuente": e["fuente"],
                                     "pide_el_itemizado": e["pide_el_itemizado"]}
                                    for e in o["exclusiones"]],
                    "texto_sin_interpretar": [n["texto"] for n in o["exclusiones_texto"]],
                    "hallazgos": o["hallazgos"]} for o in cuadro["oferentes"]
                    if foco is None or o["oferente"] == foco],
                "fuente": "Notas de cada cotización (celda o página); números por código"}

    def _h_precio_historico(self, codigo: str, region: str) -> Json:
        recursos = self.servicio.recursos
        partida = recursos.catalogo.get(codigo)
        if partida is None:
            raise ErrorHerramienta(f"El código {codigo} no está en el catálogo NextBrick")
        region = region.strip().zfill(2)
        p = precio_uf(codigo, partida.unidad, region, recursos.historicos,
                      recursos.config.min_registros_historia)
        pub = precios_publicos.referencia(codigo)
        uf = self.servicio.uf
        # En pesos de hoy, con la misma cuenta que la alerta de precio del paso 04 (Billi en su
        # escena): mediana en UF sin redondear × UF del día.
        clp = (None if p.uf_por_unidad is None else round(mediana(
            r.precio_uf for r in registros_de(recursos.historicos, codigo, region))
            * uf.valor_clp))
        return {"codigo": codigo, "partida": partida.nombre, "region": region,
                "unidad": partida.unidad, "mediana_uf": p.uf_por_unidad,
                "mediana_clp": clp, "uf_clp": uf.valor_clp,
                "mediana_texto": None if clp is None else precio_por_unidad(
                    clp, partida.unidad, p.uf_por_unidad),
                "n_registros": p.n_registros, "historia_insuficiente": p.historia_insuficiente,
                "fuentes": [f.texto for f in p.fuentes[:MAX_FUENTES]],
                "referencia_publica": {k: pub[k] for k in (
                    "mediana_uf", "min_uf", "max_uf", "n", "nota")} if pub else None}

    def _h_ficha_proveedor(self, licitacion_id: str, oferente: str) -> Json:
        cot = self._cotizacion(licitacion_id, oferente)
        r = self.resultado(licitacion_id)
        f = next(x for x in r.fichas if x.oferente == cot.oferente)
        hallazgo = next((h["id"] for h in self._hallazgos(licitacion_id)
                         if h["tipo"] == "ficha_proveedor" and h["oferente"] == cot.oferente), None)
        return {"oferente": f.oferente, "rut": f.rut, "sin_historia": f.sin_historia,
                "ficticio": f.ficticio, "ppc": f.ppc, "semanas_registradas": f.semanas_registradas,
                "contratos": [c.model_dump() for c in f.contratos],
                "indicadores": [{"clave": i.clave, "puntaje": i.puntaje,
                                 "explicacion": i.explicacion} for i in f.indicadores],
                "fuente": f.fuente_contratos.texto if f.fuente_contratos else None,
                "hallazgo_id": hallazgo, "cierres_reales": self.cierres_de(f.oferente, f.rut)}

    def _h_redactar_consulta(self, licitacion_id: str, hallazgo_id: str) -> Json:
        self._hallazgo(licitacion_id, hallazgo_id)
        c = self.servicio.consulta(licitacion_id, hallazgo_id, self.redactor)
        if c.get("generado_por") == "modelo" and not c.get("desde_cache"):
            self.llamadas_redactor += 1
        self.consultas_redactadas += 1
        return {"hallazgo_id": hallazgo_id, "asunto": c["asunto"], "cuerpo": c["cuerpo"],
                "generado_por": c["generado_por"], "enviado": False,
                "nota": "Borrador: lo revisa y envía la persona"}

    def _h_consultas_registradas(self, licitacion_id: str) -> Json:
        self.resultado(licitacion_id)  # NoEncontrado si no existe
        regs = respuesta_oferente.registros(self.servicio.repo, licitacion_id)
        return {"licitacion": licitacion_id, "consultas": [
            {"hallazgo_id": r["hallazgo_id"], "oferente": r["oferente"], "tipo": r["tipo"],
             "estado": r["estado"], "respuestas": [
                 {"recibida_en": x["recibida_en"], "resumen": x["resumen"],
                  "propone_resuelto": x.get("propone_resuelto"), "correccion": x.get("correccion")}
                 for x in r.get("respuestas") or []]}
            for r in regs],
            "nota": "Las cifras corregidas ya están aplicadas en hallazgos y ranking; el estado "
                    "del hallazgo lo decide la persona"}

    def _h_presupuesto(self, licitacion_id: str) -> Json:
        d = self.servicio.presupuesto(licitacion_id)
        return {"licitacion": licitacion_id, "total_presupuesto_clp": d["total"],
                "origen": d["origen"], "ficticio": d["ficticio"],
                "oferentes": [{"oferente": o["oferente"], "corto": o["oferente_corto"],
                               "ofertado_clp": o["ofertado"], "ajustado_clp": o["ajustado"],
                               "vs_presupuesto": o["vs_presupuesto"],
                               "vs_presupuesto_ajustado": o["vs_presupuesto_ajustado"]}
                              for o in d["oferentes"]],
                "alertas_presupuesto": [{k: a[k] for k in ("codigo", "partida", "mensaje")}
                                        for a in d["alertas_presupuesto"]],
                "notas": d["notas"],
                "fuente": "Presupuesto del estudio (P.U. estimado × cantidad del itemizado)"}

    def _h_versiones_cotizacion(self, licitacion_id: str, oferente: str) -> Json:
        cot = self._cotizacion(licitacion_id, oferente)
        lista = versiones.listar(self.servicio, licitacion_id, cot.oferente)
        salida = {"oferente": lista["oferente"], "vigente": lista["vigente"], "versiones": [
            {k: v[k] for k in ("numero", "origen", "ronda", "creado_en", "neto_ofertado")}
            for v in lista["versiones"]], "cambios": None}
        if len(lista["versiones"]) < 2 or lista["vigente"] == lista["versiones"][0]["numero"]:
            return salida
        d = versiones.diff(self.servicio, licitacion_id, cot.oferente)
        partidas = [{k: f[k] for k in ("codigo", "partida", "descripcion", "cambio",
                                       "cantidad_de", "cantidad_a", "pu_de", "pu_a",
                                       "diferencia_total_clp")}
                    for f in d["partidas"][:MAX_PARTIDAS_DIFF]]
        return {**salida, "cambios": {
            "de": d["de"]["numero"], "a": d["a"]["numero"], "total": d["total"],
            "resumen": d["resumen"], "partidas": partidas,
            "hallazgos_resueltos": [h["tipo"] + ":" + (h["codigo"] or "")
                                    for h in d["hallazgos"]["resueltos"]],
            "hallazgos_nuevos": [h["tipo"] + ":" + (h["codigo"] or "")
                                 for h in d["hallazgos"]["aparecidos"]]}}

    def _h_preguntar_a_la_persona(self, licitacion_id: str, hallazgo_id: str,
                                  pregunta: str) -> Json:
        h = self._hallazgo(licitacion_id, hallazgo_id)
        if not pregunta.strip():
            raise ErrorHerramienta("La pregunta no puede ir vacía")
        registro = {"hallazgo_id": hallazgo_id, "pregunta": pregunta.strip()[:500],
                    "personaje": PERSONAJE_DE_TIPO.get(h["tipo"], "dell"), "estado": "pendiente"}
        self.preguntas = [*self.preguntas, registro]
        return {"registrada": True, "estado": "pendiente",
                "nota": "Queda para la persona; sigue con el resto"}

    def _h_ranking(self, licitacion_id: str, preset: str) -> Json:
        try:
            rk = self.servicio.ranking(licitacion_id, preset)
        except ValueError as e:
            raise ErrorHerramienta(f"Preset desconocido: {preset}") from e
        return {"preset": rk["preset"], "pesos": rk["pesos"], "oferentes": [
            {k: o[k] for k in ("oferente", "posicion", "puntaje", "ofertado", "ajustado",
                               "posicion_por_precio", "historial")}
            for o in rk["oferentes"]],
            "fuente": "Paso 06: precio ajustado por los hallazgos y ficha del proveedor"}

    def _h_terminar(self, resumen: str, recomendacion: str) -> Json:
        return {"ok": True}


def paso(n: int, motivo: str, nombre: str, args: Json, resultado: Json,
         caja: Herramientas) -> Json:
    """Un paso de la bitácora: lo que se pidió, una línea legible y el resultado completo."""
    return {"n": n, "pensamiento_corto": motivo, "herramienta": nombre,
            "argumentos": {k: v for k, v in args.items() if k != "motivo"},
            "resultado_resumido": resumir(nombre, resultado),
            "personaje": caja.personaje(nombre, args), "resultado": resultado}


def _faltan(r: Json) -> str:
    """«; falta X, cierra en N días» cuando hay invitados que no han cotizado."""
    ciclo = r.get("ciclo") or {}
    nombres = [f["nombre"] for f in ciclo.get("faltan") or []]
    if not nombres:
        return ""
    texto = f"; falta{'n' if len(nombres) > 1 else ''} {', '.join(nombres)}"
    dias = ciclo.get("dias_para_cierre")
    if ciclo.get("estado") == "vencida":
        return f"{texto} (el cierre ya pasó)"
    if dias is not None:
        return f"{texto}, cierra en {dias} día{'s' if dias != 1 else ''}"
    return texto


def etiqueta_condicion(tipo: str) -> str:
    return ETIQUETA_CONDICION.get(tipo, tipo.replace("_", " "))


def _resumir_condiciones(r: Json) -> str:
    """«Condiciones de N oferentes: Redes validez corta, Aqua anticipo alto...»."""
    marcas = [f"{o['oferente']} {etiqueta_condicion(h['tipo'])}"
              for o in r["oferentes"] for h in o["hallazgos"]]
    n = len(r["oferentes"])
    base = f"Condiciones de {n} oferente{'s' if n != 1 else ''}"
    return f"{base}: {', '.join(marcas)}" if marcas else f"{base}: sin hallazgos de condiciones"


def resumir(nombre: str, resultado: Json) -> str:
    """Una línea legible del resultado, para la bitácora."""
    if "error" in resultado:
        return f"Error: {resultado['error']}"
    r = resultado
    if nombre == "listar_cotizaciones":
        item = sum(1 for d in r.get("itemizado_dudosas") or [] if d["estado"] == "pendiente")
        extra = (f"; {plural(item, 'línea dudosa', 'líneas dudosas')} del itemizado"
                 if item else "")
        cots = plural(len(r["cotizaciones"]), "cotización", "cotizaciones")
        return f"{cots} en {r['licitacion']}{_faltan(r)}{extra}"
    if nombre == "leer_cotizacion":
        cuadra = {True: "cuadra", False: "no cuadra", None: "sin total declarado"}[r["cuadra"]]
        neto = f"{r['neto_ofertado_clp']:,.0f}".replace(",", ".")
        return (f"{r['oferente']}: {plural(r['n_lineas'], 'línea')}, neto ${neto}, {cuadra}, "
                f"{plural(len(r['lineas_dudosas']), 'dudosa')}")
    if nombre == "comparar_con_oferentes":
        if not r["alertas"]:
            return f"{r['oferente']}: sin alertas"
        tipos = ", ".join(sorted({tipo_hallazgo(a["tipo"]) for a in r["alertas"]}))
        return f"{r['oferente']}: {plural(r['n_alertas'], 'alerta')}: {tipos}"
    if nombre == "condiciones_comerciales":
        return _resumir_condiciones(r)
    if nombre == "precio_historico":
        texto = r.get("mediana_texto")
        hist = f"mediana {texto}" if texto else "historia insuficiente"
        pub = " · con referencia pública" if r["referencia_publica"] else ""
        return (f"{r['codigo']} región {r['region']}: {hist}, en "
                f"{plural(r['n_registros'], 'registro')}{pub}")
    if nombre == "ficha_proveedor":
        con = sum(1 for c in r["contratos"] if c["aumento_pct"] > 0)
        cierres = r.get("cierres_reales") or []
        real = (f"; último cierre real: {cierres[0]['obra']} con aumento "
                f"{porcentaje_dato(cierres[0]['aumento_obra_pct'])} y "
                f"{plural(cierres[0]['atraso_dias'], 'día')} de atraso"
                if cierres else "")
        return (f"{r['oferente']}: PPC {r['ppc']}, {con} de {len(r['contratos'])} contratos "
                f"con aumento de obra{real}")
    if nombre == "redactar_consulta":
        return f"Borrador ({r['generado_por']}): {r['asunto']}"
    if nombre == "consultas_registradas":
        respondidas = sum(1 for c in r["consultas"] if c["estado"] == "respondida")
        return (f"{plural(len(r['consultas']), 'consulta registrada', 'consultas registradas')}, "
                f"{respondidas} respondida{'' if respondidas == 1 else 's'}")
    if nombre == "versiones_cotizacion":
        c = r["cambios"]
        if c is None:
            return (f"{r['oferente']}: {plural(len(r['versiones']), 'versión', 'versiones')}, "
                    f"vigente v{r['vigente']}")
        pct = c["total"]["diferencia_pct"]
        n = sum(c["resumen"][k] for k in ("agregadas", "quitadas", "modificadas"))
        total = f" y el total {variacion(pct)}" if pct is not None else ""
        return (f"{r['oferente']}: v{c['a']} frente a v{c['de']}, "
                f"{plural(n, 'partida cambió', 'partidas cambiaron')}{total}")
    if nombre == "preguntar_a_la_persona":
        return "Pregunta registrada para la persona"
    if nombre == "presupuesto":
        if r["total_presupuesto_clp"] is None:
            return "Sin presupuesto del estudio cargado"
        partes = ", ".join(
            f"{o['corto']} {frente_al_presupuesto(o['vs_presupuesto']['diferencia_pct'])}"
            for o in r["oferentes"] if o["vs_presupuesto"])
        marca = " (ficticio)" if r["ficticio"] else ""
        bajas = plural(len(r["alertas_presupuesto"]), "partida", ninguno="ninguna partida")
        return f"Frente al presupuesto{marca}: {partes}; {bajas} con presupuesto bajo"
    if nombre == "ranking":
        top = r["oferentes"][0] if r["oferentes"] else None
        return (f"Criterio {r['preset']}: lidera {top['oferente']} ({top['puntaje']} pts)"
                if top else f"Criterio {r['preset']}: sin oferentes")
    return "Revisión cerrada"
