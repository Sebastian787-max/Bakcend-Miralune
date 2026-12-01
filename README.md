# Miralune backend

> **Documentos de referencia:** los archivos de `docs/` son copias del
> repositorio `../MIRALUNE`. La fuente de verdad sigue siendo `MIRALUNE/`:
> `docs/api-contract.md`, `docs/CONSTITUTION.md`, `docs/PLAN.md`,
> `docs/PROJECT_SPEC.md` (copia de `PROJECT_SPEC .md`) y
> `docs/TASKS.md` (copia de `TASKS .md`).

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

La aplicación genera su documentación OpenAPI en:

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

## Verificación

```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -q
```
