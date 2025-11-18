#!/usr/bin/env python
# coding: utf-8

import os
import time
import traceback
from datetime import datetime
from fpdf import FPDF
import plotly.io as pio

# --- Import figure extractors from each tab ---
from tab1_current import get_figures as get_tab1_figures
from tab2_visualization import get_figures as get_tab2_figures
# ===============================================================
#  PATHS
# ===============================================================
#  PATHS 
#  RRA/
#   ├── Database/
#   │     └── tabs/export.py   
#   ├── Exports/
# ===============================================================

# Path to export.py → RRA/Database/tabs
EXPORT_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Path to Database folder → one level up from tabs/
DATABASE_DIR = os.path.dirname(EXPORT_SCRIPT_DIR)

# Path to project root → one level up from Database
PROJECT_ROOT = os.path.dirname(DATABASE_DIR)

# Now Database and Exports are on the SAME level
EXPORTS_FOLDER = os.path.join(PROJECT_ROOT, "Exports")
os.makedirs(EXPORTS_FOLDER, exist_ok=True)

PROGRESS_FILE = os.path.join(EXPORTS_FOLDER, "export_progress.txt")

# Font folder lives in tabs/
FONT_DIR = os.path.join(EXPORT_SCRIPT_DIR, "Font")



# ===============================================================
#  PROGRESS WRITER
# ===============================================================
def write_progress(msg=None, pct=None):
    """Write progress message with bar + console output."""
    if pct is not None:
        filled_blocks = int(pct / 10)
        bar = "▮" * filled_blocks + "▯" * (10 - filled_blocks)
        text = f"({pct}%) {bar} {msg}" if msg else f"({pct}%) {bar}"
    else:
        text = msg or "Working..."
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


