"""The interactive UK map on the home page: region outlines, one marker per ranked company, filters and stats.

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
STATUS = {'energy': 'Next'}   # build order of the unranked sectors, as on the sector panel (landing.LATER_SECTORS)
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
        companies.append({
            'r': a['rank'], 'n': a['company'], 's': round(a['score'], 1), 'sub': a['sector'], 'sec': 'digital',
            'reg': L['region'], 'dist': L['district'], 'x': x, 'y': y, 'top': a['rank'] in top_ranks,
            'type': a.get('type') or '', 'conf': str(a.get('confidence') or ''),
            'sales': round(a['sales'] / 1e6, 1) if a.get('sales') == a.get('sales') and a.get('sales') else None,
            'margin': round(a['margin'] * 100, 1) if a.get('margin') is not None else None,
        })

    sec_counts = {k: sum(c['sec'] == k for c in companies) for k, _ in SECTORS}
    sectors_ranked = sum(1 for k, _ in SECTORS if sec_counts[k])
    reg_counts = {r: sum(c['reg'] == r for c in companies) for r in REGION_ORDER}
    payload = {'companies': companies, 'total': len(data['all']), 'box': box,
               'regions': [{'name': r, 'n': reg_counts[r]} for r in REGION_ORDER],
               'sectors': [{'id': k, 'name': nm, 'n': sec_counts[k]} for k, nm in SECTORS]}

    stats = (f'<div><b>{len(data["all"]):,}</b><span>Companies ranked</span></div>'
             f'<div><b>{sectors_ranked} of {len(SECTORS)}</b><span>Sectors ranked</span></div>'
             f'<div><b>{len(top_ranks)}</b><span>Top opportunities</span></div>'
             f'<div><b>{sum(1 for v in reg_counts.values() if v)}</b><span>UK regions with a ranked company</span></div>')
    chips = ''.join(
        f'<label class="sf{"" if sec_counts[k] else " sf-empty"}"><input type="checkbox" value="{k}"{" checked" if sec_counts[k] else ""}>'
        f'<span>{e(nm)}</span><em>{sec_counts[k] if sec_counts[k] else STATUS.get(k, "Planned")}</em></label>' for k, nm in SECTORS)
    opts = ''.join(f'<option value="{e(r)}">{e(r)} ({reg_counts[r]})</option>' for r in REGION_ORDER)
    note = (f'Markers sit at the centre of each company\'s registered-office postcode district (Companies House, located with '
            f'ONS postcode data), spread slightly where several share a district. A registered office is not always where a business operates.')
    if unplaced:
        note += f' {unplaced} ranked {"company has" if unplaced == 1 else "companies have"} no located registered office and {"is" if unplaced == 1 else "are"} not shown.'
    svg = (f'<svg id="ukmap" viewBox="{" ".join(f"{v:.1f}" for v in box)}" preserveAspectRatio="xMidYMid meet" role="group" aria-label="Map of the UK with ranked companies">'
           f'<g id="rg">{"".join(paths)}</g><g id="mk"></g></svg>')
    data_json = json.dumps(payload, separators=(',', ':')).replace('</', '<\\/')
    return {'__MAP_STATS__': stats, '__MAP_SECTORS__': chips, '__MAP_REGIONS__': opts, '__MAP_SVG__': svg,
            '__MAP_NOTE__': e(note), '__MAP_DATA__': data_json}
