import asyncio
from typing import Any
from urllib.parse import quote
import aiohttp
from .config import config

class MangaAPIError(RuntimeError):
    pass

class MangaAPI:
    def __init__(self) -> None:
        self.timeout = aiohttp.ClientTimeout(total=config.request_timeout)
        self.session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=self.timeout, headers={'Accept':'application/json','User-Agent':'MangaNawBot/1.0'})

    async def close(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()

    async def _get(self, base: str, path: str, params: dict | None = None) -> Any:
        await self.start()
        assert self.session is not None
        url = f'{base.rstrip("/")}/{path.lstrip("/")}'
        try:
            async with self.session.get(url, params=params) as response:
                body = await response.text()
                if response.status >= 400:
                    raise MangaAPIError(f'API {response.status}: {body[:240]}')
                try:
                    import json
                    return json.loads(body)
                except ValueError as exc:
                    raise MangaAPIError('The manga API returned non-JSON data.') from exc
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise MangaAPIError(f'Cannot connect to manga API: {exc}') from exc

    @staticmethod
    def _items(data: Any) -> list[dict]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ('results','items','manga','data','sources'):
                value = data.get(key)
                if isinstance(value, list):
                    return [x for x in value if isinstance(x, dict)]
        return []

    async def sources(self) -> list[dict]:
        data = await self._get(config.manga_api_base_url, '/api/v1/sources')
        return self._items(data)

    async def search(self, source: str, query: str) -> list[dict]:
        # The engine's normalized search endpoint accepts source and q.
        base = config.fareeqx_api_base_url if source == 'fareeqx' and config.fareeqx_api_base_url else config.manga_api_base_url
        paths = ['/api/v1/search', '/api/v1/manga/search']
        last_error: Exception | None = None
        for path in paths:
            try:
                data = await self._get(base, path, {'source':source,'q':query,'query':query})
                return self._items(data)
            except MangaAPIError as exc:
                last_error = exc
                if '404' not in str(exc):
                    raise
        raise MangaAPIError(f'Search endpoint not found. Check engine route configuration. {last_error or ""}')

    async def details(self, source: str, manga_id: str) -> dict:
        from urllib.parse import quote
        base = config.fareeqx_api_base_url if source == 'fareeqx' and config.fareeqx_api_base_url else config.manga_api_base_url
        data = await self._get(base, f'/api/v1/manga/{quote(manga_id, safe="")}', {'source':source})
        if isinstance(data, dict) and isinstance(data.get('data'), dict):
            return data['data']
        return data if isinstance(data, dict) else {'items':self._items(data)}

    async def chapters(self, source: str, manga_id: str) -> list[dict]:
        from urllib.parse import quote
        base = config.fareeqx_api_base_url if source == 'fareeqx' and config.fareeqx_api_base_url else config.manga_api_base_url
        data = await self._get(base, f'/api/v1/manga/{quote(manga_id, safe="")}/chapters', {'source':source})
        return self._items(data)

    async def download_original(self, image_url: str) -> tuple[bytes, str]:
        """Download the exact source response bytes; never resize, recompress, or convert."""
        await self.start()
        assert self.session is not None
        from urllib.parse import urlparse
        import os
        try:
            async with self.session.get(image_url, allow_redirects=True) as response:
                if response.status >= 400:
                    raise MangaAPIError(f'Original image HTTP {response.status}: {image_url}')
                content_type = response.headers.get('Content-Type', '').split(';', 1)[0].lower()
                if not content_type.startswith('image/'):
                    raise MangaAPIError(f'Source did not return an image ({content_type or "unknown content type"}).')
                data = await response.read()
                if not data:
                    raise MangaAPIError('Source returned an empty image.')
                filename = os.path.basename(urlparse(str(response.url)).path) or 'manga-page'
                if '.' not in filename:
                    ext = content_type.split('/', 1)[1]
                    filename += '.' + ('jpg' if ext == 'jpeg' else ext)
                return data, filename
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise MangaAPIError(f'Could not download original image: {exc}') from exc

    async def pages(self, source: str, manga_id: str, chapter_id: str) -> list[Any]:
        from urllib.parse import quote
        base = config.fareeqx_api_base_url if source == 'fareeqx' and config.fareeqx_api_base_url else config.manga_api_base_url
        data = await self._get(base, f'/api/v1/manga/{quote(manga_id, safe="")}/chapters/{quote(chapter_id, safe="")}/pages', {'source':source})
        if isinstance(data, list): return data
        if isinstance(data, dict):
            for key in ('pages','images','data','results'):
                if isinstance(data.get(key), list): return data[key]
        return []

api = MangaAPI()
