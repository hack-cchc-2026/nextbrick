"""Genera tests/fixtures/data/: datos de prueba con LA MISMA FORMA que los archivos reales de
cad/data/ (oguc.json, zonas-termicas.json, zonas-sismicas.json, alternativas.json, VIT, lotes,
zonas y traspaso), con números elegidos para verificarlos a mano (ver tests/). Ejecutar con:

    uv run python tests/fixtures/generar_fixtures.py

Cuentas a mano usadas en los tests (vit-prueba: huella 8 × 10, 7,5 m, 3 viviendas, 240 m²):
- Distanciamiento OGUC a 7,5 m: pasa por los tres tramos → 4 m con o sin vano.
- Rasante 70° (región 05): 7,5 / tan 70° = 2,73 m; 60°: 4,33 m.
- prueba-01 (20 × 30, calle de 10 m): antejardín 3, laterales 6 y 6, fondo 17. COS 80/600 = 0,133.
  CC 240/600 = 0,4. Densidad bruta: 8,4 hab / (600 + 20 × 5) m² = 120 hab/ha ≤ 130 (la neta, 140, no cabría).
- prueba-02 (14 × 30): haría falta 8 + 4 + 4 = 16 m de ancho → no cabe.
- prueba-03 + vit-baja (5 m, 2 pisos): 3 m al lado con ventanas, 2,5 m al ciego: 8 + 5,5 = 13,5 ≤ 13,8;
  en modo conservador 8 + 6 = 14 > 13,8.
- angosto-629 (11 × 18 = 198 m²) bajo el art. 6.2.9: ciego adosado (0 m, sin distanciamiento ni rasante
  hacia ese deslinde) + 8 m de vivienda + 2,73 m de rasante de 70° (7,5 m de alto) al lado con ventanas
  = 10,73 m ≤ 11 m; 3 viviendas ≤ 4 (tramo 150–200 m²).
- fria-01: térmico 80 × 0,8 + 270 × 1,2 = 388 UF; fundación 25 + 80 × 2 = 185 UF; sanitario: fosa 60 UF;
  total 633 UF = 25.320.000 CLP a 40.000 CLP/UF.
"""

import json
import math
import shutil
from pathlib import Path

RAIZ = Path(__file__).parent / "data"
FICT = "Dato de prueba para los tests del motor; no es un dato real."


def escribir(rel, obj):
    p = RAIZ / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fuente(texto, url="https://example.org/fixture"):
    return {"texto": f"{texto} (fixture)", "url": url}


FUENTE_ZONA = fuente("Plan regulador de prueba · interpretación de los planos oficiales", "https://example.org/prc-prueba")

shutil.rmtree(RAIZ, ignore_errors=True)

# ---------------------------------------------------------------- VIT


def vit(id, nombre, huella, vanos, pisos, altura, unidades, sup, **extra):
    d = {
        "id": id, "nombre": nombre, "fabricante": "Fixture", "programa": "DS49", "codigo_aprobacion": None,
        "huella": huella, "fachadas": [{"arista": i, "con_vano": v} for i, v in enumerate(vanos)],
        "frente_arista": 0, "pisos": pisos, "altura_piso_m": 2.5, "altura_total_m": altura, "unidades": unidades,
        "sup_unidad_m2": sup / unidades, "sup_edificada_total_m2": sup, "habitantes_por_unidad": 2.8,
        "sistema_constructivo": "Paneles (fixture)",
        "aprobacion": {"zonas_termicas": ["A", "B", "C", "D"], "zona_sismica": 2, "suelo_tipo": "C",
                       "cobertura_regiones": ["05", "10", "13"], "fundacion_tipo": "zapata corrida", "pisos_max": 3},
        "fuentes": [fuente("Ficha de prueba", f"https://example.org/{id}")],
        "observaciones": ["fixture"], "ficticio": True, "nota_ficticio": FICT, "clave_desconocida": 123,
    }
    d.update(extra)
    return d


escribir("vit/vit-prueba.json", vit("vit-prueba", "Casa de prueba 3 pisos", [[0, 0], [8, 0], [8, 10], [0, 10]],
                                    [True, True, True, False], 3, 7.5, 3, 240))
escribir("vit/vit-baja.json", vit("vit-baja", "Casa de prueba 2 pisos", [[0, 0], [8, 0], [8, 10], [0, 10]],
                                  [True, True, True, False], 2, 5.0, 2, 160))
