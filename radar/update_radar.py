"""Daily Deal Radar update for Carnomics.

Usage:  python3 radar/update_radar.py MAIL_DIR
MAIL_DIR holds one JSON file per alert mail, as returned by the Gmail connector's
get_message with messageFormat FULL_CONTENT (fields: id, sender, subject, date, htmlBody).

Files (repository root unless noted):
  radar/history.json  every listing ever seen, with first/last seen dates and price history
  radar.json          listings seen in the last MAX_AGE_DAYS days (what the Deal Radar shows)
Then run radar/analysis.py to rebuild market.json.
"""
import json, re, sys, os, glob, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(HERE)                      # match.py reads table.json from its own folder
from mailparse import parse
from locations import set_country
from analysis import AUCTION
ns = {}; exec(open('match.py').read().split("FX=")[0], ns)
best, norm, only_model = ns['best'], ns['norm'], ns['only_model']
T = json.load(open('table.json'))
makes = sorted({r['mk'] for r in T}, key=len, reverse=True)

MAX_AGE_DAYS = 45
SRC = {'autoscout24': 'AutoScout24', 'mobile.de': 'mobile.de', 'classicdriver': 'Classic Driver', 'classictrader': 'Classic Trader',
       'almostclassiccars': 'Almost Classic Cars', '2dehands': '2dehands', 'marktplaats': 'Marktplaats'}
EU_CC = {'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT','LV','LT','LU','MT',
         'NL','PL','PT','RO','SK','SI','ES','SE','EU'}
# AutoScout24 adds 'similar cars' under each alert. Keep those only when they fit the radar's
# selection (wide bounds; the app's own filters narrow further).
# Same bounds as the saved searches (27 Dec 2026): wide enough that the market analysis is not biased
# by cut-off prices or mileages; no mileage limit (the values correct for mileage).
SUGGEST_MIN_YEAR, SUGGEST_MAX_YEAR = 1975, 2003
SUGGEST_MIN_PRICE, SUGGEST_MAX_PRICE = 5000, 200000
SUGGEST_MAX_KM = 10**9

def key_of(x):
    if 'almostclassiccars.nl/product-page/' in (x.get('u') or ''): return x['u']   # stable page address; the main photo may change
    m = re.search(r'(2dehands\.be|marktplaats\.nl)/v/.*?/([ma]\d+)-', x.get('u') or '')
    if m: return m.group(1) + '/' + m.group(2)                 # the advert number; the title in the address may change
    k = (x.get('img') or x.get('u') or x.get('t') or '').split('?')[0]
    return re.sub(r'/\d+x\d+\.jpg$', '', k)

def mkey(m): return (m['mk'] + '|' + m['md'] + '|' + m['y'] + '|' + str(m['b'])) if m else None

# Per listing, also the best match in each database separately, so the app can show the
# Classic-Analytics value and the Carnomics estimate side by side (kca/cfca and kcn/cfcn).
BYMAKE_ALL = ns['bymake']
KEYS = {mkey(r): r for r in T}
BYMAKE_DB = {flag: {m: [r for r in rs if bool(r.get('ca')) == flag] for m, rs in BYMAKE_ALL.items()} for flag in (True, False)}

def match_per_db(x):
    title = x.get('t') or ''
    mk = x.get('mk') or next((m for m in makes if norm(title).startswith(norm(m))), None)
    q = {'listing_make': mk or title.split(' ')[0], 'listing_model': title[len(mk):].strip() if mk else title,
         'title': title, 'year': x.get('y')}
    for flag, kf, cf in ((True, 'kca', 'cfca'), (False, 'kcn', 'cfcn')):
        ns['bymake'] = BYMAKE_DB[flag]
        try: r, s, conf = best(q)
        finally: ns['bymake'] = BYMAKE_ALL
        x[kf] = mkey(r); x[cf] = conf if r else None
    # A type with a namesake must not keep a stored match with that other model (see only_model in match.py);
    # apply_overrides then takes the confident match with the right model.
    lim, only = only_model(mk, title, x.get('y'))
    kr = KEYS.get(x.get('k'))
    if lim and not (kr and ns['is_only'](kr, only)): x['k'] = x['i'] = x['cf'] = None
    elif kr and norm(kr['mk']) == 'porsche' and not ns['fits_911'](kr, set(ns['toks'](title))): x['k'] = x['i'] = x['cf'] = None
    elif kr and 'AMG' in kr['md'] and re.search(r'\bamg[ -]*(velgen|felgen|wheels|rims|jantes|cerchi|styling|pakket|paket|package|line|look|optik)', norm(title)): x['k'] = x['i'] = x['cf'] = None
    # The listing's main match (k/cf, used everywhere else in the app) stays leading for its own database.
    p = KEYS.get(x.get('k'))
    if p is not None:
        kf, cf = ('kca', 'cfca') if p.get('ca') else ('kcn', 'cfcn')
        x[kf] = x['k']; x[cf] = x.get('cf')

