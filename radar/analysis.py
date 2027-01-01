"""Market analysis for the Carnomics Deal Radar.

Reads radar/history.json (every listing ever seen) and radar/table.json (Carnomics models) and
writes market.json in the repository root:
  models      per matched Carnomics model: number of adverts, asking-price median and spread,
              median mileage, and asking price relative to the value at the car's own condition (set or
              estimated, see cond_key; COND = 2.5 when unknown)
  sources     per source: number of adverts and median asking/value ratio
  candidates  car types that are not in the Carnomics database yet, grouped by make and model,
              with a rough value estimate (median asking price / typical asking-to-value ratio)
  gaps        adverts whose asking price is far from the Carnomics value (2x the typical ratio or more, or half or
              less), with possible reasons read from the advert, so they can be checked
  review      Carnomics-database models (never Classic-Analytics ones) whose adverts ask far more or less
              than the Classic-Analytics reference ratio; listed for review only, nothing is changed
  verify      every model in both databases: Classic-Analytics, market value and proposed Carnomics value (weigh.py)
Asking prices are not sale prices: treat all of this as market indication.
Auction adverts (e.g. Route 66 Auctions) show a starting bid or estimate, not an asking price: they are
left out of every ratio, the models, the gaps and the review.
The reference ratio uses only adverts whose value is REF_MIN or more: the saved searches start at
EUR 10,000, so for cheaper models only the dearest examples are seen and their ratio is biased upwards.
"""
import json, os, re, statistics as st, datetime, unicodedata
import tracked, past_offers
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
KM = [10000, 30000, 50000, 70000, 100000, 130000, 170000]
MIN_MODEL, MIN_CAND, MIN_REVIEW = 2, 2, 3
COND = '2.5'          # condition used for every ratio (adverts are mostly better than average cars)
REF_MIN = 15000       # value from which an advert counts for the reference ratio (see docstring)
# Hard limits for every Deal Radar list (user request 28 Dec 2026): no car valued under EUR 10,000 and none with more
# than 100,000 km. The value is the matched model's value at COND (with mileage); for an unmatched advert the asking
# price stands in. Adverts without a stated mileage stay in.
MIN_VALUE, MAX_KM = 10000, 100000
VERIFY_DEV = 0.25     # Carnomics vs Classic-Analytics difference from which a model is listed under verify
AUCTION = re.compile(r'\bauctions?\b|\bauktion|\bveiling|vente aux ench|\basta\b|catawiki|bonhams|'
                     r'\bartcurial|\bdorotheum|\bcoys\b|\bsilverstone auctions|\broute ?66\b', re.I)

PHOTOS = {}           # radar/photos.json: photo check per advert URL (see photos.py)
NOT_MARKET = {'modified', 'special', 'condition_top', 'condition_poor', 'price_off', 'auction', 'wrong_match'}
ADVICE = {}           # radar/advice.json: proposal per car type without a valuation (add / extend / ignore, with the reason)
VERIFIED = {}         # radar/verified.json: market value and proposed Carnomics value per model in both databases (weigh.py)
US_MAKES = {'Buick', 'Chevrolet', 'Pontiac', 'Cadillac', 'Chrysler', 'Dodge', 'Lincoln', 'Oldsmobile', 'Plymouth', 'Mercury', 'AMC'}
IGNORE = re.compile(r'\bhmc\b|\bexcalibur\b|\bacura\b|\btrabant\b.*601|\bvw up\b|\bup!? gti\b|\b935\b.*(dp3|motorsport)|\bcity turbo\b|\bcobra\b.*\bera\b', re.I)   # ignored for good, approved by the user (31 Dec 2026)
REMARKS = {}          # radar/remarks.json: the user's remarks per advert URL or 'cand:make|type' (see remarks.py)
REASON = {'wrong_match': 'wrong model match', 'special': 'special, rarer or stronger version', 'modified': 'modified, restomod or replica',
          'auction': 'auction, no real asking price', 'condition_poor': 'project car or poor condition',
          'condition_top': 'exceptional condition or very low mileage', 'price_off': 'unrealistic asking price',
          'value_wrong': 'Carnomics value looks wrong', 'other': 'other'}