escribir("vit/baumax-ejemplo.json", vit(
    "baumax-ejemplo", "Pequeño Condominio 3 pisos (ejemplo de ESQUEMAS.md)", [[0, 0], [8.2, 0], [8.2, 8.1], [0, 8.1]],
    [True, True, True, False], 3, 7.5, 3, 169.26,
    aprobacion={"zonas_termicas": ["A", "B", "C", "D"], "zona_sismica": 2, "suelo_tipo": None,
                "cobertura_regiones": None, "fundacion_tipo": None, "pisos_max": None},
))

# ---------------------------------------------------------------- Lotes


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def rotar(pts, grados):
    a = math.radians(grados)
    c, s = math.cos(a), math.sin(a)
    return [[round(c * x - s * y, 9), round(s * x + c * y, 9)] for x, y in pts]


def lote(id, nombre, pol, zona="ZP1", comuna="Comuna Prueba", region="05", frente=0, ancho=10.0,
         suelo="C", agua=True, alc=True, dist=0, pend=2.0, centro=(-71.695, -33.395), **extra):
    d = {
        "id": id, "nombre": nombre, "ficticio": True, "nota_ficticio": FICT, "comuna": comuna,
        "region_codigo": region, "centro": {"lon": centro[0], "lat": centro[1]}, "zona": zona,
        "poligono": pol, "frente_arista": frente, "ancho_calle_m": ancho,
        "suelo": {"tipo": suelo, "ficticio": True},
        "sanitario": {"agua_potable_red": agua, "alcantarillado_red": alc, "distancia_red_m": dist, "ficticio": True},
        "pendiente_pct": pend, "historia": "fixture",
    }
    d.update(extra)
    return d


FRIA = dict(zona="ZF1", comuna="Comuna Fría", region="10", centro=(-72.995, -41.315))
ALTA = dict(zona="ZA1", comuna="Comuna Alta", region="13", centro=(-70.305, -33.355))
escribir("lotes/lotes-ejemplo.json", {"nota": "Lotes de prueba (fixture).", "lotes": [
    lote("prueba-01", "Lote 20 × 30, cabe", rect(20, 30)),
    lote("prueba-02", "Lote 14 × 30, angosto", rect(14, 30)),
    lote("prueba-03", "Lote 13,8 × 30: cabe solo mirando fachada por fachada (vit-baja)", rect(13.8, 30)),
    lote("fria-01", "Lote en zona fría, sin alcantarillado", rect(20, 30), suelo="D", alc=False, dist=180, pend=8.0, **FRIA),
    lote("sindato-01", "Lote en zona con datos incompletos", rect(20, 30), zona="ZS1", centro=(-71.685, -33.395)),
    lote("norte-01", "Lote 20 × 30 con la calle al norte", rect(20, 30), frente=2),
    lote("girado-01", "Lote 20 × 30 girado 30°", rotar(rect(20, 30), 30)),
    lote("quisco-ejemplo", "Lote del ejemplo de ESQUEMAS.md (15 × 25)", rect(15, 25), ancho=12.0),
    lote("angosto-629", "Lote 11 × 18: solo cabe adosado (art. 6.2.9)", rect(11, 18)),
    lote("alta-01", "Lote en comuna con zona térmica por altitud, a 2.300 msnm", rect(20, 30), altitud_m=2300, **ALTA),
    lote("alta-02", "Lote en comuna con zona térmica por altitud, sin altitud", rect(20, 30), **ALTA),
]})

# ---------------------------------------------------------------- Zonas


def props(**kw):
    base = {
        "comuna": "Comuna Prueba", "region_codigo": "05", "zona": None, "nombre": None,
        "usos_permitidos_txt": "Residencial: vivienda. Equipamiento.", "usos_prohibidos_txt": "Industria.",
        "vivienda_permitida": True, "sdpm_m2": 150.0, "cos": 0.4, "cc": 1.2, "altura_max_m": 10.5,
        "altura_max_pisos": None, "antejardin_m": 3.0, "distanciamiento": {"tipo": "oguc"},
        "rasante": {"tipo": "oguc"}, "agrupamiento": "aislado", "densidad_hab_ha": 130.0,
        "fuente": FUENTE_ZONA, "crudo": {"ZONA": kw.get("zona")}, "observaciones": [],
    }
    base.update(kw)
    return base


