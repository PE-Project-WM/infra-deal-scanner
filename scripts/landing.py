"""Build the public landing page (docs/index.html) from the same data as the platform page.

Called by site.py after it has assembled the platform data. Every figure on this page comes from the pipeline's
outputs; nothing is typed in by hand except the copy. The platform itself (the dashboard with company profiles,
sectors, price check and method) is written by site.py to docs/platform.html.
Settings in config/site.json: contact_email (null hides the demonstration button rather than showing a dead one).
Skills: frontend-design (layout and type), deal-screening (what an investor needs to see first).
"""
import os, json, html
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
e = lambda s: html.escape(str(s), quote=True)

LATER_SECTORS = [   # mapped but not yet ranked; order follows the build plan (method/proposal_sector2_grid_heat.md)
    ('Energy transition', 'Next', ['Grid and connections', 'Heat networks', 'Battery storage', 'Solar and onshore wind', 'EV charging', 'Metering and smart-grid software']),
    ('Water and waste', 'Planned', ['Water and wastewater services', 'Waste collection and recycling', 'Energy from waste', 'Environmental services']),
    ('Transport and logistics', 'Planned', ['Ports', 'Airport and aviation services', 'Rail: rolling stock, maintenance, freight', 'Roads, motorway services and parking', 'Cold storage and freight terminals']),
    ('Social infrastructure', 'Planned', ['Healthcare buildings', 'Education: PFI schools, student housing', 'Justice and defence buildings', 'Public-sector facilities services']),
]
CRITERIA = [   # weights come from the thesis file; one-line summaries of method/METHOD.md section 7
    ('revenue_visibility', 'Revenue visibility', 'Share of sales that repeats'),
    ('margin_quality', 'Margin quality', 'EBITDA margin and how stable it is'),
    ('growth', 'Growth', 'Sales growth over three or more years'),
    ('strategy_fit', 'Strategy fit', 'How squarely it fits the thesis'),
    ('size_fit', 'Size fit', 'EBITDA against the range buyers target'),
    ('balance_sheet', 'Balance sheet', 'Cash, net assets and debt'),
]
TIER = {'core': 'Core', 'core-plus': 'Core-plus', 'value-add': 'Value-add', 'hybrid': 'Hybrid'}


def long_date(s):
    d = date.fromisoformat(str(s)[:10])
    return f'{d.day} {d.strftime("%B %Y")}'


