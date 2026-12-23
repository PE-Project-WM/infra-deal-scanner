"""First pass for a new sector (Dec 2026): the company list, the latest accounts and a provisional ranking.

The deep work done for digital (figures checked by hand, sector calls one by one, three years read, deal history,
valuations) is left for the sectors that turn out to hold real targets. This pass answers one question per sector:
how many realistic, in-band targets are there?

Settings come from config/thesis/<sector>.json ("first_pass": industry codes, default sector calls, keyword gates).
Everything is written to data/sectors/<sector>/, so the digital outputs are never touched.

Stages (STAGE=...):
  list   one job for every sector: downloads the Companies House free company data product once and keeps active
         private or public limited companies, incorporated 3+ years ago, filing full, group or medium accounts, under the
         sector's industry codes; social infrastructure comes from the government list of current PFI and PF2 projects.
         -> data/sectors/<sector>/universe.csv
  read   SECTOR, SHARD, SHARDS: reads each company's latest accounts exactly as the digital run did (accounts.py).
         -> data/sectors/<sector>/financials_<shard>.csv
  score  SECTOR: size band, sector call, number checks, ownership on the register, group rule, then the digital v4
         scoring (score.py) with this sector's settings. -> ranking_provisional.csv, sector_check.csv, excluded.csv, funnel.json
  summary  compares the sectors -> data/sectors/first_pass_summary.md
Skills: market-map-and-sourcing (target universe), deal-screening (scoring rubric).
"""
import os, re, io, sys, json, glob, zipfile, datetime
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
STAGE = os.environ.get('STAGE', 'list')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = f'{ROOT}/data/sectors'
NEW = [s.strip() for s in os.environ.get('SECTORS', 'grid_heat,water_waste,transport,social').split(',') if s.strip()]
SHARD, SHARDS = int(os.environ.get('SHARD', '0')), int(os.environ.get('SHARDS', '1'))


def thesis(sector):
    return json.load(open(f'{ROOT}/config/thesis/{sector}.json'))


def norm_name(s):
    s = re.sub(r'[^A-Z0-9 ]', ' ', str(s).upper())
    s = re.sub(r'\b(LIMITED|LTD|PLC|THE)\b', ' ', s)   # 'Holdings' and 'Group' kept: a holding company is not the project company
    return re.sub(r'\s+', ' ', s).strip()


# ---------------------------------------------------------------- list
def pfi_projects(url):
    """Government list of current PFI and PF2 projects: SPV name, SPV company number (if given), sector, contract end."""
    import requests
    raw = requests.get(url, timeout=300, headers={'User-Agent': 'Mozilla/5.0'}).content
    book = pd.read_excel(io.BytesIO(raw), engine='odf', sheet_name=None, header=None)
    best = None
    for name, sh in book.items():   # find the sheet and header row that name the SPV
        for i in range(min(30, len(sh))):
            row = [str(x).strip().lower() for x in sh.iloc[i].tolist()]
            if any('spv' in x and 'name' in x for x in row):
                best = (name, i)
                break
        if best:
            break
    if not best:
        raise SystemExit('PFI list: no column naming the SPV found; sheets: ' + ', '.join(book))
    sh = book[best[0]]
    sh.columns = [re.sub(r'\s+', ' ', str(c)).strip() for c in sh.iloc[best[1]]]
    sh = sh.iloc[best[1] + 1:].reset_index(drop=True)
    col = lambda *words: next((c for c in sh.columns if all(w in c.lower() for w in words)), None)
    c_name, c_num = col('spv', 'name'), col('spv', 'number') or col('company', 'number')
    c_proj, c_dept = col('project', 'name'), col('department') or col('sector')
    c_end = col('end', 'year') or col('contract', 'end') or col('expiry') or col('end date')
    print('PFI list columns used:', dict(name=c_name, number=c_num, project=c_proj, department=c_dept, end=c_end), flush=True)
    out = pd.DataFrame({'spv_name': sh[c_name].astype(str).str.strip(),
                        'spv_number': sh[c_num].astype(str) if c_num else '',
                        'project': sh[c_proj].astype(str) if c_proj else '',
                        'department': sh[c_dept].astype(str) if c_dept else '',
                        'contract_end': sh[c_end].astype(str) if c_end else ''})
    out = out[out['spv_name'].str.len() > 2]
    out = out[~out['spv_name'].str.lower().isin(['nan', 'none', 'n/a', 'not applicable', 'unknown'])]
    print(f'PFI list: {len(out)} projects with an SPV name', flush=True)
    return out


def end_year(v):
    v = str(v)
    m = re.search(r'(20[2-6]\d)', v)
    return int(m.group(1)) if m else None


def list_all():
    from universe_extend import download_bulk
    raw, snapshot = download_bulk()
    z = zipfile.ZipFile(io.BytesIO(raw))
    T = {s: thesis(s) for s in NEW}
    code_map = {}   # code -> list of (sector, settings)
    for s, t in T.items():
        for code, cfg in t['first_pass']['codes'].items():
            code_map.setdefault(code, []).append((s, cfg))
    hs = T[NEW[0]]['hard_stops']
    cutoff = (datetime.date.fromisoformat(snapshot) - datetime.timedelta(days=365 * hs['min_years_since_incorporation'])).isoformat()

    _cut = {}

    def code_cutoff(cfg):   # network owners and project companies (e.g. OFTOs) are new companies by design: a code may allow a younger age
        y = cfg.get('min_years', hs['min_years_since_incorporation'])
        if y not in _cut:
            _cut[y] = (datetime.date.fromisoformat(snapshot) - datetime.timedelta(days=365 * y)).isoformat()
        return _cut[y]
    min_cutoff = max([cutoff] + [code_cutoff(cfg) for v in code_map.values() for _, cfg in v])
    want = ['CompanyName', 'CompanyNumber', 'CompanyCategory', 'CompanyStatus', 'IncorporationDate', 'Accounts.AccountCategory',
            'RegAddress.PostTown', 'RegAddress.PostCode'] + [f'SICCode.SicText_{i}' for i in range(1, 5)]
    pfi = {s: pfi_projects(T[s]['first_pass']['pfi_list']) for s in NEW if T[s]['first_pass'].get('pfi_list')}
    pfi_nums = {s: set(p['spv_number'].str.replace(r'\.0$', '', regex=True).str.strip().str.upper().map(
        lambda x: x.zfill(8) if x.isdigit() else x)) for s, p in pfi.items()}
    pfi_names = {s: dict(zip(p['spv_name'].map(norm_name), p.index)) for s, p in pfi.items()}
    rows = {s: [] for s in NEW}
    with z.open(z.namelist()[0]) as f:
        for chunk in pd.read_csv(f, dtype=str, usecols=lambda c: c.strip() in want, chunksize=200_000):
            chunk.columns = [c.strip() for c in chunk.columns]
            live = chunk[chunk['CompanyStatus'] == 'Active']
            ok = live[live['CompanyCategory'].isin(hs['allowed_company_types'])
                      & live['Accounts.AccountCategory'].isin(hs['accounts_categories_allowed'])]
            inc = pd.to_datetime(ok['IncorporationDate'], dayfirst=True, errors='coerce').dt.strftime('%Y-%m-%d').fillna('9999')
            ok = ok[inc <= min_cutoff]   # the youngest any code allows; per-code ages are checked below
            sic = ok[[f'SICCode.SicText_{i}' for i in range(1, 5)]].fillna('').apply(lambda s: s.str[:5])
            for idx, codes in zip(ok.index, sic.values.tolist()):
                done = set()
                for code in codes:
                    for s, cfg in code_map.get(code, []):
                        if s in done or inc[idx] > code_cutoff(cfg):
                            continue
                        done.add(s)
                        r = ok.loc[idx].to_dict()
                        r.update(code=code, segment=cfg['segment'], default_call=cfg['relevance'], type_default=cfg['type'])
                        rows[s].append(r)
            for s in NEW:   # companies added by name (deal targets and known operators registered outside the codes or filters)
                ap = f'{ROOT}/config/sectors/{s}_add.csv'
                if not os.path.exists(ap):
                    continue
                A_ = pd.read_csv(ap, dtype=str).fillna('')
                hit = live[live['CompanyNumber'].isin(A_['CompanyNumber'])]
                for _, r in hit.iterrows():
                    a_ = A_[A_['CompanyNumber'] == r['CompanyNumber']].iloc[0]
                    r = r.to_dict()
                    r.update(code='ADDED', segment=a_['segment'], default_call=a_.get('call') or 'IN', type_default=a_.get('type') or T[s]['default_type'])
                    rows[s].append(r)
            for s in pfi:   # PFI project companies: any account category (the list is the evidence), active only
                byn = live[live['CompanyNumber'].isin(pfi_nums[s])]
                byname = live[live['CompanyName'].map(norm_name).isin(pfi_names[s])]
                for _, r in pd.concat([byn, byname]).drop_duplicates('CompanyNumber').iterrows():
                    r = r.to_dict()
                    k = pfi_names[s].get(norm_name(r['CompanyName']))
                    p = pfi[s].loc[k] if k is not None else None
                    r.update(code='PFI', segment=(f"PFI/PF2: {p['department']}" if p is not None else 'PFI/PF2 project company'),
                             default_call='IN', type_default='project_company',
                             project=(p['project'] if p is not None else ''),
                             contract_end_year=(end_year(p['contract_end']) if p is not None else None))
                    rows[s].append(r)
    for s in NEW:
        os.makedirs(f'{BASE}/{s}', exist_ok=True)
        U = pd.DataFrame(rows[s]).drop_duplicates('CompanyNumber') if rows[s] else pd.DataFrame(columns=want + ['code', 'segment'])
        U['snapshot'] = snapshot
        U.to_csv(f'{BASE}/{s}/universe.csv', index=False)
        print(f'{s}: {len(U)} companies', U['code'].value_counts().to_dict() if len(U) else {}, flush=True)


