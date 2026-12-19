"""Tubería completa: emplazar → verificar → complementar. Un mismo resultado para SVG, DXF, CLI, MCP y API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .complementar import complementar
from .datos import Datos, ErrorDatos
from .emplazar import Emplazamiento, Posicion, emplazar
from .modelos import Lote, Normativa, Vit, Zona
from .verificar import Verificacion, frase_comparacion, verificar


@dataclass
class Evaluacion:
    verificacion: Verificacion
    complementos: dict[str, Any]
    definiciones: dict[str, str]
    normativa: Normativa | None = None  # para los dibujos (p. ej. el tope de altura del art. 6.2.9 en la vista 3D)
    contexto: Any = None  # entorno OSM del lote (`contexto.Contexto`), solo para los dibujos; no entra en `a_dict`

    @property
    def veredicto(self) -> str:
        return self.verificacion.veredicto

    @property
    def regimen(self) -> str:
        return self.verificacion.regimen

    @property
    def emplazamiento(self) -> Emplazamiento:
        return self.verificacion.emplazamiento

    def a_dict(self) -> dict[str, Any]:
        """Resultado con la forma de ESQUEMAS.md («Resultados del motor») más claves extra."""
        v = self.verificacion
        d = v.a_dict()
        d["fichas"] = self.complementos["fichas"]
        d["costo_complementos_uf"] = self.complementos["costo_complementos_uf"]
        d["costo_complementos_clp"] = self.complementos.get("costo_complementos_clp")
        d["nota_costo"] = self.complementos.get("nota_costo")
        d["precios_ficticios"] = self.complementos.get("precios_ficticios", False)
        d["etiqueta_precios"] = self.complementos.get("etiqueta_precios")
        d["cantidades_estimadas"] = self.complementos.get("cantidades_estimadas", [])
        d["fuente_precios"] = self.complementos.get("fuente_precios")
        d["lote_poligono"] = [list(p) for p in v.lote.poligono]
        d["lote_frente_arista"] = v.lote.frente_arista
        d["ancho_calle_m"] = v.lote.ancho_calle_m
        return d


@dataclass
class EvaluacionAmbos:
    """Los dos regímenes del mismo lote, lado a lado."""

    general: Evaluacion
    art_6_2_9: Evaluacion

    regimen = "ambos"

    @property
    def comparacion(self) -> str:
        return frase_comparacion(self.general.verificacion, self.art_6_2_9.verificacion)

    @property
    def veredictos(self) -> dict[str, str]:
        return {"general": self.general.veredicto, "art_6_2_9": self.art_6_2_9.veredicto}

    def a_dict(self) -> dict[str, Any]:
        v = self.general.verificacion
        return {
            "vit": v.vit.id, "lote": v.lote.id, "regimen": "ambos", "veredictos": self.veredictos,
            "comparacion": self.comparacion, "general": self.general.a_dict(), "art_6_2_9": self.art_6_2_9.a_dict(),
        }


def evaluar_objetos(
    datos: Datos, vit: Vit, lote: Lote, zona: Zona | None, *, regimen: str = "general",
    posicion: Posicion | None = None, modo_distanciamiento: str = "por_fachada",
    emplazamiento: Emplazamiento | None = None, incluir_verdes: bool = False,
) -> Evaluacion | EvaluacionAmbos:
    """Evalúa objetos ya cargados. `regimen`: «general», «art_6_2_9» o «ambos» (→ `EvaluacionAmbos`)."""
    if regimen == "ambos":
        g, a = (evaluar_objetos(datos, vit, lote, zona, regimen=r, posicion=posicion,
                                modo_distanciamiento=modo_distanciamiento, emplazamiento=emplazamiento,
                                incluir_verdes=incluir_verdes) for r in ("general", "art_6_2_9"))
        return EvaluacionAmbos(g, a)  # type: ignore[arg-type]
    nv = datos.normativa()
    if emplazamiento is None:
        emplazamiento = emplazar(vit, lote, zona, nv, regimen=regimen, posicion=posicion,
                                 modo_distanciamiento=modo_distanciamiento)
    ver = verificar(vit, lote, zona, nv, emplazamiento, regimen=regimen, modo_distanciamiento=modo_distanciamiento)
    comp = complementar(ver, datos.fichas(), datos.handoff(), incluir_verdes=incluir_verdes)  # type: ignore[arg-type]
    return Evaluacion(ver, comp, nv.definiciones, nv, _contexto(datos, lote))  # type: ignore[arg-type]


def _contexto(datos: Datos, lote: Lote) -> Any:
    """El entorno OSM del lote para los dibujos. Si su archivo está roto, se avisa y se dibuja sin él:
    el contexto nunca cambia ni tumba un veredicto."""
    cargar = getattr(datos, "contexto_de", None)
    if cargar is None:
        return None
    try:
        return cargar(lote.id)
    except ErrorDatos as e:
        datos.avisos.append(f"Contexto del lote {lote.id} ilegible; se dibuja sin entorno ({e}).")
        return None


def evaluar(
    datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general", posicion: Posicion | None = None,
    modo_distanciamiento: str = "por_fachada", incluir_verdes: bool = False,
) -> Evaluacion | EvaluacionAmbos:
    """Evalúa la VIT `vit_id` en el lote `lote_id` (con `posicion` explícita o emplazamiento automático)."""
    vit = datos.vit(vit_id)
    lote = datos.lote(lote_id)
    zona = datos.zona_de_lote(lote)
    return evaluar_objetos(datos, vit, lote, zona, regimen=regimen, posicion=posicion,
                           modo_distanciamiento=modo_distanciamiento, incluir_verdes=incluir_verdes)
