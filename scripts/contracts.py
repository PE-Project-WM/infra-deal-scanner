"""Public contract awards for every ranked company (Find a Tender and Contracts Finder, OCDS, Open Government Licence).

STAGE=fetch SOURCE=fts|cf YEAR=2024  -> data/contracts/raw/<source>_<year>.csv.gz : one row per award x supplier
STAGE=update                         -> data/contracts/raw/<source>_upd_<yyyymm>.csv.gz : awards since the start of last month
STAGE=match                          -> data/contracts/matches.csv (each award matched to a ranked company) and
                                        data/contracts/summary.csv (one row per ranked company)
Matching: the supplier's Companies House number when the notice gives one (confirmed); otherwise the supplier's
name, normalised, equal to the ranked company's name or to the trading company a group was ranked in place of
(possible). Shown beside the score, never added to it. A framework's value is the whole framework's, shared by
every supplier on it, so it is never shown as one company's income.
"""
import os, sys, re, csv, gzip, json, time, glob, datetime
import requests
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/data/contracts'
STAGE = os.environ.get('STAGE', 'match')
API = {'fts': 'https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages',
       'cf': 'https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search'}
def notice_url(src, rel):
    ocid = str(rel.get('ocid') or '')
    if src == 'fts':
        return f'https://www.find-tender.service.gov.uk/procurement/{ocid}'
    return f"https://www.contractsfinder.service.gov.uk/Notice/{re.sub(r'^ocds-[a-z0-9]+-', '', ocid)}"
COLS = ['source', 'release_id', 'ocid', 'date', 'buyer', 'title', 'award_id', 'award_title', 'award_date', 'status',
        'supplier_name', 'supplier_coh', 'n_suppliers', 'value', 'currency', 'start', 'end', 'framework', 'url']
S = requests.Session()
S.headers['User-Agent'] = 'Northing research (contract award matching)'


def get(url, params=None):
    for attempt in range(8):
        try:
            r = S.get(url, params=params, timeout=90)
        except requests.RequestException:
            time.sleep(10 * (attempt + 1)); continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (403, 429, 503):   # Contracts Finder says wait 5 minutes on 403; others send Retry-After
            wait = int(r.headers.get('Retry-After', 300 if r.status_code == 403 else 30))
            print(f'  {r.status_code}, waiting {wait}s', flush=True); time.sleep(min(wait, 300)); continue
        print(f'  HTTP {r.status_code} {r.url[:160]}', flush=True); time.sleep(5)
    return None


def coh(party):
    ids = [party.get('identifier') or {}] + (party.get('additionalIdentifiers') or [])
    for i in ids:
        sch, v = str(i.get('scheme') or '').upper(), str(i.get('id') or '').strip().upper().replace(' ', '')
        if sch in ('GB-COH', 'COH') and v:
            v = re.sub(r'^GB-?COH-?', '', v)
            return v.zfill(8) if v.isdigit() else v
    return ''


def rows_of(rel, src):
    parties = {p.get('id'): p for p in rel.get('parties') or []}
    tender = rel.get('tender') or {}
    fw = bool((tender.get('techniques') or {}).get('hasFrameworkAgreement')) or 'framework' in str(tender.get('title', '')).lower()
    buyer = (rel.get('buyer') or {}).get('name') or next((p.get('name') for p in parties.values() if 'buyer' in (p.get('roles') or [])), '')
    contracts = {c.get('awardID'): c for c in rel.get('contracts') or []}
    out = []
    for a in rel.get('awards') or []:
        sups = a.get('suppliers') or []
        c = contracts.get(a.get('id'), {})
        val = (a.get('value') or c.get('value') or {})
        per = a.get('contractPeriod') or c.get('period') or {}
        for s in sups:
            p = parties.get(s.get('id'), {})
            out.append([src, rel.get('id'), rel.get('ocid'), str(rel.get('date', ''))[:10], buyer, tender.get('title', ''), a.get('id'),
                        a.get('title', ''), str(a.get('date', ''))[:10], a.get('status', ''), s.get('name') or p.get('name', ''),
                        coh(p), len(sups), val.get('amount', ''), val.get('currency', ''), str(per.get('startDate', ''))[:10],
                        str(per.get('endDate', ''))[:10], fw, notice_url(src, rel)])
    return out


