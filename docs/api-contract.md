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
- `CORS_ORIGINS` define los orígenes permitidos. Por defecto solo incluye los
  locales en los puertos 5173 y 5174; cada despliegue debe añadir el suyo.

## `GET /health`

Indica que el proceso está activo. No consulta TMDB ni Claude y no requiere
claves.

```json
{ "status": "ok" }
```

## `POST /api/recommendations`

Interpreta la solicitud con Claude, busca candidatos verificados en TMDB,
aplica filtros de fecha y preferencias y devuelve explicaciones basadas solo
en esos candidatos.

Los títulos de referencia (`similarTo`, interpretados del mensaje) solo sirven
para identificar una serie: la que coincida exactamente por título o título
original y, si no hay, el primer resultado de TMDB. La búsqueda de candidatos
usa los géneros de esas series, sin los excluidos; los resultados de la
búsqueda por título no son candidatos y la serie de referencia no se
recomienda. Las preferencias (géneros, exclusiones y años) siguen filtrando. Si
no se identifica ninguna referencia, se usan los géneros de las preferencias.

La solicitud se valida antes de usar cualquier proveedor.

### Fusión de preferencias

Cuando la intención es recomendar o refinar, las `preferences` de la solicitud
se combinan con las interpretadas del mensaje. La respuesta devuelve el
resultado combinado.

| Campo            | Regla                                                      |
| ---------------- | ---------------------------------------------------------- |
| `genres`         | Gana lo interpretado; si viene vacío, los de la solicitud. |
| `excludedGenres` | Se suman las de ambos lados, hasta 10.                     |
| `minYear`        | Gana el interpretado; si falta, el de la solicitud.        |
| `maxYear`        | Gana el interpretado; si falta, el de la solicitud.        |
| `description`    | Gana la interpretada; si falta, la de la solicitud.        |

- Si un género está incluido en un lado y excluido en el otro, gana lo
  interpretado.
- Si los años combinados quedan invertidos, se descarta el límite que venía de
  la solicitud.
- Si se usan los géneros de la solicitud y alguno no corresponde a un género
  de TMDB, se busca como tema (máximo 5 temas en total).
- En las respuestas `clarification` y `out_of_scope` no se aplica la fusión.

**Limitación:** no es posible "quitar" un filtro con el mensaje. Mientras la
solicitud siga enviando ese filtro y el mensaje no lo sustituya por otro valor,
se volverá a aplicar. Para quitarlo, el cliente debe dejar de enviarlo.

### Géneros excluidos desconocidos

Un género excluido que no corresponda a ningún género de TMDB se ignora; nunca
se busca como tema ni filtra resultados.

### Frases sobre exclusiones

Las escribe el servidor, no Claude, al final del `message` de las respuestas
`recommendations` y `no_results`:

- `Excluí: X, Y.` para las exclusiones aplicadas (`excludedGenres`).
- `No pude filtrar «X» porque el catálogo no tiene ese género.` para las que no
  existen en TMDB, vengan del mensaje o de la solicitud.

Si el `message` de Claude habla de filtros o exclusiones, dice que algo no se
aplicó o nombra cualquier género excluido (también los que TMDB no tiene; sin
distinguir tildes ni mayúsculas, y solo como palabra completa), se descarta y se sustituye por
`Estas son series que encajan con tu búsqueda.`; las frases del servidor se
mantienen. Esta revisión no se aplica a los `reason`.

### Búsqueda por géneros

Primero se buscan series que tengan **todos** los géneros. Si hay dos o más
géneros y quedan menos de 12 candidatos, se hace una segunda búsqueda con
**cualquiera** de ellos y se unen los resultados sin duplicados. Las
exclusiones se aplican en ambas. Hay como máximo dos consultas de
descubrimiento a TMDB por solicitud; las consultas auxiliares (géneros, temas,
títulos de referencia, imágenes) no cuentan en ese máximo.

### Series sin sinopsis

Su `reason` es siempre el determinista descrito abajo, no el texto de Claude.

### Respaldo de la redacción

Si hay candidatos verificados y Claude falla al redactar, devuelve una lista
vacía o solo identificadores desconocidos, la respuesta es `200` con
`type: "recommendations"`, hasta 12 candidatos de TMDB y un `message` fijo.
Cada `reason` cita únicamente los géneros coincidentes
(`Coincide en género: Misterio.`) o, si no hay ninguno, usa
`Serie verificada que cumple los filtros de tu búsqueda.`

Si falla la interpretación del mensaje no hay respaldo: se devuelve el error
correspondiente de la tabla de errores.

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

Los identificadores corresponden al proveedor y se usan en `genreId`. Un
`genreId` desconocido responde `422`.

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

Solo se admite `source = tmdb` e `id` numérico; otro valor responde `404`.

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
  `GET /api/watch-regions`. Un código que no esté en esa lista responde
  `422 VALIDATION_ERROR`.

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

- `503 PROVIDER_UNAVAILABLE` se usa cuando el proveedor no está disponible o
  falta su clave. Una clave vacía cuenta como ausente. Sin la de Claude solo
  falla `POST /api/recommendations`; sin la de TMDB fallan también las rutas de
  catálogo. `GET /health` no depende de ninguna.
- `500 INTERNAL_ERROR` cubre cualquier fallo inesperado, con el mensaje
  genérico `No se pudo completar la solicitud.` La respuesta no incluye
  detalles y el servidor registra solo el tipo de error.

## Limitaciones conocidas

- **Temas desconocidos de TMDB:** un tema sin palabra clave en TMDB se descarta
  sin avisar, y la búsqueda queda más amplia de lo pedido.
- **"Suspenso" y Crimen:** "suspenso" se traduce a Misterio. Si la descripción
  menciona crimen o delitos, se añade también Crimen, de modo que excluir
  "suspenso" puede excluir además las series de crimen.
- **Quitar un filtro:** el mensaje no puede "quitar" un filtro que la solicitud
  siga enviando; el cliente debe dejar de enviarlo.

