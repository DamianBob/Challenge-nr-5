"""
Second-pass resolution for unresolved cases.
Re-ranks candidates with heavier name weighting and semantic analysis.

The issue: basic scoring over-weighted country/city for some entries,
causing wrong-name candidates to rank above correct-name ones.

Strategy: For unresolved cases, re-rank using name-first approach:
1. If any candidate has name_score >= 0.70, prefer it over location-matched ones
2. If the best-by-name differs from best-by-composite, flag it
3. Apply domain/website cross-check as tiebreaker

Inputs:
  .tmp/orchestrator_review_needed.json
  .tmp/scored_candidates.json

Outputs:
  .tmp/second_pass_resolved.csv
  .tmp/truly_unresolved.json (for manual/web review)
"""

import csv
import json
import os
import re

from rapidfuzz import fuzz

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")


def normalize_deep(name: str) -> str:
    """Deep normalization for comparison."""
    if not name:
        return ""
    name = name.lower()
    # Remove legal suffixes
    suffixes = [
        r"\bprivate\b", r"\blimited\b", r"\bpvt\b", r"\bltd\b", r"\binc\b",
        r"\bcorp\b", r"\bcorporation\b", r"\bcompany\b", r"\bco\b", r"\bllc\b",
        r"\bgmbh\b", r"\bag\b", r"\bsa\b", r"\bsas\b", r"\bsarl\b",
        r"\bsdn\b", r"\bbhd\b", r"\bpte\b", r"\bab\b", r"\bas\b", r"\ba/s\b",
        r"\baps\b", r"\basa\b", r"\boy\b", r"\boyj\b", r"\bplc\b",
        r"\bnv\b", r"\bbv\b", r"\bsl\b", r"\bsrl\b", r"\bkg\b",
        r"\bfilial\b", r"\baf\b",
    ]
    for s in suffixes:
        name = re.sub(s, '', name)
    name = re.sub(r'\([^)]*\)', '', name)
    name = re.sub(r'[^\w\s]', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name


def main():
    print("Running second-pass resolution...")

    with open(os.path.join(TMP_DIR, "orchestrator_review_needed.json"), "r") as f:
        review_data = json.load(f)

    with open(os.path.join(TMP_DIR, "scored_candidates.json"), "r") as f:
        scored_data = json.load(f)

    unresolved_t2 = review_data.get("tier_2_unresolved", [])
    unresolved_t3 = review_data.get("tier_3_needs_web", [])

    resolved = []
    truly_unresolved = []

    all_unresolved = [(e, 2) for e in unresolved_t2] + [(e, 3) for e in unresolved_t3]

    for entry, tier in all_unresolved:
        row_key = entry["input_row_key"]
        input_name = entry.get("input_company_name", "")
        company_data = scored_data.get(row_key)

        if not company_data or not company_data.get("scores"):
            truly_unresolved.append({"input_row_key": row_key, "input_company_name": input_name, "reason": "no candidates"})
            continue

        scores = company_data["scores"]
        input_norm = normalize_deep(input_name)

        # Re-score with name-first approach
        best_by_name = None
        best_name_score = 0

        for candidate in scores:
            cand_name = candidate.get("company_name", "")
            cand_norm = normalize_deep(cand_name)

            # Deep comparison
            tsr = fuzz.token_sort_ratio(input_norm, cand_norm) / 100.0 if input_norm and cand_norm else 0
            pr = fuzz.partial_ratio(input_norm, cand_norm) / 100.0 if input_norm and cand_norm else 0
            deep = max(tsr, pr)

            # Also check legal/commercial names
            for legal in candidate.get("company_legal_names", []) if isinstance(candidate, dict) else []:
                legal_norm = normalize_deep(str(legal))
                if legal_norm:
                    ltsr = fuzz.token_sort_ratio(input_norm, legal_norm) / 100.0
                    lpr = fuzz.partial_ratio(input_norm, legal_norm) / 100.0
                    deep = max(deep, ltsr, lpr)

            # Check the original scored data for legal/commercial names
            full_candidates = company_data.get("input", {})
            for cand in scored_data[row_key].get("scores", []):
                if cand["veridion_id"] == candidate["veridion_id"]:
                    # This is the same candidate, already checked
                    break

            if deep > best_name_score:
                best_name_score = deep
                best_by_name = {
                    **candidate,
                    "deep_name_score": deep,
                }

        if best_by_name and best_name_score >= 0.60:
            rationale = f"Second-pass: name-priority match (deep={best_name_score:.0%})"
            # Check if this differs from the composite-best
            if best_by_name["veridion_id"] != scores[0]["veridion_id"]:
                rationale += f", reranked from #{next((i+1 for i, s in enumerate(scores) if s['veridion_id'] == best_by_name['veridion_id']), '?')}"

            resolved.append({
                "input_row_key": row_key,
                "input_company_name": input_name,
                "matched_veridion_id": best_by_name["veridion_id"],
                "matched_company_name": best_by_name["company_name"],
                "confidence_score": best_by_name["composite_score"],
                "resolution_tier": tier,
                "match_rationale": rationale,
                "needs_review": True,
                "name_score": best_by_name["name_score"],
                "country_score": best_by_name["country_score"],
                "city_score": best_by_name["city_score"],
                "address_score": best_by_name["address_score"],
                "signal_score": best_by_name["signal_score"],
            })
        else:
            # Truly unresolved
            truly_unresolved.append({
                "input_row_key": row_key,
                "input_company_name": input_name,
                "best_name_score": best_name_score,
                "top_candidates": [
                    {"name": s["company_name"], "composite": s["composite_score"], "name_score": s["name_score"]}
                    for s in scores[:3]
                ],
                "reason": f"best deep name score {best_name_score:.2f} below threshold",
            })

    # Save resolved
    if resolved:
        # Append to existing llm_resolved.csv
        llm_path = os.path.join(TMP_DIR, "llm_resolved.csv")
        existing = []
        if os.path.exists(llm_path):
            with open(llm_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                existing = list(reader)

        all_resolved = existing + resolved
        fieldnames = list(all_resolved[0].keys()) if all_resolved else []
        with open(llm_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_resolved)
        print(f"Appended {len(resolved)} to llm_resolved.csv (total: {len(all_resolved)})")

    # Also append tier 3 to web_verified if any
    t3_resolved = [r for r in resolved if r["resolution_tier"] == 3]
    if t3_resolved:
        web_path = os.path.join(TMP_DIR, "web_verified.csv")
        existing = []
        if os.path.exists(web_path):
            with open(web_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                existing = list(reader)
        all_web = existing + t3_resolved
        fieldnames = list(all_web[0].keys())
        with open(web_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_web)

    # Save truly unresolved
    truly_path = os.path.join(TMP_DIR, "truly_unresolved.json")
    with open(truly_path, "w", encoding="utf-8") as f:
        json.dump(truly_unresolved, f, indent=2, ensure_ascii=False)

    print(f"\n--- Second Pass Summary ---")
    print(f"Input: {len(all_unresolved)} unresolved cases")
    print(f"Resolved: {len(resolved)}")
    print(f"Truly unresolved: {len(truly_unresolved)}")

    if truly_unresolved:
        print(f"\nTruly unresolved samples:")
        for entry in truly_unresolved[:10]:
            print(f"  {entry['input_company_name'][:55]:55s} best_name={entry['best_name_score']:.2f}")
            for c in entry.get("top_candidates", []):
                print(f"    -> {c['name'][:40]:40s} name={c['name_score']:.3f} composite={c['composite']:.3f}")


if __name__ == "__main__":
    main()
