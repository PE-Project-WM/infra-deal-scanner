"""Valuation workbook for a deep-pass sector (first pass branch): shortlist, assumptions, three company models
(projection, DCF, buyout check), valuation summary, infrastructure labels, flags and notes.

Usage: SECTOR=water_waste python scripts/workbook/sector_build.py out.xlsx
Inputs: data/sectors/<sector>/ranking_provisional.csv, config/thesis/<sector>.json, config/sectors/<sector>_infra.csv,
config/sectors/<sector>_notes.csv and the three company blocks below, each read by hand from the filed accounts.
Skills: xlsx, dcf-model, irr-moic-calculator, lbo-model.
"""
import os, sys, json
os.environ.setdefault('SECTOR', 'water_waste')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import part2
from part2 import *   # formatting helpers (font, title, header_row, BOX, colours) and the model builders

SECTOR = os.environ['SECTOR']
T = json.load(open(f'{REPO}/config/thesis/{SECTOR}.json'))
R = pd.read_csv(f'{REPO}/data/sectors/{SECTOR}/ranking_provisional.csv', dtype={'CompanyNumber': str})
LABEL = {'water_waste': 'water and waste', 'grid_heat': 'grid and heat', 'transport': 'transport', 'social': 'social infrastructure'}.get(SECTOR, SECTOR)