ZP1 = props(zona="ZP1", nombre="Zona de prueba 1")
ZS1 = props(zona="ZS1", nombre="Zona sin datos", vivienda_permitida=None, sdpm_m2=None, cos=None,
            altura_max_m=None, antejardin_m=None, distanciamiento=None, rasante=None, densidad_hab_ha=None,
            usos_permitidos_txt="Según ordenanza.", agrupamiento=["aislado", "pareado"])
ZF1 = props(zona="ZF1", nombre="Zona fría 1", comuna="Comuna Fría", region_codigo="10", sdpm_m2=200.0,
            cos=0.5, cc=1.5, altura_max_m=9.0, antejardin_m=2.0,
            distanciamiento={"tipo": "valor", "metros": 3.0}, rasante={"tipo": "valor", "grados": 60},
            densidad_hab_ha=400.0)
ZA1 = props(zona="ZA1", nombre="Zona alta 1", comuna="Comuna Alta", region_codigo="13")


def caja(x0, y0, x1, y1):
    return {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


def multi(*cajas):
    return {"type": "MultiPolygon", "coordinates": [c["coordinates"] for c in cajas]}


escribir("zonas/comuna-prueba.geojson", {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": ZP1, "geometry": multi(caja(-71.70, -33.40, -71.69, -33.39), caja(-71.72, -33.40, -71.71, -33.39))},
    # misma zona, otra variante (valores distintos), en otro lugar: el lote cae en la primera
    {"type": "Feature", "properties": {**ZP1, "cos": 0.1, "observaciones": ["variante de prueba"]},
     "geometry": caja(-71.80, -33.40, -71.79, -33.39)},
    {"type": "Feature", "properties": ZS1, "geometry": caja(-71.69, -33.40, -71.68, -33.39)},
]})
escribir("zonas/comuna-fria.geojson", {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": ZF1, "geometry": caja(-73.00, -41.32, -72.99, -41.31)},
]})
escribir("zonas/comuna-alta.geojson", {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": ZA1, "geometry": caja(-70.31, -33.36, -70.30, -33.35)},
]})
escribir("zonas/indice.json", [ZP1, ZS1, ZF1, ZA1])

