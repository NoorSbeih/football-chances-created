# Chances created

Chances created counts the last pass before a shot. This study rebuilds Premier League 2015/16 from StatsBomb open data and tests whether that count describes creativity, and for which positions it fails.

The four questions are quality, coverage, stability, and dependence. The Premier League 2015/16 answers, and which of them carried to the WSL, are in [docs/findings.md](docs/findings.md). See [PLAN.md](PLAN.md).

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

The first `chances-created build --competition pl2015` downloads that season, loads `raw`, and builds minutes, key passes, the rest of the chain, the expected-threat grid, and the analysis. It prints the key-pass check, any team whose minutes are not 11 times the match length, whether possession xG credited to the shooters matches the match's shot xG, the top 20 chances created per 90, whether the grid rises toward the goal, and the correlations with their intervals. The grid is also written to `web/public/data/xt/pl2015.json`. The written answers are in `docs/findings.md`. A later build prints `cache hit, skipped HTTP`. Parquet and `data/chances_created.duckdb` are gitignored. WSL 2020/21 is `--competition wsl2020`.

```powershell
ruff check .
ruff format --check .
pytest
cd web
npm run lint
npm run build
```

`npm run lint` calls ESLint. Next.js 16 removed `next lint`. `npm run build` writes a static site to `web/out`.
