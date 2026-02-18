"""
Merge all resolution tiers into a single resolved dataset.
Joins back to original candidate data for enriched attributes.

Inputs:
  .tmp/auto_resolved.csv (tier 1)
  .tmp/llm_resolved.csv (tier 2, created by orchestrator)
  .tmp/web_verified.csv (tier 3, created by orchestrator)
  .tmp/preprocessed_companies.json (for enriched data)

Outputs:
  .tmp/resolved_matches.csv - full resolved dataset with enriched fields
  .tmp/resolution_stats.json - statistics
"""

import csv
import json
import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")
CSV_PATH = os.path.join(BASE_DIR, "presales_data_sample.csv")

# Key enriched fields to include in the resolved output
ENRICHED_FIELDS = [
    "veridion_id", "company_name", "company_legal_names",
    "company_commercial_names", "main_country_code", "main_country",
    "main_region", "main_city", "main_postcode", "main_street",
    "main_street_number", "company_type", "year_founded", "revenue",
    "revenue_type", "employee_count", "employee_count_type",
    "generated_description", "business_tags",
    "naics_2022_primary_code", "naics_2022_primary_label",
    "main_business_category", "main_industry", "main_sector",
    "sic_codes", "sic_labels", "isic_v4_codes", "isic_v4_labels",
    "nace_rev2_codes", "nace_rev2_labels",
    "website_url", "website_domain", "primary_phone", "primary_email",
    "linkedin_url", "last_updated_at",
]


def load_resolution_csv(path: str) -> list[dict]:
    """Load a resolution CSV if it exists."""
    if not os.path.exists(path):
        print(f"  {path} not found, skipping")
        return []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    print(f"  Loaded {len(rows)} rows from {os.path.basename(path)}")
    return rows


def main():
    print("Merging resolution results...")

    # Load all resolution files
    auto = load_resolution_csv(os.path.join(TMP_DIR, "auto_resolved.csv"))
    llm = load_resolution_csv(os.path.join(TMP_DIR, "llm_resolved.csv"))
    web = load_resolution_csv(os.path.join(TMP_DIR, "web_verified.csv"))

    # Combine into single list
    all_resolved = []
    seen_keys = set()

    for row in auto + llm + web:
        key = row.get("input_row_key")
        if key in seen_keys:
            print(f"  WARNING: Duplicate input_row_key {key}, keeping first occurrence")
            continue
        seen_keys.add(key)
        all_resolved.append(row)

    print(f"\nTotal resolved: {len(all_resolved)}")

    # Load original CSV for enriched data
    print("Loading original CSV for enriched fields...")
    df_original = pd.read_csv(CSV_PATH, dtype=str, keep_default_na=True)

    # Build lookup: (input_row_key, veridion_id) -> enriched row
    enriched_lookup = {}
    for _, row in df_original.iterrows():
        key = str(row.get("input_row_key", ""))
        vid = str(row.get("veridion_id", ""))
        if key and vid:
            enriched_lookup[(key, vid)] = row

    # Merge enriched data
    merged = []
    unmatched_count = 0
    duplicate_vids = {}

    for resolved in all_resolved:
        row_key = str(resolved.get("input_row_key", ""))
        vid = str(resolved.get("matched_veridion_id", ""))

        # Track duplicate veridion_ids
        if vid and vid != "unmatched" and vid != "":
            if vid not in duplicate_vids:
                duplicate_vids[vid] = []
            duplicate_vids[vid].append(row_key)

        # Start with resolution fields
        merged_row = {
            "input_row_key": row_key,
            "input_company_name": resolved.get("input_company_name", ""),
            "matched_veridion_id": vid,
            "matched_company_name": resolved.get("matched_company_name", ""),
            "confidence_score": resolved.get("confidence_score", ""),
            "resolution_tier": resolved.get("resolution_tier", ""),
            "match_rationale": resolved.get("match_rationale", ""),
            "needs_review": resolved.get("needs_review", ""),
            "name_score": resolved.get("name_score", ""),
            "country_score": resolved.get("country_score", ""),
            "city_score": resolved.get("city_score", ""),
            "address_score": resolved.get("address_score", ""),
            "signal_score": resolved.get("signal_score", ""),
        }

        # Add input location fields
        enriched_row = enriched_lookup.get((row_key, vid))
        if enriched_row is not None:
            merged_row["input_main_country_code"] = str(enriched_row.get("input_main_country_code", ""))
            merged_row["input_main_country"] = str(enriched_row.get("input_main_country", ""))
            merged_row["input_main_city"] = str(enriched_row.get("input_main_city", ""))
            # Add enriched fields
            for field in ENRICHED_FIELDS:
                if field not in merged_row:
                    val = enriched_row.get(field, "")
                    merged_row[field] = "" if pd.isna(val) else str(val)
        else:
            if vid and vid != "unmatched":
                print(f"  WARNING: Could not find enriched data for key={row_key}, vid={vid}")
            unmatched_count += 1
            # Fill enriched fields with empty strings
            # Still try to get input fields from any row with this key
            for _, orow in df_original[df_original["input_row_key"] == row_key].head(1).iterrows():
                merged_row["input_main_country_code"] = str(orow.get("input_main_country_code", ""))
                merged_row["input_main_country"] = str(orow.get("input_main_country", ""))
                merged_row["input_main_city"] = str(orow.get("input_main_city", ""))
            for field in ENRICHED_FIELDS:
                if field not in merged_row:
                    merged_row[field] = ""

        merged.append(merged_row)

    # Find actual duplicate veridion_id conflicts
    vid_conflicts = {vid: keys for vid, keys in duplicate_vids.items() if len(keys) > 1}

    # Flag conflicts in merged data
    for row in merged:
        vid = row.get("matched_veridion_id", "")
        if vid in vid_conflicts:
            row["duplicate_vid_conflict"] = True
            row["conflicting_row_keys"] = "|".join(vid_conflicts[vid])
        else:
            row["duplicate_vid_conflict"] = False
            row["conflicting_row_keys"] = ""

    # Save merged output
    output_path = os.path.join(TMP_DIR, "resolved_matches.csv")
    if merged:
        fieldnames = list(merged[0].keys())
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(merged)
    print(f"\nSaved {len(merged)} resolved matches to {output_path}")

    # Compute and save stats
    tier_counts = {}
    for row in merged:
        tier = row.get("resolution_tier", "unknown")
        tier_counts[tier] = tier_counts.get(tier, 0) + 1

    stats = {
        "total_resolved": len(merged),
        "unmatched": unmatched_count,
        "by_tier": tier_counts,
        "duplicate_vid_conflicts": len(vid_conflicts),
        "duplicate_vid_details": {vid: keys for vid, keys in vid_conflicts.items()},
        "needs_review_count": sum(1 for r in merged if str(r.get("needs_review", "")).lower() == "true"),
    }

    stats_path = os.path.join(TMP_DIR, "resolution_stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print(f"\n--- Merge Summary ---")
    print(f"Total resolved: {len(merged)}")
    print(f"By tier: {tier_counts}")
    print(f"Unmatched (no enriched data found): {unmatched_count}")
    print(f"Duplicate veridion_id conflicts: {len(vid_conflicts)}")
    if vid_conflicts:
        print(f"  Conflicting IDs: {list(vid_conflicts.keys())[:5]}...")
    print(f"Needs review: {stats['needs_review_count']}")


if __name__ == "__main__":
    main()
