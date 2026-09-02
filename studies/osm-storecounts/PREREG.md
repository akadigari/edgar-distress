# OSM brand-POI store-count velocity — pre-registered test

Registered 2026-09-01 BEFORE analysis. Thresholds fixed; all results reported.

## Hypothesis

For unit-growth stocks (fast-casual chains, gyms), new locations appear in
OpenStreetMap within days-to-weeks of opening (sometimes before), while the
market learns the unit count quarterly. OSM mapped-unit velocity vs the
company's guided/trailing openings rate leads the unit-growth print.

## Universe (fixed ex-ante)

Growth names: CAVA, BROS (Dutch Bros), WING (Wingstop), SG (Sweetgreen),
SHAK (Shake Shack), PLNT (Planet Fitness — ties to Sleeve B's vertical).
Mature deflator controls (NOT traded): McDonald's + Starbucks US POI counts,
used to deflate for OSM mapping-activity growth: a brand's raw count series
is divided by the same-quarter control-brand count index (base 2019Q1 = 1).
Resolve each brand's brand:wikidata QID before counting; US bounding box.

## Data

- OSM: Overpass attic queries `[date:"YYYY-MM-01T00:00:00Z"]` counting
  nwr[brand:wikidata=QID] in the US bbox, quarterly 2019-01 .. 2026-07
  (respect public-instance rate limits; alternate mirrors; cache all raw
  responses).
- Reported unit counts: quarterly company-reported totals (10-K/10-Q/press
  releases — public documents), collected per brand-quarter.
- Earnings dates: SEC 8-K Item 2.02 filings (proven pipeline).
- Prices: Nasdaq API closes; benchmark = equal-weight of the traded universe.

## Tests

1. **Validity (must pass before test 2 means anything):** per brand, Pearson
   correlation between deflated OSM QoQ adds and reported QoQ unit adds,
   using OSM data through quarter-end vs the report for that quarter.
   Validity bar: median per-brand correlation ≥ 0.5 with ≥ 6 usable quarters
   per brand.
2. **Return test (gates deployment):** signal per brand-quarter =
   deflated-OSM-implied annualized adds ÷ trailing-4-quarter reported adds.
   Long into the earnings print when ratio ≥ 1.15, avoid when ≤ 0.8; y =
   abnormal return vs EW universe close[-2td]→close[+5td] around the 8-K.
   Report mean y long-bucket minus avoid-bucket, t-stat, halves.

## Deployment gate (pre-committed)

Promote ONLY if validity passes AND the long-minus-avoid spread ≥ +1.5% mean
with |t| ≥ 2 AND positive in both chronological halves. Expected N is small
(~6 brands × ~15-25 quarters, minus data gaps); if usable return-test events
< 40, the verdict ceiling is "promising — extend data, do not deploy"
regardless of point estimates.

## Known limitations

- OSM edit lag varies by region/mapper density; deflator only partially
  corrects. Import events (bulk brand uploads) create step jumps — detect
  (single-quarter adds > 3x trailing max) and flag; a flagged quarter is
  excluded from BOTH tests (pre-registered exclusion rule).
- Attic queries measure "objects existing then that match today's tag
  schema"; brand-tag adoption itself grew over time — the deflator is also
  the mitigation here, imperfectly.
- Small N; this is closer to a feasibility study than a verdict.