# ===============================================================
#  PDF CLASS (ABSOLUTE FONT PATHS)
# ===============================================================
class PDF(FPDF):
    def __init__(self):
        super().__init__()

        print(f"[DEBUG] Using font directory: {FONT_DIR}")
        if not os.path.exists(os.path.join(FONT_DIR, "DejaVuSans.ttf")):
            raise FileNotFoundError(f"❌ Missing DejaVuSans.ttf in {FONT_DIR}")

        # Register all fonts with ABSOLUTE paths
        try:
            self.add_font("DejaVu", "", os.path.join(FONT_DIR, "DejaVuSans.ttf"), uni=True)
            self.add_font("DejaVu", "B", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"), uni=True)
            self.add_font("DejaVu", "I", os.path.join(FONT_DIR, "DejaVuSans-Oblique.ttf"), uni=True)
            print("✅ Fonts registered successfully")
        except Exception as e:
            print(f"⚠️ Font registration failed: {e}")
            traceback.print_exc()
            raise

        self.set_font("DejaVu", "", 12)


# ===============================================================
#  MAIN EXPORT FUNCTION
# ===============================================================
def export_dashboard(df):
    """Export dashboard data to PDF with progress tracking."""
    generated_images = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_pdf = os.path.join(EXPORTS_FOLDER, f"RRA_Report_{timestamp}.pdf")

    try:
        write_progress(" Export started...")

        # -------------------------------------------------------
        # Initialize PDF
        # -------------------------------------------------------
        pdf = PDF()
        pdf.set_auto_page_break(auto=True, margin=15)

        # -------------------------------------------------------
        # COVER PAGE
        # -------------------------------------------------------
        pdf.add_page()
        pdf.set_y(25)  # start content lower for consistent margins

        pdf.set_font("DejaVu", "B", 18)
        pdf.cell(0, 12, "Rapid Resilience Assessment Dashboard", ln=True, align="C")
        pdf.ln(5)

        pdf.set_font("DejaVu", "", 12)
        filter_info = f"Total records: {len(df)}"
        generated_on = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        pdf.multi_cell(
            0, 8,
            f"Generated on: {generated_on}\n"
            f"{filter_info}\n\n"
            "This report includes analytical outputs from:\n"
            " - Current Assessment\n"
            " - Visualization Tabs\n\n"
            "It summarizes the Rapid Resilience Assessment (RRA) framework used by ETH Zurich and ICRC "
            "to evaluate healthcare infrastructure resilience through a multidisciplinary approach.\n",
            align="C",
        )

        pdf.ln(5)

        # -------------------------------------------------------
        # INTRO SECTIONS (Contextual Descriptions)
        # -------------------------------------------------------
        sections = [
            ("What is the RRA?",
             "The RRA provides a rapid qualitative overview of a facility’s resilience and identifies critical weaknesses. "
             "It integrates engineering, clinical, and organizational perspectives under stress conditions."),

            ("When to use the RRA?",
             "• Early feasibility or baseline studies\n"
             "• Post-implementation evaluation\n"
             "• Periodic lifecycle reviews\n"
             "• Emergency preparedness and EPAR program design"),

            ("Who should use the RRA?",
             "Designed for ICRC and partner health managers, engineers, and hospital staff. "
             "Assessments are typically conducted by two evaluators (health and engineering profiles)."),

            ("How to use the RRA?",
             "The RRA is an offline Excel tool. Evaluators complete drop-down questions during site visits "
             "using observation and interviews. Automated colors and summaries provide visual feedback."),

            ("Scoring & Results",
             "Each sub-indicator is answered Yes / No / N.N. No / N.A. / Not Available.\n"
             "Colors: Green = 1, Yellow = 0.6–<1, Red < 0.6, Grey = Missing Input."),

            ("Preparation Time",
             "Full assessment ≈ 3–4 days. EPAR-focused versions require less time."),

            ("Why not a final grade?",
             "Resilience is context-dependent. The RRA aims to inform decisions and track progress, "
             "not to rank facilities by a single number.")
        ]

        for title, text in sections:
            pdf.set_font("DejaVu", "B", 13)
            pdf.multi_cell(0, 8, f"\n{title}", align="L")
            pdf.set_font("DejaVu", "", 11)
            pdf.multi_cell(0, 7, text, align="J")
            pdf.ln(4)

        # -------------------------------------------------------
        # CONTACT & FOOTER (no blank page or gap)
        # -------------------------------------------------------
        pdf.set_font("DejaVu", "B", 11)
        pdf.ln(4)
        pdf.cell(0, 8, "Contact", ln=True, align="C")

        pdf.set_font("DejaVu", "", 10)
        pdf.multi_cell(0, 6, "Giulia Celentano – ETH Zurich\nEmail: celgiuli@ethz.ch", align="C")
        
        # small spacing, not a full line break (prevents pushing to new page)
        pdf.ln(2)

        pdf.set_font("DejaVu", "I", 9)
        pdf.multi_cell(
            0, 6,
            "Developed under the HAC2 project: 'Building Resilience in Health Infrastructure' (ETH–ICRC).",
            align="C"
        )

        # ⚙️ Check if we're too low before placing footer
        # (use h-20 for A4: prevents auto-page break)
        current_y = pdf.get_y()
        if current_y > pdf.h - 20:
            pdf.set_y(pdf.h - 20)
        else:
            # align footer closer to content — not too low
            pdf.ln(3)

        # 🧾 Footer line — no forced new page, no vertical overflow
        pdf.set_font("DejaVu", "I", 8)
        pdf.cell(0, 6, "Page 1 • ETH–ICRC RRA Framework 2025", 0, 0, "C")



        # -------------------------------------------------------
        # Ready to continue with figure exports...
        # -------------------------------------------------------
        write_progress("Cover page created successfully.")
        print("Cover page content successfully written.")

        # =======================================================
        # Figures
        # =======================================================
        tabs_to_export = {
            "Current Assessment": get_tab1_figures,
            "Visualization": get_tab2_figures,
        }

        valid_tabs, overall_steps = {}, 0
        for tab_name, get_func in tabs_to_export.items():
            try:
                figs = get_func(df)
                if not figs or not isinstance(figs, list):
                    continue
                valid_tabs[tab_name] = [f for f in figs if f is not None and hasattr(f, "to_dict")]
                overall_steps += len(valid_tabs[tab_name])
                print(f"✅ {tab_name}: {len(valid_tabs[tab_name])} figures ready.")
            except Exception as e:
                print(f"⚠️ Error loading {tab_name}: {e}")
                traceback.print_exc()

        done_steps = 0
        for tab_name, figs in valid_tabs.items():
            pdf.add_page()
            pdf.set_font("DejaVu", "B", 14)
            pdf.cell(0, 10, tab_name, ln=True)
            pdf.ln(5)

            for idx, fig in enumerate(figs, 1):
                img_path = os.path.join(EXPORTS_FOLDER, f"{tab_name}_{idx}.png")
                try:
                    pio.write_image(fig, img_path, format="png", width=1100, height=500, scale=2)
                    generated_images.append(img_path)
                    pdf.image(img_path, x=10, w=190)
                    pdf.ln(5)
                except Exception as e:
                    print(f"⚠️ Failed to export figure {idx}: {e}")
                    traceback.print_exc()
                done_steps += 1
                pct = int((done_steps / overall_steps) * 100)
                write_progress(f"Exporting {tab_name}", pct=pct)

        # =======================================================
        # FIX FONT PATHS BEFORE SAVING
        # =======================================================
        print("🔧 Fixing font paths before saving PDF...")
        for name, font in pdf.fonts.items():
            if not os.path.exists(font["ttffile"]):
                corrected = os.path.join(FONT_DIR, os.path.basename(font["ttffile"]))
                if os.path.exists(corrected):
                    print(f"  🔄 Fixed {name} font path: {corrected}")
                    font["ttffile"] = corrected

        # =======================================================
        # SAVE PDF + CLEANUP
        # =======================================================
        pdf.output(out_pdf)
        write_progress(f" PDF saved to: {out_pdf}", pct=100)
        print(f" PDF successfully saved: {out_pdf}")

        # Wait 10 seconds then remove success message
        time.sleep(10)
        if os.path.exists(PROGRESS_FILE):
            os.remove(PROGRESS_FILE)
        print("🧹 Progress file removed after success.")

        # Cleanup images
        for img in generated_images:
            try:
                if os.path.exists(img):
                    os.remove(img)
                    print(f"🧹 Deleted temporary image: {os.path.basename(img)}")
            except Exception as e:
                print(f"⚠️ Could not delete {img}: {e}")

        print(" Export process completed cleanly.")
        return out_pdf

    # ===========================================================
    # FAILURE HANDLER — CLEANUP ON ERROR
    # ===========================================================
    except Exception as e:
        msg = f"❌ Export failed: {e}"
        write_progress(msg)
        traceback.print_exc()

        # --- Cleanup even on failure ---
        print("🧹 Cleaning up after failure...")
        for img in generated_images:
            try:
                if os.path.exists(img):
                    os.remove(img)
                    print(f"🗑️ Deleted: {os.path.basename(img)}")
            except Exception:
                pass

        if os.path.exists(PROGRESS_FILE):
            os.remove(PROGRESS_FILE)
            print("🗑️ Progress file removed after failure.")

        return None
