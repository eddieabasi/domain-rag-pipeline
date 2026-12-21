# Consent and Regulatory Notes

document_type: regulatory
section: consent
date: 2026-05-09
domain: advertising

## GDPR and TCF

Traffic from the EEA, UK, or Switzerland requires a valid IAB TCF v2.2 consent string in `regs.ext.gdpr=1` requests. Purpose 1 (storage and access) and Purpose 3 or 4 (personalized or basic ads) must be granted before personalized bidding. Missing or malformed consent strings force a non-personalized auction. The system does not drop the request; it strips user identifiers and sets `regs.ext.gdpr` handling to limited ads.

## CCPA and US State Privacy

For California traffic, `regs.ext.us_privacy` must be a 4-character USP string. A value of `1YYN` means the user opted out of sale. Opt-out traffic cannot use cross-site identifiers. Similar sale-opt-out handling applies to Virginia, Colorado, Connecticut, and Utah when the corresponding GPP section is present.

## Child-Directed Inventory

Inventory marked `coppa=1` or `regs.ext.coppa=1` cannot receive personalized ads, cannot store advertising identifiers, and cannot join household graphs. COPPA traffic is limited to contextual targeting.

## Retention

Consent records used for auction decisions are retained for 13 months. Raw IP addresses used only for geo lookup are truncated within 24 hours.
