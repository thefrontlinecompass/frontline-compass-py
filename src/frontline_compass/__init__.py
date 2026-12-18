"""Frontline Compass: sourced Russia-Ukraine war news, labelled key facts and open tracker data.

Free, read-only client for https://thefrontlinecompass.com. No API key and no
dependencies beyond the Python standard library.

    >>> import frontline_compass as fc
    >>> for item in fc.latest(limit=5):
    ...     print(item.published, item.title)

Please cache responses, credit "Frontline Compass" and link to the article URL
when you use the data. Tracker datasets are CC BY 4.0.
"""

from __future__ import annotations

import csv
import io
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

__version__ = "0.1.0"
__all__ = [
    "Article",
    "KeyFact",
    "Client",
    "FrontlineCompassError",
    "DATASETS",
    "SECTIONS",
    "TYPES",
    "latest",
    "search",
    "article",
    "dataset",
    "dataset_csv",
    "dataframe",
    "air_raid_alerts",
]

BASE_URL = os.environ.get("FRONTLINE_COMPASS_URL", "https://thefrontlinecompass.com").rstrip("/")
USER_AGENT = f"frontline-compass-python/{__version__} (+https://github.com/thefrontlinecompass/frontline-compass-py)"

#: Tracker datasets published under CC BY 4.0.
DATASETS = ("refinery-strikes", "eastern-flank-incidents", "peace-talks")
#: Site sections accepted by :func:`latest`.
SECTIONS = ("ukraine-war", "nato-frontline", "crimea-kerch", "refinery-war", "home-front", "great-powers")
#: Report types accepted by :func:`latest`.
TYPES = ("news", "analysis", "explainer", "video")


class FrontlineCompassError(Exception):
    """Raised when the API cannot be reached or returns an error."""


@dataclass
class KeyFact:
    """One key fact with its confirmation status (confirmed, reported, claimed or unknown)."""

    status: str
    label: str
    fact: str
    source: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "KeyFact":
        return cls(
            status=d.get("status", ""),
            label=d.get("label", ""),
            fact=d.get("fact", ""),
            source=d.get("source", ""),
        )


@dataclass
class Article:
    """A Frontline Compass report."""

    title: str
    url: str
    summary: str = ""
    type: str = ""
    section: str = ""
    tags: List[str] = field(default_factory=list)
    image: Optional[str] = None
    published: Optional[str] = None
    updated: Optional[str] = None
    key_facts: List[KeyFact] = field(default_factory=list)
    sources: List[Dict[str, str]] = field(default_factory=list)
    video: Optional[Dict[str, Any]] = None

    @property
    def slug(self) -> str:
        """The article slug, usable with :func:`article`."""
        return self.url.rstrip("/").rsplit("/", 1)[-1]

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Article":
        return cls(
            title=d.get("title", ""),
            url=d.get("url", ""),
            summary=d.get("summary", ""),
            type=d.get("type", ""),
            section=d.get("section", ""),
            tags=list(d.get("tags") or []),
            image=d.get("image"),
            published=d.get("published"),
            updated=d.get("updated"),
            key_facts=[KeyFact.from_dict(k) for k in d.get("key_facts") or []],
            sources=list(d.get("sources") or []),
            video=d.get("video"),
        )

    def citation(self) -> str:
        """A short credit line to use when quoting this report."""
        return f'"{self.title}", Frontline Compass, {(self.published or "")[:10]}, {self.url}'