def cond_key(x):
    """Condition at which this advert is valued (30 Dec 2026, user approval): a hand-set condition (overrides.json cond),
    else a condition proposal (conditions.py) of medium/high confidence, or a low one that is worse than the seller
    default (as in the app), else COND. Returned as the key of the table's condition factors ('2', '2.5', ...)."""
    c = x.get('co')
    if not c and x.get('ce'):
        dflt = 2.5 if x.get('sl') == 'private' else (2 if x.get('sl') == 'dealer' else 2.25)
        if x.get('cec') in ('high', 'medium') or (x.get('cec') == 'low' and x['ce'] > dflt): c = x['ce']
    if not c: return COND
    c = round(float(c) * 2) / 2
    return str(int(c)) if c == int(c) else str(c)

def is_project(x):     # condition proposal (conditions.py) of 3.5 or worse with medium/high confidence: no market price
    return (x.get('ce') or 0) >= 3.5 and x.get('cec') in ('high', 'medium', 'low')   # 3.5+ is worse than any default, so also low

def photo_wrong(x):
    """The photo shows another model than the one matched; a verdict given for an earlier match no longer counts."""
    p = PHOTOS.get(x.get('u')) or {}
    return p.get('c') == 'model' and bool(x.get('k')) and (not p.get('k') or p['k'] == x.get('k').rsplit('|', 1)[0])

def is_auction(x):
    if (PHOTOS.get(x.get('u')) or {}).get('a'): return True     # auction branding on the photo
    if (REMARKS.get(x.get('u')) or {}).get('r') == 'auction': return True
    return bool(AUCTION.search(' '.join(str(x.get(k) or '') for k in ('t', 'sn', 'loc'))))

def mf(m, km):
    if km is None: return 1.0
    a = m['mf']
    if km <= KM[0]: return a[0]
    for i in range(1, len(KM)):
        if km <= KM[i]:
            t = (km - KM[i-1]) / (KM[i] - KM[i-1]); return a[i-1] + t * (a[i] - a[i-1])
    return a[-1]

def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

STOPW = set('lhd rhd original restored the and with new top only one of uniek unique sehr guter zustand '
            'top zustand very good condition oldtimer youngtimer h kennzeichen tuv tuev'.split())

def cand_key(x, makes):
    t = x.get('t') or ''
    t = re.sub(r'^(19|20)\d\d\s+', '', t)
    t = re.sub(r'^(Andere|Other|Overig)\s+', '', t)
    mk = x.get('mk'); w0 = (norm(t).split() or [''])[0]
    if mk and w0 != norm(mk).split()[0] and w0.startswith(norm(mk)): mk = None      # 'AC' read from 'Acura'
    mk = mk or next((m for m in makes if (norm(t) + ' ').startswith(norm(m) + ' ')), None) or t.split(' ')[0].capitalize()
    if mk == 'Andere': mk = t.split(' ')[0].capitalize()
    rest = norm(t)[len(norm(mk)):] if norm(t).startswith(norm(mk)) else norm(t)
    toks = [w for w in rest.split() if w not in STOPW and w != norm(mk)
            and not re.fullmatch(r'(19|20)\d\d|\d', w)][:2]
    return mk, ' '.join(toks).upper() if toks else '?'

GAP_HI, GAP_LO = 2.0, 0.5
SPECIAL = ['restomod', 'replica', 'umbau', 'tuning', 'amg', 'alpina', 'brabus', 'cosworth', 'evo', 'turbo', 'limited',
           'edition', 'm roadster', 'm coupe', 'competition', 'clubsport', 'rs', 'gti', 'v12', 'carrera']

