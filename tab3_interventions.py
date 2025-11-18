#!/usr/bin/env python
# coding: utf-8

# ===============================================================
# TAB 1 — PLANNED INTERVENTIONS SUMMARY (Modern Grayish Theme)
# Matches Tab 2 aesthetics while preserving Tab 1 logic/callbacks
# ===============================================================

from dash import html, dcc, dash_table, Input, Output, State, ctx, no_update, callback
from dash.dependencies import ALL, MATCH
from dash.exceptions import PreventUpdate
import pandas as pd

# ===============================================================
# SHARED DATA REFERENCE (linked from app.py)
# ===============================================================
shared_df = None  # expected to be injected by app.py


# ===============================================================
# External transformation import
# ===============================================================
try:
    from Database.tabs.rra_transform import m_like_transformations
except Exception as e:
    print("[WARNING] Could not import m_like_transformations:", e)

    # Minimal fallback to prevent crashes (no-op)
    def m_like_transformations(df):
        return df


# ===============================================================
# Helper: color → CSS box (modern grayish palette like Tab 2)
# ===============================================================
def color_to_css(val):
    """
    Render a rounded, shadowed color box used inside markdown-enabled cells.
    Colors aligned with Tab 2's palette.
    """
    mapping = {
        "Green": "#10b981",
        "Yellow": "#fbbf24",
        "Red": "#ef4444",
        "LightRed": "#fca5a5",
        "DarkGray": "#6b7280",
        "LightGrey": "#d1d5db",
        "Missing Input": "#ffffff",
        None: "#ffffff",
        "": "#ffffff",
    }
    color = mapping.get(str(val).strip(), "#ffffff")
    return (
        f"<div style='background-color:{color};"
        "width:24px;height:24px;border-radius:8px;"
        "border:2px solid rgba(0,0,0,0.08);"
        "margin:auto;box-shadow:0 2px 4px rgba(0,0,0,0.08);"
        "transition:transform 0.2s ease;'></div>"
    )


def name_to_hex(v: str) -> str:
    """
    Map color-name tokens to Tab 2's hex palette for the live results bar.
    """
    mapping = {
        "green": "#10b981",
        "yellow": "#fbbf24",
        "red": "#ef4444",
        "lightred": "#fca5a5",
        "darkgray": "#6b7280",
        "lightgrey": "#d1d5db",
        "missinginput": "#ffffff",
        "missing input": "#ffffff",
        "white": "#ffffff",
        "": "#ffffff",
        None: "#ffffff",
    }
    s = str(v).strip().lower().replace(" ", "")
    return mapping.get(s, "#ffffff")