def window(src, a, b, w, seen, depth=0):
    """All award releases updated (Find a Tender) or published (Contracts Finder) between a and b. Follows a next link
    or cursor when the service gives one; otherwise, when a page comes back full, splits the window in two."""
    key = ('updatedFrom', 'updatedTo') if src == 'fts' else ('publishedFrom', 'publishedTo')
    params = {key[0]: a.strftime('%Y-%m-%dT%H:%M:%S'), key[1]: b.strftime('%Y-%m-%dT%H:%M:%S'), 'stages': 'award', 'limit': 100}
    if src == 'fts' and a >= datetime.datetime(2025, 2, 1):
        # Find a Tender's stage filter misses Procurement Act 2023 award notices (from 24 Feb 2025), e.g. 2026/S 000-004082:
        # read every release instead; only those with awards give rows
        params.pop('stages')
    url, n, pages, urls, stale = API[src], 0, 0, set(), 0
    while url:
        if url in urls and params is None:
            if (b - a).total_seconds() > 300:   # the next link loops: read the window again in two halves (seen releases are skipped)
                print(f'  {src} {a}..{b}: next link repeats after {pages} pages, splitting', flush=True)
                mid = a + (b - a) / 2
                return n + window(src, a, mid, w, seen, depth + 1) + window(src, mid, b, w, seen, depth + 1)
            print(f'  {src} {a}..{b}: next link repeats after {pages} pages, stopping', flush=True); return n
        urls.add(url)
        pkg = get(url, params)
        if pkg is None:
            print(f'  {src} {a}..{b}: gave up after {pages} pages', flush=True); return n
        rels = pkg.get('releases') or []
        nxt = (pkg.get('links') or {}).get('next')
        cur = pkg.get('cursor') or pkg.get('nextCursor') or (pkg.get('links') or {}).get('cursor')
        if len(rels) >= 100 and not nxt and not cur and pages == 0 and (b - a).total_seconds() > 300:
            mid = a + (b - a) / 2   # full page and no way to page on: split the window
            return window(src, a, mid, w, seen, depth + 1) + window(src, mid, b, w, seen, depth + 1)
        new = 0
        for rel in rels:
            rid = (rel.get('ocid'), rel.get('id'))
            if rid in seen:
                continue
            new += 1
            seen.add(rid)
            for row in rows_of(rel, src):
                w.writerow(row); n += 1
        pages += 1
        stale = stale + 1 if rels and not new else 0
        if stale >= 20:   # twenty pages in a row with nothing new: the paging has looped
            print(f'  {src} {a}..{b}: 20 pages with nothing new after {pages} pages, stopping', flush=True); return n
        if pages % 200 == 0:
            print(f'  {src} {a}..{b}: {pages} pages, {n} rows', flush=True)
        if nxt:
            url, params = nxt, None
        elif cur and len(rels) >= 100:
            params = dict(params or {}); params['cursor'] = cur
        else:
            url = None
        time.sleep(0.25)
    return n


def fetch(src, year):
    os.makedirs(f'{OUT}/raw', exist_ok=True)
    m1, m2 = (int(x) for x in os.environ.get('MONTHS', '1-12').split('-'))   # MONTHS=4-6: one quarter, its own file
    path = f'{OUT}/raw/{src}_{year}.csv.gz' if (m1, m2) == (1, 12) else f'{OUT}/raw/{src}_{year}_m{m1:02d}-{m2:02d}.csv.gz'
    seen, n = set(), 0
    with gzip.open(path, 'wt', newline='') as f:
        w = csv.writer(f); w.writerow(COLS)
        day = datetime.datetime(year, m1, 1)
        while day.year == year and day.month <= m2 and day < datetime.datetime.utcnow():
            nxt = day + datetime.timedelta(days=1)
            n += window(src, day, nxt, w, seen)
            if day.day == 1:
                print(f'{src} {day:%Y-%m}: {n} award rows, {len(seen)} releases so far', flush=True)
            day = nxt
    print(f'wrote {path}: {n} rows, {len(seen)} releases')


