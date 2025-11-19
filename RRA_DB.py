#!/usr/bin/env python
# coding: utf-8

# In[ ]:





# In[ ]:





# In[1]:


#!/usr/bin/env python3
"""
RRA_DB_VBA_debuggable.py

Full ETL script.

Key behaviors:
 - run_stdout.txt is created/overwritten each run (captures stdout/stderr).
 - rra_exe_runtime_debug.txt is overwritten each run (debug dump).
 - Reads database_*/infocard_* sheets (Excel) and CSVs; tags rows with __src_file and __src_mtime.
 - Dedupe logic (UPDATED per request):
     * Group by Department, Indicator, Sub-indicator, Year, Month
     * Keep row with latest Date
     * If multiple rows have same Date, keep row with latest __src_mtime (source file mtime)
 - Transformations implement Excel-style formulas you specified, with the requested missing-input behavior.
 - InfoCard join uses original "Data Collection Dates" field on the right.
 - Writes atomic CSV and SQLite (SQLAlchemy preferred, fallback).
"""

import sys
import pathlib
import os
import datetime
import traceback
import importlib
import importlib.util

# ---------------------------
# Runtime debug config
# ---------------------------
DEBUG_DUMP = False
DBG_LIST_LIMIT = 200
DEBUG_DUMP_FILE = pathlib.Path(getattr(sys, "argv", [""])[0] or ".").resolve().parent / "rra_exe_runtime_debug.txt"
RUN_STDOUT_FILE = DEBUG_DUMP_FILE.with_name("run_stdout.txt")

def iso_now():
    return datetime.datetime.now().astimezone().isoformat()

def safe_str(x):
    try:
        return str(x)
    except Exception:
        return "<unrepresentable>"

def safe_list_dir(p: pathlib.Path, limit=DBG_LIST_LIMIT):
    out = []
    try:
        i = 0
        for child in sorted(p.rglob("*")):
            try:
                rel = child.relative_to(p)
            except Exception:
                rel = child
            try:
                stat = child.stat()
                out.append(f"{rel}  (size={stat.st_size:,} bytes, mtime={datetime.datetime.fromtimestamp(stat.st_mtime).isoformat()})")
            except Exception:
                out.append(f"{rel}  (stat unavailable)")
            i += 1
            if i >= limit:
                out.append("... (truncated)")
                break
    except Exception as e:
        out.append(f"[error listing {p}: {e}]")
    return out

# ---------------------------
# Setup run_stdout capture (overwrite each run)
# ---------------------------
if DEBUG_DUMP:
    try:
        DEBUG_DUMP_FILE.parent.mkdir(parents=True, exist_ok=True)
        _run_fh = open(RUN_STDOUT_FILE, "w", encoding="utf-8", errors="replace")
        _orig_stdout = sys.stdout
        _orig_stderr = sys.stderr
        class _Tee:
            def __init__(self, *streams):
                self.streams = streams
            def write(self, s):
                for st in self.streams:
                    try:
                        st.write(s)
                    except Exception:
                        pass
            def flush(self):
                for st in self.streams:
                    try:
                        st.flush()
                    except Exception:
                        pass
            def isatty(self):
                try:
                    return _orig_stdout.isatty()
                except Exception:
                    return False
        sys.stdout = _Tee(_orig_stdout, _run_fh)
        sys.stderr = _Tee(_orig_stderr, _run_fh)
    except Exception:
        try:
            _run_fh.close()
        except Exception:
            pass