# The three best realistic targets (IN the sector, accessibility High or Medium, confidence High or Medium), with
# figures read by hand from each company's latest accounts. £m.
PICKS = {
    'water_waste': [
        dict(num='03979110', name='PH Hull & Sons', fy='FY Apr 2025', kind='recurring_services',
             rev=18.174, rev_prior=15.097, ebitda=5.041, qoe=0.0, cash=2.128, debt=0.624, da=0.536, capex=0.528,
             src='PH Hull & Sons Ltd accounts, year to 30 Apr 2025 (filed 13 Jan 2026): turnover £18,173,795 (2024: £15,097,150); '
                 'operating profit £4,504,169 + depreciation £536,410; cash £2,127,536; bank loans £174,375 and hire purchase £449,407; '
                 'tangible additions £440,076 and intangible £87,546.',
             note='Family-owned food-factory waste business; paid £3.1m of dividends in the year (2024: £2.5m). No adjustment to EBITDA.'),
        dict(num='01886862', name='P A Wright & Sons (Wrights of Twycross)', fy='FY Mar 2025', kind='recurring_services',
             rev=37.954, rev_prior=29.947, ebitda=12.842, qoe=0.0, cash=4.821, debt=8.639, da=3.047, capex=3.221,
             src='P A Wright & Sons Ltd group accounts, year to 31 Mar 2025 (filed 19 Dec 2025): turnover £37,953,671 (2024: £29,946,786); '
                 'operating profit £9,795,006 + depreciation £1,583,636 (owned) and £1,463,430 (finance leases); cash £4,821,230; '
                 'bank loans £520,444; finance leases £8,118,157; purchase of fixed assets £3,221,458.',
             note='Group of a farming parent and Wrights of Twycross (wastewater tankering, drainage and biosolids for water companies; '
                  'Severn Trent biosolids frameworks to April 2031, extendable to 2036, and a United Utilities biosolids transport framework from September 2025). The accounts give no split by activity; Wrights of Twycross alone had '
                  'turnover of £34.9m, so farming is roughly £3m. Customer concentration is mentioned but not quantified.'),
        dict(num='04880888', name='R.A. Dalton', fy='FY Sep 2025', kind='recurring_services',
             rev=19.012, rev_prior=15.075, ebitda=3.424, qoe=0.0, cash=3.479, debt=0.0, da=0.334, capex=0.385,
             src='R.A. Dalton Ltd group accounts, year to 30 Sep 2025 (filed 2 Jul 2026): turnover £19,011,582 (2024: £15,074,734); '
                 'operating profit £3,090,174 + depreciation £249,078 and amortisation £85,009; cash £3,478,552; no borrowings shown; '
                 'purchase of tangible fixed assets £385,174; dividends £86,000.',
             note='Owned by its directors. Waste water services nationally: installation, maintenance and sales of treatment systems, with '
                  'repeat business; the accounts give no split between them. Part of the 26% growth came with the purchase of S and S '
                  'Site Services (its share is not disclosed), so organic growth is lower.'),
    ],
    'grid_heat': [
        dict(num='05727574', name='Global Substation Solutions', fy='FY Mar 2025', kind='contractor',
             rev=17.029, rev_prior=13.094, ebitda=4.774, qoe=0.0, cash=3.296, debt=0.0, da=0.164, capex=0.385,
             src='Global Substation Solutions Ltd accounts, year to 30 Mar 2025 (filed 30 Apr 2026): turnover £17,028,549 (2024: £13,094,351); '
                 'operating profit £4,610,437 + depreciation £163,772; cash £3,295,786; no bank debt ("operates without any external funding"), '
                 'finance leases repaid; tangible additions £384,707; dividends £2,328,000.',
             note='Founder-owned substation and power-systems engineering contractor for transmission, distribution and generation. '
                  'The strategic report quotes turnover of £16.3m (+21%), which does not match the income statement (£17.0m, +30%); the '
                  'prior year was restated. About £316k of subcontracting went to an overseas company owned by the directors.'),
        dict(num='09112352', name='Avidety', fy='FY Jul 2025', kind='contractor',
             rev=18.408, rev_prior=16.659, ebitda=3.071, qoe=0.0, cash=2.546, debt=0.575, da=0.365, capex=0.782,
             src='Avidety Ltd accounts, year to 31 Jul 2025 (filed 30 Apr 2026): turnover £18,407,967 (2024: £16,659,145); '
                 'operating profit £2,706,889 + depreciation £364,543; cash £2,546,447; finance leases £19,096 plus about £556k owed to the '
                 'director and family shareholders (treated as debt); purchase of tangible fixed assets £781,863.',
             note='Founder-owned contractor refurbishing and building overhead and underground electricity distribution networks. The register '
                  'shows two new controllers from March 2026: confirm the ownership. Trade debtors rose from £2.2m to £3.7m.'),
        dict(num='12334803', name='Prestige Pipelaying JV', fy='FY Nov 2025', kind='contractor',
             rev=22.788, rev_prior=20.686, ebitda=4.296, qoe=0.0, cash=1.541, debt=0.986, da=0.327, capex=0.510,
             src='Prestige Pipelaying JV Ltd accounts, year to 30 Nov 2025 (filed 24 Aug 2026): turnover £22,787,775 (2024: £20,686,212); '
                 'operating profit £3,968,139 + depreciation £327,484; cash £1,541,111; hire purchase and finance leases £985,553; '
                 'purchase of tangible fixed assets £509,723; dividends £3,107,201.',
             note='Joint venture of two founder-owned contractors: gas, water, electricity and heat network installation and reinstatement in '
                  'the East of England. Revenue comes from a few framework clients (stated, not quantified) and follows Ofgem and Ofwat '
                  'spending cycles. Dividends (£3.1m) exceeded profit after tax.'),
    ],
    'transport': [
        dict(num='03483672', name='Cullen Group (Solent Stevedores)', fy='FY Dec 2025', kind='recurring_services',
             rev=61.959, rev_prior=56.364, ebitda=7.967, qoe=0.0, cash=7.545, debt=6.782, da=2.568, capex=3.213,
             src='Cullen Group Ltd group accounts, year to 31 Dec 2025 (filed 23 Sep 2026): turnover £61,958,826 (2024: £56,364,091); '
                 'operating profit £5,398,942 + depreciation £2,528,674 and amortisation £38,947; cash £7,544,588; creditors due after '
                 'more than one year £5,517,700 (bank loans and finance leases) plus an estimated £1.26m due within one year (the year\'s '
                 'finance-lease payments; the notes splitting it were not in the pages read); purchase of tangible fixed assets £3,213,176; '
                 'dividends £1,250,000.',
             note='Owner-managed stevedoring and port-services group trading as Solent Stevedores at the Port of Southampton (bulks, '
                  'fresh produce, cruise vessel support and the Western Docks rail terminal). It works on land and quays it does not own: '
                  'operating lease charges were £12.6m in the year, so a buyer would look at lease-adjusted debt. Loans of £0.58m were '
                  'made to directors in the year.'),
        dict(num='03478909', name='Bridgeway Consulting', fy='FY Dec 2025', kind='contractor',
             rev=50.272, rev_prior=47.103, ebitda=11.561, qoe=0.0, cash=6.514, debt=0.0, da=0.564, capex=0.246,
             src='Bridgeway Consulting Ltd accounts, year to 31 Dec 2025 (filed 28 Sep 2026): turnover £50,271,793 (2024: £47,102,505); '
                 'operating profit £10,996,961 + depreciation and other fixed asset costs £563,905; cash £6,514,065; no borrowings shown; '
                 'purchase of tangible fixed assets £246,198; dividends £8,000,000 (2024: £8,000,000).',
             note='Owner-managed rail engineering business working track-side for Network Rail and major contractors. Operating profit '
                  'doubled in the year (2024: £5.4m) as less profitable work was replaced with riskier, more profitable work; at the 2024 '
                  'level EBITDA was £6.0m, so the value range is sensitive to whether this margin holds. R&D costs net of the expenditure '
                  'credit were £280k.'),
        dict(num='03104926', name='Victoria Wharves', fy='FY Jun 2025', kind='recurring_services',
             rev=13.674, rev_prior=14.216, ebitda=2.029, qoe=0.0, cash=0.091, debt=0.0, da=0.222, capex=0.576,
             src='Victoria Wharves Ltd accounts, year to 30 Jun 2025 (filed 11 Mar 2026): turnover £13,674k (prior 9-month period £10,662k, '
                 '£14,216k scaled to 12 months); operating profit £1,807k + depreciation £222k; cash £91k; no borrowings; tangible additions '
                 '£576k; amounts owed by group companies £23,975k (excluded: assumed settled with the seller on a sale); dividends £5.0m.',
             note='Family-owned general cargo port operator at Cattedown, Plymouth, with shipping agency and road haulage. The board\'s own '
                  'EBITDA after adding back group management charges is £2.43m; the statutory £2.03m is used here. Cash is swept to the group, '
                  'so the company holds almost none; the port land may sit elsewhere in the group.'),
    ],
}[SECTOR]
LIMITS = {
    'water_waste': 'Group accounts are used where a UK holding company files them; P A Wright & Sons includes a small farming business that the accounts do not separate.',
    'grid_heat': 'All three are contractors: their work follows network operators\' regulated spending cycles (Ofgem RIIO, Ofwat AMP), and none discloses its framework terms or order book.',
    'transport': 'None of the three owns its port or rail asset: Cullen and Victoria Wharves operate on land and quays held by others, and Bridgeway\'s work follows Network Rail\'s spending periods. Cullen\'s current debt is estimated, and Victoria Wharves\' group balances are excluded.',
}


