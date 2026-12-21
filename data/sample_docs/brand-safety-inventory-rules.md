# Brand Safety Inventory Rules

document_type: rule
section: brand-safety
date: 2026-04-02
domain: advertising

## Blocked Content Categories

Inventory tagged with IAB categories `IAB25` (non-standard content), `IAB26` (illegal content), or `IAB7-39` (smoking cessation ads on news) is blocked for all brand campaigns. Adult, weapons, and hate-speech pages fail closed: if the category cannot be verified, the impression is ineligible.

## Allowlist Requirement

Premium video packages require a publisher allowlist. An impression is eligible only when `site.domain` or `app.bundle` appears on the campaign allowlist. Unknown domains are excluded from premium packages and may still serve on remnant packages.

## News Adjacency

News inventory is eligible only when the page-level brand-safety score is at least 80. Scores below 80 drop the impression from news-sensitive campaigns. Scores are recomputed every 15 minutes from the verification partner feed.

## Creative Review

Creatives must pass automated malware scanning and a manual review queue before they can bid on brand-safe inventory. Rejected creatives stay blocked until a new creative id is submitted.