# ---------------------------------------------------------------- Normativa (misma forma que cad/data/normativa)
FUENTE_OGUC = fuente("OGUC art. 2.6.3", "https://www.bcn.cl/leychile/navegar?idNorma=8201&idParte=100008850")
F629 = fuente("OGUC art. 6.2.9", "https://www.bcn.cl/leychile/navegar?idNorma=8201&idParte=100018684")
escribir("normativa/oguc.json", {
    "version": "fixture de pruebas", "fuente": FUENTE_OGUC,
    "datos": {
        "distanciamientos": {
            "articulo": "2.6.3", "texto_literal": "fixture", "fuente": FUENTE_OGUC, "version_norma": "fixture",
            "tramos": [
                {"altura_desde_m": 0.0, "incluye_limite_inferior": True, "altura_hasta_m": 3.5, "incluye_limite_superior": True,
                 "con_vano_m": 3.0, "sin_vano_m": 1.4, "etiqueta_literal": "Hasta 3,5 m"},
                {"altura_desde_m": 3.5, "incluye_limite_inferior": False, "altura_hasta_m": 7.0, "incluye_limite_superior": True,
                 "con_vano_m": 3.0, "sin_vano_m": 2.5, "etiqueta_literal": "Sobre 3,5 m y hasta 7,0 m"},
                {"altura_desde_m": 7.0, "incluye_limite_inferior": False, "altura_hasta_m": None, "incluye_limite_superior": None,
                 "con_vano_m": 4.0, "sin_vano_m": 4.0, "etiqueta_literal": "Sobre 7,0 m"},
            ],
        },
        "rasantes": {
            "articulo": "2.6.3", "fuente": FUENTE_OGUC, "resolucion_regiones": ["fixture: texto, no un ángulo (D.S. 57)"],
            "grados_por_region": {"01": 80, "02": 80, "03": 80, "04": 70, "05": 70, "06": 70, "07": 70, "08": 70,
                                  "09": 70, "10": 60, "11": 60, "12": 60, "13": 70, "14": 60, "15": 80, "16": 70},
        },
        "adosamiento": {"articulo": "2.6.2", "longitud_max_pct_deslinde": 40, "altura_max_m": 3.5,
                        "angulo_envolvente_grados": 45, "fuente": fuente("OGUC art. 2.6.2")},
        "densidad": {
            "articulo": "2.1.22", "habitantes_por_vivienda": 2.8, "habitantes_por_vivienda_cerca_transporte": 1.4,
            "factor_prc_en_viviendas_por_ha": 4, "superficie_de_calculo": "bruta",
            "superficie_bruta_incluye": "El predio más la franja de espacio público hasta el eje, de un ancho máximo de 30 m (fixture).",
            "fuente": fuente("OGUC art. 2.1.22"),
        },
        "definiciones": {
            "antejardin": {"texto": "Franja entre la reja y la línea donde puede empezar la casa.", "definicion_legal": "fixture", "fuente": FUENTE_OGUC},
            "rasante": {"texto": "Línea inclinada imaginaria que nace en el deslinde; el edificio no puede pasarla.", "fuente": FUENTE_OGUC},
            "distanciamiento": {"texto": "Distancia mínima entre la casa y el deslinde con el vecino.", "fuente": FUENTE_OGUC},
            "adosamiento": {"texto": "Construir pegado al deslinde.", "fuente": FUENTE_OGUC},
        },
        "excepciones_vivienda_social": [{"articulo": "6.2.9", "aplica_a": "fixture"}],
        "densificacion_predial_6_2_9": {
            "descripcion": "fixture",
            "superficie_predio_min_m2": 100,
            "unidades_max_por_superficie": [
                {"desde_m2": 100, "hasta_m2": 150, "incluye_hasta": True, "unidades_max": 2},
                {"desde_m2": 150, "hasta_m2": 200, "incluye_hasta": True, "unidades_max": 4},
                {"desde_m2": 200, "hasta_m2": None, "unidades_max": None, "nota": "El artículo no da la tabla sobre 200 m2; por confirmar con la DOM."},
            ],
            "pisos_max_hasta_4_unidades": 3,
            "adosamiento": {"porcentaje_max_deslinde": 60, "altura_max_m_por_pisos": {"1": 3.5, "2": 6.0, "3": 9.0}},
            "adosamiento_distancia_max_m": 0.5,
            "unidades_max_total": 12,
            "densidad_neta_max_viv_ha": 220,
            "pisos_max_hasta_12_unidades": 5,
            "patio_min_m2_por_unidades": [{"desde": 1, "hasta": 4, "m2": 36}, {"desde": 5, "hasta": 8, "m2": 60},
                                          {"desde": 9, "hasta": 12, "m2": 90}],
            "distanciamiento_m": {"con_vano": 2.5, "sin_vano": 1.4, "solo_hacia_predios_vecinos": True},
            "antejardin_min_m": 2.0,
            "patio_min_m2_hasta_4_viviendas": 36,
            "no_aplican_del_plan": ["cos", "cc", "altura_max", "densidad"],
            "rasantes": "no mencionadas en el artículo, que solo deja fuera normas del plan: rigen las de la OGUC",
            "condiciones": [
                {"id": "uso_residencial", "texto": "El plan admite el uso residencial con destino vivienda.", "verificable": "motor"},
                {"id": "superficie_min", "texto": "El predio mide al menos 100 m2.", "verificable": "motor"},
                {"id": "unidades_por_superficie", "texto": "La cantidad de viviendas no supera el máximo para la superficie del predio.", "verificable": "motor"},
                {"id": "patio_min", "texto": "Queda un patio de al menos 36 m2.", "verificable": "motor"},
                {"id": "beneficiarios", "texto": "Las viviendas son para beneficiarios de programas habitacionales del Estado.", "verificable": "por_confirmar"},
            ],
            "fuente": F629, "version_norma": "fixture",
        },
    },
    "observaciones": ["fixture"],
})
escribir("normativa/zonas-termicas.json", {
    "version": "fixture", "fuente": fuente("Zonificación térmica"),
    "datos": {"comunas": {
        "Comuna Prueba": {"region_codigo": "05", "zona": "C", "posibles_zonas": None, "regla": None, "fuente": fuente("ZT Comuna Prueba")},
        "Comuna Fría": {"region_codigo": "10", "zona": "F", "posibles_zonas": None, "regla": None, "fuente": fuente("ZT Comuna Fría")},
        "Comuna Alta": {"region_codigo": "13", "zona": None, "posibles_zonas": ["D", "H"],
                        "regla": "Por altitud: D si altitud < 2.000 msnm; H si altitud ≥ 2.000 msnm (fixture)",
                        "fuente": fuente("ZT Comuna Alta")},
    }},
})
escribir("normativa/zonas-sismicas.json", {
    "version": "fixture", "fuente": fuente("NCh433"),
    "datos": {
        "comunas": {
            "Comuna Prueba": {"region_codigo": "05", "zona_sismica": 2, "origen": "tabla", "fuente": fuente("NCh433 Comuna Prueba")},
            "Comuna Fría": {"region_codigo": "10", "zona_sismica": 3, "origen": "figura", "fuente": fuente("NCh433 Comuna Fría")},
            "Comuna Alta": {"region_codigo": "13", "zona_sismica": None, "origen": "figura", "posibles_zonas": [1, 2],
                            "fuente": fuente("NCh433 Comuna Alta")},
        },
        "tipos_suelo": {s: {"descripcion": "fixture"} for s in "ABCDEF"},
    },
})

