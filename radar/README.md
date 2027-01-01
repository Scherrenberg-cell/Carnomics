# Deal Radar data

- `../radar.json` — listings shown in the Deal Radar tab. The app (index.html) loads it on opening; if it can't, it falls back to the snapshot built into index.html.
- `update_radar.py` — daily update: reads saved-search alert mails (AutoScout24, mobile.de, Classic Driver) exported as JSON, matches each car to a Carnomics model, adds new listings to radar.json and drops listings older than 45 days.
- `mailparse.py` — reads listing cards (title, price, registration, mileage, power, photo, link) from the alert mails.
- `match.py` — matches an advert to a Carnomics model (make, model tokens, year, body style, engine number).
- `table.json` — Carnomics model table (make, model, years, base value) used for matching. Regenerate it when the app's database changes.

Listings point to a model with the key `make|model|years|base value`, so they stay valid if database rows are added.
`k`/`cf` is the main match (used for scoring). `kca`/`cfca` and `kcn`/`cfcn` are the best match in the Classic-Analytics and in the Carnomics database separately; `update_radar.py` recomputes them for every listing on each run, and the app shows both values side by side, with a remark when a match is missing or doubtful.

Remarks that the user adds in the Deal Radar (under a car, in Large price gaps and in Not in Carnomics database yet, each with a main reason) are kept in the browser and emailed (subject starts with `[Carnomics comment]`) to carnomics.analytics@gmail.com. `remarks.py MAIL_DIR` reads those mails into `remarks.json` (newest remark per advert URL or `cand:make|type`). `analysis.py` leaves adverts marked *wrong model match* or *auction* out of the ratios, adds other reasons to the price-gap reasons, hides types marked *not relevant* and marks types the user asked to add. The remarks are also the input for improving the matching, the values and the Carnomics database in work sessions.

## History and market analysis

- `history.json` — every advert ever seen, with first and last seen date and price history. `update_radar.py` maintains it; `radar.json` is the part seen in the last 45 days. The same car advertised twice (two platforms, or re-listed under a new advert id: same year, asking price, mileage and model) is kept once: the copy gets `dup` (URL of the first advert) and is listed in that advert's `alt`; copies are left out of `radar.json` and of the analysis.
- `analysis.py` — builds `../market.json`: asking-price median and spread per model, asking price relative to the Carnomics value, car types not yet in the database (with a rough value estimate), and Carnomics-database models whose values may need review. It also lists adverts with a large price gap (asking ÷ value 2× the typical ratio or more, or half or less) with possible reasons read from the advert; the app highlights them in the Deal Radar and in Market analysis. Nothing in the app database is changed automatically; Classic-Analytics data is never changed.

## Condition set per advert

- `overrides.json` may give an advert `"cond": 4` (e.g. a project car). `update_radar.py` stores it as `co`; the app then values that advert at this condition whatever the filter says (shown as *set for this advert*), applies the EUR 10,000 value floor at condition 2.5, and does not compare it with what sellers usually ask; `analysis.py` leaves it out of the market ratios.

## Condition proposals

- `conditions.py` — `todo [MAX]` lists adverts (value >= EUR 10,000) without a condition proposal, with what is known (page details, main photo); `apply FILE` stores proposals `{u, c (1-4 in half steps or null), cf (high/medium/low), r (reasons)}` in `conditions.json`. `update_radar.py` copies them into the listings (`ce`, `cec`, `cer`). The app uses medium/high proposals instead of the seller-type default when the condition filter is on auto (shown as *estimated*), a hand-set condition (`cond` in overrides.json) wins; proposals of 3.5 or worse count as projects: not compared with usual asking prices and left out of the market analysis.

## Condition in the analysis

- Since 30 Dec 2026 `analysis.py` values each advert at its own condition (`cond_key`): a hand-set condition, else a condition proposal of medium/high confidence or a low one worse than the seller default (as in the app), else 2.5. The value floor (EUR 10,000) stays at 2.5. `market.json` → `cond_adjusted` counts the adverts valued at their own condition. The app's *usual asking* uses the same basis.

## Sold or removed

