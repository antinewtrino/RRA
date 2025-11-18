#!/usr/bin/env python
# coding: utf-8

from dash import html, dcc, dash_table, Input, Output, State, callback, ctx
from dash.exceptions import PreventUpdate
import pandas as pd
import math
import plotly.graph_objects as go

# ===============================================================
# SHARED DATA REFERENCE (linked from app.py)
# ===============================================================
shared_df = None
shared_df_filtered = None

# ===============================================================
# Helper: color → CSS box with modern styling
# ===============================================================
def color_to_css(val):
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


# ===============================================================
# Modern Grayish Layout with Enhanced Styling
# ===============================================================
def layout(df):
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    if "RESULTS" not in df.columns:
        df["RESULTS"] = None

    df["Results_Box"] = df["RESULTS"].apply(color_to_css)
    init_data = df[["Department", "Indicator", "Results_Box"]].drop_duplicates().to_dict("records")

    return html.Div([
        # Modern Header Section
        html.Div([
            html.H3(
                "Current Assessment Summary",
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
                "Review department-level performance and qualitative indicator results",
                style={
                    "textAlign": "center",
                    "color": "#64748b",
                    "fontSize": "15px",
                    "marginBottom": "25px",
                    "fontWeight": "500",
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

        # ---------------- MODERN GRAYISH FILTERS ----------------
        html.Div([
            html.Div([
                # Department Filter
                html.Div([
                    html.Label("Department", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px"
                    }),
                    dcc.Dropdown(
                        id="t1-dept",
                        options=[{"label": d, "value": d} for d in sorted(df["Department"].dropna().unique())],
                        multi=True,
                        placeholder="Select departments...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "1", "minWidth": "200px", "marginRight": "12px"}),

                # Year Filter
                html.Div([
                    html.Label("Year", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px"
                    }),
                    dcc.Dropdown(
                        id="t1-year",
                        options=[{"label": y, "value": y} for y in sorted(df["Year"].dropna().unique())],
                        multi=True,
                        placeholder="Select years...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "130px", "marginRight": "12px"}),

                # Quarter Filter
                html.Div([
                    html.Label("Quarter", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px"
                    }),
                    dcc.Dropdown(
                        id="t1-quarter",
                        options=[{"label": q, "value": q} for q in sorted(df["Quarter"].dropna().unique())],
                        multi=True,
                        placeholder="Select quarters...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "130px", "marginRight": "12px"}),

                # Month Filter
                html.Div([
                    html.Label("Month", style={
                        "fontWeight": "600",
                        "color": "#1e293b",
                        "fontSize": "13px",
                        "marginBottom": "6px",
                        "display": "block",
                        "letterSpacing": "0.3px"
                    }),
                    dcc.Dropdown(
                        id="t1-month",
                        options=[{"label": m, "value": m} for m in sorted(df["Month"].dropna().unique())],
                        multi=True,
                        placeholder="Select months...",
                        style={"borderRadius": "10px"}
                    )
                ], style={"flex": "0.7", "minWidth": "130px", "marginRight": "12px"}),

                # Reset Button
                html.Div([
                    html.Button(
                        "✕",
                        id="t1-reset-filters",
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
        ], style={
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

        # ---------------- MODERN SUMMARY TABLE ----------------
        html.Div([
            dash_table.DataTable(
                id="t1-summary-table",
                columns=[
                    {"name": "Department", "id": "Department"},
                    {"name": "Indicator", "id": "Indicator"},
                    {"name": "Results", "id": "Results_Box", "presentation": "markdown"},
                ],
                data=init_data,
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
                    {
                        "if": {"row_index": "odd"},
                        "backgroundColor": "#f8fafc"
                    },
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
            "marginBottom": "12px"
        }),

        html.Div([
            html.Span("💡", style={"marginRight": "6px"}),
            "Click any Indicator or Result cell to view detailed overview"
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
            "marginBottom": "30px"
        }),

        html.Div(id="t1-modal-container"),

        # Divider
        html.Div(style={
            "height": "2px",
            "background": "linear-gradient(90deg, transparent, #64748b, transparent)",
            "margin": "40px 0",
            "opacity": "0.3"
        }),

        # ---------------- MODERN INFOCARD SECTION ----------------
        html.Div([
            html.H3(
                "Department InfoCard",
                style={
                    "textAlign": "center",
                    "marginBottom": "20px",
                    "fontWeight": "800",
                    "fontSize": "clamp(20px, 3.5vw, 28px)",
                    "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                    "WebkitBackgroundClip": "text",
                    "WebkitTextFillColor": "transparent",
                    "backgroundClip": "text",
                    "fontFamily": "'Inter', sans-serif",
                }
            ),
        ], style={
            "marginTop": "30px",
            "marginBottom": "20px"
        }),

        html.Div([
            html.Div([
                html.Label("Department", style={
                    "fontWeight": "600",
                    "color": "#1e293b",
                    "fontSize": "13px",
                    "marginBottom": "6px",
                    "display": "block",
                    "letterSpacing": "0.3px"
                }),
                dcc.Dropdown(
                    id="infocard-dept",
                    options=[{"label": d, "value": d}
                             for d in sorted(df["Department"].dropna().unique())],
                    multi=False,
                    placeholder="Select Department",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "1", "minWidth": "200px", "marginRight": "12px"}),

            html.Div([
                html.Label("Year", style={
                    "fontWeight": "600",
                    "color": "#1e293b",
                    "fontSize": "13px",
                    "marginBottom": "6px",
                    "display": "block",
                    "letterSpacing": "0.3px"
                }),
                dcc.Dropdown(
                    id="infocard-year",
                    options=[{"label": y, "value": y}
                             for y in sorted(df["Year"].dropna().unique())],
                    multi=False,
                    placeholder="Select Year",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "0.6", "minWidth": "130px", "marginRight": "12px"}),

            html.Div([
                html.Label("Quarter", style={
                    "fontWeight": "600",
                    "color": "#1e293b",
                    "fontSize": "13px",
                    "marginBottom": "6px",
                    "display": "block",
                    "letterSpacing": "0.3px"
                }),
                dcc.Dropdown(
                    id="infocard-quarter",
                    options=[{"label": q, "value": q}
                             for q in sorted(df["Quarter"].dropna().unique())],
                    multi=False,
                    placeholder="Select Quarter",
                    style={"borderRadius": "10px"}
                )
            ], style={"flex": "0.6", "minWidth": "130px"}),
        ], style={
            "display": "flex",
            "flexWrap": "wrap",
            "gap": "12px",
            "background": "rgba(248, 250, 252, 0.8)",
            "backdropFilter": "blur(12px)",
            "padding": "20px",
            "borderRadius": "16px",
            "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
            "marginBottom": "20px",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
        }),

        html.Div(id="t1-infocard")
    ], style={
        "padding": "20px 30px",
        "background": "transparent"
    })

# ===============================================================
# Reset Filters Callback
# ===============================================================
@callback(
    Output("t1-dept", "value"),
    Output("t1-year", "value"),
    Output("t1-quarter", "value"),
    Output("t1-month", "value"),
    Input("t1-reset-filters", "n_clicks"),
    prevent_initial_call=True
)
def reset_filters(n_clicks):
    if n_clicks:
        return None, None, None, None
    raise PreventUpdate

# ===============================================================
# Summary Filter Callback
# ===============================================================
@callback(
    Output("t1-summary-table", "data"),
    Input("t1-dept", "value"),
    Input("t1-year", "value"),
    Input("t1-quarter", "value"),
    Input("t1-month", "value"),
    prevent_initial_call=False
)
def update_summary_table(dept, year, quarter, month):
    global shared_df, shared_df_filtered
    if shared_df is None or shared_df.empty:
        shared_df_filtered = pd.DataFrame()
        return []

    dff = shared_df.copy()
    dff.columns = [c.strip() for c in dff.columns]

    if dept:
        dff = dff[dff["Department"].isin(dept)]
    if year:
        dff = dff[dff["Year"].isin(year)]
    if quarter:
        dff = dff[dff["Quarter"].isin(quarter)]
    if month:
        dff = dff[dff["Month"].isin(month)]

    if dff.empty:
        shared_df_filtered = pd.DataFrame()
        return []

    shared_df_filtered = dff.copy()

    dff["Results_Box"] = dff["RESULTS"].apply(color_to_css)
    dff = dff[["Department", "Indicator", "Results_Box"]].drop_duplicates()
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
# Modern Modal Callback
# ===============================================================
@callback(
    Output("t1-modal-container", "children"),
    Input("t1-summary-table", "active_cell"),
    State("t1-summary-table", "data"),
    prevent_initial_call=True,
)
def open_overview(active_cell, rows):
    if not active_cell:
        raise PreventUpdate

    row = rows[active_cell["row"]]
    indicator = row["Indicator"]

    global shared_df
    dff = shared_df[shared_df["Indicator"] == indicator].copy()
    if dff.empty:
        raise PreventUpdate

    dff["SelfA_Box"] = dff["Self-A-Colors"].apply(color_to_css)

    table = dash_table.DataTable(
        columns=[
            {"name": "Sub-indicator", "id": "Sub-indicator"},
            {"name": "Checklist Questions", "id": "Checklist Questions"},
            {"name": "Current Results", "id": "SelfA_Box", "presentation": "markdown"},
        ],
        data=dff[["Sub-indicator", "Checklist Questions", "SelfA_Box"]].to_dict("records"),
        style_table={
            "borderRadius": "12px",
            "overflow": "hidden",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.08)",
        },
        style_cell={
            "fontSize": 13,
            "whiteSpace": "normal",
            "textAlign": "left",
            "padding": "12px 16px",
            "fontFamily": "'Inter', sans-serif",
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
        style_data={
            "backgroundColor": "#ffffff",
        },
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": "#f8fafc"}
        ],
        markdown_options={"html": True},
    )

    modal = html.Div([
        html.Div([
            html.H3(f"Detailed Overview — {indicator}",
                    style={
                        "marginBottom": "20px",
                        "textAlign": "center",
                        "fontWeight": "800",
                        "fontSize": "24px",
                        "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                        "WebkitBackgroundClip": "text",
                        "WebkitTextFillColor": "transparent",
                        "backgroundClip": "text",
                        "fontFamily": "'Inter', sans-serif",
                    }),

            table,

            html.Button(
                "✕ Close",
                id="close-modal",
                n_clicks=0,
                style={
                    "marginTop": "20px",
                    "background": "linear-gradient(135deg, #ef4444 0%, #dc2626 100%)",
                    "color": "white",
                    "padding": "12px 32px",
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
                },
            ),
        ], style={
            "background": "white",
            "borderRadius": "20px",
            "padding": "35px",
            "width": "90%",
            "maxWidth": "1000px",
            "margin": "auto",
            "boxShadow": "0 20px 60px rgba(0,0,0,0.3)",
            "animation": "slideIn 0.3s ease-out",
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
    })
    return modal


@callback(
    Output("t1-modal-container", "children", allow_duplicate=True),
    Input("close-modal", "n_clicks"),
    prevent_initial_call=True,
)
def close_overview(n_clicks):
    if not n_clicks:
        raise PreventUpdate
    return None


# ===============================================================
# Modern InfoCard Callback
# ===============================================================
@callback(
    Output("t1-infocard", "children"),
    Input("infocard-dept", "value"),
    Input("infocard-year", "value"),
    Input("infocard-quarter", "value"),
    prevent_initial_call=False,
)
def update_infocard(dept, year, quarter):
    global shared_df
    if shared_df is None or shared_df.empty:
        return html.Div(
            "⚠️ No data loaded",
            style={
                "color": "#64748b",
                "textAlign": "center",
                "padding": "20px",
                "fontStyle": "italic"
            }
        )

    dff = shared_df.copy()

    if not dept:
        return html.Div(
            "💡 Select filters above to view InfoCard",
            style={
                "color": "#64748b",
                "textAlign": "center",
                "padding": "20px",
                "fontStyle": "italic"
            }
        )

    dff = dff[dff["Department"] == dept]
    if year:
        dff = dff[dff["Year"] == year]
    if quarter:
        dff = dff[dff["Quarter"] == quarter]

    if dff.empty:
        return html.Div(
            "No InfoCard data found for selected filters",
            style={
                "color": "#64748b",
                "textAlign": "center",
                "padding": "20px",
                "fontStyle": "italic"
            }
        )

    row = dff.iloc[0]
    fields = [
        ("Health Infrastructure Facility", row.get("Health Infrastructure Facility")),
        ("Assessment Scope", row.get("Assessment Scope (complete / EPAR)")),
        ("Evaluator InfoCard", row.get("Evaluator_InfoCard")),
        ("ICRC-Health Evaluator", row.get("ICRC-Health evaluator / Medical evaluator")),
        ("ICRC-WatHab Evaluator", row.get("ICRC-WatHab evaluator / Engineering evaluator")),
        ("Key Informant", row.get("Key Informant In Health Facility")),
        ("Support Document", row.get("Support Document")),
        ("Department Visit", row.get("Visit of the Department (Yes, No)")),
        ("Additional Notes", row.get("Additional Notes")),
    ]

    return html.Div([
        html.Table([
            html.Tbody([
                html.Tr([
                    html.Td(f"{label}", style={
                        "fontWeight": "700",
                        "padding": "14px 18px",
                        "backgroundColor": "#f8fafc",
                        "color": "#1e293b",
                        "width": "35%",
                        "borderBottom": "1px solid #e2e8f0",
                        "fontSize": "13px",
                        "letterSpacing": "0.3px"
                    }),
                    html.Td(str(value) if pd.notna(value) else "—",
                            style={
                                "padding": "14px 18px",
                                "backgroundColor": "#ffffff",
                                "color": "#475569",
                                "borderBottom": "1px solid #e2e8f0",
                                "fontSize": "13px"
                            })
                ]) for label, value in fields
            ])
        ], style={
            "borderCollapse": "collapse",
            "width": "100%",
            "borderRadius": "12px",
            "overflow": "hidden",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.05)"
        }),
    ], style={
        "marginTop": "20px",
        "background": "white",
        "borderRadius": "16px",
        "padding": "20px",
        "boxShadow": "0 4px 20px rgba(0,0,0,0.08)",
        "border": "1px solid rgba(226, 232, 240, 0.6)",
    })


# ===============================================================
# Export Figure Generator (Enhanced with Grayish Theme)
# ===============================================================
def get_figures(df=None, rows_per_group=10):
    """
    Return multiple modern table figures for PDF export with color coding.
    """
    global shared_df_filtered

    # ✅ Use the most recently filtered version if no df provided
    if df is None or df.empty:
        if shared_df_filtered is not None and not shared_df_filtered.empty:
            print(f"[tab1_current] get_figures using shared_df_filtered ({len(shared_df_filtered)} rows)")
            df = shared_df_filtered.copy()
        else:
            print("⚠️ get_figures: no data provided or shared_df_filtered empty")
            return []

    figs = []
    print(f"✅ get_figures processing {len(df)} rows")
    
    cols = [c for c in df.columns if c in [
        "Department", "Indicator", "Sub-indicator", "RESULTS",
        "In progress results", "Short term results",
        "Mid term results", "Long term results"
    ]]
    
    print(f"✅ Found {len(cols)} columns: {cols}")
    
    if not cols:
        print("⚠️ No valid columns found for export")
        return []
    
    df_display = df[cols].drop_duplicates().reset_index(drop=True)
    print(f"✅ Display data has {len(df_display)} unique rows")
    
    if df_display.empty:
        print("⚠️ No display data after filtering")
        return []
    
    def get_color(val):
        """Modern color mapping"""
        val_str = str(val).strip().lower()
        colors = {
            "green": "#10b981",
            "yellow": "#fbbf24",
            "red": "#ef4444",
            "lightred": "#fca5a5",
        }
        return colors.get(val_str, "#e5e7eb")
    
    result_cols = ["RESULTS", "In progress results", "Short term results", 
                   "Mid term results", "Long term results"]
    
    total_groups = math.ceil(len(df_display) / rows_per_group)
    print(f"✅ Creating {total_groups} table groups")
    
    for i in range(total_groups):
        subset = df_display.iloc[i * rows_per_group:(i + 1) * rows_per_group].copy()
        num_rows = len(subset)
        print(f"  Group {i+1}/{total_groups}: {num_rows} rows")
        
        # Hide repetitive values
        if "Department" in subset.columns:
            last_dept = None
            for idx in subset.index:
                current = subset.loc[idx, "Department"]
                if current == last_dept:
                    subset.loc[idx, "Department"] = ""
                else:
                    last_dept = current
        
        if "Indicator" in subset.columns:
            last_indicator = None
            for idx in subset.index:
                current = subset.loc[idx, "Indicator"]
                if current == last_indicator:
                    subset.loc[idx, "Indicator"] = ""
                else:
                    last_indicator = current
        
        # Create cell colors
        cell_colors = []
        cell_values = []
        
        for col in subset.columns:
            if col in result_cols:
                colors = [get_color(val) for val in subset[col]]
                cell_colors.append(colors)
                cell_values.append([""] * len(subset))
            else:
                cell_colors.append(["#ffffff"] * len(subset))
                cell_values.append(subset[col].astype(str).tolist())
        
        row_height = 35
        header_height = 45
        title_space = 60
        margins = 80
        
        calculated_height = title_space + header_height + (num_rows * row_height) + margins
        
        # ✅ COMPLETE THE FIGURE CREATION
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=[f"<b>{col}</b>" for col in subset.columns],
                fill_color='#475569',
                align='center',
                font=dict(size=12, color='white', family='Inter'),
                height=header_height
            ),
            cells=dict(
                values=cell_values,
                fill_color=cell_colors,
                align='center',
                font=dict(size=11, color='#1e293b', family='Inter'),
                height=row_height
            )
        )])
        
        fig.update_layout(
            title=dict(
                text=f"Current Assessment Summary (Part {i+1}/{total_groups})",
                font=dict(size=16, color='#1e293b', family='Inter'),
                x=0.5,
                xanchor='center'
            ),
            width=1100,
            height=calculated_height,
            margin=dict(l=40, r=40, t=title_space, b=40)
        )
        
        figs.append(fig)
        print(f"  ✅ Created figure {i+1}")
    
    print(f"✅ Returning {len(figs)} figures")
    return figs
