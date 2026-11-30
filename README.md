# mapping-dashboard-45day

Static priority dashboard for Kanwal's 45-day SEO topical mapping plan (limousines.ae + malayachts.ae).

## Build data

```powershell
python scripts/build_data.py
```

Reads `dashboard-input/` (PLAN.txt and CSV exports) and writes `data.json`.

## View locally

Open `index.html` in a browser (or serve the folder with any static file server).

## Publish

GitHub Pages serves from the repo root (`index.html` + `data.json`).