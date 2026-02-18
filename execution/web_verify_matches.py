"""
Web-verify suspicious confirmed matches.

Phase 1 (identify): Finds confirmed matches where the name containment check
may have produced false positives. Outputs a JSON file listing cases to verify.

Phase 2 (apply): Takes orchestrator's verification decisions and updates
the reclassified_matches.csv. Cases marked 'needs_human_review' are kept as
confirmed in the main CSV but flagged, and a separate human_review_sheet.json
is built with all viable candidates + reasoning for the Excel export.

Usage:
  python execution/web_verify_matches.py identify   # Phase 1
  python execution/web_verify_matches.py apply       # Phase 2

Inputs:
  .tmp/reclassified_matches.csv
  .tmp/web_verification_decisions.json  (Phase 2, created by orchestrator)
  .tmp/human_review_cases.json          (Phase 2, created by orchestrator)
  .tmp/scored_candidates.json           (Phase 2, for pulling all candidates)

Outputs:
  .tmp/web_verify_candidates.json       (Phase 1)
  .tmp/reclassified_matches.csv         (Phase 2, updated in-place)
  .tmp/human_review_sheet.csv           (Phase 2, for Excel export)
  .tmp/web_verification_report.json     (Phase 2)
"""

import json
import os
import re
import sys

import pandas as pd
from rapidfuzz import fuzz

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")


