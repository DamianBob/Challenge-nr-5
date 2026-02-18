"""
Export final results as Excel workbook with 6 sheets.

Inputs:
  .tmp/reclassified_matches.csv
  .tmp/qc_report.csv
  .tmp/summary_stats.json
  .tmp/human_review_sheet.csv (optional)

Outputs:
  Supplier_Verification_Results.xlsx
"""

import json
import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")
OUTPUT_PATH = os.path.join(BASE_DIR, "Supplier_Verification_Results.xlsx")

# Key columns for the Resolved Matches sheet (ordered)
RESOLVED_COLUMNS = [
    "input_row_key",
    "input_company_name",
    "input_main_country_code",
    "input_main_country",
    "input_main_city",
    "match_status",
    "matched_company_name",
    "matched_veridion_id",
    "confidence_score",
    "resolution_tier",
    "match_rationale",
    "needs_review",
    "main_country_code",
    "main_country",
    "main_city",
    "website_url",
    "website_domain",
    "revenue",
    "revenue_type",
    "employee_count",
    "employee_count_type",
    "main_industry",
    "main_sector",
    "main_business_category",
    "naics_2022_primary_label",
    "year_founded",
    "company_type",
    "primary_phone",
    "primary_email",
    "linkedin_url",
    "generated_description",
    "duplicate_vid_conflict",
    "last_updated_at",
]

QC_COLUMNS = [
    "input_row_key",
    "veridion_id",
    "company_name",
    "check_name",
    "severity",
    "details",
    "field_name",
    "field_value",
]

HUMAN_REVIEW_COLUMNS = [
    "input_row_key",
    "input_company_name",
    "input_country",
    "input_city",
    "candidate_rank",
    "candidate_name",
    "candidate_veridion_id",
    "composite_score",
    "name_score",
    "country_score",
    "city_score",
    "is_current_match",
    "review_reason",
    "human_decision",
]


