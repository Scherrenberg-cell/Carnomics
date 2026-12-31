"""Is this really the same car? (user's request, 31 Dec 2026)

The Deal Radar shows one value per advert: Classic-Analytics when it has the car, else Carnomics, else none (the advert then goes to
the list of cars without a value). That only works when a match is certain, so every match is checked here:
  fits(advert text, year, info, row) -> None when the row fits the advert, else the reason why not
  same(row1, row2)                   -> True when a Carnomics and a Classic-Analytics row describe the same car
"""
import re, unicodedata

def norm(s): return unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()

# words that make it another car: when one side has it, the other side must have it too
VAR = {
    'turbo': r'(?<!bi-)(?<!bi )\bturbo\b|\bt5\b|\b1[.,]8 ?-?t\b|\baudi tt.*\b1[.,]8', 'biturbo': r'\bbi ?-?turbo\b', 'gti': r'\bgti(-?r)?\b', 'amg': r'\bamg\b', 'alpina': r'\balpina\b', 'cosworth': r'\bcosworth\b|\bcoswor|2[.,][35][ /-]*16', 'gtr': r'\bgt ?-?r\b', 'volvo r': r'\bvolvo.*\b([vs]\d0|850) ?-?r\b|\bvolvo.*\b2[.,]5 ?r\b',
    'integrale': r'\bintegral[es]\b', 'evo': r'\bevo\b|evoluzione|evolution', 'rallye': r'\brall(y|ye)\b', 'g60': r'\bg60\b', 'g40': r'\bg40\b', 'vr6': r'\bvr6\b', 'r32g': r'\bgolf.*\br32\b',
    'abarth': r'\babarth\b', 'speedster': r'\bspeedster\b', 'gt3': r'\bgt3\b', 'gt2': r'\bgt2\b', 'rs': r'\brs ?[2-7]?\b', 'cup': r'\bcup\b', 'harlekin': r'\bharlekin\b',
    '4x4': r'\b4 ?x ?4\b', 'ix': r'\b3\d\d ?-?i?xi?\b', '4matic': r'\b4 ?-?matic\b', '16v': r'\b(16 ?v|mi ?-?16)\b', 'scala': r'\bscala\b', 'baur': r'\bbaur\b', 'bertone': r'\bbertone\b',
    'volumex': r'\bvolumex\b', '5.0': r'\bslc 5[.,]0\b', 'type r': r'\btype ?-?r\b', 'xkr': r'\bxk ?-?r\b', 'xjr': r'\bxj ?-?r\b', 'v12': r'\bv ?12\b|\bxj ?-?12\b|double ?-?six', 'diesel': r'\b(gt)?d\b|\btdi?\b|diesel',
    'mroadster': r'\b(z3 ?m|bmw m ?-?(roadster|coupe))\b', 'm3': r'\bm ?3\b', 'm5': r'\bm ?5\b', 'm6': r'\bm ?6\b', 'csl': r'\bcsl\b', 'is': r'\b3\d\d ?is\b', '4s': r'\b4s\b', 'gts': r'\bgts\b', 'gtb': r'\bgtb\b',
    '2+2': r'\b2 ?\+ ?2\b', 'sahara': r'\bsahara\b', 'charleston': r'\bcharleston\b', 's2': r'\baudi.*\bs2\b', 's3': r'\bs3\b', 's4': r'\baudi.*\bs4\b', 's6': r'\baudi.*\bs6\b', 'slt': r'\blightweight\b',
    'gtir': r'\bgti ?-?r\b', 'type2': r'\bpickup\b', 'xjsc': r'\bxj ?-?sc\b', 'x19': r'\bx ?1 ?/ ?9\b', 'elise240': r'\belise.*\b240\b'}
# these may be missing in the row (the row is the only version, or the word is not in the name) -> no reason to refuse on the advert's side
SOFT_AD = {'16v', 'diesel', 'v12', '4x4', 'cup', 'bertone', '2+2', 'gts', 'gtb', 'rs', 'baur', 'turbo'}
BODY = {'open': r'\b(cabrio(let)?s?|convertible|roadster|spider|spyder|volante|softtop|soft-top|dhc|cabriolimousine)\b', 'targa': r'\btarga\b',
        'estate': r'\b(estate|touring|avant|kombi|break|wagon|sw|caravan|turnier|t-modell|\d{3} ?te)\b', 'coupe': r'\b(coupe|\d{3} ?ce|\d{3} ?ci|clk|sec|slc)\b', 'sedan': r'\b(saloon|sedan|limousine|berlina|lim)\b'}
