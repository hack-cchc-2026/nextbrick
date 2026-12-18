# Fact-check: sources for the CChC hack compliance agent (2026-12-18)

Scope: this checks the research note on reading a DXF, checking it against the OGUC, DDU circulars and the PRC, citing articles, and finding a zone where the design complies. Everything was checked against primary sources: GitHub repos and code, the PyPI JSON API, the vendor sites, the LeyChile JSON services and UI, minvu.gob.cl, and live queries to the geoide.minvu.cl ArcGIS REST API. The date of every check is 2026-12-18.

## Summary

- **Mostly right.** The sources exist and say roughly what the note claims. The OGUC is on LeyChile (idNorma 8201) and was amended 7 times in 2026, most recently by D.68 on 02-10-2026. The DDU purpose quote is accurate. geoide is public and can be queried by point, and the query works live.
- **Wrong on zoning parameters.** The note says the zone parameters "mostly aren't published as structured data". In fact geoide already holds full parameter tables (CC, COS, height, setback, rasante, antejardín, density, minimum lot size) for 4 comunas: Lo Barnechea, El Quisco, Puerto Varas and Nueva Imperial. Together they cover 149 zones, and PRI Valparaíso adds 26 more. That data is enough for the reverse search without parsing any PDFs.
- **Coverage is undersold.** "Coverage is patchy" isn't accurate: geoide has zone polygons for about 275 of 346 comunas. Those layers carry zone names and use lists only. MINVU labels them an "Interpretación de los planos oficiales", and some values look wrong.
- **The recommended MCP is weak at reading.** puran-water/autocad-mcp's ezdxf backend can open a DXF and read layers, polylines and hatch areas. It cannot return TEXT content or DIMENSION values. Calling ezdxf directly (about 25 lines, tested) does all of this and also renders the plan to SVG.
- **"Hosted" aecomcps is misleading.** It is a free Windows installer plus a gateway, and the cloud connector needs AutoCAD open on your PC. Only its DXF tools work without AutoCAD.
- **Biggest risk for the hack:** the drawing doesn't contain the data the checks need. Corridor widths, setbacks to the lot line, occupancy load and rasantes all have to be computed from layer conventions you define. Getting a DWG from the organizers would also add a conversion step (ODA or LibreDWG). Pin the DXF layer convention, and use DXF, before the hack.

### Verdicts (one line each)

| # | Claim | Verdict |
|---|---|---|
| 1 | puran-water/autocad-mcp, ezdxf headless backend | **Partly true**: it exists and runs headless, but its reading is partial (no text or dimension values) |
| 2 | best-cad-mcp quote and requirements | **Partly true**: the substance is right, but the quote isn't verbatim on any version checked |
| 3 | aecomcps: hosted, free, 2020–2027 + DXF | **Partly true**: free and 2020–2027 + DXF are correct; "hosted" is a gateway to a local Windows install |
| 4 | Most AutoCAD MCPs use COM on Windows | **Confirmed** (5 of 6 spot-checked), with notable exceptions |
| 5 | Simpler path: ezdxf direct, DWG via ODA or LibreDWG | **Confirmed**, and the note misses it |
| 6 | OGUC = DS 47/1992, on LeyChile | **Confirmed**: idNorma 8201, latest version 02-OCT-2026 |
| 7 | Amended often, several changes in 2026 | **Confirmed**: 7 decrees in 2026, 2 plus a correction notice in 2025 |
| 8 | DDU index by topic, purpose quote | **Confirmed**: domain is minvu.gob.cl; circulars also *interpret* |
| 9 | Articles for evacuation and setbacks | **Confirmed**: OGUC 4.2.3–4.2.29 and 2.6.1–2.6.3 / 2.6.11 |
| 10 | geoide zoning layers, Maule update, PRI Valparaíso and Chillán | **Partly true**: the examples are right, coverage is undersold, and 4 comunas do carry parameters |
| 11 | Point → zone query works | **Confirmed** (tested live) |
| 12 | MINVU "no longer keeps a repository" | **Confirmed** (MINVU slide deck, Sept 2025) |
| 13 | Parameters live in the Ordenanza Local (DO or municipal site); no national dataset | **Partly true**: newer PRCs are published on the municipal website with only a notice in the DO; no national dataset found apart from geoide's 4 comunas |
| 14 | CIP: no dataset, issued per property (LGUC 116 / OGUC 1.4.4) | **Confirmed**; there is no usable online CIP for a demo |

