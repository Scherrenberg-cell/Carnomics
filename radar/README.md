# Deal Radar data

- `../radar.json` — listings shown in the Deal Radar tab. The app (index.html) loads it on opening; if it can't, it falls back to the snapshot built into index.html.
- `update_radar.py` — daily update: reads saved-search alert mails (AutoScout24, mobile.de, Classic Driver) exported as JSON, matches each car to a Carnomics model, adds new listings to radar.json and drops listings older than 45 days.
- `mailparse.py` — reads listing cards (title, price, registration, mileage, power, photo, link) from the alert mails.
- `match.py` — matches an advert to a Carnomics model (make, model tokens, year, body style, engine number).
- `table.json` — Carnomics model table (make, model, years, base value) used for matching. Regenerate it when the app's database changes.

Listings point to a model with the key `make|model|years|base value`, so they stay valid if database rows are added.
`k`/`cf` is the main match (used for scoring). `kca`/`cfca` and `kcn`/`cfcn` are the best match in the Classic-Analytics and in the Carnomics database separately; `update_radar.py` recomputes them for every listing on each run, and the app shows both values side by side, with a remark when a match is missing or doubtful.

Comments that the user adds in the Deal Radar are kept in the browser and can be emailed (subject starts with `[Carnomics comment]`) to carnomics.analytics@gmail.com.

## History and market analysis

- `history.json` — every advert ever seen, with first and last seen date and price history. `update_radar.py` maintains it; `radar.json` is the part seen in the last 45 days.
- `analysis.py` — builds `../market.json`: asking-price median and spread per model, asking price relative to the Carnomics value, car types not yet in the database (with a rough value estimate), and Carnomics-database models whose values may need review. It also lists adverts with a large price gap (asking ÷ value 2× the typical ratio or more, or half or less) with possible reasons read from the advert; the app highlights them in the Deal Radar and in Market analysis. Nothing in the app database is changed automatically; Classic-Analytics data is never changed.

## Photo check

- `photos.py` — `todo [MAX]` downloads the main photo of up to MAX (default 40) adverts that have not been checked yet to /home/claude/radar_photos/ with a todo.json; after looking at the photos, `apply VERDICTS.json` stores the outcome in `photos.json`.
- `photos.json` — per advert URL: `c` = ok / model (photo shows a different model or generation) / special (special edition or modified car) / type (car type for an unmatched advert) / unclear, `a` = auction house banner on the photo (e.g. Route 66 Auctions), `n` = note, `d` = date checked.
- `analysis.py` treats a photo banner as an auction and leaves adverts with a different model out of every ratio; the app shows the outcome under the car, never tags a wrong match as a deal, and treats a banner as an auction.

Daily order: `python3 radar/update_radar.py MAIL_DIR`, `python3 radar/photos.py todo 40`, look at the photos and write the verdicts, `python3 radar/photos.py apply VERDICTS.json`, then `python3 radar/analysis.py`.
