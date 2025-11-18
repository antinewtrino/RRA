#!/usr/bin/env python
# coding: utf-8

# ===============================================================
# TAB 7 — CONTEXT ASSESSMENT TABLE (Modern Grayish Theme)
# Matches Tabs 1–2 visuals while preserving logic
# ===============================================================

from dash import html, dash_table, dcc, Input, Output, State, callback
import pandas as pd
import os

shared_df = None


def layout(df):
    # -----------------------------------------------------------
    # Load Excel file
    # -----------------------------------------------------------
    script_dir = os.path.dirname(__file__)
    source_file = os.path.join(script_dir, "context.xlsx")

    if os.path.exists(source_file):
        print(f"✅ Loading context.xlsx from: {source_file}")
        try:
            df_context = pd.read_excel(source_file)
        except Exception as e:
            print(f"⚠️ Error reading context.xlsx: {e}")
            df_context = pd.DataFrame()
    else:
        print(f"⚠️ context.xlsx not found in {script_dir}.")
        df_context = pd.DataFrame()

    # -----------------------------------------------------------
    # Normalize columns & ensure expected structure
    # -----------------------------------------------------------
    df_context.columns = [c.strip().lower().replace("_", " ") for c in df_context.columns]
    expected_cols = [
        "category", "indicator", "indicator description",
        "grading definition", "assessment",
        "output - alert", "output - feedback"
    ]
    for col in expected_cols:
        if col not in df_context.columns:
            df_context[col] = ""

    df_context = df_context[expected_cols].fillna("")

    # Collapse repeated categories
    last_cat = None
    cat_display = []
    for cat in df_context["category"]:
        cat_display.append("" if cat == last_cat else cat)
        last_cat = cat
    df_context["category_display"] = cat_display

    # -----------------------------------------------------------
    # Dropdown options
    # -----------------------------------------------------------
    assessment_options = [
        {"label": "Red", "value": "Red"},
        {"label": "Yellow", "value": "Yellow"},
        {"label": "Green", "value": "Green"},
    ]

    # -----------------------------------------------------------
    # Layout
    # -----------------------------------------------------------
    return html.Div([
        # ---------------- HEADER ----------------
        html.Div([
            html.H3(
                "Contextual Factors Summary",
                style={
                    "textAlign": "center",
                    "marginBottom": "10px",
                    "fontWeight": "800",
                    "fontSize": "clamp(22px, 4vw, 32px)",
                    "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                    "WebkitBackgroundClip": "text",
                    "WebkitTextFillColor": "transparent",
                    "backgroundClip": "text",
                    "fontFamily": "'Inter', sans-serif",
                },
            ),
            html.Div([
                html.P(
                    "This tab covers contextual elements of relevance to support your interpretation of the RRA results. "
                    "Compile it based on the most recent risk assessment, or with the security focal point for the area.",
                    style={"marginBottom": "10px"}
                ),
                html.P(
                    "The categories covered are: Physical exposure to local hazards, Health population and services, "
                    "Local stability, Health system status, and Relationship with ICRC and partners.",
                    style={"marginBottom": "10px"}
                ),
                html.P(
                    "To compile it: assess the item (indicator) using the color-coded options in Assessment "
                    "(Red, Yellow, Green) based on their definitions in Output - Alert. Review the resulting Feedback "
                    "and Alerts when drafting your program plan and priority interventions.",
                    style={"marginBottom": "0px"}
                ),
            ], style={
                "textAlign": "center",
                "color": "#64748b",
                "fontSize": "15px",
                "marginBottom": "25px",
                "maxWidth": "900px",
                "marginLeft": "auto",
                "marginRight": "auto",
                "lineHeight": "1.6",
                "fontFamily": "'Inter', sans-serif",
                "fontWeight": "500",
            }),
        ], style={
            "background": "rgba(248, 250, 252, 0.7)",
            "backdropFilter": "blur(12px)",
            "padding": "30px 20px",
            "borderRadius": "16px",
            "marginBottom": "24px",
            "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
            "border": "1px solid rgba(226,232,240,0.6)",
        }),

        # ---------------- TABLE-----------------------
    dash_table.DataTable(
        id="context-table",
        data=df_context.to_dict("records"),
        columns=[
            {"name": "Category", "id": "category_display", "editable": False},
            {"name": "Indicator", "id": "indicator", "editable": True},
            {"name": "Indicator Description", "id": "indicator description", "editable": True},
            {"name": "Grading Definition", "id": "grading definition", "editable": True},
            {"name": "Assessment**", "id": "assessment", "presentation": "dropdown"},
            {"name": "Output - Alert", "id": "output - alert", "editable": False},
            {"name": "Output - Feedback", "id": "output - feedback", "editable": True},
        ],
        dropdown={"assessment": {"options": assessment_options}},
        editable=True,
        filter_action="native",
        sort_action="native",
        page_size=len(df_context),
        persistence=True,
        persistence_type="session",
        persisted_props=["data"],

        css=[
            {"selector": ".dash-spreadsheet-container", "rule": "overflow: visible !important;"},
            {"selector": ".dash-spreadsheet-inner table", "rule": "overflow: visible !important;"},
            {"selector": ".dash-cell div", "rule": "overflow: visible !important;"},
            {"selector": ".Select-menu-outer", "rule": (
                "z-index: 9999 !important;"
                "position: absolute !important;"
                "background: #ffffff !important;"
                "box-shadow: 0 8px 24px rgba(15,23,42,0.12) !important;"
                "border-radius: 10px !important;"
                "border: 1px solid #e2e8f0 !important;"
                "max-height: 250px !important;"
                "overflow-y: auto !important;"
            )},
                # ✅ Force dropdown text color to black
            {"selector": ".Select-option", "rule": "color: #000000 !important;"},
            {"selector": ".Select-value-label", "rule": "color: #000000 !important;"},
        ],

        style_table={
            "overflowX": "auto",
            "borderRadius": "12px",
            "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
            "border": "none",
            "overflowY": "visible",  # important to let dropdown overflow
        },
        style_header={
                "backgroundColor": "#475569",
                "fontWeight": "700",
                "color": "white",
                "fontSize": 14,
                "letterSpacing": "0.5px",
                "textTransform": "uppercase",
                "padding": "14px",
                "border": "none",
                "fontFamily": "'Inter', sans-serif",
            },
            style_cell={
                "fontFamily": "'Inter', sans-serif",
                "fontSize": 13,
                "padding": "12px 14px",
                "textAlign": "left",
                "whiteSpace": "normal",
                "height": "auto",
                "border": "none",
                "borderBottom": "1px solid #f1f5f9",
            },
            style_data={
                "backgroundColor": "#ffffff",
            },
            style_data_conditional=[
                {
                    "if": {"row_index": "odd"},
                    "backgroundColor": "#f8fafc"
                },
                {
                    "if": {"filter_query": "{assessment} = 'Red'"},
                    "backgroundColor": "#fee2e2",
                    "color": "#991b1b",
                    "fontWeight": "700"
                },
                {
                    "if": {"filter_query": "{assessment} = 'Yellow'"},
                    "backgroundColor": "#fef9c3",
                    "color": "#92400e",
                    "fontWeight": "700"
                },
                {
                    "if": {"filter_query": "{assessment} = 'Green'"},
                    "backgroundColor": "#dcfce7",
                    "color": "#166534",
                    "fontWeight": "700"
                },
                {
                    "if": {"column_id": "category_display"},
                    "fontWeight": "700",
                    "color": "#1e293b",
                    "backgroundColor": "#f1f5f9"
                },
                {
                    "if": {"state": "active"},
                    "backgroundColor": "rgba(71,85,105,0.08)",
                    "border": "none"
                },
            ],
        ),

        html.Div(
            [
                html.Span("💡", style={"marginRight": "6px"}),
                "Use the Assessment dropdown to classify context indicators (Red / Yellow / Green)."
            ],
            style={
                "fontSize": "13px",
                "color": "#64748b",
                "textAlign": "center",
                "fontStyle": "italic",
                "padding": "8px",
                "background": "rgba(71,85,105,0.05)",
                "borderRadius": "8px",
                "display": "inline-block",
                "margin": "20px auto 0",
                "fontFamily": "'Inter', sans-serif",
            }
        ),
    ], style={
        "background": "transparent",
        "padding": "25px 30px"
    })


# ===============================================================
# CALLBACK — Auto-update "output - alert" when Assessment changes
# ===============================================================
@callback(
    Output("context-table", "data"),
    Input("context-table", "data_timestamp"),
    State("context-table", "data"),
    prevent_initial_call=True
)
def update_alert(_, rows):
    updated = []
    for r in rows:
        assess = r.get("assessment", "")
        indicator = r.get("indicator", "")
        if assess == "Red":
            r["output - alert"] = f"ALERT for indicator: {indicator}"
        elif assess == "Yellow":
            r["output - alert"] = f"Caution for indicator: {indicator}"
        else:
            r["output - alert"] = ""
        updated.append(r)
    return updated