# chassis codes and generation names
CODE = {'Mercedes-Benz': r'\b[wrcsa] ?-?(1[0-4]\d|2[0-3]\d)\b|\((1[0-4]\d|2[0-3]\d)\)|\b(1(07|13|16|23|24|26|29|40|70)|2(02|03|08|09|10|11|15|19|20|30))\b(?! ?(ps|pk|cv|km|hp|kw|d\b))', 'BMW': r'\b[efg] ?\d\d\b', 'Porsche': r'\b(964|993|996|997|991|986|987)\b',
        'Volkswagen': r'\b(?:golf|scirocco|polo|mk|jetta|corrado) ?-?(?:mk ?)?(1|2|3|4|5|6|7|i|ii|iii|iv|v|vi|vii)\b(?![.,]\d)', 'Mazda': r'\b(na|nb|nc|nd|fb|fc|fd)\b', 'Nissan': r'\b(z31|z32|r32|r33|r34)\b',
        'Audi': r'\bb[2-9]\b|\bc[3-7]\b|\b8[lnp]\b|\bd2\b', 'Jaguar': r'\b(xj40|x300|x308|x350)\b'}
ROMAN = {'i': '1', 'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7'}
MB_SUF = 'sel|sec|slc|slk|sls|sl|se|ge|gd|te|ce|cd|td|clk|cls|cl|ml|coupe|c|d|e|s|g'

def codes(t, mk):
    p = CODE.get(mk)
    if not p: return set()
    out = set()
    for m in re.finditer(p, t):
        if mk == 'Volkswagen': g = m.group(1); out.add(ROMAN.get(g, g))
        elif mk in ('Mercedes-Benz', 'Porsche'): out.add(re.sub(r'\D', '', m.group(0)))
        else: out.add(re.sub(r'[^a-z0-9]', '', m.group(0)))
    if mk == 'Mercedes-Benz': out = {c for c in out if len(c) == 3 and c not in ('190', '200', '220', '230', '240', '250', '280', '300')} | ({'201'} if '190' in t and '201' in t else set())
    return out

def show(D): return ' / '.join(sorted({(n + ' ' + z.upper()).strip() for n, z in D if z or len(D) == 1})) or 'other type'
def drop(D): return {(n, z) for n, z in D if z or not any(m == n and y for m, y in D)}   # '325 ... 325Ci' is a 325Ci
def desig(t, mk):
    """The model designation: {(number, suffix)} for Mercedes and BMW, plain numbers for Porsche, Ferrari, Audi ..."""
    t = re.sub(r'\b\d+[.,]\d+\b', ' ', t)
    if mk == 'Mercedes-Benz':
        t = re.sub(r'\b200-500\b', ' ', t); t = re.sub(r'\b(clk|slk|sl|cl|s|e|c)[- ]?(?:klasse|class)\b[a-z -]{0,12}?(?= ?\d{2,3}\b)', r'\1 ', t); t = re.sub(r'(\d{3} ?ce)-?24\b', r'\1', t)
        t = re.sub(r'\b[wrcsa] ?-?(1[0-4]\d|2[0-3]\d)\b|\(\d{3}\)', ' ', t); out = set()
        for m in re.finditer(r'\b(?:(sel|sec|slc|slk|sls|sl|se|clk|cls|cl|ml|c|e|s|g)[ -]*)?(\d{2,3})[ -]*(?:(' + MB_SUF + r')\b)?', t):
            n = m.group(2)
            if n not in ('160', '180', '190', '200', '220', '230', '240', '250', '260', '280', '300', '320', '350', '380', '400', '420', '430', '450', '500', '560', '600', '32', '36', '43', '50', '55', '60', '63', '65'): continue
            s = {m.group(3)} if m.group(3) and m.group(1) in (None, 's', 'e', 'c', 'g') else {x for x in (m.group(1), m.group(3)) if x}
            out.add((n, ''.join(sorted(s))))
        return drop(out)
    if mk == 'BMW':
        return drop({(m.group(1), (m.group(2) or '').replace('ia', 'i')) for m in re.finditer(r'\bm?([3-8][1-5]\d|1600|2002)[ -]*(csi|cis|ci|is|ix|xi|ti|tds|td|il|ia|i|d|e)?\b', t)})
    if mk in ('Porsche',): return {(n, '') for n in re.findall(r'\b(356|911|912|914|924|928|944|959|968|935|918)\b', t)}
    if mk in ('Ferrari', 'Peugeot', 'Alfa Romeo', 'Saab', 'Volvo', 'Maserati', 'Fiat', 'Audi', 'Rover', 'Mazda', 'McLaren', 'Lotus', 'Lancia'):
        return {(re.sub(r'\D', '', n), '') for n in re.findall(r'\b[fvs]?-?\d{2,4}\b', t) if not re.fullmatch(r'(19|20)\d\d', n) or (mk == 'Rover' and n == '2000')}
    return set()