---

## A. Reading the drawing

### 1. puran-water/autocad-mcp: Partly true

- Source: https://github.com/puran-water/autocad-mcp (GitHub API, plus a clone at commit `6b4d1b0`, 2026-12-18)
- **Repo facts:** MIT license, 771 stars, 159 forks, created 2025-03-20, last push 2026-12-18T17:38Z (active).
- **Headless claim (confirmed):** the README backend table lists "ezdxf | Any platform | No (headless)". It also says: "The ezdxf headless backend works on any platform (Linux, macOS, WSL) for offline DXF generation without AutoCAD installed."
- **Can it read an existing DXF?** Partly. In `src/autocad_mcp/backends/ezdxf_backend.py`:
  - `drawing_open` → `ezdxf.readfile(path)` (DXF only; no DWG in headless mode)
  - `drawing_info` → layers, blocks, entity count, DXF version
  - `entity_list(layer)` → type, handle and layer per entity (modelspace only)
  - `entity_get` → LINE start/end, CIRCLE center/radius, LWPOLYLINE/POLYLINE points, bulges, **length and area**, HATCH **net area**
  - `layer_list`, `block_list`, `block_get_attributes`
  - **Missing:** `entity_get` returns no TEXT/MTEXT string and no DIMENSION measurement. Text and dimensions exist only as create operations. So room labels and dimension values can't be read through this server.
- **Verdict:** the server exists and runs headless, but its read surface is thin for compliance work. "Best fit" is arguable; see items 4 and 5.

### 2. best-cad-mcp (PyPI): Partly true

- Source: https://pypi.org/project/best-cad-mcp/ (JSON API) and https://github.com/LokmenoWer/best-cad-mcp
- **Release facts:** version **1.9.1**, released **2026-12-17**. The first release on PyPI is 1.3.5 (2026-06-17). MIT license, Python ≥3.11, OS classifier Windows. GitHub repo linked (81 stars, last push 2026-12-17).
- **Current text:** "A local, handle-first MCP server for agents that work with real AutoCAD drawings. Inspect a DWG, reason over structured geometry, plan guarded edits, validate the result, and export visual evidence…"
- **The note's quote is not verbatim.** "targets agents that need to inspect, reason about, modify, validate, and export real DWG drawings" appears in none of 1.4.9, 1.7.2, 1.8.0 or 1.9.1.
- **Requirements (confirmed):**
  - "Windows · AutoCAD 2020 or newer recommended, installed and licensed · AutoCAD and the MCP client running as the same Windows user"
  - "AutoCAD-facing tool calls are intentionally serialized … to preserve COM apartment safety."
- **Size:** 120, 217 or 328 tools depending on profile.

### 3. AutoCAD MCP (aecomcps): Partly true

- **Listing:** https://mcpservers.org/servers/aecomcps-com-autocad. Plain HTTP returns 403; I read it with a headless browser. Text: "Servidor MCP gratuito para AutoCAD 2020–2027 y archivos DXF. Claude, ChatGPT, Cursor y otros asistentes de IA dibujan, editan y revisan planos." The "hosted" box shows `npx add-mcp 'https://aecomcps.com/mcp/autocad'`.
- **Vendor pages:** https://aecomcps.com/autocad and https://aecomcps.com/guides/autocad-mcp-server. Quotes:
  - "AutoCAD MCP is free."
  - "AutoCAD 2020–2027 for the drawing tools"
  - "AutoCAD LT is not supported."
  - Tools can "read, check and write DXF files without AutoCAD"
  - Installer requires "Windows 10 or 11 (64-bit)"
