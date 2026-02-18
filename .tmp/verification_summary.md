# Supplier Data Verification Summary

## Executive Overview

- **Total input companies processed**: 592
- **Total candidate rows evaluated**: 2951
- **Companies successfully matched**: 589 (99.5%)
- **Unmatched companies**: 3
- **Companies flagged for review**: 230

## Resolution Statistics

| Tier | Description | Count | Percentage |
|------|-------------|-------|------------|
| Tier 1 | Auto-resolved (high confidence) | 319 | 53.9% |
| Tier 2 | Orchestrator-assisted | 266 | 44.9% |
| Tier 3 | Web-verified / manual | 7 | 1.2% |
| **Total** | | **592** | **100%** |

### Confidence Distribution

- High confidence (>= 0.85): 319
- Medium confidence (0.50 - 0.85): 249
- Low confidence (< 0.50): 24

## Data Quality Findings

### Summary

- **Total QC issues**: 337
- **Companies with issues**: 226
- **Clean companies**: 366

### Issues by Severity

| Severity | Count |
|----------|-------|
| Critical | 80 |
| High | 37 |
| Medium | 154 |
| Low | 66 |

### Issues by Check Type

| Check | Count |
|-------|-------|
| missing_critical_field | 137 |
| location_mismatch | 75 |
| missing_contact_info | 66 |
| duplicate_veridion_id | 41 |
| stale_data | 9 |
| website_is_social_media | 7 |
| year_founded_ancient | 2 |

## Data Observations

### Geographic Distribution (Top 10)

| Country | Count |
|---------|-------|
| DK | 160 |
| NO | 91 |
| SG | 48 |
| MY | 43 |
| SE | 42 |
| GB | 28 |
| PK | 26 |
| TH | 24 |
| US | 23 |
| IE | 16 |

### Industry Distribution (Top 10)

| Sector | Count |
|--------|-------|
| IT&C Services | 211 |
| Finance & Insurance | 42 |
| Advertising & Marketing | 40 |
| Other Professional Services | 40 |
| Electronics & Appliances | 39 |
| Transport & Warehousing | 17 |
| Construction | 14 |
| Other Consumer Services | 13 |
| Architecture & Engineering Services | 10 |
| Education | 9 |

### Field Completeness (Candidate Data)

| Field | Coverage |
|-------|----------|
| company_name | 100.0% |
| main_country_code | 95.1% |
| main_city | 88.8% |
| website_url | 77.3% |
| website_domain | 77.3% |
| revenue | 53.1% |
| employee_count | 56.3% |
| generated_description | 95.1% |
| primary_phone | 74.9% |
| primary_email | 60.5% |
| naics_2022_primary_code | 85.0% |
| linkedin_url | 45.3% |
| year_founded | 42.1% |

## Special Cases

- **Description fragments in input names**: 0 companies had description text instead of clean company names
- **Duplicate veridion_id conflicts**: 20 IDs were matched to multiple input companies
- **Close-score matches (needs review)**: 230 companies had top-2 candidates within 0.05 score

## Recommendations

1. **Manual review required** for companies flagged with `needs_review = True` -- these have ambiguous matches
2. **Critical QC issues** (80 total) should be investigated before client delivery
3. **Duplicate veridion_id conflicts** (20) need human decision on which input company should own each match
4. **Input data quality**: 0 entries had description fragments instead of company names -- recommend client cleanup of source data
5. **Stale data**: Companies with `last_updated_at` older than 2 years may have outdated information
