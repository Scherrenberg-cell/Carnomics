# Deal Radar data

- `../radar.json` — listings shown in the Deal Radar tab. The app (index.html) loads it on opening; if it can't, it falls back to the snapshot built into index.html.
- `update_radar.py` — daily update: reads saved-search alert mails (AutoScout24, mobile.de, Classic Driver) exported as JSON, matches each car to a Carnomics model, adds new listings to radar.json and drops listings older than 45 days.
- `mailparse.py` — reads listing cards (title, price, registration, mileage, power, photo, link) from the alert mails.
- `match.py` — matches an advert to a Carnomics model (make, model tokens, year, body style, engine number).
- `table.json` — Carnomics model table (make, model, years, base value) used for matching. Regenerate it when the app's database changes.

Listings point to a model with the key `make|model|years|base value`, so they stay valid if database rows are added.
