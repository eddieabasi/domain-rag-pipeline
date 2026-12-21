# Frequency Capping Rules

document_type: rule
section: frequency
date: 2026-02-18
domain: advertising

## Default Caps

The default user frequency cap is 3 impressions per campaign per 24 hours. A second cap limits the same creative to 2 impressions per user per 24 hours. Caps are counted on a rolling window, not a calendar day.

## Household Caps

When a household graph is available, the campaign cap tightens to 5 impressions per household per 24 hours. Household caps apply only to connected-TV inventory. Mobile and desktop continue to use the user-level cap.

## Exemption

Guaranteed sponsorship takeovers may set `freq_cap=0` to disable capping for the takeover flight. Performance campaigns cannot disable frequency caps. A request that asks to disable caps on a performance campaign is rejected with rule code `FREQ_CAP_REQUIRED`.

## Storage

Cap counters are stored per user identifier for 7 days after the last impression. After 7 days of inactivity the counter is deleted. Cross-device identity graphs may merge counters, and the stricter remaining cap wins.
