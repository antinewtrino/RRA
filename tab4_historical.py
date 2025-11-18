#!/usr/bin/env python
# coding: utf-8

from dash import html, dcc, Input, Output, callback
import plotly.graph_objects as go
import pandas as pd

# ===============================================================
# SHARED DATA REFERENCE (linked from app.py)
# ===============================================================
shared_df = None

# ===============================================================
# CONFIG
# ===============================================================
RESULT_COLUMNS = {
    "Results": "RESULTS",
    "In progress results": "In progress results",
    "Short term results": "Short term results",
    "Mid term results": "Mid term results",
    "Long term results": "Long term results",
}

COLOR_MAP = {
    "Green": "#10b981",
    "Yellow": "#fbbf24",
    "Red": "#ef4444",
    "LightRed": "#fca5a5",
    "DarkGray": "#6b7280",
    "LightGrey": "#d1d5db",
    "Missing Input": "#e5e7eb",
    None: "#e5e7eb",
    "": "#e5e7eb",
}

# ===============================================================
# LAYOUT
# ===============================================================
def layout(df):
    df = df.copy()
    return html.Div([
        # ---------------- HEADER ----------------
        html.Div([
            html.H3(
                "Historical Results Heatmap",
                style={
                    "textAlign": "center",
                    "marginBottom": "8px",
                    "fontWeight": "800",
                    "fontSize": "clamp(22px, 4vw, 32px)",
                    "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                    "WebkitBackgroundClip": "text",
                    "WebkitTextFillColor": "transparent",
                    "backgroundClip": "text",
                    "fontFamily": "'Inter', sans-serif",
                    "letterSpacing": "-0.5px",
                },
            ),
            html.Div(
                "Visualize quarterly progress trends for each indicator across departments and result categories.",
                style={
                    "textAlign": "center",
                    "color": "#64748b",
                    "fontSize": "15px",
                    "marginBottom": "25px",
                    "fontWeight": "500",
                    "fontFamily": "'Inter', sans-serif",
                },
            ),
        ], style={
            "background": "rgba(248, 250, 252, 0.7)",
            "backdropFilter": "blur(12px)",
            "padding": "30px 20px",
            "borderRadius": "16px",
            "marginBottom": "24px",
            "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
        }),

        # ---------------- FILTERS ----------------
        html.Div([
            html.Div([
                html.Label("Department", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t4-dept",
                    options=[{"label": d, "value": d} for d in sorted(df["Department"].dropna().unique())],
                    multi=True,
                    placeholder="Select department(s)...",
                    style={"borderRadius": "10px"}
                ),
            ], style={"flex": "1", "minWidth": "220px"}),

            html.Div([
                html.Label("Year", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t4-year",
                    options=[{"label": y, "value": y} for y in sorted(df["Year"].dropna().unique())],
                    multi=True,
                    placeholder="Select year(s)...",
                    style={"borderRadius": "10px"}
                ),
            ], style={"flex": "0.7", "minWidth": "140px"}),

            html.Div([
                html.Label("Quarter", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t4-quarter",
                    options=[{"label": q, "value": q} for q in sorted(df["Quarter"].dropna().unique())],
                    multi=True,
                    placeholder="Select quarter(s)...",
                    style={"borderRadius": "10px"}
                ),
            ], style={"flex": "0.7", "minWidth": "140px"}),

            html.Div([
                html.Label("Type of Result", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t4-type",
                    options=[{"label": k, "value": k} for k in RESULT_COLUMNS.keys()],
                    value="Results",
                    clearable=False,
                    style={"borderRadius": "10px"}
                ),
            ], style={"flex": "1", "minWidth": "200px"}),
        ], style={
            "display": "flex",
            "flexWrap": "wrap",
            "gap": "12px",
            "alignItems": "flex-end",
            "background": "rgba(248, 250, 252, 0.8)",
            "backdropFilter": "blur(12px)",
            "padding": "20px",
            "borderRadius": "16px",
            "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
            "marginBottom": "28px",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
            "position": "relative",
            "zIndex": "1",
        }),

        html.Div(id="t4-heatmap-container")
    ], style={"padding": "20px 30px", "background": "transparent"})


