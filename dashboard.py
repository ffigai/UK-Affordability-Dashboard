import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import dash
from dash import dcc, html, dash_table
from dash.dependencies import Input, Output
import dash_bootstrap_components as dbc

# Paths
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# City / area name maps
CITY_MAP = {
    "London": "London",
    "Birmingham": "Birmingham",
    "Greater Manchester MC": "Manchester",
    "Greater Manchester Met County": "Manchester",
    "Leeds": "Leeds",
    "Bristol, City of UA": "Bristol",
    "Bristol, City of": "Bristol",
    "Sheffield": "Sheffield",
    "Cardiff": "Cardiff",
    "Cardiff / Caerdydd": "Cardiff",
    "Glasgow City": "Glasgow",
    "Edinburgh, City of": "Edinburgh",
    "City of Edinburgh": "Edinburgh",
    "Northern Ireland": "Northern Ireland",
}

HOUSE_PRICE_MAP = {
    "London": "London",
    "Birmingham": "Birmingham",
    "City of Manchester": "Manchester",
    "Manchester": "Manchester",
    "Leeds": "Leeds",
    "Bristol, City of": "Bristol",
    "City of Bristol": "Bristol",
    "Sheffield": "Sheffield",
    "Cardiff": "Cardiff",
    "Glasgow City": "Glasgow",
    "City of Glasgow": "Glasgow",
    "City of Edinburgh": "Edinburgh",
    "Northern Ireland": "Northern Ireland",
}

CITIES = [
    "London", "Birmingham", "Manchester", "Leeds", "Bristol",
    "Sheffield", "Cardiff", "Glasgow", "Edinburgh", "Northern Ireland",
]

CITY_COORDS = {
    "London": {"lat": 51.51, "lon": -0.13, "Nation": "England"},
    "Birmingham": {"lat": 52.49, "lon": -1.89, "Nation": "England"},
    "Manchester": {"lat": 53.48, "lon": -2.24, "Nation": "England"},
    "Leeds": {"lat": 53.80, "lon": -1.55, "Nation": "England"},
    "Bristol": {"lat": 51.45, "lon": -2.59, "Nation": "England"},
    "Sheffield": {"lat": 53.38, "lon": -1.47, "Nation": "England"},
    "Cardiff": {"lat": 51.48, "lon": -3.18, "Nation": "Wales"},
    "Glasgow": {"lat": 55.86, "lon": -4.25, "Nation": "Scotland"},
    "Edinburgh": {"lat": 55.95, "lon": -3.19, "Nation": "Scotland"},
    "Northern Ireland": {"lat": 54.60, "lon": -6.50, "Nation": "N. Ireland"},
}

NATION_COLORS = {
    "England":    "steelblue",
    "Wales":      "firebrick",
    "Scotland":   "goldenrod",
    "N. Ireland": "darkgreen",
}

EVENT_VLINES = [
    (2008, "Financial Crisis", "dimgray"),
    (2016, "Brexit",           "red"),
    (2020, "COVID-19",         "darkorange"),
]

# Housing data loaders

def load_earnings():
    frames = []
    for year in range(2002, 2026):
        ext = "xlsx" if year >= 2023 else "xls"
        path = os.path.join(DATA_DIR, f"earnings{year}.{ext}")
        if not os.path.exists(path):
            continue
        df = pd.read_excel(path, sheet_name="All", header=4)
        df = df[["Description", "Median"]].copy()
        df["Year"] = year
        df.rename(columns={"Description": "Area", "Median": "Weekly Pay"}, inplace=True)
        df["Area"] = df["Area"].astype(str).str.strip()
        df["City"] = df["Area"].map(CITY_MAP)
        df = df[df["City"].isin(CITIES)].dropna(subset=["Weekly Pay"])
        df["Weekly Pay"] = pd.to_numeric(df["Weekly Pay"], errors="coerce")
        df = df.dropna(subset=["Weekly Pay"])
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_house_prices():
    df = pd.read_csv(os.path.join(DATA_DIR, "house_prices.csv"))
    df["Date"] = pd.to_datetime(df["Date"])
    df["Year"] = df["Date"].dt.year
    df["City"] = df["Region_Name"].map(HOUSE_PRICE_MAP)
    df = df[df["City"].isin(CITIES)].dropna(subset=["Average_Price"])
    df = df[df["Year"] >= 2002]
    df = df.groupby(["City", "Year"])["Average_Price"].mean().reset_index()
    df.rename(columns={"Average_Price": "House Price"}, inplace=True)
    return df


