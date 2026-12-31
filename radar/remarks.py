"""Remarks from the Deal Radar, sent by email from the app (subject starts with "[Carnomics comment]").

  python3 radar/remarks.py MAIL_DIR

MAIL_DIR holds saved Gmail messages (JSON with id, date, plaintextBody and/or htmlBody). Each mail holds one or more
blocks separated by a line "----"; a block has a line "Key: <advert URL or cand:make|type>", optionally
"Reason: <label> [code]" and "Comment (<date>): <text>". The newest remark per key is kept in radar/remarks.json:
  {key: {"r": code, "t": text, "d": date, "m": mail id}}
A remark on a proposal (tab 'Carnomics vs Classic-Analytics') can have a line "Decision: accept|reject|undo EUR <value>", stored as dec and p.
The text is data written by the user; it is shown in the app and used by analysis.py only through the reason code:
  adverts:   wrong_match, auction -> left out of the ratios; other codes -> shown as a reason with the advert
  car types: irrelevant -> hidden from "Not in Carnomics database yet"; add -> marked as requested
"""
import json, os, re, sys, glob, html, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'remarks.json')
AD = {'wrong_match', 'special', 'modified', 'auction', 'condition_poor', 'condition_top', 'price_off', 'value_wrong', 'other'}
CAND = {'add', 'existing', 'irrelevant', 'grouping', 'other'}
VAR = {'same', 'different', 'special', 'value_wrong', 'other'}   # 'var:' keys: the 'Different variant?' tab

def text_of(m):
    t = m.get('plaintextBody') or ''
    if not t.strip() or t.lstrip().startswith('<'):
        h = m.get('htmlBody') or ''
        h = re.sub(r'(?i)<br\s*/?>|</p>|</div>', '\n', h)
        t = html.unescape(re.sub(r'<[^>]+>', '', h))
    return t.replace('\r', '')

def blocks(t):
    for b in re.split(r'\n\s*-{4,}\s*\n', t):
        k = re.search(r'^\s*Key:\s*(\S.*?)\s*$', b, re.M)
        if not k: continue
        key = k.group(1).strip()
        r = re.search(r'^\s*Reason:.*\[([a-z_]+)\]\s*$', b, re.M)
        c = re.search(r'^\s*Comment(?:\s*\(([\d-]+)\))?:\s*(.*)$', b, re.M | re.S)
        code = r.group(1) if r else ''
        ok = CAND if key.startswith('cand:') else VAR if key.startswith('var:') else AD
        if code and code not in ok: code = 'other'
        txt = (c.group(2).strip() if c else '')
        txt = re.split(r'\n\s*\n', txt)[0].strip()          # stop at the first blank line (signatures, quoted text)
        if txt == '-': txt = ''
        d = re.search(r'^\s*Decision:\s*(accept|reject|undo)\s+EUR\s+([\d.,]+)\s*$', b, re.M) if key.startswith('var:') else None
        yield key, code, txt[:400], (c.group(1) if c and c.group(1) else None), ((d.group(1), int(re.sub(r'\D', '', d.group(2)))) if d else None)

REMOVE = re.compile(r"\b(please|pls)\b.{0,12}\b(remove|ignore|delete)\b|\b(verwijder|negeer|weglaten|graag weg)", re.I)

def simple(R, key):
    """Requests that need no judgement are carried out at once (31 Dec 2026: remarks were stored but nobody acted on them)."""
    v = R[key]; txt = v.get('t') or ''; day = datetime.date.today().strftime('%d %b %Y')
    ask = bool(REMOVE.search(txt)) and len(txt) < 200 and not re.search(r'\bif\b|\bvalue\b|\bwaarde\b|\bmatch', txt, re.I)
    if v.get('dec') == 'reject' and not txt: v['resolved'] = f'proposal rejected, value kept ({day})'
    elif key.startswith('http') and (ask or v['r'] == 'auction'):
        v['x'] = True; v['resolved'] = f'removed from the Deal Radar ({day})'
    elif key.startswith('cand:') and (ask or v['r'] == 'irrelevant'):
        v['r'] = 'irrelevant'; v['resolved'] = f'removed from "Not in Carnomics database yet" ({day})'

def main(d):
    try: R = json.load(open(OUT))
    except Exception: R = {}
    n = 0
    for f in sorted(glob.glob(os.path.join(d, '*'))):
        try: m = json.load(open(f))
        except Exception as e: print('skip', f, e); continue
        if '[Carnomics comment]' not in (m.get('subject') or ''): continue
        day = (m.get('date') or '')[:10]
        for key, code, txt, cd, dec in blocks(text_of(m)):
            if not (key.startswith('cand:') or key.startswith('var:') or key.startswith('http')): continue
            prev = R.get(key)
            d0 = cd or day
            if prev and (prev.get('m') == m.get('id') or (prev.get('t') == txt and prev.get('d') == d0 and (prev.get('dec'), prev.get('p')) == (dec if dec and dec[0] != 'undo' else (None, None)))):
                continue      # already recorded from this mail, or the same remark sent twice (keeps reasons set in a work session)
            if prev and prev.get('d', '') > d0: continue
            R[key] = {'r': code, 't': txt, 'd': d0, 'm': m.get('id')}; n += 1
            if dec and dec[0] != 'undo': R[key].update({'dec': dec[0], 'p': dec[1]})
            elif dec and not txt and not code: R[key]['resolved'] = 'decision withdrawn'
            simple(R, key)
    json.dump(R, open(OUT, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    print(f'remarks read: {n}, in total {len(R)}')
    acc = [k for k, v in R.items() if not v.get('resolved') and v.get('dec') == 'accept' and not v.get('t')]
    if acc: print(f'ACCEPTED PROPOSALS: {len(acc)} waiting to be applied in a work session (python3 radar/apply_proposals.py). Mention the number in the report and the push notification.')
    op = [(k, v) for k, v in R.items() if not v.get('resolved') and k not in acc]
    if op:
        print(f'OPEN REMARKS: {len(op)} of the user\'s remarks still need work. Start the report AND the push notification with this number and list them:')
        for k, v in sorted(op, key=lambda i: i[1].get('d') or ''): print(' -', v.get('d'), k[:90], '|', v.get('r') or '-', '|', v.get('t') or '-')

if __name__ == '__main__':
    main(sys.argv[1]) if len(sys.argv) == 2 else print(__doc__)