- **Install:** the installer is `AutoCAD-MCP-Setup.exe` v0.12.8, from the GitHub releases repo `AECONNECT-MCPS/autocad-mcp-releases`. It installs the MCP server plus an AutoCAD plug-in.
- **What "hosted" actually is:** `https://aecomcps.com/mcp/autocad` is a cloud connector for claude.ai and ChatGPT that goes through the "AECO MCPs gateway". The guide says to "Sign in with the same … account as on your PC and keep AutoCAD open." So it relays to your local Windows install; it isn't a cloud CAD engine. A GET on the endpoint returns 405, which is normal for an MCP POST endpoint.
- **Who runs it:** the site footer says "Made by Shady Hefilla" and "an independent product", not affiliated with Autodesk. I found no company imprint. No source repo is listed (releases repo only).

### 4. "Most other AutoCAD MCP servers drive AutoCAD on Windows through COM": Confirmed, with exceptions

Spot-check of README files fetched through the GitHub API:

| Repo | Stars | How it talks to AutoCAD |
|---|---|---|
| daobataotie/CAD-MCP | 794 | `pywin32>=306 # Windows COM interface support` (COM) |
| zh19980811/Easy-MCP-AutoCad | 304 | "AutoCAD 2018+ (需支持 COM 接口 / with COM interface support)" (COM) |
| vigneshpbmenon/autocad-mcp-server | — | "Windows only (due to AutoCAD COM interface requirements)", "Requires AutoCAD to be running" (COM) |
| AnCode666/multiCAD-mcp | 236 | installs `pywin32` (COM) |
| ahmetcemkaraca/AutoCAD_MCP (archived → ACKaraca/AutoCAD_MCP) | — | "automating full AutoCAD on Windows", Windows platform badge |

Exceptions the note leaves out:

- **U-C4N/autocad-mcp ("AutoCAD MCP Pro"):** https://github.com/U-C4N/autocad-mcp. 635 stars, MIT, pushed 2026-12-11. "Live through COM on Windows, or headless through ezdxf anywhere", with "240+ tools to draw, edit and read DWG/DXF". Headless DWG goes through ODA File Converter. On paper it is a stronger headless reader than puran-water, but I checked the README only, not the code.
- **Autodesk's own AutoCAD/Civil 3D MCP server:** https://help.autodesk.com/cloudhelp/ENU/ADSKMCP-AutoCADCivil3DMcp/files/ADSKMCP_AutoCADCivil3DMcp_autodesk_autocad_civil_3d_mcp_html.html. It "runs locally inside the application". The only supported client listed is Autodesk Assistant, so it isn't usable from Claude.
- puran-water (AutoLISP file IPC) and aecomcps (.NET plug-in) also don't use COM.

### 5. Simpler path: ezdxf directly, DWG via ODA or LibreDWG. Confirmed, and the note misses it

- **ezdxf can't read DWG natively.** The odafc add-on docs (https://ezdxf.readthedocs.io/en/stable/addons/odafc.html) say "The ODA File Converter has to be installed by the user". `readfile()` converts DWG to a temporary DXF and loads it. The converter is available for Windows, macOS and Linux. On Linux you "may have to install the xvfb package" to suppress the converter's GUI; for macOS the docs say "no solution known". The ezdxf README on PyPI (1.4.5, 2026-10-16) confirms that DWG goes through the ODA interface.
- **LibreDWG:** https://github.com/LibreDWG/libredwg. GPL-3.0, release 0.15 on 2026-11-28. `dwg2dxf` "Converts a DWG to a DXF … About 90% coverage."
- **Tested locally (ezdxf 1.4.2):** in about 25 lines I created and re-read a DXF, then:
  - got LWPOLYLINE areas (240.0 and 16.0)
  - read the TEXT string ("PASILLO 1.00")
  - got the DIMENSION value through `get_measurement()` (16.0)
  - rendered the plan to SVG