# ===============================================================
# HELPER FUNCTIONS
# ===============================================================
def value_to_color(v):
    return COLOR_MAP.get(str(v).strip(), "#e5e7eb")


def generate_heatmap_figure(df, dept=None, year=None, quarter=None, result_type="Results"):
    """Pure function — builds the Plotly Figure directly from data."""
    if df is None or df.empty:
        return None

    dff = df.copy()
    if dept:
        dff = dff[dff["Department"].isin(dept)]
    if year:
        dff = dff[dff["Year"].isin(year)]
    if quarter:
        dff = dff[dff["Quarter"].isin(quarter)]
    if dff.empty:
        return None

    result_col = RESULT_COLUMNS[result_type]
    all_indicators = sorted(dff["Indicator"].dropna().unique().tolist())
    all_quarters = dff["Quarter"].dropna().astype(str).unique().tolist()
    order_map = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}
    all_quarters = sorted(all_quarters, key=lambda q: order_map.get(str(q), 999))

    agg = dff.groupby(["Indicator", "Quarter"], as_index=False)[result_col].agg(
        lambda x: x.mode().iloc[0] if not x.mode().empty else "Missing Input"
    )

    pivot_df = agg.pivot(index="Indicator", columns="Quarter", values=result_col)
    pivot_df = pivot_df.reindex(index=all_indicators, columns=all_quarters).fillna("Missing Input")

    indicators = pivot_df.index.tolist()
    quarters = pivot_df.columns.tolist()
    color_matrix = pivot_df.applymap(value_to_color).values

    fig = go.Figure()
    for i, indicator in enumerate(indicators):
        for j, qtr in enumerate(quarters):
            color = color_matrix[i][j]
            val = pivot_df.iloc[i, j]
            fig.add_shape(
                type="rect", x0=j, x1=j + 1, y0=i, y1=i + 1,
                line=dict(color="rgba(255, 255, 255, 0.9)", width=2.5), 
                fillcolor=color, 
                layer="below"
            )
            fig.add_trace(go.Scatter(
                x=[j + 0.5], y=[i + 0.5],
                text=[f"<b>{indicator}</b><br>Quarter: {qtr}<br>Result: {val}"],
                mode="markers", hoverinfo="text",
                marker=dict(size=25, color=color, opacity=0), showlegend=False
            ))

    fig.update_xaxes(
        tickvals=[j + 0.5 for j in range(len(quarters))],
        ticktext=quarters,
        showgrid=False,
        title="Quarter",
        title_font=dict(size=14, color="#334155", family="Inter, sans-serif"),
        side="bottom",
        range=[0, len(quarters)],
        showline=False,
        fixedrange=True,
        tickfont=dict(size=13, color="#475569", family="Inter, sans-serif")
    )
    fig.update_yaxes(
        tickvals=[i + 0.5 for i in range(len(indicators))],
        ticktext=indicators,
        autorange=False,
        showgrid=False,
        title="Indicator",
        title_font=dict(size=14, color="#334155", family="Inter, sans-serif"),
        range=[0, len(indicators)],
        showline=False,
        fixedrange=True,
        tickfont=dict(size=12, color="#475569", family="Inter, sans-serif")
    )
    fig.update_layout(
        width=max(950, 140 + 110 * max(1, len(quarters))),
        height=max(550, 35 * max(1, len(indicators))),
        margin=dict(l=180, r=40, t=120, b=30),
        plot_bgcolor="rgba(249, 250, 251, 0.5)",
        paper_bgcolor="rgba(255, 255, 255, 0)",
        title=dict(
            text=f"<b>{result_type}</b> — Indicator Trends by Quarter",
            x=0.5, y=0.98,
            font=dict(size=22, color="#0f172a", family="Inter, sans-serif"),
        ),
        hoverlabel=dict(
            bgcolor="rgba(255, 255, 255, 0.98)", 
            font_size=13, 
            font_color="#1f2937", 
            bordercolor="rgba(148, 163, 184, 0.3)",
            font_family="Inter, sans-serif",
        ),
    )
    return fig


