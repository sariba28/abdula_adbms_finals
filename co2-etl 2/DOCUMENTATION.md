# Global CO₂ Emissions Dashboard
## DS314 / Data Engineering Project Documentation

**Project type:** Streamlit data dashboard and Python ETL pipeline  
**Dataset:** Our World in Data — CO₂ and Greenhouse Gas Emissions  
**Storage and query engine:** DuckDB  
**Visualization:** Plotly  
**Status:** Corrected source code; execution against the live dataset remains to be verified in the target environment.

---

<img width="1465" height="778" alt="Screenshot 2027-01-01 at 11 45 15 PM" src="https://github.com/user-attachments/assets/97ee2834-4a0a-4af1-a322-f3f8f6a73fb2" />

<img width="1458" height="833" alt="Screenshot 2027-01-01 at 11 46 03 PM" src="https://github.com/user-attachments/assets/d67f8599-5cdc-4543-8e0f-a5c43ab27c86" />

<img width="1470" height="834" alt="Screenshot 2027-01-01 at 11 46 30 PM" src="https://github.com/user-attachments/assets/8b863535-5211-4d78-8df0-78bfb7d3c2a0" />


## 1. Project Overview

### 1.1 Name and purpose
The Global CO₂ Emissions Dashboard converts the Our World in Data (OWID) CO₂ dataset into structured analytical tables and presents the results through an interactive Streamlit application. It is designed to help users explore which countries report the largest fossil-fuel and industry CO₂ emissions, how emissions are distributed across recorded sources, and how selected countries change over time.

The project has two main parts: an ETL pipeline (`etl.py`) that downloads, cleans, validates and stores the data, and a Streamlit dashboard (`dashboard.py`) that queries the resulting DuckDB database.

### 1.2 Intended users
- Students and instructors studying data engineering, environmental issues or data visualization.
- Users who want to explore country-level CO₂ trends without writing SQL.
- Researchers or analysts who need a small, query-ready view of the OWID dataset for exploratory analysis.

### 1.3 Problem addressed
The source dataset is wide and contains country records as well as aggregates and rows with missing values. Directly exploring the raw CSV can be inconvenient. This project creates a repeatable preparation process and a dashboard with common comparisons, reducing the need to manually filter and reshape the source file.

### 1.4 Sustainable Development Goal connection
The project is relevant to **SDG 13: Climate Action**, particularly the need to understand and monitor emissions-related information. It can also support discussion of SDG 7 and SDG 12, but the dashboard itself is an exploratory information tool; it does not measure policy impact or establish the causes of emissions.

### 1.5 Scope and boundaries
The dashboard displays country-level fossil-fuel and industry CO₂ data available in the OWID source. It is not a complete inventory of every greenhouse gas or every emissions category. Country totals should not be interpreted as the full global total because some emissions, such as international aviation and shipping, are not assigned to individual countries in the same way.

---

## 2. System Design and User Interface

### 2.1 Interface and interaction
The dashboard provides:
1. A year slider for selecting the reporting year.
2. A country multiselect control for choosing countries to compare.
3. Three summary metrics: combined emissions among retained countries, number of countries with data, and the largest emitting country.
4. A horizontal bar chart showing the ten largest country emitters for the selected year.
5. A doughnut chart showing recorded emissions by source for the selected year.
6. Two time-series comparisons for selected countries: total CO₂ emissions and tonnes per person.
7. A country detail table containing rank, emissions, per-person emissions, carbon intensity and share.

The interface uses a wide layout and includes explanatory notes so that users do not confuse the sum of included countries with the complete global inventory.

### 2.2 User workflow
The user first selects a year and, optionally, countries to compare. The application queries the prepared DuckDB tables and updates the metric cards, charts and detail table. The country trend charts are displayed only when countries are selected.

### 2.3 Data interpretation
- **Mt CO₂:** million tonnes of carbon dioxide.
- **Tonnes per person:** country CO₂ in million tonnes multiplied by one million and divided by population.
- **kg per GDP dollar:** country CO₂ in million tonnes multiplied by one billion and divided by GDP.
- **Share (%):** a country's emissions divided by the sum of emissions for countries retained in that year.
- **Emission rank:** rank within the retained country records for the selected year; rank 1 is the largest value.

---

## 3. System Architecture and Workflow

### 3.1 Main components