def update():
    """Monthly top-up: awards from the start of last month to now, for both sources (rematched by STAGE=match)."""
    os.makedirs(f'{OUT}/raw', exist_ok=True)
    now = datetime.datetime.utcnow()
    start = (now.replace(day=1) - datetime.timedelta(days=1)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    for src in ('fts', 'cf'):
        path = f'{OUT}/raw/{src}_upd_{now:%Y%m}.csv.gz'
        seen, n, day = set(), 0, start
        with gzip.open(path, 'wt', newline='') as f:
            w = csv.writer(f); w.writerow(COLS)
            while day < now:
                nxt = day + datetime.timedelta(days=1)
                n += window(src, day, min(nxt, now), w, seen)
                day = nxt
        print(f'wrote {path}: {n} rows, {len(seen)} releases since {start:%Y-%m-%d}')


SUFFIX = re.compile(r'\b(LIMITED|LTD|PLC|LLP|PUBLIC LIMITED COMPANY|COMPANY|CO|UK|U K|GROUP|HOLDINGS|THE)\b')


def norm(n, strip=True):
    """Upper case, '&' as AND, punctuation out; words in brackets kept (they tell 'Services (Contracting)' from
    'Services (Commercial)'). strip=True also drops company-form words (Limited, Group, Holdings, UK, The)."""
    n = str(n or '').upper().replace('&', ' AND ')
    n = re.sub(r'[^A-Z0-9 ]', ' ', n)
    if strip:
        n = SUFFIX.sub(' ', n)
    return re.sub(r'\s+', ' ', n).strip()


def name_ok(supplier, company):
    """A one-word key (e.g. SHARP from Sharp Group) is too loose: then the names must agree before stripping too,
    apart from the legal form."""
    k = norm(company)
    if len(k.split()) > 1 and len(k) >= 8:
        return True
    legal = re.compile(r'\b(LIMITED|LTD|PLC|LLP|PUBLIC LIMITED COMPANY)\b')
    f = lambda x: re.sub(r'\s+', ' ', legal.sub(' ', norm(x, strip=False))).strip()
    return f(supplier) == f(company)


def ranked():
    rows = []
    D = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str})
    for _, r in D.iterrows():
        rows.append(('digital', int(r['rank']), r['CompanyNumber'], r['CompanyName'], ''))
    for s in ['water_waste', 'grid_heat', 'transport', 'social']:
        R = pd.read_csv(f'{ROOT}/data/sectors/{s}/ranking_provisional.csv', dtype={'CompanyNumber': str})
        for _, r in R.iterrows():
            m = re.search(r'UK holding company of (.+?)\)', str(r.get('relevance_reason', '')))
            rows.append((s, int(r['rank']), r['CompanyNumber'], r['CompanyName'], m.group(1) if m else ''))
    K = pd.DataFrame(rows, columns=['sector', 'rank', 'CompanyNumber', 'CompanyName', 'trading_company'])
    # companies ranked inside a group (excluded as 'Duplicate of <group>'): their awards count for the group
    alias = []
    for s in ['water_waste', 'grid_heat', 'transport', 'social']:
        p = f'{ROOT}/data/sectors/{s}/excluded.csv'
        if not os.path.exists(p):
            continue
        X = pd.read_csv(p, dtype={'CompanyNumber': str})
        X = X[X['excluded_reason'].astype(str).str.startswith('Duplicate of ')]
        names = K[K['sector'] == s].set_index(K[K['sector'] == s]['CompanyName'].str.upper())
        for _, x in X.iterrows():
            g = str(x['excluded_reason'])[len('Duplicate of '):].split(' (')[0].strip().upper()
            if g in names.index:
                r = names.loc[[g]].iloc[0]
                alias.append((s, r['rank'], r['CompanyNumber'], r['CompanyName'], x['CompanyName'], x['CompanyNumber']))
    return K, pd.DataFrame(alias, columns=['sector', 'rank', 'CompanyNumber', 'CompanyName', 'member', 'member_number'])