# ---------------------------------------------------------------- Complementos (misma forma que cad/data/complementos)


def partida(cod, unidad, por, zonas=None):
    p = {"codigo_nb": cod, "unidad": unidad, "cantidad_por": por}
    if zonas:
        p["aplica_zonas"] = zonas
    return p


def alt(id, titulo, tipo, partidas, aplica_si, mas_verde=False, eje="riesgo", url="https://example.org/alt"):
    return {
        "id": id, "titulo": titulo, "tipo": tipo, "mas_verde": mas_verde,
        **({"mas_verde_eje": eje} if mas_verde else {}),
        "que_cambia": f"{titulo} (fixture)", "gana": {"eje": eje, "texto": "fixture", "orden_de_magnitud": None},
        "cuesta": {"texto": "fixture", "especialidades": ["fixture"], "partidas_nb": partidas},
        "fuente": {"texto": "Fuente de prueba", "url": url}, "fuentes_adicionales": [], "aplica_si": aplica_si,
    }


TODAS_ZT = list("ABCDEFGHI")
escribir("complementos/alternativas.json", {
    "version": "fixture", "descripcion": "fixture",
    "convenciones": {"unidades": ["m", "m2", "m3", "un", "kg", "gl"], "aplica_si": "fixture"},
    "fichas": [
        {"id": "termico", "titulo": "Paquete térmico", "se_gatilla_si": "zona térmica del lote fuera de A–D",
         "se_gatilla_si_regla": {"zona_termica_lote_fuera_de": ["A", "B", "C", "D"]},
         "fuente_gatillo": fuente("Res. Ex. 59"), "base": {"titulo": "Envolvente A–D", "descripcion": "fixture", "zona_referencia": "D"},
         "lo_que_agrega_el_lote": {"descripcion": "fixture", "items": [
             {"id": "techumbre", "texto": "Más aislación en la techumbre.", "aplica_si": {"zona_termica_lote": ["E", "F", "G", "H", "I"]},
              "partidas_nb": [partida("NB-TER-TEC-000", "m2", "m2_cubierta")], "fuente": fuente("techumbre")},
             {"id": "permeabilidad", "texto": "Ventanas más herméticas.", "aplica_si": {"zona_termica_lote": ["G", "H", "I"]}, "partidas_nb": []},
         ]},
         "nota_alternativas": "fixture", "alternativas_excluyentes": [["eifs_exterior", "aislacion_interior"]],
         "alternativas": [
             alt("eifs_exterior", "Aislación exterior", "envolvente",
                 [partida("NB-TER-EIFS-060", "m2", "m2_fachada", ["E"]), partida("NB-TER-EIFS-090", "m2", "m2_fachada", ["F"])],
                 {"zona_termica_lote": ["E", "F", "G", "H", "I"]}, mas_verde=True, eje="energia_en_uso"),
             alt("aislacion_interior", "Aislación por dentro", "envolvente",
                 [partida("NB-TER-EPSI-080", "m2", "m2_fachada", ["F"])], {"zona_termica_lote": ["E", "F"]}, eje="energia_en_uso"),
             alt("ventanas_menor_u", "Ventanas de menor U", "envolvente", [partida("NB-VEN-DVH-000", "m2", "m2_ventana")],
                 {"zona_termica_lote": ["E", "F", "G", "H", "I"], "pct_ventanas_vit_supera_maximo_zona": True}, eje="energia_en_uso"),
             alt("sin_fuente", "Alternativa sin fuente", "envolvente", [], {"zona_termica_lote": TODAS_ZT}, url=None),
         ],
         "exigencias_por_zona": {"norma": "OGUC art. 4.1.10 (fixture)", "unidades": {"u": "W/m²K"},
                                 "zonas": {"D": {"muro_u_max": 0.8, "techumbre_u_max": 0.38, "ventanas_pct_max": {}},
                                           "F": {"muro_u_max": 0.45, "techumbre_u_max": 0.28, "ventanas_pct_max": {}}}},
         "advertencias": [{"texto": "fixture", "fuente": fuente("advertencia")}]},
        {"id": "fundacion", "titulo": "Fundación", "se_gatilla_si": "suelo peor que el aprobado",
         "se_gatilla_si_regla": {"suelo_tipo_lote_peor_que_aprobacion": True}, "fuente_gatillo": fuente("Res. Ex. 59"),
         "base": {"titulo": "Fundación tipo", "descripcion": "fixture"},
         "lo_que_agrega_el_lote": {"descripcion": "fixture", "items": [
             {"id": "estudio_suelos", "texto": "Estudio de suelos.", "partidas_nb": [partida("NB-EST-EMS-000", "gl", "un_lote")]},
         ]},
         "nota_alternativas": "fixture", "alternativas_excluyentes": [],
         "alternativas": [
             alt("losa_fundacion", "Losa de fundación", "fundacion", [partida("NB-FUN-LOSA-000", "m2", "m2_cubierta")],
                 {"suelo_tipo_lote": ["D", "E", "F"]}),
             alt("mejoramiento_suelo", "Mejoramiento de suelo", "suelo", [partida("NB-MOV-EXC-000", "m3", "m3_excavacion")],
                 {"suelo_tipo_lote": ["D", "E", "F"]}),
             alt("pilotes", "Pilotes", "fundacion", [partida("NB-FUN-PIL-000", "m", "m_pilote")], {"suelo_tipo_lote": ["E", "F"]}),
             alt("hormigon_menos_clinker", "Hormigón con menos clínker", "material", [partida("NB-HOR-CADI-000", "m3", "m3_hormigon")],
                 {"suelo_tipo_lote": list("ABCDEF")}, mas_verde=True, eje="carbono_incorporado"),
         ],
         "advertencias": []},
        {"id": "sanitario", "titulo": "Conexión sanitaria", "se_gatilla_si": "sin red pública",
         "se_gatilla_si_regla": {"alcantarillado_red_lote": [False], "agua_potable_red_lote": [False], "combinar": "o"},
         "fuente_gatillo": fuente("Res. Ex. 59"), "base": {"titulo": "Instalación interior", "descripcion": "fixture"},
         "lo_que_agrega_el_lote": {"descripcion": "fixture", "items": [
             {"id": "arranque_y_union", "texto": "Arranque y unión domiciliaria.", "aplica_si": {"alcantarillado_red_lote": [True]},
              "partidas_nb": [partida("NB-APT-ARR-000", "un", "un_lote")]},
         ]},
         "nota_alternativas": "fixture", "alternativas_excluyentes": [["extension_red", "fosa_septica_infiltracion", "planta_compacta"]],
         "alternativas": [
             alt("extension_red", "Extensión de red", "conexion", [partida("NB-ALC-RED-000", "m", "m_red")], {"alcantarillado_red_lote": [False]}),
             alt("fosa_septica_infiltracion", "Fosa séptica", "solucion_particular", [partida("NB-ALC-FOSA-000", "un", "un_lote")],
                 {"alcantarillado_red_lote": [False]}),
             alt("planta_compacta", "Planta compacta", "solucion_particular", [partida("NB-ALC-PTAS-000", "un", "un_lote")],
                 {"alcantarillado_red_lote": [False]}),
             alt("aguas_grises", "Reúso de aguas grises", "complemento", [partida("NB-AGR-PTG-000", "un", "un_lote")],
                 {"alcantarillado_red_lote": [True, False]}, mas_verde=True, eje="agua_en_uso"),
         ],
         "advertencias": []},
    ],
})

