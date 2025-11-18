#!/usr/bin/env python
# coding: utf-8

from dash import html, dcc, dash_table, Input, Output, callback
import pandas as pd

# ===============================================================
# SHARED DATA REFERENCE (injected from main app)
# ===============================================================
shared_df = None


# ===============================================================
# LAYOUT
# ===============================================================
def layout(df):
    df = df.copy()
    return html.Div([
        html.H3(
            "Active Alerts Dashboard",
            style={
                "textAlign": "center",
                "marginBottom": "10px",
                "fontWeight": "700",
                "fontSize": "26px",
                "color": "#c0392b"
            },
        ),
        html.Div(
            "Monitor critical alerts and review corresponding mitigation measures by department, year, and quarter.",
            style={
                "textAlign": "center",
                "color": "#5a5a5a",
                "fontSize": "15px",
                "marginBottom": "25px",
            },
        ),

        # ---------------- FILTER PANEL ----------------
        html.Div([
            html.Div([
                html.Label("Department", style={"fontWeight": "600", "color": "#2c3e50"}),
                dcc.Dropdown(
                    id="t5-dept",
                    options=[{"label": d, "value": d} for d in sorted(df["Department"].dropna().unique())],
                    multi=True,
                    placeholder="Select department(s)...",
                )
            ], style={"width": "25%", "display": "inline-block", "paddingRight": "10px"}),

            html.Div([
                html.Label("Year", style={"fontWeight": "600", "color": "#2c3e50"}),
                dcc.Dropdown(
                    id="t5-year",
                    options=[{"label": y, "value": y} for y in sorted(df["Year"].dropna().unique())],
                    multi=True,
                    placeholder="Select year(s)...",
                )
            ], style={"width": "15%", "display": "inline-block", "paddingRight": "10px"}),

            html.Div([
                html.Label("Quarter", style={"fontWeight": "600", "color": "#2c3e50"}),
                dcc.Dropdown(
                    id="t5-quarter",
                    options=[{"label": q, "value": q} for q in sorted(df["Quarter"].dropna().unique())],
                    multi=True,
                    placeholder="Select quarter(s)...",
                )
            ], style={"width": "15%", "display": "inline-block"}),
        ], style={
            "background": "linear-gradient(90deg, #fff5f5, #ffeaea)",
            "padding": "18px",
            "borderRadius": "10px",
            "boxShadow": "0 2px 6px rgba(231,76,60,0.2)",
            "marginBottom": "25px"
        }),

        # ---------------- ALERT COUNTER ----------------
        html.Div(id="t5-alert-count", style={
            "fontSize": "32px",
            "fontWeight": "700",
            "color": "white",
            "backgroundColor": "#e74c3c",
            "padding": "18px",
            "borderRadius": "12px",
            "textAlign": "center",
            "marginBottom": "25px",
            "boxShadow": "0 4px 15px rgba(231,76,60,0.35)"
        }),

        # ---------------- ALERT TABLE ----------------
        html.Div(id="t5-alert-table-container")
    ], style={"padding": "20px 30px", "backgroundColor": "#fdf6f6"})