| Component | File / technology | Responsibility |
|---|---|---|
| Data extraction | `etl.py`, Python `urllib` | Downloads the OWID CSV when missing or refreshed |
| Raw storage | DuckDB `raw_co2` | Preserves source columns for processing |
| Cleaning and transformation | `etl.py`, DuckDB SQL | Filters records, casts values, resolves duplicate country-year rows and derives indicators |
| Analytics marts | `mart_country_year`, `mart_source` | Stores country-year indicators and normalized source records |
| Dashboard | `dashboard.py`, Streamlit | Provides filters, metrics, charts and a data table |
| Charts | Plotly | Renders interactive bar, doughnut and line charts |

### 3.2 ETL workflow
1. **Extract:** download the CSV from the OWID CO₂ data repository. An existing local copy is reused unless `--refresh` is supplied.
2. **Load raw:** read the CSV into DuckDB as `raw_co2`.
3. **Clean:** retain country-like ISO records (three-character codes and Kosovo), years from 1950 onward, and rows with a CO₂ total. Convert numeric fields to their intended types.
4. **Resolve duplicates:** retain one record per ISO code and year using a deterministic completeness-based ordering.
5. **Transform:** calculate per-person emissions, carbon intensity, percentage share and annual emission rank.
6. **Reshape:** unpivot coal, oil, gas, cement and flaring values into source rows in `mart_source`.
7. **Validate and commit:** run quality checks. The table rebuild is committed only when all checks pass; otherwise the transaction is rolled back.

### 3.3 Dashboard query workflow
The Streamlit application opens the DuckDB file in read-only mode. It retrieves the available year range and country list, reads values for the selected year, and queries the historical series for each selected country. Query results are cached briefly to avoid repeatedly running identical queries during interaction.

---

## 4. Dataset and Data Preparation

### 4.1 Dataset source
**Our World in Data — CO₂ and Greenhouse Gas Emissions**  
Repository: https://github.com/owid/co2-data  
CSV endpoint used by the pipeline: https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv  
The repository identifies the dataset licensing and attribution information. Users should review the source repository for current licensing, methodology and updates before redistribution.

### 4.2 Data included
The ETL process uses the following source fields:
- `country`, `iso_code`, `year`
- `population`, `gdp`
- `co2`
- `coal_co2`, `oil_co2`, `gas_co2`, `cement_co2`, `flaring_co2`

The clean table retains country records from 1950 onward when a total CO₂ value is present. Aggregate regions and groups without a qualifying ISO code are excluded.

### 4.3 Cleaning and preparation
- Trim leading and trailing spaces from country and ISO code values.
- Cast year, population, GDP and emissions to numeric types.
- Exclude records without a country label, qualifying ISO code, year or total CO₂ value.
- Resolve repeated ISO-code/year combinations by preferring records with more complete population, GDP and source fields.
- Keep missing population or GDP as null rather than inventing values.
- Reshape source columns into a long table for source-level aggregation.

### 4.4 Data dictionary

| Table | Field | Description |
|---|---|---|
| `raw_co2` | Source CSV columns | Raw source data loaded into DuckDB |
| `clean_co2` | `country`, `iso_code`, `year` | Country identity and reporting year |
| `clean_co2` | `population`, `gdp` | Population and GDP values from OWID |
| `clean_co2` | `co2_mt` | Total CO₂ in million tonnes |
| `clean_co2` | `coal`, `oil`, `gas`, `cement`, `flaring` | CO₂ by recorded source, in million tonnes |
| `mart_country_year` | `tonnes_per_person` | CO₂ tonnes per person |
| `mart_country_year` | `kg_per_gdp_dollar` | CO₂ kilograms per GDP dollar |
| `mart_country_year` | `share_pct` | Share of retained country emissions in the same year |
| `mart_country_year` | `emission_rank` | Annual descending rank by total CO₂ |
| `mart_source` | `country`, `year`, `source`, `co2_mt` | Long-format source-level emissions |

---

## 5. Analytics and Visualization

### 5.1 Key questions
- Which countries have the highest recorded CO₂ emissions in a selected year?
- How are recorded emissions distributed across coal, oil, gas, cement and flaring?
- How have total emissions changed over time in selected countries?
- How do per-person emissions compare across selected countries?
- What are the annual rank and share values for each country?

### 5.2 Visualization choices
- **Horizontal bar chart:** supports ranking and comparison of the top ten emitters.
- **Doughnut chart:** summarizes the contribution of each recorded source category.
- **Line charts:** show direction and change over time for selected countries.
- **Data table:** provides exact values alongside the visual summaries.
- **Metric cards:** present a compact summary for the chosen year.

### 5.3 Reading the results carefully
A larger total does not necessarily mean a larger per-person footprint. The share metric is calculated against the sum of retained country records, so it is not automatically the share of all worldwide emissions. Source categories can be missing or incomplete in the underlying data, and GDP-based indicators depend on GDP availability and definition.

---

