# Miralune backend

> **Documentos de referencia:** los archivos de `docs/` son copias del
> repositorio frontend `../MIRALUNE`. La fuente de verdad se mantiene en ese
> repositorio, en los archivos raíz homónimos y en `docs/api-contract.md`.
> `docs/PROJECT_SPEC.md` corresponde a la copia de `PROJECT_SPEC .md`.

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

## Ejecución

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

El servidor queda disponible en `http://127.0.0.1:8000` y admite el
frontend local de Vite en los orígenes configurados mediante `CORS_ORIGINS`.

La aplicación genera su documentación OpenAPI en:

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

## Verificación

```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -q
```
