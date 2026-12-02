# Contrato de API de Miralune

Este documento define los intercambios del frontend y el backend.

## Convenciones

- JSON usa `camelCase`.
- Python usa `snake_case`.
- Los campos opcionales no enviados se representan como `null` en los modelos
  de respuesta cuando corresponda.
- Fechas se expresan como `YYYY-MM-DD`.
- Fechas y horas usan ISO 8601.
- Límites actuales: mensaje entre 1 y 500 caracteres, máximo 10 mensajes de
  contexto, descripción de máximo 300 caracteres, máximo 10 géneros y máximo
  12 recomendaciones. Estos valores están centralizados en `schemas/limits.py`
  y permanecen sujetos a aprobación.
- `minYear` y `maxYear` se validan entre sí y contra el rango permitido
  (2017 hasta el año actual) usando el reloj inyectable.
- La respuesta contiene hasta 12 recomendaciones. Las solicitudes amplias sin
  género ni tema priorizan series de géneros distintos.
- `CORS_ORIGINS` permite los orígenes locales en los puertos 5173 y 5174.

## `POST /api/recommendations`

Interpreta la solicitud con Claude, busca candidatos verificados en TMDB,
aplica filtros de fecha y preferencias y devuelve explicaciones basadas solo
en esos candidatos. Las referencias en `similarTo` se buscan por título y no
se incluyen como recomendación.

### Request

```json
{
  "message": "Quiero misterio con viajes en el tiempo",
  "preferences": {
    "genres": ["Misterio", "Ciencia ficción"],
    "excludedGenres": ["Terror"],
    "minYear": 2020,
    "maxYear": 2026,
    "description": "Prefiero historias cortas y sorprendentes"
  },
  "context": [
    {
      "role": "user",
      "content": "No me gustan las series muy lentas",
      "createdAt": "2026-11-30T19:00:00-05:00"
    }
  ]
}
```

### Response: `recommendations`

```json
{
  "type": "recommendations",
  "message": "Encontré estas opciones relacionadas con tus preferencias.",
  "preferences": {
    "genres": ["Misterio", "Ciencia ficción"],
    "excludedGenres": ["Terror"],
    "minYear": 2020,
    "maxYear": 2026,
    "description": "Prefiero historias cortas y sorprendentes"
  },
  "recommendations": [
    {
      "series": {
        "id": "12345",
        "source": "tmdb",
        "title": "Serie verificada",
        "originalTitle": null,
        "firstAirDate": "2022-09-10",
        "genres": ["Misterio", "Ciencia ficción"],
        "synopsis": "Sinopsis verificada del proveedor.",
        "posterUrl": "https://image.example/poster.jpg",
        "rating": 8.1,
        "sourceUrl": "https://example.test/series/12345"
      },
      "reason": "Coincide con misterio, ciencia ficción y el rango seleccionado."
    }
  ]
}
```

### Response: `clarification`

```json
{
  "type": "clarification",
  "message": "¿Prefieres una historia de misterio sin ciencia ficción o una mezcla de ambos?",
  "preferences": {
    "genres": [],
    "excludedGenres": [],
    "minYear": null,
    "maxYear": null,
    "description": "Quiero misterio, pero no ciencia ficción"
  },
  "recommendations": []
}
```

### Response: `no_results`

```json
{
  "type": "no_results",
  "message": "No encontré coincidencias verificadas. Puedes ajustar los filtros opcionales.",
  "preferences": {
    "genres": ["Documental histórico"],
    "excludedGenres": [],
    "minYear": 2026,
    "maxYear": 2026,
    "description": null
  },
  "recommendations": []
}
```

### Response: `out_of_scope`

```json
{
  "type": "out_of_scope",
  "message": "Miralune recomienda series estrenadas desde 2017; ajusta tu consulta.",
  "preferences": {
    "genres": [],
    "excludedGenres": [],
    "minYear": 2010,
    "maxYear": 2015,
    "description": "Quiero series de esos años"
  },
  "recommendations": []
}
```

