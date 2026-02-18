"""
Orchestrator-level resolution for Tier 2 and Tier 3 companies.
Applies additional heuristics beyond the basic scoring to resolve ambiguous matches.

This script acts as the orchestrator's "intelligent routing" for cases where
deterministic scoring alone isn't sufficient.

Inputs:
  .tmp/scored_candidates.json
  .tmp/tier_assignments.json

Outputs:
  .tmp/llm_resolved.csv (Tier 2 resolutions)
  .tmp/web_verified.csv (Tier 3 resolutions)
  .tmp/orchestrator_review_needed.json (truly ambiguous cases for manual review)
"""

import csv
import json
import os
import re

from rapidfuzz import fuzz

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")


def normalize_for_comparison(name: str) -> str:
    """Aggressive normalization for deep comparison."""
    if not name:
        return ""
    name = name.lower()
    # Remove all legal suffixes and common words
    remove_words = [
        "private", "limited", "pvt", "ltd", "inc", "corp", "corporation",
        "company", "co", "llc", "gmbh", "ag", "sa", "sas", "sarl",
        "sdn", "bhd", "pte", "ab", "as", "a/s", "aps", "asa", "oy", "oyj",
        "plc", "nv", "bv", "sl", "srl", "kg", "ev", "hb", "i/s",
        "the", "of", "and", "&", "for", "in",
        "filial", "af", "branch", "division", "group", "holding",
        "international", "intl",
    ]
    # Also remove country names and common geographic qualifiers
    for word in remove_words:
        name = re.sub(r'\b' + re.escape(word) + r'\b', '', name)
    # Remove parenthesized content
    name = re.sub(r'\([^)]*\)', '', name)
    # Remove punctuation and extra whitespace
    name = re.sub(r'[^\w\s]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name


def extract_core_tokens(name: str) -> set:
    """Extract core meaningful tokens from a company name."""
    normalized = normalize_for_comparison(name)
    tokens = set(normalized.split())
    # Remove very short tokens (likely abbreviations of removed words)
    return {t for t in tokens if len(t) > 1}


def resolve_tier2(scored_data: dict, tier2_entries: list) -> tuple[list[dict], list[dict]]:
    """
    Resolve Tier 2 companies using additional heuristics.
    Returns (resolved, needs_manual_review).
    """
    resolved = []
    needs_review = []

    for entry in tier2_entries:
        row_key = entry["input_row_key"]
        company_data = scored_data.get(row_key)
        if not company_data:
            needs_review.append(entry)
            continue

        input_data = company_data["input"]
        scores = company_data["scores"]
        input_name = input_data.get("input_company_name", "")
        input_name_stripped = input_data.get("input_company_name_stripped", "")
        input_country = input_data.get("input_main_country_code", "")

        if not scores:
            needs_review.append(entry)
            continue

        best = scores[0]
        best_score = best["composite_score"]
        best_name = best.get("company_name", "")

        # Strategy 1: Core token overlap
        # If the core meaningful tokens significantly overlap, it's likely a match
        input_tokens = extract_core_tokens(input_name_stripped or input_name)
        best_tokens = extract_core_tokens(best_name)

        if input_tokens and best_tokens:
            overlap = input_tokens & best_tokens
            # Jaccard-like similarity on core tokens
            union = input_tokens | best_tokens
            token_overlap = len(overlap) / len(union) if union else 0
        else:
            token_overlap = 0

        # Strategy 2: Check if input name contains the candidate name or vice versa
        input_norm = normalize_for_comparison(input_name_stripped or input_name)
        best_norm = normalize_for_comparison(best_name)
        containment = input_norm in best_norm or best_norm in input_norm if input_norm and best_norm else False

        # Strategy 3: Deep fuzzy match on normalized names
        deep_ratio = fuzz.token_sort_ratio(input_norm, best_norm) / 100.0 if input_norm and best_norm else 0

        # Decision logic
        rationale_parts = []
        accept = False

        # High token overlap with decent base score
        if token_overlap >= 0.5 and best_score >= 0.60:
            accept = True
            rationale_parts.append(f"core token overlap {token_overlap:.0%}")

        # Name containment
        if containment and best_score >= 0.55:
            accept = True
            rationale_parts.append("name containment")

        # Deep fuzzy match
        if deep_ratio >= 0.80 and best_score >= 0.55:
            accept = True
            rationale_parts.append(f"deep match {deep_ratio:.0%}")

        # Score >= 0.80 with country match
        if best_score >= 0.80 and best.get("country_score", 0) >= 0.6:
            accept = True
            rationale_parts.append(f"high score + country")

        # Score >= 0.75 with country match and reasonable name
        if best_score >= 0.75 and best.get("country_score", 0) >= 0.6 and best.get("name_score", 0) >= 0.6:
            accept = True
            rationale_parts.append("good score + country + name")

        # Second candidate check: if the gap between top 2 is very small,
        # and both have decent scores, flag for review
        if accept and len(scores) >= 2:
            second = scores[1]
            gap = best_score - second["composite_score"]
            if gap < 0.03 and second["composite_score"] >= 0.65:
                # Very close -- still accept best but flag
                rationale_parts.append(f"close runner-up ({gap:.3f} gap)")

        if accept:
            rationale = "Orchestrator-resolved: " + ", ".join(rationale_parts)
            resolved.append({
                "input_row_key": row_key,
                "input_company_name": input_name,
                "matched_veridion_id": best["veridion_id"],
                "matched_company_name": best_name,
                "confidence_score": best_score,
                "resolution_tier": 2,
                "match_rationale": rationale,
                "needs_review": company_data.get("needs_review", False),
                "name_score": best["name_score"],
                "country_score": best["country_score"],
                "city_score": best["city_score"],
                "address_score": best["address_score"],
                "signal_score": best["signal_score"],
            })
        else:
            needs_review.append({
                **entry,
                "input_name_norm": input_norm,
                "best_name_norm": best_norm,
                "token_overlap": token_overlap,
                "deep_ratio": deep_ratio,
                "containment": containment,
                "all_candidates": [
                    {
                        "veridion_id": s["veridion_id"],
                        "company_name": s["company_name"],
                        "score": s["composite_score"],
                        "name_score": s["name_score"],
                        "country_score": s["country_score"],
                    }
                    for s in scores[:3]
                ],
            })

    return resolved, needs_review


def resolve_tier3(scored_data: dict, tier3_entries: list) -> tuple[list[dict], list[dict]]:
    """
    Resolve Tier 3 companies. These have very low scores and likely need
    web verification. For now, accept the best candidate if there's any
    reasonable signal, otherwise mark as unmatched.
    """
    resolved = []
    needs_web = []

    for entry in tier3_entries:
        row_key = entry["input_row_key"]
        company_data = scored_data.get(row_key)

        if not company_data or not company_data.get("scores"):
            resolved.append({
                "input_row_key": row_key,
                "input_company_name": entry.get("input_company_name", ""),
                "matched_veridion_id": "unmatched",
                "matched_company_name": "",
                "confidence_score": 0,
                "resolution_tier": 3,
                "match_rationale": "No candidates available",
                "needs_review": True,
                "name_score": 0, "country_score": 0, "city_score": 0,
                "address_score": 0, "signal_score": 0,
            })
            continue

        # For tier 3, check if the best candidate has a strong name signal
        # even if overall score is low (e.g., country mismatch dragging it down)
        best = company_data["scores"][0]
        input_name = company_data["input"].get("input_company_name_stripped", "")
        best_name = best.get("company_name", "")

        input_norm = normalize_for_comparison(input_name)
        best_norm = normalize_for_comparison(best_name)
        deep_ratio = fuzz.token_sort_ratio(input_norm, best_norm) / 100.0 if input_norm and best_norm else 0

        if deep_ratio >= 0.70 or best["name_score"] >= 0.70:
            resolved.append({
                "input_row_key": row_key,
                "input_company_name": entry.get("input_company_name", ""),
                "matched_veridion_id": best["veridion_id"],
                "matched_company_name": best_name,
                "confidence_score": best["composite_score"],
                "resolution_tier": 3,
                "match_rationale": f"Tier 3 accepted: strong name match (deep={deep_ratio:.0%}, name_score={best['name_score']:.2f})",
                "needs_review": True,
                "name_score": best["name_score"],
                "country_score": best["country_score"],
                "city_score": best["city_score"],
                "address_score": best["address_score"],
                "signal_score": best["signal_score"],
            })
        else:
            needs_web.append({
                **entry,
                "best_candidate": best_name,
                "best_score": best["composite_score"],
                "deep_ratio": deep_ratio,
            })

    return resolved, needs_web


def main():
    print("Running orchestrator resolution...")

    # Load scored data
    with open(os.path.join(TMP_DIR, "scored_candidates.json"), "r") as f:
        scored_data = json.load(f)

    with open(os.path.join(TMP_DIR, "tier_assignments.json"), "r") as f:
        tiers = json.load(f)

    # Process Tier 2
    print(f"\nProcessing {len(tiers['tier_2'])} Tier 2 companies...")
    t2_resolved, t2_review = resolve_tier2(scored_data, tiers["tier_2"])
    print(f"  Resolved: {len(t2_resolved)}")
    print(f"  Needs manual review: {len(t2_review)}")

    # Process Tier 3
    print(f"\nProcessing {len(tiers['tier_3'])} Tier 3 companies...")
    t3_resolved, t3_web = resolve_tier3(scored_data, tiers["tier_3"])
    print(f"  Resolved: {len(t3_resolved)}")
    print(f"  Needs web verification: {len(t3_web)}")

    # Save Tier 2 resolved
    llm_path = os.path.join(TMP_DIR, "llm_resolved.csv")
    if t2_resolved:
        fieldnames = t2_resolved[0].keys()
        with open(llm_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(t2_resolved)
    else:
        # Write empty file with headers
        with open(llm_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["input_row_key", "input_company_name", "matched_veridion_id",
                           "matched_company_name", "confidence_score", "resolution_tier",
                           "match_rationale", "needs_review", "name_score", "country_score",
                           "city_score", "address_score", "signal_score"])
    print(f"\nSaved Tier 2 resolutions to {llm_path}")

    # Save Tier 3 resolved
    web_path = os.path.join(TMP_DIR, "web_verified.csv")
    if t3_resolved:
        fieldnames = t3_resolved[0].keys()
        with open(web_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(t3_resolved)
    else:
        with open(web_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["input_row_key", "input_company_name", "matched_veridion_id",
                           "matched_company_name", "confidence_score", "resolution_tier",
                           "match_rationale", "needs_review", "name_score", "country_score",
                           "city_score", "address_score", "signal_score"])
    print(f"Saved Tier 3 resolutions to {web_path}")

    # Save cases needing manual review
    review_path = os.path.join(TMP_DIR, "orchestrator_review_needed.json")
    review_data = {
        "tier_2_unresolved": t2_review,
        "tier_3_needs_web": t3_web,
        "total_unresolved": len(t2_review) + len(t3_web),
    }
    with open(review_path, "w", encoding="utf-8") as f:
        json.dump(review_data, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {review_data['total_unresolved']} unresolved cases to {review_path}")

    # Print samples of unresolved
    if t2_review:
        print(f"\nSample unresolved Tier 2:")
        for entry in t2_review[:5]:
            print(f"  {entry['input_company_name'][:50]:50s} -> {entry.get('best_name_norm', 'N/A')[:30]} (overlap={entry.get('token_overlap', 0):.2f}, deep={entry.get('deep_ratio', 0):.2f})")
            if entry.get("all_candidates"):
                for c in entry["all_candidates"]:
                    print(f"    Candidate: {c['company_name'][:40]:40s} score={c['score']:.3f} name={c['name_score']:.3f} country={c['country_score']:.1f}")

    if t3_web:
        print(f"\nUnresolved Tier 3:")
        for entry in t3_web:
            print(f"  {entry['input_company_name'][:50]} -> best: {entry.get('best_candidate', 'N/A')[:30]} (score={entry.get('best_score', 0):.3f})")


if __name__ == "__main__":
    main()