# ===============================================================
# CALLBACK
# ===============================================================
@callback(
    Output("t4-heatmap-container", "children"),
    Input("t4-dept", "value"),
    Input("t4-year", "value"),
    Input("t4-quarter", "value"),
    Input("t4-type", "value"),
    prevent_initial_call=False
)
def update_heatmap(dept, year, quarter, result_type):
    global shared_df
    if shared_df is None or shared_df.empty:
        return html.Div("⚠️ No data loaded.", style={
            "color": "#ef4444", "fontWeight": "600", "textAlign": "center",
            "marginTop": "20px", "fontFamily": "Inter, sans-serif"
        })

    if not (dept or year or quarter):
        return html.Div(
            "Please choose at least one filter to display the heatmap.",
            style={
                "textAlign": "center", "fontSize": "16px", "fontWeight": "600",
                "color": "#475569", "padding": "40px",
                "background": "white", "borderRadius": "16px",
                "boxShadow": "0 4px 20px rgba(0,0,0,0.06)",
                "border": "1px solid rgba(226,232,240,0.6)",
                "marginTop": "25px", "fontFamily": "Inter, sans-serif"
            }
        )

    fig = generate_heatmap_figure(shared_df, dept, year, quarter, result_type)
    if fig is None:
        return html.Div("No data found for selected filters.", style={
            "textAlign": "center", "color": "#64748b",
            "padding": "30px", "background": "white",
            "borderRadius": "16px",
            "boxShadow": "0 4px 20px rgba(0,0,0,0.06)",
            "border": "1px solid rgba(226,232,240,0.6)",
            "fontFamily": "Inter, sans-serif"
        })

    return html.Div([
        dcc.Graph(
            figure=fig,
            config={"displayModeBar": False},
            style={
                "borderRadius": "20px",
                "background": "linear-gradient(135deg, #ffffff 0%, #f8fafc 100%)",
                "padding": "24px",
                "boxShadow": "0 10px 40px rgba(0,0,0,0.1), 0 2px 8px rgba(0,0,0,0.06)",
                "border": "1px solid rgba(148, 163, 184, 0.2)",
            },
        )
    ], style={
        "borderRadius": "24px",
        "padding": "28px",
        "marginTop": "24px",
        "background": "linear-gradient(135deg, rgba(248, 250, 252, 0.5) 0%, rgba(241, 245, 249, 0.5) 100%)",
        "backdropFilter": "blur(10px)",
        "boxShadow": "0 4px 24px rgba(0,0,0,0.06)",
        "border": "1px solid rgba(226, 232, 240, 0.8)",
        "position": "relative",
        "overflow": "hidden",
    })


# ===============================================================
# PURE EXPORT FIGURE GENERATION
# ===============================================================
def generate_historical_overview(df):
    """
    Generate one heatmap per result type for export to PDF.
    """
    if df is None or df.empty:
        return []

    figs = []
    for result_type, result_col in RESULT_COLUMNS.items():
        if result_col not in df.columns:
            continue

        fig = generate_heatmap_figure(df, result_type=result_type)
        if fig:
            fig.update_layout(
                title=dict(
                    text=f"<b>{result_type}</b> — Historical Indicator Heatmap",
                    x=0.5,
                    font=dict(size=18, color="#1f2937", family="Inter, sans-serif"),
                ),
                margin=dict(l=100, r=50, t=100, b=60),
                height=600,
                width=900,
            )
            figs.append(fig)
    return figs


# ===============================================================
# EXPORT ENTRYPOINT
# ===============================================================
def get_figures(df):
    """Return all historical heatmap figures for PDF export."""
    return generate_historical_overview(df)