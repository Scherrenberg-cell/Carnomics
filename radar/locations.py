#!/usr/bin/env python3
"""Country (and town) of adverts whose alert mail names none, mainly AutoScout24 (radar/locations.json).

Order of certainty, applied by update_radar.py:
  1. the advert page: "80126 Napoli, IT" (details.json 'loc', or an entry here with how = "page")
  2. a legal term in the title that only one country uses (TÜV, HU/AU = DE; belastingvrij, APK = NL; ASI = IT)
  3. the main photo: number plate, dealer sign or website, street signs (how = "photo", conf high or medium)
A country from 2 or 3 is an estimate: the listing gets lq = high/medium and lw = the reason, and the page replaces it later.

  python3 radar/locations.py todo [N]     contact sheets (3 x 3, labelled #index) of the photos of adverts without a country
                                          in /home/claude/radar_loc/, with todo.json (index, u, t)
  python3 radar/locations.py apply FILE   JSON list or JSON Lines of {"u", "cc" (ISO code, null when the photo shows nothing),
                                          "conf" (high/medium), "how" (photo/page), "why", "loc", "sl"}
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
LOC = os.path.join(HERE, 'locations.json'); OUT = '/home/claude/radar_loc'
NAMES = {'AT': 'austria osterreich oostenrijk autriche', 'BE': 'belgium belgie belgique belgien', 'BG': 'bulgaria', 'CH': 'switzerland schweiz suisse zwitserland',
         'CZ': 'czech czechia tsjechie', 'DE': 'germany deutschland duitsland allemagne', 'DK': 'denmark danmark denemarken', 'ES': 'spain espana spanje spanien',
         'FI': 'finland', 'FR': 'france frankrijk frankreich', 'GB': 'uk england scotland', 'GR': 'greece', 'HR': 'croatia', 'HU': 'hungary hongarije',
         'IE': 'ireland', 'IT': 'italy italia italie italien', 'LT': 'lithuania', 'LU': 'luxembourg luxemburg', 'LV': 'latvia', 'EE': 'estonia',
         'NL': 'netherlands nederland niederlande holland', 'NO': 'norway', 'PL': 'poland polska polen', 'PT': 'portugal', 'RO': 'romania', 'SE': 'sweden sverige zweden',
         'SI': 'slovenia', 'SK': 'slovakia', 'MC': 'monaco'}
WORD = {w: c for c, ws in NAMES.items() for w in ws.split()}
TITLE = [('DE', re.compile(r'\bt[uü]v\b|\bhu ?/ ?au\b|h-kennzeichen|h-zulassung|gewährleistung|scheckheft', re.I)),
         ('NL', re.compile(r'belastingvrij|\bapk\b|\bn\.?a\.?p\b|youngtimerregeling', re.I)),
         ('IT', re.compile(r'\basi\b|unico proprietario|iscritta', re.I))]


def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d


def cc_of(text):
    """Country code from a location text: 'IT-80126 Napoli', '80126 Napoli, IT', 'NL Brummen', 'Modena, Italy'."""
    if not text: return None
    import unicodedata
    if 'autoscout24 luxembourg' in text.lower(): return 'LU'      # listed at Arlon (BE), the sellers are in Luxembourg
    m = re.match(r'^([A-Z]{2})(?:[ -]|$)', text) or re.search(r'[ ,(-]([A-Z]{2})\)?$', text)
    if m and m.group(1) in NAMES: return m.group(1)
    t = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    for w in reversed(re.findall(r'[a-z]+', t)):
        if w in WORD: return WORD[w]
    return None


def set_country(x, detail, entry):
    """Fill cc of one listing; an estimate (lq) never replaces a country given by the advert or its page."""
    if x.get('cc') not in (None, 'EU') and not x.get('lq'): return
    entry = entry or {}
    page = cc_of((detail or {}).get('loc'))
    if not page and entry.get('how') == 'page': page = entry.get('cc')
    if page:
        x['cc'] = page; x.pop('lq', None); x.pop('lw', None)
        x['loc'] = (detail or {}).get('loc') or entry.get('loc') or x.get('loc')
        if entry.get('sl') and not x.get('sl'): x['sl'] = entry['sl']
        return
    cc = conf = why = None
    if entry.get('cc'): cc, conf, why = entry['cc'], entry.get('conf') or 'medium', entry.get('why')
    else:
        for c, p in TITLE:
            m = p.search(x.get('t') or '')
            if m: cc, conf, why = c, 'high', f'“{m.group(0)}” in the title'; break
    if cc: x['cc'] = cc; x['lq'] = conf; x['lw'] = why
    else: x['cc'] = 'EU'; x.pop('lq', None); x.pop('lw', None)


def todo(n):
    from PIL import Image, ImageDraw
    import io, urllib.request
    J = load(LOC, {}); L = [x for x in load(os.path.join(ROOT, 'radar.json'), {'listings': []})['listings']
                           if x.get('cc') == 'EU' and x.get('img') and x['u'] not in J]
    L.sort(key=lambda x: x.get('first') or '', reverse=True)
    os.makedirs(OUT, exist_ok=True); ims, items = [], []
    for x in L[:n]:
        u = x['img']; big = re.sub(r'/\d+x\d+\.(jpg|webp)$', '/1280x960.jpg', u) if 'autoscout24' in u else u.replace('mo-640', 'mo-1600').replace('/640_480/', '/960_720/')
        for v in (big, u):
            try:
                im = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(v, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read())).convert('RGB')
                ims.append(im); items.append({'i': len(items), 'u': x['u'], 't': x.get('t')}); break
            except Exception: continue
    for s in range(0, len(ims), 9):
        S = Image.new('RGB', (1920, 3 * 506), 'white'); d = ImageDraw.Draw(S)
        for j, im in enumerate(ims[s:s + 9]):
            im.thumbnail((640, 480)); X, Y = (j % 3) * 640, (j // 3) * 506
            S.paste(im, (X, Y + 26)); d.text((X + 4, Y + 6), f'#{s + j} ' + (items[s + j]['t'] or '')[:80].encode('latin-1', 'replace').decode('latin-1'), fill='black')
        S.save(os.path.join(OUT, f'sheet{s // 9:02d}.jpg'), quality=85)
    json.dump(items, open(os.path.join(OUT, 'todo.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'{len(items)} photos in {-(-len(items) // 9)} sheets in {OUT}; {len(L)} adverts without a country or a photo verdict')


def apply(path):
    J = load(LOC, {}); today = datetime.date.today().isoformat(); n = k = 0
    txt = open(path).read().strip()
    for it in (json.loads(txt) if txt.startswith('[') else [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]):
        u, cc = it.get('u'), it.get('cc')
        if not u or (cc is not None and cc not in NAMES): continue
        if (J.get(u) or {}).get('how') == 'page' and it.get('how') != 'page': continue
        J[u] = {a: b for a, b in {'cc': cc, 'conf': it.get('conf'), 'how': it.get('how') or 'photo', 'why': (it.get('why') or '')[:80] or None,
                                  'loc': it.get('loc'), 'sl': it.get('sl'), 'd': today}.items() if b is not None or a == 'cc'}
        n += 1; k += cc is not None
    json.dump(J, open(LOC, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    print(f'location verdicts stored: {n} ({k} with a country); in total {len(J)}')


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'todo': todo(int(sys.argv[2]) if len(sys.argv) > 2 else 45)
    elif len(sys.argv) >= 3 and sys.argv[1] == 'apply': apply(sys.argv[2])
    else: print(__doc__)