def build_affordability(earnings_df, house_df):
    earnings_df = earnings_df.copy()
    earnings_df["Annual Earnings"] = earnings_df["Weekly Pay"] * 52
    merged = pd.merge(
        house_df,
        earnings_df[["City", "Year", "Annual Earnings"]],
        on=["City", "Year"],
        how="inner",
    )
    merged["Affordability Ratio"] = merged["House Price"] / merged["Annual Earnings"]
    merged["Nation"] = merged["City"].map(lambda c: CITY_COORDS[c]["Nation"])
    merged["lat"]    = merged["City"].map(lambda c: CITY_COORDS[c]["lat"])
    merged["lon"]    = merged["City"].map(lambda c: CITY_COORDS[c]["lon"])
    return merged

# Macro data loaders (World Bank WDI local files)

def load_wdi_uk(filename, value_name):
    df = pd.read_csv(os.path.join(DATA_DIR, filename), skiprows=4, encoding="utf-8")
    uk = df[df["Country Code"] == "GBR"].copy()
    year_cols = [c for c in uk.columns if c.isdigit() and 2002 <= int(c) <= 2025]
    rows = []
    for col in year_cols:
        rows.append({"Year": int(col), value_name: uk[col].values[0]})
    long = pd.DataFrame(rows)
    long[value_name] = pd.to_numeric(long[value_name], errors="coerce")
    return long.dropna(subset=[value_name])


def load_regional_gdp():
    df = pd.read_excel(
        os.path.join(DATA_DIR, "regional_gdp.xlsx"),
        sheet_name="Table 7",
        header=1,
    )
    itl1 = df[df["ITL"] == "ITL1"].copy()
    year_cols = [c for c in itl1.columns if str(c).isdigit()]
    year_cols_sorted = sorted(year_cols)
    latest_year = int(year_cols_sorted[-1])
    result = itl1[["Region name", str(latest_year)]].copy()
    result.columns = ["Region", "GDP per Head (£)"]
    result["GDP per Head (£)"] = pd.to_numeric(result["GDP per Head (£)"], errors="coerce")
    result["Year"] = latest_year
    return result.dropna().sort_values("GDP per Head (£)")

# Load everything once at startup
print("Loading housing data…")
earnings_df = load_earnings()
house_df    = load_house_prices()
afford_df   = build_affordability(earnings_df, house_df)
LATEST_YEAR = int(afford_df["Year"].max())
print(f"  cities: {sorted(afford_df['City'].unique())}, latest year: {LATEST_YEAR}")

print("Loading macro data…")
gdp_df        = load_wdi_uk("gdp_per_capita.csv", "GDP per Capita (USD)")
inflation_df  = load_wdi_uk("inflation_cpi.csv",  "Inflation (CPI %)")
unemployment_df = load_wdi_uk("unemployment.csv", "Unemployment (%)")
regional_gdp_df = load_regional_gdp()
print(f"  GDP: {gdp_df['Year'].min()}–{gdp_df['Year'].max()}")
print(f"  Inflation: {inflation_df['Year'].min()}–{inflation_df['Year'].max()}")
print(f"  Unemployment: {unemployment_df['Year'].min()}–{unemployment_df['Year'].max()}")
print(f"  Regional GDP rows: {len(regional_gdp_df)}")

# Shared helpers

def kpi_card(title, value, subtitle="", colour="navy"):
    return dbc.Card(
        dbc.CardBody([
            html.H6(title, className="text-muted mb-1", style={"fontSize": "0.82rem"}),
            html.H3(value, style={"fontWeight": "bold", "color": colour}),
            html.Small(subtitle, className="text-muted"),
        ]),
        className="text-center shadow-sm h-100",
    )


