"""The interactive UK map on the home page: region outlines, one marker per ranked company, filters and stats.

What reaches the browser is a research preview: position, region, sector, rank, score, confidence, type of deal, a broad
price range and up to three high-level reasons for every ranked company; names and sub-sector for the top 10 only.
Exact figures, multiples, the score breakdown, rationale detail and ownership stay in the portal.
Companies are shuffled so their order in the page source says nothing about rank.

Inputs (nothing is typed in by hand):
- data['all'] from site.py: every ranked company with its rank, score, sub-sector, type of deal, confidence and sales;
- data/outputs/locations.csv from locations.py: the registered office's postcode district, its centre point and region;
- config/uk_regions.json from make_uk_regions.py: region outlines (Natural Earth, public domain).
A company with no located registered office is left off the map and counted in the note under it, never guessed.
"""
import os, json, math, html
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
e = lambda s: html.escape(str(s), quote=True)

# the five sectors in the order the site uses; only those with ranked companies have markers
SECTORS = [('digital', 'Digital infrastructure'), ('energy', 'Energy transition'), ('water', 'Water and waste'),
           ('transport', 'Transport and logistics'), ('social', 'Social infrastructure')]
REGION_ORDER = ['Scotland', 'Northern Ireland', 'North East', 'North West', 'Yorkshire and The Humber', 'Wales', 'West Midlands',
                'East Midlands', 'East of England', 'South West', 'London', 'South East']
LAT0 = 54.5
K = 100   # SVG units per degree of latitude


def money_range(lo, hi):
    """Broad, rounded price range: the multiples and EBITDA behind it stay in the portal."""
    def r(v):
        v = v / 1e6
        step = 10 if v >= 100 else 1
        return int(round(v / step) * step)
    if not (lo == lo and hi == hi) or not lo or not hi:
        return ''
    a, b = r(lo), r(hi)
    return f'£{a}m' if a == b else f'£{a}–{b}m'


def considerations(why):
    """Investment-oriented wording of the screening's own reasons (profiles.json), without figures.
    A line appears only where the research has that reason; ownership reasons stay in the portal."""
    import re
    out = []
    for w in why or []:
        lw = w.lower()
        if 'owned' in lw:
            continue
        if w.startswith('Squarely inside the investment case'):
            w = 'Strong alignment with the investment thesis'
        elif w.startswith('EBITDA of'):
            m = re.search(r'buyers target for (.+)$', w)
            w = f'Earnings in the size range buyers target for {m.group(1)}' if m else ''
        elif re.match(r'Sales up .* a year over', w):
            w = 'Consistent revenue growth over several years'
        elif w.startswith('Sales up') and 'last year' in w:
            w = 'Revenue growth in the latest year'
        elif w.startswith('High margin'):
            w = 'Established profitability with high margins'
        elif w.startswith('Cash of'):
            w = 'Balance sheet supported by cash and net assets'
        elif w.startswith('Most sales repeat'):
            w = 'Predominantly recurring revenue'
        elif w.startswith('A type of business that usually earns repeat revenue'):
            w = 'Business model typically associated with recurring revenue'
        w = re.sub(r'\s*\([^)]*\d[^)]*\)', '', w).strip()
        if w and not re.search(r'\d', w) and w not in out:
            out.append(w)
    return out[:3]


def filed_month(d):
    try:
        return pd.Timestamp(d).strftime('%b %Y')
    except Exception:
        return ''


def project(lon, lat):
    return round((lon + 2) * math.cos(math.radians(LAT0)) * K, 1), round((LAT0 - lat) * K, 1)


