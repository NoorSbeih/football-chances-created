# Chances created

Chances created counts the last pass before a shot. This study rebuilds Premier League 2015/16 from StatsBomb open data and tests whether that count describes creativity, and for which positions it fails.

The four questions are quality, coverage, stability, and dependence. None of them has an answer yet. This repository is the Phase 0 scaffold: the package, the locked thresholds, and a cover page. Extract starts in Phase 1. See [PLAN.md](PLAN.md).

Built by Noor Sbeih. MIT licence. The data is free.

## How to run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
chances-created build --competition pl2015
pytest
cd web
npm ci
npm run dev
```

`chances-created build` reads `config/competitions.yaml` and stops. It does not download events. Parquet and the DuckDB file are gitignored.

```powershell
ruff check .
ruff format --check .
pytest
cd web
npm run lint
npm run build
```

`npm run lint` calls ESLint. Next.js 16 removed `next lint`. `npm run build` writes a static site to `web/out`.