- **Recommendation:** for a hack-day compliance checker, plain ezdxf inside your own tool or MCP is simpler and reads more than any of the MCP servers listed in the note.

---

## B. Rules to cite

### 6. OGUC on LeyChile: Confirmed

- URL: https://www.bcn.cl/leychile/navegar?idNorma=8201. JSON: `https://nuevo.leychile.cl/servicios/Navegar/get_norma_json?idNorma=8201`
- Metadata: Decreto 47, Ministerio de Vivienda y Urbanismo, "FIJA NUEVO TEXTO DE LA ORDENANZA GENERAL DE LA LEY GENERAL DE URBANISMO Y CONSTRUCCIONES". Promulgated 1992-04-16, published 05-JUN-1992.
- The UI shows **"Versión: Última Versión - 02-OCT-2026"** and **"Última modificación: 02-OCT-2026 - Decreto 68"**. LeyChile holds 107 versions.

### 7. Amended often, several 2026 changes: Confirmed

Source: LeyChile "Modificada por" list (`/servicios/Vinculaciones/get_vinculaciones?idNorma=8201&clase_vinculacion=modificacion&sentidoVinculacion=modifica_por`).

**2026: seven decrees**

| DO date | Decree | Subject (short) | Articles touched (sample) |
|---|---|---|---|
| 23-01-2026 (in force 23-02) | D.28 | adapt to Ley 20.582 (reconstruction) | 5.1.4, 5.1.6, 5.1.28, 7.1.x–7.5.x |
| 06-02-2026 | D.4 | clarify DS 57/2018 changes | 1.4.4, 2.1.2, 2.1.4, 2.1.10, 2.1.11 |
| 14-02-2026 | D.29 | Leyes 21.450, 21.455, 21.558 (territorial planning) | 1.1.2, 1.4.1, 2.1.x, 5.1.4–5.2.6 |
| 23-02-2026 (in force 25-04) | D.10 | enabling techniques as alternatives to permits | 1.6.x, 7.2.x, 7.3.x, 7.5.1 |
| 16-03-2026 | D.2 | expiry (caducidad) of building permits | — |
| 22-05-2026 (in force 22-06) | D.5 | voluntary urbanizations | — |
| 02-10-2026 | **D.68** | modernization plus reconstruction in catastrophe zones | 1.5.1, 2.1.17, 2.1.22, **2.4.1, 2.6.5, 2.6.6, 2.6.7, 2.6.9**, 2.6.19, 5.1.1 |

**2025:**

- D.2 (23-06-2025, health facilities in localities that only have an urban limit)
- correction notice (27-06-2025)
- D.21 (26-09-2025, viviendas económicas / densificación predial)
- D.15 of 2024 also came into force on 28-11-2025 (4.1.10, 5.1.6, 5.2.6 bis)

**Hack impact:** D.68 changed 2.6.5–2.6.9, the conjunto armónico bonuses: +50% coeficiente de constructibilidad and +25% height. It also changed 2.4.1 (parking). Any OGUC copy downloaded before October 2026 is stale.

I didn't check minvu.gob.cl news; LeyChile is the primary source.

### 8. DDU circulars index: Confirmed (one nuance)

- **Topic index:** https://www.minvu.gob.cl/elementos-tecnicos/circulares-division-de-desarrollo-urbano-ddu/ (the domain is **minvu.gob.cl**).
- **Topic pages relevant to the hack:**
  - "De la Arquitectura – Condiciones Generales de Seguridad"
  - "Normas Urbanísticas – Distanciamientos / Rasantes / Adosamientos"
  - "Índice de las Circulares Generales Vigentes"