def build(data, top_ranks):
    regions = json.load(open(f'{ROOT}/config/uk_regions.json'))['regions']
    loc_path = f'{ROOT}/data/outputs/locations.csv'
    loc = (pd.read_csv(loc_path, dtype={'CompanyNumber': str}).set_index('CompanyNumber')
           if os.path.exists(loc_path) else pd.DataFrame(columns=['district', 'region', 'lat', 'lon', 'status']))
    rk = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str}).set_index('rank')
    sz_path = f'{ROOT}/data/outputs/size_check.csv'
    SZ = pd.read_csv(sz_path, dtype={'CompanyNumber': str}).set_index('CompanyNumber') if os.path.exists(sz_path) else pd.DataFrame()
    P = json.load(open(f'{ROOT}/data/outputs/profiles.json')) if os.path.exists(f'{ROOT}/data/outputs/profiles.json') else {}

    # region outlines as SVG paths
    paths, xs, ys = [], [], []
    for name in REGION_ORDER:
        d = ''
        for ring in regions.get(name, []):
            pts = [project(x, y) for x, y in ring]
            xs += [p[0] for p in pts]; ys += [p[1] for p in pts]
            d += 'M' + 'L'.join(f'{x},{y}' for x, y in pts) + 'Z'
        if d:
            paths.append(f'<path class="rg" data-region="{e(name)}" d="{d}"><title>{e(name)}</title></path>')
    pad = 12
    box = [min(xs) - pad, min(ys) - pad, max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad]

    companies, unplaced = [], 0
    for a in data['all']:
        num = rk.at[a['rank'], 'CompanyNumber'] if a['rank'] in rk.index else None
        L = loc.loc[num] if num is not None and num in loc.index else None
        if L is None or not str(L['status']).startswith('located') or pd.isna(L['lat']) or not str(L['region']).strip() or str(L['region']) == 'nan':
            unplaced += 1
            continue
        x, y = project(float(L['lon']), float(L['lat']))
        # public page = storefront: only where a company is and whether it is in the (already public) top 10.
        # Names, sub-sector and rank are sent for the top 10 only; scores, figures and analysis never leave the portal.
        c = {'id': len(companies) + 1, 'x': x, 'y': y, 'reg': L['region'], 'sec': a.get('infra') or 'digital', 'top': a['rank'] in top_ranks,
             # research preview (William, 11 Dec): score, rank, confidence, type, a broad price range and high-level reasons.
             # Exact figures, multiples, weights, rationale detail and ownership stay in the portal.
             'r': a['rank'], 's': round(a['score'], 1), 'conf': str(a.get('confidence') or ''), 'type': a.get('type') or '',
             # enterprise value from multiples of filed EBITDA (size_check.py); where none is estimated, the size band it falls in
             'ev': money_range(SZ.at[num, 'ev_low'], SZ.at[num, 'ev_high']) if num in SZ.index else '',
             'band': str(SZ.at[num, 'size_flag']) if num in SZ.index and isinstance(SZ.at[num, 'size_flag'], str) else '',
             'filed': filed_month(rk.at[a['rank'], 'accounts_filed']) if a['rank'] in rk.index else '',
             'why': considerations(P.get(num, {}).get('why'))}
        if c['ev']:
            c.pop('band')
        if c['top']:   # names and sub-sector only for the top 10, already public on the page
            c.update({'n': a['company'], 'sub': a['sector']})
        companies.append(c)

    import random
    random.Random(len(companies)).shuffle(companies)   # order in the source must not leak rank
    for i, c in enumerate(companies, 1):
        c['id'] = i
    # default view: cropped to where the companies are (William, 13 Dec): from just west of and well above the
    # furthest dots, to the east and south edges of the map, so the far north and its empty islands are left out
    if companies:
        right, bottom = box[0] + box[2] + 4, box[1] + box[3] + 4
        left = min(c['x'] for c in companies) - 36
        top = min(c['y'] for c in companies) - 97
        box = [round(left, 1), round(top, 1), round(right - left, 1), round(bottom - top, 1)]
    sec_counts = {k: sum(c['sec'] == k for c in companies) for k, _ in SECTORS}
    reg_counts = {r: sum(c['reg'] == r for c in companies) for r in REGION_ORDER}
    payload = {'companies': companies, 'total': len(data['all']), 'box': box,
               'regions': [{'name': r, 'n': reg_counts[r]} for r in REGION_ORDER],
               'sectors': [{'id': k, 'name': nm, 'n': sec_counts[k]} for k, nm in SECTORS]}

    # infrastructure type: all five sectors listed; a sector becomes selectable as soon as it has ranked companies
    sector = ('<label class="mx-f" id="mx-sector-f"><span>Infrastructure type</span><b class="v" aria-hidden="true">All types</b><select id="mx-sector" aria-label="Infrastructure type">'
              '<option value="">All types</option>'
              + ''.join(f'<option value="{k}">{e(nm)} ({sec_counts[k]})</option>' if sec_counts[k]
                        else f'<option value="{k}" disabled>{e(nm)} (coming soon)</option>' for k, nm in SECTORS)
              + '</select></label>')
    opts = ''.join(f'<option value="{e(r)}">{e(r)} ({reg_counts[r]})</option>' for r in REGION_ORDER)
    placed = len(companies)
    lead = f'{placed:,} ranked companies across the UK. Pink marks the top {sum(c["top"] for c in companies)}.'
    note = 'Placed by registered-office postcode district.'
    if unplaced:
        note += f' {unplaced} without a located office {"is" if unplaced == 1 else "are"} not shown.'
    svg = (f'<svg id="ukmap" viewBox="{" ".join(f"{v:.1f}" for v in box)}" preserveAspectRatio="xMidYMid meet" role="group" aria-label="Map of the UK with ranked companies">'
           f'<g id="rg">{"".join(paths)}</g><g id="mk"></g></svg>')
    data_json = json.dumps(payload, separators=(',', ':')).replace('</', '<\\/')
    return {'__MAP_LEAD__': e(lead), '__MAP_SECTOR__': sector, '__MAP_REGIONS__': opts, '__MAP_SVG__': svg,
            '__MAP_NOTE__': e(note), '__MAP_DATA__': data_json}