# ===============================================================
# CALLBACK
# ===============================================================
@callback(
    Output("t5-alert-count", "children"),
    Output("t5-alert-table-container", "children"),
    Input("t5-dept", "value"),
    Input("t5-year", "value"),
    Input("t5-quarter", "value"),
    prevent_initial_call=False
)
def update_alerts(dept, year, quarter):
    """Update alerts based on filters."""
    global shared_df

    if shared_df is None or shared_df.empty:
        return "⚠️ No data loaded.", html.Div("No alerts available.")

    dff = shared_df.copy()

    # ---------- Apply filters ----------
    if dept:
        dff = dff[dff["Department"].isin(dept)]
    if year:
        dff = dff[dff["Year"].isin(year)]
    if quarter:
        dff = dff[dff["Quarter"].isin(quarter)]

    # ---------- Validate required columns ----------
    if "IsAlert" not in dff.columns:
        return "⚠️ Missing column: IsAlert", html.Div("")

    alerts_df = dff[dff["IsAlert"] == True]
    count_alerts = len(alerts_df)

    if alerts_df.empty:
        return "No Active Alerts", html.Div(
            html.Div("Department operating normally.",
                     style={"fontSize": "18px", "color": "#27ae60", "textAlign": "center", "padding": "20px"}),
            style={
                "border": "2px solid #2ecc71",
                "borderRadius": "10px",
                "backgroundColor": "#f2fcf3",
                "boxShadow": "0 2px 10px rgba(46, 204, 113, 0.2)",
                "padding": "15px",
                "textAlign": "center"
            }
        )

    # ---------- Prepare data ----------

    if "new light mitigation" in alerts_df.columns:
        alerts_df = alerts_df.drop(columns=["new light mitigation"])

    # Step 2: Rename mitigation column
    if "light / rapid mitigation measure" in alerts_df.columns:
        alerts_df = alerts_df.rename(columns={
            "light / rapid mitigation measure": "Mitigation Measures"
        })

    # Step 3: Ensure Indicator + Sub-indicator exist
    for col in ["Indicator"]:
        if col not in alerts_df.columns:
            alerts_df[col] = ""

    # Step 4: Final order
    final_cols = [
        "Department",
        "Indicator",

        "Alert",
        "Mitigation Measures"
    ]

    alerts_df = alerts_df[[c for c in final_cols if c in alerts_df.columns]].fillna("")


    # ---------- Hide repeated Department names ----------
    alerts_df = alerts_df.sort_values(["Department", "Alert"]).reset_index(drop=True)
    prev_dept = None
    dept_display = []
    for d in alerts_df["Department"]:
        if d == prev_dept:
            dept_display.append("")
        else:
            dept_display.append(d)
        prev_dept = d
    alerts_df["Department"] = dept_display
    
    
    # ---------- Hide repeated Indicator names ----------
    prev_ind = None
    ind_display = []
    for ind in alerts_df["Indicator"]:
        if ind == prev_ind:
            ind_display.append("")
        else:
            ind_display.append(ind)
        prev_ind = ind

    alerts_df["Indicator"] = ind_display

    # ---------- Styled DataTable ----------
    table = dash_table.DataTable(
        columns=[{"name": c, "id": c, "presentation": "markdown"} for c in alerts_df.columns],
        data=alerts_df.to_dict("records"),
        style_table={
            "overflowX": "auto",
            "border": "none",
            "width": "100%",
        },
        style_cell={
            "fontFamily": "Segoe UI",
            "fontSize": 13,
            "padding": "10px 12px",
            "textAlign": "left",
            "whiteSpace": "normal",
            "height": "auto",
        },
        style_header={
            "backgroundColor": "#ffe5e5",
            "fontWeight": "bold",
            "color": "#a80000",
            "borderBottom": "2px solid #e74c3c",
            "textAlign": "left",
            "fontSize": 14,
            "padding": "10px 12px",
        },
        style_data={
            "borderBottom": "1px solid #f2d7d5",
            "backgroundColor": "#fff",
        },
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": "#fff8f8"},
            {"if": {"column_id": "Department"}, "textAlign": "center", "fontWeight": "600", "color": "#c0392b"},
            {"if": {"column_id": "Alert"},"textAlign": "left","color": "red","fontWeight": "700"},
            {"if": {"column_id": "Mitigation Measures"},"textAlign": "left","width": "40%","color": "#34495e"},

        ],
        style_as_list_view=True,
        page_size=15,
    )

    # ---------- Return Section ----------
    return f"Total Active Alerts: {count_alerts}", html.Div([
        html.H4(
            "️ Alert Details",
            style={
                "color": "#a80000",
                "marginBottom": "10px",
                "fontWeight": "700",
                "textAlign": "left"
            }
        ),
        table
    ], style={
        "border": "2px solid #e74c3c",
        "borderRadius": "10px",
        "padding": "15px",
        "backgroundColor": "#fff",
        "boxShadow": "0 3px 12px rgba(231,76,60,0.25)",
    })