# ===============================================================
# Layout (modernized to match Tab 2)
# ===============================================================
def layout(df):
    df = df.copy()

    # Ensure Month column exists to avoid crashes
    if "Month" not in df.columns:
        df["Month"] = ""

    # Normalize header font/colors to match Tab 2
    return html.Div([
        # -------------------- Modern Header --------------------
        html.Div([
            html.H3(
                "Planned Interventions Summary",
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
                "Compare in progress, short, mid, and long-term progress across departments and indicators.",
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
            "position": "relative",
            "zIndex": "50",
            "overflow": "visible",
        }),

        # -------------------- Filters (glassy + reset) --------------------
        # -------------------- Scoped CSS fix for dropdown stacking (Dash 3.2.0 safe) --------------------
        html.Div([
            html.Script("""
            const style = document.createElement('style');
            style.innerHTML = `
            #t3-filters .Select { overflow: visible !important; }
            #t3-filters .Select-control,
            #t3-filters .Select__control {
                position: relative !important;
                z-index: 1000 !important;
            }
            #t3-filters .Select-menu,
            #t3-filters .Select__menu,
            #t3-filters .Select-menu-outer {
                position: absolute !important;
                z-index: 99999 !important;
                background: #ffffff !important;
                box-shadow: 0 8px 24px rgba(15,23,42,.12) !important;
                border-radius: 10px !important;
                border: 1px solid #e2e8f0 !important;
                max-height: 280px !important;
                overflow-y: auto !important;
            }`;
            document.head.appendChild(style);
            """)
        ]),

        # -------------------- Filters (glassy + reset) --------------------
        html.Div([
            html.Div([
                # Department
                html.Div([
                    html.Label("Department", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px",
                        "fontFamily": "'Inter', sans-serif",
                    }),
                    dcc.Dropdown(
                        id="t3-dept",
                        options=[{"label": d, "value": d} for d in sorted(df["Department"].dropna().unique())],
                        multi=True,
                        placeholder="Select departments...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "1", "minWidth": "220px", "marginRight": "12px"}),

                # Year
                html.Div([
                    html.Label("Year", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px",
                        "fontFamily": "'Inter', sans-serif",
                    }),
                    dcc.Dropdown(
                        id="t3-year",
                        options=[{"label": y, "value": y} for y in sorted(df["Year"].dropna().unique())],
                        multi=True,
                        placeholder="Select years...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "140px", "marginRight": "12px"}),

                # Quarter
                html.Div([
                    html.Label("Quarter", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px",
                        "fontFamily": "'Inter', sans-serif",
                    }),
                    dcc.Dropdown(
                        id="t3-quarter",
                        options=[{"label": q, "value": q} for q in sorted(df["Quarter"].dropna().unique())],
                        multi=True,
                        placeholder="Select quarters...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "140px", "marginRight": "12px"}),

                # Month
                html.Div([
                    html.Label("Month", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px",
                        "fontFamily": "'Inter', sans-serif",
                    }),
                    dcc.Dropdown(
                        id="t3-month",
                        options=[
                            {"label": m, "value": m}
                            for m in sorted(df["Month"].dropna().unique())
                        ],
                        multi=True,
                        placeholder="Select months...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "140px", "marginRight": "12px"}),

                # Reset button (same gradient as Tab 2)
                html.Div([
                    html.Button(
                        "✕",
                        id="t3-reset-filters",
                        n_clicks=0,
                        title="Reset all filters",
                        style={
                            "display": "flex",                  # center horizontally/vertically
                            "alignItems": "center",
                            "justifyContent": "center",
                            "background": "linear-gradient(135deg, #475569 0%, #64748b 100%)",
                            "color": "white",
                            "border": "none",
                            "cursor": "pointer",
                            "fontSize": "22px",
                            "fontWeight": "700",
                            "height": "40px",
                            "width": "40px",
                            "padding": "0",
                            "borderRadius": "10px",
                            "boxShadow": "0 4px 12px rgba(71, 85, 105, 0.3)",
                            "transition": "all 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
                        },
                    )
                ], style={
                    "display": "flex",
                    "alignItems": "flex-end",
                    "paddingBottom": "0px"
                }),
            ], style={
                "display": "flex",
                "flexWrap": "wrap",
                "alignItems": "flex-end",
                "gap": "12px"
            })
        ], id="t3-filters", style={
            "background": "rgba(248, 250, 252, 0.8)",
            "backdropFilter": "blur(12px)",
            "padding": "20px",
            "borderRadius": "16px",
            "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
            "marginBottom": "28px",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
            "position": "relative",
            "zIndex": 10,
            "overflow": "visible",
        }),


        # -------------------- Summary Table (modern) --------------------
        html.Div([
            dash_table.DataTable(
                id="t3-summary-table",
                columns=[
                    {"name": "Department", "id": "Department"},
                    {"name": "Indicator", "id": "Indicator"},
                    {"name": "In Progress", "id": "In progress results", "presentation": "markdown"},
                    {"name": "Short Term", "id": "Short term results", "presentation": "markdown"},
                    {"name": "Mid Term", "id": "Mid term results", "presentation": "markdown"},
                    {"name": "Long Term", "id": "Long term results", "presentation": "markdown"},
                ],
                data=[],
                markdown_options={"html": True},
                style_table={
                    "overflowX": "auto",
                    "borderRadius": "12px",
                    "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
                    "border": "none",
                },
                style_cell={
                    "fontFamily": "'Inter', -apple-system, sans-serif",
                    "fontSize": 14,
                    "padding": "14px 16px",
                    "textAlign": "center",
                    "whiteSpace": "normal",
                    "height": "auto",
                    "border": "none",
                    "borderBottom": "1px solid #f1f5f9",
                },
                style_header={
                    "backgroundColor": "#475569",
                    "fontWeight": "700",
                    "color": "white",
                    "fontSize": 14,
                    "letterSpacing": "0.5px",
                    "textTransform": "uppercase",
                    "padding": "16px",
                    "border": "none",
                },
                style_data={
                    "backgroundColor": "#ffffff",
                    "border": "none",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "#f8fafc"},
                    {
                        "if": {"column_id": "Department"},
                        "textAlign": "left",
                        "fontWeight": "700",
                        "color": "#1e293b"
                    },
                    {
                        "if": {"column_id": "Indicator"},
                        "textAlign": "left",
                        "color": "#475569"
                    },
                    {
                        "if": {"state": "active"},
                        "backgroundColor": "rgba(71, 85, 105, 0.08)",
                        "border": "none"
                    }
                ],
            ),
        ], style={
            "background": "white",
            "borderRadius": "12px",
            "padding": "4px",
            "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
            "marginBottom": "12px",
            "position": "relative",
            "zIndex": 0,
        }),

        # Helper text
        html.Div([
            html.Span("💡", style={"marginRight": "6px"}),
            "Click an Indicator cell to view detailed overview and edit the form."
        ], style={
            "fontSize": "13px",
            "color": "#64748b",
            "textAlign": "center",
            "fontStyle": "italic",
            "padding": "8px",
            "background": "rgba(71, 85, 105, 0.05)",
            "borderRadius": "8px",
            "display": "inline-block",
            "margin": "0 auto",
            "marginBottom": "30px",
            "fontFamily": "'Inter', sans-serif",
        }),

        # Modal container (populated by callback)
        html.Div(id="t3-modal-container"),
    ], style={
        "padding": "20px 30px",
        "background": "transparent"
    })


# ===============================================================
# Reset Filters Callback
# ===============================================================
@callback(
    Output("t3-dept", "value"),
    Output("t3-year", "value"),
    Output("t3-quarter", "value"),
    Output("t3-month", "value"),
    Input("t3-reset-filters", "n_clicks"),
    prevent_initial_call=True
)
def reset_filters_t3(n_clicks):
    if n_clicks:
        return None, None, None, None
    raise PreventUpdate


# ===============================================================
# Summary Table Callback
# ===============================================================
@callback(
    Output("t3-summary-table", "data"),
    Input("t3-dept", "value"),
    Input("t3-year", "value"),
    Input("t3-quarter", "value"),
    Input("t3-month", "value"),
    prevent_initial_call=False
)
def update_summary_table_t3(dept, year, quarter, month):
    global shared_df
    if shared_df is None or shared_df.empty:
        return []

    dff = shared_df.copy()

    if dept:
        dff = dff[dff["Department"].isin(dept)]
    if year:
        dff = dff[dff["Year"].isin(year)]
    if quarter:
        dff = dff[dff["Quarter"].isin(quarter)]
    if month:
        dff = dff[dff["Month"].isin(month)]

    if dff.empty:
        return []

    # Render result columns as color boxes (markdown html)
    for col in ["In progress results", "Short term results", "Mid term results", "Long term results"]:
        dff[col] = dff[col].apply(
            lambda v: f"<div style='display:flex;justify-content:center;align-items:center;'>{color_to_css(v)}</div>"
        )

    dff = dff[[
        "Department", "Indicator", "In progress results", "Short term results", "Mid term results", "Long term results"
    ]].drop_duplicates()

    # Sort and hide repeated department names (like Tab 2)
    dff = dff.sort_values(["Department", "Indicator"]).reset_index(drop=True)
    last_dept = None
    for i in range(len(dff)):
        current = dff.loc[i, "Department"]
        if current == last_dept:
            dff.loc[i, "Department"] = ""
        else:
            last_dept = current

    return dff.to_dict("records")


# ===============================================================
# Floating Modal Overview + Editable User Form + Result Bars
# (modernized visuals, same behavior)
# ===============================================================


@callback(
    Output("t3-modal-container", "children"),
    [Input("t3-summary-table", "active_cell"),
     Input({"type": "t3-close-modal", "index": ALL}, "n_clicks")],
    [State("t3-summary-table", "data"),
    State("t3-dept", "value"),  # Add filter states
    State("t3-year", "value"),
    State("t3-quarter", "value"), 
    State("t3-month", "value")],
    prevent_initial_call=True
)
def open_or_close_modal(active_cell, close_clicks, rows, dept, year, quarter, month):
    # Close modal if any close button pressed
    if close_clicks and any(close_clicks):
        return None

    # Validate click — only open on Indicator column
    if not active_cell or active_cell.get("column_id") != "Indicator":
        return no_update
    row_index = active_cell.get("row")
    if row_index is None or row_index >= len(rows):
        return no_update

    # Load indicator data - APPLY THE SAME FILTERS AS SUMMARY TABLE
    row = rows[row_index]
    indicator = row.get("Indicator", "")
    global shared_df
    if shared_df is None or shared_df.empty:
        return no_update

    # Apply the same filtering logic as in update_summary_table_t3
    dff = shared_df.copy()
    
    if dept:
        dff = dff[dff["Department"].isin(dept)]
    if year:
        dff = dff[dff["Year"].isin(year)]
    if quarter:
        dff = dff[dff["Quarter"].isin(quarter)]
    if month:
        dff = dff[dff["Month"].isin(month)]

    # Now filter for the specific indicator
    dff = dff[dff["Indicator"] == indicator].copy()
    if dff.empty:
        return no_update

    # Rest of your modal creation code remains the same...
    # Historical Results bar (uses first row's indicator-level results)
    def box(val):
        color = name_to_hex(val)
        return html.Div(style={
            "backgroundColor": color,
            "width": "24px", "height": "24px", "borderRadius": "8px",
            "border": "2px solid rgba(0,0,0,0.08)", "marginLeft": "8px",
            "boxShadow": "0 2px 4px rgba(0,0,0,0.08)"
        })

    hist_bar = html.Div([
        html.Div("Historical Results", style={
            "fontWeight": "700", "textAlign": "center",
            "marginBottom": "10px", "color": "#1f2937",
            "fontFamily": "'Inter', sans-serif",
        }),
        html.Div([
            html.Div(["In Progress", box(dff["In progress results"].iloc[0] if "In progress results" in dff else None)],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Short Term", box(dff["Short term results"].iloc[0] if "Short term results" in dff else None)],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Mid Term", box(dff["Mid term results"].iloc[0] if "Mid term results" in dff else None)],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Long Term", box(dff["Long term results"].iloc[0] if "Long term results" in dff else None)],
                     style={"display": "flex", "alignItems": "center"}),
        ], style={"display": "flex", "justifyContent": "center"})
    ], style={"marginTop": "4px", "marginBottom": "16px"})

    # ... rest of your modal code remains unchanged ...

    # Overview table (read-only)
    dff_over = dff.copy()
    dff_over["Progress-Color"] = dff_over["Progress-Color"].apply(color_to_css)
    dff_over["Short-Color"] = dff_over["Short-Color"].apply(color_to_css)
    dff_over["Mid-Color"] = dff_over["Mid-Color"].apply(color_to_css)
    dff_over["Long-Color"] = dff_over["Long-Color"].apply(color_to_css)
    dff_over["Self-A-Colors"] = dff_over["Self-A-Colors"].apply(color_to_css)

    overview_table = dash_table.DataTable(
        columns=[
            {"name": "Sub-indicator", "id": "Sub-indicator"},
            {"name": "Checklist Questions", "id": "Checklist Questions"},
            {"name": "Current Condition", "id": "Current Condition"},
            {"name": "Planned Intervention", "id": "Planned Intervention"},
            {"name": "Ind Result", "id": "Self-A-Colors", "presentation": "markdown"},
            {"name": "In Progress", "id": "Progress-Color", "presentation": "markdown"},
            {"name": "Short Term", "id": "Short-Color", "presentation": "markdown"},
            {"name": "Mid Term", "id": "Mid-Color", "presentation": "markdown"},
            {"name": "Long Term", "id": "Long-Color", "presentation": "markdown"},
        ],
        data=dff_over.to_dict("records"),
        editable=False,
        markdown_options={"html": True},
        style_table={
            "borderRadius": "12px",
            "overflow": "hidden",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.08)",
            "width": "100%",
            "tableLayout": "fixed",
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

    # --- Create a fresh copy for the form (neutralized) ---
    dff_init = dff.copy()
    if "Planned Intervention" in dff_init.columns:
        dff_init["Planned Intervention"] = ""
    # Reset color tokens to blank
    for c in ["Self-A-Colors", "Progress-Color", "Short-Color", "Mid-Color", "Long-Color"]:
        if c in dff_init.columns:
            dff_init[c] = ""

    # Render as neutral white boxes
    for c in ["Self-A-Colors", "Progress-Color", "Short-Color", "Mid-Color", "Long-Color"]:
        dff_init[c] = dff_init[c].apply(
            lambda v: f"<div style='text-align:center;'>{color_to_css(v)}</div>"
        )

    form_table = dash_table.DataTable(
        id={"type": "t3-user-form", "context": indicator},
        data=dff_init.to_dict("records"),
        columns=[
            {"name": "Sub-indicator", "id": "Sub-indicator", "editable": False},
            {"name": "Checklist Questions", "id": "Checklist Questions", "editable": False},
            {"name": "Planned Intervention", "id": "Planned Intervention", "presentation": "dropdown"},
            {"name": "Ind Result", "id": "Self-A-Colors", "presentation": "markdown"},
            {"name": "In Progress", "id": "Progress-Color", "presentation": "markdown"},
            {"name": "Short Term", "id": "Short-Color", "presentation": "markdown"},
            {"name": "Mid Term ", "id": "Mid-Color", "presentation": "markdown"},
            {"name": "Long Term", "id": "Long-Color", "presentation": "markdown"},
        ],
        editable=True,
        cell_selectable=False,
        virtualization=False,
        markdown_options={"html": True},
        dropdown={
            "Current Condition": {
                "options": [
                    {"label": "Select...", "value": ""},
                    {"label": "Yes", "value": "Yes"},
                    {"label": "No", "value": "No"},
                    {"label": "Non Negotiable No", "value": "Non Negotiable No"},
                    {"label": "Not Available", "value": "Not Available"},
                    {"label": "Not Applicable", "value": "Not Applicable"},
                    {"label": "NA", "value": "NA"},
                ]
            },
            "Planned Intervention": {
                "options": [
                    {"label": "No - Critical Gap", "value": "No - Critical Gap"},
                    {"label": "In Progress", "value": "In Progress"},
                    {"label": "Short-Term", "value": "Short-Term"},
                    {"label": "Mid-Term", "value": "Mid-Term"},
                    {"label": "Long-Term", "value": "Long-Term"},
                ]
            },
        },
        style_table={
            "borderRadius": "12px",
            "overflow": "hidden",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.08)",
            "width": "100%",
            "tableLayout": "fixed",
            "overflowY": "visible",
            "marginTop": "10px"
        },
        style_cell={
            "fontFamily": "'Inter', sans-serif",
            "fontSize": 13,
            "textAlign": "left",
            "padding": "10px 12px",
            "whiteSpace": "normal",
            "overflow": "visible",
            "height": "auto",
            "minHeight": "40px",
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
            "padding": "12px 14px",
            "border": "none",
        },
        style_data={"backgroundColor": "#ffffff"},
        css=[
            # Allow overflow for dropdowns inside cells
            {"selector": '.dash-spreadsheet .dash-cell div', "rule": "overflow: visible !important;"},
            # Modern dropdown menu styling
            {"selector": '.dash-spreadsheet .Select-menu-outer', "rule": (
                "z-index: 999999 !important;"
                "position: absolute !important;"
                "background-color: #ffffff !important;"
                "box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12) !important;"
                "border-radius: 10px !important;"
                "border: 1px solid #e2e8f0 !important;"
                "max-height: 280px !important;"
                "overflow-y: auto !important;"
            )},
            {"selector": '.dash-spreadsheet .Select-menu', "rule": (
                "background-color: #ffffff !important;"
                "color: #0f172a !important;"
                "border-radius: 10px !important;"
            )},
            {"selector": '.dash-spreadsheet .Select-option', "rule": (
                "color: #0f172a !important;"
                "background-color: #ffffff !important;"
                "padding: 10px 12px !important;"
            )},
            {"selector": '.dash-spreadsheet .Select-option:hover', "rule": (
                "background-color: #eaf2ff !important;"
                "color: #0f172a !important;"
            )},
        ]
    )

    # Live results bar (aggregated indicator-level)
    def live_box(category):
        return html.Div(
            id={"type": "live-box", "category": category, "context": indicator},
            style={
                "width": "24px",
                "height": "24px",
                "borderRadius": "8px",
                "border": "2px solid rgba(0,0,0,0.08)",
                "marginLeft": "8px",
                "backgroundColor": "#ffffff",
                "boxShadow": "0 2px 4px rgba(0,0,0,0.08)"
            }
        )

    live_bar = html.Div([
        html.Div("Live Updated Results", style={
            "fontWeight": "700", "textAlign": "center",
            "marginBottom": "10px", "color": "#1f2937",
            "fontFamily": "'Inter', sans-serif",
        }),
        html.Div([
            html.Div(["In Progress", live_box("progress")],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Short Term", live_box("short")],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Mid Term", live_box("mid")],
                     style={"display": "flex", "alignItems": "center", "marginRight": "20px"}),
            html.Div(["Long Term", live_box("long")],
                     style={"display": "flex", "alignItems": "center"}),
        ], style={"display": "flex", "justifyContent": "center"})
    ])

    # Final modal layout (modern card)
    modal = html.Div([
        html.Div([
            html.H3(f"Detailed Overview — {indicator}",
                    style={
                        "marginBottom": "16px",
                        "textAlign": "center",
                        "fontWeight": "800",
                        "fontSize": "24px",
                        "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                        "WebkitBackgroundClip": "text",
                        "WebkitTextFillColor": "transparent",
                        "backgroundClip": "text",
                        "fontFamily": "'Inter', sans-serif",
                    }),
            hist_bar,
            overview_table,
            html.Hr(style={"margin": "18px 0", "borderColor": "#e5e7eb"}),
            html.H4("Edit Current Condition & Planned Intervention",
                    style={
                        "marginTop": "6px", "textAlign": "center", "color": "#111827",
                        "fontWeight": "700", "fontFamily": "'Inter', sans-serif",
                    }),
            live_bar,
            form_table,

            html.Button("✕ Close Window",
                        id={"type": "t3-close-modal", "index": "main"},
                        n_clicks=0,
                        style={
                            "marginTop": "20px",
                            "background": "linear-gradient(135deg, #ef4444 0%, #dc2626 100%)",
                            "color": "white",
                            "padding": "12px 28px",
                            "border": "none",
                            "borderRadius": "10px",
                            "cursor": "pointer",
                            "fontWeight": "600",
                            "fontSize": "14px",
                            "display": "block",
                            "marginLeft": "auto",
                            "marginRight": "auto",
                            "boxShadow": "0 4px 15px rgba(239, 68, 68, 0.3)",
                            "transition": "all 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
                        }),
        ], style={
            "background": "white",
            "borderRadius": "20px",
            "padding": "28px",
            "width": "90%",
            "maxWidth": "1400px",       # wider
            "maxHeight": "80vh",        # shorter vertically
            "margin": "auto",
            "overflowY": "auto",        # scroll if contents too tall
            "padding": "24px 36px",     # more horizontal padding, slightly less vertical
            "borderRadius": "16px",
            "boxShadow": "0 12px 48px rgba(0,0,0,0.25)",
            "animation": "slideIn 0.3s ease-out",
            "background": "white",
        }),
    ], style={
        "position": "fixed",
        "top": "0",
        "left": "0",
        "width": "100%",
        "height": "100%",
        "backgroundColor": "rgba(0,0,0,0.6)",
        "backdropFilter": "blur(8px)",
        "zIndex": "9999",
        "display": "flex",
        "alignItems": "center",
        "justifyContent": "center",
        "animation": "fadeIn 0.2s ease-out",
        "padding": "16px"
    })

    modal_id = f"modal-{indicator.replace(' ', '_')}"
    return html.Div(modal, id=modal_id)


# ===============================================================
# Live Transform + Live Bar Update
# ===============================================================
@callback(
    Output({"type": "t3-user-form", "context": MATCH}, "data"),
    Output({"type": "live-box", "category": "progress", "context": MATCH}, "style"),
    Output({"type": "live-box", "category": "short", "context": MATCH}, "style"),
    Output({"type": "live-box", "category": "mid", "context": MATCH}, "style"),
    Output({"type": "live-box", "category": "long", "context": MATCH}, "style"),
    Input({"type": "t3-user-form", "context": MATCH}, "data"),
    prevent_initial_call=True
)
def update_user_form(rows):
    base_style = {
        "width": "24px", "height": "24px", "borderRadius": "8px",
        "border": "2px solid rgba(0,0,0,0.08)", "marginLeft": "8px",
        "boxShadow": "0 2px 4px rgba(0,0,0,0.08)"
    }

    if not ctx.triggered_id or "t3-user-form" not in str(ctx.triggered_id):
        return no_update, no_update, no_update, no_update, no_update
    if not rows:
        st = dict(base_style); st["backgroundColor"] = "#ffffff"
        return no_update, st, st, st, st

    indicator = ctx.triggered_id.get("context") if isinstance(ctx.triggered_id, dict) else "Unknown"
    global shared_df
    if shared_df is None or shared_df.empty:
        st = dict(base_style); st["backgroundColor"] = "#ffffff"
        return no_update, st, st, st, st

    full_indicator_df = shared_df[shared_df["Indicator"] == indicator].copy()
    if full_indicator_df.empty:
        st = dict(base_style); st["backgroundColor"] = "#ffffff"
        return no_update, st, st, st, st

    edited_df = pd.DataFrame(rows)
    df_for_transform = full_indicator_df.copy()

    # Clear historical tokens; we will recompute via transform
    for c in [
        "Self-A-Colors", "Progress-Color", "Short-Color", "Mid-Color", "Long-Color",
        "In progress results", "Short term results", "Mid term results", "Long term results"
    ]:
        if c in df_for_transform.columns:
            df_for_transform[c] = ""

    # Inject only edited Current Condition / Planned Intervention
    if "Sub-indicator" in edited_df.columns:
        for _, edited_row in edited_df.iterrows():
            mask = df_for_transform["Sub-indicator"] == edited_row.get("Sub-indicator", "")
            if mask.any():
                for col in ["Current Condition", "Planned Intervention"]:
                    if col in edited_row:
                        df_for_transform.loc[mask, col] = edited_row[col]

    # Run transformation
    try:
        tr = m_like_transformations(df_for_transform)
    except Exception:
        import traceback; traceback.print_exc()
        st = dict(base_style); st["backgroundColor"] = "#ffffff"
        return no_update, st, st, st, st

    color_cols = ["Self-A-Colors", "Progress-Color", "Short-Color", "Mid-Color", "Long-Color"]
    id_cols = ["Sub-indicator", "Checklist Questions", "Current Condition", "Planned Intervention"]
    df_output = edited_df.copy()

    # Assign raw color tokens for edited rows
    if "Sub-indicator" in tr.columns:
        for _, row in edited_df.iterrows():
            sub_ind = row.get("Sub-indicator", "")
            if sub_ind in tr["Sub-indicator"].values:
                for c in color_cols:
                    if c in tr.columns and c in df_output.columns:
                        val = tr.loc[tr["Sub-indicator"] == sub_ind, c].values[0]
                        df_output.loc[df_output["Sub-indicator"] == sub_ind, c] = val

    # Convert tokens to HTML boxes (if not already)
    for c in color_cols:
        if c in df_output.columns:
            df_output[c] = df_output[c].apply(
                lambda v: v if (isinstance(v, str) and v.strip().startswith("<div"))
                else f"<div style='text-align:center;'>{color_to_css(v)}</div>"
            )

    # Build live bar styles from aggregated indicator-level results
    phase_cols = {
        "progress": "In progress results",
        "short": "Short term results",
        "mid": "Mid term results",
        "long": "Long term results"
    }
    styles = []
    for _, col in phase_cols.items():
        bg = "#ffffff"
        if col in tr.columns and tr[col].notna().any():
            bg = name_to_hex(tr[col].dropna().iloc[0])
        st = dict(base_style); st["backgroundColor"] = bg
        styles.append(st)

    output_cols = [c for c in (id_cols + color_cols) if c in df_output.columns]
    return df_output[output_cols].to_dict("records"), *styles
