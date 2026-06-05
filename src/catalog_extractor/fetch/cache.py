from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class FetchResult:
    url: str
    html: str
    cache_path: Path
    from_cache: bool


class SourceCache:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def fetch(self, url: str, offline: bool = False) -> FetchResult:
        cache_path = self.cache_path_for(url)
        if offline:
            if not cache_path.exists():
                raise FileNotFoundError(f"No cached source for offline URL: {url}")
            return FetchResult(url, cache_path.read_text(encoding="utf-8"), cache_path, True)

        try:
            request = Request(url, headers={"User-Agent": "iyte-course-catalog-extractor/0.1"})
            with urlopen(request, timeout=30) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                html = response.read().decode(charset, errors="replace")
            cache_path.write_text(html, encoding="utf-8")
            return FetchResult(url, html, cache_path, False)
        except (OSError, URLError):
            if cache_path.exists():
                return FetchResult(url, cache_path.read_text(encoding="utf-8"), cache_path, True)
            raise

    def cache_path_for(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        return self.cache_dir / f"{digest}.html"

