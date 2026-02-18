"""
Generate a summary document of the verification process.

Inputs:
  .tmp/resolved_matches.csv
  .tmp/resolution_stats.json
  .tmp/qc_summary.json
  .tmp/preprocessing_stats.json

Outputs:
  .tmp/verification_summary.md
  .tmp/summary_stats.json
"""

import json
import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")


def load_json(filename: str) -> dict:
    path = os.path.join(TMP_DIR, filename)
    if not os.path.exists(path):
        print(f"  WARNING: {path} not found")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    print("Generating verification summary...")

    # Load all stats
    preprocess_stats = load_json("preprocessing_stats.json")
    resolution_stats = load_json("resolution_stats.json")
    qc_summary = load_json("qc_summary.json")

    # Load resolved matches for additional analysis
    resolved_path = os.path.join(TMP_DIR, "resolved_matches.csv")
    if os.path.exists(resolved_path):
        df = pd.read_csv(resolved_path, dtype=str, keep_default_na=True)
    else:
        df = pd.DataFrame()

    total_companies = preprocess_stats.get("total_companies", len(df))
    total_candidates = preprocess_stats.get("total_candidate_rows", 0)

    # Resolution breakdown
    by_tier = resolution_stats.get("by_tier", {})
    tier_1 = int(by_tier.get("1", 0))
    tier_2 = int(by_tier.get("2", 0))
    tier_3 = int(by_tier.get("3", 0))
    total_resolved = resolution_stats.get("total_resolved", tier_1 + tier_2 + tier_3)

    # Count unmatched
    unmatched = 0
    if not df.empty and "matched_veridion_id" in df.columns:
        unmatched = df[
            df["matched_veridion_id"].isna() |
            (df["matched_veridion_id"] == "") |
            (df["matched_veridion_id"] == "unmatched")
        ].shape[0]

    matched = total_resolved - unmatched
    match_rate = (matched / total_resolved * 100) if total_resolved > 0 else 0

    # Confidence distribution
    if not df.empty and "confidence_score" in df.columns:
        scores = pd.to_numeric(df["confidence_score"], errors="coerce").dropna()
        high_conf = (scores >= 0.85).sum()
        med_conf = ((scores >= 0.50) & (scores < 0.85)).sum()
        low_conf = (scores < 0.50).sum()
    else:
        high_conf = med_conf = low_conf = 0

    # Country distribution
    country_dist = {}
    if not df.empty and "input_main_country_code" in df.columns:
        country_dist = df["input_main_country_code"].value_counts().head(10).to_dict()

    # Industry distribution
    industry_dist = {}
    if not df.empty and "main_sector" in df.columns:
        industry_dist = df["main_sector"].dropna().value_counts().head(10).to_dict()

    # Field completeness
    field_coverage = preprocess_stats.get("field_coverage_pct", {})

    # QC stats
    qc_total = qc_summary.get("total_issues", 0)
    qc_by_severity = qc_summary.get("by_severity", {})
    qc_by_check = qc_summary.get("by_check", {})
    companies_with_issues = qc_summary.get("companies_with_issues", 0)

    # Needs review count
    needs_review = resolution_stats.get("needs_review_count", 0)
    duplicate_conflicts = resolution_stats.get("duplicate_vid_conflicts", 0)

    # Generate markdown summary
    md = f"""# Supplier Data Verification Summary

## Executive Overview

- **Total input companies processed**: {total_companies}
- **Total candidate rows evaluated**: {total_candidates}
- **Companies successfully matched**: {matched} ({match_rate:.1f}%)
- **Unmatched companies**: {unmatched}
- **Companies flagged for review**: {needs_review}

## Resolution Statistics

| Tier | Description | Count | Percentage |
|------|-------------|-------|------------|
| Tier 1 | Auto-resolved (high confidence) | {tier_1} | {tier_1/total_resolved*100:.1f}% |
| Tier 2 | Orchestrator-assisted | {tier_2} | {tier_2/total_resolved*100:.1f}% |
| Tier 3 | Web-verified / manual | {tier_3} | {tier_3/total_resolved*100:.1f}% |
| **Total** | | **{total_resolved}** | **100%** |

### Confidence Distribution

- High confidence (>= 0.85): {high_conf}
- Medium confidence (0.50 - 0.85): {med_conf}
- Low confidence (< 0.50): {low_conf}

## Data Quality Findings

### Summary

- **Total QC issues**: {qc_total}
- **Companies with issues**: {companies_with_issues}
- **Clean companies**: {total_resolved - companies_with_issues}

### Issues by Severity

| Severity | Count |
|----------|-------|
"""

    for sev, count in qc_by_severity.items():
        md += f"| {sev} | {count} |\n"

    md += f"""
### Issues by Check Type

| Check | Count |
|-------|-------|
"""

    for check, count in qc_by_check.items():
        md += f"| {check} | {count} |\n"

    md += f"""
## Data Observations

### Geographic Distribution (Top 10)

| Country | Count |
|---------|-------|
"""

    for country, count in country_dist.items():
        md += f"| {country} | {count} |\n"

    md += f"""
### Industry Distribution (Top 10)

| Sector | Count |
|--------|-------|
"""

    for sector, count in industry_dist.items():
        md += f"| {sector} | {count} |\n"

    md += f"""
### Field Completeness (Candidate Data)

| Field | Coverage |
|-------|----------|
"""

    for field, pct in field_coverage.items():
        md += f"| {field} | {pct}% |\n"

    md += f"""
## Special Cases

- **Description fragments in input names**: {preprocess_stats.get('description_fragments', 0)} companies had description text instead of clean company names
- **Duplicate veridion_id conflicts**: {duplicate_conflicts} IDs were matched to multiple input companies
- **Close-score matches (needs review)**: {needs_review} companies had top-2 candidates within 0.05 score

## Recommendations

1. **Manual review required** for companies flagged with `needs_review = True` -- these have ambiguous matches
2. **Critical QC issues** ({qc_by_severity.get('Critical', 0)} total) should be investigated before client delivery
3. **Duplicate veridion_id conflicts** ({duplicate_conflicts}) need human decision on which input company should own each match
4. **Input data quality**: {preprocess_stats.get('description_fragments', 0)} entries had description fragments instead of company names -- recommend client cleanup of source data
5. **Stale data**: Companies with `last_updated_at` older than 2 years may have outdated information
"""

    # Save summary markdown
    summary_path = os.path.join(TMP_DIR, "verification_summary.md")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"Saved summary to {summary_path}")

    # Save summary stats JSON (for Excel export)
    summary_stats = {
        "total_companies": total_companies,
        "total_candidates": total_candidates,
        "matched": matched,
        "unmatched": unmatched,
        "match_rate_pct": round(match_rate, 1),
        "by_tier": {"tier_1": tier_1, "tier_2": tier_2, "tier_3": tier_3},
        "confidence": {"high": int(high_conf), "medium": int(med_conf), "low": int(low_conf)},
        "qc_total_issues": qc_total,
        "qc_by_severity": qc_by_severity,
        "companies_with_issues": companies_with_issues,
        "needs_review": needs_review,
        "duplicate_conflicts": duplicate_conflicts,
        "country_distribution": {str(k): int(v) for k, v in country_dist.items()},
        "industry_distribution": {str(k): int(v) for k, v in industry_dist.items()},
        "field_coverage": field_coverage,
    }

    stats_path = os.path.join(TMP_DIR, "summary_stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(summary_stats, f, indent=2)
    print(f"Saved stats to {stats_path}")


if __name__ == "__main__":
    main()