def normalize_name(name: str) -> str:
    """Normalize company name for comparison."""
    if not name or not isinstance(name, str):
        return ""
    name = name.lower()
    char_map = {
        "ø": "o", "ö": "o", "ä": "a", "å": "a", "æ": "ae",
        "ü": "u", "ñ": "n", "é": "e", "è": "e", "ê": "e",
        "í": "i", "ó": "o", "ú": "u", "ß": "ss",
    }
    for orig, repl in char_map.items():
        name = name.replace(orig, repl)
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
    name = re.sub(r"\([^)]*\)", "", name)
    geo_words = [
        "singapore", "thailand", "malaysia", "denmark",
        "norway", "sweden", "japan", "india", "pakistan", "uk",
        "nordic", "europe", "emea", "apac", "asia",
        "international", "intl", "global", "worldwide",
        "danmark", "norge", "sverige", "norsk",
        "bangladesh", "china", "ireland",
    ]
    for w in geo_words:
        name = re.sub(r"\b" + re.escape(w) + r"\b", "", name)
    name = name.replace("-", " ")
    name = re.sub(r"[^\w\s]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def identify_suspicious():
    """Phase 1: Find confirmed matches that need web verification."""
    df = pd.read_csv(os.path.join(TMP_DIR, "reclassified_matches.csv"), dtype=str)
    df["needs_review_bool"] = df["needs_review"].astype(str).str.lower() == "true"
    confirmed_review = df[
        (df["match_status"] == "confirmed") & (df["needs_review_bool"])
    ]

    candidates = []
    for _, row in confirmed_review.iterrows():
        inp = str(row.get("input_company_name", ""))
        mtch = str(row.get("matched_company_name", ""))
        n1 = normalize_name(inp)
        n2 = normalize_name(mtch)

        tsr = fuzz.token_sort_ratio(n1, n2) / 100.0 if n1 and n2 else 0
        containment = n1 in n2 or n2 in n1 if n1 and n2 else False

        if tsr < 0.85:
            candidates.append({
                "input_row_key": str(row["input_row_key"]),
                "input_company_name": inp,
                "matched_company_name": mtch,
                "normalized_input": n1,
                "normalized_matched": n2,
                "token_sort_ratio": round(tsr, 3),
                "passed_via_containment": containment,
                "input_country": str(row.get("input_main_country_code", "")),
                "matched_country": str(row.get("main_country_code", "")),
                "input_city": str(row.get("input_main_city", "")),
                "matched_city": str(row.get("main_city", "")),
                "veridion_id": str(row.get("matched_veridion_id", "")),
                "search_query": f"{inp} company",
            })

    candidates.sort(key=lambda x: x["token_sort_ratio"])

    out_path = os.path.join(TMP_DIR, "web_verify_candidates.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(candidates, f, indent=2, ensure_ascii=False)

    print(f"Found {len(candidates)} suspicious confirmed matches for web verification")
    print(f"Saved to {out_path}")
    print()
    for c in candidates:
        flag = " [CONTAINMENT]" if c["passed_via_containment"] else ""
        print(f"  tsr={c['token_sort_ratio']:.2f}{flag} [{c['input_country']}->{c['matched_country']}]")
        print(f"    IN:  {c['input_company_name'][:65]}")
        print(f"    OUT: {c['matched_company_name'][:65]}")
        print()

    return candidates


def apply_decisions():
    """Phase 2: Apply orchestrator's verification decisions and build human review sheet."""
    decisions_path = os.path.join(TMP_DIR, "web_verification_decisions.json")
    human_review_path = os.path.join(TMP_DIR, "human_review_cases.json")

    if not os.path.exists(decisions_path):
        print(f"ERROR: {decisions_path} not found.")
        return

    with open(decisions_path, "r", encoding="utf-8") as f:
        decisions = json.load(f)

    # Load human review cases (with all candidates)
    human_cases = []
    if os.path.exists(human_review_path):
        with open(human_review_path, "r", encoding="utf-8") as f:
            human_cases = json.load(f)

    df = pd.read_csv(os.path.join(TMP_DIR, "reclassified_matches.csv"), dtype=str)

    changes = {
        "to_no_good_match": 0,
        "to_special_case": 0,
        "to_human_review": 0,
        "kept_confirmed": 0,
    }

    human_review_row_keys = set()

    for decision in decisions:
        row_key = str(decision["input_row_key"])
        new_status = decision["new_status"]
        reason = decision.get("reason", "verification")

        mask = df["input_row_key"].astype(str) == row_key
        if mask.sum() == 0:
            print(f"  WARNING: row_key {row_key} not found")
            continue

        old_status = df.loc[mask, "match_status"].values[0]

        if new_status == "needs_human_review":
            # Keep as confirmed in CSV but mark for human review
            df.loc[mask, "needs_review"] = "True"
            old_rationale = str(df.loc[mask, "match_rationale"].values[0])
            df.loc[mask, "match_rationale"] = (
                f"{old_rationale} | NEEDS HUMAN REVIEW: {reason}"
            )
            human_review_row_keys.add(row_key)
            changes["to_human_review"] += 1
        elif new_status != old_status:
            df.loc[mask, "match_status"] = new_status
            old_rationale = str(df.loc[mask, "match_rationale"].values[0])
            df.loc[mask, "match_rationale"] = (
                f"{old_rationale} | Verified: {reason}"
            )
            if new_status == "no_good_match":
                changes["to_no_good_match"] += 1
            elif new_status == "special_case":
                changes["to_special_case"] += 1
        else:
            changes["kept_confirmed"] += 1

    # Save updated reclassified matches
    out_path = os.path.join(TMP_DIR, "reclassified_matches.csv")
    df.to_csv(out_path, index=False)

    # Build human review sheet CSV (flat format for Excel)
    review_rows = []
    for case in human_cases:
        rk = case["input_row_key"]
        inp = case["input_company_name"]
        current = case["current_match"]
        current_vid = case["current_match_vid"]
        review_reason = case["review_reason"]
        inp_country = case.get("input_country", "")
        inp_city = case.get("input_city", "")

        for i, cand in enumerate(case.get("all_candidates", [])):
            is_current = cand["veridion_id"] == current_vid
            review_rows.append({
                "input_row_key": rk,
                "input_company_name": inp,
                "input_country": inp_country,
                "input_city": inp_city,
                "candidate_rank": i + 1,
                "candidate_name": cand["company_name"],
                "candidate_veridion_id": cand["veridion_id"],
                "composite_score": round(cand["composite_score"], 3),
                "name_score": round(cand["name_score"], 3),
                "country_score": round(cand["country_score"], 3),
                "city_score": round(cand["city_score"], 3),
                "is_current_match": "YES" if is_current else "",
                "review_reason": review_reason if i == 0 else "",
                "human_decision": "",  # blank column for human to fill in
            })

        # Add separator row between companies (empty row for readability)
        review_rows.append({
            "input_row_key": "",
            "input_company_name": "",
            "input_country": "",
            "input_city": "",
            "candidate_rank": "",
            "candidate_name": "",
            "candidate_veridion_id": "",
            "composite_score": "",
            "name_score": "",
            "country_score": "",
            "city_score": "",
            "is_current_match": "",
            "review_reason": "",
            "human_decision": "",
        })

    # Save human review sheet
    if review_rows:
        # Remove last separator
        if review_rows and review_rows[-1]["input_row_key"] == "":
            review_rows.pop()

        df_review = pd.DataFrame(review_rows)
        review_csv_path = os.path.join(TMP_DIR, "human_review_sheet.csv")
        df_review.to_csv(review_csv_path, index=False)
        print(f"Saved human review sheet to {review_csv_path}")
        print(f"  {len(human_cases)} companies with {len(review_rows)} candidate rows")

    # Save report
    report = {
        "total_decisions": len(decisions),
        "changes": changes,
        "human_review_companies": len(human_cases),
        "final_counts": {
            "confirmed": int((df["match_status"] == "confirmed").sum()),
            "no_good_match": int((df["match_status"] == "no_good_match").sum()),
            "special_case": int((df["match_status"] == "special_case").sum()),
        },
    }
    report_path = os.path.join(TMP_DIR, "web_verification_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\n=== Verification Applied ===")
    print(f"  Reclassified to no_good_match: {changes['to_no_good_match']}")
    print(f"  Reclassified to special_case:  {changes['to_special_case']}")
    print(f"  Sent to human review:          {changes['to_human_review']}")
    print(f"  Kept as confirmed:             {changes['kept_confirmed']}")
    print(f"\nFinal counts:")
    print(f"  Confirmed:     {report['final_counts']['confirmed']}")
    print(f"  No Good Match: {report['final_counts']['no_good_match']}")
    print(f"  Special Case:  {report['final_counts']['special_case']}")
    print(f"\nSaved to {out_path}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python web_verify_matches.py [identify|apply]")
        return

    command = sys.argv[1]
    if command == "identify":
        identify_suspicious()
    elif command == "apply":
        apply_decisions()
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
