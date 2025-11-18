#!/usr/bin/env python
# coding: utf-8

from dash import html, dcc, Input, Output, State, callback, ctx, dash_table, ALL
from dash.exceptions import PreventUpdate
import plotly.graph_objects as go
import pandas as pd

# ===============================================================
# SHARED DATA REFERENCE (linked from app.py)
# ===============================================================
shared_df = None

# ===============================================================
# Constants
# ===============================================================
DEPARTMENTS = [
    "Biomedical", "BloodBank", "CSSD", "Architecture: Building design and status", "Management",
    "Pharmacy", "Power", "Staff and Capacity", "Auxiliary and support services", "Water"
]

RESULT_COLUMNS = {
    "Results": "RESULTS",
    "In progress results": "In progress results",
    "Short term results": "Short term results",
    "Mid term results": "Mid term results",
    "Long term results": "Long term results",
}

COLOR_COLUMNS = {
    "Results": "Self-A-Colors",
    "In progress results": "Progress-Color",
    "Short term results": "Short-Color",
    "Mid term results": "Mid-Color",
    "Long term results": "Long-Color",
}

# Modern grayish palette (aligned with Tabs 1 & 7)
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
# Layout
# ===============================================================
def layout(df):
    df = df.copy()
    return html.Div([
        # ---------------- HEADER (modern gradient like Tabs 1/7) ----------------
        html.Div([
            html.H3(
                "Departmental Results Overview",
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
                "Analyze each department's performance distribution and explore indicator-level results by clicking the charts below.",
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

        # ---------------- FILTERS (glassy like Tabs 1/7) ----------------
        html.Div([
            html.Div([
                html.Label("Type of Result", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "display": "block", "letterSpacing": "0.3px",
                    "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t2-type",
                    options=[{"label": k, "value": k} for k in RESULT_COLUMNS.keys()],
                    value="Results",
                    clearable=False,
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "1", "minWidth": "220px"}),

            html.Div([
                html.Label("Year", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "display": "block", "letterSpacing": "0.3px",
                    "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t2-year",
                    options=[{"label": y, "value": y} for y in sorted(df["Year"].dropna().unique())],
                    multi=True,
                    placeholder="Select year(s)...",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "0.7", "minWidth": "140px"}),

            html.Div([
                html.Label("Quarter", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "display": "block", "letterSpacing": "0.3px",
                    "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t2-quarter",
                    options=[{"label": q, "value": q} for q in sorted(df["Quarter"].dropna().unique())],
                    multi=True,
                    placeholder="Select quarter(s)...",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "0.7", "minWidth": "140px"}),

            html.Div([
                html.Label("Month", style={
                    "fontWeight": "600", "color": "#1e293b", "fontSize": "13px",
                    "marginBottom": "6px", "display": "block", "letterSpacing": "0.3px",
                    "fontFamily": "'Inter', sans-serif",
                }),
                dcc.Dropdown(
                    id="t2-month",
                    options=[{"label": m, "value": m} for m in sorted(df["Month"].dropna().unique())],
                    multi=True,
                    placeholder="Select month(s)...",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "0.7", "minWidth": "140px"}),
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

        # ---------------- DONUTS (modern cards) ----------------
        html.Div(id="t2-donuts", style={
            "display": "grid",
            "gridTemplateColumns": "repeat(auto-fit, minmax(300px, 1fr))",
            "gap": "16px",
        }),

        html.Div(
            [
                html.Span("💡", style={"marginRight": "6px"}),
                "Click any donut segment to view the detailed table below."
            ],
            style={
                "fontSize": "13px",
                "color": "#64748b",
                "textAlign": "center",
                "fontStyle": "italic",
                "padding": "8px",
                "background": "rgba(71, 85, 105, 0.05)",
                "borderRadius": "8px",
                "display": "inline-block",
                "margin": "20px auto 0",
                "fontFamily": "'Inter', sans-serif",
            }
        ),

        html.Div(style={
            "height": "2px",
            "background": "linear-gradient(90deg, transparent, #64748b, transparent)",
            "margin": "28px 0",
            "opacity": "0.3"
        }),

        html.H4(
            "Detailed Overview",
            style={
                "color": "#1f2937", "marginTop": "10px", "textAlign": "center",
                "fontFamily": "'Inter', sans-serif", "fontWeight": "800"
            }
        ),
        html.Div(id="t2-overview")
    ], style={"padding": "20px 30px", "background": "transparent"})


# ===============================================================
# Helper: Stylish color box for tables
# ===============================================================
def color_to_css(val):
    color = COLOR_MAP.get(str(val).strip(), "#e5e7eb")
    return (
        f"<div style='background-color:{color};"
        "width:24px;height:24px;border-radius:8px;"
        "border:2px solid rgba(0,0,0,0.08);"
        "margin:auto;box-shadow:0 2px 4px rgba(0,0,0,0.08);'></div>"
    )


# ===============================================================
# Helper: Make Stylish Donut
# ===============================================================
def make_donut(dept, counts):
    labels = list(counts.keys())
    values = list(counts.values())
    total = sum(values)
    colors = [COLOR_MAP.get(l, "#e5e7eb") for l in labels]

    missing_labels = {"Missing Input", "missing input", "", None}
    total_missing = sum(v for k, v in counts.items() if k in missing_labels)
    all_missing = (total_missing == total) and total > 0

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        hole=0.65,
        marker=dict(
            colors=colors,
            line=dict(color="white", width=3),
        ),
        textinfo="percent",
        textfont=dict(size=12, color="white", family="Inter, -apple-system, sans-serif"),
        hoverinfo="label+percent+value",
        sort=False,
        pull=[0.03] * len(labels),
    ))

    if all_missing:
        fig.add_annotation(
            text="<b>Missing<br>Input</b>",
            x=0.5, y=0.5,
            font=dict(size=14, color="#1f2937", family="Inter, sans-serif"),
            showarrow=False
        )

    fig.update_layout(
        paper_bgcolor="rgba(255,255,255,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        title=dict(
            text=f"<b style='color:#1f2937;'>{dept}</b>",
            x=0.5,
            font=dict(size=16, family="Inter, -apple-system, sans-serif")
        ),
        margin=dict(l=12, r=12, t=40, b=12),
        showlegend=False,
        height=280,
        hoverlabel=dict(
            bgcolor="rgba(255,255,255,0.96)",
            font_size=12,
            font_family="Inter, -apple-system, sans-serif",
            font_color="#1f2937",
            bordercolor="#e5e7eb"
        ),
        transition_duration=300
    )
    return fig


# ===============================================================
# Donut Builder
# ===============================================================
@callback(
    Output("t2-donuts", "children"),
    Input("t2-type", "value"),
    Input("t2-year", "value"),
    Input("t2-quarter", "value"),
    Input("t2-month", "value"),
    prevent_initial_call=False
)
def update_donuts(result_type, year, quarter, month):
    global shared_df
    if shared_df is None or shared_df.empty:
        return [html.Div(
            "No data found.",
            style={
                "textAlign": "center", "color": "#64748b",
                "background": "white", "padding": "32px",
                "borderRadius": "16px", "border": "1px solid rgba(226,232,240,0.6)",
                "boxShadow": "0 4px 20px rgba(0,0,0,0.06)",
                "fontFamily": "Inter, sans-serif"
            }
        )]

    dff = shared_df.copy()
    if year: dff = dff[dff["Year"].isin(year)]
    if quarter: dff = dff[dff["Quarter"].isin(quarter)]
    if month: dff = dff[dff["Month"].isin(month)]

    result_col = RESULT_COLUMNS[result_type]
    donuts = []

    for dept in DEPARTMENTS:
        sub = dff[dff["Department"] == dept]
        if sub.empty:
            donuts.append(html.Div(
                f"No data for {dept}",
                style={
                    "textAlign": "center",
                    "color": "#64748b",
                    "background": "white",
                    "padding": "40px",
                    "borderRadius": "16px",
                    "border": "1px solid rgba(226,232,240,0.6)",
                    "boxShadow": "0 4px 20px rgba(0,0,0,0.06)",
                    "fontFamily": "Inter, sans-serif"
                }
            ))
            continue

        counts = sub[result_col].value_counts(dropna=False).to_dict()
        donuts.append(
            html.Div([
                dcc.Graph(
                    id={"type": "t2-donut", "index": dept},
                    figure=make_donut(dept, counts),
                    config={"displayModeBar": False},
                    style={
                        "height": "290px",
                        "background": "white",
                        "borderRadius": "16px",
                        "boxShadow": "0 6px 18px rgba(0,0,0,0.08)",
                        "padding": "8px",
                        "border": "1px solid rgba(226,232,240,0.6)",
                    }
                )
            ], style={
                "borderRadius": "16px",
                "overflow": "hidden",
                "cursor": "pointer",
            })
        )

    return donuts


# ===============================================================
# Detailed Overview (on donut click) — FIXED LOGIC
# ===============================================================
@callback(
    Output("t2-overview", "children"),
    Input({"type": "t2-donut", "index": ALL}, "clickData"),
    State("t2-type", "value"),
    State("t2-year", "value"),
    State("t2-quarter", "value"),
    State("t2-month", "value"),
    prevent_initial_call=True
)
def show_overview(click_list, result_type, year, quarter, month):
    global shared_df
    if shared_df is None or shared_df.empty:
        raise PreventUpdate

    triggered = ctx.triggered_id
    if not triggered:
        raise PreventUpdate

    # Get the department that was clicked from the triggered ID
    department = triggered.get("index")
    if not department:
        raise PreventUpdate
    
    # Find the click data for this specific department
    dept_index = DEPARTMENTS.index(department) if department in DEPARTMENTS else None
    if dept_index is None or dept_index >= len(click_list):
        raise PreventUpdate
    
    click_data = click_list[dept_index]
    if not click_data:
        raise PreventUpdate
    
    clicked_label = click_data["points"][0]["label"]

    # Filter the dataframe
    dff = shared_df.copy()
    if year: dff = dff[dff["Year"].isin(year)]
    if quarter: dff = dff[dff["Quarter"].isin(quarter)]
    if month: dff = dff[dff["Month"].isin(month)]

    result_col = RESULT_COLUMNS[result_type]
    color_col = COLOR_COLUMNS[result_type]
    dff = dff[(dff["Department"] == department) & (dff[result_col] == clicked_label)].copy()

    if dff.empty:
        return html.Div(
            f"No sub-indicators found for {department} - {clicked_label}",
            style={
                "color": "#64748b",
                "textAlign": "center",
                "background": "white",
                "padding": "20px",
                "borderRadius": "12px",
                "border": "1px solid rgba(226,232,240,0.6)",
                "boxShadow": "0 4px 16px rgba(0,0,0,0.06)",
                "fontFamily": "Inter, sans-serif"
            }
        )

    # Prepare color boxes
    def _box(val):
        color = COLOR_MAP.get(str(val).strip(), "#e5e7eb")
        return (
            f"<div style='background-color:{color};"
            "width:24px;height:24px;border-radius:8px;"
            "border:2px solid rgba(0,0,0,0.08);"
            "margin:auto;box-shadow:0 2px 4px rgba(0,0,0,0.08);'></div>"
        )

    dff["Color_Box"] = dff[color_col].apply(_box)

    table = dash_table.DataTable(
        columns=[
            {"name": "Sub-indicator", "id": "Sub-indicator"},
            {"name": "Checklist Questions", "id": "Checklist Questions"},
            {"name": "Results", "id": "Color_Box", "presentation": "markdown"},
        ],
        data=dff[["Sub-indicator", "Checklist Questions", "Color_Box"]].to_dict("records"),
        markdown_options={"html": True},
        style_table={
            "borderRadius": "12px",
            "overflow": "hidden",
            "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
            "border": "none",
        },
        style_cell={
            "fontFamily": "'Inter', sans-serif",
            "fontSize": 13,
            "whiteSpace": "normal",
            "textAlign": "left",
            "padding": "12px 14px",
            "border": "none",
            "borderBottom": "1px solid #f1f5f9",
        },
        style_header={
            "backgroundColor": "#475569",
            "fontWeight": "700",
            "color": "white",
            "fontSize": 13,
            "letterSpacing": "0.5px",
            "textTransform": "uppercase",
            "padding": "14px 16px",
            "border": "none",
        },
        style_data={"backgroundColor": "#ffffff"},
        style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#f8fafc"}],
    )

    return html.Div([
        html.H5(
            f"{department} — {result_type} ({clicked_label})",
            style={
                "marginBottom": "10px", "color": "#1f2937", "textAlign": "center",
                "fontFamily": "'Inter', sans-serif", "fontWeight": "800"
            }
        ),
        table
    ], style={
        "background": "white",
        "borderRadius": "16px",
        "padding": "18px",
        "marginTop": "12px",
        "boxShadow": "0 6px 18px rgba(0,0,0,0.08)",
        "border": "1px solid rgba(226,232,240,0.6)",
    })


# ===============================================================
# PURE EXPORT FIGURE GENERATION
# ===============================================================
def generate_department_donuts(df):
    """
    Generate donut charts per department for export:
    - RESULTS
    - In progress results
    - Short term results
    - Mid term results
    - Long term results
    """
    if df is None or df.empty:
        return []

    figs = []
    color_map = {
        "Green": "#10b981", "Yellow": "#fbbf24", "Red": "#ef4444",
        "LightRed": "#fca5a5", "DarkGray": "#6b7280", "LightGrey": "#d1d5db",
        "Missing Input": "#e5e7eb", None: "#e5e7eb", "": "#e5e7eb",
    }

    result_columns = [
        "RESULTS",
        "In progress results",
        "Short term results",
        "Mid term results",
        "Long term results",
    ]
    result_columns = [col for col in result_columns if col in df.columns]
    if not result_columns:
        return []

    for dept in sorted(df["Department"].dropna().unique()):
        sub = df[df["Department"] == dept]
        if sub.empty:
            continue

        for col in result_columns:
            counts = sub[col].value_counts(dropna=False).to_dict()
            labels, values = list(counts.keys()), list(counts.values())
            colors = [color_map.get(l, "#e5e7eb") for l in labels]

            fig = go.Figure(go.Pie(
                labels=labels,
                values=values,
                hole=0.6,
                marker=dict(colors=colors, line=dict(color="white", width=2)),
                textinfo="percent",
                textfont=dict(size=12, color="white", family="Inter, sans-serif"),
            ))

            fig.update_layout(
                title=dict(
                    text=f"<b>{dept}</b> — {col} Distribution",
                    x=0.5, font=dict(size=16, color="#1f2937", family="Inter, sans-serif")
                ),
                showlegend=True,
                paper_bgcolor="white",
                plot_bgcolor="white",
                margin=dict(l=40, r=40, t=80, b=40),
                height=400,
            )

            figs.append(fig)

    return figs


# ===============================================================
# EXPORT ENTRYPOINT
# ===============================================================
def get_figures(df):
    """
    Return all donut charts from this tab for PDF export.
    """
    figs = generate_department_donuts(df)
    return figs