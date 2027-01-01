"""Streamlit dashboard for the DuckDB CO2 analytics marts.

Build the database first with `python etl.py`, then run
`streamlit run dashboard.py`.
"""
import duckdb
import plotly.graph_objects as go
import streamlit as st

from etl import DB

st.set_page_config(page_title="Global CO2 Emissions", page_icon="🌍", layout="wide")


@st.cache_data(ttl=300, show_spinner=False)
def query(sql, params=()):
    """Run a read-only query and cache its result briefly."""
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql, list(params)).fetchall()


def show_figure(fig, title, y_title=None):
    fig.update_layout(
        title=title,
        yaxis_title=y_title,
        template="plotly_white",
        margin=dict(l=20, r=20, t=60, b=30),
        legend_title_text="",
    )
    st.plotly_chart(fig, use_container_width=True)


st.title("Global CO₂ Emissions")
st.caption(
    "Country-level fossil-fuel and industry CO₂ emissions. "
    "Source: Our World in Data CO₂ dataset (CC BY 4.0; see source attribution)."
)

if not DB.exists():
    st.warning("The analytics database has not been created yet.")
    st.code("python etl.py\nstreamlit run dashboard.py", language="bash")
    st.stop()

try:
    bounds = query("SELECT min(year), max(year), count(*) FROM mart_country_year")[0]
except duckdb.Error as exc:
    st.error("The database exists but its analytics tables could not be read. Rebuild it with `python etl.py`.")
    st.exception(exc)
    st.stop()

first_year, last_year, row_count = bounds
if not row_count or first_year is None or last_year is None:
    st.error("No country-year records are available. Run the ETL pipeline again and check the source CSV.")
    st.stop()

countries = [r[0] for r in query(
    "SELECT DISTINCT country FROM mart_country_year ORDER BY country"
)]
if not countries:
    st.error("No countries were found in the analytics table.")
    st.stop()

with st.sidebar:
    st.header("Dashboard filters")
    year = st.slider("Year", int(first_year), int(last_year), int(last_year))
    defaults = [c for c in ("Philippines", "Vietnam", "Thailand") if c in countries]
    chosen = st.multiselect("Compare countries", countries, default=defaults)
    st.caption("The comparison charts use the full available time series.")

total, count = query(
    """SELECT sum(co2_mt), count(*)
       FROM mart_country_year WHERE year = ?""",
    [year],
)[0]
leader = query(
    """SELECT country, share_pct
       FROM mart_country_year
       WHERE year = ?
       ORDER BY co2_mt DESC
       LIMIT 1""",
    [year],
)

k1, k2, k3 = st.columns(3)
k1.metric("Combined emissions of listed countries", f"{(total or 0):,.1f} Mt")
k2.metric("Countries with data", f"{count:,}")
if leader:
    leader_country, leader_share = leader[0]

    k3.metric(
        "Largest emitter",
        leader_country,
        f"{leader_share:.1f}% of listed-country total",
        delta_color="off"
    )
else:
    k3.metric("Largest emitter", "No data")

left, right = st.columns(2)
with left:
    rows = query(
        """SELECT country, co2_mt
           FROM mart_country_year
           WHERE year = ?
           ORDER BY co2_mt DESC
           LIMIT 10""",
        [year],
    )
    if rows:
        fig = go.Figure(go.Bar(
            x=[r[1] for r in rows],
            y=[r[0] for r in rows],
            orientation="h",
            hovertemplate="%{y}: %{x:,.2f} Mt<extra></extra>",
        ))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title="CO₂ emissions (million tonnes)")
        show_figure(fig, f"Top 10 emitting countries — {year}")
    else:
        st.info("No country emissions are available for this year.")

with right:
    rows = query(
        """SELECT source, sum(co2_mt) AS emissions
           FROM mart_source
           WHERE year = ?
           GROUP BY source
           HAVING sum(co2_mt) IS NOT NULL AND sum(co2_mt) > 0
           ORDER BY emissions DESC""",
        [year],
    )
    if rows:
        fig = go.Figure(go.Pie(
            labels=[r[0].replace("_", " ").title() for r in rows],
            values=[r[1] for r in rows],
            hole=0.48,
            hovertemplate="%{label}: %{value:,.2f} Mt (%{percent})<extra></extra>",
        ))
        show_figure(fig, f"Recorded emissions by source — {year}")
    else:
        st.info("Source-level values are not available for this year.")

st.subheader("Country trends")
if chosen:
    for column, label in (
        ("co2_mt", "CO₂ emissions (million tonnes)"),
        ("tonnes_per_person", "Tonnes of CO₂ per person"),
    ):
        fig = go.Figure()
        plotted = 0
        for country in chosen:
            rows = query(
                f"""SELECT year, {column}
                    FROM mart_country_year
                    WHERE country = ? AND {column} IS NOT NULL
                    ORDER BY year""",
                [country],
            )
            if rows:
                fig.add_trace(go.Scatter(
                    x=[r[0] for r in rows],
                    y=[r[1] for r in rows],
                    mode="lines",
                    name=country,
                    connectgaps=False,
                ))
                plotted += 1
        if plotted:
            show_figure(fig, f"{label} over time", label)
        else:
            st.info(f"No {label.lower()} data for the selected countries.")
else:
    st.info("Choose one or more countries in the sidebar to display trend comparisons.")

st.subheader(f"Country details — {year}")
rows = query(
    """SELECT emission_rank, country, round(co2_mt, 2),
              round(tonnes_per_person, 2), round(kg_per_gdp_dollar, 3),
              round(share_pct, 2)
       FROM mart_country_year
       WHERE year = ?
       ORDER BY emission_rank, country""",
    [year],
)
if rows:
    columns = ["Rank", "Country", "Mt CO₂", "Tonnes per person", "kg per GDP $", "Share (%)"]
    st.dataframe(
        [dict(zip(columns, row)) for row in rows],
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No country detail rows are available for the selected year.")

st.caption(
    "Interpretation note: the combined total and percentage shares refer only to "
    "countries retained in this dataset, not all global CO₂ emissions. "
    "Missing source, population, or GDP values may affect individual charts and indicators."
)