class Client:
    """HTTP client. Use the module-level functions unless you need a custom base URL or timeout."""

    def __init__(self, base_url: str = BASE_URL, timeout: float = 20.0, user_agent: str = USER_AGENT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent

    # -- transport -------------------------------------------------------
    def _get(self, path: str, params: Optional[Dict[str, Any]] = None, accept: str = "application/json") -> bytes:
        query = {k: v for k, v in (params or {}).items() if v is not None}
        url = self.base_url + path + ("?" + urllib.parse.urlencode(query) if query else "")
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            raise FrontlineCompassError(f"HTTP {e.code} for {url}") from e
        except urllib.error.URLError as e:
            raise FrontlineCompassError(f"Cannot reach {url}: {e.reason}") from e

    def _json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        data = json.loads(self._get(path, params).decode("utf-8"))
        if isinstance(data, dict) and data.get("error"):
            raise FrontlineCompassError(str(data["error"]))
        return data

    # -- news ------------------------------------------------------------
    def latest(self, limit: int = 20, section: Optional[str] = None, type: Optional[str] = None) -> List[Article]:
        """Latest reports, newest first. ``section`` is one of :data:`SECTIONS`, ``type`` one of :data:`TYPES`."""
        if section is not None and section not in SECTIONS:
            raise ValueError(f"section must be one of {SECTIONS}")
        if type is not None and type not in TYPES:
            raise ValueError(f"type must be one of {TYPES}")
        d = self._json("/api/v1/latest.json", {"limit": limit, "section": section, "type": type})
        return [Article.from_dict(i) for i in d.get("items", [])]

    def search(self, query: str, limit: int = 10) -> List[Article]:
        """Reports matching a keyword."""
        d = self._json("/api/v1/search.json", {"q": query, "limit": limit})
        return [Article.from_dict(i) for i in d.get("items", [])]

    def article(self, slug_or_url: str) -> Article:
        """One report with its key facts and sources. Accepts a slug or a full article URL."""
        slug = slug_or_url.rstrip("/").rsplit("/", 1)[-1]
        return Article.from_dict(self._json("/api/v1/article.json", {"slug": slug}))

    # -- data ------------------------------------------------------------
    def dataset(self, name: str) -> List[Dict[str, Any]]:
        """Rows of a tracker dataset (see :data:`DATASETS`) as a list of dicts."""
        _check_dataset(name)
        return list(self._json(f"/data/json/{name}.json").get("items", []))

    def dataset_info(self, name: str) -> Dict[str, Any]:
        """Dataset metadata: title, description, licence, tracker page and row count."""
        _check_dataset(name)
        d = self._json(f"/data/json/{name}.json")
        return {k: v for k, v in d.items() if k != "items"}

    def dataset_csv(self, name: str) -> str:
        """The dataset as CSV text (the first line is a ``#`` credit comment)."""
        _check_dataset(name)
        return self._get(f"/data/{name}.csv", accept="text/csv").decode("utf-8")

    def dataframe(self, name: str):
        """The dataset as a pandas DataFrame (requires ``pip install frontline-compass[pandas]``)."""
        try:
            import pandas as pd  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise ImportError("pandas is required: pip install 'frontline-compass[pandas]'") from e
        text = self.dataset_csv(name)
        df = pd.read_csv(io.StringIO(text), comment=None, skiprows=_comment_lines(text))
        for col in ("date",):
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
        return df

    # -- live ------------------------------------------------------------
    def air_raid_alerts(self) -> Dict[str, Any]:
        """Current air raid alert status per region of Ukraine (refreshed every minute).

        For information only: people in Ukraine should follow official alerts.
        """
        return self._json("/api/alerts/")


def _check_dataset(name: str) -> None:
    if name not in DATASETS:
        raise ValueError(f"dataset must be one of {DATASETS}")


def _comment_lines(text: str) -> int:
    n = 0
    for line in text.splitlines():
        if line.startswith("#"):
            n += 1
        else:
            break
    return n


def parse_csv(text: str) -> List[Dict[str, str]]:
    """Parse dataset CSV text into a list of dicts, skipping the credit comment."""
    lines = text.splitlines()[_comment_lines(text):]
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


_default = Client()


def latest(limit: int = 20, section: Optional[str] = None, type: Optional[str] = None) -> List[Article]:
    """Latest reports. See :meth:`Client.latest`."""
    return _default.latest(limit=limit, section=section, type=type)


def search(query: str, limit: int = 10) -> List[Article]:
    """Reports matching a keyword. See :meth:`Client.search`."""
    return _default.search(query, limit=limit)


def article(slug_or_url: str) -> Article:
    """One report with key facts and sources. See :meth:`Client.article`."""
    return _default.article(slug_or_url)


def dataset(name: str) -> List[Dict[str, Any]]:
    """Tracker dataset rows. See :meth:`Client.dataset`."""
    return _default.dataset(name)


def dataset_csv(name: str) -> str:
    """Tracker dataset as CSV text. See :meth:`Client.dataset_csv`."""
    return _default.dataset_csv(name)


def dataframe(name: str):
    """Tracker dataset as a pandas DataFrame. See :meth:`Client.dataframe`."""
    return _default.dataframe(name)


def air_raid_alerts() -> Dict[str, Any]:
    """Current air raid alerts in Ukraine. See :meth:`Client.air_raid_alerts`."""
    return _default.air_raid_alerts()