def litre(t):
    """engine size in the text, in litres"""
    t = re.sub(r'\b(\d)[.,](\d{3}) ?(cc|ccm|cm3)\b', r'\1\2 cc', t)
    m = re.search(r'\b(\d{3,4}) ?(cc|ccm|cm3|cm)\b', t)
    if m and 400 < int(m.group(1)) < 8500: return int(m.group(1)) / 1000
    for m in re.finditer(r'(?<![\d.,])([0-8])[.,](\d)(?![\d.,])(?! ?(km|km/h|hand|eig|bar|sec))', t): 
        v = float(m.group(1) + '.' + m.group(2))
        if 0.5 <= v <= 8.4: return v
    return None

def years(y):
    v = [int(a) for a in re.findall(r'(?:19|20)\d\d', y or '')]
    return (min(v), max(v) if len(v) > 1 else min(v) + 8) if v else (0, 9999)

GEN = {'e12': (1972, 1981), 'e21': (1975, 1983), 'e28': (1981, 1988), 'e30': (1982, 1994), 'e34': (1988, 1996), 'e36': (1990, 2000), 'e38': (1994, 2001), 'e39': (1995, 2004), 'e46': (1998, 2006),
       '123': (1976, 1986), '116': (1972, 1980), '124': (1984, 1997), '201': (1982, 1993), '107': (1971, 1989), '129': (1989, 2001), '126': (1979, 1991), '964': (1989, 1994), '993': (1993, 1998), '996': (1997, 2005)}
def row_years(r):
    """A row labelled with one year covers its whole generation."""
    v = re.findall(r'(?:19|20)\d\d', r['y'] or '')
    if len(v) == 1:
        for c in codes(norm(r['md']), r['mk']) | {re.sub(r'^w', '', x) for x in re.findall(r'\bw\d{3}\b', norm(r['md']))}:
            if c in GEN: return GEN[c]
    return years(r['y'])
def flags(t): return {k for k, p in VAR.items() if re.search(p, t)}
def body(t):
    for k in ('open', 'targa', 'estate', 'coupe', 'sedan'):
        if re.search(BODY[k], t): return k
    return None