- `status.py` — `todo [MAX]` lists Classic Driver and Car & Classic adverts due for a status check (not known gone, not checked in 14 days); `apply FILE` stores `{u, s: online/sold/removed}` in `status.json` with the check date and the first date found gone. `update_radar.py` copies that into the listings (`gone`, `gs`): gone adverts leave `radar.json` (the listings) but stay in `history.json` and in the market analysis, which reports in `market.json` → `gone` how many are gone, the median days online and the asking/value ratio of adverts gone within 30 days (probably sold near their asking price) against those still online.

## Photo check

- `photos.py` — `todo [MAX]` downloads the main photo of up to MAX (default 40) adverts that have not been checked yet to /home/claude/radar_photos/ with a todo.json; after looking at the photos, `apply VERDICTS.json` stores the outcome in `photos.json`.
- `photos.json` — per advert URL: `c` = ok / model (photo shows a different model or generation) / special (special edition or modified car) / type (car type for an unmatched advert) / unclear, `a` = auction house banner on the photo (e.g. Route 66 Auctions), `n` = note, `d` = date checked.
- `analysis.py` treats a photo banner as an auction and leaves adverts with a different model out of every ratio; the app shows the outcome under the car, never tags a wrong match as a deal, and treats a banner as an auction.

## Tracked models

- `tracked.py` + `tracked_base.json`: usual asking price per mileage for a few exact models (Honda Civic Type R FL5, Lotus Elise 240, Mazda MX-5 NA 1.6), from the full AutoScout24 offering of 30 Dec 2026 plus the daily alerts of the user's own searches. `analysis.py` writes the result to `market.json` (`tracked`); the app shows it in the market analysis. It never changes database values. The FL5 and the Elise 240 have their own condition and mileage factors in the app (`MARKET_CURVE` in index.html, v339); `table.json` holds the same factors, so take them from the app when it is regenerated. Since v340 the same holds for 85 other Carnomics models from 2010 on (`MODERN_CURVE`; basis: `modern_check.txt`). Since v343 the S2000 AP1/AP2 and both Emira 2.0 rows have their own mileage factors too (`k` in `table.json` = `MARKET_CURVE` in the app). Cars built after 2005 are left out of the general market ratios.

## Marktplaats and 2dehands

- Their alert mails only give a count and a link to the saved search; the link opens without signing in. `classifieds.py links` prints per site the link that shows every advert since the last complete reading (`classifieds.json`), `js` prints the script that turns a result page into one line per advert, and `apply SITE FILE MAIL_DIR full|partial` writes the adverts as an item file that `update_radar.py` reads like a mail.
- An override of `"none"` in `overrides.json` means: Carnomics has no such model, ignore the title match (e.g. replicas). `ONLY` in `match.py` does the same per type (e.g. Mercedes 190 2.0, Peugeot 406 saloon).
- Auction lots stay in `history.json` but are left out of `radar.json` and of the app's list (user's request, 30 Dec 2026).

## Advert page details

