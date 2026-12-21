# Sample Inventory Specifications

document_type: inventory
section: specs
date: 2026-07-01
domain: advertising

## Display Placements

Homepage leaderboard inventory uses a 728x90 banner, a 0.55 USD CPM floor, and brand-safety score minimum 80. Article mid-page inventory uses a 300x250 banner, a 0.40 USD CPM floor, and allows remnant demand when premium demand is absent.

## Video Placements

Instream pre-roll inventory requires video mimes `video/mp4`, duration between 6 and 30 seconds, and an 8.00 USD CPM floor. Outstream inventory may use 6 to 15 second creatives and a 4.50 USD CPM floor. Skippable video must expose `skip=1` and `skipafter=5`.

## Connected TV

CTV inventory requires `device.devicetype=3` or `7`, a household frequency cap, and an 18.00 USD CPM floor. CTV pods may contain up to 4 ads and 120 seconds of total ad time. Competitive separation blocks two ads from the same advertiser category in one pod.

## Native

Native placements use Native 1.2 with required assets title, image, and sponsored-by text. The title asset maximum length is 90 characters. Native inventory is ineligible for COPPA traffic.
