---
description: Resolve input companies to best Veridion candidate match using scoring pipeline
triggers: ["match companies", "entity resolution", "resolve suppliers", "find best match"]
inputs: CSV with input companies and up to 5 candidates each (presales_data_sample.csv)
outputs: Resolved matches CSV with confidence scores and match rationale
---

# Entity Resolution Directive

## Goal

For each input company in the dataset, select the best matching candidate from Veridion's entity resolution engine results, or mark as "unmatched" if no candidate is accurate.

## Input Data Structure

Each row in `presales_data_sample.csv` contains:
- **Input fields** (what the client provided): `input_row_key`, `input_company_name`, `input_main_country_code`, `input_main_country`, `input_main_region`, `input_main_city`, `input_main_postcode`, `input_main_street`, `input_main_street_number`
- **Candidate fields** (Veridion match): `veridion_id`, `company_name`, `company_legal_names`, `company_commercial_names`, location fields, industry codes, descriptions, etc.

Multiple rows share the same `input_row_key` -- these are candidate matches for the same input company. Up to 5 candidates per input.

## Three-Tier Resolution Strategy

### Tier 1: Auto-Resolve (Deterministic Scoring)
- **Threshold**: Composite score >= 0.85
- **Method**: Weighted scoring rubric (see below)
- **Cost**: $0 (pure computation)
- **Expected**: ~50-55% of companies

### Tier 2: Orchestrator-Assisted
- **Threshold**: Composite score between 0.50 and 0.85
- **Method**: Orchestrator reviews candidates using own reasoning
- **Cost**: Session cost only
- **Expected**: ~35-40% of companies

### Tier 3: Web-Verified
- **Threshold**: Composite score < 0.50 or all candidates score poorly
- **Method**: Orchestrator uses WebSearch to find the real entity, then matches or flags
- **Cost**: Session cost only
- **Expected**: ~5-7% of companies

## Scoring Rubric

### Name Similarity (Weight: 0.40)
- Compare `input_company_name` against:
  - `company_name`
  - Each entry in `company_legal_names` (pipe-delimited)
  - Each entry in `company_commercial_names` (pipe-delimited)
- Use `rapidfuzz.fuzz.token_sort_ratio` (primary) and `rapidfuzz.fuzz.partial_ratio` (secondary)
- Take the maximum score across all name variants
- **Pre-processing**: Strip legal suffixes before comparison:
  - A/S, AS, ApS, I/S (Danish)
  - AB, HB (Swedish)
  - ASA, AS (Norwegian)
  - Oy, Oyj (Finnish)
  - Ltd, Limited, PLC (English)
  - GmbH, AG, KG, e.V. (German)
  - Sdn Bhd, Bhd (Malaysian)
  - Pte Ltd, Pte. Ltd. (Singaporean)
  - LLC, Inc, Corp, Co (US)
  - S.A., S.L., S.R.L. (Spanish/Italian/Romanian)
  - B.V., N.V. (Dutch)
  - SARL, SAS, SA (French)
  - (Private) Limited, Pvt Ltd (South Asian)
- **Bonus**: If `input_company_name` is an exact substring of any candidate name (or vice versa), add 0.10 to score (capped at 1.0)

### Country Match (Weight: 0.25)
- Exact match on `input_main_country_code` vs `main_country_code` = 1.0
- If no match but input country appears in `locations` field = 0.6
- Otherwise = 0.0
- If candidate has no `main_country_code`, skip and redistribute weight to name (becomes 0.55)

### City Match (Weight: 0.15)
- Fuzzy match `input_main_city` vs `main_city` using `rapidfuzz.fuzz.ratio`
- Score normalized to 0-1 range
- If either city is empty, skip and redistribute weight

### Address Match (Weight: 0.10)
- Postcode: exact match = 1.0, first 3 chars match = 0.5
- Street: fuzzy match if both populated
- Average of postcode and street scores
- If both fields empty on input side, skip and redistribute weight

### Business Signal (Weight: 0.10)
- `website_domain` contains tokens from `input_company_name`: +0.5
- Has any `website_url`: +0.25
- Has `revenue` data: +0.25
- Capped at 1.0

## Edge Cases

1. **Input names with description text** (e.g., "Vendor for pipe fittings and..."): Detect by checking if name length > 80 chars or contains keywords like "vendor for", "supplier of", "manufacturer of", "specializing in". If detected, extract the likely company name portion (first N words before the keyword).

2. **ALL CAPS input names**: Normalize to title case for display but use original for matching (rapidfuzz handles case insensitivity).

3. **Two candidates scoring within 0.05**: Flag as `needs_review = True`. Include both candidates in output.

4. **Same veridion_id for multiple inputs**: This is valid (parent company). Flag but do not reject.

5. **No candidates score > 0.20**: Mark as "unmatched" -- likely a data entry error or very obscure company.

## Output Format

`.tmp/auto_resolved.csv` and tier assignment files with columns:
- `input_row_key`
- `input_company_name`
- `matched_veridion_id`
- `matched_company_name`
- `confidence_score`
- `resolution_tier` (1, 2, or 3)
- `match_rationale` (brief text explaining why this match was chosen)
- `needs_review` (boolean)
- `name_score`, `country_score`, `city_score`, `address_score`, `signal_score` (component scores)

## Tools

- **Preprocessing**: `execution/load_and_preprocess.py`
- **Scoring**: `execution/score_candidates.py`
- **Merging**: `execution/merge_results.py`