- **Each topic page links the PDFs.** Examples: distanciamientos → `DDU-ESP-047-07.pdf`, `DDU-ESP-096-07.pdf`; adosamientos → 4 PDFs.
- **MINVU's own wording:** "Conforme a lo previsto en el artículo 4° de la Ley General de Urbanismo y Construcciones las circulares DDU tienen como propósito, impartir instrucciones sobre la aplicación de las disposiciones de la Ley General de Urbanismo y Construcciones y su Ordenanza General. En el desarrollo de sus contenidos se aborda la aplicación general de una determinada disposición sin vincularla con un caso específico." The note's paraphrase matches.
- **LGUC Art. 4** (LeyChile idNorma 13560): "…corresponderá, a través de la División de Desarrollo Urbano, **interpretar** las disposiciones de esta ley y su Ordenanza General, así como impartir las instrucciones … mediante circulares…"
- **Nuance:** the circulars are also the official interpretation, not only instructions. MINVU also publishes "específicas" circulars alongside the "generales".

### 9. Articles to cite: Confirmed (from the current LeyChile text)

Deep links take the form `https://www.bcn.cl/leychile/navegar?idNorma=8201&idParte=<id>`. I verified that `idParte=100018490` opens Art. 4.2.18 in "Última Versión - 02-OCT-2026".

**(a) Evacuation:** OGUC **Título 4 "De la Arquitectura", Capítulo 2 "De las Condiciones Generales de Seguridad"**

| Article | idParte | Rule |
|---|---|---|
| 4.2.3 | 100018468 | escape routes are sized by occupancy load (carga de ocupación) |
| 4.2.4 | 100018470 | occupancy table |
| 4.2.5 | 100018471 | "El ancho mínimo de cualquier sección de una vía de evacuación se determinará en base a la carga de ocupación…" |
| 4.2.6 | — | clear height 2,10 m |
| 4.2.10 | 100018480 | stairs: number and width table |
| 4.2.13 | 100018483 | max 40 m from a unit door to an evacuation stair |
| 4.2.17 | 100018489 | dead-end corridors: 10 m |
| **4.2.18** | **100018490** | "Los pasillos tendrán un ancho libre mínimo de medio centímetro por persona … con un ancho mínimo de 1,10 m." |
| 4.2.23–4.2.24 | — | escape doors (leaf ≥ 0,85 m, height ≥ 2 m) |

Capítulo 3 (4.3.x) covers fire safety.

**(b) Setbacks:**

- **2.6.1:** agrupamiento.
- **2.6.2** (100008849): adosamiento. "La longitud del adosamiento no podrá exceder del 40% de la longitud total del deslinde común…"
- **2.6.3** (100008850): "Las edificaciones aisladas deberán cumplir los distanciamientos a los deslindes … no podrán sobrepasar en ningún punto las rasantes…"
- **2.6.11** (100018453): optional alternative to rasantes.
- Antejardín values come from the PRC, not the OGUC.

---

## C. Zoning (PRC)

### 10. geoide.minvu.cl zoning layers: Partly true (the examples are right, coverage and content are mischaracterized)

**REST root:** https://geoide.minvu.cl/server/rest/services?f=json (ArcGIS Server 10.9.1). Folders: `Art55, Catastros, CI_DIPUTADOS, DDU_DGU, Hosted, Informacion_Externa, Informacion_Regional, IPT, LocatorCHL, NewFolder, Obras_Urbanas, Otros, PEGIR_2025, Planes_Programas, PQMB, Proyectos_Habitacionales, Prueba, Subsidios, Suelo, Urbano, Utilities, VISORES_EDICION`. `Urbano` and `Suelo` need a token.

**`IPT` folder:** 76 services, each published as a MapServer and a FeatureServer.