def match():
    K, AL = ranked()
    files = sorted(glob.glob(f'{OUT}/raw/*.csv.gz'))
    A = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in files], ignore_index=True)
    A = A.drop_duplicates(['source', 'ocid', 'award_id', 'supplier_name'], keep='last')   # a notice in both a year file and a top-up counts once
    A['key'] = A['supplier_name'].map(norm)
    by_num, by_name = {}, {}
    for i, r in K.iterrows():
        by_num.setdefault(r['CompanyNumber'], []).append(i)
        for nm in (r['CompanyName'], r['trading_company']):
            k = norm(nm)
            if len(k) >= 4:
                by_name.setdefault(k, set()).add(i)
    alias_keys = {}
    RJ = f'{ROOT}/config/contracts_rejects.csv'   # name matches checked by hand and found wrong: CompanyNumber, supplier_name
    REJ = set()
    if os.path.exists(RJ):
        for _, x in pd.read_csv(RJ, dtype=str).iterrows():
            REJ.add((x['CompanyNumber'], norm(x['supplier_name'])))
    for _, al in AL.iterrows():   # group members: their number and name point at the ranked group
        i = K.index[(K['sector'] == al['sector']) & (K['CompanyNumber'] == al['CompanyNumber'])][0]
        by_num.setdefault(al['member_number'], []).append(i)
        k = norm(al['member'])
        if len(k) >= 4:
            by_name.setdefault(k, set()).add(i)
            alias_keys.setdefault(i, set()).add(k)
    out = []
    for _, a in A.iterrows():
        hit, how = [], ''
        if a['supplier_coh'] and a['supplier_coh'] in by_num:
            hit, how = by_num[a['supplier_coh']], 'confirmed (company number)'
        elif a['key'] in by_name and not a['supplier_coh']:
            hit = [i for i in sorted(by_name[a['key']]) if name_ok(a['supplier_name'], K.at[i, 'CompanyName'])
                   or name_ok(a['supplier_name'], K.at[i, 'trading_company']) or a['key'] in alias_keys.get(i, set())]
            how = 'possible (name)'
        if hit and REJ and any((K.at[i, 'CompanyNumber'], a['key']) in REJ for i in hit):
            hit = [i for i in hit if (K.at[i, 'CompanyNumber'], a['key']) not in REJ]
        for i in hit:
            r = K.loc[i]
            out.append({**r.to_dict(), 'match': how, **{c: a[c] for c in COLS}})
    M = pd.DataFrame(out)
    if not len(M):
        print('no matches'); return
    M = M.drop_duplicates(['sector', 'CompanyNumber', 'ocid', 'award_id', 'supplier_name'])
    M['value'] = pd.to_numeric(M['value'], errors='coerce')
    M = M.sort_values(['sector', 'rank', 'date'], ascending=[True, True, False])
    M.to_csv(f'{OUT}/matches.csv', index=False)
    rows = []
    for (s, num), g in M.groupby(['sector', 'CompanyNumber']):
        single = g[(g['n_suppliers'].astype(int) == 1) & (g['framework'] != 'True')]
        rows.append({'sector': s, 'rank': g['rank'].iloc[0], 'CompanyNumber': num, 'CompanyName': g['CompanyName'].iloc[0],
                     'awards': g['ocid'].nunique(), 'confirmed': int(g['match'].str.startswith('confirmed').sum()),
                     'frameworks': int(g.loc[g['framework'] == 'True', 'ocid'].nunique()),
                     'sole_supplier_value_gbp': single.loc[single['currency'].isin(['GBP', '']), 'value'].sum() or None,
                     'latest_award': g['date'].max(), 'latest_end': g['end'].replace('', None).max(),
                     'main_buyers': '; '.join(g['buyer'].value_counts().head(3).index)})
    U = pd.DataFrame(rows).sort_values(['sector', 'rank'])
    U.to_csv(f'{OUT}/summary.csv', index=False)
    print(f'{len(M)} matched award rows; {len(U)} of {len(K)} ranked companies have at least one award')
    print(U.groupby('sector').size().to_string())


if __name__ == '__main__':
    if STAGE == 'fetch':
        fetch(os.environ['SOURCE'], int(os.environ['YEAR']))
    elif STAGE == 'update':
        update()
    elif STAGE == 'probe':   # what a page looks like: keys, headers, paging hints
        for src, prm in [('fts', {'updatedFrom': '2026-01-16T00:00:00', 'updatedTo': '2026-01-17T00:00:00', 'limit': 100}),
                         ('fts', {'updatedFrom': '2026-01-16T00:00:00', 'updatedTo': '2026-01-17T00:00:00', 'stages': 'tender', 'limit': 100}),
                         ('fts', {'updatedFrom': '2026-01-16T12:00:00', 'updatedTo': '2026-01-16T23:59:59', 'stages': 'award', 'limit': 100}),
                         ('cf', {'publishedFrom': '2026-01-16T00:00:00', 'publishedTo': '2026-01-17T00:00:00', 'stages': 'award', 'limit': 100})]:
            r = S.get(API[src], params=prm, timeout=90)
            j = r.json(); rel = j.get('releases') or []
            print(src, r.status_code, 'keys', list(j.keys()), 'releases', len(rel), 'headers', {k: v for k, v in r.headers.items() if k.lower() not in ('set-cookie', 'content-security-policy')})
            print('  links', j.get('links'), 'ids', [x.get('id') for x in rel][:5], '...', [x.get('id') for x in rel][-3:])
            print('  has 004082:', [(x.get('id'), x.get('tag'), x.get('date')) for x in rel if str(x.get('id', '')).startswith('004082')], 'cursor-ish keys:', [k for k in j if 'cur' in k.lower() or 'next' in k.lower() or 'page' in k.lower()])
    else:
        match()
