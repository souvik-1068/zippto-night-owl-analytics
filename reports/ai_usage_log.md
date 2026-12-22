# AI Usage and Validation Log

## Project: Zippto Night Owl

### Entry 01 — Data Quality Audit

**AI tool:** ChatGPT

**Purpose:** Assist with dataset inspection, duplicate detection, timezone handling, refund reconciliation and Python audit code.

**Human validation:**
- Run audit code against the original dataset.
- Compare raw and cleaned transaction counts.
- Inspect examples of duplicate transactions.
- Verify refund identifiers against original delivered orders.
- Check findings against the official dataset documentation.

**Potential risks identified:**
- Exact duplicate removal may miss transactions recorded by different source systems.
- Incorrect timezone conversion may misclassify night orders.
- Direct refund joins may fail because refund identifiers contain a suffix.
- Removing all missing values may delete valid transactions.

**Status:** Pending local execution and verification.

## AI Errors and Corrections

Record actual AI errors discovered during implementation, their impact, and the correction applied.