def gap_reasons(x, m, dev):
    """Possible reasons, read from the advert, why its asking price is far from the Carnomics value."""
    r, t = [], x.get('t') or ''
    rm = REMARKS.get(x.get('u')) or {}
    if rm.get('r') or rm.get('t'):
        r.append('your remark: ' + ' – '.join(v for v in (REASON.get(rm.get('r'), ''), rm.get('t', '')) if v))
    nt, nmd = norm(t), norm(m['md'])
    ys = [int(v) for v in re.findall(r'(?:19|20)\d\d', m['y'])]
    if x.get('y') and ys and not (min(ys) <= x['y'] <= max(ys)):
        r.append(f"build year {x['y']} is outside the matched model's years ({m['y']})")
    rest = [w for w in nt.split() if w not in norm(m['mk']).split() and not re.fullmatch(r'(19|20)\d\d', w)]
    mdt = nmd.split()
    if rest and not any(w in mdt for w in rest) and not any(len(t) >= 2 and t in w for t in mdt for w in rest):
        r.append(f"none of the title words appear in the matched model name ({m['md']}): check the model match")
    elif len(rest) <= 1 or (len(rest) < len(mdt) and all(w in mdt for w in rest)):
        r.append(f"the advert title only names the model family (\u201c{t.strip()}\u201d), so the car may be a rarer or "
                 f"stronger version than the matched {m['md']}")
    odd = [w for w in rest if re.search(r'\d', w) and re.search(r'[a-z]', w) and w not in nmd.split()]
    if odd:
        r.append(f"the title mentions \u201c{odd[0].upper()}\u201d, which is not in the matched model name ({m['md']})")
    kws = [k for k in SPECIAL if re.search(r'\b' + k + r'\b', nt) and not re.search(r'\b' + k + r'\b', nmd)]
    if kws and dev >= GAP_HI:
        r.append(f"the title mentions \u201c{kws[0]}\u201d: a special, faster or modified version is worth more")
    ph = PHOTOS.get(x.get('u')) or {}
    if ph.get('c') == 'special':
        r.append('photo check: ' + ph.get('n', 'special or modified version'))
    if x.get('cf') == 'medium':
        r.append('the model match is uncertain')
    if x.get('km') is None:
        r.append('no mileage given, so no mileage correction')
    elif x['km'] < 10000 and dev >= GAP_HI:
        r.append(f"very low mileage ({x['km']:,} km): collectors pay a premium")
    if x.get('rg'):
        r.append('the advert gives a price range; the midpoint is used')
    if GAP_HI <= dev < 3.5 and x.get('_v', REF_MIN) < REF_MIN:
        r.append('the value is low compared with the \u20ac10,000 lower limit of the saved searches: cheaper examples '
                 'of this model are not seen, so the adverts seen are the upper end of the market')
    if x.get('src') == 'Classic Driver' and dev >= GAP_HI:
        r.append('Classic Driver is a premium dealer platform: cars there are often in top condition (1\u20132) and priced accordingly')
    if dev <= GAP_LO:
        r.append('price far below value: possibly matched to a more expensive model, or a project car needing work')
    if not r:
        r.append('no clear cause in the advert: check the advert itself; the Carnomics base value may be low for this model')
    return r