## `GET /api/genres`

### Response

```json
{
  "genres": [
    { "id": 18, "name": "Drama" },
    { "id": 9648, "name": "Misterio" }
  ]
}
```

Los identificadores corresponden al proveedor y se usan en `genreId`.

## `GET /api/series/search`

### Query

- `q`: texto de búsqueda obligatorio, entre 1 y 100 caracteres.
- `year`: año opcional de estreno, entre 2017 y el año actual.
- `limit`: máximo de resultados entre 1 y 20 (por defecto 8).

### Response

```json
{
  "results": []
}
```

Solo se devuelven series verificadas estrenadas desde 2017 y no futuras.

## `GET /api/series/popular`

### Query

- `genreId`: identificador opcional devuelto por `GET /api/genres`.
- `limit`: máximo de resultados entre 1 y 20 (por defecto 20).

### Response

```json
{
  "results": []
}
```

Los resultados se ordenan por popularidad del proveedor y respetan el rango de
estreno permitido.

## `GET /api/series/{source}/{id}`

### Response

```json
{
  "id": "12345",
  "source": "tmdb",
  "title": "Serie verificada",
  "originalTitle": "Título original",
  "firstAirDate": "2022-09-10",
  "genres": ["Misterio"],
  "synopsis": "Sinopsis verificada del proveedor.",
  "posterUrl": null,
  "rating": 7.9,
  "sourceUrl": "https://example.test/series/12345"
}
```

`title` prioriza el título español legible disponible en TMDB y usa el inglés
cuando no lo hay; si ninguno está disponible, conserva el título original.
`originalTitle` siempre conserva el título original.
Si no existe una carátula, sinopsis, valoración o URL fuente, su valor debe ser
`null`; no se deben inventar datos.

## `GET /api/series/{source}/{id}/watch-providers`

### Query

- `region`: código de país ISO 3166-1 alpha-2 devuelto por
  `GET /api/watch-regions`.

Consulta la disponibilidad en ese país.
Incluye servicios de suscripción, gratuitos y con anuncios.

```json
{
  "region": "MX",
  "providers": [
    { "name": "Max", "logoUrl": "https://image.tmdb.org/t/p/w92/max.png" },
    {
      "name": "Netflix",
      "logoUrl": "https://image.tmdb.org/t/p/w92/netflix.png"
    }
  ],
  "link": "https://www.themoviedb.org/tv/12345/watch"
}
```

Cada plataforma incluye el nombre y, cuando TMDB proporciona la imagen, la URL
de su logo.
Si TMDB no tiene opciones de streaming para el país elegido, `providers` será
una lista vacía y `link` será `null`.

## `GET /api/watch-regions`

Devuelve los países disponibles para consultar, con su código ISO y nombre
localizado.

```json
{
  "regions": [
    { "code": "CO", "name": "Colombia" },
    { "code": "MX", "name": "México" }
  ]
}
```

## Errores

Todas las operaciones usarán el mismo sobre:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "La solicitud contiene datos inválidos. Revisa los campos enviados."
  }
}
```

| HTTP | Código                      |
| ---- | --------------------------- |
| 422  | `VALIDATION_ERROR`          |
| 404  | `SERIES_NOT_FOUND`          |
| 429  | `RATE_LIMITED`              |
| 503  | `PROVIDER_UNAVAILABLE`      |
| 504  | `PROVIDER_TIMEOUT`          |
| 502  | `INVALID_PROVIDER_RESPONSE` |
| 500  | `INTERNAL_ERROR`            |

Los mensajes deben ser comprensibles y nunca incluir trazas, credenciales ni
detalles internos de proveedores.

Las rutas de catálogo y recomendaciones están implementadas. El endpoint de
recomendaciones requiere credenciales configuradas para Claude y TMDB; si un
proveedor falla, devuelve un error seguro sin exponer detalles internos.
