"""
Generate a PDF presentation of the Supplier Data Verification project walkthrough.

Output: Supplier_Verification_Walkthrough.pdf
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(BASE_DIR, "Supplier_Verification_Walkthrough.pdf")

# Colors
DARK = HexColor("#1a1a2e")
ACCENT = HexColor("#16213e")
BLUE = HexColor("#0f3460")
HIGHLIGHT = HexColor("#e94560")
LIGHT_BG = HexColor("#f5f5f5")
WHITE = HexColor("#ffffff")
GRAY = HexColor("#666666")
LIGHT_GRAY = HexColor("#e0e0e0")
TABLE_HEADER_BG = HexColor("#16213e")
TABLE_ALT_BG = HexColor("#f0f4f8")


def build_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="DocTitle",
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=28,
        textColor=DARK,
        spaceAfter=4 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="Subtitle",
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=GRAY,
        spaceAfter=12 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="SectionHead",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=20,
        textColor=BLUE,
        spaceBefore=10 * mm,
        spaceAfter=4 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="SubHead",
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=ACCENT,
        spaceBefore=6 * mm,
        spaceAfter=3 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="Body",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=DARK,
        spaceAfter=3 * mm,
        alignment=TA_JUSTIFY,
    ))
    styles.add(ParagraphStyle(
        name="BodyBold",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=DARK,
        spaceAfter=3 * mm,
        alignment=TA_JUSTIFY,
    ))
    styles.add(ParagraphStyle(
        name="BulletCustom",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=DARK,
        leftIndent=12 * mm,
        spaceAfter=1.5 * mm,
        bulletIndent=5 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="BulletBold",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=DARK,
        leftIndent=12 * mm,
        spaceAfter=1.5 * mm,
        bulletIndent=5 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="Example",
        fontName="Courier",
        fontSize=9,
        leading=12,
        textColor=HexColor("#333333"),
        leftIndent=10 * mm,
        spaceAfter=2 * mm,
        backColor=LIGHT_BG,
    ))
    styles.add(ParagraphStyle(
        name="Caption",
        fontName="Helvetica-Oblique",
        fontSize=9,
        leading=12,
        textColor=GRAY,
        spaceAfter=4 * mm,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="TableHeader",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=WHITE,
        alignment=TA_CENTER,
    ))
    styles.add(ParagraphStyle(
        name="TableCell",
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=DARK,
        alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="TableCellCenter",
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=DARK,
        alignment=TA_CENTER,
    ))
    return styles


def make_table(headers, rows, col_widths=None):
    """Build a styled table."""
    s = build_styles()
    data = [[Paragraph(h, s["TableHeader"]) for h in headers]]
    for row in rows:
        data.append([
            Paragraph(str(cell), s["TableCellCenter"] if isinstance(cell, (int, float)) else s["TableCell"])
            for cell in row
        ])

    available_width = A4[0] - 2 * 20 * mm
    if col_widths is None:
        n = len(headers)
        col_widths = [available_width / n] * n

    style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRAY),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("TOPPADDING", (0, 1), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ])
    # Alternate row colors
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.add("BACKGROUND", (0, i), (-1, i), TABLE_ALT_BG)

    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(style)
    return t


def build_document():
    s = build_styles()
    story = []
    W = A4[0] - 2 * 20 * mm  # available width

    # ── Title page ──
    story.append(Spacer(1, 30 * mm))
    story.append(Paragraph("Supplier Data Verification", s["DocTitle"]))
    story.append(Paragraph("Process Walkthrough &amp; Rationale", s["Subtitle"]))
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph(
        "A manufacturing company's Procurement department is undergoing a digitalization initiative. "
        "Their supplier database of ~760 companies needs cleanup and enrichment before migrating to a new system. "
        "Each supplier was run through Veridion's entity resolution engine, which returned up to 5 candidate matches. "
        "The objective: <b>pick the right match for each supplier, validate the enriched data, and deliver a clean dataset.</b>",
        s["Body"]
    ))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "The raw data: a single CSV with <b>3,133 rows</b> (each row is one candidate for one input company) "
        "and <b>76 columns</b> of enriched attributes \u2014 location, financials, industry codes, contact info, timestamps. "
        "After deduplication and preprocessing: <b>592 unique companies</b> with <b>2,951 candidate rows</b>.",
        s["Body"]
    ))

    # Key numbers box
    story.append(Spacer(1, 6 * mm))
    summary_data = [
        ["592", "2,951", "99.5%", "397", "75", "120", "11", "337"],
    ]
    summary_headers = ["Companies", "Candidates", "Match Rate", "Confirmed", "Special Cases",
                       "No Match", "Human Review", "QC Issues"]
    story.append(make_table(summary_headers, summary_data,
                            col_widths=[W/8]*8))

    story.append(PageBreak())

    # ── Section 1: Why not just take the top match? ──
    story.append(Paragraph("1. Why Not Just Pick the Top Match?", s["SectionHead"]))
    story.append(Paragraph(
        "The first instinct is: \"Veridion already returned candidates \u2014 why not just take #1 for each company?\" "
        "That would produce a result in minutes. But looking at the data, this falls apart quickly.",
        s["Body"]
    ))
    story.append(Paragraph(
        "The candidates are not reliably ranked. What we actually have is raw candidate data where the \"best\" match "
        "depends on context that the entity resolution engine doesn't fully capture:",
        s["Body"]
    ))
    story.append(Paragraph(
        "\u2022  <b>\"Fastbridge Malaysia Sdn Bhd\"</b> matched to <b>\"Mall of Malaysia\"</b> \u2014 "
        "the only shared element is the country name embedded in the company name",
        s["BulletCustom"]
    ))
    story.append(Paragraph(
        "\u2022  <b>\"CISCO INTERNATIONAL LIMITED\"</b> matched to <b>\"Cisco repair services\"</b> \u2014 "
        "a small repair shop, not the multinational tech company",
        s["BulletCustom"]
    ))
    story.append(Paragraph(
        "\u2022  <b>\"GEO ENTERTAINMENT TELEVISION (PVT.) LIMITED\"</b> matched to <b>\"HarPal Geo\"</b> \u2014 "
        "a TV network matched to an unrelated media company that happens to contain \"Geo\"",
        s["BulletCustom"]
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "These aren't rare edge cases. They're a pattern. The entity resolution engine relies on text similarity and "
        "location proximity, but it doesn't understand <i>what kind of entity</i> it's looking at. A human reading these "
        "would immediately reject them, but without a systematic approach, you'd need to manually eyeball all 592 companies "
        "\u2014 and you'd still miss some.",
        s["Body"]
    ))
    story.append(Paragraph(
        "This observation drove the core design decision: <b>we need a structured scoring and verification pipeline</b>, "
        "not a single-pass \"pick the top one\" approach.",
        s["BodyBold"]
    ))

    # ── Section 2: The Framework ──
    story.append(Paragraph("2. The Framework: Three Layers", s["SectionHead"]))
    story.append(Paragraph(
        "The solution separates concerns into three layers: <b>Directives</b> (what to do), "
        "<b>Orchestration</b> (decision-making), and <b>Execution</b> (deterministic scripts). The rationale is about error management.",
        s["Body"]
    ))
    story.append(Paragraph(
        "If you let a single process do everything end-to-end \u2014 read the data, make decisions, write the output \u2014 "
        "errors compound. Each step has some accuracy rate, and over a multi-step process those multiply. "
        "90% accuracy per step across 5 steps gives you <b>59% overall</b>. That's not acceptable for a client deliverable.",
        s["Body"]
    ))
    story.append(Paragraph(
        "The fix: <b>push everything that can be deterministic into code.</b> Fuzzy string matching, score calculation, "
        "threshold classification, QC checks \u2014 these produce the same result every time you run them. "
        "Human judgment is reserved for the decisions that actually require it: \"Is this match close enough?\" "
        "and \"What does this pattern mean?\"",
        s["Body"]
    ))
    story.append(Paragraph(
        "The directives act as SOPs. They define the scoring rubric, QC checks, and severity levels <i>before</i> any code runs. "
        "If someone else takes over the project, or if this needs to run again, the reasoning is documented \u2014 "
        "not buried in a chat log or someone's memory.",
        s["Body"]
    ))

    # Framework table
    story.append(Spacer(1, 3 * mm))
    story.append(make_table(
        ["Layer", "Role", "Example"],
        [
            ["Directive", "Defines the rules (SOPs)", "\"Name similarity gets 40% weight because...\""],
            ["Orchestration", "Makes judgment calls", "\"This match looks like a subsidiary, flag it\""],
            ["Execution", "Deterministic computation", "Fuzzy matching, scoring, QC checks"],
        ],
        col_widths=[W * 0.15, W * 0.30, W * 0.55]
    ))

    story.append(PageBreak())

    # ── Section 3: Scoring ──
    story.append(Paragraph("3. Scoring: The Rationale Behind the Weights", s["SectionHead"]))
    story.append(Paragraph(
        "The scoring engine uses 5 weighted components. Each weight reflects a deliberate tradeoff based on "
        "the characteristics of this specific dataset.",
        s["Body"]
    ))

    story.append(make_table(
        ["Component", "Weight", "Rationale"],
        [
            ["Name similarity", "40%", "Strongest signal. If names don't match, nothing else matters."],
            ["Country match", "25%", "A company in Denmark is not the same as one in the US, even with identical names."],
            ["City match", "15%", "Useful but less decisive. Companies have branches across cities."],
            ["Address match", "10%", "Often missing from input data. Useful when present, can't be relied on."],
            ["Business signals", "10%", "Domain matches, website exists, revenue data \u2014 secondary confirmation."],
        ],
        col_widths=[W * 0.20, W * 0.10, W * 0.70]
    ))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("<b>Why 40% on name and not higher?</b>", s["SubHead"]))
    story.append(Paragraph(
        "The dataset is Nordic/APAC-heavy (49.5% Scandinavian, 19.4% APAC). In these regions, many companies "
        "operate under parent-subsidiary structures where the name is close but not identical: "
        "\"Nordea Bank ABP, Filial i Norge\" \u2192 \"Nordea\". If name dominates too heavily, these legitimate matches "
        "get penalized for having extra legal terms. 40% keeps name as the primary signal without drowning out "
        "the location context that disambiguates subsidiaries from unrelated entities.",
        s["Body"]
    ))

    story.append(Paragraph("<b>Weight redistribution for missing data</b>", s["SubHead"]))
    story.append(Paragraph(
        "Many input rows have sparse data \u2014 no city, no address, sometimes no country. Rather than penalizing a match "
        "because the <i>input</i> was incomplete, the engine redistributes the weight of missing fields proportionally "
        "to the active fields. If the input has no address data, name weight effectively becomes ~44% instead of 40%. "
        "This prevents data sparsity from creating artificially low scores.",
        s["Body"]
    ))

    # ── Section 4: Three Tiers ──
    story.append(Paragraph("4. Three-Tier Resolution", s["SectionHead"]))
    story.append(Paragraph(
        "The tiered approach was driven by the score distribution after the initial scoring pass:",
        s["Body"]
    ))

    story.append(make_table(
        ["Tier", "Score Range", "Count", "% of Total", "Method"],
        [
            ["Tier 1 (auto)", "\u2265 0.85", "319", "53.9%", "Accept automatically \u2014 unambiguous matches"],
            ["Tier 2 (assisted)", "0.50 \u2013 0.85", "266", "44.9%", "Orchestrator applies heuristics + judgment"],
            ["Tier 3 (manual)", "< 0.50", "7", "1.2%", "Name-priority re-ranking, web verification"],
        ],
        col_widths=[W * 0.14, W * 0.14, W * 0.09, W * 0.11, W * 0.52]
    ))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "<b>Why not one pass?</b> Because 45% of companies fell into the \"gray zone\" (0.50\u20130.85) where the scoring engine "
        "couldn't decide. These needed additional heuristics: core token overlap, name containment checks, "
        "and deep fuzzy matching with aggressive normalization.",
        s["Body"]
    ))
    story.append(Paragraph(
        "<b>Tier 2 heuristics</b> include: extracting meaningful core words (after stripping legal suffixes and geographic terms), "
        "computing Jaccard overlap on core tokens, checking if one name contains the other after normalization, "
        "and applying deep fuzzy matching (token_sort_ratio on heavily normalized names). "
        "If two candidates score within 0.03 of each other and both score above 0.65, the case is flagged for review.",
        s["Body"]
    ))
    story.append(Paragraph(
        "<b>Tier 3</b> was expected to be 5\u20137% but ended up at only 1.2%. The Tier 2 heuristics were more effective "
        "than anticipated \u2014 the name-first re-ranking approach (prioritizing name similarity over composite score) "
        "resolved most ambiguous cases without needing external verification.",
        s["Body"]
    ))

    story.append(PageBreak())

    # ── Section 5: Reclassification ──
    story.append(Paragraph("5. Reclassification: Catching What Scoring Missed", s["SectionHead"]))
    story.append(Paragraph(
        "After merging all tiers into a single resolved dataset, a reclassification step was added. "
        "This was the most consequential decision in the project.",
        s["Body"]
    ))
    story.append(Paragraph(
        "The scoring engine had a known weakness: the <b>containment check</b>. If the normalized input name was "
        "a substring of the normalized candidate name (or vice versa), the deep name match function returned 1.0. "
        "This is often correct \u2014 \"DNB\" is contained in \"DNB Bank\" \u2014 but it also creates false positives:",
        s["Body"]
    ))
    story.append(Paragraph(
        '\u2022  "ericsson" is contained in "ericsson vast seniorforening" \u2014 a senior citizens\' association, not the telecom company',
        s["BulletCustom"]
    ))
    story.append(Paragraph(
        '\u2022  "cisco" is contained in "cisco repair services" \u2014 a small repair shop, not the tech giant',
        s["BulletCustom"]
    ))
    story.append(Paragraph(
        '\u2022  "crayon" is contained in "crayon cloud day 2018" \u2014 a conference event, not the IT company',
        s["BulletCustom"]
    ))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "The reclassification engine applies <b>10 rules</b> combining deep name score, country match, "
        "city match, and core word overlap to sort matches into three categories:",
        s["Body"]
    ))
    story.append(make_table(
        ["Category", "Count", "Criteria", "Meaning"],
        [
            ["Confirmed", "411", "Strong name + location evidence", "Ready to use"],
            ["No good match", "106", "Name doesn't match well enough", "Treat as unmatched"],
            ["Special case", "75", "Strong name, different country", "Likely subsidiary \u2014 needs human judgment"],
        ],
        col_widths=[W * 0.15, W * 0.08, W * 0.37, W * 0.40]
    ))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "The classification logic is hierarchical. A deep name score \u2265 0.90 with a country match is automatically confirmed. "
        "The same score without a country match becomes a special case. Moderate name matches (0.70\u20130.80) require "
        "both country and strong core word overlap to be confirmed. Below 0.70, the match is rejected regardless of location.",
        s["Body"]
    ))
    story.append(Paragraph(
        "This matters because it encodes a specific assumption: <b>name is the primary evidence, location is corroborating evidence.</b> "
        "A perfect name with wrong location is suspicious but possible (subsidiary). A mediocre name with perfect location "
        "is more likely a coincidence (many companies in the same city).",
        s["Body"]
    ))

    # ── Section 6: The 230 Review Problem ──
    story.append(Paragraph("6. The Needs-Review Problem: 230 Out of 592", s["SectionHead"]))
    story.append(Paragraph(
        "After reclassification, <b>230 companies (39%)</b> were flagged with needs_review = True. "
        "That's too many for a human reviewer \u2014 it defeats the purpose of automation.",
        s["Body"]
    ))
    story.append(Paragraph(
        "The flag triggered when the top-2 candidates scored within 0.05 of each other. Investigating further, "
        "the problem was structural: Veridion's candidates for the same company often share location "
        "(same country, same city), so composite scores cluster. The name score (40% weight) was the only "
        "differentiator, and it alone couldn't create large gaps.",
        s["Body"]
    ))
    story.append(Paragraph(
        "Rather than just tightening the threshold (which trades false positives for false negatives), "
        "a targeted verification layer was built that specifically identifies <b>suspicious confirmed matches</b> "
        "\u2014 cases where the match was confirmed but the token sort ratio between the actual names was below 0.85.",
        s["Body"]
    ))

    story.append(PageBreak())

    story.append(Paragraph(
        "This identified <b>54 suspicious cases</b>. Each was classified based on data analysis alone:",
        s["Body"]
    ))
    story.append(make_table(
        ["Outcome", "Count", "Logic"],
        [
            ["Kept confirmed", "29", "Legitimate parent/subsidiary (e.g., \"DNB Bank Karl Johan\" \u2192 \"DNB\")"],
            ["Reclassified to no match", "14", "Clearly wrong entity that passed via containment loophole"],
            ["Sent to human review", "11", "Genuinely ambiguous \u2014 data alone cannot decide"],
        ],
        col_widths=[W * 0.22, W * 0.08, W * 0.70]
    ))

    # ── Section 7: Human Review Sheet ──
    story.append(Paragraph("7. The Human Review Sheet: Designed for Decision-Making", s["SectionHead"]))
    story.append(Paragraph(
        "For the 11 genuinely ambiguous cases, a \"Needs Human Review\" sheet presents all viable candidates "
        "side-by-side with their scores. The design rationale: a human reviewer doesn't just need to see "
        "the current match \u2014 they need to see <b>what else was available</b>.",
        s["Body"]
    ))
    story.append(Paragraph("<b>Example: EGENCIA LLC</b>", s["SubHead"]))
    story.append(Paragraph(
        "Current match: \"Egencia New Zealand\" (composite: 0.872, name: 0.823, country: US\u2192US). "
        "But candidate #2 was simply \"Egencia\" (composite: 0.833, name: 1.0, country: partial match). "
        "The current match scored higher because it had a US country code match, but its name includes "
        "\"New Zealand\" \u2014 a different subsidiary. A human can immediately see candidate #2 is the better choice.",
        s["Body"]
    ))
    story.append(Paragraph("<b>Example: ORACLE DANMARK</b>", s["SubHead"]))
    story.append(Paragraph(
        "Current match: \"Oracle DBA DK\" (a personal site about Oracle database administration). "
        "But \"Oracle Danmark\" was available as candidate #2 with a perfect name score of 1.0. "
        "The composite scoring couldn't distinguish these because both had similar location signals.",
        s["Body"]
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "The sheet includes: input company, input country/city, each candidate's name, all sub-scores "
        "(composite, name, country, city), whether it's the current match, the reason it was flagged, "
        "and a blank column for the reviewer's decision. This turns a 30-minute investigation "
        "into a <b>2-minute visual comparison</b>.",
        s["Body"]
    ))

    # ── Section 8: QC ──
    story.append(Paragraph("8. Data Quality Checks: What They Found", s["SectionHead"]))
    story.append(Paragraph(
        "The QC layer runs 8 independent checks on the enriched data. Each check is a separate function, "
        "making it easy to add, modify, or disable individual checks without affecting others.",
        s["Body"]
    ))
    story.append(make_table(
        ["Check", "Issues Found", "Key Insight"],
        [
            ["Missing critical fields", "137", "Country code and description gaps, especially in APAC data"],
            ["Location mismatch", "75", "Overlaps with \"special case\" reclassifications (subsidiaries)"],
            ["Missing contact info", "66", "Phone/email coverage drops significantly for APAC companies"],
            ["Duplicate veridion IDs", "41", "20 unique IDs matched to multiple inputs (often legitimate)"],
            ["Stale data", "9", "Companies with data older than 2 years"],
            ["Social media as website", "7", "Facebook/LinkedIn pages instead of corporate websites"],
            ["Ancient year founded", "2", "Pre-1800 founding dates flagged for review"],
        ],
        col_widths=[W * 0.25, W * 0.12, W * 0.63]
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "Total: <b>337 issues across 226 companies</b> (38% issue rate). "
        "<b>366 companies were completely clean.</b> "
        "80 critical issues mostly relate to missing fields and duplicate IDs that require human resolution.",
        s["Body"]
    ))

    story.append(PageBreak())

    # ── Section 9: What Evolved ──
    story.append(Paragraph("9. How the Approach Evolved", s["SectionHead"]))
    story.append(Paragraph(
        "The approach was not designed top-down and executed linearly. It evolved as the data revealed its patterns. "
        "Each evolution was driven by looking at actual results and asking \"what's going wrong here?\" "
        "rather than trying to anticipate every edge case upfront.",
        s["Body"]
    ))

    steps = [
        ("Started with basic scoring",
         "Discovered that 45% of companies fall in the ambiguous zone (0.50\u20130.85). "
         "A single scoring pass isn't enough."),
        ("Added orchestrator heuristics for Tier 2",
         "Resolved most ambiguous cases, but revealed the containment problem \u2014 "
         "short names matching as substrings of unrelated longer names."),
        ("Added reclassification layer",
         "Caught false positives and introduced the confirmed / no_good_match / special_case taxonomy. "
         "This wasn't in the original plan."),
        ("Investigated the 230 review flags",
         "Realized the 0.05 score-gap threshold was too aggressive for this data's score distribution. "
         "Candidates from the same search share location, causing score clustering."),
        ("Built targeted verification layer",
         "Surgically identified 54 suspicious matches instead of applying blanket threshold changes. "
         "Classified each based on entity type, name pattern, and score characteristics."),
        ("Designed human review sheet",
         "Recognized that 11 cases genuinely need human judgment. Rather than forcing an automated decision, "
         "present all candidates with scores so a reviewer can decide in 2 minutes."),
    ]

    for i, (title, desc) in enumerate(steps, 1):
        story.append(Paragraph(f"<b>Step {i}: {title}</b>", s["BulletCustom"]))
        story.append(Paragraph(desc, s["BulletCustom"]))
        story.append(Spacer(1, 1 * mm))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "The key insight: the reclassification layer and verification step were not planned from the start. "
        "They emerged from observing that the containment check \u2014 a heuristic meant to catch legitimate "
        "parent-subsidiary matches \u2014 was also letting through clearly wrong entities. The fix was surgical: "
        "rather than changing the scoring rubric (which would affect all 592 companies), add a focused post-processing step "
        "that only examines the suspicious subset.",
        s["Body"]
    ))

    # ── Section 10: Final Deliverable ──
    story.append(Paragraph("10. Final Deliverable", s["SectionHead"]))
    story.append(Paragraph(
        "The Excel workbook has 6 sheets, ordered by priority of attention:",
        s["Body"]
    ))
    story.append(make_table(
        ["Sheet", "Rows", "Purpose"],
        [
            ["Confirmed Matches", "397", "Clean, ready to use. High-confidence verified matches."],
            ["Special Cases", "75", "Strong name match, different country. Likely subsidiaries."],
            ["No Good Match", "120", "No suitable candidate. Client needs to verify manually."],
            ["Needs Human Review", "65 (11 cos.)", "Ambiguous cases with all candidates and scores presented."],
            ["QC Issues", "337", "Data quality flags with severity classification."],
            ["Summary", "37", "Statistics, distributions, and recommendations."],
        ],
        col_widths=[W * 0.22, W * 0.12, W * 0.66]
    ))

    story.append(Spacer(1, 6 * mm))

    # Final numbers
    story.append(Paragraph("Key Results", s["SubHead"]))
    story.append(make_table(
        ["Metric", "Value"],
        [
            ["Input companies processed", "592"],
            ["Overall match rate", "99.5% (589 / 592)"],
            ["Auto-resolved (Tier 1)", "319 (53.9%)"],
            ["Orchestrator-resolved (Tier 2)", "266 (44.9%)"],
            ["Manual/web-verified (Tier 3)", "7 (1.2%)"],
            ["Final confirmed matches", "397 (67.1%)"],
            ["Special cases (subsidiaries)", "75 (12.7%)"],
            ["No good match", "120 (20.3%)"],
            ["Flagged for human review", "11 companies"],
            ["False positives caught (containment loophole)", "14"],
            ["QC issues identified", "337 across 226 companies"],
            ["External API cost", "$0"],
        ],
        col_widths=[W * 0.55, W * 0.45]
    ))

    return story


def main():
    doc = SimpleDocTemplate(
        OUTPUT_PATH,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="Supplier Data Verification \u2014 Process Walkthrough",
        author="Data Verification Pipeline",
    )

    story = build_document()
    doc.build(story)
    print(f"PDF generated: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