# Fixed matches per advert URL (radar/overrides.json: {advert URL: "make|model|years"}), set after the user's
# remarks showed that the title alone cannot identify the model (e.g. "Mercedes-Benz 190" that is a 190 E 2.3-16).
# Keyed without the base value, so the fix survives value updates.
def apply_overrides(H):
    try: O = json.load(open(os.path.join(HERE, 'overrides.json')))
    except Exception: O = {}
    rows = {r['mk'] + '|' + r['md'] + '|' + r['y']: r for r in T}
    n = 0
    for x in H:
        k = O.get(x.get('u'))
        ca_key = None
        if isinstance(k, dict): ca_key = k.get('ca', 'keep'); k = k.get('main')
        if k == 'none':                                    # no such model in Carnomics (the title match was wrong)
            for f in ('k', 'i', 'cf', 'kca', 'cfca', 'kcn', 'cfcn'): x[f] = None
            n += 1; continue
        r = rows.get(k) if k else None
        if not r: continue
        x['i'] = r['i']; x['k'] = mkey(r); x['cf'] = 'high'
        if r.get('ca'): x['kca'] = x['k']; x['cfca'] = 'high'
        else: x['kcn'] = x['k']; x['cfcn'] = 'high'
        if ca_key is None and isinstance(O.get(x.get('u')), dict): x['kca'] = None; x['cfca'] = None   # no such model in CA
        elif ca_key not in (None, 'keep'):                 # Classic-Analytics side set by hand (main match is a Carnomics row)
            ra = rows.get(ca_key)
            if ra and ra.get('ca'): x['kca'] = mkey(ra); x['cfca'] = 'high'
        o = O.get(x.get('u'))
        if isinstance(o, dict) and o.get('cond'): x['co'] = o['cond']   # condition known for this advert (e.g. a project car)
        if isinstance(o, dict) and 'cn' in o:          # Carnomics side set by hand: a key, or None when Carnomics has no such model
            rc = rows.get(o['cn']) if o['cn'] else None
            x['kcn'] = mkey(rc) if rc else None; x['cfcn'] = 'high' if rc else None
        n += 1
    if O: print(f'match overrides applied: {n} of {len(O)}')
    # Main match refresh: a listing whose main match is missing or low-confidence takes the confident match from
    # either database (high before medium), so newly added models are picked up by listings seen before.
    rank = {'high': 2, 'medium': 1}
    m = 0
    for x in H:
        if x.get('u') in O: continue
        if x.get('k') and x.get('cf') in rank: continue
        best = max(((x.get('kca'), x.get('cfca')), (x.get('kcn'), x.get('cfcn'))), key=lambda c: rank.get(c[1], 0))
        if best[0] and best[1] in rank and best[0] != x.get('k') and best[0] in KEYS:
            x['k'] = best[0]; x['cf'] = best[1]; x['i'] = KEYS[best[0]]['i']; m += 1
    print(f'main match refreshed: {m}')

# One value per advert (user's request, 31 Dec 2026): Classic-Analytics when it has this car, else Carnomics, else none.
# samecar.fits() must agree that the row really is the car of the advert; a car without a value goes to the list "No valuation yet".
import samecar
CA_ROWS = [r for r in T if r.get('ca')]; PARTNER = {}
def partner(r):
    if r['i'] not in PARTNER: PARTNER[r['i']] = samecar.partner(r, CA_ROWS)
    return PARTNER[r['i']]

# User's rule (31 Dec 2026): Classic-Analytics is always shown; where it is 10% or more off the market (verified.json, use = CN, made by
# weigh.py) the Carnomics value is shown too and is the one used for the verdict, when that row fits the advert.
try: VERIFIED = json.load(open(os.path.join(HERE, 'verified.json')))
except Exception: VERIFIED = {}
CN_FIRST = {}
for _r in T:
    if not _r.get('ca') and (VERIFIED.get(_r['mk'] + '|' + _r['md'] + '|' + _r['y']) or {}).get('use') == 'CN' and partner(_r): CN_FIRST.setdefault(partner(_r)['i'], []).append(_r)

