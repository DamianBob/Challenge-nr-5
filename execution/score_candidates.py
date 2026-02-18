"""
Deterministic scoring engine for entity resolution.
Scores each candidate against the input company using a weighted rubric.

Inputs:
  .tmp/preprocessed_companies.json

Outputs:
  .tmp/scored_candidates.json - all scores per company
  .tmp/tier_assignments.json - tier classification per company
  .tmp/auto_resolved.csv - tier 1 (high confidence) matches
"""

import csv
import json
import os
import re

from rapidfuzz import fuzz

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")

# Scoring weights
W_NAME = 0.40
W_COUNTRY = 0.25
W_CITY = 0.15
W_ADDRESS = 0.10
W_SIGNAL = 0.10

# Tier thresholds
TIER_1_THRESHOLD = 0.85
TIER_2_THRESHOLD = 0.50


def score_name(input_name: str, input_name_stripped: str, candidate: dict) -> float:
    """Score name similarity between input and candidate. Returns 0-1."""
    if not input_name:
        return 0.0

    # Collect all candidate name variants (both original and stripped)
    name_variants = []
    if candidate.get("company_name"):
        name_variants.append(candidate["company_name"])
    if candidate.get("company_name_stripped"):
        name_variants.append(candidate["company_name_stripped"])
    for n in candidate.get("company_legal_names", []):
        name_variants.append(n)
    for n in candidate.get("legal_names_stripped", []):
        name_variants.append(n)
    for n in candidate.get("company_commercial_names", []):
        name_variants.append(n)
    for n in candidate.get("commercial_names_stripped", []):
        name_variants.append(n)

    if not name_variants:
        return 0.0

    best_score = 0.0
    for variant in name_variants:
        if not variant:
            continue
        # Use both input variants (original and stripped)
        for inp in [input_name, input_name_stripped]:
            if not inp:
                continue
            # token_sort_ratio handles word reordering
            tsr = fuzz.token_sort_ratio(inp.lower(), variant.lower()) / 100.0
            # partial_ratio handles substring matches
            pr = fuzz.partial_ratio(inp.lower(), variant.lower()) / 100.0
            # Weighted combination favoring token_sort_ratio
            combined = tsr * 0.6 + pr * 0.4
            best_score = max(best_score, combined)

    # Bonus for exact substring containment
    input_lower = input_name_stripped.lower() if input_name_stripped else input_name.lower()
    for variant in name_variants:
        if not variant:
            continue
        variant_lower = variant.lower()
        if input_lower in variant_lower or variant_lower in input_lower:
            best_score = min(best_score + 0.10, 1.0)
            break

    return round(best_score, 4)


def score_country(input_country_code: str, candidate: dict) -> float:
    """Score country match. Returns 0-1."""
    if not input_country_code:
        return 0.0  # Will be redistributed

    cand_country = candidate.get("main_country_code", "")
    if cand_country and input_country_code.upper() == cand_country.upper():
        return 1.0

    # Check if input country appears in locations field
    locations = candidate.get("locations", "")
    if locations and input_country_code.upper() in locations.upper():
        return 0.6

    if not cand_country:
        return 0.0  # Missing data, will be handled by weight redistribution

    return 0.0


def score_city(input_city: str, candidate: dict) -> float:
    """Score city match. Returns 0-1."""
    if not input_city:
        return 0.0  # Will be redistributed

    cand_city = candidate.get("main_city", "")
    if not cand_city:
        return 0.0

    ratio = fuzz.ratio(input_city.lower(), cand_city.lower()) / 100.0
    return round(ratio, 4)


def score_address(input_postcode: str, input_street: str, candidate: dict) -> float:
    """Score address match. Returns 0-1."""
    has_input = bool(input_postcode or input_street)
    if not has_input:
        return 0.0  # Will be redistributed

    scores = []

    # Postcode
    cand_postcode = candidate.get("main_postcode", "")
    if input_postcode and cand_postcode:
        if input_postcode == cand_postcode:
            scores.append(1.0)
        elif len(input_postcode) >= 3 and len(cand_postcode) >= 3 and input_postcode[:3] == cand_postcode[:3]:
            scores.append(0.5)
        else:
            scores.append(0.0)

    # Street
    cand_street = candidate.get("main_street", "")
    if input_street and cand_street:
        street_score = fuzz.ratio(input_street.lower(), cand_street.lower()) / 100.0
        scores.append(street_score)

    if not scores:
        return 0.0

    return round(sum(scores) / len(scores), 4)


