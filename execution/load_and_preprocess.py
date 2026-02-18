"""
Load and preprocess the presales data sample CSV.
Groups rows by input_row_key and normalizes fields for scoring.

Outputs:
  .tmp/preprocessed_companies.json - dict keyed by input_row_key
  .tmp/preprocessing_stats.json - row counts, field coverage
"""

import json
import os
import re
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "presales_data_sample.csv")
TMP_DIR = os.path.join(BASE_DIR, ".tmp")

INPUT_FIELDS = [
    "input_row_key", "input_company_name", "input_main_country_code",
    "input_main_country", "input_main_region", "input_main_city",
    "input_main_postcode", "input_main_street", "input_main_street_number",
]

CANDIDATE_FIELDS = [
    "veridion_id", "company_name", "company_legal_names",
    "company_commercial_names", "main_country_code", "main_country",
    "main_region", "main_city", "main_postcode", "main_street",
    "main_street_number", "main_latitude", "main_longitude", "locations",
    "num_locations", "company_type", "year_founded", "revenue",
    "revenue_type", "employee_count", "employee_count_type",
    "generated_description", "generated_business_tags", "short_description",
    "long_description", "business_tags", "naics_2022_primary_code",
    "naics_2022_primary_label", "naics_2022_secondary_codes",
    "naics_2022_secondary_labels", "main_business_category",
    "main_industry", "main_sector", "sics_codified_industry",
    "sics_codified_industry_code", "sics_codified_subsector",
    "sics_codified_subsector_code", "sics_codified_sector",
    "sics_codified_sector_code", "sic_codes", "sic_labels",
    "ibc_insurance_labels", "isic_v4_codes", "isic_v4_labels",
    "nace_rev2_codes", "nace_rev2_labels", "ibc_insurance_codes",
    "primary_phone", "phone_numbers", "primary_email", "emails",
    "other_emails", "website_url", "website_domain", "website_tld",
    "website_language_code", "facebook_url", "twitter_url",
    "instagram_url", "linkedin_url", "ios_app_url", "android_app_url",
    "youtube_url", "tiktok_url", "technologies", "created_at",
    "last_updated_at",
]

# Legal suffixes to strip for name normalization
LEGAL_SUFFIXES = [
    r"\bA/?S\b", r"\bApS\b", r"\bI/?S\b",  # Danish
    r"\bAB\b", r"\bHB\b",  # Swedish
    r"\bASA\b",  # Norwegian
    r"\bOy\b", r"\bOyj\b",  # Finnish
    r"\bLtd\.?\b", r"\bLimited\b", r"\bPLC\b",  # English
    r"\bGmbH\b", r"\bAG\b", r"\bKG\b", r"\be\.?V\.?\b",  # German
    r"\bSdn\.?\s*Bhd\.?\b", r"\bBhd\.?\b",  # Malaysian
    r"\bPte\.?\s*Ltd\.?\b",  # Singaporean
    r"\bLLC\b", r"\bInc\.?\b", r"\bCorp\.?\b", r"\bCo\.?\b",  # US
    r"\bS\.?A\.?\b", r"\bS\.?L\.?\b", r"\bS\.?R\.?L\.?\b",  # Spanish/Italian
    r"\bB\.?V\.?\b", r"\bN\.?V\.?\b",  # Dutch
    r"\bSARL\b", r"\bSAS\b",  # French
    r"\(Private\)\s*Limited\b", r"\bPvt\.?\s*Ltd\.?\b",  # South Asian
    r"\bP\.?T\.?\b",  # Indonesian
]

SUFFIX_PATTERN = re.compile(
    "|".join(LEGAL_SUFFIXES), re.IGNORECASE
)


