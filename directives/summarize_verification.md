---
description: Generate summary document of data verification process and findings
triggers: ["summarize", "create report", "document findings", "verification summary"]
inputs: Resolved matches CSV, QC report CSV, processing statistics
outputs: Summary markdown document, Excel deliverable
---

# Summarize Verification Directive

## Goal

Produce a professional summary of the entire verification process, suitable for presenting to the client. Focus on thinking process, decisions made, and data quality observations.

## Summary Sections

### 1. Executive Overview
- Total input companies processed
- Overall match rate (matched vs unmatched)
- Confidence distribution (high/medium/low)
- Key finding headline (e.g., "92% of suppliers resolved with high confidence")

### 2. Resolution Statistics
- Tier 1 (auto-resolved): count and percentage
- Tier 2 (orchestrator-assisted): count and percentage
- Tier 3 (web-verified): count and percentage
- Unmatched: count and percentage, with reasons

### 3. Data Quality Findings
- Total QC issues found, by severity
- Most common issue types
- Companies with critical issues (list names)
- Overall data completeness percentage per field

### 4. Notable Observations
- Companies with name fragments instead of real names
- Duplicate veridion_id conflicts and resolution
- Country/region patterns (Nordic/APAC concentration)
- Industry distribution of resolved suppliers

### 5. Recommendations
- Companies requiring manual review (with reasons)
- Data quality improvements to request from Veridion
- Suggested cleanup actions for the client's source data

## Excel Deliverable Structure

### Sheet 1: "Resolved Matches"
Key columns (select ~20 from full dataset):
- input_row_key, input_company_name, input_main_country
- matched_company_name, confidence_score, resolution_tier
- main_country, main_city, website_url
- revenue, employee_count, main_industry, main_sector
- year_founded, primary_phone, primary_email
- match_rationale, needs_review

### Sheet 2: "QC Issues"
All columns from qc_report.csv, sorted by severity then company.

### Sheet 3: "Summary"
Statistics tables and key metrics from the summary document.

## Tools

- **Summary Generator**: `execution/generate_summary.py`
- **Excel Export**: `execution/export_deliverables.py`