def company(p):
    t = T['business_types'][p['kind']]
    lo, mid, hi = t['price_range']['low'], t['price_range']['mid'], t['price_range']['high']
    r = R[R['CompanyNumber'] == p['num']]
    rank = int(r['rank'].iloc[0]) if len(r) else None
    return dict(name=p['name'], rev=p['rev'], rev_prior=p['rev_prior'], ebitda=p['ebitda'], qoe=p['qoe'], da=p['da'], capex=p['capex'],
                cash=p['cash'], debt=p['debt'], growth=0.05, margin=round(p['ebitda'] / p['rev'], 3),
                capex_pct=round(max(p['capex'] / p['rev'], 0.002), 3), da_pct=round(p['da'] / p['rev'], 3), nwc=0.05, fx=1.0, fy=p['fy'],
                mult=(lo, mid, hi), lev=t['debt_turns'], kind=t['label'],
                src=f"{p['src']} Rank {rank} of the provisional {LABEL} ranking; business type {t['label'].lower()} "
                    f"(price range {lo:.0f}-{hi:.0f}x, debt {t['debt_turns']:.1f}x). Forecast growth 5% a year is an assumption (blue cell).",
                note=p['note'])


part2.COS = [company(p) for p in PICKS]


def build_shortlist(wb):
    ws = wb.create_sheet('Shortlist', 0)
    title(ws, f'Top 25: UK {LABEL} (provisional, deep pass)',
          'Ranked by the v4 score with this sector\'s settings. Fit and accessibility are shown side by side and never blended. Public data only; illustrative.')
    heads = ['Rank', 'Company', 'Company number', 'Score', 'Confidence', 'In the sector', 'Business type', 'Turnover (£m)', 'EBITDA (£m)',
             'EBITDA margin', 'Ownership', 'Accessibility', 'Figures source']
    header_row(ws, 4, heads)
    for i, (_, r) in enumerate(R.head(25).iterrows()):
        vals = [int(r['rank']), str(r['CompanyName']).title(), r['CompanyNumber'], r['score'], r['confidence'], r['relevance'],
                r['business_type_label'], r['turnover'] / 1e6, r['ebitda'] / 1e6, r['ebitda'] / r['turnover'] if r['turnover'] else 0,
                r['ownership'], str(r['accessibility']), r['figures_source']]
        fmts = [None, None, None, '0.0', None, None, None, '#,##0.0', '#,##0.0', PCT, None, None, None]
        for j, (v, f) in enumerate(zip(vals, fmts), 1):
            c = ws.cell(row=5 + i, column=j, value=v); c.font = font(); c.border = BOX
            if f: c.number_format = f
    for j, w in enumerate([6, 40, 12, 7, 11, 10, 18, 12, 11, 11, 26, 50, 40], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = 'C5'
    ws.cell(row=31, column=1, value='EBITDA = operating profit + depreciation and amortisation as filed; for groups the group accounts. '
            '"Checked against the filing" or "corrected by hand" in the source column means the figures were compared with the filed accounts.').font = font(size=9, color='595959')


def build_labels(wb):
    p = f'{REPO}/config/sectors/{SECTOR}_infra.csv'
    if not os.path.exists(p):
        return
    L = pd.read_csv(p, dtype={'CompanyNumber': str}).fillna('')
    L = L.merge(R[['CompanyNumber', 'rank']], on='CompanyNumber', how='left').sort_values('rank')
    ws = wb.create_sheet('Infra test')
    title(ws, 'Infrastructure test: how an infrastructure investor would label each company',
          'From each company\'s accounts (deep pass); shown, not scored. Basis: stated / described in the accounts, public information, or inferred.')
    keys = ['rank', 'CompanyName', 'revenue_type', 'revenue_type_basis', 'contract_length', 'contract_length_basis', 'inflation_linkage',
            'inflation_basis', 'infra_tier', 'tier_reason', 'barriers_to_entry', 'essential_service', 'evidence', 'source']
    heads = ['Rank', 'Company', 'Revenue type', 'Basis', 'Typical contract', 'Basis', 'Inflation linkage', 'Basis', 'Infra tier', 'Tier reason',
             'Barriers to entry', 'Essential service', 'Evidence', 'Source']
    header_row(ws, 4, heads)
    for i, (_, r) in enumerate(L.iterrows()):
        for j, k in enumerate(keys, 1):
            v = r[k]
            if k == 'rank':
                v = int(v) if pd.notna(v) and v != '' else 'not ranked'
            elif k == 'CompanyName':
                v = str(v).title()
            c = ws.cell(row=5 + i, column=j, value=v); c.font = font(); c.border = BOX
            c.alignment = Alignment(vertical='top', wrap_text=k in ('tier_reason', 'barriers_to_entry', 'essential_service', 'evidence', 'source'))
    for j, w in enumerate([8, 34, 12, 10, 13, 10, 12, 10, 11, 30, 30, 26, 60, 40], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = 'C5'


def build_flags(wb):
    p = f'{REPO}/config/sectors/{SECTOR}_notes.csv'
    if not os.path.exists(p):
        return
    N = pd.read_csv(p, dtype={'CompanyNumber': str}).fillna('').merge(R[['CompanyNumber', 'rank']], on='CompanyNumber', how='left').sort_values('rank')
    ws = wb.create_sheet('Flags')
    title(ws, 'What an investor should know: flags found in the filings', 'Read from each company\'s latest accounts (and public sources where stated). Firms are named; individuals are not.')
    header_row(ws, 4, ['Rank', 'Company', 'Company number', 'Flag'])
    for i, (_, r) in enumerate(N.iterrows()):
        vals = [int(r['rank']) if pd.notna(r['rank']) else 'not ranked', str(r['CompanyName']).title(), r['CompanyNumber'], r['check']]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=5 + i, column=j, value=v); c.font = font(); c.border = BOX
            c.alignment = Alignment(vertical='top', wrap_text=j == 4)
    for j, w in enumerate([10, 38, 14, 120], 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_contracts(wb):
    """Public contract awards (Find a Tender, Contracts Finder; scripts/contracts.py). Shown, not scored."""
    pm, ps = f'{REPO}/data/contracts/matches.csv', f'{REPO}/data/contracts/summary.csv'
    if not (os.path.exists(pm) and os.path.exists(ps)):
        return
    U = pd.read_csv(ps, dtype={'CompanyNumber': str})
    U = U[U['sector'] == SECTOR].set_index('CompanyNumber')
    M = pd.read_csv(pm, dtype={'CompanyNumber': str}, keep_default_na=False)
    M = M[M['sector'] == SECTOR]
    ws = wb.create_sheet('Contracts')
    title(ws, 'Public contracts: awards on Find a Tender and Contracts Finder since 2021',
          'Matched by Companies House number (confirmed) or by name (possible). A framework value is the whole framework, shared by '
          'every supplier, not this company\'s income. Shown for information; not part of the score.')
    header_row(ws, 4, ['Rank', 'Company', 'Awards found', 'Of which frameworks', 'Matched by number', 'Won alone (£m)', 'Latest award', 'Main buyers'])
    top = R.head(25)
    for i, (_, r) in enumerate(top.iterrows()):
        u = U.loc[r['CompanyNumber']] if r['CompanyNumber'] in U.index else None
        vals = [int(r['rank']), str(r['CompanyName']).title()] + ([int(u['awards']), int(u['frameworks']), int(u['confirmed']),
                round(u['sole_supplier_value_gbp'] / 1e6, 2) if pd.notna(u['sole_supplier_value_gbp']) else None, u['latest_award'], u['main_buyers']]
                if u is not None else [0, 0, 0, None, 'none found', ''])
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=5 + i, column=j, value=v); c.font = font(); c.border = BOX
    r0 = 5 + len(top) + 2
    ws.cell(row=r0, column=1, value='Awards to the three valued companies (most recent first)').font = font(bold=True)
    heads = ['Company', 'Date', 'Buyer', 'Title', 'Value (£m)', 'Shared or framework', 'Contract start', 'Contract end', 'Match', 'Notice']
    header_row(ws, r0 + 1, heads)
    row = r0 + 2
    for p in PICKS:
        g = M[M['CompanyNumber'] == p['num']].sort_values('date', ascending=False).drop_duplicates(['ocid', 'award_id'])
        if not len(g):
            ws.cell(row=row, column=1, value=p['name']).font = font(); ws.cell(row=row, column=3, value='None found').font = font(); row += 1
            continue
        for _, x in g.head(25).iterrows():
            v = pd.to_numeric(x['value'], errors='coerce')
            shared = str(x['framework']) == 'True' or str(x['n_suppliers']) not in ('1', '1.0')
            vals = [p['name'], x['date'], x['buyer'], x['title'] or x['award_title'], round(v / 1e6, 3) if pd.notna(v) else None,
                    'yes' if shared else 'no', x['start'], x['end'], x['match'], x['url']]
            for j, val in enumerate(vals, 1):
                c = ws.cell(row=row, column=j, value=val); c.font = font(); c.border = BOX
            row += 1
    for j, w in enumerate([34, 12, 34, 50, 12, 14, 13, 13, 24, 60], 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def build_notes(wb):
    ws = wb.create_sheet('Notes')
    title(ws, 'Notes: method, sources and known limits', 'Read this before relying on any number in the workbook.')
    pr = {k: v['price_range'] for k, v in T['business_types'].items() if isinstance(v, dict) and v.get('price_range')}
    blocks = [
        ('What this is', [
            f'A ranking of UK {LABEL} companies from public Companies House data, scored with the same method as digital (v4) and this sector\'s settings (config/thesis/{SECTOR}.json).',
            'Deep pass (Dec 2026): sector calls made by hand from each filing, figures checked against the filed accounts for the top companies, owners checked against the filings and the news, three years of accounts read.',
            'Built by William Mikollovci with Claude, Python and GitHub Actions. Skills used: xlsx, dcf-model, irr-moic-calculator, lbo-model, deal-screening, market-map-and-sourcing.']),
        ('Valuation method', [
            'Price ranges by business type (EV / EBITDA): ' + '; '.join(f"{k.replace('_', ' ')} {v['low']:.0f}-{v['mid']:.0f}-{v['high']:.0f}x" for k, v in pr.items()) + '.',
            *[f"{k.replace('_', ' ').capitalize()}: {v['why']}" for k, v in pr.items()],
            'DCF: five-year projection at 5% growth with the latest margin held flat, discounted at the WACC on the Assumptions sheet, exit at the middle multiple held flat.',
            'Buyout check: buy at the middle multiple with senior debt at the type\'s debt multiple, sweep spare cash to repay debt, sell after five years at the same multiple. Prices are cash-free and debt-free.']),
        ('Known limits', [
            'Three companies are valued: the best realistic targets in the provisional ranking (in the sector, owned by individuals or a UK holding company, figures confidence High or Medium). Carve-outs and recent buyouts rank higher but are not approachable today.',
            'Forecasts are simple percentage assumptions, not management numbers. No company in the sector publishes a contract book; most contract lengths and inflation terms are not in the accounts.',
            LIMITS.get(SECTOR, 'Group accounts are used where a UK holding company files them.'),
            'Illustrative analysis from public information only. Not investment advice.']),
        ('Sources', [
            'Companies House: bulk company data, filing history and document APIs, PSC register; each company\'s filed accounts as cited on the Models sheet.',
            'Deal benchmarks and their sources: config/deals/README.md and config/thesis/' + SECTOR + '.json in the repository.']),
    ]
    r = 4
    for head, lines in blocks:
        ws.cell(row=r, column=1, value=head).font = font(bold=True, color=TEAL, size=11); r += 1
        for t in lines:
            c = ws.cell(row=r, column=1, value=t); c.font = font(); c.alignment = Alignment(wrap_text=True, vertical='top')
            ws.row_dimensions[r].height = 30 if len(t) > 150 else 15
            r += 1
        r += 1
    ws.column_dimensions['A'].width = 160


if __name__ == '__main__':
    out_path = sys.argv[1] if len(sys.argv) > 1 else f'{REPO}/data/sectors/{SECTOR}/Northing_{SECTOR}_valuation.xlsx'
    wb = Workbook(); wb.remove(wb.active)
    build_shortlist(wb)
    k0 = PICKS[0]['kind']; rs = T['business_types'][k0]['price_range']; kl = T['business_types'][k0]['label'].lower()
    build_assumptions(wb, overrides={
        'Default price range: low': (rs['low'], f"{T['business_types'][k0]['label']} in {LABEL}: {rs['why']}"),
        'Default price range: middle': (rs['mid'], f'Middle of the {kl} range; each company has its own range on the Models sheet.'),
        'Default price range: high': (rs['high'], f'Top of the {kl} range.'),
        'Beta': ({'grid_heat': 1.1, 'transport': 1.1}.get(SECTOR, 1.0), {'grid_heat': 'Assumption: network contractors, more cyclical than utility services because work follows regulated spending cycles.',
                 'transport': 'Assumption: port services and a rail contractor, tied to trade volumes and Network Rail spending periods.'}.get(
            SECTOR, 'Assumption: waste and utility services, less cyclical than general contracting.')),
    })
    out = build_models(wb)
    names = ', '.join(c['name'] for c in part2.COS)
    build_valuation(wb, out, sub=f'{names}: the best realistic {LABEL} targets a mid-market buyer could approach today. Price range, DCF and a buyout (LBO) check, in £m. Links to Models and Assumptions; nothing is typed in here.',
                    notes_override=[
                        'EV = enterprise value (price for the whole business, cash-free and debt-free). Low / middle / high use each company\'s price range on the Models sheet, set by its business type.',
                        'DCF EV values five years of cash flow plus an exit value at the middle multiple (held flat).',
                        'Buyout IRR and MOIC: buy at the middle multiple with senior debt at the type\'s debt multiple, repay debt from cash flow, sell after 5 years at the same multiple.',
                        'Max entry multiple for hurdle: the highest price (EV / EBITDA) at which the buyout still earns the target IRR. Compare it with the price range.',
                        'Illustrative only: projections are simple percentage assumptions, not management forecasts. Public data only; not investment advice.'])
    build_labels(wb)
    build_flags(wb)
    build_contracts(wb)
    build_notes(wb)
    wb.save(out_path)
    print('saved', out_path)
