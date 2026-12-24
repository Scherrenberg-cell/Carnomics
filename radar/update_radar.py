"""Daily Deal Radar update for Carnomics.

Usage:  python3 radar/update_radar.py MAIL_DIR
MAIL_DIR holds one JSON file per alert mail, as returned by the Gmail connector's
get_message with messageFormat FULL_CONTENT (fields: id, sender, subject, date, htmlBody).
Reads and rewrites radar.json in the repository root. Keeps existing listings, adds new
ones (deduplicated by photo or link), drops listings not seen for MAX_AGE_DAYS.
"""
import json, re, sys, os, glob, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(HERE)                      # match.py reads table.json from its own folder
from mailparse import parse
ns = {}; exec(open('match.py').read().split("FX=")[0], ns)
best, norm = ns['best'], ns['norm']
T = json.load(open('table.json'))
makes = sorted({r['mk'] for r in T}, key=len, reverse=True)
MAX_AGE_DAYS = 45
# AutoScout24 adds 'similar cars' under each alert. Keep those only when they fit the radar's
# selection (wide bounds; the app's own filters narrow further).
SUGGEST_MIN_YEAR, SUGGEST_MAX_YEAR = 1980, 2000
SUGGEST_MIN_PRICE, SUGGEST_MAX_PRICE = 10000, 100000
SUGGEST_MAX_KM = 150000
SRC = {'autoscout24': 'AutoScout24', 'mobile.de': 'mobile.de', 'classicdriver': 'Classic Driver'}
EU_CC = {'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT','LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE','EU'}

def key_of(url, img, title):
    k = (img or url or title or '').split('?')[0]
    return re.sub(r'/\d+x\d+\.jpg$', '', k)

def mkey(m): return (m['mk'] + '|' + m['md'] + '|' + m['y'] + '|' + str(m['b'])) if m else None

def main(mail_dir):
    path = os.path.join(ROOT, 'radar.json')
    data = json.load(open(path)) if os.path.exists(path) else {'listings': []}
    L = data['listings']
    seen = {key_of(x.get('u'), x.get('img'), x.get('t')) for x in L}
    added = 0
    for f in sorted(glob.glob(os.path.join(mail_dir, '*'))):
        try: items = parse(f)
        except Exception as e: print('skip', f, e); continue
        for l in items:
            if l['similar']:
                ok = (SUGGEST_MIN_YEAR <= (l['year'] or 0) <= SUGGEST_MAX_YEAR and
                      SUGGEST_MIN_PRICE <= l['price'] <= SUGGEST_MAX_PRICE and
                      (l['km'] is None or l['km'] <= SUGGEST_MAX_KM))
                if not ok: continue
            k = key_of(l['url'], l['img'], l['title'])
            if k in seen: continue
            seen.add(k)
            title = re.sub(r'\s+', ' ', l['title']).strip()
            mk = next((m for m in makes if norm(title).startswith(norm(m))), None)
            rec = {'listing_make': mk or title.split(' ')[0], 'listing_model': title[len(mk):].strip() if mk else title,
                   'title': title, 'year': l['year']}
            r, s, conf = best(rec)
            cc = (l.get('loc') or '')[:2] or ('DE' if l['site'] == 'mobile.de' else 'EU')
            if cc not in EU_CC: continue        # radar is EU-only
            L.append({'u': l['url'], 't': title, 'y': l['year'], 'km': l['km'], 'p': l['price'], 'cc': cc,
                      'loc': l.get('loc'), 'sl': l.get('seller'), 'dr': None, 'pc': l['pricedrop'],
                      'src': SRC.get(l['site'], l['site']),
                      'i': r['i'] if r else None, 'k': mkey(r), 'cf': conf if r else None,
                      'img': l['img'], 'seen': l['date'][:10], 'rg': l.get('range', False),
                      'sg': bool(l['similar'])})
            added += 1
    cutoff = (datetime.date.today() - datetime.timedelta(days=MAX_AGE_DAYS)).isoformat()
    before = len(L)
    L = [x for x in L if (x.get('seen') or '9999') >= cutoff]
    data['listings'] = L
    data['updated'] = datetime.date.today().strftime('%d %b %Y')
    data['source'] = 'Old Cars Data (Car & Classic) and AutoScout24 / mobile.de saved-search alerts'
    json.dump(data, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'added {added}, removed {before - len(L)} older than {MAX_AGE_DAYS} days, total {len(L)}')

if __name__ == '__main__':
    main(sys.argv[1])
