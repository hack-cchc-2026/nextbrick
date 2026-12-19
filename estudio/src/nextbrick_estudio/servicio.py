"""Une el motor (pasos 01–06) con el repositorio y arma las respuestas de la API.

Las licitaciones demo se procesan una vez, al primer uso, desde `estudio/demo/`.
El agente nunca adjudica: `adjudicar` solo registra la decisión de la persona.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from nextbrick_estudio import consultas, precios_publicos, respuestas
from nextbrick_estudio.ajuste import ajustados
from nextbrick_estudio.modelos import Cotizacion, Resultado, TipoAlerta
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import Recursos, clave_oferente, con_subidas, id_ficha
from nextbrick_estudio.ponderar import pesos_indicadores, pesos_pilares, ranking
from nextbrick_estudio.repositorio import Adjudicacion, EstadoHallazgo, Repositorio

logger = logging.getLogger("nextbrick.estudio.servicio")

Decision = Literal["confirmar", "descartar"]
ESTADO_DE: dict[str, EstadoHallazgo] = {"confirmar": "confirmada", "descartar": "descartada"}
Procesador = Callable[[Path, Recursos], Resultado]


class NoEncontrado(LookupError):
    pass


def _sinonimo(h: respuestas.Json) -> respuestas.Json:
    """Paso 09: lo que entró al diccionario al confirmar una partida dudosa."""
    return {"texto": h["texto_original"], "texto_normalizado": normalizar_texto(h["texto_original"]),
            "codigo": h["codigo"], "partida_nombre": h.get("partida_nombre")}


def _aprendido(h: respuestas.Json, aprendidos: Mapping[str, str]) -> respuestas.Json:
    """En las partidas dudosas: el sinónimo ya aprendido para su texto (o None)."""
    if h["tipo"] != TipoAlerta.CODIGO_DUDOSO.value:
        return {}
    clave = normalizar_texto(h.get("texto_original") or "")
    return {"sinonimo_aprendido": ({**_sinonimo(h), "codigo": aprendidos[clave]}
                                   if clave in aprendidos else None)}


class Servicio:
    def __init__(self, recursos: Recursos, repo: Repositorio,
                 resultados: Mapping[str, Resultado]) -> None:
        self._recursos = recursos
        self._repo = repo
        self._resultados = dict(resultados)
        self._combinados: dict[str, tuple[str, Resultado]] = {}

    @property
    def recursos(self) -> Recursos:
        return self._recursos

    @property
    def repo(self) -> Repositorio:
        return self._repo

    def resultado(self, licitacion_id: str) -> Resultado:
        """Salida de los pasos 01–05 (solo lectura: los modelos son inmutables), con las
        cotizaciones subidas desde la web sumadas. Se recalcula solo si cambian las subidas."""
        base = self.resultado_base(licitacion_id)
        subidas = self._subidas(licitacion_id)
        if not subidas:
            return base
        huella = hashlib.sha256(json.dumps(subidas, sort_keys=True, default=str)
                                .encode()).hexdigest()
        guardado = self._combinados.get(licitacion_id)
        if guardado is not None and guardado[0] == huella:
            return guardado[1]
        cots = tuple(Cotizacion.model_validate(d) for d in subidas)
        combinado = con_subidas(base, cots, self._recursos)
        self._combinados = {**self._combinados, licitacion_id: (huella, combinado)}
        return combinado

    def resultado_base(self, licitacion_id: str) -> Resultado:
        """La licitación tal como viene de su carpeta, sin subidas."""
        if licitacion_id not in self._resultados:
            raise NoEncontrado(f"No existe la licitación {licitacion_id}")
        return self._resultados[licitacion_id]

    def _subidas(self, licitacion_id: str) -> list[dict]:
        try:
            return [dict(d) for d in self._repo.cotizaciones_subidas(licitacion_id)]
        except Exception:
            logger.warning("No se pudieron leer las cotizaciones subidas", exc_info=True)
            return []

    def subir(self, licitacion_id: str, cotizacion: Cotizacion) -> bool:
        """Guarda una cotización subida desde la web. True si reemplazó la de ese oferente
        (sea una subida anterior o una de la carpeta de la licitación)."""
        base = self.resultado(licitacion_id)
        clave = clave_oferente(cotizacion.oferente)
        ya_estaba = any(clave_oferente(c.oferente) == clave for c in base.cotizaciones)
        self._repo.guardar_cotizacion_subida(licitacion_id, clave,
                                             cotizacion.model_dump(mode="json"))
        return ya_estaba

    _resultado = resultado

    def licitaciones(self) -> list[respuestas.Json]:
        """Listado corto, en el orden en que se cargaron (con las cotizaciones subidas)."""
        return [respuestas.resumen_licitacion(self._resultado(i), self._repo.adjudicacion(i))
                for i in self._resultados]

    def licitacion(self, licitacion_id: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        return respuestas.licitacion(r, self._repo.adjudicacion(licitacion_id))

    def hallazgos(self, licitacion_id: str) -> list[respuestas.Json]:
        r = self._resultado(licitacion_id)
        decisiones = self._repo.decisiones(licitacion_id)
        de_alertas = [respuestas.hallazgo_alerta(a, r, decisiones.get(a.id, "pendiente"))
                      for a in r.alertas]
        cfg = self._recursos.config
        fichas = [f for f in r.fichas if respuestas.ficha_destaca(f, cfg.ppc_referencia)]
        de_fichas = [
            respuestas.hallazgo_ficha(f, id_, decisiones.get(id_, "pendiente"))
            for f in fichas for id_ in (id_ficha(licitacion_id, f.oferente),)
        ]
        aprendidos = self._repo.sinonimos_aprendidos() if any(
            a.tipo == TipoAlerta.CODIGO_DUDOSO for a in r.alertas) else {}
        return [{**h, **_aprendido(h, aprendidos),
                 "referencia_publica": precios_publicos.referencia(h.get("codigo"))}
                for h in de_alertas + de_fichas]  # solo respaldo: no toca alertas ni ranking

    def _ubicar(self, hallazgo_id: str) -> tuple[str, respuestas.Json]:
        for licitacion_id in self._resultados:
            for h in self.hallazgos(licitacion_id):
                if h["id"] == hallazgo_id:
                    return licitacion_id, h
        raise NoEncontrado(f"No existe el hallazgo {hallazgo_id}")

    def decidir(self, hallazgo_id: str, decision: Decision) -> respuestas.Json:
        licitacion_id, h = self._ubicar(hallazgo_id)
        estado = ESTADO_DE[decision]
        self._repo.guardar_decision(licitacion_id, hallazgo_id, estado)
        es_dudoso = h["tipo"] == TipoAlerta.CODIGO_DUDOSO.value
        if es_dudoso and estado == "confirmada" and h["codigo"]:
            self._repo.guardar_sinonimo(h["texto_original"], h["codigo"])  # paso 09
            return {**h, "estado": estado, "sinonimo_aprendido": _sinonimo(h)}
        if es_dudoso:
            self._repo.olvidar_sinonimos([h["texto_original"]])
        return {**h, "estado": estado, **({"sinonimo_aprendido": None} if es_dudoso else {})}

    def consulta(self, licitacion_id: str, hallazgo_id: str,
                 redactor: consultas.RedactorLLM | None) -> respuestas.Json:
        """Borrador de consulta al oferente; no envía nada (lo aprueba una persona).

        El borrador que escribió el modelo se guarda: el mismo hallazgo devuelve el mismo texto
        sin volver a pagar (`reiniciar` no lo borra). La plantilla no se guarda: es gratis."""
        h = next((x for x in self.hallazgos(licitacion_id) if x["id"] == hallazgo_id), None)
        if h is None:
            raise NoEncontrado(f"No existe el hallazgo {hallazgo_id} en {licitacion_id}")
        guardada = self._consulta_guardada(licitacion_id, hallazgo_id)
        if guardada is not None:
            return {**guardada, "desde_cache": True}
        borrador = consultas.consulta(h, redactor)
        if borrador["generado_por"] == "modelo":
            self._guardar_consulta(licitacion_id, hallazgo_id, borrador)
        return {**borrador, "desde_cache": False}

    def _consulta_guardada(self, licitacion_id: str, hallazgo_id: str) -> respuestas.Json | None:
        try:
            guardada = self._repo.consulta_guardada(licitacion_id, hallazgo_id)
        except Exception:
            logger.warning("No se pudo leer la consulta guardada", exc_info=True)
            return None
        return dict(guardada) if guardada is not None else None

    def _guardar_consulta(self, licitacion_id: str, hallazgo_id: str,
                          borrador: respuestas.Json) -> None:
        try:
            self._repo.guardar_consulta(licitacion_id, hallazgo_id, borrador)
        except Exception:
            logger.warning("No se pudo guardar la consulta redactada", exc_info=True)

    def ranking(self, licitacion_id: str, preset: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        descartadas = {i for i, e in self._repo.decisiones(licitacion_id).items()
                       if e == "descartada"}
        cfg = self._recursos.config
        rk = ranking(r.cotizaciones, ajustados(r.cotizaciones, r.alertas, descartadas),
                     r.fichas, preset, cfg)
        return respuestas.ranking(rk, cfg.nota_pilares)

    def adjudicar(self, licitacion_id: str, oferente: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        if oferente not in {c.oferente for c in r.cotizaciones}:
            raise NoEncontrado(f"{oferente} no cotizó en {licitacion_id}")
        adj = Adjudicacion(licitacion=licitacion_id, oferente=oferente,
                           registrada_en=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self._repo.guardar_adjudicacion(adj)
        return {"licitacion": licitacion_id, "oferente": oferente,
                "registrada_en": adj.registrada_en}

    def reiniciar(self, licitacion_id: str) -> respuestas.Json:
        """Vuelve la licitación a su estado inicial: hallazgos pendientes, sin adjudicación
        y sin los sinónimos que se aprendieron con sus partidas dudosas (demo repetible)."""
        r = self._resultado(licitacion_id)
        self._repo.reiniciar(licitacion_id)
        self._repo.olvidar_sinonimos(
            a.texto_original for a in r.alertas
            if a.tipo == TipoAlerta.CODIGO_DUDOSO and a.texto_original)
        return {"ok": True}

    def contexto_cad(self, licitacion_id: str, preset: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        cfg = self._recursos.config
        if preset not in cfg.presets:
            raise KeyError(preset)
        pilares = pesos_pilares(pesos_indicadores(cfg.presets[preset], cfg), cfg)
        return respuestas.contexto_cad(r, pilares, self._recursos.precios_complementos)

    def presets(self) -> list[str]:
        return list(self._recursos.config.presets)
