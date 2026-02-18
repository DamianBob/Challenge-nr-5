"""
Run data quality checks on the resolved dataset.
Each check is a separate function for modularity.

Inputs:
  .tmp/resolved_matches.csv

Outputs:
  .tmp/qc_report.csv - all flagged issues
  .tmp/qc_summary.json - counts by check and severity
"""

import csv
import json
import os
from datetime import datetime
from urllib.parse import urlparse

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")

SOCIAL_DOMAINS = {
    "facebook.com", "twitter.com", "instagram.com", "linkedin.com",
    "tiktok.com", "youtube.com", "x.com",
}

# Continent mapping for country codes (simplified)
CONTINENT_MAP = {
    "AF": "AS", "AL": "EU", "DZ": "AF", "AR": "SA", "AM": "AS",
    "AU": "OC", "AT": "EU", "AZ": "AS", "BH": "AS", "BD": "AS",
    "BY": "EU", "BE": "EU", "BR": "SA", "BN": "AS", "BG": "EU",
    "KH": "AS", "CA": "NA", "CL": "SA", "CN": "AS", "CO": "SA",
    "HR": "EU", "CY": "EU", "CZ": "EU", "DK": "EU", "EG": "AF",
    "EE": "EU", "FI": "EU", "FR": "EU", "DE": "EU", "GH": "AF",
    "GR": "EU", "HK": "AS", "HU": "EU", "IS": "EU", "IN": "AS",
    "ID": "AS", "IR": "AS", "IQ": "AS", "IE": "EU", "IL": "AS",
    "IT": "EU", "JP": "AS", "JO": "AS", "KZ": "AS", "KE": "AF",
    "KR": "AS", "KW": "AS", "LV": "EU", "LB": "AS", "LT": "EU",
    "LU": "EU", "MY": "AS", "MX": "NA", "MA": "AF", "NL": "EU",
    "NZ": "OC", "NG": "AF", "NO": "EU", "OM": "AS", "PK": "AS",
    "PA": "NA", "PE": "SA", "PH": "AS", "PL": "EU", "PT": "EU",
    "QA": "AS", "RO": "EU", "RU": "EU", "SA": "AS", "RS": "EU",
    "SG": "AS", "SK": "EU", "SI": "EU", "ZA": "AF", "ES": "EU",
    "LK": "AS", "SE": "EU", "CH": "EU", "TW": "AS", "TH": "AS",
    "TR": "AS", "UA": "EU", "AE": "AS", "GB": "EU", "US": "NA",
    "UY": "SA", "VN": "AS",
}

# Neighboring countries (simplified - Nordic + key pairs)
NEIGHBORS = {
    frozenset({"DK", "SE"}), frozenset({"DK", "NO"}), frozenset({"DK", "DE"}),
    frozenset({"SE", "NO"}), frozenset({"SE", "FI"}), frozenset({"NO", "FI"}),
    frozenset({"SG", "MY"}), frozenset({"US", "CA"}), frozenset({"US", "MX"}),
    frozenset({"DE", "AT"}), frozenset({"DE", "CH"}), frozenset({"AT", "CH"}),
    frozenset({"GB", "IE"}), frozenset({"NL", "BE"}), frozenset({"BE", "FR"}),
}


def safe_float(val) -> float | None:
    if pd.isna(val) or val == "" or val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def safe_int(val) -> int | None:
    if pd.isna(val) or val == "" or val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def check_location_mismatch(row: dict) -> list[dict]:
    """Check if matched company's country differs from input country."""
    issues = []
    input_cc = str(row.get("input_main_country_code", "")).upper()
    match_cc = str(row.get("main_country_code", "")).upper()

    if not input_cc or not match_cc or input_cc == match_cc:
        return issues

    # Determine severity
    input_cont = CONTINENT_MAP.get(input_cc)
    match_cont = CONTINENT_MAP.get(match_cc)

    if input_cont and match_cont and input_cont != match_cont:
        severity = "Critical"
    elif frozenset({input_cc, match_cc}) in NEIGHBORS:
        severity = "Medium"
    else:
        severity = "High"

    issues.append({
        "check_name": "location_mismatch",
        "severity": severity,
        "details": f"Input country {input_cc} != matched country {match_cc}",
        "field_name": "main_country_code",
        "field_value": match_cc,
    })

    return issues


