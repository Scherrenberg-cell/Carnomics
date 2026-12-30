#!/usr/bin/env python3
"""Marktplaats and 2dehands (radar/classifieds.json).

Their alert mails only give the number of new adverts and a link to the saved search. That link opens without signing in,
so the result pages are read in the browser on the user's computer. The widest saved search of each site is used
(from EUR 5,000, build years 1973-2003); the narrower one (EUR 10,000-100,000, 1980-1998) is part of it.

  python3 radar/classifieds.py links          per site the link to open: every advert placed since the last complete reading
  python3 radar/classifieds.py js             the JavaScript that turns a result page into one line per advert
  python3 radar/classifieds.py apply SITE FILE MAIL_DIR full|partial
        SITE: 2dehands or marktplaats. FILE: the lines returned by the JavaScript for all pages:
        path¦title¦price¦year¦mileage¦town¦photo id, plus ¦CC when the town is not in the site's own country.
        Writes MAIL_DIR/SITE_<time>.json, read by update_radar.py like an alert mail. "full" (all pages read) moves the
        date of the last complete reading; "partial" keeps it, so the next run reads the same period again.
Sellers' names are not stored.
"""
import json, os, re, sys, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); STATE = os.path.join(HERE, 'classifieds.json')
SITES = {'2dehands': ('https://www.2dehands.be', 'BE', 'https://images.2dehands.com/api/v1/hz-twh-pro-listing/images/'),
         'marktplaats': ('https://www.marktplaats.nl', 'NL', 'https://images.marktplaats.com/api/v1/hz-mp-pro-listing/images/')}
MIN_YEAR, MAX_YEAR, MIN_PRICE, MAX_PRICE = 1973, 2003, 5000, 200000     # bounds of the saved searches; same price cap as the other sites
JS = r"""await new Promise(r=>setTimeout(r,5000));var Q='a[href*="/v/"]',ID=h=>(h.match(/\/([ma]\d+)-/)||[])[1],m={};[...document.querySelectorAll(Q)].forEach(a=>{var id=ID(a.href);if(!id||m[id])return;var c=a;while(c.parentElement){var s=new Set([...c.parentElement.querySelectorAll(Q)].map(x=>ID(x.href)).filter(Boolean));if(s.size>1)break;c=c.parentElement;}var L=c.innerText.split(/\n+/).map(x=>x.trim()).filter(Boolean);var d=L.findIndex(x=>/^(Vandaag|Gisteren|Eergisteren|\d{1,2} \w{3})/.test(x)),e=d<0?L.length:d;while(e>0&&/zoekertje|Topadvertentie|Dagtopper|Bezoek website/i.test(L[e-1]))e--;var p=L.findIndex(x=>/^€|^(Bieden|Zie omschrijving|Prijs|N\.o\.t\.k|Op aanvraag|Gereserveerd)/.test(x)),y=L.find(x=>/^(19|20)\d\d$/.test(x)),k=L.find(x=>/^[\d.]+ km$/.test(x)),g=[...c.querySelectorAll('img')].map(x=>x.src).filter(x=>/listing\/images/.test(x))[0]||'';m[id]=[a.href.split(/[?#]/)[0].split('/v/')[1],L[p-1],L[p],y||'',k||'',L[e-1],(g.match(/images\/([0-9a-f-]{36})/)||[])[1]||''].join('¦')});var r=Object.values(m);((document.body.innerText.match(/[\d.]+ resultaten/)||[''])[0])+' '+((document.body.innerText.match(/Pagina \d+ van \d+/)||[''])[0])+' n='+r.length+' '+location.href+'\n'+r.join('\n')"""


def load(): return json.load(open(STATE))


def makes():
    T = json.load(open(os.path.join(HERE, 'table.json')))
    return sorted({r['mk'] for r in T} | {'Mini', 'Smart', 'Lincoln', 'Oldsmobile', 'Pontiac', 'Buick', 'Rover', 'Daihatsu', 'Suzuki'}, key=len, reverse=True)


