import io
import json
import urllib.parse
from unittest import mock

import pytest

import frontline_compass as fc
from frontline_compass.__main__ import main

ITEM = {
    "title": "Ukrainian drones hit Ryazan rail substation",
    "url": "https://thefrontlinecompass.com/news/ryazan-drone-attack-408-drones-rail-substation-refinery/",
    "summary": "A large drone attack on Ryazan injured five people.",
    "type": "news",
    "section": "Energy War",
    "tags": ["Ryazan"],
    "image": None,
    "published": "2026-12-17T10:35:00+00:00",
    "updated": "2026-12-17T09:45:22+00:00",
}
ARTICLE = dict(
    ITEM,
    key_facts=[{"status": "claimed", "label": "Claimed", "fact": "408 drones shot down.", "source": "Russian defence ministry"}],
    sources=[{"name": "Kyiv Independent — Fires burn in Ryazan", "url": "https://kyivindependent.com/x/"}],
)
CSV = "# Frontline Compass — CC BY 4.0\ndate,title,lat\n2026-12-16,Talks,52.1\n"
ROUTES = {
    "/api/v1/latest.json": {"count": 1, "items": [ITEM]},
    "/api/v1/search.json": {"count": 1, "items": [ITEM]},
    "/api/v1/article.json": ARTICLE,
    "/data/json/peace-talks.json": {"dataset": "Peace talks", "count": 1, "items": [{"date": "2026-12-16", "title": "Talks"}]},
    "/api/alerts/": {"updated": "2026-12-18T14:06:01Z", "active": 1, "states": [{"name": "Kyiv region", "status": "alert"}, {"name": "Lviv", "status": "clear"}]},
}
calls = []


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=None):
    u = urllib.parse.urlparse(req.full_url)
    calls.append((u.path, urllib.parse.parse_qs(u.query), req.get_header("User-agent")))
    if u.path == "/data/peace-talks.csv":
        return Resp(CSV.encode())
    if u.path not in ROUTES:
        return Resp(json.dumps({"error": "not found"}).encode())
    return Resp(json.dumps(ROUTES[u.path]).encode())


@pytest.fixture(autouse=True)
def patched():
    calls.clear()
    with mock.patch("urllib.request.urlopen", fake_urlopen):
        yield


def test_latest_params_and_parsing():
    items = fc.latest(limit=5, section="refinery-war", type="news")
    assert items[0].slug == "ryazan-drone-attack-408-drones-rail-substation-refinery"
    path, q, ua = calls[0]
    assert path == "/api/v1/latest.json" and q == {"limit": ["5"], "section": ["refinery-war"], "type": ["news"]}
    assert ua.startswith("frontline-compass-python/")


def test_latest_validates():
    with pytest.raises(ValueError):
        fc.latest(section="nope")


def test_search():
    assert fc.search("refinery")[0].title.startswith("Ukrainian")
    assert calls[0][1]["q"] == ["refinery"]


def test_article_from_url_and_citation():
    a = fc.article(ITEM["url"])
    assert calls[0][1]["slug"] == ["ryazan-drone-attack-408-drones-rail-substation-refinery"]
    assert a.key_facts[0].status == "claimed"
    assert "Frontline Compass, 2026-12-17" in a.citation()


def test_errors():
    with pytest.raises(fc.FrontlineCompassError):
        fc.Client()._json("/missing")


def test_datasets():
    assert fc.dataset("peace-talks")[0]["title"] == "Talks"
    assert fc.parse_csv(fc.dataset_csv("peace-talks")) == [{"date": "2026-12-16", "title": "Talks", "lat": "52.1"}]
    with pytest.raises(ValueError):
        fc.dataset("x")


def test_cli(capsys):
    assert main(["alerts"]) == 0
    out = capsys.readouterr().out
    assert "Kyiv region" in out and "Lviv" not in out
    assert main(["article", "ryazan-drone-attack-408-drones-rail-substation-refinery"]) == 0
    assert "[Claimed]" in capsys.readouterr().out
    assert main(["--json", "latest", "-n", "1"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["section"] == "Energy War"