def check_revenue_employee_plausibility(row: dict) -> list[dict]:
    """Check for implausible revenue/employee combinations."""
    issues = []
    revenue = safe_float(row.get("revenue"))
    employees = safe_int(row.get("employee_count"))

    if revenue is not None:
        if revenue <= 0:
            issues.append({
                "check_name": "revenue_plausibility",
                "severity": "Medium",
                "details": f"Revenue is {revenue} (zero or negative)",
                "field_name": "revenue",
                "field_value": str(revenue),
            })

        if employees is not None:
            if revenue > 10_000_000_000 and employees < 100:
                issues.append({
                    "check_name": "revenue_employee_mismatch",
                    "severity": "Critical",
                    "details": f"Revenue ${revenue:,.0f} with only {employees} employees",
                    "field_name": "revenue|employee_count",
                    "field_value": f"{revenue}|{employees}",
                })
            if revenue < 1000 and employees > 100:
                issues.append({
                    "check_name": "revenue_employee_mismatch",
                    "severity": "High",
                    "details": f"Revenue ${revenue:,.0f} with {employees} employees seems too low",
                    "field_name": "revenue|employee_count",
                    "field_value": f"{revenue}|{employees}",
                })
            if employees == 1 and revenue > 50_000_000:
                issues.append({
                    "check_name": "revenue_employee_mismatch",
                    "severity": "High",
                    "details": f"1 employee with ${revenue:,.0f} revenue",
                    "field_name": "employee_count|revenue",
                    "field_value": f"{employees}|{revenue}",
                })

    if employees is not None and employees > 500_000:
        issues.append({
            "check_name": "employee_plausibility",
            "severity": "Critical",
            "details": f"Employee count {employees:,} seems impossibly high",
            "field_name": "employee_count",
            "field_value": str(employees),
        })

    return issues


def check_duplicate_veridion_ids(df: pd.DataFrame) -> list[dict]:
    """Check for veridion_ids matched to multiple input companies."""
    issues = []
    vid_groups = df[df["matched_veridion_id"].notna() & (df["matched_veridion_id"] != "") & (df["matched_veridion_id"] != "unmatched")].groupby("matched_veridion_id")

    for vid, group in vid_groups:
        if len(group) > 1:
            row_keys = group["input_row_key"].tolist()
            company_names = group["input_company_name"].tolist()
            for _, row in group.iterrows():
                issues.append({
                    "input_row_key": str(row["input_row_key"]),
                    "veridion_id": str(vid),
                    "company_name": str(row.get("matched_company_name", "")),
                    "check_name": "duplicate_veridion_id",
                    "severity": "Critical",
                    "details": f"veridion_id {vid} matched to {len(group)} companies: {', '.join(str(k) for k in row_keys)}",
                    "field_name": "matched_veridion_id",
                    "field_value": str(vid),
                })

    return issues


def check_missing_critical_fields(row: dict) -> list[dict]:
    """Check for missing critical fields in matched data."""
    issues = []

    checks = [
        ("company_name", "Critical"),
        ("main_country_code", "High"),
        ("website_url", "Medium"),
        ("generated_description", "Medium"),
    ]

    for field, severity in checks:
        val = str(row.get(field, ""))
        if not val or val == "nan":
            issues.append({
                "check_name": "missing_critical_field",
                "severity": severity,
                "details": f"Field '{field}' is empty",
                "field_name": field,
                "field_value": "",
            })

    # Both phone and email missing
    phone = str(row.get("primary_phone", ""))
    email = str(row.get("primary_email", ""))
    if (not phone or phone == "nan") and (not email or email == "nan"):
        issues.append({
            "check_name": "missing_contact_info",
            "severity": "Low",
            "details": "Both primary_phone and primary_email are missing",
            "field_name": "primary_phone|primary_email",
            "field_value": "",
        })

    return issues


