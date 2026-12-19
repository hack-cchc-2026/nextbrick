"""Partidas del kit, copiadas a mano del paquete «Documentación Tipo Hack 2026 CChC» (ficticio).

Origen: hoja «Presupuesto» de `01_Presupuesto_A_Edificio_Mirador_Los_Aromos.xlsx` (capítulos 4 y
5) y de `01_Presupuesto_B_Condominio_Parque_Los_Boldos.xlsx` (capítulos 5 y 6): ítem,
descripción, unidad, cantidad y P.U. en UF sin IVA. Los archivos de la organización no se copian
al repo; aquí solo queda el dato que usa el kit. El código NextBrick (`NB-ESP-MAT-NNN`) y los
sinónimos son del kit: se cargan con `POST /catalogo/importar` antes de crear las licitaciones.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Partida:
    item: str          # ítem en el presupuesto de la organización
    codigo: str        # código NextBrick del kit
    nombre: str        # descripción tal como la trae el presupuesto (y nombre en el catálogo)
    unidad: str
    cantidad: float
    pu_uf: float       # P.U. del presupuesto de la organización (UF, sin IVA)
    especialidad: str
    sinonimo: str      # otra forma de escribirla, registrada en el catálogo del kit


# --- sanitarias (mismas partidas en A y B; cambian cantidad y P.U.) -------------------------

_SAN = {
    "5.1": ("NB-SAN-APO-001", "Agua potable fría y caliente (PPR) por departamento", "un",
            "Red agua potable PPR fría y caliente (depto)"),
    "5.2": ("NB-SAN-ALC-001", "Alcantarillado y ventilaciones (PVC sanitario) por departamento",
            "un", "Red alcantarillado y ventilación PVC (depto)"),
    "5.3": ("NB-SAN-ALL-001", "Aguas lluvias (bajadas, canaletas, drenes)", "gl",
            "Evacuación de aguas lluvias"),
    "5.4": ("NB-SAN-GAS-001", "Red de gas natural interior y medidores", "un",
            "Red gas natural interior + medidores (depto)"),
    "5.5": ("NB-SAN-CAL-011", "Calefont ionizado 11 L tiro forzado", "un",
            "Calefón ionizado 11 lts tiro forzado"),
    "5.6": ("NB-SAN-BOM-001", "Sala de bombas: estanque acumulación + equipo presurizador", "gl",
            "Sala de bombas (estanque + presurizador)"),
    "5.7": ("NB-SAN-INC-001", "Red húmeda y red seca contra incendio", "gl",
            "Redes contra incendio (húmeda y seca)"),
    "5.8": ("NB-SAN-PEL-001", "Planta elevadora de aguas servidas subterráneo", "gl",
            "Planta elevadora aguas servidas"),
}


def _san(item: str, cantidad: float, pu_uf: float) -> Partida:
    codigo, nombre, unidad, sinonimo = _SAN[item]
    return Partida(item, codigo, nombre, unidad, cantidad, pu_uf, "sanitarias", sinonimo)


B_SANITARIAS = (
    _san("5.1", 12, 55.8), _san("5.2", 12, 34.2), _san("5.3", 1, 153.0),
    _san("5.4", 12, 21.6), _san("5.5", 12, 8.55),
)

A_SANITARIAS = (
    _san("5.1", 108, 70.0), _san("5.2", 108, 42.0), _san("5.3", 1, 560.0),
    _san("5.4", 108, 24.0), _san("5.5", 108, 9.5), _san("5.6", 1, 2600.0),
    _san("5.7", 1, 1700.0), _san("5.8", 1, 620.0),
)


# --- eléctricas (B) --------------------------------------------------------------------------

def _ele(item: str, codigo: str, nombre: str, unidad: str, cantidad: float, pu_uf: float,
         sinonimo: str) -> Partida:
    return Partida(item, codigo, nombre, unidad, cantidad, pu_uf, "electricas", sinonimo)


B_ELECTRICAS = (
    _ele("6.1", "NB-ELE-INT-001",
         "Instalación eléctrica interior por departamento (tablero, circuitos, artefactos)", "un",
         12, 52.2, "Instalación eléctrica interior depto. (tablero + circuitos)"),
    _ele("6.2", "NB-ELE-SCO-001", "Servicios comunes: alumbrado, TDA, tablero general y fuerza",
         "gl", 1, 432.0, "Servicios comunes (alumbrado, TDA, TG y fuerza)"),
    _ele("6.3", "NB-ELE-CDE-001", "Corrientes débiles: citofonía IP, CCTV, datos y TV", "un",
         12, 13.5, "Corrientes débiles por depto. (citofonía, CCTV, datos, TV)"),
    _ele("6.4", "NB-ELE-EMP-001",
         "Empalme definitivo y medidores (incluye aporte a distribuidora)", "gl", 1, 342.0,
         "Empalme definitivo y medidores"),
)


# --- terminaciones (A). Quedan fuera 4.19 (hormigón afinado) y 4.21 (losa de terrazas): son
# obra gruesa, no de un subcontrato de terminaciones. --------------------------------------

def _ter(item: str, codigo: str, nombre: str, unidad: str, cantidad: float, pu_uf: float,
         sinonimo: str) -> Partida:
    return Partida(item, codigo, nombre, unidad, cantidad, pu_uf, "terminaciones", sinonimo)


A_TERMINACIONES = (
    _ter("4.1", "NB-TER-TAB-001",
         "Tabiquería metalcon/volcometal con yeso-cartón (RH en zonas húmedas)", "m2", 6598.8,
         0.6977, "Tabique metalcon con yeso-cartón (RH en húmedos)"),
    _ter("4.2", "NB-TER-ENL-001", "Enlucido de losas y pintura látex cielos", "m2", 5823.23,
         0.48, "Enlucido y pintura de cielos"),
    _ter("4.3", "NB-TER-CFA-001", "Cielo falso yeso-cartón RH en baños y cocinas", "m2",
         1790.78, 1.15, "Cielo falso volcanita RH baños y cocinas"),
    _ter("4.4", "NB-TER-POR-060", "Porcelanato 60x60 en zonas húmedas", "m2", 1790.78, 1.75,
         "Porcelanato 60x60 baños y cocinas"),
    _ter("4.5", "NB-TER-PFL-001", "Piso fotolaminado sobre manto acústico en recintos secos",
         "m2", 4905.23, 1.15, "Piso fotolaminado con manto acústico"),
    _ter("4.6", "NB-TER-POR-001", "Porcelanato en pasillos y hall de acceso", "m2", 952, 1.75,
         "Porcelanato pasillos y hall"),
    _ter("4.7", "NB-TER-CER-001", "Revestimiento cerámico muros de baños h=2,0 m", "m2",
         3570.21, 1.45, "Cerámica muros baños h=2,0 m"),
    _ter("4.8", "NB-TER-PIN-001", "Pintura interior muros (esmalte al agua)", "m2", 20938.5,
         0.27, "Pintura muros interiores esmalte al agua"),
    _ter("4.9", "NB-TER-FAC-001", "Fachada: pasta, imprimante y pintura elastomérica", "m2",
         2598.96, 0.95, "Fachada pasta + pintura elastomérica"),
    _ter("4.10", "NB-TER-VEN-001", "Ventanas PVC termopanel con quincallería", "m2", 835.38,
         6.8, "Ventanas PVC termopanel"),
    _ter("4.11", "NB-TER-PAC-001",
         "Puerta de acceso departamento (madera sólida, cerradura de seguridad)", "un", 108,
         10.5, "Puerta acceso depto. madera sólida"),
    _ter("4.12", "NB-TER-PIT-001", "Puertas interiores (MDF, marco y quincallería)", "un", 405,
         4.8, "Puertas interiores MDF"),
    _ter("4.13", "NB-TER-MCO-001", "Muebles de cocina (base + mural, cubierta cuarzo)", "ml",
         324, 10.0, "Muebles de cocina base + mural"),
    _ter("4.14", "NB-TER-CLO-001", "Closets en dormitorios", "un", 216, 14.0,
         "Closets dormitorios"),
    _ter("4.15", "NB-TER-ART-001", "Artefactos sanitarios y grifería (set por baño)", "un", 189,
         15.0, "Artefactos sanitarios y grifería"),
    _ter("4.16", "NB-TER-IMP-001",
         "Impermeabilización de cubierta y terrazas (membrana asfáltica)", "m2", 703.8, 1.35,
         "Impermeabilización cubierta y terrazas"),
    _ter("4.17", "NB-TER-BAR-001", "Barandas metálicas de escaleras y terrazas", "ml", 628.8,
         2.6, "Barandas metálicas escaleras y terrazas"),
    _ter("4.18", "NB-TER-SEN-001", "Demarcación y señalética estacionamientos", "un", 68, 1.2,
         "Demarcación y señalética de estacionamientos"),
    _ter("4.20", "NB-TER-AIS-040",
         "Aislación térmica interior muros perimetrales (EPS 40 mm + yeso-cartón)", "m2",
         2598.96, 1.05, "Aislación térmica EPS 40 mm muros perimetrales"),
)


def catalogo_del_kit() -> tuple[Partida, ...]:
    """Una partida por código (las sanitarias de A cubren las de B)."""
    vistas: dict[str, Partida] = {}
    for p in (*A_SANITARIAS, *B_ELECTRICAS, *A_TERMINACIONES):
        vistas.setdefault(p.codigo, p)
    return tuple(vistas.values())
