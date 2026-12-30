#!/usr/bin/env python3
"""Advert details read from the advert page itself (Classic Driver alert mails give no mileage or specs).

  python3 radar/details.py todo            list Classic Driver adverts in history.json without page details
  python3 radar/details.py todo browser [N] list AutoScout24, mobile.de and Classic Trader adverts shown in the Deal Radar
                                           (not gone) without page details, newest first, at most N (default 40): read in
                                           the browser on the user's computer (their pages cannot be read from the cloud)
  python3 radar/details.py apply FILE      FILE: JSON list or JSON Lines, one object per advert page:
        {"u", "mileage", "unit" (km/mi), "price" (text as shown), "auction", "trans", "fuel", "engine",
         "colour", "interior", "body", "drive", "cond", "seller", "seller_type", "loc", "notes"}
     Stores them in radar/details.json and fills the listing in radar/history.json: km (miles converted),
     tr, fu, eng, col, body, sn (seller name; an auction house name makes analysis.py treat it as an auction),
     sl, loc, plus int (interior), drv, cnd (condition as stated), nt (notes) and pg (asking price text on the page).
     Afterwards run update_radar.py on an empty mail folder to rewrite radar.json, then analysis.py.
"""
import json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, 'history.json')
DET = os.path.join(HERE, 'details.json')
PAGE_SITES = ('Classic Driver',)


def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d


def read_items(path):
    txt = open(path).read().strip()
    if txt.startswith('['):
        return json.loads(txt)
    return [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]


# read in the browser, with the most pages listed per run and site
BROWSER_SITES = {'AutoScout24': 30, 'mobile.de': 20, 'Classic Trader': 10, '2dehands': 15, 'Marktplaats': 10}


def todo(browser=False, n=40):
    H = load(HIST, {'listings': []})['listings']; D = load(DET, {})
    if not browser:
        for x in H:
            if x.get('src') in PAGE_SITES and x['u'] not in D:
                print(x['u'])
        return
    radar = {x['u'] for x in load(os.path.join(os.path.dirname(HERE), 'radar.json'), {'listings': []})['listings']}
    L = [x for x in H if x.get('src') in BROWSER_SITES and x['u'] in radar and x['u'] not in D and not x.get('dup')]
    L.sort(key=lambda x: x.get('first') or '', reverse=True)
    L.sort(key=lambda x: 0 if x.get('cc') == 'EU' else 1 if (x.get('p') or 0) >= 10000 else 2)   # no country at all first, then the
    out, cnt = [], {}                                                                            # price range the app shows
    for x in L:
        if len(out) < n and cnt.get(x['src'], 0) < BROWSER_SITES[x['src']]: out.append(x); cnt[x['src']] = cnt.get(x['src'], 0) + 1
    for x in out: print(x['src'] + '\t' + x['u'])
    print(f'# {len(L)} adverts without page details; {len(out)} listed', file=sys.stderr)


def apply(path):
    today = datetime.date.today().isoformat()
    hist = load(HIST, {'listings': []}); D = load(DET, {})
    by = {x['u']: x for x in hist['listings']}
    n = nkm = 0
    for it in read_items(path):
        u = it.get('u')
        if not u: continue
        it = {k: v for k, v in it.items() if k != 'u'}; it['d'] = today
        D[u] = it; n += 1
        x = by.get(u)
        if not x: continue
        km = it.get('mileage')
        if isinstance(km, (int, float)) and 0 < km < 900000:    # 999999 is a placeholder (Route 66 Auctions)
            x['km'] = round(km * 1.609344) if (it.get('unit') or 'km').lower().startswith('mi') else int(km)
            nkm += 1
        for src, dst in (('trans', 'tr'), ('fuel', 'fu'), ('engine', 'eng'), ('colour', 'col'), ('body', 'body'),
                         ('seller', 'sn'), ('seller_type', 'sl'), ('loc', 'loc'), ('interior', 'int'),
                         ('drive', 'drv'), ('cond', 'cnd'), ('notes', 'nt'), ('price', 'pg'), ('desc', 'ds')):
            if it.get(src) not in (None, ''):
                x[dst] = it[src]
    json.dump(D, open(DET, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    json.dump(hist, open(HIST, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'page details stored: {n} (mileage filled {nkm}); adverts with details {len(D)}')


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'todo': todo(len(sys.argv) > 2 and sys.argv[2] == 'browser', int(sys.argv[3]) if len(sys.argv) > 3 else 40)
    elif len(sys.argv) >= 3 and sys.argv[1] == 'apply': apply(sys.argv[2])
    else: print(__doc__)
