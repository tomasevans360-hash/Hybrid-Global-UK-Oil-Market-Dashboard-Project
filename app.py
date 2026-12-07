import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from data_fetcher import (
    get_daily_prices,
    get_hourly_prices,
    get_weekly_wti_prices,
    get_inventory_data_10y,
    get_cushing_inventory_data_10y,
    get_production_data,
    get_curve_structure_data
)
from analytics import (
    calculate_metrics,
    calculate_spread_analytics,
    calculate_build_draw_metrics,
    prepare_5y_seasonal_data,
    calculate_curve_metrics,
    calculate_dislocation_index
)

# 1. Page setup with sidebar open
st.set_page_config(
    page_title="Global-UK Oil Market Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS for 18px sidebar font and dark top banners
st.markdown(
    """
    <style>
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        font-size: 18px !important;
        font-weight: 500 !important;
    }
    [data-testid="stSidebar"] h3 {
        font-size: 22px !important;
    }
    .kpi-banner {
        background-color: #000000;
        border: 1px solid #333333;
        border-radius: 6px;
        padding: 14px 18px;
        margin-bottom: 16px;
        color: #ff1a1a;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# 2. Left Navigation Menu
st.sidebar.markdown("### Navigation")
page = st.sidebar.radio(
    "Select Page:",
    [
        "Overview",
        "Brent-WTI Spread",
        "Brent",
        "WTI",
        "US Crude Stocks",
        "Cushing & Seasonal Stocks",
        "Curve Structure (M1-M3)",
        "US Crude Production"
    ],
    label_visibility="collapsed"
)

# 3. Cached Data Loader
@st.cache_data(ttl=3600)
def load_dashboard_data():
    daily_df = calculate_metrics(get_daily_prices())
    hourly_df = calculate_metrics(get_hourly_prices())
    
    weekly_wti_df = get_weekly_wti_prices()
    inventory_df = get_inventory_data_10y()
    cushing_df = get_cushing_inventory_data_10y()
    production_df = get_production_data()
    
    stocks_merged_df = calculate_dislocation_index(inventory_df, weekly_wti_df)
    curve_df, curve_info = calculate_curve_metrics(get_curve_structure_data())
    
    return {
        "daily": daily_df,
        "hourly": hourly_df,
        "inventory": inventory_df,
        "cushing": cushing_df,
        "stocks_merged": stocks_merged_df,
        "production": production_df,
        "curve": curve_df,
        "curve_info": curve_info
    }

data = load_dashboard_data()
daily_table = data["daily"]
hourly_table = data["hourly"]
inventory_raw_table = data["inventory"]
cushing_table = data["cushing"]
stocks_merged_table = data["stocks_merged"]
production_table = data["production"]
curve_table = data["curve"]
curve_status = data["curve_info"]

# Plotly Modebar config
PLOTLY_CONFIG = {
    "displayModeBar": True,
    "displaylogo": False
}

# Common chart styling function
def style_chart(fig, y_axis_title, is_currency=True, is_hourly=False):
    if is_hourly:
        date_fmt = "%d/%m/%y %H:%M:%S"
    else:
        date_fmt = "%d/%m/%y"
        
    if is_currency:
        hover_tmpl = f"%{{x|{date_fmt}}}<br>$%{{y:,.2f}}<extra></extra>"
    else:
        hover_tmpl = f"%{{x|{date_fmt}}}<br>%{{y:,.0f}}<extra></extra>"

    fig.update_traces(hovertemplate=hover_tmpl)
    fig.update_layout(
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font_color="#ff1a1a",
        legend_title_text="",
        hoverlabel=dict(
            bgcolor="#111111",
            font_color="#ffffff",
            bordercolor="#444444"
        ),
        xaxis=dict(showgrid=True, gridcolor="#333333", title="Date"),
        yaxis=dict(showgrid=True, gridcolor="#333333", title=y_axis_title)
    )
    return fig

# Beginner-friendly function to condense tables into period Average and Closing columns
def build_summary_table(df, column_names, freq_rule, is_hourly=False):
    temp = df.copy()
    if "Date" in temp.columns:
        temp["Date"] = pd.to_datetime(temp["Date"])
        temp = temp.set_index("Date")
    else:
        temp.index = pd.to_datetime(temp.index)

    temp = temp.sort_index()
    grouped = temp.resample(freq_rule)
    
    currency_columns = [
        "Brent", "WTI", "Brent-WTI Spread",
        "WTI_Weekly", "WTI_M1", "WTI_M3", "WTI M1-M3 Spread"
    ]
    
    rows = []
    for period_end, group in grouped:
        if group.empty:
            continue
            
        actual_close_date = group.index[-1]
        if is_hourly:
            date_text = actual_close_date.strftime("%d/%m/%y %H:%M:%S")
        else:
            date_text = actual_close_date.strftime("%d/%m/%y")
            
        row_dict = {"Period Ending": date_text}
        
        for col in column_names:
            avg_val = group[col].mean()
            close_val = group[col].iloc[-1]
            
            if col in currency_columns:
                row_dict[f"{col} (Period Avg)"] = f"${avg_val:,.2f}"
                row_dict[f"{col} (Period Close)"] = f"${close_val:,.2f}"
            elif col == "D_t":
                row_dict[f"{col} (Period Avg)"] = f"{avg_val:,.2f}"
                row_dict[f"{col} (Period Close)"] = f"{close_val:,.2f}"
            else:
                row_dict[f"{col} (Period Avg)"] = f"{avg_val:,.0f}"
                row_dict[f"{col} (Period Close)"] = f"{close_val:,.0f}"
                
        rows.append(row_dict)
        
    summary_df = pd.DataFrame(rows)
    # Reverse order so newest dates are at the top
    summary_df = summary_df.iloc[::-1].reset_index(drop=True)
    return summary_df

# Helper to build 5-year seasonal band charts (Week 1 to Week 52)
def build_seasonal_chart(seasonal_df, current_year, line_color, series_label):
    fig = go.Figure()

    # Top of 5-year range
    fig.add_trace(
        go.Scatter(
            x=seasonal_df["Week"],
            y=seasonal_df["Max_5Y"],
            mode="lines",
            line=dict(width=0),
            showlegend=False,
            hoverinfo="skip"
        )
    )

    # Bottom of 5-year range shaded up to Max_5Y
    fig.add_trace(
        go.Scatter(
            x=seasonal_df["Week"],
            y=seasonal_df["Min_5Y"],
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(150, 150, 150, 0.25)",
            name="5-Year Min/Max Range",
            hovertemplate="Week %{x}<br>5Y Min: %{y:,.0f}k bbl<extra></extra>"
        )
    )

    # 5-Year Average dashed white line
    fig.add_trace(
        go.Scatter(
            x=seasonal_df["Week"],
            y=seasonal_df["Avg_5Y"],
            mode="lines",
            name="5-Year Average",
            line=dict(color="#ffffff", width=2, dash="dash"),
            hovertemplate="Week %{x}<br>5Y Avg: %{y:,.0f}k bbl<extra></extra>"
        )
    )

    # Current year solid line
    fig.add_trace(
        go.Scatter(
            x=seasonal_df["Week"],
            y=seasonal_df["Current_Year"],
            mode="lines+markers",
            name=f"{current_year} {series_label}",
            line=dict(color=line_color, width=2.5),
            marker=dict(size=5, color=line_color),
            hovertemplate=f"Week %{{x}}<br>{current_year}: %{{y:,.0f}}k bbl<extra></extra>"
        )
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font_color="#ff1a1a",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="#111111", font_color="#ffffff", bordercolor="#444444"),
        xaxis=dict(
            showgrid=True,
            gridcolor="#333333",
            title="Week of Year (1 to 52)",
            range=[1, 52]
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#333333",
            title="Inventory (Thousand Barrels)"
        )
    )
    return fig

# Helper to show top Build vs. Draw banner
def show_build_draw_banner(metrics, title_name):
    if metrics["latest_type"] == "BUILD":
        color = "#ffaa00"
    else:
        color = "#00ff00"
        
    st.markdown(
        f"""
        <div class="kpi-banner">
            <strong>{title_name} — Weekly Build vs. Draw Surprise Banner</strong><br>
            Latest Weekly Change: <span style="color:{color}; font-weight:bold;">
            {metrics['latest_change']:,.0f}k bbl ({metrics['latest_type']})</span>
            | 4-Week Rolling Avg Change: <strong>{metrics['rolling_4w']:,.0f}k bbl ({metrics['avg_type']})</strong>
            | Surprise vs. 4-Week Avg: <strong>{metrics['surprise_delta']:,.0f}k bbl</strong>
        </div>
        """,
        unsafe_allow_html=True
    )

# =========================================================
# PAGE 1: OVERVIEW
# =========================================================
if page == "Overview":
    st.markdown("<h1><u>Global–UK Oil Market Dashboard</u></h1>", unsafe_allow_html=True)
    st.markdown("*Disclaimer: This dashboard is a personal educational project. Market data may contain errors or delays and is not intended as financial advice.*")
    
    st.markdown("### <u>5-Year Price Movement: Brent vs. WTI</u>", unsafe_allow_html=True)
    fig = px.line(
        daily_table,
        y=["Brent", "WTI"],
        template="plotly_dark",
        color_discrete_sequence=["#00ff00", "#ffaa00"]
    )
    fig = style_chart(fig, "Price ($ USD / Barrel)", is_currency=True)
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>Recent News Articles</u>", unsafe_allow_html=True)
    st.write("Section reserved for future market news articles.")

# =========================================================
# PAGE 2: BRENT-WTI SPREAD
# =========================================================
elif page == "Brent-WTI Spread":
    st.markdown("<h1><u>Brent–WTI Price Spread</u></h1>", unsafe_allow_html=True)
    
    spread_stats = calculate_spread_analytics(daily_table)
    if spread_stats["arb_open"]:
        arb_color = "#00ff00"
    else:
        arb_color = "#ffaa00"
        
    st.markdown(
        f"""
        <div class="kpi-banner">
            <strong>1-Year Brent–WTI Spread Analytics & Export Arbitrage Monitor</strong><br>
            Current Spread: <strong>${spread_stats['current_spread']}/bbl</strong>
            | 1-Year Z-Score: <strong>{spread_stats['z_score']}</strong>
            | 1-Year Percentile: <strong>{spread_stats['percentile']:.0f}th Percentile</strong>
            | US Export Arb Window: <span style="color:{arb_color}; font-weight:bold;">{spread_stats['status_text']}</span>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown("### <u>5-Year Spread Trend ($ USD / Barrel)</u>", unsafe_allow_html=True)
    fig = px.line(
        daily_table,
        y="Brent-WTI Spread",
        template="plotly_dark",
        color_discrete_sequence=["#00aaff"]
    )
    fig = style_chart(fig, "Spread ($ USD / Barrel)", is_currency=True)
    
    # White Dotted Export Arbitrage Threshold Line at $4.00/bbl
    fig.add_hline(
        y=4.00,
        line_dash="dot",
        line_color="#ffffff",
        line_width=1.8,
        annotation_text="Export Arb Threshold ($4.00)",
        annotation_position="top right",
        annotation_font_color="#ffffff"
    )
    
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)
    
    st.markdown("### <u>6-Month Interval Spread Summary Table (5 Years)</u>", unsafe_allow_html=True)
    spread_summary = build_summary_table(
        daily_table,
        ["Brent", "WTI", "Brent-WTI Spread"],
        freq_rule="6ME"
    )
    st.dataframe(spread_summary, hide_index=True, use_container_width=True)
    st.caption("*Data reflects 6-month period averages and closing settlement prices at 14:30 EST / 19:30 GMT (Eastern Time).*")

# =========================================================
# PAGE 3: BRENT PAGE
# =========================================================
elif page == "Brent":
    st.markdown("<h1><u>Brent Crude Oil Analysis</u></h1>", unsafe_allow_html=True)
    
    st.markdown("### <u>Daily Price (Last 5 Years)</u>", unsafe_allow_html=True)
    fig1 = px.line(
        daily_table,
        y="Brent",
        template="plotly_dark",
        color_discrete_sequence=["#00ff00"]
    )
    fig1 = style_chart(fig1, "Price ($ USD / Barrel)", is_currency=True)
    st.plotly_chart(fig1, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>6-Month Interval Brent Summary Table (5 Years)</u>", unsafe_allow_html=True)
    brent_daily_summary = build_summary_table(daily_table, ["Brent"], freq_rule="6ME")
    st.dataframe(brent_daily_summary, hide_index=True, use_container_width=True)
    st.caption("*Daily table reflects 6-month period averages and closing settlement prices at 14:30 EST / 19:30 GMT (Eastern Time).*")

    st.markdown("### <u>Hourly Price (Last 30 Days)</u>", unsafe_allow_html=True)
    fig2 = px.line(
        hourly_table,
        y="Brent",
        template="plotly_dark",
        color_discrete_sequence=["#00ff00"]
    )
    fig2 = style_chart(fig2, "Price ($ USD / Barrel)", is_currency=True, is_hourly=True)
    st.plotly_chart(fig2, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>2-Day Interval Brent Summary Table (30 Days)</u>", unsafe_allow_html=True)
    brent_hourly_summary = build_summary_table(hourly_table, ["Brent"], freq_rule="2D", is_hourly=True)
    st.dataframe(brent_hourly_summary, hide_index=True, use_container_width=True)
    st.caption("*Hourly table reflects 2-day period averages and final hourly bar timestamps in Eastern Time (EST/EDT).*")

# =========================================================
# PAGE 4: WTI PAGE
# =========================================================
elif page == "WTI":
    st.markdown("<h1><u>WTI Crude Oil Analysis</u></h1>", unsafe_allow_html=True)
    
    st.markdown("### <u>Daily Price (Last 5 Years)</u>", unsafe_allow_html=True)
    fig1 = px.line(
        daily_table,
        y="WTI",
        template="plotly_dark",
        color_discrete_sequence=["#ffaa00"]
    )
    fig1 = style_chart(fig1, "Price ($ USD / Barrel)", is_currency=True)
    st.plotly_chart(fig1, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>6-Month Interval WTI Summary Table (5 Years)</u>", unsafe_allow_html=True)
    wti_daily_summary = build_summary_table(daily_table, ["WTI"], freq_rule="6ME")
    st.dataframe(wti_daily_summary, hide_index=True, use_container_width=True)
    st.caption("*Daily table reflects 6-month period averages and closing settlement prices at 14:30 EST / 19:30 GMT (Eastern Time).*")

    st.markdown("### <u>Hourly Price (Last 30 Days)</u>", unsafe_allow_html=True)
    fig2 = px.line(
        hourly_table,
        y="WTI",
        template="plotly_dark",
        color_discrete_sequence=["#ffaa00"]
    )
    fig2 = style_chart(fig2, "Price ($ USD / Barrel)", is_currency=True, is_hourly=True)
    st.plotly_chart(fig2, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>2-Day Interval WTI Summary Table (30 Days)</u>", unsafe_allow_html=True)
    wti_hourly_summary = build_summary_table(hourly_table, ["WTI"], freq_rule="2D", is_hourly=True)
    st.dataframe(wti_hourly_summary, hide_index=True, use_container_width=True)
    st.caption("*Hourly table reflects 2-day period averages and final hourly bar timestamps in Eastern Time (EST/EDT).*")

# =========================================================
# PAGE 5: US CRUDE STOCKS
# =========================================================
elif page == "US Crude Stocks":
    st.markdown("<h1><u>Weekly U.S. Commercial Crude Oil Inventories</u></h1>", unsafe_allow_html=True)
    
    us_build_draw = calculate_build_draw_metrics(inventory_raw_table, "Inventory")
    show_build_draw_banner(us_build_draw, "Total U.S. Commercial Crude Stocks")

    st.markdown("### <u>10-Year Inventory Levels vs. WTI Weekly Close Price</u>", unsafe_allow_html=True)
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    fig.add_trace(
        go.Scatter(
            x=stocks_merged_table["Date"],
            y=stocks_merged_table["Inventory"],
            name="US Crude Inventory (Thousand Barrels)",
            mode="lines",
            line=dict(color="#00aaff", width=2),
            hovertemplate="%{x|%d/%m/%y}<br>%{y:,.0f}k bbl<extra></extra>"
        ),
        secondary_y=False
    )
    
    fig.add_trace(
        go.Scatter(
            x=stocks_merged_table["Date"],
            y=stocks_merged_table["WTI_Weekly"],
            name="WTI Friday Close ($ USD)",
            mode="lines",
            line=dict(color="#ffaa00", width=2),
            hovertemplate="%{x|%d/%m/%y}<br>$%{y:,.2f}<extra></extra>"
        ),
        secondary_y=True
    )
    
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font_color="#ff1a1a",
        hoverlabel=dict(bgcolor="#111111", font_color="#ffffff", bordercolor="#444444"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=True, gridcolor="#333333", title="Date")
    )
    
    fig.update_yaxes(
        title_text="Inventory (Thousand Barrels)",
        showgrid=True,
        gridcolor="#333333",
        title_font=dict(color="#00aaff"),
        tickfont=dict(color="#00aaff"),
        secondary_y=False
    )
    fig.update_yaxes(
        title_text="WTI Friday Close ($ USD / Barrel)",
        showgrid=False,
        title_font=dict(color="#ffaa00"),
        tickfont=dict(color="#ffaa00"),
        secondary_y=True
    )
    
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>10-Year Fundamental Dislocation Index (D_t)</u>", unsafe_allow_html=True)
    
    y_min = min(-3.0, stocks_merged_table["D_t"].min() - 0.5)
    y_max = max(3.0, stocks_merged_table["D_t"].max() + 0.5)

    fig_dt = go.Figure()

    fig_dt.add_hrect(
        y0=2.0,
        y1=y_max,
        fillcolor="rgba(255, 50, 50, 0.15)",
        line_width=0,
        annotation_text="Overvalued / Short Signal Zone (> +2.0)",
        annotation_position="top left",
        annotation_font_color="#ff6666"
    )

    fig_dt.add_hrect(
        y0=y_min,
        y1=-2.0,
        fillcolor="rgba(0, 255, 100, 0.15)",
        line_width=0,
        annotation_text="Undervalued / Long Signal Zone (< -2.0)",
        annotation_position="bottom left",
        annotation_font_color="#66ff99"
    )

    fig_dt.add_hline(y=0.0, line_dash="solid", line_color="#ffffff", line_width=1.5)
    fig_dt.add_hline(y=2.0, line_dash="dot", line_color="#ff1a1a", line_width=1.5)
    fig_dt.add_hline(y=-2.0, line_dash="dot", line_color="#ff1a1a", line_width=1.5)

    fig_dt.add_trace(
        go.Scatter(
            x=stocks_merged_table["Date"],
            y=stocks_merged_table["D_t"],
            name="Dislocation Index (D_t)",
            mode="lines",
            line=dict(color="#bf5af2", width=2.2),
            hovertemplate="%{x|%d/%m/%y}<br>D_t: %{y:.2f}<extra></extra>"
        )
    )

    fig_dt.update_layout(
        template="plotly_dark",
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
        font_color="#ff1a1a",
        showlegend=False,
        hoverlabel=dict(bgcolor="#111111", font_color="#ffffff", bordercolor="#444444"),
        xaxis=dict(showgrid=True, gridcolor="#333333", title="Date"),
        yaxis=dict(
            showgrid=True,
            gridcolor="#333333",
            title="Dislocation Index (D_t)",
            range=[y_min, y_max]
        )
    )

    st.plotly_chart(fig_dt, use_container_width=True, config=PLOTLY_CONFIG)
    
    st.markdown("### <u>Annual Interval U.S. Crude Stocks & Dislocation Summary Table (10 Years)</u>", unsafe_allow_html=True)
    stocks_summary = build_summary_table(
        stocks_merged_table,
        ["Inventory", "WTI_Weekly", "D_t"],
        freq_rule="YE"
    )
    st.dataframe(stocks_summary, hide_index=True, use_container_width=True)
    st.caption("*Data reflects annual period averages and year-end weekly readings: EIA inventory as of Friday 07:00 EST (released Wednesdays at 10:30 EST) and WTI Friday settlement at 14:30 EST.*")

# =========================================================
# PAGE 6: CUSHING & SEASONAL STOCKS
# =========================================================
elif page == "Cushing & Seasonal Stocks":
    st.markdown("<h1><u>5-Year Seasonal Crude Stocks & Cushing, OK Hub</u></h1>", unsafe_allow_html=True)

    cushing_build_draw = calculate_build_draw_metrics(cushing_table, "Cushing_Inventory")
    show_build_draw_banner(cushing_build_draw, "Cushing, OK (WTI Delivery Hub)")

    st.markdown("### <u>Total U.S. Commercial Crude Stocks vs. 5-Year Seasonal Range</u>", unsafe_allow_html=True)
    us_seasonal_df, us_curr_year = prepare_5y_seasonal_data(inventory_raw_table, "Inventory")
    fig_us_seasonal = build_seasonal_chart(
        us_seasonal_df,
        us_curr_year,
        line_color="#00aaff",
        series_label="US Commercial Stocks"
    )
    st.plotly_chart(fig_us_seasonal, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>Cushing, OK WTI Hub Stocks vs. 5-Year Seasonal Range</u>", unsafe_allow_html=True)
    cushing_seasonal_df, cushing_curr_year = prepare_5y_seasonal_data(cushing_table, "Cushing_Inventory")
    fig_cushing_seasonal = build_seasonal_chart(
        cushing_seasonal_df,
        cushing_curr_year,
        line_color="#ffd60a",
        series_label="Cushing Hub Stocks"
    )
    st.plotly_chart(fig_cushing_seasonal, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>Annual Interval U.S. & Cushing Hub Inventory Summary Table (10 Years)</u>", unsafe_allow_html=True)
    combined_inv = pd.merge(inventory_raw_table, cushing_table, on="Date", how="inner")
    seasonal_summary = build_summary_table(
        combined_inv,
        ["Inventory", "Cushing_Inventory"],
        freq_rule="YE"
    )
    st.dataframe(seasonal_summary, hide_index=True, use_container_width=True)
    st.caption("*Data reflects 10-year annual period averages and year-end weekly EIA inventory readings for Total U.S. Commercial Stocks and Cushing, Oklahoma.*")

# =========================================================
# PAGE 7: CURVE STRUCTURE (M1-M3 PROMPT SPREADS)
# =========================================================
elif page == "Curve Structure (M1-M3)":
    st.markdown("<h1><u>Forward Curve Structure: WTI M1–M3 Prompt Spread</u></h1>", unsafe_allow_html=True)

    if curve_status["wti_is_backwardated"]:
        wti_badge_color = "#00ff00"
    else:
        wti_badge_color = "#ffaa00"
        
    st.markdown(
        f"""
        <div class="kpi-banner">
            <strong>Official EIA NYMEX WTI Prompt Curve Regime Monitor (Contract 1 minus Contract 3)</strong><br>
            WTI Month 1 (M1): <strong>${curve_status['latest_m1']}/bbl</strong>
            | WTI Month 3 (M3): <strong>${curve_status['latest_m3']}/bbl</strong>
            | WTI M1–M3 Spread: <strong>${curve_status['wti_spread']}/bbl</strong>
            | Market Regime: <span style="color:{wti_badge_color}; font-weight:bold;">{curve_status['wti_regime']}</span>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown("### <u>5-Year Daily WTI M1–M3 Prompt Spread ($ USD / Barrel)</u>", unsafe_allow_html=True)
    fig_curve = px.line(
        curve_table,
        x="Date",
        y="WTI M1-M3 Spread",
        template="plotly_dark",
        color_discrete_sequence=["#ffaa00"]
    )
    fig_curve = style_chart(fig_curve, "WTI M1–M3 Spread ($ USD / Barrel)", is_currency=True)

    fig_curve.add_hline(
        y=0.0,
        line_dash="solid",
        line_color="#ffffff",
        line_width=1.5,
        annotation_text="Backwardation (> $0.00) / Contango (< $0.00)",
        annotation_position="top left",
        annotation_font_color="#ffffff"
    )
    st.plotly_chart(fig_curve, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>6-Month Interval WTI Curve Structure Summary Table (5 Years)</u>", unsafe_allow_html=True)
    curve_summary = build_summary_table(
        curve_table,
        ["WTI_M1", "WTI_M3", "WTI M1-M3 Spread"],
        freq_rule="6ME"
    )
    st.dataframe(curve_summary, hide_index=True, use_container_width=True)
    st.caption("*Official daily NYMEX WTI Contract 1 (RCLC1) and Contract 3 (RCLC3) settlement prices from the U.S. EIA. Positive M1–M3 spreads indicate Backwardation; negative spreads indicate Contango.*")

# =========================================================
# PAGE 8: US CRUDE PRODUCTION
# =========================================================
elif page == "US Crude Production":
    st.markdown("<h1><u>U.S. Weekly Crude Oil Field Production</u></h1>", unsafe_allow_html=True)
    
    st.markdown("### <u>Weekly Production (Last 10 Years)</u>", unsafe_allow_html=True)
    fig1 = px.line(
        production_table,
        x="Date",
        y="Production (Thousand Barrels/Day)",
        template="plotly_dark",
        color_discrete_sequence=["#ffaa00"]
    )
    fig1 = style_chart(fig1, "Production (Thousand Barrels / Day)", is_currency=False)
    st.plotly_chart(fig1, use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("### <u>Annual Interval U.S. Production Summary Table (10 Years)</u>", unsafe_allow_html=True)
    prod_summary = build_summary_table(
        production_table,
        ["Production (Thousand Barrels/Day)"],
        freq_rule="YE"
    )
    st.dataframe(prod_summary, hide_index=True, use_container_width=True)
    st.caption("*Data reflects annual period averages and year-end weekly U.S. field production estimates as of Friday 07:00 EST (released Wednesdays at 10:30 EST by the U.S. EIA).*")