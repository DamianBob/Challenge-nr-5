---
description: Quality-check enriched supplier data for inconsistencies and anomalies
triggers: ["data quality", "QC check", "validate data", "check inconsistencies"]
inputs: Resolved matches CSV with enriched Veridion attributes
outputs: QC report CSV with flagged issues, summary statistics JSON
---

# Data Quality Check Directive

## Goal

After entity resolution, validate enriched data attributes for inconsistencies, implausible values, and missing data. Produce a structured QC report with severity-classified issues.

## QC Checks

### 1. Location Mismatch
- **Check**: Matched company's `main_country_code` differs from `input_main_country_code`
- **Severity**:
  - Critical: Different continent (e.g., input=DK, match=US)
  - High: Different region but same continent (e.g., input=DK, match=PL)
  - Medium: Neighboring country (e.g., input=DK, match=SE)
  - Low: City mismatch within same country
- **Note**: Some mismatches are legitimate (multinational companies with HQ in a different country than the input address)

### 2. Revenue/Employee Plausibility
- **Check**: Cross-validate revenue and employee_count
- **Flag if**:
  - Revenue > $10B with < 100 employees (Critical)
  - Revenue < $1K with > 100 employees (High)
  - Employee count > 500K (Critical -- likely data error)
  - Revenue = 0 or negative (Medium)
  - Employee count = 1 with revenue > $50M (High)
- **Context**: Consider `revenue_type` and `employee_count_type` (extracted vs modelled)

### 3. Duplicate Veridion IDs
- **Check**: Same `veridion_id` selected as best match for 2+ different input companies
- **Severity**: Critical (requires human resolution)
- **Note**: Can be legitimate (e.g., two input entries are actually the same company spelled differently)

### 4. Missing Critical Fields
- **Check**: Key fields empty in matched candidate
- **Fields and severity**:
  - `company_name` missing: Critical
  - `main_country_code` missing: High
  - `website_url` missing: Medium
  - `generated_description` missing: Medium
  - `primary_phone` and `primary_email` both missing: Low
  - `naics_2022_primary_code` missing: Low

### 5. Industry Code Consistency
- **Check**: Cross-validate industry classification codes
- **Flag if**:
  - `naics_2022_primary_label` contradicts `main_business_category` (High)
  - `sic_labels` contradicts `naics_2022_primary_label` (Medium)
  - NAICS says "Telecommunications" but SIC says "Food Manufacturing" (Critical)
- **Approach**: Compare at sector level, not granular code level

### 6. Year Founded Plausibility
- **Check**: `year_founded` value
- **Flag if**:
  - Year > 2026 (Critical -- future date)
  - Year < 1800 (High -- very old, verify)
  - Year is null but company has revenue > $1M (Low -- just missing data)

### 7. Website/Domain Consistency
- **Check**: `website_url` and `website_domain` alignment
- **Flag if**:
  - `website_domain` does not match domain extracted from `website_url` (High)
  - `website_domain` is a social media site (facebook.com, linkedin.com, etc.) (Medium)
  - TLD does not match country (e.g., `.de` domain for a company in Singapore) (Low -- multinationals)

### 8. Stale Data
- **Check**: `last_updated_at` timestamp
- **Flag if**:
  - More than 2 years old (Medium)
  - More than 5 years old (High)
  - Missing entirely (Low)

## Severity Levels

| Level | Definition | Action |
|-------|-----------|--------|
| Critical | Blocks delivery quality | Must review before delivering |
| High | Significant concern | Should review before delivering |
| Medium | Notable inconsistency | Note in report, review if time permits |
| Low | Informational | Include in report for completeness |

## Output Format

### `.tmp/qc_report.csv`
Columns:
- `input_row_key`
- `veridion_id`
- `company_name`
- `check_name` (e.g., "location_mismatch", "revenue_employee_plausibility")
- `severity` (Critical, High, Medium, Low)
- `details` (human-readable description of the issue)
- `field_name` (which field triggered the check)
- `field_value` (the problematic value)

### `.tmp/qc_summary.json`
```json
{
  "total_issues": 123,
  "by_severity": {"Critical": 5, "High": 20, "Medium": 50, "Low": 48},
  "by_check": {"location_mismatch": 30, "missing_fields": 25, ...},
  "companies_with_issues": 80,
  "companies_clean": 680
}
```

## Tools

- **QC Engine**: `execution/run_qc_checks.py`
