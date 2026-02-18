"""
Reclassify resolved matches into stricter categories.

Categories:
  - confirmed: High-confidence match (good name + good location, or perfect name + same country)
  - no_good_match: Name doesn't match the candidate well enough — treat as unmatched
  - special_case: Core name matches well but location differs — could be subsidiary/branch, needs human verification
  - no_match: Partial name overlap but clearly a different entity — treat as unmatched

Logic:
  1. If name_score >= 0.85 AND country matches → confirmed
  2. If name_score >= 0.85 AND country differs → special_case (likely subsidiary)
  3. If name_score 0.70-0.85 AND country matches AND city matches → confirmed
  4. If name_score 0.70-0.85 AND country matches but city differs → special_case
  5. If name_score 0.70-0.85 AND country differs → no_good_match (not enough evidence)
  6. If name_score < 0.70 → no_good_match (wrong company)
  7. Additional: deep name check catches cases where legal suffix stripping failed

Inputs:
  .tmp/resolved_matches.csv
  .tmp/scored_candidates.json (for candidate details)

Outputs:
  .tmp/reclassified_matches.csv (with match_status column)
  .tmp/reclassification_report.json
"""

import csv
import json
import os
import re

import pandas as pd
from rapidfuzz import fuzz

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")


def normalize_name(name: str) -> str:
    """Normalize company name for comparison."""
    if not name or not isinstance(name, str):
        return ""
    name = name.lower()
    # Transliterate Nordic characters to ASCII equivalents
    char_map = {
        "ø": "o", "ö": "o", "ä": "a", "å": "a", "æ": "ae",
        "ü": "u", "ñ": "n", "é": "e", "è": "e", "ê": "e",
        "í": "i", "ó": "o", "ú": "u", "ß": "ss",
    }
    for orig, repl in char_map.items():
        name = name.replace(orig, repl)
    # Remove legal suffixes
    suffixes = [
        r"\bprivate\b", r"\blimited\b", r"\bpvt\b", r"\bltd\b", r"\binc\b",
        r"\bcorp\b", r"\bcorporation\b", r"\bcompany\b", r"\bco\b", r"\bllc\b",
        r"\bgmbh\b", r"\bag\b", r"\bsa\b", r"\bsas\b", r"\bsarl\b",
        r"\bsdn\b", r"\bbhd\b", r"\bpte\b", r"\bab\b", r"\bas\b", r"\ba/s\b",
        r"\baps\b", r"\basa\b", r"\boy\b", r"\boyj\b", r"\bplc\b",
        r"\bnv\b", r"\bbv\b", r"\bsl\b", r"\bsrl\b", r"\bkg\b",
        r"\bfilial\b", r"\baf\b", r"\bbranch\b",
        r"\bp/s\b", r"\bi/s\b", r"\bv/\w+\b",
    ]
    for s in suffixes:
        name = re.sub(s, "", name)
    # Remove parenthesized content (often contains country/region)
    name = re.sub(r"\([^)]*\)", "", name)
    # Remove common geographic qualifiers
    geo_words = [
        "singapore", "thailand", "malaysia", "denmark", "denmark",
        "norway", "sweden", "japan", "india", "pakistan", "uk",
        "nordic", "europe", "emea", "apac", "asia",
        "international", "intl", "global", "worldwide",
        "danmark", "norge", "sverige", "norsk",
        "bangladesh", "china", "ireland",
    ]
    for w in geo_words:
        name = re.sub(r"\b" + re.escape(w) + r"\b", "", name)
    # Normalize hyphens to spaces before removing punctuation
    name = name.replace("-", " ")
    name = re.sub(r"[^\w\s]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def deep_name_match(input_name: str, candidate_name: str) -> float:
    """Deep name comparison after aggressive normalization."""
    n1 = normalize_name(input_name)
    n2 = normalize_name(candidate_name)
    if not n1 or not n2:
        return 0.0
    tsr = fuzz.token_sort_ratio(n1, n2) / 100.0
    # Containment check (substring)
    containment = 1.0 if (n1 in n2 or n2 in n1) else 0.0
    # Also check with spaces removed (catches "job-index" vs "jobindex")
    n1_nospace = n1.replace(" ", "")
    n2_nospace = n2.replace(" ", "")
    nospace_ratio = fuzz.ratio(n1_nospace, n2_nospace) / 100.0
    # Token set ratio (handles cases where one name has extra words)
    tset = fuzz.token_set_ratio(n1, n2) / 100.0
    # Only use token_set_ratio when the core tokens significantly overlap
    # (prevents "DHL Express" matching "ThaiExpress" via shared "express")
    n1_tokens = set(n1.split())
    n2_tokens = set(n2.split())
    overlap = n1_tokens & n2_tokens
    union = n1_tokens | n2_tokens
    jaccard = len(overlap) / len(union) if union else 0
    # Use token_set_ratio only if at least 50% Jaccard overlap
    adjusted_tset = tset if jaccard >= 0.5 else 0.0
    return max(tsr, containment, nospace_ratio, adjusted_tset)


def extract_core_words(name: str) -> set:
    """Extract meaningful core words from normalized name."""
    n = normalize_name(name)
    words = set(n.split())
    # Remove very short words (1-2 chars) that are likely noise
    return {w for w in words if len(w) > 2}


def main():
    print("Reclassifying matches with stricter criteria...\n")

    # Load resolved matches
    df = pd.read_csv(os.path.join(TMP_DIR, "resolved_matches.csv"), dtype=str, keep_default_na=True)

    # Convert numeric columns
    for col in ["confidence_score", "name_score", "country_score", "city_score"]:
        if col in df.columns:
            df[col + "_num"] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Stats
    stats = {
        "confirmed": 0,
        "no_good_match": 0,
        "special_case": 0,
        "no_match_reclassified": 0,
        "already_unmatched": 0,
        "details": [],
    }

    match_statuses = []

    for idx, row in df.iterrows():
        vid = str(row.get("matched_veridion_id", ""))
        input_name = str(row.get("input_company_name", ""))
        matched_name = str(row.get("matched_company_name", ""))
        name_score = row.get("name_score_num", 0)
        conf_score = row.get("confidence_score_num", 0)
        input_country = str(row.get("input_main_country_code", ""))
        matched_country = str(row.get("main_country_code", ""))
        input_city = str(row.get("input_main_city", ""))
        matched_city = str(row.get("main_city", ""))

        # Already unmatched
        if vid in ("", "nan", "unmatched") or pd.isna(row.get("matched_veridion_id")):
            match_statuses.append("no_good_match")
            stats["already_unmatched"] += 1
            continue

        # Deep name comparison (catches cases where original scoring was off)
        deep_score = deep_name_match(input_name, matched_name)
        input_core = extract_core_words(input_name)
        matched_core = extract_core_words(matched_name)
        core_overlap = len(input_core & matched_core) / max(len(input_core | matched_core), 1) if input_core or matched_core else 0

        # Country match check
        country_match = (
            input_country and matched_country and
            input_country.upper() == matched_country.upper() and
            input_country not in ("", "nan")
        )

        # City fuzzy match
        city_match = False
        if input_city and matched_city and input_city != "nan" and matched_city != "nan":
            city_fuzz = fuzz.token_sort_ratio(input_city.lower(), matched_city.lower()) / 100.0
            city_match = city_fuzz >= 0.7

        # --- Classification logic ---
        status = None
        reason = ""

        # Rule 1: Deep name match is very strong (>= 0.90) + country matches → confirmed
        if deep_score >= 0.90 and country_match:
            status = "confirmed"
            reason = f"strong name (deep={deep_score:.2f}) + country match"

        # Rule 2: Deep name match >= 0.90 but country differs → special_case
        elif deep_score >= 0.90 and not country_match:
            status = "special_case"
            reason = f"strong name (deep={deep_score:.2f}) but country mismatch ({input_country}->{matched_country})"

        # Rule 3: Good name (0.80-0.90) + country match + city match → confirmed
        elif deep_score >= 0.80 and country_match and city_match:
            status = "confirmed"
            reason = f"good name (deep={deep_score:.2f}) + country + city match"

        # Rule 4: Good name (0.80-0.90) + country match but city differs → confirmed (but note city)
        elif deep_score >= 0.80 and country_match:
            status = "confirmed"
            reason = f"good name (deep={deep_score:.2f}) + country match (city differs)"

        # Rule 5: Good name (0.80-0.90) + country differs → special_case
        elif deep_score >= 0.80 and not country_match:
            status = "special_case"
            reason = f"good name (deep={deep_score:.2f}) but country mismatch ({input_country}->{matched_country})"

        # Rule 6: Moderate name (0.70-0.80) + country + city match + good core overlap → confirmed
        elif deep_score >= 0.70 and country_match and city_match and core_overlap >= 0.5:
            status = "confirmed"
            reason = f"moderate name (deep={deep_score:.2f}) + country + city + core overlap ({core_overlap:.0%})"

        # Rule 7: Moderate name (0.70-0.80) + country match + high core overlap → confirmed
        elif deep_score >= 0.70 and country_match and core_overlap >= 0.6:
            status = "confirmed"
            reason = f"moderate name (deep={deep_score:.2f}) + country match + core overlap ({core_overlap:.0%})"

        # Rule 8: Moderate name (0.70-0.80) + country match but low overlap → special_case
        elif deep_score >= 0.70 and country_match:
            status = "special_case"
            reason = f"moderate name (deep={deep_score:.2f}) + country match but low core overlap ({core_overlap:.0%})"

        # Rule 9: Moderate name but country differs → no_good_match
        elif deep_score >= 0.70:
            status = "no_good_match"
            reason = f"moderate name (deep={deep_score:.2f}) but country mismatch ({input_country}->{matched_country})"

        # Rule 10: Weak name (< 0.70) → no_good_match regardless
        else:
            status = "no_good_match"
            reason = f"weak name match (deep={deep_score:.2f}, name_score={name_score:.2f})"

        match_statuses.append(status)
        stats[status if status != "special_case" else "special_case"] = stats.get(status, 0) + 1

        # Track non-confirmed for reporting
        if status != "confirmed":
            stats["details"].append({
                "input_row_key": str(row.get("input_row_key", "")),
                "input_company_name": input_name,
                "matched_company_name": matched_name,
                "match_status": status,
                "reason": reason,
                "deep_name_score": round(deep_score, 3),
                "original_name_score": round(name_score, 3),
                "core_overlap": round(core_overlap, 3),
                "input_country": input_country,
                "matched_country": matched_country,
            })

    # Add match_status column
    df["match_status"] = match_statuses

    # Recount stats properly
    confirmed = (df["match_status"] == "confirmed").sum()
    no_good = (df["match_status"] == "no_good_match").sum()
    special = (df["match_status"] == "special_case").sum()

    stats["confirmed"] = int(confirmed)
    stats["no_good_match"] = int(no_good)
    stats["special_case"] = int(special)

    # Drop temp numeric columns
    df = df.drop(columns=[c for c in df.columns if c.endswith("_num")])

    # Save reclassified
    out_path = os.path.join(TMP_DIR, "reclassified_matches.csv")
    df.to_csv(out_path, index=False)

    # Save report
    report_path = os.path.join(TMP_DIR, "reclassification_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)

    print(f"=== Reclassification Results ===")
    print(f"  Confirmed matches:     {confirmed}")
    print(f"  No good match:         {no_good}")
    print(f"  Special cases:         {special}")
    print(f"  Total:                 {len(df)}")
    print(f"\nSaved to {out_path}")
    print(f"Report at {report_path}")

    # Print non-confirmed cases
    print(f"\n--- No Good Match ({no_good}) ---")
    no_good_details = [d for d in stats["details"] if d["match_status"] == "no_good_match"]
    for d in sorted(no_good_details, key=lambda x: x["deep_name_score"]):
        print(f"  {d['input_company_name'][:50]:50s} -> {d['matched_company_name'][:35]:35s} deep={d['deep_name_score']:.2f} [{d['input_country']}->{d['matched_country']}]")

    print(f"\n--- Special Cases (needs more info) ({special}) ---")
    special_details = [d for d in stats["details"] if d["match_status"] == "special_case"]
    for d in sorted(special_details, key=lambda x: x["deep_name_score"], reverse=True):
        print(f"  {d['input_company_name'][:50]:50s} -> {d['matched_company_name'][:35]:35s} deep={d['deep_name_score']:.2f} [{d['input_country']}->{d['matched_country']}]")


if __name__ == "__main__":
    main()