# ---------------------------
# Debug dump writer (overwrite)
# ---------------------------
def write_debug_dump(base_path: pathlib.Path = None, exc_info: tuple = None):
    if not DEBUG_DUMP:
        return
    try:
        lines = []
        lines.append("==== RRA EXE RUNTIME DEBUG DUMP ====")
        lines.append(f"timestamp: {iso_now()}")
        lines.append(f"invocation argv: {safe_str(sys.argv)}")
        lines.append(f"frozen: {getattr(sys, 'frozen', False)}")
        try:
            lines.append(f"sys.executable: {safe_str(sys.executable)}")
        except Exception:
            lines.append("sys.executable: <unavailable>")
        lines.append(f"sys.version: {safe_str(sys.version)}")
        lines.append(f"sys.prefix: {safe_str(sys.prefix)}")
        lines.append(f"sys.exec_prefix: {safe_str(sys.exec_prefix)}")
        lines.append("")
        lines.append("sys.path (first 50 entries):")
        for i, p in enumerate(sys.path[:50]):
            lines.append(f"  [{i}] {safe_str(p)}")
        lines.append(f"(sys.path length: {len(sys.path)})")
        lines.append("")
        env = os.environ.copy()
        lines.append(f"env var count: {len(env)}")
        for key in ("PYTHONPATH","PYTHONHOME","PATH","CONDA_PREFIX","CONDA_DEFAULT_ENV","VIRTUAL_ENV"):
            lines.append(f"{key} = {env.get(key)!r}")
        lines.append("----- All environment variables (sorted keys) -----")
        for k in sorted(env.keys()):
            try:
                lines.append(f"{k}={env[k]}")
            except Exception:
                lines.append(f"{k}=<unrepresentable>")
        lines.append("")
        lines.append("sys.modules (name -> file/or type):")
        for name, mod in sorted(sys.modules.items()):
            try:
                f = getattr(mod, "__file__", None)
                if f:
                    lines.append(f"  {name:40s} -> {f}")
                else:
                    lines.append(f"  {name:40s} -> <built-in or namespace>")
            except Exception as e:
                lines.append(f"  {name:40s} -> <error getting file: {e}>")
        lines.append("")
        try:
            import importlib.metadata as ilm
            dists = []
            for d in ilm.distributions():
                try:
                    dists.append(f"{d.metadata['Name']}=={d.version}")
                except Exception:
                    dists.append(f"{getattr(d,'metadata',d)}")
            lines.append("importlib.metadata distributions (top 500 chars):")
            lines.append(", ".join(dists)[:500])
        except Exception as e:
            lines.append(f"importlib.metadata not available: {e}")
        lines.append("")
        try:
            import openpyxl
            lines.append(f"openpyxl import OK: {getattr(openpyxl, '__file__', '(no __file__)')}")
            try:
                pkg = pathlib.Path(openpyxl.__file__).resolve().parent
                lines.append(f"openpyxl package dir: {pkg}")
                lines.append(f"openpyxl files (first {DBG_LIST_LIMIT}):")
                lines.extend(safe_list_dir(pkg, limit=DBG_LIST_LIMIT))
            except Exception as e:
                lines.append(f"error listing openpyxl package dir: {e}")
        except Exception as e:
            lines.append(f"openpyxl import FAILED: {e}")
        lines.append("")
        try:
            if getattr(sys, "frozen", False):
                mp = pathlib.Path(getattr(sys, "_MEIPASS", "."))
                lines.append(f"_MEIPASS: {mp}")
                if mp.exists():
                    lines.append(f"_MEIPASS exists; listing first {DBG_LIST_LIMIT} entries:")
                    lines.extend(safe_list_dir(mp, limit=DBG_LIST_LIMIT))
                else:
                    lines.append("_MEIPASS path does not exist.")
            else:
                if base_path is not None:
                    lines.append(f"provided base_path: {base_path}")
                    if base_path.exists():
                        lines.append(f"base_path exists; listing first {DBG_LIST_LIMIT} entries:")
                        lines.extend(safe_list_dir(base_path, limit=DBG_LIST_LIMIT))
                    else:
                        lines.append("base_path does not exist.")
        except Exception as e:
            lines.append(f"error while processing _MEIPASS/base_path: {e}")
        lines.append("")
        try:
            maybe_lib = pathlib.Path(sys.prefix) / "Lib"
            lines.append(f"expected stdlib location: {maybe_lib} (exists={maybe_lib.exists()})")
            ppath = maybe_lib / "pathlib"
            lines.append(f"pathlib __init__ present: {(ppath / '__init__.py').exists()}, path: {ppath}")
        except Exception as e:
            lines.append(f"error checking stdlib paths: {e}")
        lines.append("")
        if exc_info:
            etype, evalue, tb = exc_info
            lines.append("----- EXCEPTION TRACEBACK -----")
            lines.append("".join(traceback.format_exception(etype, evalue, tb)))
        lines.append("\n==== end debug dump ====\n\n\n")
        with open(DEBUG_DUMP_FILE, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    except Exception as e:
        try:
            with open(DEBUG_DUMP_FILE, "w", encoding="utf-8", errors="ignore") as fh:
                fh.write(f"FATAL: write_debug_dump itself failed: {e}\n")
        except Exception:
            pass

if getattr(sys, "frozen", False):
    base_path = pathlib.Path(getattr(sys, "_MEIPASS", "."))
    openpyxl_path = base_path / "openpyxl"
    if openpyxl_path.exists():
        sys.path.insert(0, str(openpyxl_path))
    sys.path.insert(0, str(base_path))
    try:
        write_debug_dump(base_path=base_path, exc_info=None)
    except Exception:
        pass

# ================================================================
# Imports that must come after bootstrap
# ================================================================
from pathlib import Path
import argparse
import pandas as pd
import sqlite3
import time
import numpy as np
import warnings

warnings.simplefilter(action="ignore", category=FutureWarning)

# ---------------------------
# Helpers
# ---------------------------
def script_dir() -> Path:
    """
    Always return the real folder of the Python script (or EXE).
    No fallback to CWD.
    """
    if getattr(sys, "frozen", False):
        # Running as a PyInstaller EXE
        return Path(sys.executable).resolve().parent

    # Running normally as a .py
    try:
        return Path(__file__).resolve().parent
    except Exception:
        # Absolute fallback (rare)
        return Path(os.path.abspath(sys.argv[0])).resolve().parent


def sanitize_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df

def find_sheets_xls(xl, prefix: str):
    return [s for s in xl.sheet_names if s.lower().startswith(prefix.lower())]

def coerce_date_series(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce").dt.normalize()

def atomic_write_csv(df: pd.DataFrame, outpath: Path, encoding="utf-8"):
    outpath.parent.mkdir(parents=True, exist_ok=True)
    tmp = outpath.with_suffix(outpath.suffix + ".tmp")
    df.to_csv(tmp, index=False, encoding=encoding)
    os.replace(tmp, outpath)

def write_sqlite_sqlalchemy(df: pd.DataFrame, db_path: Path, table_name="merged", index_cols=None):
    try:
        from sqlalchemy import create_engine, text
    except Exception as e:
        raise RuntimeError("sqlalchemy not available") from e
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    with engine.begin() as conn:
        conn.execute(text("PRAGMA synchronous = OFF;"))
        conn.execute(text("PRAGMA journal_mode = WAL;"))
        df.to_sql(table_name, conn, if_exists="replace", index=False, method="multi", chunksize=10000)
        if index_cols:
            for col in index_cols:
                safe = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in col)
                try:
                    conn.execute(text(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_{safe} ON {table_name}([{col}]);'))
                except Exception:
                    pass
    engine.dispose()

def write_sqlite_fallback(df: pd.DataFrame, db_path: Path, table_name="merged", index_cols=None):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA synchronous = OFF;")
        cur.execute("PRAGMA journal_mode = WAL;")
        conn.commit()
        df.to_sql(table_name, conn, if_exists="replace", index=False, method="multi", chunksize=10000)
        conn.commit()
    finally:
        try:
            conn.close()
        except Exception:
            pass
    if index_cols:
        conn2 = sqlite3.connect(str(db_path))
        try:
            cur2 = conn2.cursor()
            for col in index_cols:
                safe = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in col)
                try:
                    cur2.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_{safe} ON {table_name}([{col}]);')
                except Exception:
                    pass
            conn2.commit()
        finally:
            conn2.close()

def write_sqlite_fast(df: pd.DataFrame, db_path: Path, table_name="merged", index_cols=None):
    try:
        write_sqlite_sqlalchemy(df, db_path, table_name=table_name, index_cols=index_cols)
    except Exception:
        print("[warn] sqlalchemy unavailable or failed, using fallback sqlite3 writer")
        write_sqlite_fallback(df, db_path, table_name=table_name, index_cols=index_cols)

def safe_group_apply(gb, func, *args, **kwargs):
    try:
        return gb.apply(func, *args, include_groups=False, **kwargs)
    except TypeError:
        return gb.apply(func, *args, **kwargs)

# ---------------------------------------------------------
# Load mitigation_measures.csv 
# ---------------------------------------------------------
def load_mitigation_csv():
    base = script_dir()
    csv_path = base / "Mitigation_measures.csv"

    if not csv_path.exists():
        print(f"[warn] mitigation CSV not found at: {csv_path}")
        # RETURN EMPTY SAFE DF
        return pd.DataFrame(columns=["Department", "Sub-indicator", "light measure"])

    try:
        df = pd.read_csv(csv_path, dtype=str, encoding="latin1")
    except Exception as e:
        print(f"[error] failed to read mitigation CSV: {e}")
        # RETURN EMPTY SAFE DF
        return pd.DataFrame(columns=["Department", "Sub-indicator", "light measure"])

    # Normalize headers
    df = df.rename(columns={c: c.strip() for c in df.columns})

    # Ensure required columns always exist
    for c in ["Department", "Sub-indicator", "light measure"]:
        if c not in df.columns:
            df[c] = ""

    # Normalize text
    df["Department"] = df["Department"].astype(str).str.strip()
    df["Sub-indicator"] = df["Sub-indicator"].astype(str).str.strip()
    df["light measure"] = df["light measure"].astype(str).str.strip()

    return df



MITIGATION_DF = load_mitigation_csv()

# ---------------------------
# Main transformation with robust blank handling
# ---------------------------
def m_like_transformations(df: pd.DataFrame) -> pd.DataFrame:
    """
    Transform merged DataFrame and apply scoring logic.

    Special behaviors:
      - Blank Current Condition => display "Missing Input", exclude from calculation.
      - If ANY row in a (Department, Indicator, Date) group has blank/Select.. =>
          all RESULTS & phase results for that group = "Missing Input".
      - If ANY "Non Negotiable No" in group => score = 0 (for indicator or phase).
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # 1) coerce date column -> 'Date'
    date_col = next((c for c in df.columns if "date" in c.lower()), None)
    if date_col:
        df[date_col] = coerce_date_series(df[date_col])
        if date_col != "Date":
            if "Date" not in df.columns:
                df = df.rename(columns={date_col: "Date"})
            else:
                df["Date"] = df[date_col]
    else:
        df["Date"] = pd.NaT

    # normalize Date
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()

    # 2) Year / Month / Quarter
    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.strftime("%B")
    df["Quarter"] = df["Date"].dt.quarter.map(lambda q: f"Q{q}" if not pd.isna(q) else None)

    # ensure __src_mtime exists and numeric
    if "__src_mtime" not in df.columns:
        df["__src_mtime"] = 0.0
    else:
        df["__src_mtime"] = pd.to_numeric(df["__src_mtime"], errors="coerce").fillna(0.0)

    # ----------------------------
    # DEDUPE by Department, Indicator, Sub-indicator, Year, Month
    # ----------------------------
    dedup_keys = ["Department", "Indicator", "Sub-indicator", "Year", "Month"]
    for k in dedup_keys:
        if k not in df.columns:
            if k in ("Year", "Month"):
                df[k] = pd.NA
            else:
                df[k] = ""
    for k in ("Department", "Indicator", "Sub-indicator"):
        df[k] = df[k].astype(str).fillna("").str.strip()
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")

    sort_cols = ["Department", "Indicator", "Sub-indicator", "Year", "Month", "Date", "__src_mtime"]
    df = df.sort_values(by=sort_cols, ascending=[True, True, True, True, True, True, True], na_position="first")

    before = len(df)
    df = df.drop_duplicates(subset=["Department", "Indicator", "Sub-indicator", "Year", "Month"], keep="last").reset_index(drop=True)
    after = len(df)
    removed = before - after
    print(f"[debug] dedup (year/month grouping) removed {removed} rows; kept {after} rows")

    # ----------------------------
    # Normalize textual fields and handle blanks robustly
    # ----------------------------
    for col in ["Current Condition", "Planned Intervention"]:
        if col in df.columns:
            df[col] = df[col].where(df[col].notna(), "").astype(str).str.strip()
        else:
            df[col] = ""

    # Normalized helper columns for logic
    df["__cc_norm"] = df["Current Condition"].astype(str).str.strip().str.lower()
    df["__pi_norm"] = df["Planned Intervention"].astype(str).str.strip().str.lower()

    # Blank current condition → visible "Missing Input" + logical token "missing input"
    cc_blank_mask = df["__cc_norm"].fillna("").str.strip() == ""
    df.loc[cc_blank_mask, "Current Condition"] = "Missing Input"
    df.loc[cc_blank_mask, "__cc_norm"] = "missing input"

    # Planned Intervention blanks for reference (not used in math directly)
    df["__pi_blank"] = df["__pi_norm"].fillna("").str.strip() == ""

    # ----------------------------------------------------
    # ALWAYS GROUP BY Department + Indicator + Date
    # ----------------------------------------------------
    indicator_col = "Indicator"
    if indicator_col not in df.columns:
        # Fallback search, just in case
        indicator_col = next(
            (c for c in df.columns if "indicator" in c.lower() and "sub" not in c.lower()),
            None
        )

    if indicator_col is None or "Department" not in df.columns or "Date" not in df.columns:
        # If grouping keys are missing, create empty scaffolding and bail out on scoring
        df["CountValid"] = 0
        df["weight-subind"] = 0.0
        df["score-subind"] = 0.0
        df["score indicator"] = 0.0
        df["HasSelectMissing"] = False
        df["RESULTS"] = "Missing Input"
        for pname in ["In progress", "Short term", "Mid term", "Long term"]:
            df[f"{pname} status"] = df["Current Condition"]
            df[f"{pname} weight"] = 0.0
            suffix = pname.lower().replace(" ", "_")
            df[f"{suffix} score"] = 0.0
            df[f"{pname} results"] = "Missing Input"
        return df

    group_keys = ["Department", indicator_col, "Date"]

    # ----------------------------
    # Base tokens and CountValid (for weight-subind)
    # ----------------------------
    valid_tokens = {"yes", "no", "non negotiable no", "not available"}
    df["_is_valid_token"] = df["__cc_norm"].isin(valid_tokens) & df["__cc_norm"].notna()

    counts = (
        df[df["_is_valid_token"]]
        .groupby(group_keys)
        .size()
        .reset_index(name="CountValid")
    )

    df = df.merge(counts, on=group_keys, how="left")
    df["CountValid"] = df["CountValid"].fillna(0).astype(int)

    # weight-subind: 1 / (# of Yes/No/Non Negotiable No in group)
    df["weight-subind"] = 0.0
    mask = df["_is_valid_token"] & (df["CountValid"] > 0)
    df.loc[mask, "weight-subind"] = 1.0 / df.loc[mask, "CountValid"].astype(float)

    # score-subind: only "Yes" contribute weight
    df["score-subind"] = np.where(
        df["__cc_norm"] == "yes",
        df["weight-subind"],
        0.0,
    )

    # ----------------------------
    # Indicator-level aggregation (Department + Indicator + Date)
    # ----------------------------
    ind_agg = (
        df.groupby(group_keys)
        .agg(
            HasNonNegotiableNo=("__cc_norm", lambda s: any(v == "non negotiable no" for v in s)),
            HasSelectMissing=("__cc_norm", lambda s: any((v.startswith("select") or v == "missing input") for v in s)),
            SumScoreSubind=("score-subind", "sum"),
        )
        .reset_index()
    )

    # Excel logic:
    # score indicator = 0 if any NN; else SumScoreSubind
    ind_agg["score indicator"] = ind_agg.apply(
        lambda r: 0.0 if r["HasNonNegotiableNo"] else float(r["SumScoreSubind"]),
        axis=1,
    )

    # Merge back
    df = df.merge(
        ind_agg[group_keys + ["HasNonNegotiableNo", "HasSelectMissing", "score indicator"]],
        on=group_keys,
        how="left",
    )

    # ----------------------------
    # RESULTS (indicator-level, per row but constant within group)
    # ----------------------------
    def indicator_result(row):
        if bool(row.get("HasSelectMissing", False)):
            return "Missing Input"
        try:
            sc = float(row.get("score indicator", 0.0) or 0.0)
        except Exception:
            sc = 0.0
        if sc >= 0.999999:
            return "Green"
        if sc >= 0.59999:
            return "Yellow"
        return "Red"

    df["RESULTS"] = df.apply(indicator_result, axis=1)

    # ----------------------------
    # PHASES: per-row status + weight
    # ----------------------------
    phase_triggers = {
        # IF(PI = in progress, "Yes", CC)
        "In progress": {"in progress", "in-progress"},
        # IF(PI in {short-term, in progress}, "Yes", CC)
        "Short term": {"short-term", "short term", "in progress", "in-progress"},
        # IF(PI in {short-term, in progress, mid-term}, "Yes", CC)
        "Mid term": {"short-term", "short term", "in progress", "in-progress", "mid-term", "mid term"},
        # IF(PI in {short-term, in progress, mid-term, long-term}, "Yes", CC)
        "Long term": {
            "short-term", "short term",
            "in progress", "in-progress",
            "mid-term", "mid term",
            "long-term", "long term",
        },
    }

    def per_row_status(pi_norm, cc_value, triggers):
        """
        Excel behavior:
        =IF(PI in triggers, "Yes", Current Condition)
        """
        pi = (pi_norm or "").strip().lower()
        if pi in triggers:
            return "Yes"
        return (cc_value or "")

    for pname, triggers in phase_triggers.items():
        status_col = f"{pname} status"
        weight_col = f"{pname} weight"

        df[status_col] = df.apply(
            lambda r, t=triggers: per_row_status(r["__pi_norm"], r["Current Condition"], t),
            axis=1,
        )
        df[weight_col] = np.where(
            df[status_col].astype(str).str.strip().str.lower() == "yes",
            df["weight-subind"],
            0.0,
        )

    # ----------------------------
    # Phase aggregation (per Department + Indicator + Date)
    # ----------------------------
    def phase_agg(group):
        rec = {}
        for pname in phase_triggers.keys():
            status_col = f"{pname} status"
            weight_col = f"{pname} weight"
            suffix = pname.lower().replace(" ", "_")

            statuses = group[status_col].astype(str).str.lower().str.strip()
            has_nonneg = (statuses == "non negotiable no").any()
            has_select = statuses.apply(lambda s: s.startswith("select") or s == "missing input").any()
            sumw = float(group[weight_col].sum())

            rec[f"HasSelectMissing_{suffix}"] = has_select
            rec[f"HasNonNegotiableNo_{suffix}"] = has_nonneg
            rec[f"Sum{pname.replace(' ', '')}Weight"] = sumw

        return pd.Series(rec)

    grouped_phase = safe_group_apply(df.groupby(group_keys), phase_agg).reset_index()

    # Phase scores: 0 if any NN, else sum of weights
    for pname in phase_triggers.keys():
        suffix = pname.lower().replace(" ", "_")
        sumcol = f"Sum{pname.replace(' ', '')}Weight"
        nncol = f"HasNonNegotiableNo_{suffix}"
        scorecol = f"{suffix} score"

        grouped_phase[scorecol] = grouped_phase.apply(
            lambda r, sc=sumcol, nc=nncol: 0.0 if r[nc] else float(r[sc]),
            axis=1,
        )

    # Merge phase aggregates back
    df = df.merge(grouped_phase, on=group_keys, how="left")

    # ----------------------------
    # Phase results (respect global HasSelectMissing override)
    # ----------------------------
    def phase_result(row, suffix):
        # Global override: if any CC = Select.. or Missing Input in group
        if bool(row.get("HasSelectMissing", False)):
            return "Missing Input"
        try:
            sc = float(row.get(f"{suffix} score", 0.0) or 0.0)
        except Exception:
            sc = 0.0
        if sc >= 0.999999:
            return "Green"
        if sc >= 0.6:
            return "Yellow"
        return "Red"

    for pname in phase_triggers.keys():
        suffix = pname.lower().replace(" ", "_")
        result_col = f"{pname} results"
        df[result_col] = df.apply(lambda r, s=suffix: phase_result(r, s), axis=1)

    # ----------------------------
    # Alerts & mitigation based on __cc_norm
    # ----------------------------
    def alert_maker(r):
        sa = str(r.get("__cc_norm", "")).strip().lower()
        sub = r.get("Sub-indicator", "")
        if sa in ("no", "non negotiable no", "not available"):
            return f"ALERT: {sub}"
        return ""

    def mitigation_maker(r):
        # Condition must be one of the three alert cases
        sa = str(r.get("__cc_norm", "")).strip().lower()
        if sa not in ("no", "non negotiable no", "not available"):
            return ""

        dept = str(r.get("Department", "")).strip()
        sub  = str(r.get("Sub-indicator", "")).strip()

        # Lookup in the loaded mitigation CSV
        match = MITIGATION_DF[
            (MITIGATION_DF["Department"] == dept) &
            (MITIGATION_DF["Sub-indicator"] == sub)
        ]

        if len(match) == 0:
            return ""    # no match → return empty as you requested

        # Return light measure text
        return match.iloc[0].get("light measure", "")


    df["Alert"] = df.apply(alert_maker, axis=1)
    df["light / rapid mitigation measure"] = df.apply(mitigation_maker, axis=1)
    df["new light mitigation"] = df["Alert"].apply(lambda x: x if x else "")
    df["IsAlert"] = df["Alert"].astype(str).str.strip().apply(lambda x: bool(x))

    # ----------------------------
    # Color mapping (treat 'missing input' and select* similarly)
    # ----------------------------
    def color_for(v):
        s = str(v).strip().lower()
        if s == "yes":
            return "Green"
        if s == "no":
            return "LightRed"
        if s.startswith("select") or s == "missing input" or s == "":
            return "Missing Input white"
        if s in ("na", "n/a"):
            return "Not Used white"
        if s == "not available":
            return "DarkGray"
        if s == "non negotiable no":
            return "Red"
        if s == "not applicable":
            return "LightGray"
        return "white"

    df["Self-A-Colors"] = df["__cc_norm"].apply(color_for) if "__cc_norm" in df.columns else "white"
    df["Progress-Color"] = (
        df["In progress status"].apply(lambda x: color_for(x) if pd.notna(x) else "")
        if "In progress status" in df.columns else ""
    )
    df["Short-Color"] = (
        df["Short term status"].apply(lambda x: color_for(x) if pd.notna(x) else "")
        if "Short term status" in df.columns else ""
    )
    df["Mid-Color"] = (
        df["Mid term status"].apply(lambda x: color_for(x) if pd.notna(x) else "")
        if "Mid term status" in df.columns else ""
    )
    df["Long-Color"] = (
        df["Long term status"].apply(lambda x: color_for(x) if pd.notna(x) else "")
        if "Long term status" in df.columns else ""
    )

    # ----------------------------
    # Cleanup helpers (remove internal flags)
    # ----------------------------
    helpers_to_drop = ["_is_valid_token"]
    helpers_present = [h for h in helpers_to_drop if h in df.columns]
    if helpers_present:
        try:
            df.drop(columns=helpers_present, inplace=True)
        except Exception:
            pass

    # remove internal markers we don't want in final CSV
    for h in ["__cc_norm", "__pi_norm", "__pi_blank", "__cc_blank"]:
        if h in df.columns:
            try:
                df.drop(columns=[h], inplace=True)
            except Exception:
                pass

    return df

# ---------------------------------------------------------
# Helper: list database_*/infocard_* files from folder
# ---------------------------------------------------------
def list_files(base_folder: Path, recursive: bool = False):
    """
    Return all Excel and CSV files that may contain database_/infocard_ sheets.
    Supports .xlsm (macro-enabled Excel files).
    Filename does NOT matter — the sheet names decide.
    """
    valid_ext = {".xls", ".xlsx", ".xlsm", ".csv"}
    pattern = "**/*" if recursive else "*"

    files = []
    for p in base_folder.glob(pattern):
        if p.is_file() and p.suffix.lower() in valid_ext:
            files.append(p)

    return sorted(files)

# ---------------------------
# Main: read files, tag with __src_mtime, concat, transform, join InfoCard, write outputs
# ---------------------------
def main(argv=None):
    try:
        if argv is None:
            parser = argparse.ArgumentParser()
            base = script_dir()
            candidate1 = base.parent / "User Forms"
            candidate2 = base / "User Forms"
            if candidate1.exists():
                default_folder = str(candidate1)
            elif candidate2.exists():
                default_folder = str(candidate2)
            else:
                default_folder = "User Forms"
            parser.add_argument("--folder", "-f", default=default_folder, help="Folder containing forms")
            parser.add_argument("--out-csv", default="merged.csv")
            parser.add_argument("--out-db", default="merged.sqlite")
            parser.add_argument("--table", default="merged")
            parser.add_argument("--max-age-minutes", type=int, default=0)
            parser.add_argument("--index-cols", nargs="*", default=[])
            parser.add_argument("--recursive", action="store_true")
            parser.add_argument("--debug", action="store_true")
            if "ipykernel" in sys.modules:
                args = parser.parse_args([])
            else:
                args = parser.parse_args()
        else:
            if isinstance(argv, dict):
                args = argparse.Namespace(**argv)
            else:
                args = argv

        base_dir = script_dir()
        base_folder = Path(args.folder)
        if not base_folder.is_absolute():
            base_folder = (base_dir / base_folder).resolve()

        out_csv = (base_dir / args.out_csv).resolve()
        out_db = (base_dir / args.out_db).resolve()

        print(f"[info] script dir: {base_dir}")
        print(f"[info] scanning folder: {base_folder} (recursive={args.recursive})")
        if args.max_age_minutes > 0 and out_csv.exists():
            age = (time.time() - out_csv.stat().st_mtime) / 60.0
            if age < args.max_age_minutes:
                print(f"[skip] {out_csv.name} is fresh ({age:.1f} min).")
                return 0

        if not base_folder.exists():
            print(f"[error] folder not found: {base_folder}", file=sys.stderr)
            return 2

        files = list_files(base_folder, recursive=args.recursive)
        print(f"[info] found {len(files)} candidate files.")
        if len(files) == 0:
            print("[info] no matching files found in folder.")
            for i, f in enumerate(sorted(base_folder.iterdir())):
                if i >= 50:
                    break
                print("  ", f.name)
            return 0

        for f in files:
            print("  -", f)

        data_frames = []
        info_frames = []

        try:
            for f in files:
                try:
                    try:
                        file_mtime = f.stat().st_mtime
                    except Exception:
                        file_mtime = time.time()
                    if f.suffix.lower() == ".csv":
                        df = pd.read_csv(f, dtype=str)
                        df = sanitize_cols(df)
                        df["__src_file"] = str(f.name)
                        df["__src_mtime"] = file_mtime
                        data_frames.append(df)
                    else:
                        xls = pd.ExcelFile(f, engine="openpyxl")
                        print(f"[debug] {f.name} sheets: {xls.sheet_names}")
                        db_sheets = find_sheets_xls(xls, "database_")
                        for s in db_sheets:
                            df = pd.read_excel(xls, sheet_name=s, dtype=str)
                            df = sanitize_cols(df)
                            df["__src_file"] = str(f.name)
                            df["__src_mtime"] = file_mtime
                            data_frames.append(df)
                        inf_sheets = find_sheets_xls(xls, "infocard_") + find_sheets_xls(xls, "infocad_")
                        for s in inf_sheets:
                            df = pd.read_excel(xls, sheet_name=s, dtype=str)
                            df = sanitize_cols(df)
                            df["__src_file"] = str(f.name)
                            df["__src_mtime"] = file_mtime
                            info_frames.append(df)
                except Exception as e:
                    print(f"[warn] failed read {f.name}: {e}", file=sys.stderr)
                    if args.debug:
                        traceback.print_exc()

            if not data_frames:
                print("[error] no database_ sheets found", file=sys.stderr)
                return 1

            # union columns & concat DB frames
            all_cols = []
            for d in data_frames:
                for c in d.columns:
                    if c not in all_cols:
                        all_cols.append(c)
            aligned = [d.reindex(columns=all_cols) for d in data_frames]
            merged = pd.concat(aligned, ignore_index=True, sort=False)
            merged = sanitize_cols(merged)

            # standardize Department column
            dept_col = next((c for c in merged.columns if "department" in c.lower()), None)
            if dept_col and dept_col != "Department":
                if "Department" not in merged.columns:
                    merged = merged.rename(columns={dept_col: "Department"})
            if "Department" in merged.columns:
                merged["Department"] = merged["Department"].astype(str).where(merged["Department"].notna(), "").str.strip()

            # combine InfoCard frames (preserve Data Collection Dates)
            info_merged = None
            right_date_col = None
            if info_frames:
                info_cols = []
                for d in info_frames:
                    for c in d.columns:
                        if c not in info_cols:
                            info_cols.append(c)
                aligned_info = [d.reindex(columns=info_cols) for d in info_frames]
                info_merged = pd.concat(aligned_info, ignore_index=True, sort=False)
                info_merged = sanitize_cols(info_merged)
                info_date_col = next((c for c in info_merged.columns if "data collection" in c.lower()), None)
                if info_date_col:
                    info_merged[info_date_col] = coerce_date_series(info_merged[info_date_col])
                    right_date_col = info_date_col
                else:
                    right_date_col = "Data Collection Dates"
                    info_merged[right_date_col] = pd.NaT
                dept_info = next((c for c in info_merged.columns if "department" in c.lower()), None)
                if dept_info and dept_info != "Department":
                    if "Department" not in info_merged.columns:
                        info_merged = info_merged.rename(columns={dept_info: "Department"})
                if "Department" in info_merged.columns:
                    info_merged["Department"] = info_merged["Department"].astype(str).where(info_merged["Department"].notna(), "").str.strip()
                info_merged[right_date_col] = pd.to_datetime(info_merged[right_date_col], errors="coerce").dt.normalize()
                print(f"[debug] combined InfoCard rows={len(info_merged):,} columns={info_merged.columns.tolist()}")
                preview_cols = ["Department", right_date_col] if right_date_col in info_merged.columns else ["Department"]
                print(info_merged.loc[:, info_merged.columns.intersection(preview_cols)].head(5))

            # IMPORTANT FIX:
            # Avoid converting NaN to 'nan' strings. Normalize object columns but preserve empties as ''.
            for c in merged.columns:
                if merged[c].dtype == object:
                    merged[c] = merged[c].where(merged[c].notna(), "").astype(str).str.strip()

            # apply transformations
            transformed = m_like_transformations(merged)

            # normalize transformed keys
            if "Date" in transformed.columns:
                transformed["Date"] = pd.to_datetime(transformed["Date"], errors="coerce").dt.normalize()
            if "Department" in transformed.columns:
                transformed["Department"] = transformed["Department"].astype(str).where(transformed["Department"].notna(), "").str.strip()

            # join InfoCard using Data Collection Dates (preserve original column name)
            if info_merged is not None and "Department" in transformed.columns and "Date" in transformed.columns:
                info_cols_to_keep = [c for c in info_merged.columns if c not in ("Department", right_date_col)]
                info_for_join = info_merged[["Department", right_date_col] + info_cols_to_keep].copy()
                info_for_join = info_for_join.drop_duplicates(subset=["Department", right_date_col])
                transformed = transformed.merge(
                    info_for_join,
                    left_on=["Department", "Date"],
                    right_on=["Department", right_date_col],
                    how="left",
                    suffixes=("", "_InfoCard")
                )
                if right_date_col in transformed.columns and right_date_col != "Date":
                    transformed = transformed.drop(columns=[right_date_col])
                print("[info] InfoCard joined; preview InfoCard-derived columns:", [c for c in transformed.columns if c.endswith("_InfoCard")][:10])
            else:
                print("[info] no InfoCard joined (none found or join keys missing)")

            # write CSV
            try:
                atomic_write_csv(transformed, out_csv)
                print(f"[ok] wrote CSV: {out_csv} rows={len(transformed):,}")
            except Exception as e:
                print(f"[error] writing CSV: {e}", file=sys.stderr)
                if args.debug:
                    traceback.print_exc()
                write_debug_dump(base_path=base_folder, exc_info=sys.exc_info())
                return 3

            # write sqlite
            try:
                write_sqlite_fast(transformed, out_db, table_name=args.table, index_cols=args.index_cols)
                print(f"[ok] wrote SQLite DB: {out_db}")
            except Exception as e:
                print(f"[warn] sqlite write failed: {e}", file=sys.stderr)
                if args.debug:
                    traceback.print_exc()

            return 0

        except Exception as e:
            print("[fatal] unexpected error:", e, file=sys.stderr)
            write_debug_dump(base_path=base_folder if 'base_folder' in locals() else None, exc_info=sys.exc_info())
            if "args" in locals() and getattr(args, "debug", False):
                traceback.print_exc()
            return 9

    except Exception as e_outer:
        write_debug_dump(base_path=None, exc_info=sys.exc_info())
        raise

if __name__ == "__main__":
    # avoid raising SystemExit inside Jupyter / ipykernel
    if "ipykernel" in sys.modules:
        main()
    else:
        sys.exit(main())


# In[ ]:





# In[ ]:





# In[ ]:




