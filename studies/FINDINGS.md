# Unexploited alt-data sources — discovery sweep findings

Date: 2026-09-01. Method: 5 parallel research agents swept government/regulatory,
developer-platform, physical-infrastructure, consumer-culture, and micro-filings
data domains; every idea required a LIVE access test, a legal check, a causal
story, and a novelty check against GitHub/fund prior art. 36 raw ideas were
harsh-graded down to 5. Not advice; research for the paper-trading experiment.

## #1 — openFDA drug-shortage status differ

Diff the full FDA drug-shortage JSON (1,173 records) daily and trade the mechanical supply/legal-status changes that flips create for compounders, generics, and branded makers.

**Why it wins:** Strongest causal story in the entire sweep: a shortage entry/exit mechanically changes who may legally sell a drug — the hunter cites the documented HIMS 10-15% one-day drop when the GLP-1 shortages were declared resolved. Verified live 2026-08-31 (meta.last_updated same-day, 1,173 records, keyless, CC0-style license), so legality and access are the cleanest possible. The endpoint only launched ~2024 and no public bot diffs the full record set — coverage of second-tier molecules nobody watches is genuinely unexploited, with hours-to-days lead over press on watched drugs and weeks on unwatched ones. One deterministic GET per day is a perfect fit for a once-daily sandbox bot.

**Test design (mini pre-registration):** Endpoint: GET https://api.fda.gov/drug/shortages.json?search=status:%22Current%22&limit=100&skip=N (page through; also pull the full-snapshot download link) at a fixed time daily. Store yesterday's snapshot keyed by (generic_name, manufacturer); emit events on: new record with status=Current, status flip Current->Resolved, and availability/update_type changes. Pre-build a static map of ~50 revenue-material molecules -> ticker exposure (GLP-1s -> HIMS/LFMD short on resolution, LLY/NVO long; sterile injectables -> TEVA/AMPH/PFE pricing-power long on addition); trade ONLY mapped molecules, next-open entry, 5- and 20-day horizons, hedged vs XLV. Pre-register thresholds before go-live; validate retroactively via event study on the 2024 tirzepatide/semaglutide resolutions and ASHP shortage-archive dates, then paper-trade two quarters and grade hit rate and mean abnormal return.

**Risks:** Point-in-time backfill is only partial (forward snapshots + ASHP supplement), so most validation is live rather than historical; the majority of flips are immaterial to any listed ticker — edge is concentrated in the molecule->ticker materiality map, which is the real work; high-profile drugs may be front-run by trade press; FDA could restructure the endpoint.

## #2 — npm SDK download velocity as consumption-revenue nowcast

Track daily download counts of monetized client SDKs (dd-trace, mongodb, twilio, @elastic/elasticsearch, wrangler, snowflake-sdk) as a one-quarter lead on usage-based revenue for DDOG/MDB/TWLO/ESTC/NET/SNOW.

**Why it wins:** Two hunters independently verified it live (scoped packages work, e.g. @anthropic-ai/sdk at 3-5M downloads/day) and both found zero prior trading art — GitHub search for the concept returned no repos, and alt-data vendors sell card panels, not registry stats. It has the best backfill of the entire sweep: full daily history to January 2015 in one keyless GET per 18-month window, meaning the whole strategy can be backtested against ~40 past earnings prints BEFORE risking a single paper dollar — no other top idea allows that. The causal chain (SDK adoption precedes billed consumption by about a quarter) is a genuine demand lead, not sentiment.

**Test design (mini pre-registration):** Endpoint: GET https://api.npmjs.org/downloads/range/{YYYY-MM-DD}:{YYYY-MM-DD}/{package} for a fixed panel of ~20 packages mapped to 8-10 tickers (DDOG, MDB, TWLO, ESTC, NET, SNOW, CFLT, FSLY); pypistats.org overall endpoint as slow secondary confirmation for the Python side. Signal: 28-day trailing download sum -> YoY growth -> quarter-over-quarter CHANGE in growth (acceleration). Backtest first: for each ticker, regress pre-quarter acceleration on revenue surprise and 1-day/5-day post-earnings return, 2018-2026. Pre-register: go live only if the backtest information coefficient clears a threshold; then long top-tercile accelerators / avoid-or-short decelerators into each earnings window in the paper portfolio.

**Risks:** Download counts are polluted by CI runners, mirrors, and version-bump spikes — needs smoothing and known-artifact filtering; adoption can decouple from revenue (free tiers, bundling changes); universe is only ~10 tickers so breadth is low and one bad mapping dominates; npm has had stats-pipeline outages that create fake cliffs.

## #3 — EDGAR distress-filing differ (NT late-filers + 8-K Item 4.02/1.03)

Nightly pull of NT 10-K/10-Q notices and 8-Ks carrying Item 4.02 (non-reliance) or 1.03 (bankruptcy) from the SEC full-text search API; short/avoid small-cap filers into the documented multi-week negative drift.

**Why it wins:** Merges two verified hunter ideas (both 7.5) into one pipeline: same endpoint, same daily GET, and item codes come back as a structured array so there is zero NLP. It is the only top-5 idea with a peer-reviewed effect size attached — Bartov & Konchitchki 2017 measured -2.93% around NT 10-Qs with months of continued drift and argued the market still underreacts — and the hunter verified live hits (100 NT 10-Qs in Aug 2026 alone, 8-K items array confirmed). Backfill is best-in-class: daily master index to 1994, FTS to 2001, so the event study replicates deterministically. Institutions cannot scale into microcap shorts, which is exactly why the drift persists for a small bot.

**Test design (mini pre-registration):** Endpoints: GET https://efts.sec.gov/LATEST/search-index?forms=NT+10-Q (and NT 10-K) and forms=8-K filtered on items containing 4.02 or 1.03, each evening after 6pm ET, declared User-Agent with contact email; CIK->ticker via SEC company_tickers.json; cap filter <$2B. Rule: next-open short/put/avoid entry, 60-trading-day horizon, hedged vs sector ETF; 'operational excuse' NT filings weighted heaviest. Evaluation: first replicate the academic event study on 2010-2025 daily-index backfill and pre-register entry thresholds and expected abnormal return from it; then run live paper for two quarters. In the $10k sim, express shorts as puts where listed or as an avoid/score list, and report capture vs the backtested drift.

**Risks:** The most academically known of the five — residual edge depends on microcap underreaction persisting; real-world borrow and liquidity on sub-$300M shorts means paper results will overstate live capture; events are episodic (some weeks print nothing tradeable); FTS item filtering quirks (post-2024 form renames like SCHEDULE 13D) need one-time care.

## #4 — OSM brand-POI store-count velocity via Overpass attic queries

Count OpenStreetMap POIs per restaurant/retail brand daily and use mapped-unit-add velocity vs guided openings as a lead on the quarterly unit-growth number that drives CAVA/BROS/WING/SG/SHAK.

**Why it wins:** The most genuinely unexploited idea that survived verification: the hunter found OSM used for site selection and foot-traffic validation but ZERO hits for edit/count velocity as a trading signal, while funds pay Placer for the same information. Verified live including the killer feature — attic [date:...] queries returned CAVA at 141 nodes on 2025-01-01 vs 216 today, meaning the entire history back to ~2012 is reconstructible for free, so a full backtest against reported unit counts exists before any live risk. Causality is direct: unit growth IS the valuation driver for growth fast-casual, and mapped stores appear days-to-weeks after (sometimes before) opening versus a quarterly disclosure cadence. ODbL is explicitly clean for derived analysis.

**Test design (mini pre-registration):** Endpoint: GET https://overpass-api.de/api/interpreter?data=[out:json][date:"..."];nwr["brand:wikidata"="Q..."](24,-125,50,-66);out count; — one query per brand per day (use brand:wikidata to dedupe name variants, count nodes+ways+relations with dedupe). Signal: 8-week smoothed mapped-unit adds, annualized, divided by management's guided openings run-rate; long into earnings when ratio > 1.15, avoid/short when < 0.8. Validation gate: attic-reconstruct quarterly mapped counts 2019-2026 for CAVA, WING, BROS, SG, SHAK and require correlation >= 0.8 with reported unit counts (and a measurable link to earnings-day reaction) before trading; filter mass-import spikes via changeset checks.

**Risks:** OSM mapping lag is community-driven and uneven across brands/regions — a slow quarter of mapping looks identical to a slow quarter of openings; mechanical edits and imports create fake jumps (must filter); public Overpass instances rate-limit, so stay at one polite query per brand per day; the backtest correlation gate may simply fail for some brands, shrinking the universe.

## #5 — NHTSA complaint-velocity z-score (pre-recall / quality-crisis detector)

Daily z-score of complaint filings and crash/fire flag rate per make/model/year from the keyless NHTSA API, as a weeks-to-months lead on ODI investigations and recalls that reliably knock 2-7% off automakers.

**Why it wins:** Two hunters verified it independently (96 complaints on 2025 Model Y including fresh crash=true/fire=true FSD filings, filed-to-posted within days) and both confirmed the complete flat-file backfill to 1995 — so the complaint-spike -> investigation -> stock-move chain is fully event-studyable before going live, unlike most alt-data. The causal direction is real supply-side information: complaints are the literal raw input ODI uses to open the investigations that later move TSLA/GM/RIVN. Prior art is thin-to-niche (a Kaggle mirror, an Apify wrapper — no public systematic trading use), and the per-model statistical baselining that makes it work is exactly what a daily LLM bot does cheaply.

**Test design (mini pre-registration):** Endpoints: GET https://api.nhtsa.gov/complaints/complaintsByVehicle?make={MAKE}&model={MODEL}&modelYear={YYYY} for a ~50-entry watchlist (high-volume models of TSLA, RIVN, F, GM, LCID, TM, HMC) plus /recalls/recallsByVehicle; backfill from static.nhtsa.gov FLAT_CMPL.zip. Signal: trailing 30-day complaint count and crash/fire share per model, z-scored against that model's own age-adjusted 12-month baseline; trigger = z > 3 sustained 5+ days on a volume-material model -> short bias/puts on the maker or spike-vs-clean-peer pair. Evaluation: backtest 2010-2025 (did z>3 spikes precede ODI PEs/recalls and negative 20/60-day returns?), pre-register the trigger, then paper-trade with news-timeline checks on each trigger.

**Risks:** Reverse causality is the big one — media coverage causes complaint waves as often as it follows them, so every trigger needs a did-news-come-first check; large caps like TSLA move on many other factors, diluting attribution; 1-2 week filing-to-posting lag sets the floor on lead time; component-level supplier trades need extra mapping work.

## Honorable mentions

- ClinicalTrials.gov v2 status-flip differ — verified keyless with full version history, and TERMINATED flips on single-asset small-caps are near-deterministic downside; held out of the top 5 because specialist funds and change-alert SaaS already watch it and shorting illiquid micro-cap biotech is execution-hostile.
- NRC daily reactor power status — verified pipe-delimited file with history to 1999 and a clean outage-duration-vs-baseline signal for CEG/VST/TLN; power desks already systematize it, so treat the equity angle as a cheap add-on module, not a core edge.
- Apple marketingtools top-100 app-rank RSS — verified official feed; COIN top-100 entry as retail-mania gauge is real, but zero backfill (Wayback empty) and top-100 truncation mean it should start self-archiving today and graduate later.
- Steam concurrent players — verified keyless Valve endpoint with GTA VI (Nov 2026) as a clean forward catalyst for TTWO, but no official history: begin daily archiving now so the signal is mature by launch quarter.
- TSA checkpoint throughput — verified with 2019+ history and a real demand-census lead on airline prints, but it is the least novel idea in the sweep (FRED carries it); use as a macro overlay on any airline position, not standalone alpha.
- Docker Hub pull-count deltas — verified and genuinely unexploited (production deployments, closer to revenue than installs), but the cumulative counter means zero backfill; start snapshotting as a free companion series to the npm signal.
- Wikipedia pageview verticals (drug brands, car models, executives) — plumbing already proven in the user's live fitness signal with 2015+ backfill, but attention data is closer to sentiment than a supply/demand lead; best as a confirmation overlay on the FDA and filing signals.
- EIA-930 overnight-minimum load growth — clean public data to 2015 and a real datacenter-demand read for VST/CEG/D, but the thesis is widely discussed and the 16MB semiannual CSVs are heavy for a daily LLM bot; slow thematic tilt at best.
- USASpending civilian-agency new-award feed — verified and a real nowcast for GEO/CXW/BAH-type concentrated contractors, but requires POST plus per-recipient aggregation and is blind to DoD (90-day lag); revisit after the GET-only pipeline is running.

## Rejected — do NOT re-chase (verified dead/crowded/dirty)

- FCC equipment-authorization grants (device-launch leaks) — the causal story is great but the portal Akamai-blocks all non-browser clients (403 verified 2026-08-31) and the mirrors are ToS-murky; do not build, re-test the block occasionally.
- USPTO trademark daily filings — legacy bulk endpoint decommissioned and the new Open Data Portal returns 401 without a registered key (verified); even with a free key the daily XML runs hundreds of MB, which kills it for a sandbox bot.
- Sneaker resale premiums (StockX/GOAT/eBay) and the adjacent consumer-API sweep — StockX 404s, GOAT 403s behind Cloudflare, eBay needs OAuth with redistribution limits, Untappd 500s without an approved key, OpenTable 404s, Strava's API agreement explicitly bans aggregate use; all confirmed dead — do not re-chase.
- Corporate jet tracking (ADS-B/OpenSky) — the most crowded idea in the sweep (JetTrack sold to funds, Quiver, academic papers), AND anonymous OpenSky history returns 403, so a once-daily keyless bot would miss most flights anyway; doubly disqualified.
- Spotify internal charts endpoint — works keyless today but it is an undocumented internal service URL under a ToS that disfavors automated access, with no history and closure risk at any time; fails the legal-clarity bar.
- Domino's ordering-API store exhaust — clever and hobbyist-tolerated, but no explicit permission grant, ~60 queries/day panel maintenance, and open/closed intraday noise make it heavy engineering for grey-status single-name edge; fails on legal cleanliness.
- Form 4 insider cluster buys — causally real but fully arbitraged by free screeners (OpenInsider et al.); residual edge lives only in microcaps too illiquid to actually trade, and it carries the heaviest parsing burden of the sweep.
- FINRA daily short-sale volume — known and mined (DIX/squeeze crowd), and daily short volume is market-maker-hedging-contaminated, not short interest; noise dominates at daily cadence.
- Developer/AI mindshare metrics as standalone signals (GitHub stars, HuggingFace downloads, Statuspage incident counts) — all verified and legal, but the causal chain to any single equity is loose, slow (2-4 quarters), or narrative-flavored; sentiment-adjacent overlays, not the demand/supply leads this bot should be built on.

## Status

- #2 (npm SDK velocity): TESTED 2026-09-01 — pre-registered gate FAILED
  (pooled IC 0.067 vs required 0.15; the AMZN control scored HIGHER, 0.199,
  exposing the weak positive as a regime artifact; audit CLEAN, all stats
  independently reproduced). Archived per pre-commitment, not deployed.
  Full study: ../2026-09-01-npm-sdk-velocity/. The 2023-2026 half showed
  IC +0.126 — worth one re-look after 2 more years of live data, not before.
- #1, plus Docker Hub / Steam / app-rank honorable mentions, have NO backfill:
  daily snapshot archiver added at `.github/workflows/altdata-archive.yml`
  so history starts accruing now.
- #5 (NHTSA complaints): TESTED 2026-09-01 — ARCHIVED, decisive fail with the
  WRONG SIGN: high-complaint makers OUTPERFORMED peers +1.45%/mo (a TSLA
  artifact; ex-TSLA the spread is noise at -0.3%/mo, t=-0.4), and Z>=2
  complaint spikes predicted recalls BELOW base rate (73.8% vs 76.8%
  maker-matched). Audit FIXED_AND_RERUN (base-rate confound + two unmapped
  brands corrected; conclusion unchanged). Full study:
  ../2026-09-01-nhtsa-complaints/.
- #1 (openFDA shortage differ): TESTED 2026-09-01 — backtest ARCHIVED, but
  with the sweep's most interesting live thread. 466 events reconstructed
  (Wayback bulk zips + page diffs + FDA announcements); pipeline validation
  PASSED (semaglutide resolution -> HIMS y1 -33.3%, tirzepatide -3.1%).
  Gate failed: pooled sign-adjusted y1 -0.18% (t -0.25 after dedup+cluster
  fixes), halves opposite-signed. BUT the resolution leg — the mechanism the
  GLP-1 cases validate — is +4.3% (t 1.87) on only N=9 day-precision events
  (feed censoring destroys older resolution dates). Disposition: FORWARD
  TEST — the daily archiver snapshots + the frozen ticker map
  (../2026-09-01-openfda-shortages/ticker_map.json) re-run the same gate on
  live resolution events once N>=30 accrues (est. 1-2 years). Audit
  FIXED_AND_RERUN; full study: ../2026-09-01-openfda-shortages/.
- #3 (EDGAR distress differ): TESTED 2026-09-01 — ARCHIVED by the letter of
  the pre-committed gate, but the strongest v2 candidate of the sweep. After
  the audit fixed a prereg-order sampling bug (headline +23% was a penny-stock
  tail artifact; corrected pooled 0->60d drift -2.85%, t -0.80, n=500), the
  evidence direction is clearly negative: y1 -1.61% (t -2.45), median 0->60d
  -8.78%, 5/7 negative years, and the untouched 2026 HOLDOUT came in at
  -23.9% (t -7.8, 79% negative, clustering caveats stated). Every number is
  biased UPWARD by two quantified survivorship channels (91% of bankruptcy
  filers erased by today's ticker mapping; OTC/delisted absent from the price
  API). Gate missed on mean (-2.85 vs -3.0) and |t| — archived per
  pre-commitment. V2 path: historical CIK->ticker mapping + delisting-aware
  prices, new pre-registration. Full study: ../2026-09-01-edgar-distress/.
- #3 V2 (EDGAR, better data): TESTED 2026-09-02 — GATE FAILED AGAIN, but the
  estimand, not the hypothesis, is now the identified problem. The Wayback
  ticker mapping worked (Item-1.03 coverage 8.8% -> 94.0%; 4.02 -> 97.2%;
  NT -> 88.5%) but opened the OTC swamp: the audit caught and fixed THREE
  CRITICAL price-data bugs (untraded $0.0001 placeholder quotes anchoring
  returns; recycled tickers joining a different company's prices — e.g.
  Alta Mesa priced with Alpha Metallurgical's closes; a 1:60000 reverse split
  unadjusted -> phantom +3.6M% return). Post-fix: pooled mean +1.40% (t 0.31)
  fails the mean-based gate — the mean is unestimable on sub-penny dust
  (top-5-of-800 removal flips it to -5.7%) — while every honest robust cut is
  negative: median -17.0% in-sample / -29.7% in 2026 confirmation (mean
  -21.3%, t -5.5), 5/7 negative years, liquid tercile -11.8% (t -4.4), 4.02
  family -8.6%. ~72% price attrition still biases everything upward (all 246
  dropped bankruptcy events carry delisting evidence). Nothing deploys per
  pre-commitment. V3 would need: a median/trimmed estimand or liquidity floor
  registered BEFORE analysis (acknowledging v2's medians were seen), and
  CRSP-grade delisting-aware prices. Full study:
  ../2026-09-02-edgar-distress-v2/ (mapping.json.gz is the reusable
  time-aware CIK->ticker map, 20,238 CIKs, 32 captures 2018-2026).
- #4 (OSM store counts): TESTED 2026-09-01 — FAILED at measurement validity:
  deflated OSM QoQ adds do not track reported unit adds (median per-brand
  corr 0.189 vs the 0.50 bar; best brand CAVA 0.401), and the scale-free
  diagnostic showed high OSM velocity preceding WORSE returns (-5.2%,
  t -1.98). Mapping-activity noise dominates true openings even after the
  MCD+SBUX deflator. Data note: counts came via the ohsome API after Overpass
  attic proved infeasible publicly (7/7 exact cross-validation). Audit
  FIXED_AND_RERUN (minor). Full study: ../2026-09-01-osm-storecounts/ —
  the per-brand OSM-vs-reported table is kept as reusable reference data.
