# Floor Price Rules

document_type: rule
section: pricing
date: 2026-03-28
domain: advertising

## Default Floors

The default banner floor is 0.40 USD CPM. The default instream video floor is 8.00 USD CPM. The default connected-TV floor is 18.00 USD CPM. Floors are expressed in `imp.bidfloor` and always use `bidfloorcur=USD`.

## Deal Floors

Private marketplace deals may set a deal-specific floor that overrides the default inventory floor. A deal floor cannot be lower than 50 percent of the default floor for that format. Requests that publish a deal floor below that bound are rejected with rule code `DEAL_FLOOR_TOO_LOW`.

## Dynamic Floors

Dynamic floors may raise the published floor by up to 25 percent when predicted demand is high. Dynamic floors never lower a floor below the default. The applied floor is logged on the bid response extension `ext.applied_floor`.

## Soft Floors

Soft floors are not used. Bids below the published floor are ineligible. There is no second-look auction for below-floor bids.