def clean_title(title, path, MK):
    """Titles often lack the make ("Z3 - 2000") or start with something else ("oldtimer BMW E30"): put the make first."""
    import unicodedata
    n = lambda s: re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()).strip()
    t = re.sub(r'\s+', ' ', title).strip(' -!*/|'); nt = n(t)
    nt2 = re.sub(r'^(19|20)\d\d ', '', nt)
    mk = next((m for m in MK if nt2.startswith(n(m) + ' ') or nt2 == n(m)), None)
    if mk: return mk + re.sub(r'^(19|20)\d\d\s+', '', t)[len(mk):]          # the usual spelling of the make
    t = re.sub(r'^(mb|mercedes)\b', 'Mercedes-Benz', t, flags=re.I)
    if t.startswith('Mercedes-Benz'): return t
    inside = next((m for m in MK if len(n(m)) > 2 and re.search(r'\b' + re.escape(n(m)) + r'\b', nt)), None)
    cat = path.split('/')[-2] if '/' in path else ''
    bycat = next((m for m in MK if n(m).replace(' ', '-') == cat), None)
    mk = bycat or inside
    return (mk + ' ' + t) if mk else t


def links():
    for site, v in load().items(): print(site + '\t' + f"{SITES[site][0]}/link/zoekopdrachten/{v['id']}?startDateFrom={v['since']}")


def apply(site, path, mail_dir, how):
    base, home, img = SITES[site]; S = load(); MK = makes(); now = int(time.time() * 1000)
    items, skip, seen = [], {'no price': 0, 'outside bounds': 0, 'unreadable': 0}, set()
    for line in open(path):
        f = [x.strip() for x in line.rstrip('\n').split('¦')]
        if len(f) < 7: continue
        m = re.search(r'/([ma]\d+)-', '/' + f[0])
        if not m: skip['unreadable'] += 1; continue
        if m.group(1) in seen: continue
        seen.add(m.group(1))
        p = re.sub(r',\d\d$', '', re.sub(r'[€\s.]', '', f[2]))
        if not p.isdigit(): skip['no price'] += 1; continue
        if not re.fullmatch(r'(19|20)\d\d', f[3]): skip['unreadable'] += 1; continue
        if not (MIN_YEAR <= int(f[3]) <= MAX_YEAR and MIN_PRICE <= int(p) <= MAX_PRICE): skip['outside bounds'] += 1; continue
        km = re.sub(r'\D', '', f[4]); cc = f[7] if len(f) > 7 and re.fullmatch('[A-Z]{2}', f[7]) else home
        town = re.sub(r'\s*(\+|\().*$', '', f[5]).strip()
        pth = f[0] if f[0].startswith('auto-s/') else 'auto-s/' + f[0]
        items.append({'site': site, 'msg': site, 'date': datetime.date.today().isoformat(), 'title': clean_title(f[1], pth, MK), 'price': int(p),
                      'reg_m': None, 'year': int(f[3]), 'km': int(km) if km else None, 'kw': None, 'url': f'{base}/v/{pth}',
                      'img': img + f[6] + '?rule=ecg_mp_eps$_85' if f[6] else None, 'similar': False, 'loc': cc + ' ' + town, 'seller': None,
                      'pricedrop': False, 'range': False, 'extra': {'fu': 'Petrol'}})
    os.makedirs(mail_dir, exist_ok=True)
    json.dump({'id': f'{site}-{now}', 'sender': site, 'subject': 'saved search', 'date': datetime.date.today().isoformat(), 'items': items},
              open(os.path.join(mail_dir, f'{site}_{now}.json'), 'w'), ensure_ascii=False)
    if how == 'full': S[site]['since'] = now - 6 * 3600 * 1000            # some overlap; the radar deduplicates
    json.dump(S, open(STATE, 'w'), indent=1)
    print(f'{site}: {len(items)} adverts for update_radar.py; left out: {skip}')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['links']: links()
    elif a[:1] == ['js']: print(JS)
    elif len(a) == 5 and a[0] == 'apply' and a[1] in SITES and a[4] in ('full', 'partial'): apply(*a[1:])
    else: print(__doc__)
