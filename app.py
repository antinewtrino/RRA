# ===============================================================
#  IMPORTS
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
import psutil
import webbrowser
import urllib.request
import uuid
import platform
import threading
import inspect
import traceback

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

# ===============================================================
# LOG FILE PATH (EXE SAFE)
# ===============================================================
if getattr(sys, 'frozen', False):
    EXE_DIR = Path(sys.executable).resolve().parent
    LOG_PATH = EXE_DIR / "run_stdout2.txt"
else:
    LOG_PATH = PROJECT_ROOT / "run_stdout2.txt"

_log_lock = threading.Lock()   # Thread-safe log writes


def _format_log_line(level: str, message: str):
    """Build a structured log line with timestamp, file, function, and line number."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    frame = inspect.stack()[2]

    filename = Path(frame.filename).name
    function = frame.function
    line = frame.lineno

    return f"[{ts}] [{level}] [{filename}:{function}:{line}] {message}"


def _log_write(message: str, level="INFO", error: Exception = None):
    """Write a structured log line, safe for EXE, safe for Unicode."""
    log_line = _format_log_line(level, message)

    if error:
        tb = traceback.format_exc()
        log_line += f"\n{tb}"

    with _log_lock:
        try:
            with open(LOG_PATH, "a", encoding="utf-8", errors="ignore") as f:
                f.write(log_line + "\n")
        except Exception:
            pass

        # Console output without unicode
        try:
            print(log_line.encode("ascii", "ignore").decode())
        except:
            pass


# ===============================================================
# INITIAL LOG HEADER
# ===============================================================
try:
    with open(LOG_PATH, "w", encoding="utf-8", errors="ignore") as f:
        f.write("=" * 110 + "\n")
        f.write(f"RRA Dashboard started at {datetime.now()}\n")
        f.write(f"Root: {PROJECT_ROOT}\n")
        f.write(f"Running as EXE: {getattr(sys, 'frozen', False)}\n")
        f.write(f"Python: {sys.version.split()[0]}\n")
        f.write(f"PID: {os.getpid()}\n")
        f.write("=" * 110 + "\n\n")
except Exception as e:
    print(f"Warning: Could not initialize log file: {e}")

_log_write("Logging initialized.")

# ===============================================================
#  SINGLE INSTANCE LOCK (DEFINE AFTER _log_write!)
# ===============================================================
LOCK_FILE = PROJECT_ROOT / ".rra_dashboard.lock"

def check_single_instance():
    """Ensure only one instance of the EXE runs at a time, ignoring stale PIDs."""

    if LOCK_FILE.exists():
        try:
            with open(LOCK_FILE, 'r') as f:
                pid = int(f.read().strip())

            if psutil.pid_exists(pid):
                p = psutil.Process(pid)

                # Check 1: same executable?
                same_exe = (p.exe() == sys.executable)

                # Check 2: not terminating/zombie?
                alive = p.status() not in ("zombie", "dead")

                if same_exe and alive:
                    _log_write(f"⚠️ Another REAL instance running (PID {pid}). Exiting.", "INFO")
                    sys.exit(0)
                else:
                    _log_write(f"⚠️ Stale or recycled PID detected (PID {pid}). Removing lock.", "INFO")
                    LOCK_FILE.unlink()
            else:
                _log_write("⚠️ Stale lock (dead PID). Removing.", "INFO")
                LOCK_FILE.unlink()

        except Exception as e:
            _log_write(f"⚠️ Error reading lock: {e}", "ERROR")
            try:
                LOCK_FILE.unlink()
            except:
                pass

    # Create new lock
    try:
        with open(LOCK_FILE, 'w') as f:
            f.write(str(os.getpid()))
        _log_write(f"🔒 Lock created for PID {os.getpid()}", "INFO")
    except Exception as e:
        _log_write(f"⚠️ Could not create lock file: {e}", "ERROR")

def cleanup_lock():
    """Remove lock file if this process owns it."""
    try:
        if LOCK_FILE.exists():
            with open(LOCK_FILE, 'r') as f:
                pid = int(f.read().strip())

            # Only delete lock if it belongs to THIS running instance
            if pid == os.getpid():
                LOCK_FILE.unlink()
                _log_write("🧹 Lock file removed on exit.")
            else:
                _log_write(f"⚠️ Lock file belongs to another process (PID {pid}). Not removing.")
    except Exception as e:
        _log_write(f"⚠️ cleanup_lock error: {e}", level="ERROR")
        
        




# ===============================================================
#  SAFE CALLBACK DECORATOR
# ===============================================================
def safe_callback(default_return=None, suppress=True):
    """
    Decorator to wrap Dash callbacks safely.
    Logs exceptions cleanly in run_stdout2.txt instead of crashing Dash.

    Args:
        default_return: value(s) to return when an exception occurs.
        suppress (bool): if True, suppress UI errors (returns PreventUpdate)
                         else returns default_return or empty string.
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


