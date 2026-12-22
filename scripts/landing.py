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

LATER_SECTORS = [   # mapped but not yet ranked; order follows the build plan (William, 17 Dec 2026: water and waste, then grid and heat)
    ('Grid and heat', 'Next', ['Electricity network contractors and connections', 'Independent distribution networks', 'Heat networks', 'Offshore transmission and interconnectors', 'Contracted battery storage', 'Smart metering services']),
    ('Water and waste', 'Planned', ['Water and wastewater services', 'Waste collection and recycling', 'Energy from waste', 'Environmental services']),
    ('Transport and logistics', 'Next', ['Ports', 'Airport and aviation services', 'Rail: rolling stock, maintenance, freight', 'Roads, motorway services and parking', 'Cold storage and freight terminals']),
    ('Social infrastructure', 'Next', ['Healthcare buildings', 'Education: PFI schools, student housing', 'Justice and defence buildings', 'Public-sector facilities services']),
]
CRITERIA = [   # weights come from the thesis file; one-line summaries of method/METHOD.md section 7
    ('revenue_visibility', 'Revenue visibility', 'Share of sales that repeats'),
    ('margin_quality', 'Margin quality', 'EBITDA margin and how stable it is'),
    ('growth', 'Growth', 'Sales growth over three or more years'),
    ('strategy_fit', 'Strategy fit', 'How squarely it fits the thesis'),
    ('size_fit', 'Size fit', 'EBITDA against the range buyers target'),
    ('balance_sheet', 'Balance sheet', 'Cash, net assets and debt'),
]
# What each criterion looks at, in plain terms (method/METHOD.md section 7). Principles only: the thresholds stay in the full methodology.
CRITERION_DETAIL = {
    'revenue_visibility': ("How much of the company's sales repeat each year, through contracts, subscriptions or recurring services.",
                           'The split of recurring revenue stated in the latest filed accounts; where the accounts give none, the business description and what is usual for its type of business.',
                           'Repeat revenue makes earnings predictable, which supports debt and the price a buyer can pay.'),
    'margin_quality': ('The level of the EBITDA margin against what is normal for its type of business, and how steady it has been.',
                       'EBITDA margin in each year of filed accounts read.',
                       'High, steady margins point to pricing power and a business that holds up through a cycle.'),
    'growth': ('The average yearly growth in sales.',
               'Sales across three or more years of filed accounts (one year where only two are read). For project companies, the years left on the contract.',
               'Growth is the main source of value created during a hold period.'),
    'strategy_fit': ('How squarely the business sits inside the investment thesis: inside it, or adjacent to it.',
                     'What the company does, from its filed activity and business description.',
                     'A business inside the thesis is easier to underwrite and to build on.'),
    'size_fit': ('Whether earnings fall in the range buyers target for its type of business.',
                 'EBITDA, put on one basis across companies.',
                 "A business of the right size fits a fund's cheque and can be financed."),
    'balance_sheet': ('The strength of the balance sheet.',
                      'Net assets, cash against sales, margin headroom, interest cover and net debt.',
                      'A sound balance sheet means fewer surprises in diligence and room to borrow.'),
}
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
                f'<span class="tk-n">{e(t["company"])}</span><span class="tk-s">{e(a.get("sector") or t["segment"])}</span></button>')
    tick = ''.join(tick_item(t, False) for t in U['top10']) + ''.join(tick_item(t, True) for t in U['top10'])

    # ---- sectors: digital with its sub-sectors from the sector map, the rest as planned
    digital = [s for s in data['sectors'] if s['status'] == 'screened']
    # sector selector: five tiles; selecting one reveals its panel (digital open by default)
    SICON = {
        'digital': '<path d="M12 21V11"/><path d="M8.5 21 12 11l3.5 10"/><path d="M9.3 18.5h5.4"/><circle cx="12" cy="9" r="1.4"/><path d="M8.2 5.6a5.2 5.2 0 0 0 0 6.8M15.8 5.6a5.2 5.2 0 0 1 0 6.8M5.6 3.4a8.6 8.6 0 0 0 0 11.2M18.4 3.4a8.6 8.6 0 0 1 0 11.2"/>',
        'energy': '<path d="M20 4c-9 0-15 4.5-15 11a5 5 0 0 0 5 5c6.5 0 10-6 10-16z"/><path d="M4 21c3-6 7-9.5 12-12"/>',
        'water': '<path d="M12 2.8S5.6 10.2 5.6 14.6a6.4 6.4 0 0 0 12.8 0C18.4 10.2 12 2.8 12 2.8z"/>',
        'transport': '<path d="M2.5 6.5h11v9h-11z"/><path d="M13.5 9.5h4l3 3.2v2.8h-7"/><circle cx="6.5" cy="17.5" r="1.8"/><circle cx="16.5" cy="17.5" r="1.8"/>',
        'social': '<path d="M4 21V5.5L12 3l8 2.5V21"/><path d="M2.5 21h19M8 8.5h1.5M14.5 8.5H16M8 12h1.5M14.5 12H16M8 15.5h1.5M14.5 15.5H16M10.5 21v-3h3v3"/>',
    }
    svg = lambda k, n: f'<svg width="{n}" height="{n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{SICON[k]}</svg>'
    digital = [x for x in data['sectors'] if x['status'] == 'screened']
    n_ranked = sum(x['ranked'] for x in digital)
    SECTORS5 = [('digital', 'Digital infrastructure', 'Digital', 'Ranked now', None)] + [
        (k, nm, short, st, subs) for k, (nm, st, subs), short in zip(['energy', 'water', 'transport', 'social'], LATER_SECTORS,
                                                                    ['Energy', 'Water', 'Transport', 'Social'])]
    # digital sector grouped by the kind of business (the pipeline's business type: config/business_type.csv, else the
    # default for the sub-sector), so investors see the asset owners apart from service firms and contractors
    def sector_groups():
        names = {x['id']: x['name'] for x in digital}
        try:
            import pandas as pd
            it = pd.read_csv(f'{ROOT}/data/outputs/infra_test_latest.csv', dtype={'CompanyNumber': str})
            sc = pd.read_csv(f'{ROOT}/data/outputs/sectors.csv', dtype={'CompanyNumber': str})
            m = it.merge(sc[['CompanyNumber', 'sector']], on='CompanyNumber', how='left')
        except Exception:
            m = None
        if m is None or len(m) != n_ranked:   # fall back to the plain sub-sector list
            return (f'<p class="sx-sum">{len(digital)} sub-sectors ranked, {n_ranked} companies in all.</p><ul class="sx-list">'
                    + ''.join(f'<li><a href="platform.html#sector-{e(x["id"])}">{e(x["name"])}</a><span>{x["ranked"]} ranked</span></li>' for x in digital) + '</ul>')
        m['g'] = m['business_type'].replace({'project_company': 'network_owner'})
        GROUPS = [('network_owner', 'Infrastructure owners', 'Own the network or asset.', '#FF4F7B'),
                  ('recurring_services', 'Recurring services', 'Asset-light, repeat contracts.', '#B8566F'),
                  ('contractor', 'Contractors', 'Build and maintain networks, project by project.', '#6B5A60')]
        bar = ''.join(f'<i style="flex:{int((m.g == k).sum())};background:{c}"></i>' for k, _, _, c in GROUPS if (m.g == k).sum())
        out = [f'<p class="sx-sum">{n_ranked} companies ranked, grouped by the kind of business.</p><div class="sg-bar" aria-hidden="true">{bar}</div>']
        for j, (k, t, d, c) in enumerate(GROUPS):
            d_ = m[m.g == k]
            if not len(d_): continue
            subs = d_.groupby('sector').size().sort_values(ascending=False)
            rows = ''.join(f'<li><a href="platform.html#sector-{e(sid)}">{e(names.get(sid, sid))}</a><span>{n}</span></li>' for sid, n in subs.items())
            out.append(f'<div class="sg{" sg-open" if j == 0 else ""}"><button type="button" class="sg-h" aria-expanded="{"true" if j == 0 else "false"}">'
                       f'<i style="background:{c}"></i><span class="sg-t"><b>{t}</b><span>{d}</span></span>'
                       f'<span class="sg-n"><b>{len(d_)}</b> companies<small>{int((d_["rank"] <= 10).sum())} in top 10</small></span></button>'
                       f'<ul class="sg-l">{rows}</ul></div>')
        out.append('<p class="sg-note">Tap a group to see its sub-sectors. Type set by sub-sector unless reviewed. <a href="platform.html#method">How we classify</a></p>')
        return ''.join(out)
    # sectors ranked after a deep pass but shown as provisional (config/site.json provisional_sectors): the storefront
    # shows names, business type, owner type and a value band, never exact figures
    SITE = json.load(open(f'{ROOT}/config/site.json'))
    PROV = {'water': 'water_waste', 'energy': 'grid_heat', 'transport': 'transport', 'social': 'social'}
    def provisional(k):
        sec = PROV.get(k)
        p_ = f'{ROOT}/data/sectors/{sec}/ranking_provisional.csv' if sec else ''
        if not sec or sec not in SITE.get('provisional_sectors', []) + SITE.get('ranked_sectors', []) or not os.path.exists(p_):
            return None
        import pandas as pd
        R_ = pd.read_csv(p_, dtype={'CompanyNumber': str})
        if sec in SITE.get('ranked_sectors', []):   # fully ranked: shown like digital, sub-sectors and counts
            subs_ = R_['segment'].fillna('Other').str.replace(r'^PFI/PF2: ', '', regex=True).value_counts()   # social: by sponsoring department
            return (f'<p class="sx-sum">{len(subs_)} sub-sectors ranked, {len(R_)} companies in all.</p><ul class="sx-list">'
                    + ''.join(f'<li><a>{e(sn)}</a><span>{n} ranked</span></li>' for sn, n in subs_.items()) + '</ul>')
        TH_ = json.load(open(f'{ROOT}/config/thesis/{sec}.json'))
        mid = {v['label']: v['price_range']['mid'] for v in TH_['business_types'].values()
               if isinstance(v, dict) and v.get('price_range')}
        BANDS = [(0, 25, 'Under £25m'), (25, 50, '£25–50m'), (50, 100, '£50–100m'), (100, 250, '£100–250m'), (250, 1e12, 'Over £250m')]
        def band(r):
            m_ = mid.get(r['business_type_label'])
            if not m_ or pd.isna(r['ebitda']):
                return 'Value on request'
            ev = r['ebitda'] * m_ / 1e6
            return next(t for lo, hi, t in BANDS if lo <= ev < hi)
        def owner(a_):
            a_ = str(a_)
            return ('Direct approach possible' if a_.startswith('High') else 'Carve-out only' if 'carve-out' in a_
                    else 'Recently bought' if 'recent' in a_ or 'changed hands' in a_ else 'Owned via a holding company' if a_.startswith('Medium') else 'Hard to approach')
        real = int(R_['accessibility'].astype(str).str.startswith(('High', 'Medium')).sum())
        GROUPS = [('Network owner', 'Infrastructure owners', '#FF4F7B'), ('Project company', 'Infrastructure owners', '#FF4F7B'),
                  ('Recurring services', 'Recurring services', '#B8566F'), ('Contractor', 'Contractors', '#6B5A60')]
        counts = {}
        for lab, grp, c in GROUPS:
            counts.setdefault(grp, [0, c])[0] += int((R_['business_type_label'] == lab).sum())
        bar = ''.join(f'<i style="flex:{n};background:{c}"></i>' for grp, (n, c) in counts.items() if n)
        key = ' · '.join(f'{grp} {n}' for grp, (n, c) in counts.items() if n)
        top = R_.head(10)
        import re as _re
        def tidy(n):   # 'PH HULL & SONS LIMITED' -> 'PH Hull & Sons'; acronyms (no vowel, or UK) stay upper case
            n = _re.sub(r'\s+(LIMITED|LTD\.?|PLC|PUBLIC LIMITED COMPANY)$', '', str(n).strip(), flags=_re.I)
            out = []
            for w in n.split():
                core = w.strip('().,&')
                if core.upper() in ('UK', 'NI', 'EFW', 'MRF') or (len(core) <= 4 and core.isalpha() and not _re.search('[AEIOUY]', core.upper())):
                    out.append(w.upper())
                elif core.upper().startswith('MC') and len(core) > 3:
                    out.append(w[:1].upper() + w[1:2].lower() + w[2:3].upper() + w[3:].lower())
                else:
                    out.append(w.capitalize() if w[:1].isalpha() else w[:1] + w[1:].capitalize())
            return ' '.join(out)
        rows = ''.join(f'<li><span class="sp-n"><b>{int(r["rank"])}.</b> {e(tidy(r["CompanyName"]))}<small>{e(r["business_type_label"])} · {e(owner(r["accessibility"]))}</small></span>'
                       f'<span>{e(band(r))}</span></li>' for _, r in top.iterrows())
        asof = date.fromisoformat(str(R_['scored_on'].iloc[0])[:10]).strftime('%-d %b %Y') if 'scored_on' in R_ else ''
        return (f'<p class="sx-sum">{len(R_)} companies ranked, {real} of them realistic targets (owned by individuals, a sponsor or a UK holding company). '
                + ('Figures and owners of the top 50 checked by hand against the filings and the live register; refreshed weekly.</p>'
                   if sec in SITE.get('ranked_sectors', []) else 'Provisional: deep-pass checks on the leaders, the same method as digital.</p>')
                + f'<div class="sg-bar" aria-hidden="true">{bar}</div><p class="sg-note">{e(key)}</p>'
                f'<p class="sx-lbl">Top 10 · value band is a guide to enterprise value, not a price</p><ol class="sx-list sx-top">{rows}</ol>'
                f'<p class="sg-note">Ranked {e(asof)}. Figures, owners and the full list are in the portal.</p>')

    tiles, panels = [], []
    ranked_set = set(SITE.get('ranked_sectors', []))
    for i, (k, nm, short, st, subs) in enumerate(SECTORS5):
        live = subs is None
        ranked_ = live
        if not live and provisional(k) is not None:
            st = 'Ranked now' if PROV.get(k) in ranked_set else 'Ranked, provisional'
        ranked_ = live or PROV.get(k) in ranked_set
        tiles.append(f'<button type="button" role="tab" class="sx-t{" sx-live" if ranked_ else ""}" id="sx-t-{k}" aria-controls="sx-p-{k}" '
                     f'aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">'
                     f'<span class="sx-i">{svg(k, 30)}</span><span class="sx-n"><span class="sx-long">{e(nm)}</span><span class="sx-short">{e(short)}</span></span>'
                     f'<span class="sx-pill">{e("Ranked" if ranked_ else st)}</span></button>')
        prov = None if live else provisional(k)
        if live:
            body = sector_groups()
        elif prov is not None:
            body = prov
        else:
            when = 'The next sector to be ranked.' if st == 'Next' else 'Planned, after the sectors ahead of it in the build order.'
            body = (f'<p class="sx-sum">Mapped, not yet ranked. {when} It will be ranked with the same method once its companies are read.</p>'
                    '<p class="sx-lbl">Sub-sectors to be covered</p><ul class="sx-list sx-plain">' + ''.join(f'<li>{e(x)}</li>' for x in subs) + '</ul>')
        panels.append(f'<div class="sx-p{" sx-live" if ranked_ else ""}" role="tabpanel" id="sx-p-{k}" aria-labelledby="sx-t-{k}"{"" if i == 0 else " hidden"}>'
                      f'<div class="sx-ph"><span class="sx-pi">{svg(k, 40)}</span><div><h3>{e(nm)}</h3><span class="sx-pill">{e(st)}</span></div>'
                      f'<button type="button" class="sx-x" aria-label="Close {e(nm)}"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l5-5 5 5"/></svg></button></div>'
                      f'{body}</div>')
    sub_links = ''.join(tiles)
    ranked_names = ['Digital'] + [nm.lower() for k, nm, short, st, subs in SECTORS5[1:] if PROV.get(k) in SITE.get('ranked_sectors', []) and provisional(k) is not None]
    prov_names = [nm for k, nm, short, st, subs in SECTORS5[1:] if PROV.get(k) in SITE.get('provisional_sectors', []) and provisional(k) is not None]
    nxt = next((nm for k, nm, short, st, subs in SECTORS5[1:] if provisional(k) is None and st == 'Next'), None)
    plain = {'energy': 'grid and heat', 'water': 'water and waste', 'transport': 'transport', 'social': 'social infrastructure'}
    rest = [plain.get(k, nm.lower()) for k, nm, short, st, subs in SECTORS5[1:] if provisional(k) is None]
    # sector names themselves contain 'and', so three or more ranked sectors are listed in brackets
    if len(ranked_names) >= 3:
        words = {3: 'Three', 4: 'Four', 5: 'All five'}[len(ranked_names)]
        sectors_lead = (f'Our analysis across five UK infrastructure sectors. {words} are ranked now ('
                        + ', '.join([ranked_names[0].lower()] + ranked_names[1:]) + ')'
                        + (f', and {" and ".join(n.lower() for n in prov_names)} provisionally' if prov_names else '')
                        + (f'; {nxt.lower()} is next.' if nxt else f'; {" and ".join(rest)} follow{"s" if len(rest) == 1 else ""}.' if rest else '.'))
    else:   # 'Digital, and water and waste, are ranked now'
        sectors_lead = ('Our analysis across five UK infrastructure sectors. '
                        + (ranked_names[0] + ' is' if len(ranked_names) == 1 else ', '.join(ranked_names[:-1]) + ', and ' + ranked_names[-1] + ', are')
                        + ' ranked now'
                        + (f', and {" and ".join(n.lower() for n in prov_names)} provisionally' if prov_names else '')
                        + (f'; {nxt.lower()} is next.' if nxt else '.'))
    later = ''.join(panels)

    # ---- method
    W = data['weights']
    # six criteria as compact tiles; the bar shows each weight against the largest. Selecting one reveals what it measures.
    wmax = max(W.get(k, 0) for k, _, _ in CRITERIA) or 1
    weights = ''.join(
        f'<button type="button" class="cw" id="cw-{k}" aria-expanded="false" aria-controls="cwd-{k}"><span class="cw-t">{e(lab)}</span>'
        f'<b>{W.get(k, 0)}</b><span class="cw-bar" aria-hidden="true"><i style="width:{W.get(k, 0) / wmax * 100:.0f}%"></i></span></button>'
        for k, lab, d in CRITERIA)
    crit = ''.join(
        f'<div class="cwd" id="cwd-{k}" role="region" aria-labelledby="cw-{k}" hidden><p class="cwd-h">{e(lab)} <span>{W.get(k, 0)} of 100 points</span></p>'
        f'<dl><div><dt>What it measures</dt><dd>{e(CRITERION_DETAIL[k][0])}</dd></div><div><dt>What is examined</dt><dd>{e(CRITERION_DETAIL[k][1])}</dd></div>'
        f'<div><dt>Why it matters</dt><dd>{e(CRITERION_DETAIL[k][2])}</dd></div></dl></div>'
        for k, lab, d in CRITERIA)
    bt_line = ''
    if BT:
        bt_line = f'<p>The weights were tested against {BT["deals"]} UK deals since 2023, a small sample, so they guide where to look rather than predict sales.</p>'

    contact = site.get('contact_email')
    demo_btn = (f'<a class="btn btn-primary" href="mailto:{e(contact)}?subject=Northing%20demonstration">Request a demonstration</a>'
                if contact else '')

    import landing_map
    map_fill = landing_map.build(data, {int(t['rank']) for t in U['top10']})

    # card 02 "Why use Northing": the example tab shows this week's number 1 from the map's public preview,
    # so it never shows more than the map already does
    _mp = json.loads(map_fill['__MAP_DATA__'])
    _top = min((c for c in _mp['companies'] if c.get('top')), key=lambda c: c['r'])
    _ICON = {'clock': '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
             'star': '<path d="m12 3 2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.9 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>',
             'score': '<path d="M5 20v-6M10 20V8M15 20v-9M20 20V4"/>',
             'lock': '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'}
    wic = lambda k, s=24: f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICON[k]}</svg>'
    WTABS = [('time', 'clock', 'Time'), ('edge', 'star', 'The edge'), ('example', 'score', 'Example'), ('portal', 'lock', 'Portal')]
    ex = _top
    panes = {
        'time': ('<h4 class="px-h">The manual work, already done.</h4><p class="px-d">Without Northing, an analyst would:</p>'
                 '<ol class="wy-ol"><li>Pull accounts company by company from Companies House</li><li>Type the figures into a spreadsheet</li>'
                 '<li>Check each one against your size band and ownership rules</li><li>Do it again when new accounts are filed</li></ol>'
                 '<div class="px-o"><p>Here it runs every Monday, on the same rules for every company.</p></div>'),
        'edge': ('<h4 class="px-h">Targets found before a broker sends them.</h4><p class="px-d">Every company on the list is:</p>'
                 '<ul class="wy-ck"><li><b>Independently owned</b><span>not a subsidiary of a larger group</span></li>'
                 '<li><b>Sourced directly</b><span>found in public filings, not sent by an adviser</span></li>'
                 '<li><b>Already checked</b><span>against a written mandate before it is ranked</span></li></ul>'
                 '<div class="px-o"><p>Start a conversation before a process starts.</p></div>'),
        'example': (f'<div class="wy-ex"><div class="wy-exh"><div><p class="wy-n">{e(ex.get("n", ""))}</p><p class="wy-s">{e(ex.get("sub", ""))} · {e(ex["reg"])}</p></div>'
                    f'<div class="wy-sc"><b>{ex["s"]:.1f}</b><span>/100</span></div></div>'
                    f'<div class="wy-g"><div><span>Rank</span><b>{ex["r"]} of {ranked:,}</b></div><div><span>Confidence</span><b>{e(ex["conf"])}</b></div>'
                    f'<div><span>Deal type</span><b>{e(ex["type"])}</b></div><div><span>Indicative EV</span><b>{e(ex.get("ev") or ex.get("band") or "—")}</b></div></div>'
                    + (('<p class="wy-lbl">Why it ranks</p><ul class="wy-why">' + ''.join(f'<li>{e(w)}</li>' for w in ex['why']) + '</ul>') if ex.get('why') else '')
                    + f'</div><p class="wy-fine">Live entry from this week’s ranking. Accounts filed {e(ex.get("filed", ""))}. EV is the value of the whole business, not the shares.</p>'),
        'portal': (f'<h4 class="px-h">The full research sits in the portal.</h4><p class="px-d">For every ranked company, not just the top 10:</p>'
                   '<div class="wy-chips"><span>Full financials</span><span>Score breakdown</span><span>Valuation workings</span><span>What to check first</span></div>'
                   f'<p style="margin:18px 0 0"><a class="btn btn-primary" href="platform.html#company-{ex["r"]}">Access full research</a></p>'),
    }
    why_tiles = ''.join(f'<span class="tl" data-stage="{k}"><span class="tl-i">{wic(i)}</span><span class="tl-t">{t}</span></span>' for k, i, t in WTABS)
    why_tabs = ''.join(
        f'<button type="button" role="tab" class="px-s" id="px-t-{k}" aria-controls="px-p-{k}" aria-selected="{"true" if j == 0 else "false"}" tabindex="{0 if j == 0 else -1}" data-stage="{k}">'
        f'<span class="px-i">{wic(i, 22)}</span><span class="px-l">{t}</span></button>' for j, (k, i, t) in enumerate(WTABS))
    why_panes = ''.join(f'<div class="px-p" role="tabpanel" id="px-p-{k}" aria-labelledby="px-t-{k}"{"" if j == 0 else " hidden"}>{panes[k]}</div>' for j, (k, i, t) in enumerate(WTABS))

    # mandate: revenue band (a screen) and EBITDA target (scored), drawn on log scales, from the sector settings
    import math
    TH = json.load(open(f'{ROOT}/config/thesis/digital.json'))
    rlo, rhi = TH['size_band_gbp']['turnover_min'], TH['size_band_gbp']['turnover_max']
    spots = [v['ebitda_sweet_spot_gbp'] for k, v in TH['business_types'].items() if isinstance(v, dict) and v.get('ebitda_sweet_spot_gbp')]
    elo, ehi = min(a for a, b in spots), max(b for a, b in spots)
    def band(lo, hi, a, b):   # percent positions on a log10 scale from 10**a to 10**b
        L = (math.log10(lo) - a) / (b - a) * 100; R = (math.log10(hi) - a) / (b - a) * 100
        return f'left:{L:.1f}%;right:{100 - R:.1f}%'
    mandate = (
        '<div class="mn-chips"><span>United Kingdom</span><span>Privately held</span><span>Infrastructure</span></div>'
        f'<div class="mn-r"><div class="mn-top"><span>Revenue</span><b>£{rlo / 1e6:g}–{rhi / 1e6:g}m</b></div>'
        f'<div class="mn-ax"><i style="{band(rlo, rhi, 6, 9)}"></i></div><div class="mn-tk"><span>£1m</span><span>£10m</span><span>£100m</span><span>£1bn</span></div>'
        '<p class="mn-n"><span class="mn-tag mn-hard">Screen</span>Companies outside this band are excluded.</p></div>'
        f'<div class="mn-r"><div class="mn-top"><span>EBITDA</span><b>£{elo / 1e6:g}–{ehi / 1e6:g}m</b></div>'
        f'<div class="mn-ax"><i class="mn-s" style="{band(elo, ehi, 5, 8)}"></i></div><div class="mn-tk"><span>£0.1m</span><span>£1m</span><span>£10m</span><span>£100m</span></div>'
        '<p class="mn-n"><span class="mn-tag">Scored</span>Target range for buyers, set by business type.</p></div>'
        f'<p class="mn-src">Bands from the {e(TH.get("sector", "digital").lower())} infrastructure thesis, the sector ranked today.</p>')

    # funnel, led by the investable universe: big numbers, a dot field (one dot per investable company, ranked in pink),
    # and the three steps with icons and bars. Every figure comes from the funnel in site.py.
    import random as _rnd
    univ, band_n, checks_n = funnel[1][1], funnel[2][1], funnel[3][1]
    cols = 41; rows = -(-univ // cols); gap = 7
    pink = set(_rnd.Random(univ * 7 + ranked).sample(range(univ), ranked))
    PK = ' class="pk"'
    dots = ''.join(f'<circle cx="{(i % cols) * gap + 3.5}" cy="{(i // cols) * gap + 3.5}" r="2.1"{PK if i in pink else ""}/>' for i in range(univ))
    field = (f'<svg class="fx-field" viewBox="0 0 {cols * gap} {rows * gap}" role="img" '
             f'aria-label="{univ:,} investable companies, of which {ranked:,} are ranked">{dots}</svg>')
    FICON = {'band': '<path d="M16 7.5a4 4 0 0 0-7.5 2V17M7 13h6M7 17h10"/>',
             'checks': '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M8.8 12.2l2.2 2.2 4.2-4.4"/>',
             'ranked': '<path d="M5 20v-5M9.7 20v-8M14.3 20v-11M19 20V4"/>'}
    fic = lambda k: f'<span class="fx-ic" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{FICON[k]}</svg></span>'
    fsteps = [('band', 'Sales £10–250m', band_n), ('checks', 'After ownership and sector checks', checks_n), ('ranked', 'Profitable and ranked', ranked)]
    funnel_html = (
        f'<div class="fx-top"><div><b class="band-n" data-n="{univ}">{univ:,}</b><span>investable UK companies</span></div>'
        '<span class="fx-ar" aria-hidden="true"><svg width="28" height="16" viewBox="0 0 28 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 8h22M18 2l6 6-6 6"/></svg></span>'
        f'<div class="fx-hot"><b class="band-n" data-n="{ranked}">{ranked:,}</b><span>ranked targets</span></div></div>'
        f'{field}<p class="fx-key"><span><i></i>Investable company</span><span><i class="pk"></i>Ranked target</span></p>'
        f'<p class="fx-from">From {funnel[0][1]:,} Companies House records in six digital-infrastructure industry codes. Investable means active, private, filing full accounts and three or more years old.</p>'
        '<ul class="fx-steps">' + ''.join(
            f'<li class="{"fx-last" if k == "ranked" else ""}">{fic(k)}<span class="fx-l">{e(l)}</span><b>{n:,}</b>'
            f'<span class="fx-bar" aria-hidden="true"><i style="width:{n / univ * 100:.1f}%"></i></span></li>' for k, l, n in fsteps) + '</ul>')

    page = open(f'{ROOT}/scripts/landing_template.html').read()
    fill = {
        '__UPDATED__': e(updated), '__TICKER__': tick, '__RANKED__': f'{ranked:,}', '__FUNNEL__': funnel_html, '__FUNNEL_SUMMARY__': e(f'{funnel[1][1]:,} investable companies → {ranked:,} ranked targets.'),
        '__SUBSECTORS__': sub_links, '__LATER__': later, '__SECTORS_LEAD__': e(sectors_lead), '__CRITERIA__': crit, '__WEIGHTS__': weights,
        '__BACKTEST__': bt_line, '__DEMO__': demo_btn, '__DIGITAL_RANKED__': str(sum(s['ranked'] for s in digital)),
        '__SUBSECTOR_COUNT__': str(len(digital)), '__EXPLORE_CLASS__': 'btn-ghost' if contact else 'btn-primary',
    }
    fill['__MANDATE__'] = mandate
    fill.update({'__WHY_TILES__': why_tiles, '__WHY_TABS__': why_tabs, '__WHY_PANES__': why_panes})
    fill.update(map_fill)

    # "Deals we track" strip under the opening: buyers of companies we track, short names and order from
    # config/deal_history.csv (strip_name, strip_order); rows without a strip_name are not shown.
    import csv
    deals = [r for r in csv.DictReader(open(f'{ROOT}/config/deal_history.csv')) if (r.get('strip_name') or '').strip()]
    deals.sort(key=lambda r: int(r.get('strip_order') or 999))
    names = [r['strip_name'].strip() for r in deals]
    row = ''.join(f'<span>{e(n)}</span><i aria-hidden="true">●</i>' for n in names)
    fill['__DEALS_LABEL__'] = e('Deals we track: ' + '; '.join(names))
    fill['__DEALS_ROW__'] = row

    # "Top 10 this week": rank, name, sub-sector and region from the map's public preview, score, and the move
    # against the ranking saved about a week earlier (data/outputs/rankings/ranking_YYYY-MM-DD.csv)
    import glob, pandas as pd
    from datetime import timedelta
    tops = sorted((c for c in _mp['companies'] if c.get('top')), key=lambda c: c['r'])
    latest = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str})
    num_by_rank = dict(zip(latest['rank'].astype(int), latest['CompanyNumber']))
    today = date.fromisoformat(str(U['date'])[:10])
    prev = None
    for f in sorted(glob.glob(f'{ROOT}/data/outputs/rankings/ranking_*.csv'), reverse=True):
        d = date.fromisoformat(os.path.basename(f)[8:18])
        if d <= today - timedelta(days=5):
            prev = pd.read_csv(f, dtype={'CompanyNumber': str}); break
    prev_rank = dict(zip(prev['CompanyNumber'], prev['rank'].astype(int))) if prev is not None else {}
    def move(r):
        p_ = prev_rank.get(num_by_rank.get(r))
        if prev is None: return ''
        if p_ is None: return '<span class="lb-ch up" title="New to the ranking this week">New</span>'
        if p_ == r: return '<span class="lb-ch" title="Same position as last week">= last week</span>'
        if p_ > r: return f'<span class="lb-ch up" title="Up {p_ - r} since last week">▲ {p_ - r}</span>'
        return f'<span class="lb-ch dn" title="Down {r - p_} since last week">▼ {r - p_}</span>'
    fill['__LEADERBOARD__'] = ''.join(
        f'<li class="lb-c"><span class="lb-r">{c["r"]}</span><span class="lb-t"><b>{e(c["n"])}</b><span>{e(c["sub"])} · {e(c["reg"])}</span></span>'
        f'<span class="lb-s"><b>{c["s"]:.1f}</b>{move(c["r"])}</span></li>' for c in tops)
    fill['__TOP_COUNT__'] = str(len(tops))

    # years of filed accounts held per company in the portal (history.py), for the Site vs Portal table
    hs = pd.read_csv(f'{ROOT}/data/outputs/history_summary.csv', dtype={'CompanyNumber': str})
    yrs = hs[hs['CompanyNumber'].isin(latest['CompanyNumber'])]['years_of_sales'].max()
    fill['__HIST_YRS__'] = str(int(yrs)) if pd.notna(yrs) else '4'
    for k, v in fill.items():
        page = page.replace(k, v)
    open(f'{ROOT}/docs/index.html', 'w').write(page)
    print('Built docs/index.html (landing page)')