- `details.py` — Classic Driver alert mails give only title, year, price and country; mileage and specs are on the advert page further down. `todo` lists Classic Driver adverts without page details; `apply FILE` (JSON Lines read from the advert pages) stores them in `details.json` and fills km (miles converted; Route 66's 999999 placeholder ignored), transmission, fuel, engine, colours, body, seller (an auction house as seller makes `analysis.py` count the advert as an auction), location, condition and notes in `history.json`. Then run `update_radar.py` on an empty folder and `analysis.py`.
- `details.json` — per advert URL: the page details as read, with `d` = date read (`avail: removed` when the advert is gone).

Daily order: `python3 radar/update_radar.py MAIL_DIR`, `python3 radar/photos.py todo 40`, look at the photos and write the verdicts, `python3 radar/photos.py apply VERDICTS.json`, then `python3 radar/analysis.py`.

## User remarks

- `remarks.py` carries out simple requests at once (remove, ignore, auction) and prints `OPEN REMARKS` for every remark without `resolved`; those need work the same day. Never leave a remark only recorded (31 Dec 2026).
- `ONLY` in `match.py` may name a tuple of models (both databases, `model` or `model|years`); `fits_911` keeps GT3, GT2, RS and Speedster apart from a plain 911. Types of US makes that Carnomics lacks are not proposed.

## One value per advert (user's request, 31 Dec 2026, v345)

- `samecar.py` decides whether a database row really is the car of an advert (type, engine, body, generation, years, version words). `update_radar.py` (`choose_values`) then sets per
  advert `v` = `CA` (Classic-Analytics has the car), `CN` (only Carnomics has it) or none, with `k`/`i`/`cf` for that row; the app shows only that value. `nv` tells the nearest model and why it does not fit.
  Matches set by hand (`overrides.json`, `ONLY` in `match.py`) go before the check.
- Adverts without a value: `market.json` -> `candidates`, tab "No valuation yet"; `advice.json` holds a first proposal per type (add / extend / link / ignore).
- `samecar.partner()` pairs every Carnomics model with the same Classic-Analytics model; `market.json` -> `verify` (differences of 10% or more in condition 2) and `pairs` (summary), tab
  "Carnomics vs Classic-Analytics". Look-alikes that are other cars: `DIFFERENT` in `samecar.py`.
- A photo verdict "different model" only counts as long as the advert is matched to the model it was given for (`k` in `photos.json`).

## Classic-Analytics, market and Carnomics (user's rules, 31 Dec 2026, v346-v347)

- Classic-Analytics is always shown when it has the car. Where it is 10% or more off a reliable market value, the Carnomics value is shown too and is used for the verdict and ratings.
- The Carnomics value weighs the market value and Classic-Analytics; never ignore Classic-Analytics, never copy it unchecked. Weights, clip and reliability: top of `weigh.py`.
- `market_check.py` DUMP: assigns AutoScout24 asking prices (read in the browser; no seller data) to the models with `samecar.fits`, writes `market_raw.json`. `ca_check.py`: hand-made filters per model (`f: hand`),
  which go first; do not overwrite those rows. `sales.json`: real sales, or `value` + `note` for models checked against sales on 28-29 Dec.
- `weigh.py` writes `verified.json`: `m` market value (condition 2, 70,000 km), `rel` reliability, `p` proposed Carnomics value, `cn0` value before, `use` = CN when both are shown.
- Applied in the database: the proposals of all models with a high or medium reliability (v347 and v348, user's OK). Proposals with a low reliability are not applied. After applying: change `b`, `cf`, `mf` in `table.json` and the keys in `history.json`.
- `analysis.py` writes `checks` (per model, for the app) and `verify` (all models in both databases) to `market.json`.

## Models added from "No valuation yet" (v348, user's OK of 31 Dec 2026)

- 14 new rows with a value from AutoScout24 asking prices / 1.10; `ONLY` in `match.py` ties their adverts to them. `IGNORE` in `analysis.py` and `irrelevant` remarks keep the 11 rejected types out of the list.
- Donkervoort S7: approved, but without independent prices, so not added; never base a value on the advert that has to be judged.

## EU market only (user's rule, 31 Dec 2026, v349)

- Market values use EU prices only. AutoScout24 is read with `cy=D,A,B,E,F,I,L,NL` (the .com site shows a UK layout, but no UK cars come through this filter). Never add `GB`.
- UK sales (pounds) stay out of `weigh.py`; they are kept under `uk` in `sales.json` for reference. At least 3 EU sales are needed before sales count.
- v349 also: Boxster 2.7 (986) added; SLK 230 facelift (2001-2004) linked to the SLK 230.

## Models that only Carnomics has (user's request, 31 Dec 2026, v350)

- `cn_check.py` DUMP...: market check on EU asking prices for Carnomics models without a Classic-Analytics counterpart; writes `cn_market.json`, which `analysis.py` puts in `market.json` (`cnonly`). `RULE` and `DROP` hold the patterns
  checked by hand; look at the example adverts before adding a model.
- Proposals only (62 models 10% or more off). Nothing is applied until the user agrees. The BMW 318is (E36) would rise above EUR 10,000 and then enter the radar: the user wants it out, so ask first.

## Applying proposals (v351-v352)

- The Accept / Reject buttons of v351 were removed on the user's request (1 Jan 2027); he decides in the chat. Record his decision in `remarks.json` (`var:make|model|<Classic-Analytics name or empty>`: `dec` = accept, `p` = value), then
  `python3 radar/apply_proposals.py --dry`, and without `--dry` (needs `NODE_PATH=$(npm root -g)`). Then raise the version, run `weigh.py`, `update_radar.py`, `analysis.py`, test and commit. The daily task never applies values.
- All 62 proposals of v350 were applied in v352 (user's OK, 1 Jan 2027). No model is kept out by name: the EUR 10,000 floor on the value is the only rule (user, 1 Jan 2027); the BMW 318is (E36) is therefore back.

## Carnomics next to Classic-Analytics (user's request, 1 Jan 2027, v353)

- The Price comparison tab shows the Carnomics value next to the Classic-Analytics value for every advert, not only when Classic-Analytics is off the market. `kcs` in `radar.json` is the Carnomics row of the same car
  (`carnomics_beside` in `update_radar.py`: `samecar.same`, plus the hand-checked pairs in `BESIDE`), or null when Carnomics does not have that car. A row of another version is never shown.
- The verdict and ratings are unchanged: Classic-Analytics, or Carnomics when `v` = `CN`.
- Values in all Deal Radar tabs are rounded with `fmtEURValuation`, as in the rest of the app; asking prices, costs and market values stay exact.

## Wish list: current offers (user's request, 1 Jan 2027, v354)

- My Wish List > *Current offers* (`renderWishOffers` in index.html) shows all adverts of the cars on the wish list: `radar.json` plus `wish.json`, the complete AutoScout24 offering (EU only)
  of the S2000, Integra Type R DC2, Emira 2.0 and Ferrari 456. The filters and limits of the Deal Radar (EUR 10,000, 100,000 km, build years) do not apply there.
- `wish.py links | js | apply FILE`: read all result pages of a model in the browser, then `apply`. A full reading replaces the offers of that model, so sold cars disappear; afterwards run `analysis.py`.
- Value: the Carnomics row at the advert's mileage and condition. Letter: price at home against that value (A 15%+ below, B 5-15% below, C to 10% above, D to 25% above, E more). It is not the Purchase rating,
  which also counts value growth and keeping costs (an S2000 82% above its value got a C there).
- The wish list itself lives in the user's browser. `?wishadd=s2000,emira,integra,f456` adds these cars once on the device where the link is opened; nothing is added for other visitors.
- `tracked.py` follows the Ferrari 456 in four versions (`f456`: M from title or year >= 1998, automatic from title or gearbox) and counts the adverts of `wish.json`.

## Side by side: value against all offers, and the Ferrari 456 mileage curve (user's request, 1 Jan 2027, v357)

- `past_offers.py` (called by `analysis.py`) writes `hist` to `market.json`: adverts that are no longer among today's offers, per car (`a`), and which Carnomics and Classic-Analytics rows are the same car (`p`).
  Sources: `history.json`, `tracked_base.json` and `past` in `wish.json`. `wish.py apply` moves offers that disappeared to `past`, so history grows from 30 Dec 2026 on. The app adds today's offers itself.
- Side by side compares average and median asking price and mileage with both database values at that mileage (`wishCompareHTML` in index.html).
- Most interesting offers: average of price at home against value and asking price against the usual price at that mileage (Theil-Sen line, from 5 offers). Unknown mileage, uncertain version, modified, project and new cars are left out.
- Ferrari 456 mileage factors (`K456` in index.html = `k` in `table.json`, all six rows): 56 adverts, four versions with their own level. -4.9% per 10,000 km up to 70,000 km, half of that above, flat from 200,000 km.
  The fall is at low mileage; above about 80,000 km prices hardly fall in these adverts, so a flat curve fitted slightly better (leave-one-out error 0.132 against 0.137; one straight line 0.145) but is not plausible. One car at EUR 190,000 was left out of the fit.
  Base values and condition factors did not change.

## More cars on the wish list (user's request, 1 Jan 2027, v358)

- Added: Honda CR-X VTi and del Sol VTi, BMW Z1, Z8, Z3 M roadster and coupe, 840/850 (E31), Porsche 928, Toyota Supra 1994-1998 (`?wishadd=crx,z1,z8,z3m,e31,p928,supra`).
  `wish.py` reads their offering (`MORE`): `links` gives the four daily models plus the two others read longest ago, so each is refreshed about every four days; `links all` gives all. `classify` decides the version.
- They are not tracked models in the market analysis. `past_offers.SAME` holds three pairs of database rows that are the same car although power or years differ.
- Side by side leaves adverts 40% or more below the usual price out of the most interesting offers.