# ---------------------------------------------------------------- Traspaso de los pasos 01–06 (contrato acordado)


def precio(cod, region, unidad, uf, n, insuf=False):
    return {"codigo_nb": cod, "region": region, "unidad": unidad, "uf_por_unidad": uf, "n_registros": n,
            "historia_insuficiente": insuf, "fuentes": [{"texto": "cotización de prueba", "url": "https://example.org/precio"}]}


escribir("handoff/ejemplo-pasos-01-06.json", {
    "licitacion": {"id": "lic-prueba", "nombre": "Licitación de prueba", "region": "10", "comuna": "Comuna Fría"},
    "proyecto_tipo": {"codigo_vit": "vit-prueba", "nombre": "Casa de prueba 3 pisos", "unidades": 3},
    "uf_del_dia": {"fecha": "2026-12-18", "valor_clp": 40000.0, "fuente": "fixture"},
    "precios_uf": [
        precio("NB-TER-TEC-000", "10", "m2", 0.8, 5),
        precio("NB-TER-EIFS-090", "10", "m2", 1.2, 5),
        precio("NB-TER-EPSI-080", "10", "m2", 0.5, 2, insuf=True),
        precio("NB-EST-EMS-000", "10", "gl", 25.0, 4),
        precio("NB-FUN-LOSA-000", "10", "m2", 2.0, 4),
        precio("NB-ALC-RED-000", "10", "m", 0.9, 6),
        precio("NB-ALC-FOSA-000", "10", "un", 60.0, 3),
        precio("NB-ALC-PTAS-000", "10", "un", 180.0, 3),
        precio("NB-TER-EIFS-090", "05", "m2", 1.1, 7),
    ],
    "pesos_mandante": {"productividad": 40, "cadena_de_valor": 30, "seguridad": 10, "trabajadores": 10, "medio_ambiente": 10},
})
# ---------------------------------------------------------------- casos calculados a mano (forma de data/casos/casos-reales.json)

