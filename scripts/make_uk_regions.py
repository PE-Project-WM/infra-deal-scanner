"""One-off: build config/uk_regions.json, the region outlines for the home-page map.

Source: Natural Earth 1:10m admin-1 (public domain), dissolved to the 12 UK regions used by the
ONS (nine English regions, Scotland, Wales, Northern Ireland) and simplified for the web.
Run: python scripts/make_uk_regions.py path/to/ne_10m_admin_1_states_provinces.geojson
Needs shapely; not part of the weekly run.
"""
import sys, json, os
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = {'Greater London': 'London', 'East': 'East of England', 'Yorkshire and the Humber': 'Yorkshire and The Humber'}

d = json.load(open(sys.argv[1]))
groups = {}
for f in d['features']:
    p = f['properties']
    if p.get('adm0_a3') != 'GBR':
        continue
    nation = p['geonunit']
    key = NAME.get(p['region'], p['region']) if nation == 'England' else nation
    groups.setdefault(key, []).append(shape(f['geometry']).buffer(0))

out = {'_about': 'UK region outlines from Natural Earth 1:10m admin-1 (public domain), dissolved to ONS regions and simplified. Built by scripts/make_uk_regions.py.', 'regions': {}}
for k, geoms in sorted(groups.items()):
    g = unary_union(geoms).simplify(0.012, preserve_topology=True)
    polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
    rings = []
    for poly in polys:
        if poly.area < 0.004:      # drop tiny islets; they add bytes, not meaning, at this size
            continue
        rings.append([[round(x, 3), round(y, 3)] for x, y in poly.exterior.coords])
    out['regions'][k] = rings
json.dump(out, open(f'{ROOT}/config/uk_regions.json', 'w'), separators=(',', ':'))
print({k: len(v) for k, v in out['regions'].items()}, os.path.getsize(f'{ROOT}/config/uk_regions.json'))