## -------------------------------------------
# 1️⃣ Locate Database folder
# -------------------------------------------
def pick_db_folder():
    """Locate or create Database folder"""
    for name in ("Database", "DataBase"):
        path = PROJECT_ROOT / name
        if path.is_dir():
            return path
    new_path = PROJECT_ROOT / "Database"
    new_path.mkdir(exist_ok=True)
    return new_path

DB_FOLDER = pick_db_folder()
_log_write(f"📁 Using Database folder: {DB_FOLDER}")

# ✅ All Path objects now
ETL_SCRIPT = TABS_FOLDER / "RRA_DB.py"
csv_path = TABS_FOLDER / "merged.csv"

df = pd.DataFrame()
data_message = None

# Run ETL at startup
try:
    if ETL_SCRIPT.exists():
        _log_write(f"[Reload] Running ETL script: {ETL_SCRIPT}")
        python_exe = sys.executable
        result = subprocess.run(
            [
                python_exe,
                str(ETL_SCRIPT),
                "--folder", str(USER_FORMS),
                "--out-csv", "merged.csv",
                "--out-db", "merged.sqlite",
                "--table", "merged",
                "--recursive",
                "--debug"
            ],
            text=True,
            capture_output=True,
            check=False
        )

        _log_write("✅ ETL completed successfully.")
        _log_write(f"[Reload] stdout:\n{result.stdout or '(empty)'}")

        if result.stderr.strip():
            _log_write(f"[Reload] stderr:\n{result.stderr}")

    else:
        _log_write(f"⚠️ ETL script not found at: {ETL_SCRIPT}")

except Exception as e:
    _log_write(f"❌ ETL failed at startup: {e}")
    traceback.print_exc()
    data_message = f"ETL failed: {e}"

# Load CSV
if csv_path.exists():  # ✅ Use Path method
    try:
        df = pd.read_csv(csv_path, encoding="utf-8-sig", low_memory=False, encoding_errors="replace")
        _log_write(f"✅ Loaded merged.csv | rows={len(df)} cols={len(df.columns)}")
    except Exception as e:
        _log_write(f"❌ Error reading merged.csv: {e}")
        traceback.print_exc()
        data_message = f"❌ Error reading merged.csv: {e}"
else:
    _log_write("❌ merged.csv not found (even after ETL).")
    data_message = f"❌ merged.csv not found in {TABS_FOLDER}"


# ===============================================================
#  IMPORT DASH TABS
# ===============================================================
if str(TABS_FOLDER) not in sys.path:
    sys.path.insert(0, str(TABS_FOLDER))
    _log_write(f"📦 Added tabs folder to path: {TABS_FOLDER}")

import importlib

tab1 = tab2 = tab3 = tab4 = tab5 = tab6 = tab7 = None
try:
    # ✅ Use Path methods
    tab1 = importlib.import_module("tab1_current") if (TABS_FOLDER / "tab1_current.py").exists() else None
    tab2 = importlib.import_module("tab2_visualization") if (TABS_FOLDER / "tab2_visualization.py").exists() else None
    tab3 = importlib.import_module("tab3_interventions") if (TABS_FOLDER / "tab3_interventions.py").exists() else None
    tab4 = importlib.import_module("tab4_historical") if (TABS_FOLDER / "tab4_historical.py").exists() else None
    tab5 = importlib.import_module("tab5_alerts") if (TABS_FOLDER / "tab5_alerts.py").exists() else None
    tab6 = importlib.import_module("tab6_guidelines") if (TABS_FOLDER / "tab6_guidelines.py").exists() else None
    tab7 = importlib.import_module("tab7_context") if (TABS_FOLDER / "tab7_context.py").exists() else None
    _log_write("✅ Imported tab modules successfully.")
except Exception as e:
    _log_write(f"⚠️ Error importing tab modules: {e}")
    traceback.print_exc()

# Link shared_df
for mod in (tab1, tab2, tab3, tab4, tab5, tab6, tab7):
    if mod and hasattr(mod, "shared_df"):
        mod.shared_df = df
        _log_write(f"🔗 Linked data to {mod.__name__}")
