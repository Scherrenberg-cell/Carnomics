"""Photo check for the Carnomics Deal Radar.

The daily update looks at the main photo of every advert that has not been checked yet and records
what it shows in radar/photos.json, keyed by advert URL:
  c   ok       the photo fits the matched model (body style, generation)
      model    the photo shows a different model or generation than the match   (n says which)
      special  a special edition or a modified car (restomod, lifted, tuned)      (n says what)
      type     no model was matched; n names the car type the photo shows
      unclear  the photo does not show enough (interior, detail, no photo)
  a   true when the photo carries an auction house's branding (e.g. a Route 66 Auctions banner)
  n   short note in English, d date checked

Two steps, with the looking done in between:
  python3 radar/photos.py todo [MAX]           downloads the photos of up to MAX unchecked adverts
                                               (default 40) to /home/claude/radar_photos/, scaled to
                                               640 px, and writes todo.json there: file, url, title,
                                               year, price and matched model per advert, most useful first
  python3 radar/photos.py apply VERDICTS.json  merges a list of {"u": url, "c": ..., "a": bool, "n": ...}
                                               into radar/photos.json
analysis.py and the app read radar/photos.json. Nothing else is changed by a photo check.
"""
import json, os, sys, datetime, urllib.request, io
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PHOTOS = os.path.join(HERE, 'photos.json'); OUT = '/home/claude/radar_photos'
CODES = {'ok', 'model', 'special', 'type', 'unclear'}

def load(p, d):
    try: return json.load(open(p))
    except Exception: return d

def todo(maxn):
    from PIL import Image
    done = load(PHOTOS, {})
    L = load(os.path.join(ROOT, 'radar.json'), {}).get('listings', [])
    M = load(os.path.join(ROOT, 'market.json'), {})
    gaps = {g.get('u') for g in M.get('gaps', [])}
    tab = {r['mk'] + '|' + r['md'] + '|' + r['y'] + '|' + str(r['b']): r for r in load(os.path.join(HERE, 'table.json'), [])}
    def prio(x):   # auction suspects, price gaps and doubtful matches first, then the newest
        return (0 if x.get('src') == 'Classic Driver' else 1, 0 if x.get('u') in gaps else 1,
                0 if x.get('cf') in ('medium', 'low') or not x.get('k') else 1, 0 if not x.get('seen') else -int(x['seen'].replace('-', '')))
    open_ = sorted([x for x in L if x.get('u') and x['u'] not in done], key=prio)
    os.makedirs(OUT, exist_ok=True)
    items, nophoto = [], []
    for x in open_:
        if len(items) >= maxn: break
        if not x.get('img'):
            nophoto.append({'u': x['u'], 'c': 'unclear', 'a': False, 'n': 'no photo in the advert'}); continue
        f = os.path.join(OUT, f'p{len(items):03d}.jpg')
        try:
            req = urllib.request.Request(x['img'], headers={'User-Agent': 'Mozilla/5.0'})
            im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert('RGB')
            im.thumbnail((640, 640)); im.save(f, quality=80)
        except Exception as e:
            print('photo not loaded:', x['u'], e); continue
        m = tab.get(x.get('k'))
        items.append({'file': f, 'u': x['u'], 't': x.get('t'), 'y': x.get('y'), 'p': x.get('p'), 'src': x.get('src'),
                      'match': (m['mk'] + ' ' + m['md'] + ' (' + m['y'] + ')') if m else None, 'cf': x.get('cf')})
    json.dump(items, open(os.path.join(OUT, 'todo.json'), 'w'), ensure_ascii=False, indent=1)
    if nophoto: merge(nophoto)
    print(f'{len(items)} photos to check in {OUT} (todo.json); {max(0, len(open_) - len(items) - len(nophoto))} more unchecked adverts wait for later runs; {len(nophoto)} without photo marked unclear')

def merge(v):
    done = load(PHOTOS, {}); today = datetime.date.today().isoformat(); n = 0
    keys = {x['u']: x['k'].rsplit('|', 1)[0] for x in load(os.path.join(HERE, 'history.json'), {'listings': []})['listings'] if x.get('k')}
    for r in v:
        if not r.get('u') or r.get('c') not in CODES: print('skipped (bad entry):', r); continue
        done[r['u']] = {'c': r['c'], 'a': bool(r.get('a')), 'n': (r.get('n') or '')[:160], 'd': today}
        if r['c'] == 'model' and keys.get(r['u']): done[r['u']]['k'] = keys[r['u']]     # counts only as long as the advert is matched to this model
        n += 1
    json.dump(done, open(PHOTOS, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    a = sum(1 for r in done.values() if r['a']); w = sum(1 for r in done.values() if r['c'] == 'model')
    print(f'photo checks saved: {n} new, {len(done)} in total ({a} auction, {w} different model)')

if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'todo': todo(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    elif len(sys.argv) == 3 and sys.argv[1] == 'apply': merge(json.load(open(sys.argv[2])))
    else: print(__doc__)