def fits(title, year, info, r, siblings=()):
    """info: dict from the advert page (body, engine, notes). siblings: other rows of the same make and database."""
    mk = r['mk']; info = info or {}
    t = norm(title); t = re.sub(r'\bamg[ -]*(velgen|felgen|wheels|rims|jantes|cerchi|styling|pakket|paket|package|line|look|optik|de)\b', ' ', t); t = re.sub(r'\bm[ -]*(pack|pakket|paket|package|sport|technik)\w*', ' ', t)
    n = norm(mk) + ' ' + norm(r['md']); a, b = row_years(r)
    if mk == 'Lancia': t = t.replace('final edition', 'edizione finale')
    soft = None
    if year and not (a <= year <= b + 1): return f"build year {year} outside {r['y']}"
    if re.search(r'\b(replica|kit ?car|look ?a ?like)\b', t): return 'replica'
    ft, fr = flags(norm(mk) + ' ' + t), flags(n)
    eng = norm(info.get('engine')); be = norm(info.get('body'))
    if not (ft & {'turbo', 'biturbo'}) and 'turbo' in eng: ft.add('turbo')
    for f in fr - ft:
        if f == '16v': soft = '~16V not in the advert'; continue
        if f in ('gtb', 'gts', 'charleston', 'is', 'scala') or f not in ('16v', 'v12', '4x4', 'bertone', 'diesel'): return f"the model is a {f}, the advert does not say so"
    if 'rallye' in fr: ft.discard('g60')
    if 'r32g' in ft: ft.discard('vr6')
    if mk == 'Maserati' and 'evo' not in fr: ft.discard('evo')
    if re.search(r'\b(6|zes|six|sechs) ?-?(cyl|zyl)', t) and re.search(r'v ?12', n): return 'six cylinders against V12'
    for f in ft - fr - SOFT_AD: return f"the advert is a {f}, the model is not"
    if 'turbo' in ft - fr and not fr & {'biturbo', 'volvo r', 'cosworth', 'integrale', 'g60', 'rs', 's2', 's3', 's4', 'evo'}: return 'the advert is a turbo, the model is not'
    if 'rs' in ft - fr and not fr & {'cosworth', 'gt3', 'gt2'}: return 'the advert is an RS, the model is not'
    ct, cr = codes(t, mk), codes(n, mk)
    if ct and cr and not ct & cr: return f"generation {'/'.join(sorted(ct))} against {'/'.join(sorted(cr))}"
    if ct and not cr and mk in ('Mercedes-Benz', 'BMW') and year and year > b: return 'later generation'
    nn = n if mk in ('Mercedes-Benz', 'BMW') else re.sub(r'\([^)]*\)', ' ', n)
    dt, dr = desig(t, mk), desig(nn, mk)
    if mk == 'Alfa Romeo':
        own = {'33', '75', '90', '145', '146', '147', '155', '156', '159', '164', '166'} & set(re.findall(r'\b\d{2,3}\b', t)); g = re.search(r'\bgtv?\b', nn)
        if own and not own & set(re.findall(r'\b\d{2,3}\b', nn)): return 'other Alfa Romeo type'
        if g and not re.search(r'\bgtv?\b', t): return f"'{g.group(0)}' is not in the advert"
    if mk == 'Mercedes-Benz' and any('ge' == z for _, z in dt) and not any('ge' in z for _, z in dr): return 'a G-Class'
    if dr:
        if mk in ('Mercedes-Benz', 'BMW'):
            nt, nr = {x[0] for x in dt}, {x[0] for x in dr}
            if not nt & nr: return f"type {'/'.join(sorted(nr))} is not in the advert"
            okk = False
            for (x, s) in dr:
                for (y, z) in dt:
                    if x != y: continue
                    if mk == 'BMW' and (s.strip('l') == z.strip('l') or z in ('', 'i') and s in ('', 'i') and not (s == 'ci' and body(t + ' ' + be) not in ('coupe', 'open'))): okk = True
                    if mk == 'Mercedes-Benz':
                        q = lambda v: {'': '', 'c': 'ce', 'coupe': 'ce'}.get(v, v)
                        if q(s) == q(z) or (z == '' and s in ('e', '') ) or (s == '' and z == 'e'): okk = True
            if not okk: return f"the advert is a {show(dt)}, not a {show(dr)}"
        elif not {x[0] for x in dt} & {x[0] for x in dr} and mk != 'Porsche': return f"the advert is a {show(dt)}, not a {show(dr)}"
        elif mk == 'Porsche' and dt and not {x[0] for x in dt} & {x[0] for x in dr}: return 'other Porsche type'
    lt = litre(t) or litre(eng)
    ne = litre(n)
    if ne and not lt: soft = f'~engine size not in the advert ({ne:.1f} l model)'
    tol = 0.25 if fr & ft & {'m3'} or (mk == 'Porsche' and 'turbo' in fr & ft) else 0.13
    if lt and r.get('disp') and not (ne and abs(ne - lt) < 0.06) and mk not in ('Rolls-Royce', 'Bentley') and abs(lt - r['disp'] / 1000) > tol: return f"engine {lt:.1f} l against {r['disp'] / 1000:.1f} l"
    kw = re.search(r'\b(\d{2,3}) ?kw\b', t + ' ' + eng)
    if kw and r.get('kw') and abs(int(kw.group(1)) / r['kw'] - 1) > 0.2: return f"{kw.group(1)} kW against {r['kw']:.0f} kW"
    ba, br = body(t) or body(be), body(n)
    if ba and br and ba != br and not ({ba, br} <= {'coupe', 'sedan'} and mk not in ('BMW', 'Mercedes-Benz')): return f"body: {ba} against {br}"
    if ba in ('open', 'estate') and not br and mk in ('Mercedes-Benz', 'BMW') and not re.search(r'\b(sl|slk|z1|z3|z4|z8|slr)\b|\bsl ?\d|\d ?sl\b|slk|roadster|\d ?ci\b|\bm ?3\b', n): return f'the advert is a {ba}, the model does not say so'
    if ba == 'estate' and not br and mk in ('Audi', 'Ford', 'Opel', 'Volkswagen', 'Peugeot'): return 'the advert is an estate'
    if br in ('open', 'estate', 'targa') and not ba and not re.search(r'mr ?-?2', n):
        return f"the model is a {br}, the advert does not say so"
    # words of the model name itself (Barchetta, Montreal, Quattroporte ...) must be in the advert
    words = [w for w in re.findall(r'[a-z]{3,}', re.sub(r'\([^)]*\)', ' ', norm(r['md']))) if w not in NAMEWORDS]
    sq = re.sub(r'[^a-z0-9]', '', t); parts = [x for x in re.findall(r'[a-z]{4,}', t)]
    if mk not in ('Mercedes-Benz',) and not (ct & cr):
        for w in re.findall(r'\b[a-z]{1,3}-?\d{1,3}\b', re.sub(r'\([^)]*\)|\bv ?\d+\b|\b\d ?-?tl\b|\bb\d\b|\be\d\d\b|\bmk ?\d\b|\bs\d\b(?= |$)' if mk not in ('Audi',) else r'\([^)]*\)|\bv ?\d+\b|\bb[2-9]\b|\bc[3-7]\b|\bd2\b', ' ', norm(r['md']))):
            if re.sub('-', '', w) not in sq and not (mk == 'BMW' and w[0] in 'efg') and not (mk == 'Chevrolet' and w[0] == 'c') and not (mk == 'Mini' and w[0] == 'r'): return f"'{w}' is not in the advert"
    miss = [w for w in words if w not in t and w not in sq and not any(w.startswith(x) or x.startswith(w) for x in parts) and not any(re.search(p, w) for p in VAR.values())]
    if miss: return f"'{miss[0]}' is not in the advert"
    if not words and not dr and not (fr & ft) and not re.search(r'[a-z]\d|\d', re.sub(r'\([^)]*\)|\b\d[.,]\d\b|\b\d\dv\b|\bv\d+\b', ' ', norm(r['md']))):
        gen = [w for w in re.findall(r'[a-z]{3,}', re.sub(r'\([^)]*\)', ' ', norm(r['md']))) if w not in ('kat', 'ohne', 'mit')]
        if gen and not any(w[:5] in t for w in gen): return 'the model name is not in the advert'
    if 'turbo' in fr and mk == 'Fiat' and re.search(r'coupe', n) and not re.search(r'coup', t + be): return 'not the Coupe'
    return soft
