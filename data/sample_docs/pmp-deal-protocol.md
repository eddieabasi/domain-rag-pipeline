# Private Marketplace Deal Protocol

document_type: protocol
section: deals
date: 2026-01-30
domain: advertising

## Deal Identifiers

A private marketplace deal is identified by `imp.pmp.deals[].id`. Deal ids are opaque strings issued by the exchange, for example `pmp-ctv-sports-2026`. Buyers must echo the same deal id in `seatbid.bid.dealid`. A bid that wins a private auction without a matching deal id is discarded.

## Deal Types

`at=3` inside a deal object means a fixed-price deal. The buyer pays `bidfloor` exactly. Preferred deals allow the publisher to offer inventory to a buyer before the open auction at an agreed floor. Programmatic guaranteed deals reserve volume and require a delivery schedule in the deal metadata.

## Private Auction Flag

When `imp.pmp.private_auction=1`, only bids that match a listed deal id may win. Open-auction bids are ignored. When the flag is `0`, deal bids compete with the open auction and the highest eligible bid wins under first-price rules.

## Seat Allowlist

Each deal lists allowed buyer seats in `imp.pmp.deals[].wseat`. A bid from a seat outside that list is invalid even if the deal id matches.
