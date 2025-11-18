from dash import html

def layout(_=None):
    def section(title, content):
        """Helper to create consistently styled gray/white sections"""
        return html.Div([
            html.H3(title, style={
                "color": "#1e293b",
                "marginBottom": "10px",
                "fontSize": "19px",
                "fontWeight": "700",
                "letterSpacing": "0.3px",
                "fontFamily": "'Inter', sans-serif",
            }),
            html.P(content, style={
                "margin": "0",
                "fontSize": "15px",
                "color": "#475569",
                "whiteSpace": "pre-line",
                "lineHeight": "1.7",
                "fontFamily": "'Inter', sans-serif",
            })
        ], style={
            "backgroundColor": "#ffffff",
            "borderLeft": "5px solid #94a3b8",
            "padding": "18px 24px",
            "marginBottom": "20px",
            "borderRadius": "12px",
            "boxShadow": "0 4px 16px rgba(0,0,0,0.06)",
        })

    return html.Div([
        # ---------------- HEADER ----------------
        html.H1(
            "Rapid Resilience Assessment Checklist (RRA)",
            style={
                "textAlign": "center",
                "marginBottom": "25px",
                "fontWeight": "800",
                "fontSize": "clamp(26px, 5vw, 34px)",
                "background": "linear-gradient(135deg, #2d3748 0%, #4a5568 100%)",
                "WebkitBackgroundClip": "text",
                "WebkitTextFillColor": "transparent",
                "fontFamily": "'Inter', sans-serif",
            },
        ),

        section("PROJECT INFORMATION and additional documents", """
The Rapid Resiliency Assessment checklist (RRA) is a decision-support tool designed to support a light but large coverage
assessment of health infrastructure resilience. It is evidence-based and qualitative, integrating clinical, engineering,
infrastructural, organizational, and social dimensions under stress or shock conditions.
Developed by ETH Zurich within the project HAC2 “Building Resilience in Health Infrastructure” (ETH-ICRC).
"""),

        section("WHAT is the RRA?", """
The RRA provides a rapid qualitative overview of a facility’s overall resilience and identifies critical weaknesses.
It is structured across 11 thematic tabs (General Building, Power, Water, Biomedical, CSSD, Blood Bank, Pharmacy, Support
Services, Management, Staff & Capacity). These correspond to the “6 S’s” framework:
Space, Strategic Organization, Service, Staff, Stock and Supply, and Society.
"""),

        section("WHEN to use the RRA?", """
The RRA can be applied at multiple stages:
• Early feasibility or baseline studies
• After project implementation to measure impact
• Periodically during the facility life cycle to track system changes
• After ICRC exit to assess sustained resilience
• During EPAR program design for emergency preparedness.
"""),

        section("WHO should use the RRA?", """
Intended for ICRC and local partners in health-infrastructure programs.
Typically compiled by Health and WatHab managers, engineers, and hospital staff with approval of management.
Two evaluators (engineering + health profiles) are sufficient to complete the assessment in parallel.
"""),

        section("HOW to use the RRA?", """
The tool is an offline Excel dashboard; no login or internet connection required.
Assessors complete drop-down questions during onsite visits using direct observation and key-informant interviews.
Notes and verification fields capture qualitative evidence and enable automated color-coded outputs.
"""),

        section("SELF-ASSESSMENT and GRADING", """
Each sub-indicator is answered as Yes / No / Non-Negotiable No / Not Available / Not Applicable.
Automatic indicator colors:
Red (< 0.6) Yellow (0.6 – < 1) Green (= 1) Light Grey = Incomplete / Missing Input.
"""),

        section("RESULTS, NOTES, ALERTS and FEEDBACK", """
The dashboard produces:
• Self-assessment notes and color-coded results (sub-indicator & indicator levels)
• Automated alerts for “No” or “Non-Negotiable No”
• EPAR-specific recommendations and cross-indicator warnings
• Project-level summaries for quick overviews.
"""),

        section("WARNINGS and NOTES", """
Some questions may not apply to all contexts (mark as N.A.).
Quantitative thresholds are not provided, as facility needs vary widely.
The tool captures interdependencies between domains—do not separate worksheets.
"""),

        section("HOW RAPID is RAPID? Preparation Guidelines", """
Full assessment ≈ 3–4 days (single evaluator).
Review template, schedule interviews, collect supporting docs, and split questions among evaluators before site visit.
EPAR-focused versions require less time.
"""),

        section("WHY does the RRA NOT provide a final grade?", """
The RRA does not assign a single score because resilience is context-specific.
Its purpose is to inform decision-making, not to compare facilities.
It promotes iterative self-assessment over time to track internal improvement.
"""),

        # ---------------- CONTACT ----------------
        html.Div([
            html.H4("Contact", style={
                "color": "#1e293b",
                "marginBottom": "6px",
                "fontFamily": "'Inter', sans-serif",
            }),
            html.P(
                "For further information: celgiuli@ethz.ch  –  Giulia Celentano (ETH Zurich)",
                style={
                    "margin": "0",
                    "fontWeight": "600",
                    "color": "#334155",
                    "fontFamily": "'Inter', sans-serif",
                }
            )
        ], style={
            "marginTop": "30px",
            "textAlign": "center",
            "background": "rgba(248,250,252,0.7)",
            "padding": "16px 20px",
            "borderRadius": "12px",
            "boxShadow": "0 4px 12px rgba(0,0,0,0.05)",
            "border": "1px solid rgba(226,232,240,0.6)",
        })
    ],
    style={
        "padding": "30px 80px",
        "backgroundColor": "#f9fafb",
        "fontFamily": "'Inter', sans-serif",
        "lineHeight": "1.6",
        "color": "#1e293b"
    })
