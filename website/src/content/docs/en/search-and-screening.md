---
title: Search, screening, and systematic review
description: Quick search, active-learning deep search, Ctrl+L drawer, glossary expansion, watches, PRISMA export, and dual-reviewer blind review.
order: 3
lang: en
slugName: search-and-screening
---

## Quick search vs. deep search

- **Quick search**: returns ranked, deduplicated hits in seconds with a 7-day local result cache (automatically bypassed for date-sorted and watch queries). LitLoop wraps slash-compound terms such as `SiC/Al` and `Ti/Al` in quotes so search APIs do not split them.
- **Deep search**: builds a multi-thousand-paper candidate pool from 4–8 English queries plus seed papers (or an entire Zotero collection), then presents batches of 30 scored papers. Relevance ratings (including `litloop_deep_search`) accept English aliases (`high`, `medium`, `low`, `irrelevant`) as well as Chinese labels, and your overrides act as few-shot feedback to re-rank subsequent batches.

## Keyboard screening and the `Ctrl+L` drawer

- `↑` / `↓`: move between papers
- `1`–`4`: set High, Medium, Low, or Irrelevant (overrides the agent)
- `Space`: toggle download selection
- `Ctrl+Z`: multi-step undo for batch updates
- `Ctrl+L`: toggle the floating agent chat drawer

Read-only tools run automatically. Actions that spend quota or change state (starting or resuming searches, batch screening edits, downloading, pushing to Zotero, and adding glossary terms) appear as editable confirmation cards awaiting your approval.

## Glossary, PRISMA, and dual review

- **Glossary**: expand domain abbreviations and synonyms (for example, `PDC = polymer-derived ceramic`), plus built-in US/UK spelling and chemical element tables.
- **PRISMA and reproducibility**: export review flow counts, exclusion reasons, and full query/source reproducibility records in Markdown.
- **Dual-reviewer consistency**: export a blind-review JSON packet without Reviewer 1's ratings, import Reviewer 2's decisions to compute **Cohen's κ**, and resolve disagreements.
- **Watches**: save a query to check automatically on launch and merge new papers straight back into the original screening session.

## Synthesis and citation checking

After screening and downloading PDFs, continue into evidence synthesis and manuscript verification:

- **Synthesis**: extract structured comparison tables across included PDFs, Supporting Information (SI), and figure or table captions, with cell-level links back to source pages and excerpts.
- **Citation checking**: load a Markdown or Word (`.docx`) manuscript to verify in-text citations against the reference list and check metadata accuracy, flagging missing entries, mismatches, and retraction risks.
