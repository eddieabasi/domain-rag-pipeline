# OpenRTB Inventory Protocol

document_type: protocol
section: overview
date: 2026-03-12
domain: advertising

## Bid Request Identity

The supply path must send an OpenRTB 2.6 bid request. Every request includes a unique `id`, at least one `imp` object, and either `site` or `app`. The publisher identifier lives in `site.publisher.id` or `app.publisher.id`. Requests missing `imp.id` are rejected before auction.

## Impression Inventory Fields

Each `imp` must declare `bidfloor` in USD CPM and `bidfloorcur` of `USD`. Banner inventory sets `imp.banner.w` and `imp.banner.h`. Video inventory sets `imp.video.mimes`, `imp.video.minduration`, and `imp.video.maxduration`. Native inventory uses `imp.native.request` with the Native 1.2 payload.

## Auction Type

`at=1` is first-price. `at=2` is second-price. The default auction type for this exchange is first-price (`at=1`). Private marketplace deals set `imp.pmp.private_auction=1` when open auction bids are not allowed.

## Device and Geo

`device.ua`, `device.ip`, and `device.geo.country` are required for brand-safety and regulatory routing. Country codes use ISO-3166-1 alpha-3, for example `USA` and `NGA`.
