# Esquemas de datos · `cad/`

Contrato entre los datos (`cad/data/`) y el motor (`cad/src/nextbrick_cad/`). Quien escriba datos o código respeta estos nombres. Si un esquema no alcanza, se amplía aquí primero.

## Reglas generales

- **`null` significa «sin dato»**, nunca cero. Un parámetro en `null` produce un chequeo `sin_dato`, no un incumplimiento. Los ceros sospechosos de geoide (p. ej. `COS = 0` en una zona edificable) se normalizan a `null` y se anotan en `observaciones`.
- **Toda cifra normativa lleva fuente**: `{"texto": "...", "url": "..."}`. Sin fuente no se muestra.
- **Lo ficticio se marca**: `"ficticio": true` más un `"nota_ficticio"` legible.
- Geometría de lotes y huellas en **metros, sistema local**: `x` al este, `y` al norte, polígonos como lista de `[x, y]` en sentido antihorario, sin repetir el primer punto.
- Texto visible en español. Claves en español, minúsculas, `snake_case`.

## `data/vit/<id>.json` — proyecto tipo

```json
{
  "id": "baumax-pequeno-condominio-3p",
  "nombre": "Pequeño Condominio 3 pisos",
  "fabricante": "Baumax",
  "programa": "DS49",
  "codigo_aprobacion": null,
  "huella": [[0,0],[8.2,0],[8.2,8.1],[0,8.1]],
  "fachadas": [
    {"arista": 0, "con_vano": true}, {"arista": 1, "con_vano": true},
    {"arista": 2, "con_vano": true}, {"arista": 3, "con_vano": false}
  ],
  "frente_arista": 0,
  "pisos": 3,
  "altura_piso_m": 2.5,
  "altura_total_m": 7.5,
  "unidades": 3,
  "sup_unidad_m2": 56.42,
  "sup_edificada_total_m2": 169.26,
  "habitantes_por_unidad": 4,
  "sistema_constructivo": "Muros y losas de hormigón prefabricado",
  "aprobacion": {
    "zonas_termicas": ["A","B","C","D"],
    "zona_sismica": 2,
    "suelo_tipo": "C",
    "cobertura_regiones": null,
    "fundacion_tipo": null
  },
  "fuentes": [{"texto": "...", "url": "..."}],
  "observaciones": ["qué medidas se leyeron de la ficha y cuáles son supuestas"]
}
```

`fachadas[i]` describe la arista que va de `huella[i]` a `huella[i+1]`. `frente_arista` es la que mira a la calle al emplazar.

## `data/zonas/<comuna>.geojson` — zonas del plan regulador (caché de geoide)

`FeatureCollection` en EPSG:4326. Cada `Feature.properties`:

```json
{
  "comuna": "El Quisco", "region_codigo": "05",
  "zona": "ZH1", "nombre": "Zona Habitacional 1",
  "usos_permitidos_txt": "...", "usos_prohibidos_txt": "...",
  "vivienda_permitida": true,
  "sdpm_m2": 300.0, "cos": 0.4, "cc": 1.2,
  "altura_max_m": 10.5, "altura_max_pisos": null,
  "antejardin_m": 3.0,
  "distanciamiento": {"tipo": "oguc"},
  "rasante": {"tipo": "oguc"},
  "agrupamiento": "aislado",
  "densidad_hab_ha": 240.0,
  "fuente": {"texto": "geoide.minvu.cl IPT/PRC_Valparaíso/MapServer/56 · interpretación de los planos oficiales · D.O. 22/05/2025", "url": "..."},
  "crudo": {"ZONA": "...", "CC": 1.2, "...": "..."},
  "observaciones": []
}
```

- `distanciamiento` y `rasante`: `{"tipo": "oguc"}` cuando el plan remite a la OGUC, `{"tipo": "valor", "metros": 8.0}` o `{"tipo": "valor", "grados": 60}` cuando fija uno propio, `null` sin dato.
- `vivienda_permitida`: `true`/`false` leyendo los usos; `null` si el texto no permite decidir.
- `crudo` conserva los atributos originales tal cual.

## `data/zonas/indice.json` — resumen por zona (sin geometría)

Lista de las mismas `properties`, una por zona distinta, para la búsqueda inversa sin cargar polígonos.

## `data/lotes/lotes-ejemplo.json` — lotes

