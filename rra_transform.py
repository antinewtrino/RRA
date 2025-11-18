import pandas as pd
import numpy as np

def m_like_transformations(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lightweight, Dash-side clone of the ETL logic with fixes:
      - Correct CountValid grouping (Department + Indicator [+ Date if present])
      - Phase-level Missing Input logic (PI blanks or 'select*' / 'missing input')
      - Non-Negotiable No handling per phase
      - 'not available' excluded from CountValid
      - Exact color tokens to match ETL
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # --- normalize required columns ---
    for col in ["Department", "Indicator", "Sub-indicator", "Current Condition", "Planned Intervention"]:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].where(df[col].notna(), "").astype(str).str.strip()

    # Optional Date (if present, we’ll group by it)
    date_col = None
    for c in df.columns:
        if c.lower() == "date":
            date_col = "Date"
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
            break

    # drop any pre-existing result columns
    drop_cols = [
        "In progress results","Short term results","Mid term results","Long term results",
        "RESULTS","score indicator"
    ]
    df.drop(columns=[c for c in drop_cols if c in df.columns], errors="ignore", inplace=True)

    # --- normalize tokens ---
    df["__cc_norm"] = df["Current Condition"].str.lower()
    df["__pi_norm"] = df["Planned Intervention"].str.lower()

    cc_blank = df["__cc_norm"].isin(["", "nan"])
    df.loc[cc_blank, "Current Condition"] = "Missing Input"
    df.loc[cc_blank, "__cc_norm"] = "missing input"

    df["__pi_blank"] = df["__pi_norm"].isin(["", "nan"])

    # --- weighting: CountValid over proper keys ---
    valid_tokens = {"yes", "no", "non negotiable no", "not available"}

    df["_is_valid"] = df["__cc_norm"].isin(valid_tokens)

    group_keys_for_count = ["Department", "Indicator"]
    if date_col:
        group_keys_for_count.append("Date")

    # count valid within group
    df["_count_valid"] = (
        df.groupby(group_keys_for_count)["_is_valid"]
          .transform(lambda s: s.sum())
)
    df["_count_valid"] = df["_count_valid"].fillna(0)

    df["weight-subind"] = np.where(
        df["_is_valid"] & (df["_count_valid"] > 0), 1.0 / df["_count_valid"], 0.0
    )
    df["score-subind"] = np.where(df["__cc_norm"] == "yes", df["weight-subind"], 0.0)

    # --- phases ---
    phases = [
        {"Name": "In progress", "Triggers": {"in progress", "in-progress"}},
        {"Name": "Short term",  "Triggers": {"short term", "short-term", "in progress", "in-progress"}},
        {"Name": "Mid term",    "Triggers": {"mid term", "mid-term", "short term", "short-term", "in progress", "in-progress"}},
        {"Name": "Long term",   "Triggers": {"long term", "long-term", "mid term", "mid-term", "short term", "short-term", "in progress", "in-progress"}},
    ]

    def per_row_status(pi_norm, cc_norm, triggers):
        return "yes" if pi_norm in triggers else (cc_norm or "")

    for p in phases:
        pname = p["Name"]
        stcol = f"{pname} status"
        wtcol = f"{pname} weight"
        df[stcol] = df.apply(lambda r, t=p["Triggers"]: per_row_status(r["__pi_norm"], r["__cc_norm"], t), axis=1)
        df[wtcol] = np.where(df[stcol].str.lower() == "yes", df["weight-subind"], 0.0)

    # --- aggregation (bars) over proper keys ---
    group_keys = ["Department", "Indicator"]
    if date_col:
        group_keys.append("Date")

    def agg_indicator(gr):
        rec = {}

        # indicator-level overall
        cc_vals = gr["__cc_norm"].tolist()
        has_nonneg_indicator = any(c == "non negotiable no" for c in cc_vals)
        has_select_missing_indicator = any(c.startswith("select") or c == "missing input" for c in cc_vals) or any(gr["__pi_blank"])

        # per phase
        for p in phases:
            pname = p["Name"]
            stcol = f"{pname} status"
            wtcol = f"{pname} weight"

            statuses = gr[stcol].str.lower().tolist()
            weights = gr[wtcol].astype(float).tolist()

            has_nonneg_phase = any(s == "non negotiable no" for s in statuses)
            has_select_missing_phase = any(s.startswith("select") or s == "missing input" for s in statuses) or any(gr["__pi_blank"])

            if has_select_missing_phase:
                color = "Missing Input"
            elif has_nonneg_phase:
                color = "Red"
            else:
                sumw = float(np.nansum(weights))
                if sumw >= 0.999999:
                    color = "Green"
                elif sumw >= 0.6:
                    color = "Yellow"
                else:
                    color = "Red"
            rec[f"{pname} results"] = color

        # indicator RESULTS
        if has_select_missing_indicator:
            res_color = "Missing Input"
            total = 0.0
        elif has_nonneg_indicator:
            res_color = "Red"
            total = 0.0
        else:
            total = float(np.nansum(gr["score-subind"]))
            if total >= 0.999999:
                res_color = "Green"
            elif total >= 0.6:
                res_color = "Yellow"
            else:
                res_color = "Red"

        rec["score indicator"] = total
        rec["RESULTS"] = res_color
        return pd.Series(rec)

    grouped = df.groupby(group_keys, as_index=False).apply(agg_indicator)
    df = df.merge(grouped, on=group_keys, how="left")

    # --- color mapping for per-row dots (unchanged, but exact tokens) ---
    def color_for(v):
        s = str(v).strip().lower()
        if s == "yes":
            return "Green"
        if s == "no":
            return "LightRed"
        if s == "non negotiable no":
            return "Red"
        if s in ("missing input", ""):
            return "Missing Input"
        if s in ("not applicable", "na", "n/a"):
            return "LightGrey"
        if s == "not available":
            return "DarkGray"
        return "Missing Input"

    df["Self-A-Colors"]   = df["__cc_norm"].apply(color_for)
    df["Progress-Color"]  = df["In progress status"].apply(color_for)
    df["Short-Color"]     = df["Short term status"].apply(color_for)
    df["Mid-Color"]       = df["Mid term status"].apply(color_for)
    df["Long-Color"]      = df["Long term status"].apply(color_for)

    # tidy
    df.drop(columns=["_is_valid","_count_valid"], errors="ignore", inplace=True)

    keep = [
        "Department","Indicator","Sub-indicator"
    ] + (["Date"] if date_col else []) + [
        "weight-subind","score-subind",
        "In progress results","Short term results","Mid term results","Long term results",
        "RESULTS",
        "Self-A-Colors","Progress-Color","Short-Color","Mid-Color","Long-Color",
    ]
    return df[[c for c in keep if c in df.columns]]