def add_event_vlines(fig):
    for year, label, colour in EVENT_VLINES:
        fig.add_vline(
            x=year, line_dash="dash", line_color=colour,
            annotation_text=label, annotation_position="top left",
        )
    return fig

# Tab 1 — Overview

def build_overview():
    # KPI values (latest available year for each indicator)
    gdp_latest   = gdp_df.iloc[-1]
    inf_latest   = inflation_df.iloc[-1]
    unemp_latest = unemployment_df.iloc[-1]

    # UK GDP per capita area chart
    fig_gdp = px.area(
        gdp_df,
        x="Year", y="GDP per Capita (USD)",
        title="UK GDP per Capita (Current USD) 2002–Present",
        labels={"GDP per Capita (USD)": "GDP per Capita (USD)"},
        color_discrete_sequence=["steelblue"],
    )
    add_event_vlines(fig_gdp)
    fig_gdp.update_traces(hovertemplate="Year: %{x}<br>GDP per Capita: $%{y:,.0f}<extra></extra>")
    fig_gdp.update_layout(showlegend=False, hovermode="closest")

    # Regional GDP per head horizontal bar
    fig_regional = px.bar(
        regional_gdp_df,
        x="GDP per Head (£)", y="Region", orientation="h",
        title=f"GDP per Head by UK Region (£, {regional_gdp_df['Year'].iloc[0]})",
        labels={"GDP per Head (£)": "GDP per Head (£)", "Region": ""},
        color="GDP per Head (£)",
        color_continuous_scale="RdYlGn_r",
    )
    fig_regional.update_layout(coloraxis_showscale=True)

    # Bubble map
    df_latest = afford_df[afford_df["Year"] == LATEST_YEAR]
    fig_map = px.scatter_geo(
        df_latest,
        lat="lat", lon="lon",
        size="House Price",
        color="Nation",
        color_discrete_map=NATION_COLORS,
        hover_name="City",
        hover_data={
            "House Price": ":,.0f",
            "Affordability Ratio": ":.1f",
            "lat": False, "lon": False,
        },
        scope="europe",
        title=f"UK House Prices and Affordability by City ({LATEST_YEAR})",
    )
    fig_map.update_layout(
        geo=dict(
            center={"lat": 55, "lon": -3},
            projection_scale=8,
            showland=True,   landcolor="lightgrey",
            showocean=True,  oceancolor="lightblue",
            showcoastlines=True,
        ),
        margin={"r": 0, "t": 50, "l": 0, "b": 0},
    )

    return dbc.Container([
        dbc.Row([
            dbc.Col(kpi_card(
                "UK GDP per Capita",
                f"${gdp_latest['GDP per Capita (USD)']:,.0f}",
                f"Current USD, {int(gdp_latest['Year'])} (World Bank)",
            ), md=4),
            dbc.Col(kpi_card(
                "UK CPI Inflation",
                f"{inf_latest['Inflation (CPI %)']:.1f}%",
                f"Annual %, {int(inf_latest['Year'])} (World Bank)",
                colour="firebrick" if inf_latest["Inflation (CPI %)"] > 3 else "navy",
            ), md=4),
            dbc.Col(kpi_card(
                "UK Unemployment Rate",
                f"{unemp_latest['Unemployment (%)']:.1f}%",
                f"% labour force, {int(unemp_latest['Year'])} (World Bank)",
            ), md=4),
        ], className="mb-4 g-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_gdp),      className="shadow-sm p-2"), md=7),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_regional), className="shadow-sm p-2"), md=5),
        ], className="mb-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_map), className="shadow-sm"), md=12),
        ]),
    ], fluid=True)

# Tab 2 — House Prices

