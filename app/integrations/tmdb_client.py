"""Asynchronous TMDB adapter implementing the series provider port."""

import unicodedata
from datetime import date
from typing import Any
from urllib.parse import urljoin

import httpx

from app.core.errors import (
    InvalidProviderResponse,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
    SeriesNotFound,
)
from app.core.settings import Settings
from app.schemas import (
    Genre,
    Series,
    WatchProvider,
    WatchProviders,
    WatchRegion,
)
from app.services.ports import DiscoverCriteria, DiscoverResult, KeywordMatch


class TmdbClient:
    """Translate TMDB responses into Miralune series contracts."""

    BASE_URL = "https://api.themoviedb.org/3/"
    SOURCE_URL = "https://www.themoviedb.org/tv/"

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
    ) -> None:
        self._http_client = http_client
        self._settings = settings
        self._genre_names_by_id: dict[int, str] | None = None
        self._genre_ids_by_name: dict[str, int] | None = None
        self._image_base_url: str | None = None
        self._watch_regions: list[WatchRegion] | None = None
        self._keyword_matches: dict[str, KeywordMatch] = {}

    async def discover(self, criteria: DiscoverCriteria) -> DiscoverResult:
        params: dict[str, str | int | float] = {
            "language": "es-ES",
            "sort_by": "popularity.desc",
            "page": criteria.page,
            "vote_count.gte": self._settings.tmdb_vote_count_gte,
        }
        if criteria.date_from is not None:
            params["first_air_date.gte"] = criteria.date_from.isoformat()
        if criteria.date_to is not None:
            params["first_air_date.lte"] = criteria.date_to.isoformat()

        included_genres = await self._resolve_genre_names(criteria.genres)
        excluded_genres = await self._resolve_genre_names(
            criteria.excluded_genres
        )
        keyword_matches, unresolved_themes = await self._resolve_keywords(
            criteria.themes
        )

        if included_genres:
            # TMDB reads "," as every genre and "|" as any of them.
            separator = "|" if criteria.match_any_genre else ","
            params["with_genres"] = separator.join(
                str(item) for item in included_genres
            )
        if excluded_genres:
            params["without_genres"] = ",".join(
                str(item) for item in excluded_genres
            )
        if keyword_matches:
            params["with_keywords"] = "|".join(
                str(match.keyword_id) for match in keyword_matches
            )

        payload = await self._request_json("/discover/tv", params=params)
        series = await self._normalize_results(payload)
        return DiscoverResult(
            series=series,
            keyword_matches=keyword_matches,
            unresolved_themes=unresolved_themes,
        )

    async def search_title(
        self,
        title: str,
        year: int | None = None,
    ) -> list[Series]:
        params: dict[str, str | int] = {
            "query": title,
            "language": "es-ES",
        }
        if year is not None:
            params["first_air_date_year"] = year
        payload = await self._request_json(
            "/search/tv",
            params=params,
        )
        return await self._normalize_results(payload)

    async def get_detail(self, series_id: str) -> Series | None:
        payload = await self._request_json(
            f"/tv/{series_id}",
            params={"language": "es-ES"},
            is_detail=True,
        )
        return await self._normalize_series(payload, detail=True)

    async def get_watch_providers(
        self,
        series_id: str,
        region: str,
    ) -> WatchProviders:
        payload = await self._request_json(
            f"/tv/{series_id}/watch/providers",
            is_detail=True,
        )
        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), dict
        ):
            raise InvalidProviderResponse()

        region_data = payload["results"].get(region)
        if region_data is None:
            return WatchProviders(region=region, providers=[])
        if not isinstance(region_data, dict):
            raise InvalidProviderResponse()

        providers_by_name: dict[str, WatchProvider] = {}
        for category in ("flatrate", "free", "ads"):
            entries = region_data.get(category, [])
            if not isinstance(entries, list):
                raise InvalidProviderResponse()
            for entry in entries:
                if not isinstance(entry, dict):
                    raise InvalidProviderResponse()
                name = entry.get("provider_name")
                if not isinstance(name, str) or not name.strip():
                    raise InvalidProviderResponse()
                cleaned_name = name.strip()
                logo_path = entry.get("logo_path")
                if logo_path is not None and not isinstance(logo_path, str):
                    raise InvalidProviderResponse()
                logo_url = None
                if isinstance(logo_path, str) and logo_path.strip():
                    image_base_url = await self._load_image_base_url()
                    if image_base_url is not None:
                        logo_url = f"{image_base_url}w92{logo_path}"
                existing = providers_by_name.get(cleaned_name)
                if existing is None or (
                    existing.logo_url is None and logo_url is not None
                ):
                    providers_by_name[cleaned_name] = WatchProvider(
                        name=cleaned_name,
                        logo_url=logo_url,
                    )

        link = region_data.get("link")
        if link is not None and not isinstance(link, str):
            raise InvalidProviderResponse()
        return WatchProviders(
            region=region,
            providers=list(providers_by_name.values()),
            link=link,
        )

    async def list_watch_regions(self) -> list[WatchRegion]:
        if self._watch_regions is not None:
            return self._watch_regions

        payload = await self._request_json(
            "/watch/providers/regions",
            params={"language": "es-ES"},
        )
        results = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(results, list):
            raise InvalidProviderResponse()

        regions: list[WatchRegion] = []
        for item in results:
            if not isinstance(item, dict):
                raise InvalidProviderResponse()
            code = item.get("iso_3166_1")
            name = item.get("native_name") or item.get("english_name")
            if (
                not isinstance(code, str)
                or len(code) != 2
                or not code.isalpha()
                or not isinstance(name, str)
                or not name.strip()
            ):
                raise InvalidProviderResponse()
            regions.append(WatchRegion(code=code.upper(), name=name.strip()))
        # An empty list is not cached, so it cannot reject every region for good.
        self._watch_regions = regions or None
        return regions

    async def list_genres(self) -> list[str]:
        genres = await self._load_genres()
        return list(genres.values())

    async def list_genre_options(self) -> list[Genre]:
        genres = await self._load_genres()
        return [
            Genre(id=genre_id, name=name)
            for genre_id, name in genres.items()
        ]

    async def _request_json(
        self,
        path: str,
        *,
        params: dict[str, str | int | float] | None = None,
        is_detail: bool = False,
    ) -> Any:
        token = self._settings.tmdb_read_token
        if token is None:
            raise ProviderUnavailable()

        url = urljoin(self.BASE_URL, path.removeprefix("/"))
        try:
            response = await self._http_client.get(
                url,
                headers={"Authorization": f"Bearer {token.get_secret_value()}"},
                params=params,
                timeout=self._settings.tmdb_timeout_seconds,
            )
        except httpx.TimeoutException:
            raise ProviderTimeout() from None
        except httpx.RequestError:
            raise ProviderUnavailable() from None

        if response.status_code == 429:
            raise RateLimited()
        if response.status_code == 404 and is_detail:
            raise SeriesNotFound()
        if response.status_code in {401, 403} or response.status_code >= 500:
            raise ProviderUnavailable()
        if not response.is_success:
            raise InvalidProviderResponse()

        try:
            return response.json()
        except ValueError:
            raise InvalidProviderResponse() from None

    async def _load_genres(self) -> dict[int, str]:
        if self._genre_names_by_id is not None:
            return self._genre_names_by_id

        payload = await self._request_json(
            "/genre/tv/list",
            params={"language": "es-ES"},
        )
        genres = payload.get("genres") if isinstance(payload, dict) else None
        if not isinstance(genres, list):
            raise InvalidProviderResponse()

        names_by_id: dict[int, str] = {}
        ids_by_name: dict[str, int] = {}
        for genre in genres:
            if not isinstance(genre, dict):
                raise InvalidProviderResponse()
            genre_id = genre.get("id")
            name = genre.get("name")
            if (
                isinstance(genre_id, int)
                and isinstance(name, str)
                and name.strip()
            ):
                cleaned_name = name.strip()
                names_by_id[genre_id] = cleaned_name
                ids_by_name[self._normalize_name(cleaned_name)] = genre_id

        if not names_by_id:
            raise InvalidProviderResponse()

        self._genre_names_by_id = names_by_id
        self._genre_ids_by_name = ids_by_name
        return names_by_id

    async def _resolve_genre_names(self, names: tuple[str, ...]) -> list[int]:
        if not names:
            return []
        await self._load_genres()
        if self._genre_ids_by_name is None:
            raise InvalidProviderResponse()
        return [
            genre_id
            for name in names
            if (genre_id := self._genre_ids_by_name.get(self._normalize_name(name)))
            is not None
        ]

    async def _resolve_keywords(
        self,
        themes: tuple[str, ...],
    ) -> tuple[list[KeywordMatch], list[str]]:
        matches: list[KeywordMatch] = []
        unresolved: list[str] = []
        for theme in themes:
            cache_key = self._normalize_name(theme)
            if cache_key in self._keyword_matches:
                matches.append(self._keyword_matches[cache_key])
                continue

            payload = await self._request_json(
                "/search/keyword",
                params={"query": theme},
            )
            results = (
                payload.get("results") if isinstance(payload, dict) else None
            )
            if not isinstance(results, list):
                raise InvalidProviderResponse()

            selected_id: int | None = None
            selected_name: str | None = None
            exact = False
            for result in results:
                if not isinstance(result, dict):
                    raise InvalidProviderResponse()
                keyword_id = result.get("id")
                keyword_name = result.get("name")
                if (
                    isinstance(keyword_id, int)
                    and isinstance(keyword_name, str)
                    and self._normalize_name(keyword_name) == cache_key
                ):
                    selected_id = keyword_id
                    selected_name = keyword_name
                    exact = True
                    break
            if selected_id is None and results:
                first = results[0]
                if isinstance(first, dict):
                    first_id = first.get("id")
                    first_name = first.get("name")
                    if isinstance(first_id, int) and isinstance(first_name, str):
                        selected_id = first_id
                        selected_name = first_name
            if selected_id is not None:
                match = KeywordMatch(
                    theme=theme,
                    keyword_id=selected_id,
                    keyword_name=selected_name or "",
                    exact=exact,
                )
                self._keyword_matches[cache_key] = match
                matches.append(match)
            else:
                unresolved.append(theme)
        return matches, unresolved

    async def _normalize_results(self, payload: Any) -> list[Series]:
        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise InvalidProviderResponse()

        series: list[Series] = []
        for item in payload["results"]:
            if not isinstance(item, dict):
                raise InvalidProviderResponse()
            normalized = await self._normalize_series(item)
            if normalized is not None:
                series.append(normalized)
        return series

    async def _normalize_series(
        self,
        payload: Any,
        *,
        detail: bool = False,
    ) -> Series | None:
        if not isinstance(payload, dict):
            raise InvalidProviderResponse()

        series_id = payload.get("id")
        title = payload.get("name")
        first_air_date_value = payload.get("first_air_date")
        if (
            not isinstance(series_id, int)
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(first_air_date_value, str)
            or not first_air_date_value.strip()
        ):
            return None

        try:
            first_air_date = date.fromisoformat(first_air_date_value)
        except ValueError:
            return None

        if detail:
            genres = self._extract_detail_genres(payload.get("genres"))
        else:
            genres = await self._extract_result_genres(payload.get("genre_ids"))

        poster_path = payload.get("poster_path")
        poster_url = None
        if isinstance(poster_path, str) and poster_path.strip():
            image_base_url = await self._load_image_base_url()
            if image_base_url is not None:
                poster_url = f"{image_base_url}w500{poster_path}"

        synopsis = payload.get("overview")
        if not isinstance(synopsis, str) or not synopsis.strip():
            synopsis = None

        vote_count = payload.get("vote_count")
        vote_average = payload.get("vote_average")
        rating = (
            float(vote_average)
            if isinstance(vote_count, int)
            and vote_count > 0
            and isinstance(vote_average, int | float)
            else None
        )

        original_title = payload.get("original_name")
        if not isinstance(original_title, str) or not original_title.strip():
            original_title = None
        else:
            original_title = original_title.strip()

        localized_title = title.strip()
        original_language = payload.get("original_language")
        if (
            original_language != "es"
            and (original_title is None or localized_title == original_title)
            and any(
                character.isalpha() and not character.isascii()
                for character in localized_title
            )
        ):
            localized_title = await self._preferred_translation(
                series_id,
                localized_title,
            )

        normalized_id = str(series_id)
        return Series(
            id=normalized_id,
            source="tmdb",
            title=localized_title,
            original_title=original_title,
            first_air_date=first_air_date,
            genres=genres,
            synopsis=synopsis,
            poster_url=poster_url,
            rating=rating,
            source_url=f"{self.SOURCE_URL}{normalized_id}",
        )

    async def _preferred_translation(
        self,
        series_id: int,
        fallback: str,
    ) -> str:
        payload = await self._request_json(f"/tv/{series_id}/translations")
        translations = (
            payload.get("translations") if isinstance(payload, dict) else None
        )
        if not isinstance(translations, list):
            raise InvalidProviderResponse()

        spanish_titles: list[tuple[int, str]] = []
        english_titles: list[tuple[int, str]] = []
        for translation in translations:
            if not isinstance(translation, dict):
                raise InvalidProviderResponse()
            language = translation.get("iso_639_1")
            if language not in {"es", "en"}:
                continue
            data = translation.get("data")
            if data is None:
                continue
            if not isinstance(data, dict):
                raise InvalidProviderResponse()
            name = data.get("name")
            if (
                isinstance(name, str)
                and name.strip()
                and self._has_latin_letter(name)
            ):
                country = translation.get("iso_3166_1")
                if language == "es":
                    country_priority = 0 if country == "ES" else 1
                    spanish_titles.append((country_priority, name.strip()))
                else:
                    country_priority = {"US": 0, "GB": 1}.get(country, 2)
                    english_titles.append((country_priority, name.strip()))

        if spanish_titles:
            return min(spanish_titles, key=lambda item: item[0])[1]
        if english_titles:
            return min(english_titles, key=lambda item: item[0])[1]
        return fallback

    @staticmethod
    def _has_latin_letter(value: str) -> bool:
        return any(
            character.isalpha() and "LATIN" in unicodedata.name(character, "")
            for character in value
        )

    async def _extract_result_genres(self, genre_ids: Any) -> list[str]:
        if genre_ids is None:
            return []
        if not isinstance(genre_ids, list) or any(
            not isinstance(genre_id, int) for genre_id in genre_ids
        ):
            raise InvalidProviderResponse()
        genre_names = await self._load_genres()
        return [
            genre_names[genre_id]
            for genre_id in genre_ids
            if genre_id in genre_names
        ]

    @staticmethod
    def _extract_detail_genres(genres: Any) -> list[str]:
        if not isinstance(genres, list):
            raise InvalidProviderResponse()
        names: list[str] = []
        for genre in genres:
            if not isinstance(genre, dict):
                raise InvalidProviderResponse()
            name = genre.get("name")
            if isinstance(name, str) and name.strip():
                names.append(name.strip())
        return names

    async def _load_image_base_url(self) -> str | None:
        # Only a successful lookup is cached: this instance lives as long as the
        # process, so a transient failure must not disable posters until restart.
        if self._image_base_url is not None:
            return self._image_base_url
        try:
            payload = await self._request_json("/configuration")
        except (
            InvalidProviderResponse,
            ProviderTimeout,
            ProviderUnavailable,
            RateLimited,
        ):
            return None

        if not isinstance(payload, dict):
            return None
        images = payload.get("images")
        if not isinstance(images, dict):
            return None
        secure_base_url = images.get("secure_base_url")
        if not isinstance(secure_base_url, str) or not secure_base_url.strip():
            return None
        self._image_base_url = secure_base_url.rstrip("/") + "/"
        return self._image_base_url

    @staticmethod
    def _normalize_name(value: str) -> str:
        return " ".join(value.strip().casefold().split())