def score_signal(input_name: str, candidate: dict) -> float:
    """Score business signals. Returns 0-1."""
    score = 0.0

    # Domain contains input name tokens
    domain = candidate.get("website_domain", "").lower()
    if domain and input_name:
        # Extract meaningful tokens from input name (>2 chars)
        tokens = [t.lower() for t in re.split(r'\W+', input_name) if len(t) > 2]
        for token in tokens:
            if token in domain:
                score += 0.5
                break

    # Has website
    if candidate.get("website_url"):
        score += 0.25

    # Has revenue data
    if candidate.get("revenue") is not None:
        score += 0.25

    return min(score, 1.0)


def compute_composite_score(input_data: dict, candidate: dict) -> dict:
    """Compute the full composite score for an input-candidate pair."""
    input_name = input_data.get("input_company_name", "")
    input_name_stripped = input_data.get("input_company_name_stripped", "")
    input_country = input_data.get("input_main_country_code", "")
    input_city = input_data.get("input_main_city", "")
    input_postcode = input_data.get("input_main_postcode", "")
    input_street = input_data.get("input_main_street", "")

    # Compute component scores
    n_score = score_name(input_name, input_name_stripped, candidate)
    c_score = score_country(input_country, candidate)
    ci_score = score_city(input_city, candidate)
    a_score = score_address(input_postcode, input_street, candidate)
    s_score = score_signal(input_name_stripped or input_name, candidate)

    # Handle weight redistribution when fields are missing
    weights = {
        "name": W_NAME,
        "country": W_COUNTRY,
        "city": W_CITY,
        "address": W_ADDRESS,
        "signal": W_SIGNAL,
    }

    # Redistribute weights for missing input fields
    missing_weight = 0.0
    active_weights = {}

    if not input_country and not candidate.get("main_country_code"):
        missing_weight += weights["country"]
    else:
        active_weights["country"] = weights["country"]

    if not input_city:
        missing_weight += weights["city"]
    else:
        active_weights["city"] = weights["city"]

    if not input_postcode and not input_street:
        missing_weight += weights["address"]
    else:
        active_weights["address"] = weights["address"]

    # Always keep name and signal active
    active_weights["name"] = weights["name"]
    active_weights["signal"] = weights["signal"]

    # Redistribute missing weight proportionally to active weights
    if missing_weight > 0 and active_weights:
        total_active = sum(active_weights.values())
        for key in active_weights:
            active_weights[key] += missing_weight * (active_weights[key] / total_active)

    # Compute composite
    composite = (
        n_score * active_weights.get("name", W_NAME)
        + c_score * active_weights.get("country", 0)
        + ci_score * active_weights.get("city", 0)
        + a_score * active_weights.get("address", 0)
        + s_score * active_weights.get("signal", W_SIGNAL)
    )

    return {
        "veridion_id": candidate.get("veridion_id", ""),
        "company_name": candidate.get("company_name", ""),
        "composite_score": round(composite, 4),
        "name_score": round(n_score, 4),
        "country_score": round(c_score, 4),
        "city_score": round(ci_score, 4),
        "address_score": round(a_score, 4),
        "signal_score": round(s_score, 4),
    }


def classify_tier(best_score: float) -> int:
    """Classify a company into resolution tier based on best candidate score."""
    if best_score >= TIER_1_THRESHOLD:
        return 1
    elif best_score >= TIER_2_THRESHOLD:
        return 2
    else:
        return 3