def build_prices():
    uk_price      = house_df[house_df["Year"] == LATEST_YEAR]["House Price"].median()
    uk_price_2002 = house_df[house_df["Year"] == 2002]["House Price"].median()
    price_growth  = (uk_price - uk_price_2002) / uk_price_2002 * 100

    fig_line = px.line(
        house_df,
        x="Year", y="House Price", color="City",
        title=f"Average House Price by City, 2002–{LATEST_YEAR}",
        labels={"House Price": "Average House Price (£)"},
    )
    add_event_vlines(fig_line)
    fig_line.update_traces(hovertemplate="Year: %{x}<br>Avg House Price: £%{y:,.0f}<extra></extra>")
    fig_line.update_layout(hovermode="closest")

    ranked = (
        house_df[house_df["Year"] == LATEST_YEAR]
        .merge(
            afford_df[afford_df["Year"] == LATEST_YEAR][["City", "Nation"]].drop_duplicates(),
            on="City", how="left",
        )
        .sort_values("House Price")
    )
    fig_bar = px.bar(
        ranked,
        x="House Price", y="City", orientation="h",
        color="Nation", color_discrete_map=NATION_COLORS,
        title=f"City House Price Ranking ({LATEST_YEAR})",
        labels={"House Price": "Average House Price (£)"},
    )

    return dbc.Container([
        dbc.Row([
            dbc.Col(kpi_card(
                "UK Median House Price",
                f"£{uk_price:,.0f}",
                f"{LATEST_YEAR}",
            ), md=4),
            dbc.Col(kpi_card(
                "House Price in 2002",
                f"£{uk_price_2002:,.0f}",
                "median across tracked cities",
            ), md=4),
            dbc.Col(kpi_card(
                "Nominal Price Growth",
                f"+{price_growth:.0f}%",
                f"2002 → {LATEST_YEAR}",
                colour="firebrick",
            ), md=4),
        ], className="mb-4 g-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_line), className="shadow-sm p-2"), md=8),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_bar),  className="shadow-sm p-2"), md=4),
        ]),
    ], fluid=True)

# Tab 3 — Wages

def build_wages():
    uk_pay      = earnings_df[earnings_df["Year"] == LATEST_YEAR]["Weekly Pay"].median()
    uk_pay_2002 = earnings_df[earnings_df["Year"] == 2002]["Weekly Pay"].median()
    pay_growth  = (uk_pay - uk_pay_2002) / uk_pay_2002 * 100
    annual_pay  = uk_pay * 52

    fig_wages = px.line(
        earnings_df,
        x="Year", y="Weekly Pay", color="City",
        title=f"Median Gross Weekly Pay by City, 2002–{LATEST_YEAR}",
        labels={"Weekly Pay": "Median Weekly Pay (£)"},
    )
    add_event_vlines(fig_wages)
    fig_wages.update_layout(hovermode="closest")

    latest_earn = (
        earnings_df[earnings_df["Year"] == LATEST_YEAR]
        .merge(
            afford_df[afford_df["Year"] == LATEST_YEAR][["City", "Nation"]].drop_duplicates(),
            on="City", how="left",
        )
        .sort_values("Weekly Pay")
    )
    fig_wages_bar = px.bar(
        latest_earn,
        x="Weekly Pay", y="City", orientation="h",
        color="Nation", color_discrete_map=NATION_COLORS,
        title=f"Median Weekly Pay by City ({LATEST_YEAR})",
        labels={"Weekly Pay": "Median Weekly Pay (£)"},
    )

    return dbc.Container([
        dbc.Row([
            dbc.Col(kpi_card(
                "UK Median Annual Earnings",
                f"£{annual_pay:,.0f}",
                f"{LATEST_YEAR}",
            ), md=4),
            dbc.Col(kpi_card(
                "Weekly Pay in 2002",
                f"£{uk_pay_2002:.0f}/week",
                "median across tracked cities",
            ), md=4),
            dbc.Col(kpi_card(
                "Nominal Wage Growth",
                f"+{pay_growth:.0f}%",
                f"2002 → {LATEST_YEAR}",
                colour="goldenrod",
            ), md=4),
        ], className="mb-4 g-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_wages),     className="shadow-sm p-2"), md=8),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_wages_bar), className="shadow-sm p-2"), md=4),
        ]),
    ], fluid=True)