NAMEWORDS = set('serie series gen mk typ type the kat coupe cabrio cabriolet convertible roadster spider spyder targa touring estate avant limousine saloon sedan berlina kombi glx gle turbo carrera ohne mit und kanister gli scala delorean chrom fb gummi injection sport kabrio overzicht class klasse classic range rover spec cat gullwing edition beetle kafer'.split())

# names that look alike but are other cars (checked by hand, 31 Dec 2026): (Carnomics model, Classic-Analytics model)
SAME = {('SZ', 'S.Z. (ES 30)'), ('RZ', 'R.Z.'), ('Z3 M', 'M Roadster')}          # other name, same car
DIFFERENT = {('Z3 M', 'Z3 M Coupé'), ('Sport Prinz', 'Prinz 4'), ('3200 CS', '3200 S'), ('E9 3.0 CS', '3.0 Si (D-jet.)'), ('Range Rover P38', 'Range Rover'), ('Isabella TS', 'Isabella Coupé'), ('Miura', 'Miura SV'),
             ('Esprit S4s', 'Esprit S4'), ('Xantia Activa V6', 'Xantia Activa 16V'), ('Diablo SV', 'Diablo'), ('Diablo SV', 'Diablo SE 30'), ('Diablo SV', 'Diablo VT'), ('Giulietta Sprint Veloce', 'Giulietta Sprint Veloce S2'),
             ('Gamma Coupe', 'Gamma I.E. Berlina'), ('Countach', 'Countach LP400'), ('Manta A GT/E', 'Manta B GT/E'), ('Vanquish S', 'V12 Vanquish'), ('CX 2400 GTi', 'CX 2000'), ('4/4', '4/4 1600'),
             ('Lancer Evolution V', 'Lancer Evolution VI'), ('Fulvia Coupe', 'Fulvia 1.3 S'), ('Fulvia Coupe', 'Fulvia Sport 1.3')}
