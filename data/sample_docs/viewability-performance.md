# Viewability and Performance Documentation

document_type: performance
section: viewability
date: 2026-06-21
domain: advertising

## MRC Viewability Thresholds

Display ads are viewable when at least 50 percent of pixels are in view for 1 continuous second. Video ads are viewable when at least 50 percent of pixels are in view for 2 continuous seconds. These MRC thresholds are the billing standard for viewable CPM deals.

## Latency SLO

The bid path service-level objective is p99 response time under 120 milliseconds from bid request receipt to bid response. Timeouts above 120 milliseconds are recorded as no-bid. The retrieval knowledge layer used by decisioning agents should return context in under 80 milliseconds at p95 for a warm in-memory index.

## Measurement Partners

Viewability is measured by an accredited partner using the IAB Open Measurement SDK. Discrepancies above 10 percent between exchange-counted impressions and partner-counted impressions trigger a reconciliation review before invoices are issued.

## Performance Floors

Display campaigns with measured viewability below 40 percent for 7 consecutive days are paused from premium packages. Video campaigns pause from premium packages when viewability stays below 50 percent for 7 consecutive days.
