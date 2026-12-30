#!/usr/bin/env python3
"""Stock of single dealers read from the dealer's own website (their newsletters give no price, year or mileage).

Dealer: Almost Classic Cars, Hendrik-Ido-Ambacht (NL). Its sitemap lists every car page, including sold cars:
  https://www.almostclassiccars.nl/store-products-sitemap.xml

  python3 radar/dealer.py todo FILE            FILE: any text holding the car page URLs of the sitemap. Prints the pages to
                                               read: cars not seen before, and announced cars that had no price yet.
  python3 radar/dealer.py apply FILE MAIL_DIR  FILE: JSON list or JSON Lines, one object per page read:
        {"u", "s" (online/expected/sold/removed), "title", "year", "month", "price" (number, EUR), "mileage" (km),
         "img", and the detail keys of details.py: "trans", "fuel", "engine", "colour", "interior", "body", "drive",
         "cond", "desc", "notes", "photos"}
     Writes MAIL_DIR/dealer_<date>.json, which update_radar.py reads like an alert mail, and dealer_details.jsonl next to
     MAIL_DIR for details.py apply (run it after update_radar.py). Cars without a price wait in radar/dealers.json and are
     listed again by the next todo. Later sold/removed checks go through status.py like Classic Driver adverts.

radar/dealers.json: {car page URL: {"s": state, "d": date}}; state "old" = already sold or withdrawn when the dealer was
added (30 Dec 2026), "listed" = in the radar, "expected" = announced without price, "skip" = outside the radar's bounds,
"sold"/"removed" = gone before it had a price.
"""
import json, os, re, sys, datetime, unicodedata, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'dealers.json')
NAME, PLACE = 'Almost Classic Cars', 'NL Hendrik-Ido-Ambacht'
BASE = 'https://www.almostclassiccars.nl/product-page/'
# The dealer sells youngtimers next to modern cars: keep cars up to 21 years old at the time of writing (the CLK 55 AMG of
# 2005 was asked for by the user) and the price bounds of the saved searches.
MIN_YEAR, MAX_YEAR, MIN_PRICE, MAX_PRICE = 1950, 2005, 5000, 200000


def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d


def save(S):
    json.dump(S, open(STATE, 'w'), ensure_ascii=False, indent=0, sort_keys=True)


def canon(u):
    """One spelling per page: the sitemap writes accents plainly, links percent-encode them."""
    m = re.search(r'almostclassiccars\.nl/product-page/([^\s?#"\'<>|)\],]+)', u or '')
    if not m: return None
    slug = unicodedata.normalize('NFC', urllib.parse.unquote(m.group(1))).strip('/.')
    return BASE + urllib.parse.quote(slug)


def read_items(path):
    txt = open(path).read().strip()
    if txt.startswith('['): return json.loads(txt)
    return [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]


def todo(path):
    S = load(STATE, {})
    urls = {canon(m) for m in re.findall(r'\S*almostclassiccars\.nl/product-page/\S+', open(path).read())} - {None}
    if len(urls) < 20:
        print(f'# only {len(urls)} car pages in the file: the sitemap was not read completely, nothing listed', file=sys.stderr); return
    new = sorted(u for u in urls if u not in S)
    wait = sorted(u for u, v in S.items() if v['s'] == 'expected')
    for u in new + wait: print(u)
    print(f'# {len(urls)} car pages in the sitemap; {len(new)} new, {len(wait)} announced without a price', file=sys.stderr)


def apply(path, mail_dir):
    S = load(STATE, {}); today = datetime.date.today().isoformat()
    items, details, n = [], [], {}
    for it in read_items(path):
        u = canon(it.get('u')); s = it.get('s')
        if not u or s not in ('online', 'expected', 'sold', 'removed'): continue
        price, year = it.get('price'), it.get('year')
        if s == 'online' and not (isinstance(price, (int, float)) and isinstance(year, int)): s = 'expected'
        if s == 'online':
            s = 'listed' if MIN_YEAR <= year <= MAX_YEAR and MIN_PRICE <= price <= MAX_PRICE else 'skip'
        S[u] = {'s': s, 'd': today}; n[s] = n.get(s, 0) + 1
        if s != 'listed': continue
        km = it.get('mileage')
        items.append({'site': 'almostclassiccars', 'msg': 'dealer', 'date': today, 'title': it.get('title') or u.split('/')[-1],
                      'price': int(price), 'reg_m': it.get('month'), 'year': year,
                      'km': int(km) if isinstance(km, (int, float)) else None, 'kw': it.get('kw'), 'img': it.get('img'), 'url': u,
                      'similar': False, 'loc': PLACE, 'seller': 'dealer', 'pricedrop': False, 'range': False,
                      'extra': {'fu': it.get('fuel'), 'tr': it.get('trans')}})
        d = {k: v for k, v in it.items() if k not in ('s', 'title', 'year', 'month', 'img', 'kw')}
        d.update({'u': u, 'unit': 'km', 'price': f'EUR {int(price)}', 'seller': NAME, 'seller_type': 'dealer', 'loc': PLACE})
        details.append(d)
    save(S)
    if items:
        os.makedirs(mail_dir, exist_ok=True)
        json.dump({'id': 'dealer-' + today, 'sender': 'almostclassiccars', 'subject': 'dealer stock', 'date': today, 'items': items},
                  open(os.path.join(mail_dir, f'dealer_{today}.json'), 'w'), ensure_ascii=False)
    out = os.path.join(os.path.dirname(os.path.abspath(mail_dir)), 'dealer_details.jsonl')
    with open(out, 'w') as f:
        for d in details: f.write(json.dumps(d, ensure_ascii=False) + '\n')
    print(f'dealer pages stored: {n}; {len(items)} for update_radar.py, details in {out}')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'todo': todo(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == 'apply': apply(sys.argv[2], sys.argv[3])
    else: print(__doc__)
