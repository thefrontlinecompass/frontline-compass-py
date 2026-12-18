# frontline-compass (Python)

Python client and command line for **[Frontline Compass](https://thefrontlinecompass.com)**: sourced reporting on the Russia–Ukraine war, NATO's eastern flank and the energy war, with every key fact labelled *Confirmed*, *Reported*, *Claimed* or *Not established*.

- Latest reports and keyword search
- Key facts with their confirmation status and named sources
- Open tracker data (CC BY 4.0): Ukrainian strikes on Russian oil facilities, Russian hybrid incidents on NATO's eastern flank, the peace talks timeline
- Live air raid alert status for every region of Ukraine
- No API key, no dependencies (pandas optional)

## Install

```bash
pip install git+https://github.com/thefrontlinecompass/frontline-compass-py
# with pandas support
pip install "frontline-compass[pandas] @ git+https://github.com/thefrontlinecompass/frontline-compass-py"
```

## Use it in Python

```python
import frontline_compass as fc

for a in fc.latest(limit=5, section="refinery-war"):
    print(a.published[:10], a.title, a.url)

report = fc.article(a.slug)            # or a full article URL
for k in report.key_facts:
    print(f"[{k.label}] {k.fact} — {k.source}")
print(report.citation())

strikes = fc.dataset("refinery-strikes")   # list of dicts
df = fc.dataframe("eastern-flank-incidents")  # pandas DataFrame

alerts = fc.air_raid_alerts()
print(alerts["active"], "regions under alert")
```

| Function | Returns |
|---|---|
| `latest(limit, section, type)` | Latest reports. Sections: `ukraine-war`, `nato-frontline`, `crimea-kerch`, `refinery-war`, `home-front`, `great-powers`. Types: `news`, `analysis`, `explainer`, `video` |
| `search(query, limit)` | Reports matching a keyword |
| `article(slug_or_url)` | One report with `key_facts` and `sources` |
| `dataset(name)` / `dataset_csv(name)` / `dataframe(name)` | `refinery-strikes`, `eastern-flank-incidents`, `peace-talks` |
| `air_raid_alerts()` | Alert status per region of Ukraine |

## Command line

```bash
frontline-compass latest -n 5 --section nato-frontline
frontline-compass search "Kerch bridge"
frontline-compass article ryazan-drone-attack-408-drones-rail-substation-refinery
frontline-compass dataset refinery-strikes -o refinery-strikes.csv
frontline-compass alerts
frontline-compass --json latest      # raw JSON
```

## Related

- **[frontline-compass-mcp](https://github.com/thefrontlinecompass/frontline-compass-mcp)**: the same data as tools for Claude, Cursor and other MCP clients
- **[frontline-compass-data](https://github.com/thefrontlinecompass/frontline-compass-data)**: the datasets as CSV/JSON, updated daily
- **[JSON API docs](https://thefrontlinecompass.com/api/v1/)** · **[Open data](https://thefrontlinecompass.com/data/)**

## Credit and licence

Code: MIT. Tracker data: CC BY 4.0, credit "Frontline Compass" with a link to the tracker page. Headlines, summaries and key facts may be quoted with credit and a link to the article URL. Please cache responses rather than polling.

Air raid alert data is for information only. People in Ukraine should follow official alerts.