- **PRC by region (17):** Arica y Parinacota, Tarapacá, Antofagasta, Atacama, Coquimbo, Valparaíso, RM_Norte, RM_Sur, O'Higgins, Maule, Ñuble, Biobío, Araucanía, Los Ríos, Los Lagos, Aysén, Magallanes.
- **PRI:** Antofagasta, Araucanía, Área Rural, **Chillán–Chillán Viejo**, Coquimbo, Costero Atacama, Extensión urbana, Maule, O'Higgins, Tarapacá, **Valparaíso**.
- **Other:** PRMS, PRMC, PREMVAL, 3× PRDU, Limites_Urbanos, IPT_AREA_RIESGO, Patrimonio, Áreas_verdes_IPT.

**Maule claim (confirmed).** `IPT/PRC_Maule/MapServer/14` "PRC Maule" description: "Actualización Plan Regulador Comunal del Maule, Resolución N°14 promulgado el 05-02-2019, publicado en el Diario Oficial el 19-02-2019. Vectorización Uso de Suelo/Área de riesgo/Vialidad." The feature attribute `P_DO`, however, says 19/07/2019, which contradicts the description.

**Coverage.** I queried all 442 polygon layers with a zone field and got 281 distinct comuna strings, or **about 275 comunas** after removing typos and duplicates (out of 346). That isn't patchy.

**Official status.** The service metadata says "Interpretación de los planos oficiales". These layers are not the legal plan.

**Fields (standard schema).** `ZONA, NOM (nombre de zona), UPERM (usos permitidos), UPROH (usos prohibidos), REG, COM, LOC, P_DO, N_DOC, T_DO, OBS`. That gives zone names, free-text use lists and the source decree, but **no parameters**.

**Exceptions with full parameters.** These layers add `SDPM, COS, CC, AGRU, AMAXED, DIST, RAS, ANTJ, DEN` (plus `OBS_*`):

| Comuna | Layer | Polygons | Distinct zones | `P_DO` |
|---|---|---|---|---|
| Lo Barnechea | `PRC_RM_Norte/MapServer/13` | 2,341 | 73 | 09/10/2025 |
| El Quisco | `PRC_Valparaíso/MapServer/56` | 1,181 | 41 | 22/05/2025 |
| Puerto Varas | `PRC_Los_Lagos/MapServer/13` | 475 | 22 | 24/07/2025 |
| Nueva Imperial | `PRC_Araucania/MapServer/16` | 183 (121 with CC) | 13 | 26/07/2025 |
| PRI Valparaíso, "Uso de suelo" | `PRI_Valparaiso/MapServer/7` | — | 26 | — |

### 11. Point-in-zone query: Confirmed (tested)

- **Talca:** `PRC_Maule/MapServer/2/query?geometry=-71.6554,-35.4264&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=…` returned `ZONA U-1, "U-1 Centro Comercial", Resolución 342, P_DO 26/11/2011`.
- **Lo Barnechea:** `PRC_RM_Norte/MapServer/13/query` at (-70.5180, -33.3530) returned `ZEP-8 "Zona Equipamiento Preferente 8 pisos Densidad Alta", SDPM 600, CC 1.6, COS 0, AMAXED 14, DIST 8, RAS OGUC, ANTJ 7`.
- **`identify` across all layers also works.** `maxRecordCount` is 2000.
- **Data-quality warning:** "8 pisos" with `AMAXED` 14 and `COS` 0 looks inconsistent. Spot-check any zone used on stage against its ordenanza.

### 12. "MINVU no longer keeps its own repository": Confirmed

- **Source:** MINVU, "Asistencia Técnica – Portal IPT nacional" (09-09-2025), slide 4: https://www.minvu.gob.cl/wp-content/uploads/2025/09/Asistencia-Tecnica_Portal-IPT-nacional_09.09.2025.pdf
- **Quote:** "Ya no existe un "repositorio" o "servidor" o "almacenaje de datos" MINVU. El portal enlaza con los sitios de los organismos responsables. Si bien un gran porcentaje de la información hoy lleva al servidor MINVU, eso se irá extinguiendo en la medida que se actualicen los IPT."
- **What that implies:** geoide layers will go stale as PRCs are updated.
- **The portal itself:** https://portalipt.minvu.cl, announced by circular DDU 526 (14-08-2025, https://www.minvu.gob.cl/wp-content/uploads/2019/06/DDU-526-.pdf). It tracks IPT procedures; it is not a parameter database.
- Caveat: the source is a technical-assistance slide deck, not a formal policy page.

