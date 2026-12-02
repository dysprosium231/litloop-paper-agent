---
title: Search, Screening & Systematic Review
description: Quick search, active-learning deep search, Ctrl+L assistant, glossary expansion, watches, PRISMA export, and dual-reviewer blind review.
order: 3
lang: en
slugName: search-and-screening
---

## Quick Search vs. Deep Search

- **Quick Search**: returns ranked, deduplicated hits in seconds with a 7-day local result cache (automatically bypassed for date-sorted and watch queries).
- **Deep Search**: builds a multi-thousand-paper candidate pool from 4–8 English queries plus seed papers (or an entire Zotero collection), then presents batches of 30 scored papers. Your manual overrides act as few-shot feedback and continuously re-rank subsequent batches.

## Keyboard Screening & `Ctrl+L` Assistant

- `↑` / `↓`: move between papers
- `1`–`4`: set High / Medium / Low / Irrelevant (overrides the agent)
- `Space`: toggle download selection
- `Ctrl+Z`: multi-step undo for batch updates
- `Ctrl+L`: toggle the floating Agent chat drawer

Read-only tools execute automatically; actions that spend quota or modify external state (starting/resuming searches, batch screening edits, downloading, pushing to Zotero, adding glossary terms) appear as editable confirmation cards awaiting your click.

## Glossary, PRISMA & Dual Review

- **Glossary**: expand domain abbreviations and synonyms (e.g., `PDC = polymer-derived ceramic`), plus built-in US/UK spelling and chemical element tables.
- **PRISMA & Reproducibility**: export review flow counts, exclusion reasons, and full query/source reproducibility records in Markdown.
- **Dual-Reviewer Consistency**: export a blind-review JSON packet stripped of Reviewer 1's ratings, import Reviewer 2's decisions to compute **Cohen's κ**, and arbitrate disagreements.
- **Watches**: save a query to check automatically on launch and merge new papers straight back into the original screening session.
