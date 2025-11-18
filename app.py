# ===============================================================
#  RRA DASHBOARD — EXE-READY VERSION
# ===============================================================
import dash
import os, sys, traceback
from datetime import datetime
import pandas as pd
from dash import Dash, html, dcc, Input, Output, State
import plotly
from dash.exceptions import PreventUpdate
import time
import atexit
from pathlib import Path
import signal
import weakref
import subprocess
import functools

# ===============================================================
#  PORTABLE ROOT (Python + Jupyter + PyInstaller EXE)
# ===============================================================

# Detect PyInstaller bundle
if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    # Running as compiled EXE
    PROJECT_ROOT = Path(sys._MEIPASS)
    IS_EXE = True
else:
    # Running as script
    try:
        PROJECT_ROOT = Path(__file__).resolve().parent
    except NameError:
        PROJECT_ROOT = Path.cwd()
    IS_EXE = False

# Project structure (consistent everywhere)
DATABASE_DIR   = PROJECT_ROOT / "Database"
TABS_FOLDER    = DATABASE_DIR / "tabs"
EXPORTS_FOLDER = PROJECT_ROOT / "Exports"
USER_FORMS     = PROJECT_ROOT / "User Forms"

# Create missing dirs
for folder in (DATABASE_DIR, TABS_FOLDER, EXPORTS_FOLDER, USER_FORMS):
    folder.mkdir(exist_ok=True)

# Logging
LOG_PATH = PROJECT_ROOT / "run_stdout2.txt"

# ===============================================================
#  LOGGING
# ===============================================================
def _log_write(line: str):
    ts = datetime.now().strftime("[%Y-%m-%d %H:%M:%S] ")
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(ts + line + "\n")
    except Exception as e:
        pass  # Fail silently if logging fails
    print(ts + line)

# Initial log header
try:
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=" * 110 + "\n")
        f.write(f"▶️ RRA Dashboard started at {datetime.now()}\n")
        f.write(f"Root: {PROJECT_ROOT}\n")
        f.write(f"Running as EXE: {IS_EXE}\n")
        f.write("=" * 110 + "\n\n")
except Exception as e:
    print(f"Warning: Could not initialize log file: {e}")

_log_write("✅ Logging initialized.")