### 13. Parameters in the Ordenanza Local, no national dataset: Partly true

- **What a PRC contains.** OGUC 2.1.10: a PRC is made up of the Memoria, a sanitary feasibility study, the **"Ordenanza Local, que contendrá las disposiciones reglamentarias"** and Planos.
- **Where it is published now.** LGUC **Art. 28 septies** and OGUC **2.1.4** (current text):
  - the act approving an IPT "deberán publicarse en el sitio electrónico del organismo que los promulgue junto con la respectiva Ordenanza"
  - only an **aviso** goes in the Diario Oficial

  So newer PRCs are on the municipal (or GORE) website, and the DO carries only a notice. Older PRCs were published in full in the DO.
- **Structured national dataset: none found.**
  - datos.gob.cl CKAN API: `q=normas urbanisticas` returns 0 results.
  - `q=plan regulador` returns 67 results. These are mostly MINVU regional "PRC Región de …" zoning layers linking to ide.minvu.cl (Magallanes is listed as **CC Non-Commercial**) and municipal PDFs, such as the Municipalidad de Maule PRC PDFs from 2025.
  - The only structured parameter data I found is the 4 geoide comunas in item 10.
- **Not checked:** CChC, IDE Chile, Observatorio Urbano.

### 14. CIP: Confirmed (no usable online source for a demo)

- **LGUC Art. 116:** "La Dirección de Obras Municipales, a petición del interesado, emitirá un certificado de informaciones previas que contenga las condiciones aplicables al predio…". The same article lists every norma urbanística (uses, coeficientes, alturas, adosamientos, distanciamientos, antejardines, ochavos y rasantes, densidades, estacionamientos, …). That list is a ready-made schema for a synthetic CIP.
- **OGUC 1.4.4** (amended 2026 by D.4): the DOM, or the SEREMI where there is no DOM, issues it within 7 days (15 days without cadastral data). It applies to a "predio inscrito en el Conservador de Bienes Raíces".
- **Online:** MINVU's DOM en Línea (https://domenlinea.minvu.cl, https://www.minvu.gob.cl/dom-en-linea/) handles DOM procedures with **ClaveÚnica** in the comunas that use it. Its comuna and procedure lists are Google Drive files, which I didn't open.
- **Conclusion:** there is no public CIP dataset or API. A synthetic CIP is the right call for the demo.

---

## D. What the note gets wrong or misses (for the hack)

1. **Use the 4 geoide comunas that already carry parameters** (Lo Barnechea, El Quisco, Puerto Varas, Nueva Imperial: 149 zones) for the "find where it complies" search, instead of hand-building tables from PDFs. Spot-check them against each ordenanza and show a "fuente: interpretación MINVU" disclaimer.
2. **Skip the MCP for reading and call ezdxf directly.** puran-water's backend can't read text or dimension values. If you need DWG, convert it with ODA File Converter or LibreDWG first, or ask the organizers for DXF.
3. **The drawing doesn't contain the compliance inputs.** These all have to be derived:
   - corridor width: minimum width of a corridor polygon
   - setbacks: footprint-to-lot-line distance, so the lot polygon must be drawn
   - occupancy load: area × the 4.2.4 factor, which needs a use per room
   - rasantes: need heights, which a 2D plan doesn't give
   
   Fix a layer convention (`LOTE`, `HUELLA`, `PASILLO`, `RECINTO+uso`) and make the demo DXF match it.
