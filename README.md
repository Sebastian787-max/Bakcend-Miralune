# Miralune backend

> **Documentos de referencia:** el contrato válido de la API es
> [`docs/api-contract.md`](docs/api-contract.md) de este repositorio. Los demás
> archivos de `docs/` son copias del repositorio frontend `../MIRALUNE`, donde
> se mantiene su fuente de verdad. `docs/PROJECT_SPEC.md` corresponde a la copia
> de `PROJECT_SPEC .md`.

## Requisitos

- Python 3.14

## Preparación

Desde la raíz de este repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

No se deben guardar claves reales en `.env.example`.

| Variable            | Uso                                                |
| ------------------- | -------------------------------------------------- |
| `TMDB_READ_TOKEN`   | Catálogo y recomendaciones.                        |
| `ANTHROPIC_API_KEY` | Recomendaciones.                                   |
| `CORS_ORIGINS`      | Orígenes del frontend permitidos, separados por comas. |

## Ejecución

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

El servidor queda disponible en `http://127.0.0.1:8000` y admite el
frontend local de Vite en los orígenes configurados mediante `CORS_ORIGINS`.

La aplicación genera su documentación OpenAPI en:

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

## Rutas

| Método y ruta                                  | Descripción                  |
| ---------------------------------------------- | ---------------------------- |
| `GET /health`                                  | Comprobación de estado.      |
| `GET /api/genres`                              | Géneros de TMDB.             |
| `GET /api/series/popular`                      | Series populares.            |
| `GET /api/series/search`                       | Búsqueda por título.         |
| `GET /api/series/{source}/{id}`                | Detalle de una serie.        |
| `GET /api/series/{source}/{id}/watch-providers` | Dónde verla en un país.     |
| `GET /api/watch-regions`                       | Países disponibles.          |
| `POST /api/recommendations`                    | Recomendaciones conversacionales. |

## Despliegue

En un servicio como Render, define las variables anteriores, incluida la URL
del frontend en `CORS_ORIGINS`, y usa `/health` como comprobación de estado.
El servidor debe escuchar en el puerto que asigne la plataforma:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Verificación

```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -q
```