def main():
    print("Exporting deliverables to Excel...")

    # Load reclassified matches (with match_status column)
    resolved_path = os.path.join(TMP_DIR, "reclassified_matches.csv")
    df_resolved = pd.read_csv(resolved_path, dtype=str, keep_default_na=True)

    # Select and order columns (only those that exist)
    available_cols = [c for c in RESOLVED_COLUMNS if c in df_resolved.columns]
    df_resolved_export = df_resolved[available_cols].copy()

    # Convert numeric columns for better Excel formatting
    for col in ["confidence_score", "revenue"]:
        if col in df_resolved_export.columns:
            df_resolved_export[col] = pd.to_numeric(df_resolved_export[col], errors="coerce")

    for col in ["employee_count", "year_founded", "resolution_tier", "input_row_key"]:
        if col in df_resolved_export.columns:
            df_resolved_export[col] = pd.to_numeric(df_resolved_export[col], errors="coerce")

    # Sort by input_row_key
    if "input_row_key" in df_resolved_export.columns:
        df_resolved_export = df_resolved_export.sort_values("input_row_key")

    # Load QC report
    qc_path = os.path.join(TMP_DIR, "qc_report.csv")
    if os.path.exists(qc_path):
        df_qc = pd.read_csv(qc_path, dtype=str, keep_default_na=True)
        available_qc = [c for c in QC_COLUMNS if c in df_qc.columns]
        df_qc_export = df_qc[available_qc].copy()
    else:
        df_qc_export = pd.DataFrame(columns=QC_COLUMNS)

    # Load human review sheet
    human_review_path = os.path.join(TMP_DIR, "human_review_sheet.csv")
    if os.path.exists(human_review_path):
        df_human = pd.read_csv(human_review_path, dtype=str, keep_default_na=True)
        # Convert score columns to numeric for Excel
        for col in ["composite_score", "name_score", "country_score", "city_score"]:
            if col in df_human.columns:
                df_human[col] = pd.to_numeric(df_human[col], errors="coerce")
        if "candidate_rank" in df_human.columns:
            df_human["candidate_rank"] = pd.to_numeric(df_human["candidate_rank"], errors="coerce")
        if "input_row_key" in df_human.columns:
            df_human["input_row_key"] = pd.to_numeric(df_human["input_row_key"], errors="coerce")
    else:
        df_human = pd.DataFrame(columns=HUMAN_REVIEW_COLUMNS)

    # Load summary stats
    stats_path = os.path.join(TMP_DIR, "summary_stats.json")
    summary_stats = {}
    if os.path.exists(stats_path):
        with open(stats_path, "r", encoding="utf-8") as f:
            summary_stats = json.load(f)

    # Build summary sheet data
    summary_rows = []

    # Section: Overview
    summary_rows.append({"Metric": "=== OVERVIEW ===", "Value": ""})
    summary_rows.append({"Metric": "Total Companies", "Value": summary_stats.get("total_companies", "")})
    summary_rows.append({"Metric": "Total Candidate Rows", "Value": summary_stats.get("total_candidates", "")})
    summary_rows.append({"Metric": "Matched Companies", "Value": summary_stats.get("matched", "")})
    summary_rows.append({"Metric": "Unmatched Companies", "Value": summary_stats.get("unmatched", "")})
    summary_rows.append({"Metric": "Match Rate (%)", "Value": summary_stats.get("match_rate_pct", "")})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: Tier breakdown
    summary_rows.append({"Metric": "=== RESOLUTION TIERS ===", "Value": ""})
    by_tier = summary_stats.get("by_tier", {})
    summary_rows.append({"Metric": "Tier 1 (Auto-resolved)", "Value": by_tier.get("tier_1", "")})
    summary_rows.append({"Metric": "Tier 2 (Orchestrator-assisted)", "Value": by_tier.get("tier_2", "")})
    summary_rows.append({"Metric": "Tier 3 (Web-verified)", "Value": by_tier.get("tier_3", "")})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: Confidence
    summary_rows.append({"Metric": "=== CONFIDENCE DISTRIBUTION ===", "Value": ""})
    conf = summary_stats.get("confidence", {})
    summary_rows.append({"Metric": "High (>= 0.85)", "Value": conf.get("high", "")})
    summary_rows.append({"Metric": "Medium (0.50 - 0.85)", "Value": conf.get("medium", "")})
    summary_rows.append({"Metric": "Low (< 0.50)", "Value": conf.get("low", "")})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: QC
    summary_rows.append({"Metric": "=== DATA QUALITY ===", "Value": ""})
    summary_rows.append({"Metric": "Total QC Issues", "Value": summary_stats.get("qc_total_issues", "")})
    summary_rows.append({"Metric": "Companies with Issues", "Value": summary_stats.get("companies_with_issues", "")})
    qc_sev = summary_stats.get("qc_by_severity", {})
    for sev, count in qc_sev.items():
        summary_rows.append({"Metric": f"  {sev} Issues", "Value": count})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: Match Status (reclassified)
    summary_rows.append({"Metric": "=== MATCH STATUS (RECLASSIFIED) ===", "Value": ""})
    confirmed = (df_resolved["match_status"] == "confirmed").sum() if "match_status" in df_resolved.columns else 0
    no_good = (df_resolved["match_status"] == "no_good_match").sum() if "match_status" in df_resolved.columns else 0
    special = (df_resolved["match_status"] == "special_case").sum() if "match_status" in df_resolved.columns else 0
    summary_rows.append({"Metric": "Confirmed Matches", "Value": int(confirmed)})
    summary_rows.append({"Metric": "No Good Match", "Value": int(no_good)})
    summary_rows.append({"Metric": "Special Cases (needs more info)", "Value": int(special)})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: Human Review
    human_count = df_human["input_row_key"].dropna().nunique() if not df_human.empty else 0
    summary_rows.append({"Metric": "=== HUMAN REVIEW ===", "Value": ""})
    summary_rows.append({"Metric": "Companies Needing Human Review", "Value": human_count})
    summary_rows.append({"Metric": "Total Candidate Options Listed", "Value": len(df_human.dropna(subset=["candidate_rank"])) if not df_human.empty else 0})
    summary_rows.append({"Metric": "", "Value": ""})

    # Section: Other
    summary_rows.append({"Metric": "=== OTHER ===", "Value": ""})
    summary_rows.append({"Metric": "Needs Review (close scores)", "Value": summary_stats.get("needs_review", "")})
    summary_rows.append({"Metric": "Duplicate VID Conflicts", "Value": summary_stats.get("duplicate_conflicts", "")})

    df_summary = pd.DataFrame(summary_rows)

    # Split into separate sheets by match_status
    df_confirmed = df_resolved_export[df_resolved_export["match_status"] == "confirmed"] if "match_status" in df_resolved_export.columns else df_resolved_export
    df_no_good = df_resolved_export[df_resolved_export["match_status"] == "no_good_match"] if "match_status" in df_resolved_export.columns else pd.DataFrame()
    df_special = df_resolved_export[df_resolved_export["match_status"] == "special_case"] if "match_status" in df_resolved_export.columns else pd.DataFrame()

    # Write to Excel
    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        df_confirmed.to_excel(writer, sheet_name="Confirmed Matches", index=False)
        df_special.to_excel(writer, sheet_name="Special Cases", index=False)
        df_no_good.to_excel(writer, sheet_name="No Good Match", index=False)

        if not df_human.empty:
            df_human.to_excel(writer, sheet_name="Needs Human Review", index=False)

        df_qc_export.to_excel(writer, sheet_name="QC Issues", index=False)
        df_summary.to_excel(writer, sheet_name="Summary", index=False)

    print(f"\nExported Excel workbook to {OUTPUT_PATH}")
    print(f"  Sheet 'Confirmed Matches':    {len(df_confirmed)} rows")
    print(f"  Sheet 'Special Cases':         {len(df_special)} rows")
    print(f"  Sheet 'No Good Match':         {len(df_no_good)} rows")
    if not df_human.empty:
        print(f"  Sheet 'Needs Human Review':    {len(df_human)} rows ({human_count} companies)")
    print(f"  Sheet 'QC Issues':             {len(df_qc_export)} rows")
    print(f"  Sheet 'Summary':               {len(df_summary)} rows")


if __name__ == "__main__":
    main()