4. **"Complies elsewhere" means more than numbers.** It also needs the permitted use (`UPERM`, free text), overlapping PRI/PRMS rules and risk areas (`IPT_AREA_RIESGO`). National OGUC rules (4.2.x, 2.6.3) travel with the design, so moving zones never fixes an evacuation failure.
5. **There is a missed "other route".** The conjunto armónico bonuses (OGUC 2.6.4–2.6.9: +50% CC, +25% height) were amended on 02-10-2026, so cite the current version.
6. **Freshness.** Use the OGUC as of 02-10-2026. MINVU says geoide data will thin out as PRCs are updated, so show each zone's `P_DO`/`N_DOC` and link to portalipt.minvu.cl.
7. **Licensing and safety.** Some MINVU PRC datasets are CC BY-NC (fine for a hackathon; flag it for anything commercial). geoide FeatureServers advertise edit capabilities: use read-only `query` calls only.

---

## E. Demo impact (visual, live on stage)

1. **What can be live and visual:**
   - **Map.** Pull geoide zones as GeoJSON (`.../MapServer/<id>/query?where=1=1&outSR=4326&f=geojson`, tested). Shade them by CC or height, pin the lot, and click to `identify` live, which returns the zone and its parameters in under a second. `MapServer/export` can also return a rendered PNG or SVG map image.
   - **Plan.** Render the DXF to SVG with ezdxf and recolor failing entities by handle or layer (for example a red corridor polygon with a "1,00 m < 1,10 m" label).
   - **Split screen.** Show "Lo Barnechea ZEP-8: FAILS (CC 1.6)" next to "El Quisco / Puerto Varas zone X: PASSES". Every check links to LeyChile, e.g. `navegar?idNorma=8201&idParte=100018490` for 4.2.18 and `100008850` for 2.6.3, which opens the exact article in its current version (tested).
2. **Can ezdxf render to SVG/PNG for a web UI? Yes.**
   - The drawing add-on (https://ezdxf.readthedocs.io/en/stable/addons/drawing.html) offers `SVGBackend` (since 1.1), `PyMuPdfBackend` (PDF or pixmap) and matplotlib `qsave` (PNG).
   - Tested: SVG output works.
   - Caveats: it needs Pillow; the default colors assume a dark background (white strokes), so set a light background or color policy for the web; no 3D; MTEXT is approximate.
3. **CORS / Leaflet / MapLibre: yes.**
   - geoide reflects any `Origin` in `Access-Control-Allow-Origin` with `allow-credentials: true` on GET and on the OPTIONS preflight (tested).
   - It supports `f=geojson` and PBF. Data is stored in EPSG:32719, but `outSR=4326` works.
   - MapLibre can load the GeoJSON URLs directly. esri-leaflet targets exactly this kind of ArcGIS Server, but I didn't test it in a browser.
   - `maxRecordCount` is 2000, so Lo Barnechea (2,341 polygons) needs 2 pages. Pre-fetch and cache static GeoJSON for stage reliability.
4. **Scale for the "wow":**
   - The reverse search can run live over **149 parameterized zones in 4 comunas** (+26 PRI Valparaíso zones).
   - For the national view, color **about 275 comunas** by whether the design's use appears in `UPERM` (text match): "your building's use is allowed in X comunas; numerically compliant in Y zones."
   - Be honest on stage that full numeric checks cover 4 comunas today.

---

## Could not verify

- mcpservers.org returns 403 to plain HTTP. I read it through a headless browser instead.
- I didn't check minvu.gob.cl news on the 2026 OGUC changes; LeyChile is the primary source.
- I didn't check CChC, IDE Chile or Observatorio Urbano for a structured dataset of PRC norms.
- I didn't open the DOM en Línea lists of comunas and procedures (Google Drive).
- I didn't test esri-leaflet in a real browser; CORS was verified with curl.
- I checked U-C4N/autocad-mcp's headless reading capability in the README only, not the code.
- I didn't check whether ODA File Converter needs registration.