def strip_legal_suffix(name: str) -> str:
    """Remove common legal suffixes from company names."""
    cleaned = SUFFIX_PATTERN.sub("", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = cleaned.strip(".,- ")
    return cleaned


def parse_pipe_delimited(value) -> list[str]:
    """Parse pipe-delimited string into list of stripped strings."""
    if pd.isna(value) or not str(value).strip():
        return []
    return [s.strip() for s in str(value).split("|") if s.strip()]


def detect_description_fragment(name: str) -> bool:
    """Detect if a company name is actually a description fragment."""
    if len(name) > 100:
        return True
    description_keywords = [
        "vendor for", "supplier of", "manufacturer of", "specializing in",
        "provider of", "distributor of", "solutions for", "services for",
        "focused on", "dedicated to", "leading", "established in",
        "incorporated", "headquartered", "based in",
    ]
    name_lower = name.lower()
    return any(kw in name_lower for kw in description_keywords)


def normalize_name(name: str) -> str:
    """Normalize a company name for display."""
    if not name:
        return ""
    name = name.strip()
    # If ALL CAPS (more than 3 chars), convert to title case for display
    if len(name) > 3 and name == name.upper():
        name = name.title()
    return name


def safe_str(value) -> str:
    """Convert value to string, handling NaN."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def safe_float(value) -> float | None:
    """Convert value to float, handling NaN."""
    if pd.isna(value):
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def safe_int(value) -> int | None:
    """Convert value to int, handling NaN."""
    if pd.isna(value):
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def main():
    os.makedirs(TMP_DIR, exist_ok=True)

    print(f"Loading CSV from {CSV_PATH}...")
    df = pd.read_csv(CSV_PATH, dtype=str, keep_default_na=True)
    print(f"Loaded {len(df)} rows, {len(df.columns)} columns")

    # Group by input_row_key
    companies = {}
    for row_key, group in df.groupby("input_row_key"):
        row_key = str(row_key)
        first_row = group.iloc[0]

        input_data = {
            "input_row_key": row_key,
            "input_company_name": safe_str(first_row.get("input_company_name", "")),
            "input_company_name_normalized": normalize_name(safe_str(first_row.get("input_company_name", ""))),
            "input_company_name_stripped": strip_legal_suffix(safe_str(first_row.get("input_company_name", ""))),
            "input_main_country_code": safe_str(first_row.get("input_main_country_code", "")),
            "input_main_country": safe_str(first_row.get("input_main_country", "")),
            "input_main_region": safe_str(first_row.get("input_main_region", "")),
            "input_main_city": safe_str(first_row.get("input_main_city", "")),
            "input_main_postcode": safe_str(first_row.get("input_main_postcode", "")),
            "input_main_street": safe_str(first_row.get("input_main_street", "")),
            "input_main_street_number": safe_str(first_row.get("input_main_street_number", "")),
            "is_description_fragment": detect_description_fragment(safe_str(first_row.get("input_company_name", ""))),
        }

        candidates = []
        for _, row in group.iterrows():
            veridion_id = safe_str(row.get("veridion_id", ""))
            if not veridion_id:
                continue

            candidate = {
                "veridion_id": veridion_id,
                "company_name": safe_str(row.get("company_name", "")),
                "company_name_stripped": strip_legal_suffix(safe_str(row.get("company_name", ""))),
                "company_legal_names": parse_pipe_delimited(row.get("company_legal_names", "")),
                "company_commercial_names": parse_pipe_delimited(row.get("company_commercial_names", "")),
                "main_country_code": safe_str(row.get("main_country_code", "")),
                "main_country": safe_str(row.get("main_country", "")),
                "main_region": safe_str(row.get("main_region", "")),
                "main_city": safe_str(row.get("main_city", "")),
                "main_postcode": safe_str(row.get("main_postcode", "")),
                "main_street": safe_str(row.get("main_street", "")),
                "main_street_number": safe_str(row.get("main_street_number", "")),
                "locations": safe_str(row.get("locations", "")),
                "num_locations": safe_int(row.get("num_locations")),
                "company_type": safe_str(row.get("company_type", "")),
                "year_founded": safe_int(row.get("year_founded")),
                "revenue": safe_float(row.get("revenue")),
                "revenue_type": safe_str(row.get("revenue_type", "")),
                "employee_count": safe_int(row.get("employee_count")),
                "employee_count_type": safe_str(row.get("employee_count_type", "")),
                "generated_description": safe_str(row.get("generated_description", "")),
                "short_description": safe_str(row.get("short_description", "")),
                "business_tags": safe_str(row.get("business_tags", "")),
                "naics_2022_primary_code": safe_str(row.get("naics_2022_primary_code", "")),
                "naics_2022_primary_label": safe_str(row.get("naics_2022_primary_label", "")),
                "main_business_category": safe_str(row.get("main_business_category", "")),
                "main_industry": safe_str(row.get("main_industry", "")),
                "main_sector": safe_str(row.get("main_sector", "")),
                "sic_codes": safe_str(row.get("sic_codes", "")),
                "sic_labels": safe_str(row.get("sic_labels", "")),
                "website_url": safe_str(row.get("website_url", "")),
                "website_domain": safe_str(row.get("website_domain", "")),
                "website_tld": safe_str(row.get("website_tld", "")),
                "primary_phone": safe_str(row.get("primary_phone", "")),
                "primary_email": safe_str(row.get("primary_email", "")),
                "linkedin_url": safe_str(row.get("linkedin_url", "")),
                "last_updated_at": safe_str(row.get("last_updated_at", "")),
            }
            # Also store legal/commercial names stripped of suffixes
            candidate["legal_names_stripped"] = [
                strip_legal_suffix(n) for n in candidate["company_legal_names"]
            ]
            candidate["commercial_names_stripped"] = [
                strip_legal_suffix(n) for n in candidate["company_commercial_names"]
            ]
            candidates.append(candidate)

        companies[row_key] = {
            "input": input_data,
            "candidates": candidates,
            "num_candidates": len(candidates),
        }

    # Compute stats
    total_companies = len(companies)
    candidate_counts = [c["num_candidates"] for c in companies.values()]
    description_fragments = sum(
        1 for c in companies.values() if c["input"]["is_description_fragment"]
    )

    # Field coverage on candidates
    all_candidates = [
        cand for c in companies.values() for cand in c["candidates"]
    ]
    total_candidates = len(all_candidates)

    def coverage(field):
        filled = sum(1 for c in all_candidates if c.get(field))
        return round(filled / total_candidates * 100, 1) if total_candidates else 0

    stats = {
        "total_companies": total_companies,
        "total_candidate_rows": total_candidates,
        "candidate_distribution": {
            str(k): candidate_counts.count(k)
            for k in sorted(set(candidate_counts))
        },
        "description_fragments": description_fragments,
        "field_coverage_pct": {
            "company_name": coverage("company_name"),
            "main_country_code": coverage("main_country_code"),
            "main_city": coverage("main_city"),
            "website_url": coverage("website_url"),
            "website_domain": coverage("website_domain"),
            "revenue": coverage("revenue"),
            "employee_count": coverage("employee_count"),
            "generated_description": coverage("generated_description"),
            "primary_phone": coverage("primary_phone"),
            "primary_email": coverage("primary_email"),
            "naics_2022_primary_code": coverage("naics_2022_primary_code"),
            "linkedin_url": coverage("linkedin_url"),
            "year_founded": coverage("year_founded"),
        },
    }

    # Save outputs
    companies_path = os.path.join(TMP_DIR, "preprocessed_companies.json")
    stats_path = os.path.join(TMP_DIR, "preprocessing_stats.json")

    with open(companies_path, "w", encoding="utf-8") as f:
        json.dump(companies, f, ensure_ascii=False, indent=2)
    print(f"Saved {total_companies} companies to {companies_path}")

    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"Saved stats to {stats_path}")

    # Print summary
    print(f"\n--- Preprocessing Summary ---")
    print(f"Total unique companies: {total_companies}")
    print(f"Total candidate rows: {total_candidates}")
    print(f"Description fragments detected: {description_fragments}")
    print(f"Candidate distribution: {stats['candidate_distribution']}")
    print(f"Field coverage: {json.dumps(stats['field_coverage_pct'], indent=2)}")


if __name__ == "__main__":
    main()