escribir("casos/casos-reales.json", {"casos": [
    {"id": "fx-cabe-20x30", "vit": "vit-prueba", "lote": "prueba-01", "regimen": "general", "veredicto_esperado": "cabe",
     "chequeos_esperados": {
         "ocupacion_suelo": {"estado": "cumple", "valor": 0.1333, "limite": 0.4, "tolerancia": 0.001},
         "densidad": {"estado": "cumple", "valor": 120.0, "limite": 130.0, "tolerancia": 0.1},
         "distanciamientos": {"estado": "cumple", "valor": 6.0, "limite": 4.0}},
     "calculo": "COS = 80 m² / 600 m² = 0,1333. Densidad: 3 viv × 2,8 = 8,4 hab en 600 + 20 × 5 = 700 m² → 120 hab/ha. "
                "Distanciamiento: (20 − 8) / 2 = 6 m; con 7,5 m de alto la OGUC exige 4 m.",
     "por_que_importa": "Caso base: un lote holgado donde todo cumple."},
    {"id": "fx-angosto-14", "vit": "vit-prueba", "lote": "prueba-02", "regimen": "general", "veredicto_esperado": "no_cabe",
     "chequeos_esperados": {
         "distanciamientos": {"estado": "no_cumple", "valor": 3.0, "limite": 4.0},
         "densidad": {"estado": "no_cumple", "valor": 171.43, "limite": 130.0, "tolerancia": 0.1}},
     "calculo": "(14 − 8) / 2 = 3 m < 4 m. Densidad: 8,4 hab en 420 + 14 × 5 = 490 m² → 171,43 hab/ha > 130.",
     "por_que_importa": "Un lote angosto falla por distanciamiento y por densidad."},
    {"id": "fx-629-angosto", "vit": "vit-prueba", "lote": "angosto-629", "regimen": "art_6_2_9",
     "veredicto_esperado": "cabe_sujeto_a_confirmacion",
     "chequeos_esperados": {
         "antejardin": {"estado": "cumple", "valor": 2.0, "limite": 2.0},
         "superficie_min": {"estado": "cumple", "valor": 198.0, "limite": 100.0},
         "condicion-unidades_por_superficie": {"estado": "cumple", "valor": 3, "limite": 4}},
     "calculo": "11 × 18 = 198 m² ≥ 100 m²; con ese tamaño el art. 6.2.9 permite hasta 4 viviendas; antejardín mín(3, 2) = 2 m; 0 + 8 + 2,73 = 10,73 m ≤ 11 m.",
     "por_que_importa": "Con el art. 6.2.9 el mismo lote angosto pasa adosado, sujeto a confirmar beneficiarios."},
]})
print("fixtures en", RAIZ)