def build(data):
    U = data['update']
    site = json.load(open(f'{ROOT}/config/site.json')) if os.path.exists(f'{ROOT}/config/site.json') else {}
    P = json.load(open(f'{ROOT}/data/outputs/profiles.json'))
    bt_path = f'{ROOT}/data/outputs/backtest.json'
    BT = json.load(open(bt_path)) if os.path.exists(bt_path) else None
    import pandas as pd
    R = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str}).set_index('rank')
    by_rank = {a['rank']: a for a in data['all']}
    updated = long_date(U['date'])
    funnel = data['funnel']
    ranked = funnel[-1][1]

    # ---- funnel: one band per step, each narrower than the last
    n = len(funnel)
    bands = []
    short = ['Records read', 'Active, full accounts', 'Sales £10–250m', 'Passed checks', 'Profitable', 'Ranked']
    if len(short) == len(funnel):   # short labels on the landing page; the platform keeps the full definitions
        funnel = [(short[i], v) for i, (_, v) in enumerate(funnel)]
    for i, (label, value) in enumerate(funnel):
        top, bottom = 100 - i * (56 / n), 100 - (i + 1) * (56 / n)
        inset = (top - bottom) / 2 / top * 100
        last = i == n - 1
        bands.append(
            f'<div role="listitem" class="band{" band-last" if last else ""}" style="width:{top:.1f}%;clip-path:polygon(0 0,100% 0,{100 - inset:.1f}% 100%,{inset:.1f}% 100%)">'
            f'<span class="band-n" data-n="{value}">{value:,}</span><span class="band-l">{e(label)}</span></div>')

    # ---- ticker of this week's top 10: each entry opens the company on the map (listed twice so the loop is seamless)
    def tick_item(t, copy):
        a = by_rank.get(int(t['rank']), {})
        attrs = ' aria-hidden="true" tabindex="-1"' if copy else ''
        return (f'<button type="button" class="tk" data-rank="{int(t["rank"])}"{attrs}><i>{int(t["rank"]):02d}</i>'
                f'<span class="tk-n">{e(t["company"])}</span><b>{t["score"]:.1f}</b><span class="tk-s">{e(a.get("sector") or t["segment"])}</span></button>')
    tick = ''.join(tick_item(t, False) for t in U['top10']) + ''.join(tick_item(t, True) for t in U['top10'])

    # ---- top 10
    rows = []
    lock = ('<svg width="12" height="12" viewBox="0 0 20 20" fill="none" stroke="#A3ABAF" stroke-width="2" aria-hidden="true">'
            '<rect x="4" y="9" width="12" height="9" rx="1.5"/><path d="M7 9V6a3 3 0 0 1 6 0v3"/></svg>')
    for t in U['top10']:
        rk = int(t['rank'])
        a = by_rank.get(rk, {})
        sector = a.get('sector') or t['segment']
        conf = str(t['confidence'])
        # the blurred cells hold filler, never the real figure, so nothing can be read from the page source
        rows.append(f'<tr><td class="rk">{rk}</td><th scope="row">{e(t["company"])}</th><td class="sec">{e(sector)}</td>'
                    f'<td class="num"><b>{t["score"]:.1f}</b></td><td><span class="conf conf-{e(conf.lower())}">{e(conf)}</span></td>'
                    f'<td><span class="lock">{lock}<span class="blur" aria-hidden="true">£00–00m</span><span class="sr">In the platform</span></span></td>'
                    f'<td><span class="lock">{lock}<span class="blur" aria-hidden="true">Xxxxxxx</span><span class="sr">In the platform</span></span></td></tr>')

    # ---- sectors: digital with its sub-sectors from the sector map, the rest as planned
    digital = [s for s in data['sectors'] if s['status'] == 'screened']
    sub_links = ''.join(f'<li><a href="platform.html#sector-{e(s["id"])}">{e(s["name"])}</a><span>{s["ranked"]} ranked</span></li>' for s in digital)
    later = ''.join(f'''<div class="sector"><p class="status">{e(st)}</p><h3>{e(nm)}</h3><ul class="plain">{''.join(f'<li>{e(x)}</li>' for x in subs)}</ul></div>''' for nm, st, subs in LATER_SECTORS)

    # ---- method
    W = data['weights']
    weights = ''.join(f'<li>{e(lab)}<b>{W.get(k, 0)}</b></li>' for k, lab, d in CRITERIA)
    crit = ''.join(f'<tr><th scope="row">{e(lab)}</th><td class="num">{W.get(k, 0)}</td><td>{e(d)}</td></tr>' for k, lab, d in CRITERIA)
    bt_line = ''
    if BT:
        bt_line = f'<p>The weights were tested against {BT["deals"]} UK deals since 2023, a small sample, so they guide where to look rather than predict sales.</p>'

    contact = site.get('contact_email')
    demo_btn = (f'<a class="btn btn-primary" href="mailto:{e(contact)}?subject=Northing%20demonstration">Request a demonstration</a>'
                if contact else '')

    import landing_map
    map_fill = landing_map.build(data, {int(t['rank']) for t in U['top10']})

    page = open(f'{ROOT}/scripts/landing_template.html').read()
    fill = {
        '__UPDATED__': e(updated), '__TICKER__': tick, '__RANKED__': f'{ranked:,}', '__FUNNEL__': '\n'.join(bands),
        '__TOP10__': '\n'.join(rows), '__SUBSECTORS__': sub_links, '__LATER__': later, '__CRITERIA__': crit, '__WEIGHTS__': weights,
        '__BACKTEST__': bt_line, '__DEMO__': demo_btn, '__DIGITAL_RANKED__': str(sum(s['ranked'] for s in digital)),
        '__SUBSECTOR_COUNT__': str(len(digital)), '__EXPLORE_CLASS__': 'btn-ghost' if contact else 'btn-primary',
    }
    fill.update(map_fill)
    for k, v in fill.items():
        page = page.replace(k, v)
    open(f'{ROOT}/docs/index.html', 'w').write(page)
    print('Built docs/index.html (landing page)')