def check_industry_code_consistency(row: dict) -> list[dict]:
    """Check if industry codes are consistent at sector level."""
    issues = []
    naics_label = str(row.get("naics_2022_primary_label", "")).lower()
    main_category = str(row.get("main_business_category", "")).lower()
    sic_label = str(row.get("sic_labels", "")).lower()

    if not naics_label or naics_label == "nan":
        return issues

    # Very basic contradiction detection at sector level
    contradicting_pairs = [
        (["telecommunication", "software", "computer"], ["food", "agriculture", "farming"]),
        (["manufacturing", "industrial"], ["financial services", "banking", "insurance"]),
        (["healthcare", "medical", "hospital"], ["mining", "oil", "petroleum"]),
    ]

    for group_a, group_b in contradicting_pairs:
        naics_in_a = any(kw in naics_label for kw in group_a)
        sic_in_b = any(kw in sic_label for kw in group_b) if sic_label and sic_label != "nan" else False

        if naics_in_a and sic_in_b:
            issues.append({
                "check_name": "industry_code_inconsistency",
                "severity": "High",
                "details": f"NAICS '{naics_label}' contradicts SIC '{sic_label}'",
                "field_name": "naics_2022_primary_label|sic_labels",
                "field_value": f"{naics_label}|{sic_label}",
            })

    return issues


def check_year_founded(row: dict) -> list[dict]:
    """Check year_founded plausibility."""
    issues = []
    year = safe_int(row.get("year_founded"))

    if year is None:
        return issues

    current_year = datetime.now().year

    if year > current_year:
        issues.append({
            "check_name": "year_founded_future",
            "severity": "Critical",
            "details": f"Year founded {year} is in the future",
            "field_name": "year_founded",
            "field_value": str(year),
        })
    elif year < 1800:
        issues.append({
            "check_name": "year_founded_ancient",
            "severity": "High",
            "details": f"Year founded {year} is before 1800 -- verify",
            "field_name": "year_founded",
            "field_value": str(year),
        })

    return issues


def check_website_consistency(row: dict) -> list[dict]:
    """Check website URL and domain consistency."""
    issues = []
    url = str(row.get("website_url", ""))
    domain = str(row.get("website_domain", ""))

    if not url or url == "nan":
        return issues

    # Check if domain is a social media site
    if domain and domain != "nan":
        for social in SOCIAL_DOMAINS:
            if social in domain.lower():
                issues.append({
                    "check_name": "website_is_social_media",
                    "severity": "Medium",
                    "details": f"Website domain '{domain}' is a social media site",
                    "field_name": "website_domain",
                    "field_value": domain,
                })
                break

    # Check URL-domain consistency
    if url and url != "nan" and domain and domain != "nan":
        try:
            parsed = urlparse(url)
            url_domain = parsed.netloc.lower().replace("www.", "")
            if domain.lower() not in url_domain and url_domain not in domain.lower():
                issues.append({
                    "check_name": "website_domain_mismatch",
                    "severity": "High",
                    "details": f"URL domain '{url_domain}' doesn't match domain field '{domain}'",
                    "field_name": "website_url|website_domain",
                    "field_value": f"{url}|{domain}",
                })
        except Exception:
            pass

    return issues