def main():
    input_path = os.path.join(TMP_DIR, "preprocessed_companies.json")
    print(f"Loading preprocessed data from {input_path}...")

    with open(input_path, "r", encoding="utf-8") as f:
        companies = json.load(f)

    print(f"Scoring {len(companies)} companies...")

    scored = {}
    tier_assignments = {"tier_1": [], "tier_2": [], "tier_3": []}
    auto_resolved = []

    for row_key, company in companies.items():
        input_data = company["input"]
        candidates = company["candidates"]

        if not candidates:
            tier_assignments["tier_3"].append({
                "input_row_key": row_key,
                "input_company_name": input_data.get("input_company_name", ""),
                "reason": "no_candidates",
            })
            scored[row_key] = {"input": input_data, "scores": [], "best_score": 0, "tier": 3}
            continue

        # Score each candidate
        candidate_scores = []
        for candidate in candidates:
            score_result = compute_composite_score(input_data, candidate)
            candidate_scores.append(score_result)

        # Sort by composite score descending
        candidate_scores.sort(key=lambda x: x["composite_score"], reverse=True)

        best = candidate_scores[0]
        best_score = best["composite_score"]
        tier = classify_tier(best_score)

        # Check if top two are very close (needs_review)
        needs_review = False
        if len(candidate_scores) >= 2:
            diff = best_score - candidate_scores[1]["composite_score"]
            if diff < 0.05 and best_score >= TIER_2_THRESHOLD:
                needs_review = True

        scored[row_key] = {
            "input": input_data,
            "scores": candidate_scores,
            "best_score": best_score,
            "tier": tier,
            "needs_review": needs_review,
        }

        tier_entry = {
            "input_row_key": row_key,
            "input_company_name": input_data.get("input_company_name", ""),
            "best_veridion_id": best["veridion_id"],
            "best_company_name": best["company_name"],
            "best_score": best_score,
            "needs_review": needs_review,
        }

        if tier == 1:
            tier_assignments["tier_1"].append(tier_entry)
            # Generate match rationale
            rationale_parts = []
            if best["name_score"] >= 0.8:
                rationale_parts.append("strong name match")
            if best["country_score"] >= 0.8:
                rationale_parts.append("country match")
            if best["city_score"] >= 0.7:
                rationale_parts.append("city match")
            if best["signal_score"] >= 0.5:
                rationale_parts.append("domain/website match")
            rationale = "Auto-resolved: " + ", ".join(rationale_parts) if rationale_parts else "Auto-resolved: high composite score"

            auto_resolved.append({
                "input_row_key": row_key,
                "input_company_name": input_data.get("input_company_name", ""),
                "matched_veridion_id": best["veridion_id"],
                "matched_company_name": best["company_name"],
                "confidence_score": best_score,
                "resolution_tier": 1,
                "match_rationale": rationale,
                "needs_review": needs_review,
                "name_score": best["name_score"],
                "country_score": best["country_score"],
                "city_score": best["city_score"],
                "address_score": best["address_score"],
                "signal_score": best["signal_score"],
            })
        elif tier == 2:
            tier_assignments["tier_2"].append(tier_entry)
        else:
            tier_assignments["tier_3"].append(tier_entry)

    # Save outputs
    scored_path = os.path.join(TMP_DIR, "scored_candidates.json")
    with open(scored_path, "w", encoding="utf-8") as f:
        json.dump(scored, f, ensure_ascii=False, indent=2)

    tiers_path = os.path.join(TMP_DIR, "tier_assignments.json")
    with open(tiers_path, "w", encoding="utf-8") as f:
        json.dump(tier_assignments, f, ensure_ascii=False, indent=2)

    auto_path = os.path.join(TMP_DIR, "auto_resolved.csv")
    if auto_resolved:
        fieldnames = auto_resolved[0].keys()
        with open(auto_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(auto_resolved)

    # Print summary
    t1 = len(tier_assignments["tier_1"])
    t2 = len(tier_assignments["tier_2"])
    t3 = len(tier_assignments["tier_3"])
    total = t1 + t2 + t3

    print(f"\n--- Scoring Summary ---")
    print(f"Total companies: {total}")
    print(f"Tier 1 (auto-resolve, >= {TIER_1_THRESHOLD}): {t1} ({t1/total*100:.1f}%)")
    print(f"Tier 2 (orchestrator review, {TIER_2_THRESHOLD}-{TIER_1_THRESHOLD}): {t2} ({t2/total*100:.1f}%)")
    print(f"Tier 3 (web verify, < {TIER_2_THRESHOLD}): {t3} ({t3/total*100:.1f}%)")
    print(f"Needs review (close scores): {sum(1 for s in scored.values() if s.get('needs_review'))}")

    # Score distribution
    all_best = [s["best_score"] for s in scored.values() if s["best_score"] > 0]
    if all_best:
        print(f"\nScore distribution:")
        print(f"  Min: {min(all_best):.3f}")
        print(f"  Max: {max(all_best):.3f}")
        print(f"  Mean: {sum(all_best)/len(all_best):.3f}")
        # Histogram buckets
        buckets = [0] * 10
        for s in all_best:
            idx = min(int(s * 10), 9)
            buckets[idx] += 1
        for i, count in enumerate(buckets):
            lo = i / 10
            hi = (i + 1) / 10
            bar = "#" * count
            print(f"  [{lo:.1f}-{hi:.1f}): {count:4d} {bar}")


if __name__ == "__main__":
    main()