```json
{
  "lotes": [{
    "id": "quisco-01", "nombre": "Lote El Quisco · ZH1",
    "ficticio": true, "nota_ficticio": "Lote dibujado para la demo dentro de una zona real.",
    "comuna": "El Quisco", "region_codigo": "05",
    "centro": {"lon": -71.69, "lat": -33.39},
    "zona": "ZH1",
    "poligono": [[0,0],[15,0],[15,25],[0,25]],
    "frente_arista": 0,
    "ancho_calle_m": 12.0,
    "suelo": {"tipo": "D", "ficticio": true},
    "sanitario": {"agua_potable_red": true, "alcantarillado_red": false, "distancia_red_m": 180, "ficticio": true},
    "pendiente_pct": 3.0
  }]
}
```

`poligono` en metros locales; `centro` es el punto real (dentro del polígono de la zona en geoide) donde se ancla. `frente_arista` es la arista que da a la calle.

## `data/normativa/*.json`

- `oguc.json`: tabla de distanciamientos del art. 2.6.3 (por tramo de altura, con y sin vano), ángulo de rasante por región, habitantes por vivienda para densidad (art. 2.2.5), definiciones cortas para tooltips (antejardín, rasante, distanciamiento, coeficiente de constructibilidad, coeficiente de ocupación de suelo, adosamiento). Cada entrada con `fuente` y `version_norma`.
- `zonas-termicas.json`: comuna → zona térmica vigente, con la norma que la fija.
- `zonas-sismicas.json`: comuna → zona sísmica NCh433.

Forma común: `{"version": "...", "fuente": {...}, "datos": {...}}`.

## `data/complementos/alternativas.json`

```json
{
  "fichas": [{
    "id": "termico", "titulo": "Paquete térmico",
    "se_gatilla_si": "zona térmica del lote fuera de las aprobadas para la VIT",
    "base": {"titulo": "...", "descripcion": "..."},
    "alternativas": [{
      "id": "eifs", "titulo": "Aislación continua por el exterior",
      "tipo": "envolvente", "mas_verde": true,
      "que_cambia": "...",
      "gana": {"eje": "energia_en_uso", "texto": "...", "orden_de_magnitud": "..."},
      "cuesta": {"texto": "...", "partidas_nb": [{"codigo_nb": "NB-TER-EIFS-000", "unidad": "m2", "cantidad_por": "m2_fachada"}]},
      "fuente": {"texto": "...", "url": "..."},
      "aplica_si": {"zona_termica_lote": ["E","F","G","H","I"]}
    }]
  }]
}
```

`gana.eje` ∈ `energia_en_uso`, `carbono_incorporado`, `plazo`, `riesgo`. Una alternativa sin `fuente.url` verificable no entra al archivo.

## `data/handoff/ejemplo-pasos-01-06.json` — lo que viene de los pasos 01–06

La forma de la sección 3 de la nota de diseño: `licitaciones[]`, `precios_uf[]` (`codigo_nb`, `region`, `fecha`, `uf_por_unidad`, `unidad`, `fuente`) y `pesos_mandante`. Todo ficticio hasta acordar el contrato con Nico.

## Resultados del motor

```json
{
  "vit": "baumax-pequeno-condominio-3p", "lote": "quisco-01",
  "emplazamiento": {"huella": [[x,y]], "rotacion_grados": 0, "retiros_m": {"frente": 3.0, "fondo": 13.9, "izquierda": 3.4, "derecha": 3.4}},
  "chequeos": [{
    "id": "altura_maxima", "grupo": "plan_regulador",
    "titulo": "Altura máxima",
    "frase": "La vivienda mide 7,5 m de alto; aquí se permiten 10,5 m.",
    "valor": 7.5, "limite": 10.5, "unidad": "m",
    "estado": "cumple",
    "fuente": {"texto": "...", "url": "..."},
    "geometria_falla": null
  }],
  "veredicto": "cabe_con_complementos",
  "fichas": [],
  "costo_complementos_uf": null
}
```

- `estado` ∈ `cumple`, `no_cumple`, `sin_dato`, `requiere_complemento`.
- `grupo` ∈ `plan_regulador`, `aprobacion_vit`.
- `veredicto` ∈ `cabe`, `cabe_con_complementos`, `no_cabe`, `faltan_datos`. Regla: algún `no_cumple` → `no_cabe`; si no, algún `requiere_complemento` → `cabe_con_complementos`; si no, algún `sin_dato` en un chequeo de `plan_regulador` → `faltan_datos`; si no → `cabe`.
- `geometria_falla`: polígono o línea (metros locales) para dibujar en rojo.

## Capas DXF

`NB-LOTE`, `NB-ANTEJARDIN`, `NB-DISTANCIAMIENTO`, `NB-RASANTE`, `NB-HUELLA`, `NB-FALLA`, `NB-COTA`, `NB-NOTA`. Unidades en metros.
