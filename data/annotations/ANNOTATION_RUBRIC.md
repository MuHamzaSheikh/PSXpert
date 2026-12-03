# PSXpert Human Financial Sentiment Annotation Rubric (Issue #9)

## Purpose
This rubric defines independent human ground-truth labeling for **1,500–3,000** PSX financial news and corporate announcement items. Labels are assigned strictly from the **target company's perspective** (`target_symbol`), **never** from FinBERT pre-predictions.

---

## Label Definitions

### 1. `POSITIVE` (Shortcut: `1`)
The news/announcement is materially favorable to the **target company's** earnings, cash flows, balance sheet, growth outlook, or share valuation:
- Earnings beat, YoY profit/EPS/margin expansion, cash dividend, bonus share issue, or share buyback.
- Major oil/gas discovery, export contract win, capacity expansion, or debt reduction/reprofiling.
- Macro shift that directly benefits the target's sector (e.g., SBP rate cut for leveraged Cement/Auto/Textile firms; PKR depreciation for IT/Textile exporters; crude price rise for E&P firms like OGDC/PPL/MARI).

### 2. `NEGATIVE` (Shortcut: `2`)
The news/announcement is materially unfavorable to the **target company**:
- Profit decline, net loss, margin compression, dividend omission, plant shutdown, or regulatory penalty/tax hike.
- Credit rating downgrade, circular-debt liquidity squeeze, or rising input costs (coal/gas/RLNG tariff hikes).
- Macro shift that hurts the target's sector (e.g., SBP rate hike for high-leverage cyclicals; PKR devaluation for import-dependent auto assemblers or pharma).

### 3. `NEUTRAL` (Shortcut: `3`)
Factual, procedural, routine, or genuinely balanced/mixed reporting with no clear directional implication for the target:
- Routine board meeting notices, AGM/EGM scheduling, book closure notices without payout surprise, or director share-transfer disclosures.
- Mixed headlines where positive and negative forces roughly offset for the target entity.

### 4. `IRRELEVANT` (Shortcut: `4`)
Non-financial article, false-positive ticker match (e.g., ordinary English word mistaken for a ticker), or garbled/unreadable text. Excluded from model training.

---

## Multi-Company Asymmetric Rule (Target-Specific ABSA)
Always label **relative to `target_symbol` only**:
> Example: *"Crude oil surges 8% globally, boosting OGDC revenue outlook while squeezing Lucky Cement energy margins."*
> - Row with `target_symbol = OGDC` → **`POSITIVE`**
> - Row with `target_symbol = LUCK` → **`NEGATIVE`**

---

## Quality Control (Inter-Annotator Agreement)
- Two annotators independently label the shared **200-sample overlap batch** (`overlap_200_for_iaa.csv`) without seeing each other's labels.
- Run `python scripts/evaluate_inter_annotator.py --file-a <annotator1.csv> --file-b <annotator2.csv>`.
- Target threshold: **Cohen's κ ≥ 0.75** before finalizing the full training split. Resolve disagreements via adjudication.
