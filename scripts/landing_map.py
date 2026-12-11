"""The interactive UK map on the home page: region outlines, one marker per ranked company, filters and stats.

What reaches the browser is deliberately thin: position, region and sector for every ranked company; name, rank and
sub-sector for the top 10 only (already public in the top 10 table). Scores, figures and analysis stay in the portal.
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


def project(lon, lat):
    return round((lon + 2) * math.cos(math.radians(LAT0)) * K, 1), round((LAT0 - lat) * K, 1)


def build(data, top_ranks):
    regions = json.load(open(f'{ROOT}/config/uk_regions.json'))['regions']
    loc_path = f'{ROOT}/data/outputs/locations.csv'
    loc = (pd.read_csv(loc_path, dtype={'CompanyNumber': str}).set_index('CompanyNumber')
           if os.path.exists(loc_path) else pd.DataFrame(columns=['district', 'region', 'lat', 'lon', 'status']))
    rk = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str}).set_index('rank')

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
        c = {'id': len(companies) + 1, 'x': x, 'y': y, 'reg': L['region'], 'sec': a.get('infra') or 'digital', 'top': a['rank'] in top_ranks}
        if c['top']:
            c.update({'r': a['rank'], 'n': a['company'], 'sub': a['sector']})
        companies.append(c)

    import random
    random.Random(len(companies)).shuffle(companies)   # order in the source must not leak rank
    for i, c in enumerate(companies, 1):
        c['id'] = i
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