# ===============================================================
#  MODERN GRAYISH HEADER WITH GLASSMORPHISM
# ===============================================================
def _header():
    return html.Div([
        html.Div([
            # Main title — subtle dark-neutral gradient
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
                    "animation": "fadeInDown 0.8s ease-out",
                },
            ),

            # Subtitle — cool neutral gray
            html.Div(
                "Real-time Healthcare Infrastructure Monitoring & Analytics",
                style={
                    "textAlign": "center",
                    "color": "#64748b",
                    "fontSize": "clamp(14px, 2vw, 17px)",
                    "marginBottom": "20px",
                    "fontWeight": "500",
                    "letterSpacing": "0.5px",
                    "animation": "fadeIn 1s ease-out 0.2s both",
                },
            ),

            # Decorative divider — soft accent line
            html.Div(style={
                "width": "80px",
                "height": "3px",
                "margin": "0 auto 20px",
                "background": "linear-gradient(90deg, #cbd5e1, #94a3b8)",
                "borderRadius": "2px",
                "boxShadow": "0 0 12px rgba(148,163,184,0.4)",
                "animation": "expandWidth 0.8s ease-out 0.4s both",
            })
        ], style={
            # Inner glass card (frosted)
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
        # Outer header — soft white-blue tone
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
    font_dir = TABS_FOLDER / "Font" / "web"
    if font_dir.exists():
        return send_from_directory(font_dir, filename)
    return "", 404
# ===============================================================
from flask import send_from_directory
# ===============================================================
#  INJECT CUSTOM CSS WITH MODERN GRAYISH THEME
# ===============================================================
app.index_string = '''
        <!DOCTYPE html>
        <html>
          <head>
            {%metas%}
            <title>{%title%}</title>
            {%favicon%}
            {%css%}

            <!--  Load local Inter webfont bundle -->
            <link rel="stylesheet" href="/Database/tabs/Font/web/inter.css">

            <style>
              /* === Global Font Setup === */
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
              }


          * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
          }
            
            body {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                background: linear-gradient(135deg, #f9fafb 0%, #f3f4f6 100%);
                background-attachment: fixed;
                color: #1e293b;
                overflow-x: hidden;
            }

            
            #react-entry-point {
                animation: fadeIn 0.5s ease-out;
            }
            
            /* Modern Grayish Tab Styling */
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
                position: relative;
                overflow: hidden;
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
            
            .tab--selected:hover {
                color: white !important;
            }
            
            /* Tab container */
            ._dash-undo-redo {
                display: none;
            }
            
            .tabs {
                background: transparent !important;
                padding: 0 20px !important;
                margin-bottom: 0 !important;
            }
            
            /* Modern grayish button styling */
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
                letter-spacing: 0.3px;
            }
            
            button:hover {
                transform: translateY(-2px) scale(1.02);
                box-shadow: 0 8px 25px rgba(71, 85, 105, 0.4);
                background: linear-gradient(135deg, #334155 0%, #475569 100%) !important;
            }
            
            button:active {
                transform: translateY(0) scale(0.98);
            }
            
            /* Dropdown modern styling */
            .Select-control {
                background: rgba(248, 250, 252, 0.95) !important;
                border: 2px solid transparent !important;
                border-radius: 10px !important;
                transition: all 0.3s ease !important;
                backdrop-filter: blur(10px);
            }
            
            .Select-control:hover {
                border-color: #64748b !important;
                box-shadow: 0 4px 12px rgba(71, 85, 105, 0.1);
            }
            
            .is-focused .Select-control {
                border-color: #475569 !important;
                box-shadow: 0 0 0 3px rgba(71, 85, 105, 0.1) !important;
            }
            
            /* Card styling */
            .dash-graph {
                border-radius: 16px !important;
                overflow: hidden;
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08) !important;
                background: white;
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }
            
            .dash-graph:hover {
                transform: translateY(-4px);
                box-shadow: 0 12px 35px rgba(0, 0, 0, 0.12) !important;
            }
            
            /* Animations */
            @keyframes fadeIn {
                from {
                    opacity: 0;
                }
                to {
                    opacity: 1;
                }
            }
            
            @keyframes fadeInDown {
                from {
                    opacity: 0;
                    transform: translateY(-20px);
                }
                to {
                    opacity: 1;
                    transform: translateY(0);
                }
            }
            
            @keyframes expandWidth {
                from {
                    width: 0;
                }
                to {
                    width: 80px;
                }
            }
            
            @keyframes shimmer {
                0% {
                    background-position: -1000px 0;
                }
                100% {
                    background-position: 1000px 0;
                }
            }
            
            /* Loading animation */
            .dash-loading {
                background: linear-gradient(90deg, 
                    rgba(71, 85, 105, 0.1) 0%, 
                    rgba(71, 85, 105, 0.3) 50%, 
                    rgba(71, 85, 105, 0.1) 100%);
                background-size: 1000px 100%;
                animation: shimmer 2s infinite;
            }
            
            /* Scrollbar styling */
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
            
            ::-webkit-scrollbar-thumb:hover {
                background: linear-gradient(135deg, #334155 0%, #475569 100%);
            }
            /* === Dash 3.2.0 dropdown overlay fix === */

            /* === Dropdown overlap fix for all filter panels === */
            div[style*="linear-gradient"][style*="#eef2f7"] {
                position: relative !important;
                z-index: 1 !important;
                overflow: visible !important;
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
#  GLOBAL DROPDOWN PERSISTENCE ENFORCER
# ===============================================================
def add_persistence_to_dropdowns(layout):
    """Recursively walk a layout and add persistence=True to all Dropdowns."""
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
#  BUILD TAB LIST DYNAMICALLY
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
#  BROWSER MONITORING & SESSION TRACKING
# ===============================================================
browser_connected = False
last_heartbeat = None
session_id = None

def monitor_browser():
    """Monitor browser connection and auto-shutdown if closed"""
    global browser_connected, last_heartbeat
    _log_write("🩺 Browser monitor started — waiting for connection...")
    start_time = time.time()
    
    # Wait for initial connection (30s timeout)
    while not browser_connected and time.time() - start_time < 30:
        time.sleep(0.5)
    
    if not browser_connected:
        _log_write("❌ Browser never connected within 30s. Shutting down.")
        cleanup_lock()
        os._exit(0)
    
    _log_write("✅ Browser connection established. Monitoring heartbeat...")
    
    # Monitor heartbeat
    while True:
        time.sleep(2)
        if last_heartbeat and time.time() - last_heartbeat > 10:
            _log_write("💔 No heartbeat — browser tab closed. Exiting.")
            cleanup_lock()
            os._exit(0)

def _open_browser(port):
    """Open browser using the safest cross-platform method."""
    url = f"http://127.0.0.1:{port}/"

    # Wait until the server is ready
    for _ in range(20):
        try:
            urllib.request.urlopen(url, timeout=1)
            break
        except:
            time.sleep(0.5)

    # Attempt #1 (best): use webbrowser module
    try:
        webbrowser.open(url, new=1)
        _log_write(f"🌐 Browser opened via webbrowser module: {url}")
        return
    except Exception:
        pass

    # Attempt #2 (Windows fallback): os.startfile
    try:
        if platform.system() == "Windows":
            os.startfile(url)
            _log_write(f"🌐 Browser opened via os.startfile: {url}")
            return
    except Exception:
        pass

    # Final fallback: log failure
    _log_write(f"⚠️ Browser auto-open failed for: {url}")

# ===============================================================
#  MAIN LAYOUT (with Modern Grayish Export Panel +  Refresh)
# ===============================================================
app.layout = html.Div(
    [
        _header(),

        # ===============================================================
        #  MODERN GRAYISH EXPORT PANEL
        # ===============================================================
        html.Div(
            id="export-panel",
            children=[
                html.Div(
                    [
                        # -------- Refresh Data button (left) --------
                        html.Button(
                            "Refresh Data",
                            id="reload-data-btn",
                            n_clicks=0,
                            title="Reload merged.csv without restarting the app",
                            style={
                                "padding": "12px 24px",
                                "background": "linear-gradient(135deg, #64748b 0%, #94a3b8 100%)",
                                "color": "white",
                                "border": "none",
                                "borderRadius": "10px",
                                "cursor": "pointer",
                                "fontWeight": "600",
                                "fontSize": "14px",
                                "boxShadow": "0 4px 12px rgba(71, 85, 105, 0.3)",
                                "transition": "all 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
                                "marginRight": "auto",
                            },
                        ),

                        # -------- Export Status Box (center) --------
                        html.Span(
                            id="export-status",
                            style={
                                "display": "inline-block",
                                "color": "#475569",
                                "fontSize": "14px",
                                "fontWeight": "500",
                                "fontFamily": "'Inter', monospace",
                                "marginRight": "20px",
                                "padding": "8px 16px",
                                "background": "rgba(248, 250, 252, 0.9)",
                                "borderRadius": "8px",
                                "backdropFilter": "blur(10px)",
                                "minWidth": "200px",
                                "border": "1px solid rgba(226, 232, 240, 0.6)",
                            },
                        ),

                        # -------- Convert to PDF button (right) --------
                        html.Button(
                            "Convert to PDF",
                            id="export-btn",
                            n_clicks=0,
                            style={
                                "padding": "12px 28px",
                                "background": "linear-gradient(135deg, #475569 0%, #64748b 100%)",
                                "color": "white",
                                "border": "none",
                                "borderRadius": "10px",
                                "cursor": "pointer",
                                "fontWeight": "600",
                                "fontSize": "14px",
                                "boxShadow": "0 4px 15px rgba(71, 85, 105, 0.3)",
                                "transition": "all 0.3s cubic-bezier(0.4, 0, 0.2, 1)",
                            },
                        ),
                    ],
                    style={
                        "display": "flex",
                        "alignItems": "center",
                        "justifyContent": "space-between",
                        "gap": "15px",
                    },
                ),

                # -------- Progress system + hidden stores --------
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
                "marginBottom": "20px",
                "marginLeft": "20px",
                "marginRight": "20px",
                "border": "1px solid rgba(226, 232, 240, 0.6)",
            },
        ),

        # ===============================================================
        #  MODERN TABS
        # ===============================================================
        html.Div(
            [
                dcc.Tabs(
                    id="tabs",
                    value="tab1",
                    className="tabs",
                    children=(
                        tabs
                        if tabs
                        else [dcc.Tab(label="No Tabs Found", value="none", className="tab")]
                    ),
                ),
            ],
            style={
                "padding": "0 20px",
                "marginBottom": "20px",
            },
        ),

        # ===============================================================
        #  TAB CONTENT AREA
        # ===============================================================
        html.Div(
            id="tab-content",
            style={
                "padding": "0 20px 20px 20px",
            },
        ),
        dcc.Interval(id='heartbeat', interval=3000, n_intervals=0),
        html.Div(id='heartbeat-dummy', style={'display': 'none'}),
        # ===============================================================
        #  EXPORT COMPLETE POPUP
        # ===============================================================
        dcc.ConfirmDialog(
            id="export-complete-popup",
            message="PDF export completed successfully!",
            displayed=False,
        ),
    ],
    style={
        "minHeight": "100vh",
    },
)


# ===============================================================
#  TOGGLE EXPORT PANEL VISIBILITY
# ===============================================================
@app.callback(
    Output("export-panel", "style"),
    Input("tabs", "value"),
)
@safe_callback(default_return=(" Export error", datetime.now().timestamp()))

def toggle_export_visibility(active_tab):
    base_style = {
        "background": "rgba(248, 250, 252, 0.7)",
        "backdropFilter": "blur(12px)",
        "padding": "16px 40px",
        "borderRadius": "16px",
        "boxShadow": "0 4px 20px rgba(0, 0, 0, 0.08)",
        "marginBottom": "20px",
        "marginLeft": "20px",
        "marginRight": "20px",
        "border": "1px solid rgba(226, 232, 240, 0.6)",
    }
    if active_tab == "tab1":
        return base_style
    else:
        return {**base_style, "display": "none"}
    
# ===============================================================    
@app.callback(
    Output("export-complete-popup", "displayed"),
    Input("export-ts", "data"),
    prevent_initial_call=True
)
def show_export_popup(ts):
    if ts:
        return True
    return False
    

# ===============================================================
#  EXPORT CALLBACK (FILTER-AWARE)
# ===============================================================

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
@safe_callback(default_return=(" Export error", datetime.now().timestamp()))

def trigger_export(n_clicks, active_tab, dept, year, quarter, month):
    if not n_clicks:
        raise dash.exceptions.PreventUpdate

    try:
        _log_write(f"[EXPORT] Starting export for tab: {active_tab}")
        _log_write(f"[EXPORT] Filters - Dept: {dept}, Year: {year}, Quarter: {quarter}, Month: {month}")
        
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
                tab1.shared_df_filtered = filtered_df.copy()
                export_df = filtered_df
            except Exception as e:
                _log_write(f"[EXPORT] Filter error: {e}")
                traceback.print_exc()

        elif active_tab == "tab2" and hasattr(tab2, "shared_df_filtered"):
            if tab2.shared_df_filtered is not None and not tab2.shared_df_filtered.empty:
                export_df = tab2.shared_df_filtered.copy()

        if export_df.empty:
            _log_write(" [EXPORT] No data to export after filtering!")
            return " No data matches current filters", datetime.now().timestamp()
        
        pdf_path = export_dashboard(export_df)
        if pdf_path:
            _log_write(f"[EXPORT] Success: {pdf_path}")
            return f" Exported: {os.path.basename(pdf_path)}", datetime.now().timestamp()
        else:
            _log_write("[EXPORT] export_dashboard returned None")
            return " Export failed", datetime.now().timestamp()

    except Exception as e:
        _log_write(f"[EXPORT] Exception: {e}")
        traceback.print_exc()
        return f" Error: {str(e)}", datetime.now().timestamp()

    


# ===============================================================
#  RELOAD DATA CALLBACK (🔄 Refresh Data Button)
# ===============================================================
from dash import no_update

@app.callback(
    Output("export-status", "children", allow_duplicate=True),
    Output("reload-ts", "data"),
    Output("tabs", "value", allow_duplicate=True),
    Input("reload-data-btn", "n_clicks"),
    State("tabs", "value"),
    prevent_initial_call=True
)
@safe_callback(default_return=(" Refresh error", datetime.now().timestamp()))
def reload_data(n_clicks, active_tab):
    """Re-run ETL, validate output, reload merged.csv, relink tabs."""
    global df

    if not n_clicks:
        raise PreventUpdate

    _log_write("🔥 [Reload] Callback triggered")

    # ---------------------------------------------------
    # 1️⃣ Determine User Forms folder
    # ---------------------------------------------------
    user_forms_folder = USER_FORMS
    _log_write(f"[Reload] Using User Forms folder: {user_forms_folder}")

    if not user_forms_folder.exists():
        msg = f"❌ User Forms folder not found: {user_forms_folder}"
        _log_write(msg)
        return msg, datetime.now().timestamp(), no_update

    # ---------------------------------------------------
    # 2️⃣ Run ETL script (Popen, EXE-safe)
    # ---------------------------------------------------
    _log_write(f"[Reload] Running ETL script: {ETL_SCRIPT}")

    python_exe = sys.executable

    process = subprocess.Popen(
        [
            python_exe,
            str(ETL_SCRIPT),
            "--folder", str(user_forms_folder),
            "--out-csv", "merged.csv",
            "--out-db", "merged.sqlite",
            "--table", "merged",
            "--recursive"
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    process.wait()

    _log_write("──────────────────────────────────────────")
    _log_write("✅ ETL completed (Popen mode, no stdout captured).")
    _log_write("──────────────────────────────────────────")

    # ---------------------------------------------------
    # 3️⃣ Check exit code
    # ---------------------------------------------------
    if process.returncode != 0:
        msg = f"❌ ETL failed (exit={process.returncode})"
        _log_write(msg)
        return msg, datetime.now().timestamp(), no_update

    # ---------------------------------------------------
    # 4️⃣ Check merged.csv existence
    # ---------------------------------------------------
    if not csv_path.exists():
        msg = f"❌ merged.csv was NOT created by ETL!"
        _log_write(msg)
        return msg, datetime.now().timestamp(), no_update

    # ---------------------------------------------------
    # 5️⃣ Load merged.csv
    # ---------------------------------------------------
    try:
        new_df = pd.read_csv(
            csv_path, encoding="utf-8-sig",
            low_memory=False, encoding_errors="replace"
        )
        df = new_df.copy()
        _log_write(f"[Reload] merged.csv loaded successfully ({len(df)} rows)")

    except Exception as e:
        msg = f"❌ Error reading merged.csv: {e}"
        _log_write(msg)
        traceback.print_exc()
        return msg, datetime.now().timestamp(), no_update

    # ---------------------------------------------------
    # 6️⃣ Reattach DF to all tabs
    # ---------------------------------------------------
    for mod in (tab1, tab2, tab3, tab4, tab5, tab6, tab7):
        if hasattr(mod, "shared_df"):
            mod.shared_df = df

    _log_write("[Reload] Shared DF relinked to all tabs")

    # ---------------------------------------------------
    # 7️⃣ Clear cached layouts
    # ---------------------------------------------------
    if hasattr(app, "_tab_cache"):
        app._tab_cache.clear()
        _log_write("[Reload] Tab layout cache cleared")

    # ---------------------------------------------------
    # 8️⃣ SUCCESS MESSAGE
    # ---------------------------------------------------
    msg = f"🔄 Data refreshed ({len(df)} rows)"
    _log_write(msg)
    return msg, datetime.now().timestamp(), active_tab



# ===============================================================
#  AUTO-CLEAR RELOAD MESSAGE AFTER 3 SECONDS
# ===============================================================
@app.callback(
    Output("export-status", "children", allow_duplicate=True),
    Input("progress-interval", "n_intervals"),
    State("reload-ts", "data"),
    State("export-ts", "data"),
    State("export-status", "children"),
    prevent_initial_call=True
)
@safe_callback(default_return=("CLEAR RELOAD error", datetime.now().timestamp()))

def clear_any_status(_, reload_ts, export_ts, msg):
    # No message, do nothing
    if not msg:
        raise PreventUpdate

    now = datetime.now().timestamp()
    try:
        # Clear reload messages after 3s
        if reload_ts and (now - float(reload_ts)) > 3.0:
            return ""
        # Clear export messages after 10s
        if export_ts and (now - float(export_ts)) > 10.0:
            return ""
    except Exception:
        pass

    raise PreventUpdate



# ===============================================================
#  LIVE PROGRESS MONITOR
# ===============================================================

last_completion_time = [0]


from dash import html, dcc
from dash.exceptions import PreventUpdate

@app.callback(
    Output("export-status", "children"),
    Input("progress-interval", "n_intervals"),
)
@safe_callback(default_return=("PROGRESS error", datetime.now().timestamp()))

def update_progress(_):
    if not os.path.exists(PROGRESS_FILE):
        raise PreventUpdate

    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            html_content = f.read().strip()

        if not html_content:
            raise PreventUpdate

        #  Render raw HTML using dcc.Markdown (supports HTML rendering)
        return dcc.Markdown(
            html_content,
            dangerously_allow_html=True,  # correct prop for Dash 3.2
            style={
                "width": "100%",
                "textAlign": "center",
                "padding": "5px",
                "background": "transparent",
            },
        )

    except Exception as e:
        print(f"[update_progress error] {e}")
        raise PreventUpdate



# ---------------------------------------------------------------
#  Function: Delete all temporary image/text files in Exports/
# ---------------------------------------------------------------
def clean_exports_folder():
    """Delete all temporary and image/text files in root Exports/ folder."""
    try:
        if not EXPORTS_FOLDER.exists():
            _log_write(f"⚠️ Exports folder not found: {EXPORTS_FOLDER}")
            return

        removed_files, failed_files = 0, []

        for file in EXPORTS_FOLDER.iterdir():
            if file.is_dir():
                continue

            # Delete only temporary exports (images, progress files, etc.)
            if file.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg", ".webp", ".txt"):
                try:
                    file.unlink()
                    removed_files += 1
                    _log_write(f"🗑️ Deleted: {file.name}")
                except PermissionError:
                    failed_files.append(file.name)
                    _log_write(f"⚠️ File locked (in use): {file.name}")
                except Exception as e:
                    failed_files.append(file.name)
                    _log_write(f"⚠️ Error deleting {file.name}: {e}")

        if removed_files:
            _log_write(f"🧹 Cleaned {removed_files} temp file(s) from {EXPORTS_FOLDER}")
        else:
            _log_write("🧼 No temp files found (Exports already clean).")

        if failed_files:
            _log_write(f"⚠️ Could not delete {len(failed_files)} file(s): {', '.join(failed_files)}")

    except Exception as e:
        _log_write(f"❌ Cleanup error: {e}")
        traceback.print_exc()


# ---------------------------------------------------------------
#  Function: Graceful shutdown handler
# ---------------------------------------------------------------
def shutdown_cleanup():
    """Cleanup for graceful shutdown or interrupt."""
    _log_write("🛑 Shutdown initiated — cleaning root Exports folder...")
    clean_exports_folder()
    _log_write("✅ Cleanup complete. Exiting now.")


# ---------------------------------------------------------------
#  Run cleanup immediately at startup
# ---------------------------------------------------------------
_log_write(f"🔍 Cleaning root Exports folder at startup: {EXPORTS_FOLDER}")
clean_exports_folder()

# ---------------------------------------------------------------
#  Register cleanup triggers
# ---------------------------------------------------------------
atexit.register(shutdown_cleanup)

# --- Signal-based cleanup (Ctrl+C, system termination, etc.) ---
try:
    def signal_cleanup(signum, frame):
        _log_write(f"🛑 Signal {signum} received.")
        shutdown_cleanup()
        sys.exit(0)

    for sig in ("SIGINT", "SIGTERM"):
        if hasattr(signal, sig):
            signal.signal(getattr(signal, sig), signal_cleanup)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal_cleanup)

    _log_write("🧩 Signal handlers registered successfully.")
except Exception as e:
    _log_write(f"⚠️ Could not register signal handlers: {e}")

# --- Optional: Jupyter kernel cleanup fallback ---
try:
    class CleanupSentinel:
        def __del__(self):
            shutdown_cleanup()

    _cleanup_sentinel = CleanupSentinel()
    _log_write("🧩 Jupyter cleanup handler registered (weakref finalizer).")
except Exception as e:
    _log_write(f"⚠️ Could not register Jupyter cleanup: {e}")


    
# ===============================================================    
@app.callback(Output('heartbeat-dummy', 'children'),Input('heartbeat', 'n_intervals'))
@safe_callback()

def heartbeat(n):
    """Track browser connection via periodic heartbeat"""
    global browser_connected, last_heartbeat, session_id
    
    if session_id is None:
        session_id = str(uuid.uuid4())[:8]
        _log_write(f"🆔 New session: {session_id}")
    
    browser_connected = True
    last_heartbeat = time.time()
    
    if n == 0:
        _log_write(f"💚 Browser connected (session: {session_id})")
    
    return ''
# ===============================================================
#  TAB RENDERING WITH PERSISTENCE
# ===============================================================
@app.callback(Output("tab-content", "children"), Input("tabs", "value"))
@safe_callback(default_return=html.Div("⚠️ Error loading tab", style={"color": "#ef4444", "textAlign": "center"}))
def render_tab(val):
    """Render tab with isolated error handling"""
    if val == "none":
        return html.Div("❌ No tab modules were found.", style={"textAlign": "center", "color": "#ef4444"})
    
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
                try:
                    layout_instance = layout_func(df)
                    add_persistence_to_dropdowns(layout_instance)
                    app._tab_cache[val] = layout_instance
                    _log_write(f"✅ Successfully rendered {val}")
                except Exception as e:
                    _log_write(f"❌ Error creating layout for {val}: {e}")
                    traceback.print_exc()
                    # Return error message instead of crashing
                    return html.Div([
                        html.H3(f"⚠️ Error Loading {val.upper()}", style={"color": "#ef4444"}),
                        html.P(f"Error: {str(e)}", style={"color": "#64748b"}),
                        html.P("Check run_stdout2.txt for details", style={"fontSize": "12px", "color": "#94a3b8"})
                    ], style={"textAlign": "center", "padding": "40px"})
            
            return app._tab_cache[val]

    except Exception as e:
        _log_write(f"❌ Critical exception rendering tab {val}: {e}")
        traceback.print_exc()
        return html.Div([
            html.H3("⚠️ Tab Error", style={"color": "#ef4444"}),
            html.P(f"Could not load tab: {str(e)}", style={"color": "#64748b"})
        ], style={"textAlign": "center", "padding": "40px"})

    return html.Div("❌ Tab not found.", style={"textAlign": "center", "color": "#64748b"})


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
#  RUN SERVER WITH BROWSER MONITORING
# ===============================================================
if __name__ == "__main__":
            
    check_single_instance()  
    atexit.register(cleanup_lock)
    port = get_free_port()
    ip = "127.0.0.1"

    _log_write(f"🌐 Starting RRA Dashboard server at: http://{ip}:{port}")
    _log_write("🛡️ Auto-port detection enabled (no conflicts).")
    _log_write("🔒 Single instance lock active.")
    _log_write("💚 Browser monitoring enabled.")

    print("\n" + "="*110)
    print(f"🚀 RRA Dashboard running at: http://{ip}:{port}")
    print(f"📝 Logs: {LOG_PATH}")
    print(f"🔐 Session lock: {LOCK_FILE}")
    print("="*110 + "\n")

    # Start browser monitor and auto-open browser
    threading.Thread(target=monitor_browser, daemon=True).start()
    threading.Thread(target=_open_browser, args=(port,), daemon=True).start()

    # Start the server
    try:
        app.run(debug=False, port=port, host=ip)
    except Exception as e:
        _log_write(f"❌ Server error: {e}")
        traceback.print_exc()
    finally:
        cleanup_lock()
        _log_write("🛑 RRA Dashboard session ended.")

