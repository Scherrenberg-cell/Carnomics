#!/usr/bin/env python3
"""Online status of adverts (radar/status.json): still for sale, sold or removed, with the date it was checked.

  python3 radar/status.py todo [MAX] [browser]   adverts on platforms whose pages can be read (Classic Driver, Car & Classic;
                                        with 'browser' also AutoScout24, mobile.de and Classic Trader, read in the browser
                                        on the user's computer)
                                        that are not known to be gone and were not checked in the last 14 days,
                                        least recently checked first (never checked first)
  python3 radar/status.py apply FILE    FILE: JSON list or JSON Lines of {"u", "s"} with s = "online", "sold" or
                                        "removed" (the page says so, or the advert URL lands on a category page)

Why: an advert that disappears soon after it was listed has probably sold near its asking price, one that stays
online for months is probably overpriced. update_radar.py copies the first date an advert was found gone into the
listing (gone, gs = sold/removed); gone adverts leave the Deal Radar list but stay in history.json and in the market
analysis, which also shows the ratio of asking price to value for adverts that were gone within 30 days.
AutoScout24 and mobile.de pages cannot be read here, so for those only "last seen in an alert" is known.
"""
import json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ST = os.path.join(HERE, 'status.json')
READABLE = ('Classic Driver', 'Car & Classic', 'Almost Classic Cars')
RECHECK_DAYS = 14


def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d


def read_items(path):
    txt = open(path).read().strip()
    if txt.startswith('['): return json.loads(txt)
    return [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]


def todo(n, browser=False):
    S = load(ST, {}); today = datetime.date.today()
    sites = READABLE + (('AutoScout24', 'mobile.de', 'Classic Trader', '2dehands', 'Marktplaats') if browser else ())
    lim = (today - datetime.timedelta(days=RECHECK_DAYS)).isoformat()
    out = []
    for x in load(os.path.join(HERE, 'history.json'), {'listings': []})['listings']:
        if x.get('src') not in sites or x.get('dup'): continue
        s = S.get(x['u']) or {}
        if s.get('gone'): continue
        if (s.get('d') or '') > lim: continue
        out.append((s.get('d') or '', x['u']))
    out.sort()
    for d, u in out[:n]: print(u)   # one URL per line
    print(f'# {len(out)} adverts due for a status check; {min(n, len(out))} listed', file=sys.stderr)


def apply(path):
    S = load(ST, {}); today = datetime.date.today().isoformat(); n = g = 0
    for it in read_items(path):
        u = it.get('u'); s = it.get('s')
        if not u or s not in ('online', 'sold', 'removed'): continue
        e = S.setdefault(u, {})
        e['d'] = today; e['s'] = s; n += 1
        if s in ('sold', 'removed') and not e.get('gone'): e['gone'] = today; g += 1
        if s == 'online': e.pop('gone', None)                      # back online (re-listed)
    json.dump(S, open(ST, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    print(f'status checks stored: {n} ({g} newly gone); adverts known gone in total: {sum(1 for v in S.values() if v.get("gone"))}')


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'todo': todo(int(sys.argv[2]) if len(sys.argv) > 2 else 20, 'browser' in sys.argv[3:])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'apply': apply(sys.argv[2])
    else: print(__doc__)
