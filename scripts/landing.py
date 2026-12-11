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
CRITERIA = [   # weights come from the thesis file; descriptions summarise method/METHOD.md section 7
    ('revenue_visibility', 'Revenue visibility', 'Share of sales that repeats, read from the accounts where they give it, otherwise estimated from the business type.'),
    ('margin_quality', 'Margin quality', 'EBITDA margin against what is good for the business type, and how stable it has been over three years.'),
    ('growth', 'Growth', 'Average yearly sales growth over three or more years of filed accounts.'),
    ('strategy_fit', 'Strategy fit', 'How squarely the business sits inside the thesis: in the sector, or adjacent to it.'),
    ('size_fit', 'Size fit', 'EBITDA against the range buyers target for that type of business.'),
    ('balance_sheet', 'Balance sheet', 'Net assets, cash, interest cover and net debt against what the business type can carry.'),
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
    for i, (label, value) in enumerate(funnel):
        top, bottom = 100 - i * (56 / n), 100 - (i + 1) * (56 / n)
        inset = (top - bottom) / 2 / top * 100
        last = i == n - 1
        bands.append(
            f'<div role="listitem" class="band{" band-last" if last else ""}" style="width:{top:.1f}%;clip-path:polygon(0 0,100% 0,{100 - inset:.1f}% 100%,{inset:.1f}% 100%)">'
            f'<span class="band-n" data-n="{value}">{value:,}</span><span class="band-l">{e(label)}</span></div>')

    # ---- ticker of this week's top 10 (listed twice so the loop is seamless)
    tick = ''.join(f'<span><i>{int(t["rank"]):02d}</i>{e(t["company"])}<b>{t["score"]:.1f}</b></span>' for t in U['top10'])
    tick = tick + tick.replace('<span>', '<span aria-hidden="true">')

    # ---- top 10
    cards = []
    for t in U['top10']:
        rk = int(t['rank'])
        a, r = by_rank.get(rk, {}), R.loc[rk]
        prof = P.get(r['CompanyNumber'], {})
        why = [w for w in prof.get('why', []) if not w.startswith('Squarely')][:3]
        fit = any(w.startswith('Squarely') for w in prof.get('why', []))
        it = prof.get('infra_test') or {}
        tags = [a.get('sector') or t['segment'], str(r['business_type_label'])]
        if it.get('infra_tier'):
            tags.append(f"{TIER.get(it['infra_tier'], it['infra_tier'])} infrastructure")
        if fit:
            tags.append('Core thesis fit')
        cards.append(f'''<li class="opp">
<div class="opp-rank">{rk}</div>
<div class="opp-main"><h3>{e(t['company'])}</h3><p class="tags">{''.join(f'<span>{e(x)}</span>' for x in tags)}</p>
<ul class="why">{''.join(f'<li>{e(w)}</li>' for w in why)}</ul></div>
<div class="opp-score"><span class="score">{t['score']:.1f}</span><span class="small">score out of 100</span><span class="conf conf-{e(str(t['confidence']).lower())}">{e(t['confidence'])} confidence</span></div>
</li>''')

    # ---- sectors: digital with its sub-sectors from the sector map, the rest as planned
    digital = [s for s in data['sectors'] if s['status'] == 'screened']
    sub_links = ''.join(f'<li><a href="platform.html#sector-{e(s["id"])}">{e(s["name"])}</a><span>{s["ranked"]} ranked</span></li>' for s in digital)
    later = ''.join(f'''<div class="sector"><p class="status">{e(st)}</p><h3>{e(nm)}</h3><ul class="plain">{''.join(f'<li>{e(x)}</li>' for x in subs)}</ul></div>''' for nm, st, subs in LATER_SECTORS)

    # ---- method
    W = data['weights']
    crit = ''.join(f'<tr><th scope="row">{e(lab)}</th><td class="num">{W.get(k, 0)}</td><td>{e(d)}</td></tr>' for k, lab, d in CRITERIA)
    bt_line = ''
    if BT:
        bt_line = (f'<li>The weights are checked against {BT["deals"]} UK deals logged since 2023, {BT["pe_deals"]} of them by private equity. '
                   'That sample is small, so the ranking points to where to look first; it does not predict which companies will sell.</li>')

    contact = site.get('contact_email')
    demo_btn = (f'<a class="btn btn-primary" href="mailto:{e(contact)}?subject=Northing%20demonstration">Request a demonstration</a>'
                if contact else '')

    page = open(f'{ROOT}/scripts/landing_template.html').read()
    fill = {
        '__UPDATED__': e(updated), '__TICKER__': tick, '__RANKED__': f'{ranked:,}', '__FUNNEL__': '\n'.join(bands),
        '__TOP10__': '\n'.join(cards), '__SUBSECTORS__': sub_links, '__LATER__': later, '__CRITERIA__': crit,
        '__BACKTEST__': bt_line, '__DEMO__': demo_btn, '__DIGITAL_RANKED__': str(sum(s['ranked'] for s in digital)),
        '__SUBSECTOR_COUNT__': str(len(digital)), '__EXPLORE_CLASS__': 'btn-ghost' if contact else 'btn-primary',
    }
    for k, v in fill.items():
        page = page.replace(k, v)
    open(f'{ROOT}/docs/index.html', 'w').write(page)
    print('Built docs/index.html (landing page)')