def main():
    global PHOTOS, REMARKS
    try: PHOTOS = json.load(open(os.path.join(HERE, 'photos.json')))
    except Exception: PHOTOS = {}
    try: REMARKS = json.load(open(os.path.join(HERE, 'remarks.json')))
    except Exception: REMARKS = {}
    global VERIFIED
    try: VERIFIED = json.load(open(os.path.join(HERE, 'verified.json')))
    except Exception: VERIFIED = {}
    global ADVICE
    try: ADVICE = json.load(open(os.path.join(HERE, 'advice.json')))
    except Exception: ADVICE = {}
    T = json.load(open(os.path.join(HERE, 'table.json')))
    tab = {r['mk'] + '|' + r['md'] + '|' + r['y'] + '|' + str(r['b']): r for r in T}
    makes = sorted({r['mk'] for r in T}, key=len, reverse=True)
    H = [x for x in json.load(open(os.path.join(HERE, 'history.json')))['listings'] if not x.get('dup')]   # same car seen twice: counted once
    rows, n_auc, n_lim, n_adj = [], 0, 0, 0
    for x in H:
        if (x.get('y') or 0) > 2005: continue           # modern cars from the searches for tracked models (tracked.py): reported separately
        if is_auction(x):
            n_auc += 1; continue
        if photo_wrong(x) or (REMARKS.get(x.get('u')) or {}).get('r') == 'wrong_match':
            continue                                    # photo shows a different model: match is wrong, leave out
        rmx = REMARKS.get(x.get('u')) or {}
        if rmx.get('x') or rmx.get('nm') or rmx.get('r') in NOT_MARKET or x.get('co') or is_project(x):
            continue                                    # the user's remark says this advert is no market price (restomod, RHD, special, top condition, ...)
        m = tab.get(x.get('k')) if x.get('k') and x.get('cf') != 'low' else None
        ck = cond_key(x)
        f25 = m['b'] * m['cf'][COND] * mf(m, x.get('km')) if m else None             # value at COND: for the value floor
        f3 = m['b'] * m['cf'][ck] * mf(m, x.get('km')) if m else None                # value at this car's own condition
        if (x.get('km') is not None and x['km'] > MAX_KM) or (f25 if f25 else x['p']) < MIN_VALUE:
            n_lim += 1; continue                        # outside the radar's limits
        if f3: x = dict(x, _v=f3)
        rows.append((x, m, f3))
    n_adj = sum(1 for x, m, f3 in rows if m and cond_key(x) != COND)   # adverts valued at their own (known) condition
    allq = [x['p'] / f3 for x, m, f3 in rows if f3]
    refq = [x['p'] / f3 for x, m, f3 in rows if f3 and f3 >= REF_MIN]
    caq = [x['p'] / f3 for x, m, f3 in rows if f3 and f3 >= REF_MIN and m['ca']]
    cnq = [x['p'] / f3 for x, m, f3 in rows if f3 and f3 >= REF_MIN and not m['ca']]
    gq = st.median(refq) if len(refq) >= 10 else (st.median(allq) if allq else None)
    gca = st.median(caq) if len(caq) >= 10 else gq
    models = {}
    for x, m, f3 in rows:
        if not m: continue
        g = models.setdefault(x['k'], {'mk': m['mk'], 'md': m['md'], 'y': m['y'], 'ca': m['ca'], 'b': m['b'],
                                       'p': [], 'km': [], 'q': [], 'qr': [], 'src': {}, 'yrs': [], 'vca': [], 'vcn': []})
        g['p'].append(x['p']); g['q'].append(x['p'] / f3); g['yrs'].append(x.get('y'))
        # value of this advert in each database at its own condition (with mileage), when that database has a confident match
        g['vca' if m['ca'] else 'vcn'].append(f3)           # one value per car: Classic-Analytics when it has the car, else Carnomics
        if f3 >= REF_MIN: g['qr'].append(x['p'] / f3)
        if x.get('km') is not None: g['km'].append(x['km'])
        g['src'][x['src']] = g['src'].get(x['src'], 0) + 1
    out_models, review = [], []
    for k, g in models.items():
        n = len(g['p'])
        if n < MIN_MODEL: continue
        rec = {'k': k, 'mk': g['mk'], 'md': g['md'], 'y': g['y'], 'ca': g['ca'], 'n': n,
               'med': round(st.median(g['p'])), 'p25': round(q(g['p'], .25)), 'p75': round(q(g['p'], .75)),
               'min': min(g['p']), 'max': max(g['p']), 'avg': round(st.mean(g['p'])),
               'vca': round(st.median(g['vca'])) if g['vca'] else None, 'vcn': round(st.median(g['vcn'])) if g['vcn'] else None,
               'km': round(st.median(g['km'])) if g['km'] else None,
               'ratio': round(st.median(g['q']), 2), 'src': g['src'],
               'yr': [min(v for v in g['yrs'] if v), max(v for v in g['yrs'] if v)] if any(g['yrs']) else None}
        out_models.append(rec)
        # review: Carnomics-db rows only, enough adverts above REF_MIN, asking/value far from the
        # Classic-Analytics reference ratio (so the check does not lean on Carnomics values themselves)
        if not g['ca'] and len(g['qr']) >= MIN_REVIEW and gca:
            dev = st.median(g['qr']) / gca
            if dev > 1.3 or dev < 0.77:
                review.append({'k': k, 'mk': g['mk'], 'md': g['md'], 'y': g['y'], 'n': len(g['qr']), 'base': g['b'],
                               'implied_base': round(g['b'] * dev / 100) * 100, 'dev': round(dev, 2)})
    out_models.sort(key=lambda r: (-r['n'], r['mk'], r['md']))
    cands = {}
    for x, m, f3 in rows:
        if m or x.get('k') or x.get('gone') or x.get('v'): continue     # only adverts still online without a valuation
        if IGNORE.search(x.get('t') or ''): continue
        mk, md = cand_key(x, makes)
        g = cands.setdefault((mk, md), {'mk': mk, 'md': md, 'p': [], 'yrs': [], 'km': [], 'ex': []})
        g['p'].append(x['p']); g['yrs'].append(x.get('y'))
        if x.get('km') is not None: g['km'].append(x['km'])
        if len(g['ex']) < 4: g['ex'].append({'t': x.get('t'), 'u': x.get('u'), 'p': x['p'], 'src': x['src'], 'y': x.get('y'), 'km': x.get('km'), 'nv': x.get('nv'), 'ph': (PHOTOS.get(x.get('u')) or {}).get('n')})
    out_c = []
    for g in cands.values():
        rm = REMARKS.get('cand:' + g['mk'] + '|' + g['md']) or {}
        if rm.get('r') == 'irrelevant' or rm.get('resolved'): continue   # marked not relevant, or the user's remark has been dealt with
        if g['mk'] in US_MAKES: continue        # US cars are not added to Carnomics (user remarks, 30 Dec 2026)
        n = len(g['p']); med = st.median(g['p'])
        out_c.append({'mk': g['mk'], 'md': g['md'], 'n': n, 'med': round(med),
                      'p25': round(q(g['p'], .25)), 'p75': round(q(g['p'], .75)),
                      'yr': [min(v for v in g['yrs'] if v), max(v for v in g['yrs'] if v)] if any(g['yrs']) else None,
                      'km': round(st.median(g['km'])) if g['km'] else None,
                      'est': round(med / gq / 100) * 100 if gq else None, 'ex': g['ex'],
                      'ready': n >= MIN_CAND or rm.get('r') == 'add', 'req': rm.get('r') == 'add', 'adv': ADVICE.get('cand:' + g['mk'] + '|' + g['md'])})
    out_c.sort(key=lambda r: (-r['n'], r['mk']))
    gaps = []
    for x, m, f3 in rows:
        if not f3 or not gq: continue
        dev = x['p'] / f3 / gq
        if (REMARKS.get(x.get('u')) or {}).get('resolved'): continue   # the user's remark on this gap has been dealt with
        if dev >= GAP_HI or dev <= GAP_LO:
            gaps.append({'t': x.get('t'), 'u': x.get('u'), 'src': x['src'], 'p': x['p'], 'y': x.get('y'),
                         'mk': m['mk'], 'md': m['md'], 'my': m['y'], 'val25': round(f3), 'ratio': round(x['p'] / f3, 2),
                         'dev': round(dev, 1), 'why': gap_reasons(x, m, dev)})
    gaps.sort(key=lambda g: -g['dev'])
    # verify: every Carnomics model that Classic-Analytics also has (samecar.partner), compared in condition 2 at 70,000 km. The app shows
    # the Classic-Analytics value for these cars; the difference shows where the Carnomics database itself can be improved.
    import samecar
    ca_rows = [r for r in T if r['ca']]; cnt = {}
    for x in H:
        if x.get('v') == 'CA' and not x.get('gone'): cnt[x['k']] = cnt.get(x['k'], 0) + 1
    verify = []; ratios = []; checks = {}
    for c in T:
        a = None if c['ca'] else samecar.partner(c, ca_rows)
        if not a: continue
        vc, va = c['b'] * c['cf']['2'], a['b'] * a['cf']['2']; ratios.append(vc / va)
        verify.append({'mk': c['mk'], 'md': c['md'], 'y': c['y'], 'base': c['b'], 'ca_model': a['md'] + ' (' + a['y'] + ')', 'vcn': round(vc), 'vca': round(va), 'ratio': round(vc / va, 2),
                       'implied_base': round(c['b'] * va / vc / 100) * 100, 'n': cnt.get(a['mk'] + '|' + a['md'] + '|' + a['y'] + '|' + str(a['b']), 0), 'same': True})
        key = c['mk'] + '|' + c['md'] + '|' + c['y']; ck = VERIFIED.get(key) or {'rel': 'none', 'use': 'CA'}; use = ck['use']; m = ck.get('m')
        # e: what the app says under the value of an advert; f = factor on the value used, for a cautious 'Strong deal'
        used = vc if use == 'CN' else va; low = min(vc, va) if ck['rel'] == 'none' else min(ck['p'], va) if use == 'CA' and m else used
        if ck['rel'] in ('high', 'medium') and use == 'CA': low = used
        e = {'r': ck['rel'], 'cn': round(vc), 'ca': round(va), 'f': round(min(1, low / used), 3)}
        e.update({z: ck[z] for z in ('m', 'lo', 'hi', 'p', 'na', 'ns', 'why') if ck.get(z)})
        if m: e['dev'] = round(va / m - 1, 3)
        if ck.get('note'): e['e'] = 1
        checks[key] = e; ak = a['mk'] + '|' + a['md'] + '|' + a['y']; order = ('none', 'low', 'medium', 'high')
        if ak not in checks or order.index(checks[ak]['r']) < order.index(e['r']): checks[ak] = e
        verify[-1].update({'use': use, 'chk': {z: e[z] for z in ('r', 'm', 'lo', 'hi', 'p', 'na', 'ns', 'why', 'e') if z in e}, 'dev': e.get('dev')})
    verify.sort(key=lambda v: (-abs(v['dev'] or 0), v['mk'], v['md']))
    pairs = {'n': len(verify), 'med': round(st.median(ratios), 2) if ratios else None, 'within10': sum(abs(r - 1) <= 0.10 for r in ratios), 'over20': sum(abs(r - 1) >= 0.20 for r in ratios)}
    # models that only Carnomics has, checked against the EU market (cn_check.py); proposals, nothing is applied by itself
    try: CNM = json.load(open(os.path.join(HERE, 'cn_market.json')))
    except Exception: CNM = {}
    cnt2 = {}; cnonly = []; byk = {c['mk'] + '|' + c['md'] + '|' + c['y']: c for c in T if not c['ca']}
    for x in H:
        if x.get('v') == 'CN' and not x.get('gone'): cnt2[x['i']] = cnt2.get(x['i'], 0) + 1
    for k, e in CNM.items():
        c = byk.get(k)
        if not c or e['rel'] == 'none' and not cnt2.get(c['i']): continue
        cnonly.append({'mk': c['mk'], 'md': c['md'], 'y': c['y'], 'vcn': round(c['b'] * c['cf']['2']), 'adv': cnt2.get(c['i'], 0), **{z: e[z] for z in ('n', 'q1', 'q3', 'm', 'p', 'dev', 'rel', 'why') if e.get(z) is not None and not (e['rel'] == 'none' and z in ('m', 'p', 'dev'))}})
        if cnonly[-1].get('m'): cnonly[-1]['dev'] = round(cnonly[-1]['m'] / cnonly[-1]['vcn'] - 1, 3)      # against the value of today: an accepted proposal drops out
    cnonly.sort(key=lambda v: (-abs(v.get('dev') or 0), v['mk'], v['md']))
    srcs = {}
    for x, m, f3 in rows:
        s = srcs.setdefault(x['src'], {'n': 0, 'q': []}); s['n'] += 1
        if f3: s['q'].append(x['p'] / f3)
    out_s = {}
    for k, v in srcs.items():
        ratio = round(st.median(v['q']), 2) if v['q'] else None
        out_s[k] = {'n': v['n'], 'ratio': ratio, 'gaps': sum(1 for g in gaps if g['src'] == k),
                    'flag': bool(ratio and gq and (ratio / gq > 1.3 or ratio / gq < 0.77))}
    # adverts found gone (sold or removed, radar/status.py): days online and the asking/value ratio of those gone
    # within 30 days, which probably sold close to their asking price
    def days_on(x):
        try: return (datetime.date.fromisoformat(x['gone']) - datetime.date.fromisoformat(x.get('first') or x['gone'])).days
        except Exception: return None
    gone_all = [x for x in H if x.get('gone')]
    gone_rows = [(x, f3, days_on(x)) for x, m, f3 in rows if x.get('gone')]
    q30 = [x['p'] / f3 for x, f3, d in gone_rows if f3 and d is not None and d <= 30]
    dd = [d for x, f3, d in gone_rows if d is not None]
    live_q = [x['p'] / f3 for x, m, f3 in rows if f3 and not x.get('gone')]
    gone = {'n': len(gone_all), 'n_rows': len(gone_rows), 'days_med': round(st.median(dd)) if dd else None,
            'n30': len(q30), 'ratio30': round(st.median(q30), 2) if q30 else None,
            'ratio_gone': round(st.median([x['p'] / f3 for x, f3, d in gone_rows if f3]), 2) if any(f3 for x, f3, d in gone_rows) else None,
            'ratio_online': round(st.median(live_q), 2) if live_q else None}
    def no_price(x):
        rm = REMARKS.get(x.get('u')) or {}
        return is_auction(x) or photo_wrong(x) or is_project(x) or bool(rm.get('x') or rm.get('nm')) or rm.get('r') in NOT_MARKET or (PHOTOS.get(x.get('u')) or {}).get('c') == 'special'
    res = {'updated': datetime.date.today().strftime('%d %b %Y'), 'adverts': len(H), 'gone': gone,
           'matched': sum(1 for r in rows if r[1]), 'ratio_all': round(gq, 2) if gq else None, 'cond': COND, 'cond_adjusted': n_adj,
           'ref_min': REF_MIN, 'n_ref': len(refq), 'auctions': n_auc, 'limits': {'min_value': MIN_VALUE, 'max_km': MAX_KM, 'left_out': n_lim},
           'ratio_raw': round(st.median(allq), 2) if allq else None,
           'ratio_ca': round(st.median(caq), 2) if caq else None, 'ratio_cn': round(st.median(cnq), 2) if cnq else None,
           'sources': out_s, 'models': out_models, 'candidates': out_c, 'gaps': gaps, 'review': review, 'verify': verify, 'checks': checks, 'cnonly': cnonly, 'pairs': pairs, 'values': {k: sum(1 for x in H if not x.get('gone') and x.get('v') == k) for k in ('CA', 'CN')}, 'hist': past_offers.build(H, T, no_price), 'tracked': tracked.build(H, T)}
    json.dump(res, open(os.path.join(ROOT, 'market.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"adverts {len(H)}, models with {MIN_MODEL}+ adverts {len(out_models)}, "
          f"candidate types {len(out_c)}, price gaps {len(gaps)}, review {len(review)}, verify {len(verify)}, "
          f"auctions left out {n_auc}, outside limits (value < {MIN_VALUE}, km > {MAX_KM}) {n_lim}, remarks {len(REMARKS)}, photo checks {len(PHOTOS)} ({sum(1 for v in PHOTOS.values() if v.get('c') == 'model')} different model), asking/value at own condition ({n_adj} adjusted, others {COND}) {res['ratio_all']} "
          f"(Classic-Analytics {res['ratio_ca']}, Carnomics {res['ratio_cn']}, all values {res['ratio_raw']}); "
          f"gone {gone['n']} (in ratios {gone['n_rows']}, median days online {gone['days_med']}, gone within 30 days {gone['n30']} at {gone['ratio30']}x value)")

if __name__ == '__main__':
    main()