# The Carnomics value next to Classic-Analytics in the app (user's request, 1 Jan 2027, v353): only when it is the same car. samecar.same() is strict
# on power and model years; these pairs (Carnomics, Classic-Analytics) are the same car although their data differ, checked by hand.
BESIDE = {('Silver Shadow II', 'Silver Shadow II'), ('Silver Spirit', 'Silver Spirit'), ('456M GT', '456 M GT'), ('308 GTS', '308 GTS'), ('RX-8', 'RX-8'), ('XM V6', 'XM V6'),
          ('Range Rover Classic', 'Range Rover'), ('W123 230E', '230 E'), ('Spider Series 4', 'Spider 2.0'), ('XJS V12', 'XJ-S'), ('XJS Convertible', 'XJ-S 5.3 Convertible'),
          ('405 Mi16', '405 MI 16'), ('Integra Type R DC2', 'Integra Type-R'), ('Delta HF Integrale 16V', 'Delta HF Integrale 16V'), ('W201 190E 2.3-16 Cosworth', '190 E 2.3 16'),
          ('E46 M3 SMG', 'M3 (E46)'), ('2CV', '2 CV 6'), ('Golf Rallye G60', 'Golf Rallye'), ('Golf GTI Mk1', 'Golf I GTI, GLI')}
def carnomics_beside(ca, cn, year):
    if cn and (samecar.same(cn, ca) or (cn['md'], ca['md']) in BESIDE): return cn
    L = [c for c in BYMAKE_ALL.get(ca['mk'], []) if not c.get('ca') and samecar.same(c, ca)]
    near = lambda c: (samecar.row_years(c)[0] <= (year or 0) <= samecar.row_years(c)[1] + 1, -abs(c['b'] - ca['b']))
    return max(L, key=near) if L else None

def choose_values(H, DET):
    try: O = json.load(open(os.path.join(HERE, 'overrides.json')))
    except Exception: O = {}
    rows = {r['mk'] + '|' + r['md'] + '|' + r['y']: r for r in T}
    n = {'CA': 0, 'CN': 0, None: 0}
    for x in H:
        title = x.get('t') or ''; y = x.get('y'); o = O.get(x.get('u')); info = DET.get(x.get('u')) or {'engine': x.get('eng'), 'body': x.get('body')}
        mk = x.get('mk') or next((m for m in makes if norm(title).startswith(norm(m))), None)
        q = {'listing_make': mk or title.split(' ')[0], 'listing_model': title[len(mk):].strip() if mk and norm(title).startswith(norm(mk)) else title, 'title': title, 'year': y}
        def match(flag):
            ns['bymake'] = BYMAKE_DB[flag]
            try: r, s, conf = best(q, lambda r: samecar.fits(title, y, info, r), lambda r: samecar.closeness(title, info, r))
            finally: ns['bymake'] = BYMAKE_ALL
            return (r, conf) if r else (None, None)
        def via(r):                                         # the Carnomics row has a Classic-Analytics counterpart that also fits
            p = partner(r) if r and not r.get('ca') else None
            if not p or not samecar.years(p['y'])[0] <= (y or 0) <= samecar.years(p['y'])[1] + 1: return None
            why = samecar.fits(title, y, info, p) or ''
            return None if why.startswith(('body', 'generation', 'the advert is a', 'engine')) else p
        ca = cn = (None, None); noca = False
        if o == 'none': pass
        elif o:                                             # set by hand
            main = rows.get(o if isinstance(o, str) else o.get('main'))
            if main: ca, cn = ((main, 'high'), cn) if main.get('ca') else (ca, (main, 'high'))
            if isinstance(o, dict):
                noca = 'ca' in o and o['ca'] is None
                if o.get('ca') in rows: ca = (rows[o['ca']], 'high')
                if o.get('cn') in rows: cn = (rows[o['cn']], 'high')
            if not ca[0] and not noca and cn[0]:
                c = match(True); p = via(cn[0])
                if p: ca = (p, 'high')
                elif c[1] == 'high' and samecar.same(cn[0], c[0]): ca = c
        else:
            ca, cn = match(True), match(False)
            if ca[1] == 'medium' and cn[1] == 'high': ca = (None, None)      # Classic-Analytics version uncertain, Carnomics certain
            if not ca[0] and cn[0]:
                p = via(cn[0])
                if p: ca = (p, cn[1])
        r, conf = ca if ca[0] else cn
        for c in (CN_FIRST.get(ca[0]['i'], []) if ca[0] else []):
            if (cn[0] and cn[0]['i'] == c['i']) or (not cn[0] and not (samecar.fits(title, y, info, c) or '~').strip('~')): r, conf = c, ca[1]; cn = (c, ca[1]); break
        x['kca'], x['cfca'] = mkey(ca[0]), ca[1]; x['kcn'], x['cfcn'] = mkey(cn[0]), cn[1]
        old = x.get('k')
        x['k'], x['cf'], x['i'] = mkey(r), conf, r['i'] if r else None
        x['v'] = None if not r else 'CA' if r.get('ca') else 'CN'; n[x['v']] += 1
        # kcs: the Carnomics row of this same car, shown next to the Classic-Analytics value (None: Carnomics does not have it)
        x['kcs'] = mkey(carnomics_beside(r, cn[0], y)) if x['v'] == 'CA' else x['k'] if x['v'] == 'CN' else None
        # why there is no value: the nearest model that did not fit, for the list the user evaluates
        x.pop('nv', None)
        if not r and o != 'none':
            c, s, cf = best(q)
            # only when the name has something in common, apart from the engine: a C5 V6 is no XM V6 (user's remark, 1 Jan 2027)
            tk = lambda s: set(re.findall(r'[a-z0-9]+', norm(s))) - {'v6', 'v8', 'v12', '16v', '24v', 'turbo', 'cabrio', 'coupe', 'exclusive', 'automatic'}
            if c and tk(title) & (tk(c['md']) - tk(c['mk'])):
                w = samecar.fits(title, y, info, c)
                x['nv'] = c['mk'] + ' ' + c['md'] + ' (' + c['y'] + ')' + (': ' + w.strip('~') if w else '')
        elif not r: x['nv'] = 'set by you: not one of the models in the database'
    print(f"valued with Classic-Analytics {n['CA']}, with Carnomics {n['CN']}, no value {n[None]}")