def same(c, a):
    """Carnomics row c and Classic-Analytics row a: the same car?"""
    if c['mk'] != a['mk'] and {c['mk'], a['mk']} != {'Land Rover', 'Range Rover'}: return False
    n, m = norm(c['mk']) + ' ' + norm(c['md']), norm(c['mk']) + ' ' + norm(a['md'])
    if (c['md'], a['md']) in DIFFERENT: return False
    if (c['md'], a['md']) in SAME: return True
    (a0, a1), (c0, c1) = row_years(a), row_years(c)
    if (min(a1, c1) - max(a0, c0) + 1) < 0.5 * (min(a1 - a0, c1 - c0) + 1): return False   # half of the shorter production run in common
    if c.get('disp') and a.get('disp') and abs(c['disp'] / a['disp'] - 1) > 0.03: return False
    if c.get('kw') and a.get('kw') and abs(c['kw'] / a['kw'] - 1) > 0.12: return False
    if flags(n) ^ flags(m) - {'16v', 'v12', 'diesel'}: return False
    if {body(n), body(m)} == {'coupe', 'sedan'}: return False
    if (body(n) or 'x') != (body(m) or 'x') and {body(n), body(m)} & {'open', 'estate', 'targa'}: return False
    k1, k2 = codes(n, c['mk']), codes(m, c['mk'])
    if k1 and k2 and not k1 & k2: return False
    d1, d2 = desig(n, c['mk']), desig(m, c['mk'])
    if {x[0] for x in d1} != {x[0] for x in d2} and (d1 or d2): return False
    if c['mk'] in ('Mercedes-Benz', 'BMW') and d1 and d2 and not d1 & d2: return False
    ROM = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9', 'x': '10'}
    num = lambda s: {ROM.get(x, x) for x in re.findall(r'\d+|\b[ivx]{2,4}\b|(?<=evolution )[ivx]+', re.sub(r'\([^)]*\)|\b[wrcefg]\d{2,3}\b|\b\d\d?v\b', ' ', norm(s)))}
    x, z = num(c['md']), num(a['md'])
    if x and z and not x & z: return False
    if ('e-type' in n) != ('e-type' in m) or bool(re.search(r'\be ?-?type', n)) != bool(re.search(r'\be ?-?type', m)): return False
    w = lambda s: {x for x in re.findall(r'[a-z]{3,}', re.sub(r'\([^)]*\)', ' ', norm(s))) if x not in NAMEWORDS}
    return w(c['md']) == w(a['md']) or re.sub(r'[^a-z0-9]', '', norm(c['md'])) == re.sub(r'[^a-z0-9]', '', norm(a['md']))

def tok(r): return set(re.findall(r'[a-z]+|\d+', norm(r['md'])))
def partner(c, CA):
    """The Classic-Analytics row that fits Carnomics row c best, or None."""
    P = [a for a in CA if same(c, a)]
    if not P: return None
    c0, c1 = years(c['y'])
    def rank(a):
        a0, a1 = years(a['y']); ov = (min(a1, c1) - max(a0, c0) + 1) / max(1, max(a1, c1) - min(a0, c0) + 1); t, u = tok(c), tok(a)
        return (round(len(t & u) / len(t | u), 1) + ov, -abs(a['b'] - c['b']))
    return max(P, key=rank)

def closeness(title, info, r):
    """Order of rows that all fit: same body style, engine size and version words first (lower = better)."""
    t = norm(title); n = norm(r['md']); be = norm((info or {}).get('body')); ba = body(t) or body(be); br = body(n)
    lt = litre(t) or litre(norm((info or {}).get('engine')))
    return (0 if ba and ba == br else 1 if not br else 2) + (0 if lt and r.get('disp') and abs(lt - r['disp'] / 1000) < 0.06 else 0.5)