# ---------------------------------------------------------------- read
def read_shard(sector):
    os.environ['SECTOR'] = sector
    import accounts as A
    from universe_extend import activity
    U = pd.read_csv(f'{BASE}/{sector}/universe.csv', dtype={'CompanyNumber': str})
    only_new = os.environ.get('READ_ONLY_NEW', '') == '1'   # after the list grows: read only companies not read before
    if only_new:
        seen = set()
        for f in glob.glob(f'{BASE}/{sector}/financials_*.csv'):
            seen |= set(pd.read_csv(f, dtype={'CompanyNumber': str}, usecols=['CompanyNumber'])['CompanyNumber'])
        U = U[~U['CompanyNumber'].isin(seen)]
    U = U.sort_values('CompanyNumber').reset_index(drop=True)
    U = U[U.index % SHARDS == SHARD]
    print(f'{sector} shard {SHARD + 1} of {SHARDS}: {len(U)} companies' + (' (new to the list only)' if only_new else ''), flush=True)
    rows = []
    for i, (_, u) in enumerate(U.iterrows()):
        row = {'CompanyNumber': u['CompanyNumber']}
        item, err = A.latest_accounts(u['CompanyNumber'])
        if item:
            row.update(accounts_type=item.get('type'), accounts_filed=item.get('date'),
                       accounts_kind=(item.get('description') or '').replace('accounts-with-accounts-type-', ''))
            raw, fmt, err = A.fetch_document(item['links']['document_metadata'])
            row['format'] = fmt
            if raw:
                try:
                    row.update(A.parse_ixbrl(raw))
                    if row.get('turnover') is not None:
                        row['figures_source'] = 'Tagged'
                    else:
                        for k, v in A.from_text(raw).items():
                            if row.get(k) is None:
                                row[k] = v
                    row['currency'] = A.currency_of(raw)
                    row['activity_text'] = activity(raw)
                except Exception as e:
                    err = f'parse error: {e}'
        row['error'] = err
        rows.append(A.classify(A.add_ebitda(row)))
        if i % 100 == 0:
            print(f'{i} read', flush=True)
    out = f'{BASE}/{sector}/financials_new{SHARD}.csv' if only_new else f'{BASE}/{sector}/financials_{SHARD}.csv'
    if only_new and os.path.exists(out):   # keep companies added by an earlier top-up
        rows = pd.concat([pd.read_csv(out, dtype={'CompanyNumber': str}), pd.DataFrame(rows)]).drop_duplicates('CompanyNumber', keep='last').to_dict('records')
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f'Saved {len(rows)} companies', flush=True)


# ---------------------------------------------------------------- score
def sector_call(r, cfg):
    text = f"{r.get('activity_text') or ''} {r.get('CompanyName') or ''}".lower()
    act = str(r.get('activity_text') or '').strip()[:140] or 'no principal activity found'
    call = cfg.get('relevance', 'UNSURE')
    for alt in cfg.get('also', []):   # another segment hiding under this code (e.g. heat networks under generation)
        if re.search(alt['words'], text) and not (alt.get('out_words') and re.search(alt['out_words'], text)):
            return alt.get('call', 'IN'), f"{alt['segment']} (matched the sector's words, automatic call): {act}", alt['segment']
    if call != 'GATE':
        return call, f"{cfg['segment']} (industry code {r['code']}, automatic call): {act}"
    if cfg.get('out_words') and re.search(cfg['out_words'], text):
        return 'OUT', f"{cfg['segment']}: accounts describe other work (automatic call): {act}"
    if cfg.get('in_words') and re.search(cfg['in_words'], text):
        return cfg.get('gate_to', 'IN'), f"{cfg['segment']} (matched the sector's words, automatic call): {act}"
    if cfg.get('unsure_words') and re.search(cfg['unsure_words'], text):
        return 'UNSURE', f"{cfg['segment']}: the accounts do not show whether the income is contracted (needs a check by hand): {act}"
    return 'OUT', f"Registered under a broad code ({r['code']}) and the accounts describe no {cfg['segment'].lower()} work (automatic call): {act}"