## 6. How to Install and Run

### 6.1 Requirements
- Python 3.10 or newer recommended.
- Internet access for the first data download and for `--refresh`.
- Packages listed in `requirements.txt`: DuckDB, Streamlit and Plotly.

### 6.2 Setup
```bash
# Move into the project folder
cd co2-etl

# Create and activate a virtual environment
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -r requirements.txt
```

### 6.3 Build the database and launch the dashboard
```bash
python etl.py
streamlit run dashboard.py
```

To download a fresh copy of the dataset:
```bash
python etl.py --refresh
```

The generated CSV and DuckDB database are stored in the project's `data/` directory and are excluded from version control by `.gitignore`.

### 6.4 Troubleshooting
- **Database not found:** run `python etl.py` before starting Streamlit.
- **Download failure:** check the internet connection and try the ETL command again. A partial download is removed if extraction fails.
- **Missing dependency:** activate the virtual environment and run `python -m pip install -r requirements.txt`.
- **No records for a year:** choose another available year or rebuild the database from the current source file.
- **Database schema error:** rerun `python etl.py` to recreate the analytics tables.

---

## 7. Testing and Validation

### 7.1 Automated data-quality checks
The ETL pipeline checks that:
- the cleaned table is not empty;
- no duplicate ISO-code/year combinations remain;
- total emissions are not negative;
- country, ISO code and year are present;
- source-level emissions are not negative.

The checks run before the transaction is committed. A failed check triggers a rollback.

### 7.2 Dashboard test checklist
| Test | Expected behavior |
|---|---|
| Start dashboard before ETL | Shows an instruction to build the database |
| Load a valid database | Displays year and country controls |
| Change year | Updates metrics, top-ten chart, source chart and table |
| Select countries | Displays the selected countries' time series |
| Clear country selection | Shows a helpful message instead of empty charts |
| Select year with no source values | Shows an explanatory no-data message |
| Query missing database tables | Shows a readable database error and rebuild instruction |

### 7.3 Verification status
The source code has been reviewed and updated in this deliverable. A live ETL run and browser-level Streamlit test were **not completed in this environment**, because the required DuckDB and Streamlit packages were not available and package installation could not reach the package index. Therefore, no claim is made that the dataset was downloaded or that the dashboard was successfully executed here. Run the commands in Section 6 and record the actual environment, row counts and observed results before final academic submission.

---

## 8. Corrections and Improvements

| Area | Correction / improvement |
|---|---|
| Duplicate handling | Replaced `SELECT DISTINCT`-only handling with deterministic one-row-per-ISO-code/year selection |
| Numeric conversion | Uses `try_cast` for source numeric fields so malformed optional values become null rather than aborting the entire query |
| Download safety | Downloads to a temporary `.part` file and atomically replaces the CSV only after a successful non-empty download |
| Transaction safety | Explicitly rolls back table changes when transformation or validation fails |
| Dashboard startup | Checks for a missing database, empty marts and unavailable tables before rendering controls |
| Empty result handling | Adds messages for years or selections with no usable data |
| Query performance | Adds short-lived caching to repeated dashboard queries |
| Presentation | Adds clearer chart labels, hover details and an interpretation note about country totals |

---

## 9. Limitations and Recommendations

| Limitation | Recommended next step |
|---|---|
| Data is refreshed manually | Schedule the ETL or provide a controlled refresh workflow |
| The source dataset may change | Record download date, source commit/version and row counts for each build |
| Country coverage is defined by the ISO filter | Document the exact country inclusion rule and review special territories |
| Missing GDP or population creates null derived values | Show coverage counts and avoid comparing indicators with very different data availability |
| Source categories may not sum to total CO₂ | Explain source coverage and display missing-source information |
| Dashboard focuses on CO₂, not all greenhouse gases | Add other gases only with clear units and consistent methodology |
| No automated dashboard/browser test suite is included | Add Streamlit AppTest or browser tests and save test evidence |

---

## 10. References

Our World in Data. (n.d.). *CO₂ and Greenhouse Gas Emissions*. GitHub repository. https://github.com/owid/co2-data

DuckDB. (n.d.). *DuckDB documentation*. https://duckdb.org/docs/

Plotly. (n.d.). *Plotly Python graphing library*. https://plotly.com/python/

Streamlit. (n.d.). *Streamlit documentation*. https://docs.streamlit.io/

Python Software Foundation. (n.d.). *urllib.request — Extensible library for opening URLs*. https://docs.python.org/3/library/urllib.request.html

**Attribution note:** Cite Our World in Data and consult the dataset repository for the applicable license and any third-party source terms when presenting or redistributing results.

