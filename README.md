<p align="center"><img src="docs/marca/nextbrick-logo.svg" alt="NextBrick" width="480"></p>

<p align="center"><img src="docs/marca/nextbrick-marca.png" alt="Paleta y tipografías de NextBrick" width="900"></p>

## Equipo

| Nombre | GitHub |
|---|---|
| Felipe Mellado | [@Phiripp](https://github.com/Phiripp) |
| Gabriela Morales | [@GabaMV](https://github.com/GabaMV) |
| Nico del Valle | [@nico-del-valle](https://github.com/nico-del-valle) |
| Vicente Alvear Miranda | [@Vicente-Alvear](https://github.com/Vicente-Alvear) |

## Paleta de color

| Color | HEX | Uso |
|---|---|---|
| Terracota | `#C4502F` | Color de marca: «Brick» y acentos |
| Grafito | `#1E2227` | Textos y fondos oscuros |
| Mortero | `#F4EFE8` | Fondo claro |
| Alerta | `#F2B134` | Señales y avisos |
| Plano | `#2F6FDE` | Enlaces y detalle técnico |

## Tipografías

| Uso | Fuente | Dónde |
|---|---|---|
| Logo y títulos | **JetBrains Mono ExtraBold** | [Google Fonts](https://fonts.google.com/specimen/JetBrains+Mono) · licencia OFL |
| Textos | **Inter** | [Google Fonts](https://fonts.google.com/specimen/Inter) · licencia OFL |

El logo está en trazos (`docs/marca/`): se ve igual aunque la fuente no esté instalada.

## Correr y desplegar

Un solo proyecto en Vercel: FastAPI en `/api/...` (`api/index.py`) y el frontend estático en `/` (carpeta `web/`). Python 3.12 con [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn api.index:app --reload   # http://127.0.0.1:8000 y http://127.0.0.1:8000/api/salud
uv run pytest
```

- `/api/estudio/...` monta `router` del paquete `nextbrick/` (pasos 01–06) y `/api/cad/...` monta `router` del paquete `cad/` (pasos 07–10). Cada paquete expone en su `__init__.py` un `router = APIRouter()`. Mientras no exista, la ruta responde `{"estado": "pendiente", "modulo": ...}` (503).
- `GET /api/salud` muestra qué módulos cargaron, la versión y si hay base de datos configurada.
- El frontend tiene que ser estático (HTML+JS o el build de Vite) dentro de `web/`, consumiendo `/api`.
- Variables de entorno (en Vercel, nunca en el repo): `DATABASE_URL` (Neon) y `ANTHROPIC_API_KEY`. Para tenerlas en local: `vercel env pull` (crea `.env.local`, ignorado por git).