# The same car advertised twice (on two platforms, e.g. a dealer on Classic Driver and Classic Trader, or re-listed
# under a new advert id): same build year, asking price and mileage, and the same matched model (or, for an unmatched car, the same title). The copy stays in
# history.json with dup = URL of the first advert (and is listed in that advert's 'alt'), but is left out of radar.json
# and of the market analysis. Without a mileage there is too little to tell two cars apart, so those are not merged.
def mark_duplicates(H):
    first = {}; n = 0
    for x in sorted(H, key=lambda x: (x.get('first') or '', x.get('u') or '')):
        if x.get('dup') or not x.get('km') or not x.get('p'): continue
        sig = (x.get('y'), x['p'], x['km'], x.get('k') or norm(x.get('t') or ''))   # unmatched car: same title
        o = first.get(sig)
        if o is None: first[sig] = x; continue
        x['dup'] = o['u']; n += 1
        alt = o.setdefault('alt', [])
        if not any(a.get('u') == x['u'] for a in alt): alt.append({'u': x['u'], 'src': x.get('src'), 'first': x.get('first')})
        if (x.get('last') or '') > (o.get('last') or ''): o['last'] = x['last']; o['seen'] = x['last']
    return n

def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default

def main(mail_dir):
    today = datetime.date.today().isoformat()
    hist_path = os.path.join(HERE, 'history.json'); radar_path = os.path.join(ROOT, 'radar.json')
    hist = load(hist_path, None)
    if hist is None:                                   # first run: seed from current radar.json
        hist = {'listings': []}
        for x in load(radar_path, {'listings': []})['listings']:
            x = dict(x); x.setdefault('first', x.get('seen')); x.setdefault('last', x.get('seen'))
            x.setdefault('ph', [[x.get('seen'), x.get('p')]]); hist['listings'].append(x)
    H = hist['listings']; byk = {key_of(x): x for x in H}
    added = updated = 0
    for f in sorted(glob.glob(os.path.join(mail_dir, '*'))):
        try: items = parse(f)
        except Exception as e: print('skip', f, e); continue
        for l in items:
            if l['similar'] and not (SUGGEST_MIN_YEAR <= (l['year'] or 0) <= SUGGEST_MAX_YEAR and
                                     SUGGEST_MIN_PRICE <= l['price'] <= SUGGEST_MAX_PRICE and
                                     (l['km'] is None or l['km'] <= SUGGEST_MAX_KM)):
                continue
            # mobile.de alerts give no location; since 27 Dec 2026 they search all of Europe, so an unknown
            # location is costed as elsewhere in the EU (listings seen before keep their stored country)
            cc = (l.get('loc') or '')[:2] or 'EU'
            if cc not in EU_CC: continue              # radar is EU-only
            day = l['date'][:10]
            rec = {'u': l['url'], 'img': l['img'], 't': re.sub(r'\s+', ' ', l['title']).strip()}
            k = key_of(rec)
            if k in byk:                              # seen before: refresh dates and price
                x = byk[k]
                if day > (x.get('last') or ''): x['last'] = day; x['seen'] = day
                if x.get('p') != l['price']:
                    x.setdefault('ph', []).append([day, l['price']])
                    if l['price'] < (x.get('p') or 1e12): x['dr'] = (x.get('p') or l['price']) - l['price']
                    x['p'] = l['price']
                updated += 1
                continue
            title = rec['t']
            mk = next((m for m in makes if norm(title).startswith(norm(m))), None)
            r, s, conf = best({'listing_make': mk or title.split(' ')[0],
                               'listing_model': title[len(mk):].strip() if mk else title,
                               'title': title, 'year': l['year']})
            ex = l.get('extra') or {}
            x = {'u': l['url'], 't': title, 'y': l['year'], 'rm': l.get('reg_m'), 'km': l['km'], 'p': l['price'],
                 'cc': cc, 'loc': l.get('loc'), 'sl': l.get('seller'), 'dr': None, 'pc': l['pricedrop'],
                 'src': SRC.get(l['site'], l['site']), 'i': r['i'] if r else None, 'k': mkey(r),
                 'cf': conf if r else None, 'img': l['img'], 'seen': day, 'first': day, 'last': day,
                 'ph': [[day, l['price']]], 'rg': l.get('range', False), 'sg': bool(l['similar']),
                 'kw': l.get('kw'), 'fu': ex.get('fu'), 'tr': ex.get('tr'), 'cons': ex.get('cons'), 'co2': ex.get('co2'),
                 'mk': mk}
            H.append(x); byk[k] = x; added += 1
    for x in H: match_per_db(x)
    apply_overrides(H)
    # country: from the advert page, else estimated from the title or the photo (radar/locations.json, see locations.py)
    try: DET = json.load(open(os.path.join(HERE, 'details.json')))
    except Exception: DET = {}
    try: LOCS = json.load(open(os.path.join(HERE, 'locations.json')))
    except Exception: LOCS = {}
    for x in H: set_country(x, DET.get(x.get('u')), LOCS.get(x.get('u')))
    choose_values(H, DET)
    # condition proposals estimated from the advert text and photos (radar/conditions.json, see conditions.py)
    try: CON = json.load(open(os.path.join(HERE, 'conditions.json')))
    except Exception: CON = {}
    for x in H:
        c = CON.get(x.get('u'))
        if c and c.get('c') is not None: x['ce'] = c['c']; x['cec'] = c.get('cf'); x['cer'] = c.get('r')
        else:
            for k in ('ce', 'cec', 'cer'): x.pop(k, None)
    # online status (radar/status.json, see status.py): first date found sold or removed
    try: STS = json.load(open(os.path.join(HERE, 'status.json')))
    except Exception: STS = {}
    for x in H:
        s = STS.get(x.get('u')) or {}
        if s.get('gone'): x['gone'] = s['gone']; x['gs'] = s.get('s')
        else: x.pop('gone', None); x.pop('gs', None)
    nd = mark_duplicates(H)
    if nd: print(f'duplicates marked (same car twice): {nd}')
    json.dump(hist, open(hist_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    cutoff = (datetime.date.today() - datetime.timedelta(days=MAX_AGE_DAYS)).isoformat()
    try: REM = json.load(open(os.path.join(HERE, 'remarks.json')))
    except Exception: REM = {}
    # auction lots show a starting bid or an estimate, not an asking price: history only (user's request, 30 Dec 2026)
    try: PHO = json.load(open(os.path.join(HERE, 'photos.json')))
    except Exception: PHO = {}
    def auction(x):
        u = x.get('u')
        return bool((PHO.get(u) or {}).get('a') or (DET.get(u) or {}).get('auction') or (REM.get(u) or {}).get('r') == 'auction'
                    or AUCTION.search(' '.join(str(x.get(k) or '') for k in ('t', 'sn', 'loc'))))
    # adverts the user asked to ignore (remark marked 'x': gone, restomod, RHD, no real price) stay in the history only
    live = [x for x in H if (x.get('last') or x.get('seen') or '9999') >= cutoff and not (REM.get(x.get('u')) or {}).get('x') and not x.get('dup') and not x.get('gone')
            and x.get('cc') in EU_CC and not auction(x)]   # sold/removed: history and analysis only
    radar = {'updated': datetime.date.today().strftime('%d %b %Y'),
             'source': 'Old Cars Data (Car & Classic) and AutoScout24 / mobile.de / Classic Driver saved-search alerts',
             'listings': live}
    json.dump(radar, open(radar_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'added {added}, refreshed {updated}, in history {len(H)}, shown (last {MAX_AGE_DAYS} days) {len(live)}')

if __name__ == '__main__':
    main(sys.argv[1])