def pfi_filter(U, t):
    """Social: keep exact matches to an SPV name or number on the government list; drop registered societies (housing associations)."""
    if not t['first_pass'].get('pfi_list'):
        return U
    P = pfi_projects(t['first_pass']['pfi_list'])
    nums = set(P['spv_number'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip().str.upper().map(lambda x: x.zfill(8) if x.isdigit() else x))
    names = set(P['spv_name'].map(norm_name))
    before = len(U)
    U = U[U['CompanyNumber'].isin(nums) | U['CompanyName'].map(norm_name).isin(names)]
    U = U[~U['CompanyNumber'].str.match(r'^(IP|RS)')]
    print(f'PFI list: {before} -> {len(U)} companies after exact name or number matching', flush=True)
    return U


def score_sector(sector):
    os.environ['SECTOR'] = sector
    import importlib, settings
    importlib.reload(settings)
    t = thesis(sector)
    codes = t['first_pass']['codes']
    U = pd.read_csv(f'{BASE}/{sector}/universe.csv', dtype={'CompanyNumber': str})
    U = pfi_filter(U, t)
    drop = t['first_pass'].get('exclude_numbers', {})
    if drop:
        U = U[~U['CompanyNumber'].isin(drop)]
    parts = [pd.read_csv(p, dtype={'CompanyNumber': str}) for p in sorted(glob.glob(f'{BASE}/{sector}/financials_*.csv'))]
    F = pd.concat(parts, ignore_index=True).drop_duplicates('CompanyNumber', keep='last')   # financials_updates.csv (weekly refresh) sorts last and wins
    F = F.drop(columns=[c for c in F.columns if c in ('CompanyName',)]).merge(U, on='CompanyNumber', how='inner')
    if os.path.exists(OCR_FIN):   # scanned accounts read by OCR (STAGE=ocr_fetch, ocr_parse): fill their figures and activity
        import ocr_apply
        ocr_apply.OCR = OCR_FIN
        F = ocr_apply.apply_ocr(F)
        act = pd.read_csv(OCR_FIN, dtype={'CompanyNumber': str}).dropna(subset=['activity_text']).drop_duplicates('CompanyNumber', keep='last')
        act = dict(zip(act['CompanyNumber'], act['activity_text']))
        if 'activity_text' not in F.columns:
            F['activity_text'] = None
        miss = F['activity_text'].isna()
        F.loc[miss, 'activity_text'] = F.loc[miss, 'CompanyNumber'].map(act)
    F = hand_figures(F, sector)
    F = scale_periods(F, sector)
    funnel = {'sector': sector, 'universe': len(U), 'accounts_read': int(F['turnover'].notna().sum()),
              'read_by_ocr': int(F['figures_source'].fillna('').str.startswith('OCR').sum()),
              'status': F['status'].value_counts().to_dict()}
    D = F[F['status'].isin(['Shortlist', 'Watchlist (loss-making)', 'In band, EBITDA unknown'])].copy().reset_index(drop=True)
    funnel['in_size_band'] = len(D)
    # sector call
    calls = [sector_call(r, codes.get(str(r['code']), {'relevance': r.get('default_call', 'IN'), 'segment': r['segment']}))
             for _, r in D.iterrows()]
    D['relevance'] = [c[0] for c in calls]
    D['relevance_reason'] = [c[1] for c in calls]
    for i, c in enumerate(calls):
        if len(c) > 2:
            D.at[i, 'segment'] = c[2]
    FC = f'{ROOT}/config/sectors/{sector}_checked.csv'   # figures checked by hand against the filing; only that filing counts
    if os.path.exists(FC):
        K = pd.read_csv(FC, dtype={'CompanyNumber': str, 'filed': str})
        for _, k in K.iterrows():
            m = (D['CompanyNumber'] == k['CompanyNumber']) & (D['accounts_filed'].astype(str) == k['filed'])
            D.loc[m, 'figures_source'] = D.loc[m, 'figures_source'].astype(str) + f" (corrected by hand: checked against the filing, {k['checked_on']})"
    MC = f'{ROOT}/config/sectors/{sector}_calls.csv'   # sector calls made by hand (deep pass) override the automatic call
    if os.path.exists(MC):
        M = pd.read_csv(MC, dtype={'CompanyNumber': str}).drop_duplicates('CompanyNumber', keep='last').set_index('CompanyNumber')
        for i in D.index[D['CompanyNumber'].isin(M.index)]:
            m = M.loc[D.at[i, 'CompanyNumber']]
            D.at[i, 'relevance'] = 'UNSURE' if m['call'] == 'CHECK' else m['call']
            D.at[i, 'relevance_reason'] = f"{m['reason']} (call checked by hand, {m['checked_on']})"
            if 'segment' in M.columns and isinstance(m['segment'], str) and m['segment'].strip():
                D.at[i, 'segment'] = m['segment'].strip()
        print(f'{sector}: {D["CompanyNumber"].isin(M.index).sum()} sector calls made by hand', flush=True)
    if 'project' in D.columns:
        has = D['project'].fillna('').astype(str).str.len() > 0
        D.loc[has, 'relevance_reason'] = 'PFI/PF2 project company: ' + D.loc[has, 'project'].astype(str) + ' (HM Treasury list of current projects, March 2025)'
    # number checks (same rules as clean.py)
    def flags(r):
        f, m, g = [], r['ebitda_margin'], r['turnover_growth']
        if pd.notna(m) and m > 0.6:
            f.append('EBITDA margin above 60%')
        if pd.notna(r['ebitda']) and pd.notna(r['turnover']) and r['ebitda'] > r['turnover']:
            f.append('EBITDA bigger than turnover')
        if pd.notna(g) and abs(g) > 3:
            f.append('turnover growth above 300%')
        if pd.notna(m) and 0 < m < 0.005:
            f.append('EBITDA margin under 0.5% (check scale)')
        cur = r.get('currency')
        if isinstance(cur, str) and cur.strip() and cur.strip().upper() not in ('GBP', 'NAN'):   # a blank currency is pounds
            f.append(f"accounts in {cur}")
        return '; '.join(f)
    # figures checked against the filing by hand: a flag on them (a 70% margin at an interconnector) is real, so it no
    # longer counts against confidence (same rule as config/flag_checks.csv for digital)
    hand_checked = set()
    for f_ in ('checked', 'figures'):
        pth = f'{ROOT}/config/sectors/{sector}_{f_}.csv'
        if os.path.exists(pth):
            hand_checked |= set(pd.read_csv(pth, dtype={'CompanyNumber': str})['CompanyNumber'])
    def mark(X):
        X['data_flags'] = X.apply(flags, axis=1)
        X['numbers_ok'] = X['data_flags'] == ''
        real = ~X['numbers_ok'] & X['CompanyNumber'].isin(hand_checked)
        X.loc[real, 'data_flags'] = 'checked, real: ' + X.loc[real, 'data_flags']
        X.loc[real, 'numbers_ok'] = True
        return X
    D = mark(D)
    # ownership on the register, for in-band companies that pass the sector call
    look = D['relevance'].isin(['IN', 'ADJACENT', 'UNSURE'])
    D['ownership'], D['owner_chain'], D['parent_numbers'], D['owner_since'] = 'Unknown', '', '', None
    if os.environ.get('CH_API_KEY', '').strip():
        own = ownership_lookup()
        for i in D.index[look]:
            kind, chain, numbers, since = own(D.at[i, 'CompanyNumber'])
            D.at[i, 'ownership'], D.at[i, 'owner_chain'] = kind, ' > '.join(chain)
            D.at[i, 'parent_numbers'], D.at[i, 'owner_since'] = '|'.join(numbers), since
    D['owner_since_year'] = pd.to_datetime(D['owner_since'], errors='coerce').dt.year
    # group rule: a UK parent in the same list files the group accounts, so the parent is ranked once
    in_list = set(D['CompanyNumber'])
    name_of = dict(zip(D['CompanyNumber'], D['CompanyName']))
    D['duplicate_of'] = ''
    for i, r in D.iterrows():
        parents = [p for p in str(r['parent_numbers'] or '').split('|') if p in in_list and p != r['CompanyNumber']]
        if parents:
            D.at[i, 'duplicate_of'] = name_of[parents[-1]]
    _STOP = {'THE', 'A', 'AN'}  # 'THE X' and 'THE Y' are not the same business
    first = D['CompanyName'].str.upper().str.split().map(
        lambda w: next((x for x in w if x not in _STOP), '') if isinstance(w, list) else '')
    for a in D.index:
        for b in D.index:
            if a >= b or D.at[a, 'duplicate_of'] or D.at[b, 'duplicate_of']:
                continue
            ta, tb = D.at[a, 'turnover'], D.at[b, 'turnover']
            if first[a] == first[b] and pd.notna(ta) and pd.notna(tb) and abs(ta - tb) <= 0.02 * max(ta, tb):
                ga = bool(re.search(r'HOLDING|GROUP|TOPCO', D.at[a, 'CompanyName'].upper()))
                gb = bool(re.search(r'HOLDING|GROUP|TOPCO', D.at[b, 'CompanyName'].upper()))
                keep, drop = (a, b) if (ga if ga != gb else ta >= tb) else (b, a)
                D.at[drop, 'duplicate_of'] = D.at[keep, 'CompanyName']
    MD = f'{ROOT}/config/sectors/{sector}_duplicates.csv'   # set by hand: a company whose results sit inside another ranked or larger group
    if os.path.exists(MD):
        for _, x in pd.read_csv(MD, dtype={'CompanyNumber': str}).iterrows():
            D.loc[D['CompanyNumber'] == x['CompanyNumber'], 'duplicate_of'] = x['duplicate_of']
    # groups (STAGE=groups): where a company's UK holding company files group accounts, the group is the buyable
    # perimeter, so it is ranked in the company's place; a group with sales above the band is part of a larger group.
    funnel['groups_added'] = 0
    G = read_groups(sector)
    if len(G):
        G = G.drop_duplicates('CompanyNumber', keep='last').set_index('CompanyNumber')
        band, new = t['size_band_gbp'], {}
        for i, r in D.iterrows():
            if r['duplicate_of'] or r['relevance'] not in ('IN', 'ADJACENT'):
                continue
            chain = [x for x in str(r['parent_numbers'] or '').split('|') if x and x in G.index]
            for p in reversed(chain):   # the top-most UK holding company first
                g = G.loc[p]
                if 'group' not in str(g.get('accounts_kind', '')).lower() or pd.isna(g.get('turnover')):
                    continue
                if g['turnover'] > band['turnover_max']:
                    D.at[i, 'ownership'] = 'Part of a larger group'
                    D.at[i, 'owner_chain'] = f"{str(g['CompanyName']).title()} (group sales above the band; buyable only as a carve-out)"
                    break
                if g['turnover'] < band['turnover_min']:
                    continue
                if p not in new or (r['relevance'] == 'IN' and new[p]['relevance'] != 'IN'):
                    row = r.to_dict()
                    for k in G.columns:
                        row[k] = g[k]
                    row.update(CompanyNumber=p, CompanyName=g['CompanyName'], duplicate_of='',
                               parent_numbers='|'.join(chain[chain.index(p) + 1:]),
                               relevance_reason=f"{r['relevance_reason']} (ranked as the group: UK holding company of {str(r['CompanyName']).title()})")
                    new[p] = row
                D.at[i, 'duplicate_of'] = str(g['CompanyName'])
                break
        if new:
            N = pd.DataFrame(list(new.values()))
            N = mark(N)
            D = pd.concat([D[~D['CompanyNumber'].isin(N['CompanyNumber'])], N], ignore_index=True)
            if os.path.exists(FC):   # figures checked by hand on a holding company count for its group row too
                for _, k in K.iterrows():
                    m = ((D['CompanyNumber'] == k['CompanyNumber']) & (D['accounts_filed'].astype(str) == k['filed'])
                         & ~D['figures_source'].astype(str).str.contains('corrected by hand', regex=False))
                    D.loc[m, 'figures_source'] = D.loc[m, 'figures_source'].astype(str) + f" (corrected by hand: checked against the filing, {k['checked_on']})"
        funnel['groups_added'] = len(new)
        print(f'{sector}: {len(new)} groups ranked in place of their trading companies', flush=True)
    if os.path.exists(MC):   # a call made by hand on a holding company applies to its group row too
        for i in D.index[D['CompanyNumber'].isin(M.index)]:
            m = M.loc[D.at[i, 'CompanyNumber']]
            call = 'UNSURE' if m['call'] == 'CHECK' else m['call']
            if D.at[i, 'relevance'] != call:
                D.at[i, 'relevance'] = call
                D.at[i, 'relevance_reason'] = f"{m['reason']} (call checked by hand, {m['checked_on']})"
            if 'segment' in M.columns and isinstance(m['segment'], str) and m['segment'].strip():
                D.at[i, 'segment'] = m['segment'].strip()

    def exclusion(r):
        if r['relevance'] == 'OUT':
            return 'Not in this sector: ' + r['relevance_reason']
        if r['duplicate_of']:
            return 'Duplicate of ' + r['duplicate_of']
        if 'interim' in str(r.get('accounts_kind', '')).lower() and 'corrected by hand' not in str(r.get('figures_source', '')):
            return 'Only interim (half-year) accounts read; the annual accounts are needed'
        # foreign-owned subsidiaries and parts of larger groups stay ranked, labelled as carve-outs (William, 16 Dec 2026)
        return ''
    D['excluded_reason'] = D.apply(exclusion, axis=1)
    D['goes_forward'] = D['excluded_reason'] == ''
    funnel['after_sector_call_and_cleaning'] = int(D['goes_forward'].sum())
    # business type: the code's default
    D['business_type'] = D['type_default'].fillna(t['default_type'])
    MT = f'{ROOT}/config/sectors/{sector}_types.csv'   # business type set by hand (deep pass) from the accounts
    if os.path.exists(MT):
        T = pd.read_csv(MT, dtype={'CompanyNumber': str}).drop_duplicates('CompanyNumber', keep='last')
        D['business_type'] = D['CompanyNumber'].map(dict(zip(T['CompanyNumber'], T['business_type']))).fillna(D['business_type'])
    D['figures_source'] = D['figures_source'].fillna('')
    D['ebitda_basis'] = D['ebitda_basis'].fillna('')
    # scoring: digital v4 functions with this sector's settings
    import score as SC
    importlib.reload(SC)
    hs = f'{HROOT}/data/outputs/history_summary.csv'
    if os.path.exists(hs):   # three years read: growth, margin stability, interest cover and confidence use them
        SC.HS = pd.read_csv(hs, dtype={'CompanyNumber': str}).set_index('CompanyNumber')
        tf = f'{HROOT}/data/history/text_figures.csv'
        if os.path.exists(tf):
            X = pd.read_csv(tf, dtype={'CompanyNumber': str})
            SC.TXT = X[X['problem'].fillna('') == ''].sort_values('filed').drop_duplicates('CompanyNumber', keep='last').set_index('CompanyNumber')
        print(f'History: {SC.HS.index.isin(D["CompanyNumber"]).sum()} companies with years read', flush=True)
    if 'contract_end_year' in D.columns:   # PFI contracts: years left score growth for project companies
        for _, r in D[D['contract_end_year'].notna()].iterrows():
            SC.BT.loc[r['CompanyNumber'], 'contract_end_year'] = int(r['contract_end_year'])
    for c in ('cash', 'net_assets'):
        D[c] = pd.to_numeric(D.get(c), errors='coerce')
    fwd = D[D['goes_forward']]
    gate = t['sector_gate']['ranked_if_relevance_in']
    S = fwd[(fwd['status'] == 'Shortlist') & fwd['relevance'].isin(gate)].copy()
    check = fwd[(fwd['status'] == 'Shortlist') & ~fwd['relevance'].isin(gate)].copy()
    building = fwd[(fwd['status'] == 'Watchlist (loss-making)') & fwd['relevance'].isin(gate)].copy()
    funnel.update(profitable_ranked=len(S), needs_sector_check=len(check), loss_making=len(building))
    if len(S):
        S = SC.score_frame(S, t['scoring_weights'])
        cf = S.apply(SC.confidence, axis=1)
        S['confidence'], S['confidence_reasons'] = [c[0] for c in cf], [c[1] for c in cf]
    else:
        S = S.assign(score=[], confidence=[], confidence_reasons=[], **{f'pts_{k}': [] for k in t['scoring_weights']})
    S['business_type_label'] = S['business_type'].map(lambda x: t['business_types'][x]['label'])
    MO = f'{ROOT}/config/sectors/{sector}_owners.csv'   # ownership checked by hand (deep pass) overrides the register guess
    if os.path.exists(MO) and len(S):
        O = pd.read_csv(MO, dtype={'CompanyNumber': str}).fillna('').drop_duplicates('CompanyNumber', keep='last').set_index('CompanyNumber')
        for i in S.index[S['CompanyNumber'].isin(O.index)]:
            o = O.loc[S.at[i, 'CompanyNumber']]
            S.at[i, 'ownership'], S.at[i, 'owner_chain'] = o['ownership'], o['owner_chain']
            if o['note']:
                S.at[i, 'relevance_reason'] = f"{S.at[i, 'relevance_reason']}. Ownership checked {o['checked_on']}: {o['note']}"
        print(f'{sector}: {S["CompanyNumber"].isin(O.index).sum()} owners checked by hand', flush=True)
    S['accessibility'] = S['ownership'].map(t['accessibility']).fillna('Check')
    # ties on score are broken by EBITDA, then company number, so a rerun with nothing changed keeps every rank
    S = S.sort_values(['score', 'ebitda', 'CompanyNumber'], ascending=[False, False, True], na_position='last', kind='mergesort').reset_index(drop=True)
    S.insert(0, 'rank', S.index + 1)
    S['scored_on'] = datetime.date.today().isoformat()
    S['method_version'] = 'v4-first-pass'
    cols = (['rank', 'CompanyName', 'CompanyNumber', 'score'] + [f'pts_{k}' for k in t['scoring_weights']] +
            ['confidence', 'confidence_reasons', 'business_type_label', 'accessibility', 'ownership', 'owner_chain', 'relevance',
             'relevance_reason', 'segment', 'code', 'turnover', 'turnover_growth', 'ebitda', 'ebitda_margin', 'ebitda_basis',
             'figures_source', 'cash', 'net_assets', 'data_flags', 'growth_basis', 'revenue_visibility_basis',
             'RegAddress.PostTown', 'RegAddress.PostCode', 'accounts_filed', 'contract_end_year', 'scored_on', 'method_version'])
    S[[c for c in cols if c in S.columns]].to_csv(f'{BASE}/{sector}/ranking_provisional.csv', index=False)
    keep = ['CompanyName', 'CompanyNumber', 'relevance', 'relevance_reason', 'segment', 'turnover', 'ebitda', 'ownership']
    check[keep].to_csv(f'{BASE}/{sector}/sector_check.csv', index=False)
    building[keep].to_csv(f'{BASE}/{sector}/loss_making.csv', index=False)
    D[~D['goes_forward']][['CompanyName', 'CompanyNumber', 'segment', 'turnover', 'excluded_reason']].to_csv(f'{BASE}/{sector}/excluded.csv', index=False)
    D[D['goes_forward']].to_csv(f'{BASE}/{sector}/candidates.csv', index=False)   # full figures, for the three-year read
    real = S[S['accessibility'].str.startswith(('High', 'Medium'))]
    funnel.update(realistic_targets=int(len(real)), realistic_in_thesis=int((real['relevance'] == 'IN').sum()),
                  by_ownership=S['ownership'].value_counts().to_dict(), by_type=S['business_type'].value_counts().to_dict(),
                  by_segment=S['segment'].value_counts().to_dict(), confidence=S['confidence'].value_counts().to_dict(),
                  built=datetime.date.today().isoformat())
    json.dump(funnel, open(f'{BASE}/{sector}/funnel.json', 'w'), indent=1, default=str)
    print(json.dumps(funnel, indent=1, default=str))
    print(S[['rank', 'CompanyName', 'score', 'business_type', 'relevance', 'confidence', 'accessibility']].head(15).to_string(index=False))


def ownership_lookup():
    """The register walk from clean.py: who controls the company, up to four levels."""
    import requests, time
    key = os.environ['CH_API_KEY'].strip()
    API = 'https://api.company-information.service.gov.uk'
    sess, last, cache = requests.Session(), [0.0], {}
    sess.auth = (key, '')
    UK = ('united kingdom', 'england', 'wales', 'scotland', 'northern ireland', 'great britain', 'companies house', 'registrar of companies', 'uk')
    SPONSOR = r'\b(BIDCO|TOPCO|MIDCO|HOLDCO|CAPITAL|PARTNERS|EQUITY|INVESTMENTS?|ACQUISITIONS?|L\.?P\.?|FUND|INFRASTRUCTURE)\b'

    def get(url, **kw):
        r = None
        for _ in range(5):
            wait = 0.55 - (time.time() - last[0])
            if wait > 0:
                time.sleep(wait)
            last[0] = time.time()
            try:
                r = sess.get(url, timeout=60, **kw)
            except requests.RequestException:
                time.sleep(5)
                continue
            if r.status_code == 429:
                time.sleep(60)
                continue
            return r
        return r

    def psc(num):
        if num not in cache:
            r = get(f'{API}/company/{num}/persons-with-significant-control', params={'items_per_page': 25})
            cache[num] = [i for i in r.json().get('items', []) if not i.get('ceased_on')] if (r is not None and r.status_code == 200) else None
        return cache[num]

    def uk_number(reg):
        reg = re.sub(r'\s', '', str(reg or '')).upper()
        if re.fullmatch(r'\d{5,8}', reg):
            return reg.zfill(8)
        return reg if re.fullmatch(r'(SC|NI|OC|SO)\d{6}', reg) else None

    def walk(num):
        chain, numbers, since, current, seen = [], [], None, num, {num}
        for level in range(4):
            items = psc(current)
            if items is None:
                return 'Unknown', chain, numbers, since
            corps = [i for i in items if 'corporate' in i.get('kind', '') or 'legal-person' in i.get('kind', '')]
            people = [i for i in items if 'individual' in i.get('kind', '')]
            if not corps:
                if people:
                    if level == 0:
                        return 'Founder or family-owned', chain, numbers, min((i.get('notified_on') or '') for i in people) or None
                    return 'UK group, owner-managed', chain, numbers, since
                return 'Unknown', chain, numbers, since
            c = corps[0]
            ident = c.get('identification', {}) or {}
            chain.append(c.get('name', ''))
            if level == 0:
                since = c.get('notified_on')
            place = ' '.join(str(ident.get(k, '')) for k in ('country_registered', 'place_registered', 'legal_authority')).lower()
            is_uk = any(w in place for w in UK)
            if place.strip() and not is_uk:
                return 'Foreign-owned subsidiary', chain, numbers, since
            nxt = uk_number(ident.get('registration_number'))
            if not is_uk and not nxt:
                return 'Foreign-owned subsidiary', chain, numbers, since
            if not nxt or nxt in seen:
                return 'UK group, owner-managed', chain, numbers, since
            seen.add(nxt)
            numbers.append(nxt)
            current = nxt
        return 'UK group, owner-managed', chain, numbers, since

    def own(num):
        kind, chain, numbers, since = walk(num)
        if any(re.search(r'\bEOT\b|EMPLOYEE OWNERSHIP|EMPLOYEE BENEFIT|EMPLOYEE TRUST', n.upper()) for n in chain):
            kind = 'Employee-owned (EOT)'
        elif any(re.search(SPONSOR, n.upper()) for n in chain):
            kind = 'Likely sponsor-owned (check)'
        return kind, chain, numbers, since
    return own


# ---------------------------------------------------------------- scanned accounts (OCR)
OCR_DIR = f'{BASE}/ocr/text'
OCR_FIN = f'{BASE}/ocr/ocr_financials.csv'


def ocr_todo():
    """Scanned (PDF) latest accounts in every new sector, once per company; codes listed in a thesis's ocr_skip_codes are left out."""
    rows = []
    for s in NEW:
        t = thesis(s)
        skip = set(t['first_pass'].get('ocr_skip_codes', []))
        U = pfi_filter(pd.read_csv(f'{BASE}/{s}/universe.csv', dtype={'CompanyNumber': str, 'code': str}), t)
        for p in glob.glob(f'{BASE}/{s}/financials_*.csv'):
            F = pd.read_csv(p, dtype={'CompanyNumber': str})
            F = F[F['format'] == 'pdf'].merge(U[['CompanyNumber', 'CompanyName', 'code']], on='CompanyNumber')
            keep = ~F['code'].isin(skip)
            if t['first_pass'].get('ocr_include_names'):   # a skipped code still read when the name points into the sector
                keep |= F['CompanyName'].str.contains(t['first_pass']['ocr_include_names'], case=False, regex=True, na=False)
            rows.append(F[keep][['CompanyNumber', 'CompanyName', 'accounts_filed']])
    return pd.concat(rows).drop_duplicates('CompanyNumber').sort_values('CompanyNumber').reset_index(drop=True)


def ocr_fetch_shard():
    import tempfile, time
    import ocr_fetch as O
    A = O.A
    os.makedirs(OCR_DIR, exist_ok=True)
    todo = ocr_todo()
    print(f'{len(todo)} scanned filings across {", ".join(NEW)}', flush=True)
    todo = todo[todo.index % SHARDS == SHARD]
    print(f'Shard {SHARD + 1} of {SHARDS}: {len(todo)}', flush=True)
    for _, co in todo.iterrows():
        num, t0 = co['CompanyNumber'], time.time()
        item, err = A.latest_accounts(num)
        if not item:
            continue
        path = f"{OCR_DIR}/{num}_{item.get('date')}.txt"
        if os.path.exists(path):
            continue
        doc_id = item['links']['document_metadata'].rstrip('/').split('/')[-1]
        r = A.get(A.DOC_API + doc_id + '/content', headers={'Accept': 'application/pdf'})
        if r is None or r.status_code != 200 or not r.content.startswith(b'%PDF'):
            continue
        with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
            f.write(r.content)
            f.flush()
            n = O.pages_in(f.name)
            layer = O.text_layer(f.name, n)
            if sum(len(x.strip()) for x in layer) > 300 * max(1, min(n, 5)):
                pages, how = layer, 'text layer'
            else:
                pages, how = O.ocr_pages(f.name, n), 'OCR'
        open(path, 'w').write(''.join(f'=== page {i + 1} ===\n{x}\n' for i, x in enumerate(pages) if x.strip()))
        print(f"{co['CompanyName']}: {how}, {n} pages, {round(time.time() - t0)}s", flush=True)


ACTIVITY = re.compile(r'principal activit(?:y|ies)[^.]{0,40}?(?:is|was|were|are|continued to be|consists? of|comprises?)\s*([^.]{10,300})', re.I)


def ocr_parse_all():
    """Figures from the saved text (ocr_parse.py rules and checks), plus the principal activity sentence."""
    import ocr_parse as P
    rows = []
    for path in sorted(glob.glob(f'{OCR_DIR}/*.txt')):
        num, filed = os.path.basename(path)[:-4].rsplit('_', 1)
        text = open(path, errors='ignore').read()
        o = P.parse(text)
        o.update({'CompanyNumber': num, 'filed': filed})
        o['currency'] = o.pop('page_currency', None) or P.currency_of(text)
        if 'problem' not in o:
            o['problem'] = P.checks(o)
        op, da = o.get('operating_profit'), o.get('da_total')
        if op is not None and da:
            o['ebitda'], o['ebitda_basis'] = op + da, 'Operating profit + D&A (OCR)'
        elif op is not None:
            o['ebitda'], o['ebitda_basis'] = op, 'ESTIMATE: operating profit only (OCR, no D&A found)'
        o['figures_source'] = 'OCR, check'
        m = ACTIVITY.search(re.sub(r'\s+', ' ', text))
        o['activity_text'] = m.group(1).strip()[:300] if m else None
        rows.append(o)
    cols = ['CompanyNumber', 'filed', 'period_text', 'currency', 'unit', 'turnover', 'turnover_prior', 'operating_profit',
            'profit_before_tax', 'depreciation', 'amortisation', 'da_total', 'ebitda', 'ebitda_basis', 'cash', 'net_assets',
            'figures_source', 'problem', 'activity_text']
    R = pd.DataFrame(rows).reindex(columns=cols)
    R.to_csv(OCR_FIN, index=False)
    ok = R[R['problem'].fillna('') == '']
    print(f'Read {len(R)} scanned filings: turnover for {len(ok)}, operating profit for {ok["operating_profit"].notna().sum()}, '
          f'activity for {R["activity_text"].notna().sum()}')


# ---------------------------------------------------------------- three years of accounts (machine half of the deep pass)
HROOT = os.environ.get('FP_HIST') or f'{BASE}/history_root'   # data/sectors/history_long for the longer read of the top companies
TOP_N = int(os.environ.get('TOP_N', '0') or 0)   # history_prep: only the top N ranked companies per sector (0 = all ranked and loss-making)


def hist_sandbox():
    """A small copy of the repository layout so the digital history scripts (history_fetch, history_parse, history)
    run unchanged on the new sectors: same code, but their data/ folder is data/sectors/history_root/data."""
    import shutil
    os.makedirs(f'{HROOT}/data/outputs', exist_ok=True)
    os.makedirs(f'{HROOT}/data/history/text', exist_ok=True)
    os.makedirs(f'{HROOT}/data/deep_dive', exist_ok=True)
    shutil.copytree(f'{ROOT}/scripts', f'{HROOT}/scripts', dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    if not os.path.lexists(f'{HROOT}/config'):
        os.symlink(os.path.relpath(f'{ROOT}/config', HROOT), f'{HROOT}/config')
    os.makedirs(OCR_DIR, exist_ok=True)
    if not os.path.lexists(f'{HROOT}/data/ocr'):
        os.makedirs(f'{HROOT}/data', exist_ok=True)
        os.makedirs(f'{BASE}/ocr', exist_ok=True)
        os.symlink(os.path.relpath(f'{BASE}/ocr', f'{HROOT}/data'), f'{HROOT}/data/ocr')   # scans already read are not downloaded again


def history_prep():
    """Companies whose three years are read: every ranked or loss-making company in a new sector."""
    hist_sandbox()
    rows = []
    for s in NEW:
        p = f'{BASE}/{s}/candidates.csv'
        if os.path.exists(p):
            d = pd.read_csv(p, dtype={'CompanyNumber': str})
            d = d[d['relevance'].isin(['IN', 'ADJACENT']) & d['status'].isin(['Shortlist', 'Watchlist (loss-making)'])]
            if TOP_N:
                top = pd.read_csv(f'{BASE}/{s}/ranking_provisional.csv', dtype={'CompanyNumber': str}).head(TOP_N)['CompanyNumber']
                d = d[d['CompanyNumber'].isin(top)]
            rows.append(d.assign(sector=s))
    C = pd.concat(rows).drop_duplicates('CompanyNumber')
    C['goes_forward'] = True
    C.to_csv(f'{HROOT}/data/outputs/candidates_clean.csv', index=False)
    print(f'{len(C)} companies to read three years for:', C['sector'].value_counts().to_dict(), flush=True)


def run_script(name):
    import subprocess
    r = subprocess.run([sys.executable, f'{HROOT}/scripts/{name}'], env=os.environ.copy())
    if r.returncode:
        raise SystemExit(f'{name} failed')


def history_build():
    hist_sandbox()
    for kind in ('facts', 'filings'):
        parts = [pd.read_csv(p, dtype={'CompanyNumber': str}) for p in sorted(glob.glob(f'{HROOT}/data/history/{kind}_*.csv')) if os.path.getsize(p) > 2]
        if parts:
            pd.concat(parts, ignore_index=True).to_csv(f'{HROOT}/data/history/{kind}.csv', index=False)
        for p in glob.glob(f'{HROOT}/data/history/{kind}_*.csv'):
            os.remove(p)
    run_script('history_parse.py')
    run_script('history.py')


# ---------------------------------------------------------------- weekly refresh (scripts run by .github/workflows/sectors_weekly.yml)
def read_one(num):
    """Latest accounts of one company, as the read stage does; a scan is read by OCR straight away."""
    import accounts as A
    from universe_extend import activity
    row = {'CompanyNumber': num}
    item, err = A.latest_accounts(num)
    if item:
        row.update(accounts_type=item.get('type'), accounts_filed=item.get('date'),
                   accounts_kind=(item.get('description') or '').replace('accounts-with-accounts-type-', ''))
        raw, fmt, err = A.fetch_document(item['links']['document_metadata'])
        row['format'] = fmt
        if raw:
            try:
                row.update(A.parse_ixbrl(raw))
                if row.get('turnover') is None:
                    for k, v in A.from_text(raw).items():
                        if row.get(k) is None:
                            row[k] = v
                else:
                    row['figures_source'] = 'Tagged'
                row['currency'] = A.currency_of(raw)
                row['activity_text'] = activity(raw)
            except Exception as e:
                err = f'parse error: {e}'
    row['error'] = err
    return A.classify(A.add_ebitda(row))


def refresh():
    """Every company in the new sectors' lists: new accounts filed since they were last read are read again
    (scans by OCR); then exit signals for the ranked companies. Run weekly, before the rescore."""
    import accounts as A
    since = (datetime.date.today() - datetime.timedelta(days=int(os.environ.get('LOOKBACK_DAYS', '8')))).isoformat()
    log, todo_ocr = [], []
    for s in NEW:
        os.environ['SECTOR'] = s
        U = pfi_filter(pd.read_csv(f'{BASE}/{s}/universe.csv', dtype={'CompanyNumber': str}), thesis(s))
        F = pd.concat([pd.read_csv(p, dtype={'CompanyNumber': str}) for p in sorted(glob.glob(f'{BASE}/{s}/financials_*.csv'))])
        last = F.drop_duplicates('CompanyNumber', keep='last').set_index('CompanyNumber')['accounts_filed'].astype(str).to_dict()
        new = []
        for num in U['CompanyNumber']:
            r = A.get(f'{A.API}/company/{num}/filing-history', params={'category': 'accounts', 'items_per_page': 5})
            items = [i for i in (r.json().get('items', []) if r is not None and r.status_code == 200 else [])
                     if i.get('type') == 'AA' and 'interim' not in str(i.get('description', '')).lower()]   # interim accounts are not a year's results
            if items and str(items[0].get('date')) > str(last.get(num, ''))[:10]:
                new.append(num)
        rows = [read_one(n) for n in new]
        if rows:
            up = f'{BASE}/{s}/financials_updates.csv'
            old = pd.read_csv(up, dtype={'CompanyNumber': str}) if os.path.exists(up) else pd.DataFrame()
            R = pd.DataFrame(rows)
            pd.concat([old[~old['CompanyNumber'].isin(R['CompanyNumber'])] if len(old) else old, R]).to_csv(up, index=False)
            todo_ocr += [r['CompanyNumber'] for r in rows if r.get('format') == 'pdf']
        names = dict(zip(U['CompanyNumber'], U['CompanyName']))
        log += [{'sector': s, 'CompanyNumber': n, 'CompanyName': names.get(n), 'event': 'new accounts filed'} for n in new]
        print(f'{s}: {len(new)} companies filed new accounts', flush=True)
    if todo_ocr:   # read the new scans now, then parse every scan again
        import tempfile, ocr_fetch as O
        os.makedirs(OCR_DIR, exist_ok=True)
        for num in todo_ocr:
            item, _ = A.latest_accounts(num)
            if not item:
                continue
            doc_id = item['links']['document_metadata'].rstrip('/').split('/')[-1]
            r = A.get(A.DOC_API + doc_id + '/content', headers={'Accept': 'application/pdf'})
            if r is None or r.status_code != 200 or not r.content.startswith(b'%PDF'):
                continue
            with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
                f.write(r.content)
                f.flush()
                n = O.pages_in(f.name)
                layer = O.text_layer(f.name, n)
                pages = layer if sum(len(x.strip()) for x in layer) > 300 * max(1, min(n, 5)) else O.ocr_pages(f.name, n)
            open(f"{OCR_DIR}/{num}_{item.get('date')}.txt", 'w').write(''.join(f'=== page {i + 1} ===\n{x}\n' for i, x in enumerate(pages) if x.strip()))
        ocr_parse_all()
    log += exit_signals(since)
    pd.DataFrame(log, columns=['sector', 'CompanyNumber', 'CompanyName', 'event']).to_csv(f'{BASE}/weekly_events.csv', index=False)


def exit_signals(since):
    """Reasons to look (not proof), for ranked companies: a new owner on the register, or a new charge (bank or fund debt)."""
    import accounts as A
    own = ownership_lookup()
    out = []
    for s in NEW:
        p = f'{BASE}/{s}/ranking_provisional.csv'
        if not os.path.exists(p):
            continue
        R = pd.read_csv(p, dtype={'CompanyNumber': str})
        # the owner chain is compared with the register chain seen LAST week (register_owners.csv), not with our own
        # owner text, which is written by hand; a company seen for the first time sets its baseline and gives no signal
        RO = f'{BASE}/{s}/register_owners.csv'
        seen = dict(pd.read_csv(RO, dtype=str).fillna('').values) if os.path.exists(RO) else {}
        now = {}
        for _, r in R.iterrows():
            num = r['CompanyNumber']
            kind, chain, _, _ = own(num)
            now[num] = ' > '.join(chain) if chain else ''
            if num in seen and now[num] and seen[num] and now[num] != seen[num]:
                out.append({'sector': s, 'CompanyNumber': num, 'CompanyName': r['CompanyName'], 'event': f'owner changed on the register: now {chain[0]}'})
            c = A.get(f'{A.API}/company/{num}/charges', params={'items_per_page': 10})
            for ch in (c.json().get('items', []) if c is not None and c.status_code == 200 else []):
                if str(ch.get('created_on') or '') >= since:
                    firms = [x.get('name', '') for x in ch.get('persons_entitled', [])
                             if re.search(r'\b(LIMITED|LTD|PLC|LLP|L\.?P\.?|BANK|TRUSTEES?|CAPITAL|FUND|S\.?A\.?|N\.?V\.?|AG|GMBH|INC)\b', x.get('name', '').upper())]
                    who = ', '.join(firms) or 'a lender (name not shown)'   # individuals are never named
                    out.append({'sector': s, 'CompanyNumber': num, 'CompanyName': r['CompanyName'], 'event': f'new charge registered in favour of {who}'})
        seen.update(now)
        pd.DataFrame(sorted(seen.items()), columns=['CompanyNumber', 'register_chain']).to_csv(RO, index=False)
    print(f'{len(out)} exit signals', flush=True)
    return out


def weekly_note():
    """data/sectors/updates/update_<date>.md: new filings, exit signals and top 10 moves per sector since the last ranking."""
    today = datetime.date.today().isoformat()
    os.makedirs(f'{BASE}/updates', exist_ok=True)
    E = pd.read_csv(f'{BASE}/weekly_events.csv', dtype={'CompanyNumber': str}) if os.path.exists(f'{BASE}/weekly_events.csv') else pd.DataFrame(columns=['sector', 'CompanyName', 'event'])
    lines = [f'# New sectors: weekly update {today} (provisional rankings)', '']
    for s in NEW:
        p = f'{BASE}/{s}/ranking_provisional.csv'
        if not os.path.exists(p):
            continue
        R = pd.read_csv(p, dtype={'CompanyNumber': str})
        prev_p = sorted(glob.glob(f'{BASE}/{s}/rankings/ranking_*.csv'))
        prev = pd.read_csv(prev_p[-1], dtype={'CompanyNumber': str}) if prev_p else R
        top, ptop = set(R.head(10)['CompanyName']), set(prev.head(10)['CompanyName'])
        lines += [f'## {thesis(s)["sub_sector"]}', '',
                  f'Top 10 entries: {", ".join(sorted(top - ptop)) or "none"}. Exits: {", ".join(sorted(ptop - top)) or "none"}.', '']
        # only what matters to a buyer: ranked companies that filed or show a signal, newcomers, leavers; the rest is a
        # count (every event stays in weekly_events.csv)
        ev = E[E['sector'] == s]
        rank_now = dict(zip(R['CompanyNumber'], R['rank']))
        rank_was = dict(zip(prev['CompanyNumber'], prev['rank']))
        def move(n):
            now, was = int(rank_now[n]), rank_was.get(n)
            if was is None or pd.isna(was):
                return f'#{now}, new to the ranking'
            was = int(was)
            return f'#{now}, ' + ('unchanged' if now == was else f'up from #{was}' if now < was else f'down from #{was}')
        mine = ev[ev['CompanyNumber'].isin(rank_now)]
        filed = mine[mine['event'].str.startswith('new accounts')]
        signals = mine[~mine['event'].str.startswith('new accounts')]
        new_in = R[~R['CompanyNumber'].isin(rank_was)] if prev_p else R.iloc[0:0]
        left = prev[~prev['CompanyNumber'].isin(rank_now)] if prev_p else prev.iloc[0:0]
        if len(signals):
            lines += ['**Exit signals (ranked companies)**', ''] + [f'- {r.CompanyName} ({move(r.CompanyNumber)}): {r.event}' for r in signals.itertuples()] + ['']
        if len(filed):
            lines += ['**New accounts filed (ranked companies)**', ''] + [f'- {r.CompanyName}: {move(r.CompanyNumber)}' for r in filed.drop_duplicates('CompanyNumber').itertuples()] + ['']
        if len(new_in):
            lines += ['**New to the ranking**', ''] + [f'- {r.CompanyName}: #{int(r["rank"])}' for _, r in new_in.iterrows()] + ['']
        if len(left):
            lines += ['**Left the ranking**', ''] + [f'- {r.CompanyName} (was #{int(r["rank"])})' for _, r in left.iterrows()] + ['']
        rest = ev[~ev['CompanyNumber'].isin(rank_now)]
        if len(rest):
            nf = int(rest['event'].str.startswith('new accounts').sum())
            lines += [f'{rest["CompanyNumber"].nunique()} other companies in the list had news ({nf} filings, {len(rest) - nf} register changes); '
                      'none of them is ranked. Full list: data/sectors/weekly_events.csv.', '']
        if not (len(mine) or len(new_in) or len(left)):
            lines += ['No change for ranked companies this week.', '']
        os.makedirs(f'{BASE}/{s}/rankings', exist_ok=True)
        R.to_csv(f'{BASE}/{s}/rankings/ranking_{today}.csv', index=False)
    lines.append('*Signals are reasons to look, not proof. Names of individuals are left out.*')
    open(f'{BASE}/updates/update_{today}.md', 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


# ---------------------------------------------------------------- groups: read the UK holding companies' accounts
def hand_figures(F, sector, classify=True):
    """Figures read by hand from the filing (config/sectors/<sector>_figures.csv), where OCR missed or misread them or
    the period is not 12 months; applied to company and group rows alike."""
    FX = f'{ROOT}/config/sectors/{sector}_figures.csv'
    if not os.path.exists(FX) or not len(F):
        return F
    import accounts as A
    F = F.copy()
    X = pd.read_csv(FX, dtype={'CompanyNumber': str, 'filed': str})
    done = 0
    for num, g in X.groupby('CompanyNumber'):
        m = F.index[F['CompanyNumber'] == num]
        if not len(m):
            continue
        i, done = m[0], done + 1
        for _, x in g.iterrows():
            F.at[i, x['field']] = x['value'] if x['field'] in ('ebitda_basis',) else float(x['value'])
        F.at[i, 'figures_source'] = f"Read by hand from the filing ({g['filed'].iloc[0]}): corrected by hand"
        if classify:
            row = A.classify({k: (None if (not isinstance(v, str) and pd.isna(v)) else v) for k, v in F.loc[i].to_dict().items()})
            for k in ('in_size_band', 'ebitda_margin', 'turnover_growth', 'status'):
                F.at[i, k] = row[k]
        else:
            t, tp, e = F.at[i, 'turnover'], F.at[i, 'turnover_prior'], F.at[i, 'ebitda']
            F.at[i, 'turnover_growth'] = round(t / tp - 1, 3) if pd.notna(t) and pd.notna(tp) and tp else None
            F.at[i, 'ebitda_margin'] = round(e / t, 3) if pd.notna(e) and pd.notna(t) and t else None
    if done:
        print(f'{sector}: figures read by hand for {done} rows', flush=True)
    return F


def scale_periods(F, sector):
    """Accounts that do not cover 12 months (from the live register check) are scaled to a 12-month year, unless the
    figures were already set by hand. Only applied where the register's period end matches the accounts we ranked."""
    RC = f'{BASE}/{sector}/register_check.csv'
    if not os.path.exists(RC) or not len(F) or 'period_end' not in F.columns:
        return F
    R = pd.read_csv(RC, dtype={'CompanyNumber': str})
    R = R[R['period_months'].notna() & ((R['period_months'] - 12).abs() > 0.6)]
    FX = f'{ROOT}/config/sectors/{sector}_figures.csv'
    hand = set(pd.read_csv(FX, dtype={'CompanyNumber': str})['CompanyNumber']) if os.path.exists(FX) else set()
    import accounts as A
    F = F.copy(); done = 0
    for _, r in R.iterrows():
        if r['CompanyNumber'] in hand:
            continue
        pe = F['period_end'] if 'made_up_to' not in F.columns else F['period_end'].fillna(F['made_up_to'])
        same = pe.astype(str).str[:10] == str(r['period_end'])[:10]
        if 'accounts_filed' in F.columns and pd.notna(r.get('latest_accounts_filed')):   # period unknown: same filing
            same |= pe.isna() & (F['accounts_filed'].astype(str).str[:10] == str(r['latest_accounts_filed'])[:10])
        m = F.index[(F['CompanyNumber'] == r['CompanyNumber']) & same]
        if not len(m):
            continue
        i, k = m[0], 12.0 / float(r['period_months'])
        for c in ('turnover', 'operating_profit', 'ebitda', 'gross_profit', 'profit_before_tax', 'staff_costs', 'da_total', 'depreciation', 'amortisation'):
            if c in F.columns and pd.notna(F.at[i, c]):
                F.at[i, c] = float(F.at[i, c]) * k
        F.at[i, 'figures_source'] = f"{F.at[i, 'figures_source']}; scaled to 12 months from a {r['period_months']:.0f}-month period"
        row = A.classify({c: (None if (not isinstance(v, str) and pd.isna(v)) else v) for c, v in F.loc[i].to_dict().items()})
        for c in ('in_size_band', 'ebitda_margin', 'turnover_growth', 'status'):
            F.at[i, c] = row[c]
        done += 1
    if done:
        print(f'{sector}: {done} accounts scaled to 12 months', flush=True)
    return F


def read_groups(sector):
    """Holding companies read so far for a sector: groups.csv plus the files of parallel jobs (groups_part<N>.csv)."""
    import glob
    fs = [f for f in [f'{BASE}/{sector}/groups.csv'] + sorted(glob.glob(f'{BASE}/{sector}/groups_part*.csv')) if os.path.exists(f)]
    if not fs:
        return pd.DataFrame(columns=['CompanyNumber'])
    G = pd.concat([pd.read_csv(f, dtype={'CompanyNumber': str}) for f in fs], ignore_index=True).drop_duplicates('CompanyNumber', keep='last')
    return scale_periods(hand_figures(G, sector, classify=False), sector) if STAGE != 'groups' else G


def groups():
    """Every UK holding company above a company going forward (parent numbers from the register walk in the last
    score run): name and latest accounts, scans by OCR. Saved to data/sectors/<sector>/groups.csv; companies read
    before are not read again unless they filed since."""
    import tempfile, accounts as A, ocr_fetch as O
    for s in NEW:
        os.environ['SECTOR'] = s
        p = f'{BASE}/{s}/candidates.csv'
        if not os.path.exists(p):
            continue
        C = pd.read_csv(p, dtype={'CompanyNumber': str, 'parent_numbers': str})
        C = C[C['relevance'].isin(['IN', 'ADJACENT'])]
        parents = sorted({x for v in C['parent_numbers'].fillna('') for x in v.split('|') if x})
        if SHARDS > 1:   # split the holding companies across parallel jobs; each job keeps its own file
            parents = parents[SHARD::SHARDS]
            GP = f'{BASE}/{s}/groups_part{SHARD}.csv'
        else:
            GP = f'{BASE}/{s}/groups.csv'
        old = read_groups(s)
        rows = []
        for num in parents:
            prof = A.get(f'{A.API}/company/{num}')
            pj = prof.json() if prof is not None and prof.status_code == 200 else {}
            filed = ((pj.get('accounts') or {}).get('last_accounts') or {}).get('made_up_to')
            prev = old[old['CompanyNumber'] == num]
            if len(prev) and str(prev.iloc[-1].get('made_up_to')) == str(filed):
                continue
            row = read_one(num)
            row.update(CompanyName=pj.get('company_name', ''), made_up_to=filed)
            if row.get('format') == 'pdf':
                item, _ = A.latest_accounts(num)
                if item:
                    doc_id = item['links']['document_metadata'].rstrip('/').split('/')[-1]
                    r = A.get(A.DOC_API + doc_id + '/content', headers={'Accept': 'application/pdf'})
                    if r is not None and r.status_code == 200 and r.content.startswith(b'%PDF'):
                        os.makedirs(OCR_DIR, exist_ok=True)
                        with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
                            f.write(r.content)
                            f.flush()
                            n = O.pages_in(f.name)
                            layer = O.text_layer(f.name, n)
                            pages = layer if sum(len(x.strip()) for x in layer) > 300 * max(1, min(n, 5)) else O.ocr_pages(f.name, min(n, 40))   # the group P&L sits in the first 40 pages
                        open(f"{OCR_DIR}/{num}_{item.get('date')}.txt", 'w').write(''.join(f'=== page {i + 1} ===\n{x}\n' for i, x in enumerate(pages) if x.strip()))
            rows.append(row)
            if len(rows) % 20 == 0:   # save as we go, so a timeout keeps what was read
                pd.concat([old[~old['CompanyNumber'].isin([r['CompanyNumber'] for r in rows])], pd.DataFrame(rows)],
                          ignore_index=True).to_csv(GP, index=False)
                print(f'{s}: {len(rows)} holding companies read so far', flush=True)
        G = pd.concat([old[~old['CompanyNumber'].isin([r['CompanyNumber'] for r in rows])], pd.DataFrame(rows)], ignore_index=True)
        if (G.get('format') == 'pdf').any():   # fill the figures of scanned group accounts
            ocr_parse_all()
            import ocr_apply
            ocr_apply.OCR = OCR_FIN
            G = ocr_apply.apply_ocr(G)
        G.to_csv(GP, index=False)
        kinds = G['accounts_kind'].fillna('').str.contains('group').sum() if 'accounts_kind' in G else 0
        print(f'{s}: {len(parents)} UK holding companies, {len(rows)} read now, {kinds} file group accounts', flush=True)


# ---------------------------------------------------------------- where real deal targets are registered
def deal_codes():
    """For each deal in config/deals/<sector>.csv without a company number: search Companies House by name, take the
    best active match and record its industry codes. Shows which codes the sector lists miss (data/sectors/deal_codes.csv)."""
    import accounts as A
    out = []
    for s in NEW:
        p = f'{ROOT}/config/deals/{s}.csv'
        if not os.path.exists(p):
            continue
        codes = set(thesis(s)['first_pass']['codes'])
        D = pd.read_csv(p, dtype=str).fillna('')
        for _, d in D.iterrows():
            names = [n.strip() for n in d['registered_name'].split(';') if n.strip()] or [re.sub(r'\s*\(.*$', '', d['target']).strip()]
            best = None
            for q in names:
                r = A.get(f'{A.API}/search/companies', params={'q': q, 'items_per_page': 10})
                items = r.json().get('items', []) if r is not None and r.status_code == 200 else []
                want = [w for w in norm_name(q).split() if w not in ('GROUP', 'HOLDINGS', 'HOLDING', 'UK', 'SERVICES')][:2]
                for it in items:
                    title = norm_name(it.get('title', ''))
                    if it.get('company_status') == 'active' and want and all(w in title.split() for w in want):
                        best = it
                        break
                if best:
                    break
            row = {'sector': s, 'target': d['target'], 'deal_number': d.get('CompanyNumber', ''), 'buyer_type': d.get('buyer_type', '')}
            if best:
                prof = A.get(f"{A.API}/company/{best['company_number']}")
                sic = (prof.json().get('sic_codes', []) if prof is not None and prof.status_code == 200 else [])
                row.update(found_name=best.get('title'), found_number=best['company_number'], sic_codes=' '.join(sic),
                           in_sector_codes=any(c in codes for c in sic))
            else:
                row.update(found_name='', found_number='', sic_codes='', in_sector_codes='')
            out.append(row)
    O = pd.DataFrame(out)
    O.to_csv(f'{BASE}/deal_codes.csv', index=False)
    miss = O[(O['in_sector_codes'] == False) & (O['sic_codes'] != '')]
    print(f'{len(O)} deals: {(O["found_number"] != "").sum()} found on the register, {len(miss)} registered under codes the sector lists do not cover')
    print('Codes the lists miss, most common first:', pd.Series(' '.join(miss['sic_codes']).split()).value_counts().head(15).to_dict())


# ---------------------------------------------------------------- summary
def summary():
    lines = ['# First pass: new sectors (provisional)', '',
             f'Built {datetime.date.today().isoformat()}. Same scoring as digital (method v4) with each sector\'s settings in config/thesis/. '
             'Nothing checked by hand: one year of accounts, automatic sector calls, ownership from the register. '
             'Realistic targets = ranked companies whose ownership reads privately owned by individuals, sponsor-owned or owned through a UK holding company.', '',
             '| Sector | Companies under the codes | Accounts read (of which by OCR) | In the £10-250m band | Ranked (profitable, in sector) | Realistic targets | of which IN the thesis | Loss-making | Needs a sector check |',
             '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for s in NEW:
        p = f'{BASE}/{s}/funnel.json'
        if not os.path.exists(p):
            lines.append(f'| {s} | not run | | | | | | | |')
            continue
        f = json.load(open(p))
        lines.append(f"| {s} | {f['universe']} | {f['accounts_read']} ({f.get('read_by_ocr', 0)}) | {f['in_size_band']} | {f['profitable_ranked']} | {f['realistic_targets']} | "
                     f"{f['realistic_in_thesis']} | {f['loss_making']} | {f['needs_sector_check']} |")
    open(f'{BASE}/first_pass_summary.md', 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    if STAGE == 'list':
        list_all()
    elif STAGE == 'read':
        read_shard(os.environ['SECTOR'])
    elif STAGE == 'score':
        for s in NEW:
            score_sector(s)
        summary()
    elif STAGE == 'summary':
        summary()
    elif STAGE == 'ocr_fetch':
        ocr_fetch_shard()
    elif STAGE == 'ocr_parse':
        ocr_parse_all()
    elif STAGE == 'history_prep':
        history_prep()
    elif STAGE == 'history_fetch':
        hist_sandbox()
        run_script('history_fetch.py')
    elif STAGE == 'history_build':
        history_build()
    elif STAGE == 'refresh':
        refresh()
    elif STAGE == 'weekly_note':
        weekly_note()
    elif STAGE == 'deal_codes':
        deal_codes()
    elif STAGE == 'groups':
        groups()