# Tab 4 — Affordability

def build_affordability_tab():
    uk_ratio      = afford_df[afford_df["Year"] == LATEST_YEAR]["Affordability Ratio"].median()
    uk_ratio_2002 = afford_df[afford_df["Year"] == 2002]["Affordability Ratio"].median()
    ratio_change  = uk_ratio - uk_ratio_2002
    worst         = (
        afford_df[afford_df["Year"] == LATEST_YEAR]
        .sort_values("Affordability Ratio", ascending=False)
        .iloc[0]
    )

    # Ratio line chart
    fig_ratio = px.line(
        afford_df, x="Year", y="Affordability Ratio", color="City",
        title=f"House Price to Annual Earnings Ratio by City, 2002–{LATEST_YEAR}",
        labels={"Affordability Ratio": "Ratio (×)"},
    )
    add_event_vlines(fig_ratio)
    fig_ratio.add_hline(
        y=4, line_dash="dot", line_color="green",
        annotation_text="Affordable threshold (×4)",
    )
    fig_ratio.update_traces(hovertemplate="Year: %{x}<br>Ratio: %{y:.1f}×<extra></extra>")
    fig_ratio.update_layout(hovermode="closest")

    # Heatmap: city × year
    pivot = afford_df.pivot(index="City", columns="Year", values="Affordability Ratio")
    fig_heat = go.Figure(go.Heatmap(
        z=pivot.values,
        x=pivot.columns.tolist(),
        y=pivot.index.tolist(),
        colorscale="RdYlGn_r",
        colorbar=dict(title="Ratio"),
        hovertemplate="City: %{y}<br>Year: %{x}<br>Ratio: %{z:.1f}<extra></extra>",
    ))
    fig_heat.update_layout(title="Affordability Ratio Heatmap (City × Year)")

    # Box plot: distribution of ratios across cities per year
    fig_box = px.box(
        afford_df,
        x="Year", y="Affordability Ratio",
        title="Distribution of Affordability Ratios Across Cities by Year",
        labels={"Affordability Ratio": "Ratio (×)", "Year": "Year"},
        color_discrete_sequence=["steelblue"],
    )
    add_event_vlines(fig_box)
    fig_box.add_hline(
        y=4, line_dash="dot", line_color="green",
        annotation_text="Affordable threshold (×4)",
    )

    # Scatter: earnings vs house price
    df_latest = afford_df[afford_df["Year"] == LATEST_YEAR].copy()
    fig_scatter = px.scatter(
        df_latest,
        x="Annual Earnings", y="House Price",
        color="Nation", color_discrete_map=NATION_COLORS,
        size="Affordability Ratio",
        hover_name="City",
        text="City",
        custom_data=["Affordability Ratio"],
        title=f"Annual Earnings vs House Price ({LATEST_YEAR})",
        labels={
            "Annual Earnings": "Median Annual Earnings (£)",
            "House Price": "Average House Price (£)",
        },
    )
    fig_scatter.update_traces(
        textposition="top center",
        hovertemplate="<b>%{hovertext}</b><br>Annual Earnings: £%{x:,.0f}<br>House Price: £%{y:,.0f}<br>Ratio: %{customdata[0]:.2f}×<extra></extra>",
    )

    # Treemap
    fig_tree = px.treemap(
        df_latest,
        path=["Nation", "City"],
        values="House Price",
        color="Affordability Ratio",
        color_continuous_scale="RdYlGn_r",
        title=f"House Prices by City — Size=Price, Colour=Ratio ({LATEST_YEAR})",
    )
    fig_tree.update_traces(hovertemplate="<b>%{label}</b><br>House Price: £%{value:,.0f}<br>Affordability Ratio: %{color:.1f}×<extra></extra>")

    # Sunburst
    fig_sun = px.sunburst(
        df_latest,
        path=["Nation", "City"],
        values="House Price",
        color="Affordability Ratio",
        color_continuous_scale="RdYlGn_r",
        title=f"Nation → City Breakdown of House Prices ({LATEST_YEAR})",
    )
    fig_sun.update_traces(hovertemplate="<b>%{label}</b><br>House Price: £%{value:,.0f}<br>Affordability Ratio: %{color:.1f}×<extra></extra>")

    # Data table
    table_df = (
        df_latest[["City", "Nation", "House Price", "Annual Earnings", "Affordability Ratio"]]
        .sort_values("Affordability Ratio", ascending=False)
        .round(2)
    )
    data_table = dash_table.DataTable(
        data=table_df.to_dict("records"), 
        columns=[{"name": c, "id": c} for c in table_df.columns],
        sort_action="native",
        page_size=10,
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": "navy", "color": "white", "fontWeight": "bold"},
        style_data_conditional=[  
            {"if": {"filter_query": "{Affordability Ratio} > 8"},
             "backgroundColor": "#ffcccc"},
            {"if": {"filter_query": "{Affordability Ratio} < 6"},
             "backgroundColor": "#ccffcc"},
        ],
    )

    return dbc.Container([
        dbc.Row([
            dbc.Col(kpi_card(
                "UK Affordability Ratio",
                f"{uk_ratio:.1f}×",
                f"median across cities, {LATEST_YEAR}",
                colour="firebrick",
            ), md=3),
            dbc.Col(kpi_card(
                "Ratio in 2002",
                f"{uk_ratio_2002:.1f}×",
                "baseline",
            ), md=3),
            dbc.Col(kpi_card(
                "Change Since 2002",
                f"+{ratio_change:.1f}×",
                "worsening affordability",
                colour="darkred",
            ), md=3),
            dbc.Col(kpi_card(
                "Least Affordable City",
                worst["City"],
                f"{worst['Affordability Ratio']:.1f}× in {LATEST_YEAR}",
                colour="darkred",
            ), md=3),
        ], className="mb-4 g-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_ratio), className="shadow-sm p-2"), md=7),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_heat),  className="shadow-sm p-2"), md=5),
        ], className="mb-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_box), className="shadow-sm p-2"), md=12),
        ], className="mb-3"),
        dbc.Row([
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_scatter), className="shadow-sm p-2"), md=4),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_tree),    className="shadow-sm p-2"), md=4),
            dbc.Col(dbc.Card(dcc.Graph(figure=fig_sun),     className="shadow-sm p-2"), md=4),
        ], className="mb-3"),
        dbc.Row([
            dbc.Col(dbc.Card(
                dbc.CardBody([
                    html.H6(f"City Affordability Summary ({LATEST_YEAR})", className="mb-2"),
                    data_table,
                ]),
                className="shadow-sm",
            ), md=12),
        ]),
    ], fluid=True)

# App
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
app.title = "UK Affordability Dashboard"

app.layout = html.Div([
    html.Div(
        html.H1(
            "UK Affordability Dashboard",
            style={"color": "white", "margin": 0, "padding": "15px", "fontSize": "1.4rem"},
        ),
        style={"backgroundColor": "navy"},
    ),
    dcc.Tabs(
        id="tabs", value="overview",
        children=[
            dcc.Tab(label="Overview",      value="overview"),
            dcc.Tab(label="House Prices",  value="prices"),
            dcc.Tab(label="Wages",         value="wages"),
            dcc.Tab(label="Affordability", value="affordability"),
        ],
    ),
    html.Div(id="page-content", style={"padding": "20px", "backgroundColor": "#f4f6f9"}),
], style={"fontFamily": "Arial, sans-serif"})


@app.callback(Output("page-content", "children"), Input("tabs", "value"))
def render_page(tab):
    if tab == "overview":
        return build_overview()
    if tab == "prices":
        return build_prices()
    if tab == "wages":
        return build_wages()
    if tab == "affordability":
        return build_affordability_tab()
    return html.Div("Unknown tab")


if __name__ == "__main__":
    app.run(debug=True)