def check_stale_data(row: dict) -> list[dict]:
    """Check if data is stale based on last_updated_at."""
    issues = []
    last_updated = str(row.get("last_updated_at", ""))

    if not last_updated or last_updated == "nan":
        issues.append({
            "check_name": "missing_update_timestamp",
            "severity": "Low",
            "details": "last_updated_at is missing",
            "field_name": "last_updated_at",
            "field_value": "",
        })
        return issues

    try:
        # Parse ISO format timestamp
        updated_date = datetime.fromisoformat(last_updated.replace("Z", "+00:00"))
        now = datetime.now(updated_date.tzinfo) if updated_date.tzinfo else datetime.now()
        age_days = (now - updated_date).days

        if age_days > 365 * 5:
            issues.append({
                "check_name": "stale_data",
                "severity": "High",
                "details": f"Data last updated {age_days} days ago ({last_updated[:10]})",
                "field_name": "last_updated_at",
                "field_value": last_updated,
            })
        elif age_days > 365 * 2:
            issues.append({
                "check_name": "stale_data",
                "severity": "Medium",
                "details": f"Data last updated {age_days} days ago ({last_updated[:10]})",
                "field_name": "last_updated_at",
                "field_value": last_updated,
            })
    except (ValueError, TypeError):
        pass

    return issues


def main():
    input_path = os.path.join(TMP_DIR, "resolved_matches.csv")
    print(f"Loading resolved matches from {input_path}...")

    df = pd.read_csv(input_path, dtype=str, keep_default_na=True)
    print(f"Loaded {len(df)} rows")

    all_issues = []

    # Run per-row checks
    print("Running per-row QC checks...")
    for _, row in df.iterrows():
        row_dict = row.to_dict()
        row_key = str(row_dict.get("input_row_key", ""))
        vid = str(row_dict.get("matched_veridion_id", ""))
        company = str(row_dict.get("matched_company_name", ""))

        # Skip unmatched rows for most checks
        if not vid or vid == "nan" or vid == "unmatched":
            continue

        for check_fn in [
            check_location_mismatch,
            check_revenue_employee_plausibility,
            check_missing_critical_fields,
            check_industry_code_consistency,
            check_year_founded,
            check_website_consistency,
            check_stale_data,
        ]:
            issues = check_fn(row_dict)
            for issue in issues:
                issue["input_row_key"] = row_key
                issue["veridion_id"] = vid
                issue["company_name"] = company
                all_issues.append(issue)

    # Run dataset-level checks
    print("Running dataset-level QC checks...")
    dup_issues = check_duplicate_veridion_ids(df)
    all_issues.extend(dup_issues)

    # Sort by severity
    severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    all_issues.sort(key=lambda x: (severity_order.get(x.get("severity", "Low"), 4), x.get("input_row_key", "")))

    # Save QC report
    report_path = os.path.join(TMP_DIR, "qc_report.csv")
    if all_issues:
        fieldnames = ["input_row_key", "veridion_id", "company_name", "check_name", "severity", "details", "field_name", "field_value"]
        with open(report_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_issues)
    print(f"\nSaved {len(all_issues)} QC issues to {report_path}")

    # Compute summary
    by_severity = {}
    by_check = {}
    companies_with_issues = set()

    for issue in all_issues:
        sev = issue.get("severity", "Unknown")
        by_severity[sev] = by_severity.get(sev, 0) + 1

        check = issue.get("check_name", "Unknown")
        by_check[check] = by_check.get(check, 0) + 1

        companies_with_issues.add(issue.get("input_row_key"))

    summary = {
        "total_issues": len(all_issues),
        "by_severity": dict(sorted(by_severity.items(), key=lambda x: severity_order.get(x[0], 4))),
        "by_check": dict(sorted(by_check.items(), key=lambda x: -x[1])),
        "companies_with_issues": len(companies_with_issues),
        "companies_clean": len(df) - len(companies_with_issues),
    }

    summary_path = os.path.join(TMP_DIR, "qc_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\n--- QC Summary ---")
    print(f"Total issues: {len(all_issues)}")
    print(f"By severity: {by_severity}")
    print(f"By check: {by_check}")
    print(f"Companies with issues: {len(companies_with_issues)}")
    print(f"Clean companies: {len(df) - len(companies_with_issues)}")


if __name__ == "__main__":
    main()
