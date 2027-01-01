"""ETL pipeline: Our World in Data CO2 CSV -> DuckDB analytics tables."""
import argparse
import logging
import os
import urllib.request
from pathlib import Path

import duckdb

URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CSV = DATA_DIR / "owid-co2-data.csv"
DB = DATA_DIR / "co2.duckdb"
log = logging.getLogger("co2_etl")


def extract(refresh=False):
    """Download the source CSV when missing or when refresh is requested."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if refresh or not CSV.exists():
        temp = CSV.with_suffix(".part")
        try:
            request = urllib.request.Request(
                URL, headers={"User-Agent": "CO2-ETL-Student-Project/1.0"}
            )
            with urllib.request.urlopen(request, timeout=120) as response, temp.open("wb") as target:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
            if not temp.exists() or temp.stat().st_size == 0:
                raise RuntimeError("The downloaded source CSV is empty.")
            os.replace(temp, CSV)
        except Exception:
            temp.unlink(missing_ok=True)
            raise
        log.info("Downloaded source data to %s", CSV)
    else:
        log.info("Using existing source file %s", CSV)
    if not CSV.exists() or CSV.stat().st_size == 0:
        raise FileNotFoundError(f"Source CSV is missing or empty: {CSV}")


def load_raw(con):
    """Load the source file without modifying its original values."""
    con.execute(
        """CREATE OR REPLACE TABLE raw_co2 AS
           SELECT * FROM read_csv(?, header = true, sample_size = -1, ignore_errors = false)""",
        [str(CSV)],
    )


TRANSFORMS = """
CREATE OR REPLACE TABLE clean_co2 AS
WITH eligible AS (
    SELECT
        trim(country) AS country,
        trim(iso_code) AS iso_code,
        CAST(year AS INTEGER) AS year,
        try_cast(population AS BIGINT) AS population,
        try_cast(gdp AS DOUBLE) AS gdp,
        try_cast(co2 AS DOUBLE) AS co2_mt,
        try_cast(coal_co2 AS DOUBLE) AS coal,
        try_cast(oil_co2 AS DOUBLE) AS oil,
        try_cast(gas_co2 AS DOUBLE) AS gas,
        try_cast(cement_co2 AS DOUBLE) AS cement,
        try_cast(flaring_co2 AS DOUBLE) AS flaring
    FROM raw_co2
    WHERE (length(trim(iso_code)) = 3 OR trim(iso_code) = 'OWID_KOS')
      AND try_cast(year AS INTEGER) >= 1950
      AND try_cast(co2 AS DOUBLE) IS NOT NULL
      AND trim(country) <> ''
),
ranked AS (
    SELECT *,
        row_number() OVER (
            PARTITION BY iso_code, year
            ORDER BY
                (population IS NOT NULL) DESC,
                (gdp IS NOT NULL) DESC,
                (coal IS NOT NULL) DESC,
                (oil IS NOT NULL) DESC,
                (gas IS NOT NULL) DESC,
                country
        ) AS row_choice
    FROM eligible
)
SELECT country, iso_code, year, population, gdp, co2_mt,
       coal, oil, gas, cement, flaring
FROM ranked
WHERE row_choice = 1;

CREATE OR REPLACE TABLE mart_country_year AS
SELECT
    country,
    iso_code,
    year,
    population,
    gdp,
    co2_mt,
    co2_mt * 1000000.0 / NULLIF(population, 0) AS tonnes_per_person,
    co2_mt * 1000000000.0 / NULLIF(gdp, 0) AS kg_per_gdp_dollar,
    100.0 * co2_mt /
        NULLIF(sum(co2_mt) OVER (PARTITION BY year), 0) AS share_pct,
    rank() OVER (PARTITION BY year ORDER BY co2_mt DESC) AS emission_rank
FROM clean_co2;

CREATE OR REPLACE TABLE mart_source AS
SELECT country, year, source, co2_mt
FROM (
    UNPIVOT (
        SELECT country, year, coal, oil, gas, cement, flaring
        FROM clean_co2
    )
    ON coal, oil, gas, cement, flaring
    INTO NAME source VALUE co2_mt
)
WHERE co2_mt IS NOT NULL;
"""

CHECKS = {
    "clean table is empty": "SELECT count(*) = 0 FROM clean_co2",
    "duplicate country-year": """
        SELECT count(*) > 0
        FROM (
            SELECT iso_code, year
            FROM clean_co2
            GROUP BY iso_code, year
            HAVING count(*) > 1
        )
    """,
    "negative total emissions": "SELECT count(*) > 0 FROM clean_co2 WHERE co2_mt < 0",
    "missing country, ISO code, or year": """
        SELECT count(*) > 0
        FROM clean_co2
        WHERE country IS NULL OR country = '' OR iso_code IS NULL OR year IS NULL
    """,
    "invalid source emissions": "SELECT count(*) > 0 FROM mart_source WHERE co2_mt < 0",
}


def validate(con):
    """Raise an exception when a data-quality assertion fails."""
    for problem, sql in CHECKS.items():
        failed = con.execute(sql).fetchone()[0]
        if failed:
            raise ValueError(f"Data quality check failed: {problem}")
    log.info("All data-quality checks passed.")


def run(refresh=False):
    extract(refresh=refresh)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB)) as con:
        con.execute("BEGIN TRANSACTION")
        try:
            load_raw(con)
            con.execute(TRANSFORMS)
            validate(con)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise

        for table in ("raw_co2", "clean_co2", "mart_country_year", "mart_source"):
            count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            log.info("%s: %s rows", table, f"{count:,}")
    log.info("ETL completed. Database: %s", DB)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the CO2 DuckDB analytics database.")
    parser.add_argument("--refresh", action="store_true", help="Download a fresh OWID CSV.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(refresh=args.refresh)