# ===============================================================
#  SAFE CALLBACK DECORATOR
# ===============================================================
def safe_callback(default_return=None, suppress=True):
    """
    Decorator to wrap Dash callbacks safely.
    Logs exceptions cleanly in run_stdout2.txt instead of crashing Dash.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except PreventUpdate:
                raise
            except Exception as e:
                _log_write(f"[safe_callback error in {func.__name__}] {e}")
                traceback.print_exc()
                if suppress:
                    raise PreventUpdate
                return default_return
        return wrapper
    return decorator

# ===============================================================
#  DATABASE LOADING
# ===============================================================

def pick_db_folder():
    """Locate Database folder"""
    for name in ("Database", "DataBase"):
        path = PROJECT_ROOT / name
        if path.is_dir():
            return path
    # If missing, create it
    new_path = PROJECT_ROOT / "Database"
    new_path.mkdir(exist_ok=True)
    return new_path

DB_FOLDER = pick_db_folder()
_log_write(f"📁 Using Database folder: {DB_FOLDER}")

ETL_SCRIPT = TABS_FOLDER / "RRA_DB.py"
csv_path = TABS_FOLDER / "merged.csv"

df = pd.DataFrame()
data_message = None

# ===============================================================
#  RUN ETL AT STARTUP
# ===============================================================
def run_etl():
    """Execute ETL script to generate merged.csv"""
    global data_message
    
    try:
        if not ETL_SCRIPT.exists():
            msg = f"⚠️ ETL script not found at: {ETL_SCRIPT}"
            _log_write(msg)
            data_message = msg
            return False

        _log_write(f"▶️ Running ETL script: {ETL_SCRIPT}")

        # Determine Python executable
        if IS_EXE:
            # When bundled, use sys.executable (points to the EXE itself)
            python_exe = sys.executable
        else:
            python_exe = sys.executable

        result = subprocess.run(
            [
                python_exe,
                str(ETL_SCRIPT),
                "--folder", str(USER_FORMS),
                "--out-csv", str(TABS_FOLDER / "merged.csv"),
                "--out-db", str(TABS_FOLDER / "merged.sqlite"),
                "--table", "merged",
                "--recursive"
            ],
            check=True,
            text=True,
            capture_output=True,
            timeout=300  # 5 minute timeout
        )

        _log_write("✅ ETL completed successfully.")
        if result.stdout:
            _log_write(f"ETL OUTPUT:\n{result.stdout}")
        return True

    except subprocess.TimeoutExpired:
        msg = "❌ ETL timed out after 5 minutes"
        _log_write(msg)
        data_message = msg
        return False
    except subprocess.CalledProcessError as e:
        msg = f"❌ ETL failed with exit code {e.returncode}"
        _log_write(msg)
        if e.stdout:
            _log_write(f"STDOUT: {e.stdout}")
        if e.stderr:
            _log_write(f"STDERR: {e.stderr}")
        data_message = msg
        return False
    except Exception as e:
        msg = f"❌ ETL error: {e}"
        _log_write(msg)
        traceback.print_exc()
        data_message = msg
        return False

# Run ETL at startup
etl_success = run_etl()

# ===============================================================
#  LOAD MERGED.CSV
# ===============================================================
if etl_success and csv_path.exists():
    try:
        df = pd.read_csv(
            csv_path,
            encoding="utf-8-sig",
            low_memory=False,
            encoding_errors="replace"
        )
        _log_write(f"✅ Loaded merged.csv | rows={len(df)} cols={len(df.columns)}")
    except Exception as e:
        msg = f"❌ Error reading merged.csv: {e}"
        _log_write(msg)
        traceback.print_exc()
        data_message = msg
else:
    msg = "❌ merged.csv not found after ETL"
    _log_write(msg)
    data_message = msg

# ===============================================================
#  IMPORT DASH TABS
# ===============================================================

# Ensure tabs folder is in path
if str(TABS_FOLDER) not in sys.path:
    sys.path.insert(0, str(TABS_FOLDER))
    _log_write(f"📂 Added tabs folder to path: {TABS_FOLDER}")

def import_tab(name: str):
    """Safely import a tab module if its .py file exists."""
    file = TABS_FOLDER / f"{name}.py"
    if file.exists():
        try:
            import importlib
            # Remove from cache if already imported (for reload scenarios)
            if name in sys.modules:
                del sys.modules[name]
            mod = importlib.import_module(name)
            _log_write(f"✅ Imported {name}")
            return mod
        except Exception as e:
            _log_write(f"❌ Error importing {name}: {e}")
            traceback.print_exc()
            return None
    else:
        _log_write(f"⚠️ Tab file not found: {file}")
        return None

# Import all tabs
tab1 = import_tab("tab1_current")
tab2 = import_tab("tab2_visualization")
tab3 = import_tab("tab3_interventions")
tab4 = import_tab("tab4_historical")
tab5 = import_tab("tab5_alerts")
tab6 = import_tab("tab6_guidelines")
tab7 = import_tab("tab7_context")

_log_write("✅ Tab modules import process completed.")

# Attach shared_df to each module
for mod in (tab1, tab2, tab3, tab4, tab5, tab6, tab7):
    if mod and hasattr(mod, "shared_df"):
        mod.shared_df = df
        _log_write(f"🔗 Linked shared DF to: {mod.__name__}")

# ===============================================================
#  MODERN GRAYISH HEADER
# ===============================================================
def _header():
    return html.Div([
        html.Div([
            html.H1(
                "Rapid Resilience Assessment",
                style={
                    "textAlign": "center",
                    "background": "linear-gradient(135deg, #334155 0%, #64748b 100%)",
                    "WebkitBackgroundClip": "text",
                    "WebkitTextFillColor": "transparent",
                    "backgroundClip": "text",
                    "fontWeight": "800",
                    "fontSize": "clamp(28px, 5vw, 42px)",
                    "marginBottom": "8px",
                    "fontFamily": "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
                    "letterSpacing": "-0.5px",
                },
            ),
            html.Div(
                "Real-time Healthcare Infrastructure Monitoring & Analytics",
                style={
                    "textAlign": "center",
                    "color": "#64748b",
                    "fontSize": "clamp(14px, 2vw, 17px)",
                    "marginBottom": "20px",
                    "fontWeight": "500",
                    "letterSpacing": "0.5px",
                },
            ),
            html.Div(style={
                "width": "80px",
                "height": "3px",
                "margin": "0 auto 20px",
                "background": "linear-gradient(90deg, #cbd5e1, #94a3b8)",
                "borderRadius": "2px",
                "boxShadow": "0 0 12px rgba(148,163,184,0.4)",
            })
        ], style={
            "background": "rgba(255, 255, 255, 0.7)",
            "backdropFilter": "blur(18px)",
            "WebkitBackdropFilter": "blur(18px)",
            "borderRadius": "20px",
            "padding": "40px 20px",
            "boxShadow": "0 6px 18px rgba(0, 0, 0, 0.04)",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
            "marginBottom": "30px",
            "position": "relative",
            "overflow": "hidden",
        })
    ], style={
        "background": "linear-gradient(135deg, #f9fafb 0%, #f3f4f6 100%)",
        "padding": "30px 20px",
        "marginBottom": "0",
    })

# ===============================================================
#  DASH APP CONFIGURATION
# ===============================================================
app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "RRA Dashboard"

# ===============================================================
#  SERVE LOCAL FONTS VIA FLASK
# ===============================================================
from flask import send_from_directory

@app.server.route('/Database/tabs/Font/web/<path:filename>')
def serve_local_fonts(filename):
    """Serve Inter font files"""
    font_dir = TABS_FOLDER / "Font" / "web"
    if font_dir.exists():
        return send_from_directory(font_dir, filename)
    else:
        _log_write(f"⚠️ Font directory not found: {font_dir}")
        return "", 404

# ===============================================================
#  INJECT CUSTOM CSS
# ===============================================================
app.index_string = '''
<!DOCTYPE html>
<html>
<head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    
    <link rel="stylesheet" href="/Database/tabs/Font/web/inter.css">
    
    <style>
        :root {
            font-family: 'Inter', sans-serif;
        }
        
        @supports (font-variation-settings: normal) {
            :root {
                font-family: 'InterVariable', 'Inter', sans-serif;
                font-optical-sizing: auto;
            }
        }
        
        body {
            font-family: 'InterVariable', 'Inter', -apple-system, 'Segoe UI', sans-serif;
            background: linear-gradient(135deg, #f9fafb 0%, #f3f4f6 100%);
            background-attachment: fixed;
            color: #1e293b;
            overflow-x: hidden;
            margin: 0;
            padding: 0;
        }
        
        * {
            box-sizing: border-box;
        }
        
        .tab {
            background: rgba(248, 250, 252, 0.7) !important;
            backdrop-filter: blur(10px);
            border: none !important;
            border-radius: 12px 12px 0 0 !important;
            color: #64748b !important;
            font-weight: 600 !important;
            font-size: 15px !important;
            padding: 14px 24px !important;
            margin-right: 8px !important;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        }
        
        .tab:hover {
            background: rgba(255, 255, 255, 0.95) !important;
            color: #475569 !important;
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(71, 85, 105, 0.15);
        }
        
        .tab--selected {
            background: linear-gradient(135deg, #475569 0%, #64748b 100%) !important;
            color: white !important;
            box-shadow: 0 8px 24px rgba(71, 85, 105, 0.3);
            transform: translateY(-2px);
        }
        
        button {
            background: linear-gradient(135deg, #475569 0%, #64748b 100%) !important;
            border: none !important;
            border-radius: 10px !important;
            color: white !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            padding: 12px 28px !important;
            cursor: pointer !important;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
            box-shadow: 0 4px 15px rgba(71, 85, 105, 0.3);
        }
        
        button:hover {
            transform: translateY(-2px) scale(1.02);
            box-shadow: 0 8px 25px rgba(71, 85, 105, 0.4);
            background: linear-gradient(135deg, #334155 0%, #475569 100%) !important;
        }
        
        .Select-control {
            background: rgba(248, 250, 252, 0.95) !important;
            border: 2px solid transparent !important;
            border-radius: 10px !important;
            transition: all 0.3s ease !important;
        }
        
        .dash-graph {
            border-radius: 16px !important;
            overflow: hidden;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08) !important;
            background: white;
            transition: transform 0.3s ease;
        }
        
        ::-webkit-scrollbar {
            width: 10px;
            height: 10px;
        }
        
        ::-webkit-scrollbar-track {
            background: rgba(248, 250, 252, 0.5);
            border-radius: 10px;
        }
        
        ::-webkit-scrollbar-thumb {
            background: linear-gradient(135deg, #475569 0%, #64748b 100%);
            border-radius: 10px;
        }
    </style>
</head>
<body>
    {%app_entry%}
    <footer>
        {%config%}
        {%scripts%}
        {%renderer%}
    </footer>
</body>
</html>
'''

# ===============================================================
#  GLOBAL DROPDOWN PERSISTENCE
# ===============================================================
def add_persistence_to_dropdowns(layout):
    """Recursively add persistence to all Dropdowns"""
    if isinstance(layout, dcc.Dropdown):
        layout.persistence = True
        layout.persistence_type = "session"
    elif hasattr(layout, "children"):
        children = layout.children
        if isinstance(children, list):
            for c in children:
                add_persistence_to_dropdowns(c)
        elif children:
            add_persistence_to_dropdowns(children)

# ===============================================================
#  BUILD TAB LIST
# ===============================================================
tabs = []
if tab1: tabs.append(dcc.Tab(label="Current Assessment", value="tab1", className="tab"))
if tab2: tabs.append(dcc.Tab(label="Visualization", value="tab2", className="tab"))
if tab3: tabs.append(dcc.Tab(label="Planned Interventions", value="tab3", className="tab"))
if tab7: tabs.append(dcc.Tab(label="Context", value="tab7", className="tab"))
if tab4: tabs.append(dcc.Tab(label="Historical", value="tab4", className="tab"))
if tab5: tabs.append(dcc.Tab(label="Alerts", value="tab5", className="tab"))
if tab6: tabs.append(dcc.Tab(label="Guidelines", value="tab6", className="tab"))

# ===============================================================
#  MAIN LAYOUT
# ===============================================================
app.layout = html.Div([
    _header(),
    
    # Export Panel
    html.Div(
        id="export-panel",
        children=[
            html.Div([
                html.Button(
                    "🔄 Refresh Data",
                    id="reload-data-btn",
                    n_clicks=0,
                    style={
                        "padding": "12px 24px",
                        "marginRight": "auto",
                    },
                ),
                html.Span(
                    id="export-status",
                    style={
                        "display": "inline-block",
                        "color": "#475569",
                        "fontSize": "14px",
                        "fontWeight": "500",
                        "marginRight": "20px",
                        "padding": "8px 16px",
                        "background": "rgba(248, 250, 252, 0.9)",
                        "borderRadius": "8px",
                        "minWidth": "200px",
                    },
                ),
                html.Button(
                    "📄 Convert to PDF",
                    id="export-btn",
                    n_clicks=0,
                ),
            ], style={
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "space-between",
                "gap": "15px",
            }),
            dcc.Interval(id="progress-interval", interval=1000, n_intervals=0),
            dcc.Store(id="reload-ts", data=None),
            dcc.Store(id="export-ts", data=None),
        ],
        style={
            "background": "rgba(248, 250, 252, 0.7)",
            "backdropFilter": "blur(12px)",
            "padding": "16px 40px",
            "borderRadius": "16px",
            "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
            "margin": "0 20px 20px 20px",
            "border": "1px solid rgba(226, 232, 240, 0.6)",
        },
    ),
    
    # Tabs
    html.Div([
        dcc.Tabs(
            id="tabs",
            value="tab1",
            className="tabs",
            children=tabs if tabs else [dcc.Tab(label="No Tabs Found", value="none", className="tab")],
        ),
    ], style={"padding": "0 20px", "marginBottom": "20px"}),
    
    # Tab Content
    html.Div(id="tab-content", style={"padding": "0 20px 20px 20px"}),
    
    # Export Complete Popup
    dcc.ConfirmDialog(
        id="export-complete-popup",
        message="PDF export completed successfully!",
        displayed=False,
    ),
], style={"minHeight": "100vh"})

# ===============================================================
#  CALLBACKS
# ===============================================================

@app.callback(
    Output("export-panel", "style"),
    Input("tabs", "value"),
)
@safe_callback()
def toggle_export_visibility(active_tab):
    base_style = {
        "background": "rgba(248, 250, 252, 0.7)",
        "backdropFilter": "blur(12px)",
        "padding": "16px 40px",
        "borderRadius": "16px",
        "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
        "margin": "0 20px 20px 20px",
        "border": "1px solid rgba(226, 232, 240, 0.6)",
    }
    if active_tab == "tab1":
        return base_style
    return {**base_style, "display": "none"}

@app.callback(
    Output("export-complete-popup", "displayed"),
    Input("export-ts", "data"),
    prevent_initial_call=True
)
def show_export_popup(ts):
    return bool(ts)

# Export callback
from export import export_dashboard, PROGRESS_FILE

@app.callback(
    Output("export-status", "children", allow_duplicate=True),
    Output("export-ts", "data"),
    Input("export-btn", "n_clicks"),
    State("tabs", "value"),
    State("t1-dept", "value"),
    State("t1-year", "value"),
    State("t1-quarter", "value"),
    State("t1-month", "value"),
    prevent_initial_call=True
)
@safe_callback(default_return=("❌ Export error", datetime.now().timestamp()))
def trigger_export(n_clicks, active_tab, dept, year, quarter, month):
    if not n_clicks:
        raise PreventUpdate

    try:
        _log_write(f"[EXPORT] Starting for tab: {active_tab}")
        
        export_df = df.copy()
        if active_tab == "tab1":
            try:
                filtered_df = df.copy()
                if dept:
                    filtered_df = filtered_df[filtered_df["Department"].isin(dept)]
                if year:
                    filtered_df = filtered_df[filtered_df["Year"].isin(year)]
                if quarter:
                    filtered_df = filtered_df[filtered_df["Quarter"].isin(quarter)]
                if month:
                    filtered_df = filtered_df[filtered_df["Month"].isin(month)]
                if hasattr(tab1, 'shared_df_filtered'):
                    tab1.shared_df_filtered = filtered_df.copy()
                export_df = filtered_df
            except Exception as e:
                _log_write(f"[EXPORT] Filter error: {e}")

        elif active_tab == "tab2" and hasattr(tab2, "shared_df_filtered"):
            if tab2.shared_df_filtered is not None and not tab2.shared_df_filtered.empty:
                export_df = tab2.shared_df_filtered.copy()

        if export_df.empty:
            return "⚠️ No data matches filters", datetime.now().timestamp()
        
        pdf_path = export_dashboard(export_df)
        if pdf_path:
            _log_write(f"[EXPORT] Success: {pdf_path}")
            return f"✅ Exported: {os.path.basename(pdf_path)}", datetime.now().timestamp()
        
        return "❌ Export failed", datetime.now().timestamp()

    except Exception as e:
        _log_write(f"[EXPORT] Error: {e}")
        traceback.print_exc()
        return f"❌ Error: {str(e)}", datetime.now().timestamp()

# Reload callback
@app.callback(
    Output("export-status", "children", allow_duplicate=True),
    Output("reload-ts", "data"),
    Output("tabs", "value", allow_duplicate=True),
    Input("reload-data-btn", "n_clicks"),
    State("tabs", "value"),
    prevent_initial_call=True
)
@safe_callback(default_return=("❌ Refresh error", datetime.now().timestamp(), "tab1"))
def reload_data(n_clicks, active_tab):
    global df

    if not n_clicks:
        raise PreventUpdate

    _log_write("🔄 [Reload] Triggered")

    # Run ETL
    if not run_etl():
        return "❌ ETL failed", datetime.now().timestamp(), active_tab

    # Reload CSV
    if not csv_path.exists():
        msg = "❌ merged.csv not created"
        _log_write(msg)
        return msg, datetime.now().timestamp(), active_tab

    try:
        new_df = pd.read_csv(csv_path, encoding="utf-8-sig", low_memory=False)
        df = new_df.copy()
        _log_write(f"✅ Reloaded: {len(df)} rows")

        # Relink to tabs
        for mod in (tab1, tab2, tab3, tab4, tab5, tab6, tab7):
            if mod and hasattr(mod, "shared_df"):
                mod.shared_df = df

        # Clear cache
        if hasattr(app, "_tab_cache"):
            app._tab_cache.clear()

        return f"✅ Refreshed ({len(df)} rows)", datetime.now().timestamp(), active_tab

    except Exception as e:
        msg = f"❌ Load error: {e}"
        _log_write(msg)
        return msg, datetime.now().timestamp(), active_tab

# Clear status messages
@app.callback(
    Output("export-status", "children", allow_duplicate=True),
    Input("progress-interval", "n_intervals"),
    State("reload-ts", "data"),
    State("export-ts", "data"),
    State("export-status", "children"),
    prevent_initial_call=True
)
@safe_callback()
def clear_status(_, reload_ts, export_ts, msg):
    if not msg:
        raise PreventUpdate

    now = datetime.now().timestamp()
    try:
        if reload_ts and (now - float(reload_ts)) > 3.0:
            return ""
        if export_ts and (now - float(export_ts)) > 10.0:
            return ""
    except:
        pass

    raise PreventUpdate

# Progress monitor
@app.callback(
    Output("export-status", "children"),
    Input("progress-interval", "n_intervals"),
)
@safe_callback()
def update_progress(_):
    if not os.path.exists(PROGRESS_FILE):
        raise PreventUpdate

    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            html_content = f.read().strip()

        if not html_content:
            raise PreventUpdate

        return dcc.Markdown(
            html_content,
            dangerously_allow_html=True,
            style={
                "width": "100%",
                "textAlign": "center",
                "padding": "5px",
                "background": "transparent",
            },
        )
    except:
        raise PreventUpdate

# ===============================================================
#  CLEANUP SYSTEM
# ===============================================================
def clean_exports_folder():
    """Delete temporary files"""
    try:
        if not EXPORTS_FOLDER.exists():
            return

        removed = 0
        for file in EXPORTS_FOLDER.iterdir():
            if file.is_dir():
                continue
            if file.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg", ".txt"):
                try:
                    file.unlink()
                    removed += 1
                except:
                    pass

        if removed:
            _log_write(f"🧹 Cleaned {removed} temp files")

    except Exception as e:
        _log_write(f"⚠️ Cleanup error: {e}")

def shutdown_cleanup():
    _log_write("🛑 Shutdown cleanup")
    clean_exports_folder()

# Run cleanup at startup
clean_exports_folder()

# Register cleanup
atexit.register(shutdown_cleanup)

try:
    def signal_cleanup(signum, frame):
        shutdown_cleanup()
        sys.exit(0)

    for sig in ("SIGINT", "SIGTERM"):
        if hasattr(signal, sig):
            signal.signal(getattr(signal, sig), signal_cleanup)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal_cleanup)
except:
    pass



# ===============================================================
#  TAB RENDERING WITH PERSISTENCE
# ===============================================================
@app.callback(Output("tab-content", "children"), Input("tabs", "value"))

def render_tab(val):
    if val == "none":
        return html.Div(" No tab modules were found.", style={"textAlign": "center", "color": "#ef4444"})
    if data_message:
        return html.Div(data_message, style={"textAlign": "center", "color": "#ef4444"})

    try:
        layout_func = {
            "tab1": tab1.layout if tab1 else None,
            "tab2": tab2.layout if tab2 else None,
            "tab3": tab3.layout if tab3 else None,
            "tab4": tab4.layout if tab4 else None,
            "tab5": tab5.layout if tab5 else None,
            "tab6": tab6.layout if tab6 else None,
            "tab7": tab7.layout if tab7 else None,
        }.get(val)

        if layout_func:
            if not hasattr(app, "_tab_cache"):
                app._tab_cache = {}

            if val not in app._tab_cache:
                layout_instance = layout_func(df)
                add_persistence_to_dropdowns(layout_instance)
                app._tab_cache[val] = layout_instance
            return app._tab_cache[val]

    except Exception as e:
        _log_write(f" Exception rendering tab {val}: {e}")
        traceback.print_exc()
        return html.Div(f" Error rendering {val}: {e}", style={"color": "#ef4444"})

    return html.Div(" Tab not found.", style={"textAlign": "center", "color": "#64748b"})

XPORTS_FOLDER = EXPORTS_FOLDER

# ===============================================================
#  AUTO-PORT SELECTION (avoids "Address already in use")
# ===============================================================
def get_free_port(default=8050):
    import socket
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", default))
        sock.close()
        return default
    except:
        return get_free_port(default + 1)


# ===============================================================
#  RUN INLINE IN JUPYTER + LOGGING SERVER ADDRESS
# ===============================================================
port = get_free_port()
ip = "127.0.0.1"   # Dash always binds locally unless changed

# Write into log file + print to console
_log_write(f"🌐 Starting RRA Dashboard server at: http://{ip}:{port}")
_log_write("🛡️  Auto-port detection enabled (no conflicts).")

print("\n" + "="*110)
print(f"🚀 RRA Dashboard running at: http://{ip}:{port}")
print("="*110 + "\n")

# Start the server
app.run(debug=False, port=port)

