# Global CO₂ Emissions Dashboard

A Streamlit dashboard backed by a Python ETL pipeline and DuckDB. See [DOCUMENTATION.md](DOCUMENTATION.md) for the full project report, data dictionary, methodology, testing checklist and limitations.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
python -m pip install -r requirements.txt
python etl.py
streamlit run dashboard.py
```

Use `python etl.py --refresh` to download the source CSV again. The source file and DuckDB database are created in `data/`.
