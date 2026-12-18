"""Mockup: the homepage's "Top 10 this week" with a tab per sector (December 2026, not live).

Builds data/sectors/preview/index.html from data/outputs/ranking_latest.csv (digital) and
data/sectors/<sector>/ranking_provisional.csv (new sectors). Storefront rule (William, 11 Dec 2026): top 10 names only,
score and rank, confidence, type of deal, a broad rounded price range and up to three reasons with no figures.
No exact financials, multiples, score breakdown, ownership or names outside the top 10 reach the page.
Usage: python scripts/sectors_preview.py
"""
import os, json, html
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/data/sectors/preview'
SECTORS = [('digital', 'Digital', f'{ROOT}/data/outputs/ranking_latest.csv', False),
           ('grid_heat', 'Grid and heat', f'{ROOT}/data/sectors/grid_heat/ranking_provisional.csv', True),
           ('water_waste', 'Water and waste', f'{ROOT}/data/sectors/water_waste/ranking_provisional.csv', True),
           ('transport', 'Transport', f'{ROOT}/data/sectors/transport/ranking_provisional.csv', True),
           ('social', 'Social', f'{ROOT}/data/sectors/social/ranking_provisional.csv', True)]
REASON = {   # criterion -> wording without figures
    'pts_revenue_visibility': 'Repeat or contracted revenue',
    'pts_growth': 'Sales growing',
    'pts_strategy_fit': 'Core to the sector',
    'pts_size_fit': 'Right size for a mid-market buyer',
    'pts_margin_quality': 'Strong margin for its type',
    'pts_balance_sheet': 'Sound balance sheet',
}
WEIGHT = {'pts_revenue_visibility': 20, 'pts_growth': 15, 'pts_strategy_fit': 15, 'pts_size_fit': 15, 'pts_margin_quality': 20, 'pts_balance_sheet': 15}
BANDS = [(0, 25, 'Under £25m'), (25, 50, '£25–50m'), (50, 100, '£50–100m'), (100, 250, '£100–250m'), (250, 1e9, 'Over £250m')]
TYPE_MULT = {'Network owner': (12, 18), 'Recurring services': (6, 8), 'Contractor': (5, 7)}


def price_band(r):
    """Broad indicative value band: EBITDA x the business type's range, rounded to a band. Project companies: none."""
    m = TYPE_MULT.get(str(r.get('business_type_label')))
    if not m or pd.isna(r.get('ebitda')) or r['ebitda'] <= 0:
        return 'Valued on the contract' if r.get('business_type_label') == 'Project company' else 'Not shown'
    mid = r['ebitda'] * (m[0] + m[1]) / 2 / 1e6
    return next(lab for lo, hi, lab in BANDS if lo <= mid < hi)


def reasons(r):
    share = {k: (r[k] / w if pd.notna(r.get(k)) else 0) for k, w in WEIGHT.items()}
    top = [k for k, v in sorted(share.items(), key=lambda x: -x[1]) if v >= 0.75][:3]
    return [REASON[k] for k in top] or ['Ranked on all six criteria']


def card(r, provisional):
    why = ''.join(f'<li>{html.escape(x)}</li>' for x in reasons(r))
    tag = '<span class="pv">Provisional</span>' if provisional else ''
    seg = html.escape(str(r.get('segment') or ''))
    return (f'<li class="c"><span class="r">{int(r["rank"])}</span><div class="t"><b>{html.escape(str(r["CompanyName"]).title())}</b>'
            f'<span>{seg}</span></div><div class="s"><b>{r["score"]:.0f}</b><span>{html.escape(str(r.get("confidence", "")))} confidence</span></div>'
            f'<div class="d"><dl><div><dt>Type of deal</dt><dd>{html.escape(str(r.get("business_type_label", "")))}</dd></div>'
            f'<div><dt>Indicative value</dt><dd>{price_band(r)}</dd></div></dl><p class="w">Why it ranks</p><ul>{why}</ul>{tag}</div></li>')


def main():
    os.makedirs(OUT, exist_ok=True)
    tabs, panels, counts = [], [], {}
    for i, (key, label, path, prov) in enumerate(SECTORS):
        if not os.path.exists(path):
            continue
        R = pd.read_csv(path, dtype={'CompanyNumber': str})
        counts[key] = len(R)
        sel = 'true' if i == 0 else 'false'
        tabs.append(f'<button role="tab" aria-selected="{sel}" data-k="{key}">{label}</button>')
        note = ('<p class="note">First pass: figures read automatically and not yet checked by hand. Scores may move as accounts are checked.</p>'
                if prov else '')
        panels.append(f'<div class="p" data-k="{key}"{"" if i == 0 else " hidden"}><p class="lead">Top {min(10, len(R))} of {len(R)} ranked {label.lower()} targets.</p>'
                      f'{note}<ol class="lb">{"".join(card(r, prov) for _, r in R.head(10).iterrows())}</ol></div>')
    page = TEMPLATE.replace('__TABS__', ''.join(tabs)).replace('__PANELS__', ''.join(panels)).replace(
        '__TOTAL__', f'{sum(counts.values()):,}')
    open(f'{OUT}/index.html', 'w').write(page)
    print(f'Saved {OUT}/index.html:', counts)


TEMPLATE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Northing: top 10 by sector (mockup)</title>
<style>
@font-face{font-family:'Inter';font-weight:400;src:url(../../../docs/fonts/inter-latin-400-normal.woff2) format('woff2')}
@font-face{font-family:'Inter';font-weight:600;src:url(../../../docs/fonts/inter-latin-600-normal.woff2) format('woff2')}
@font-face{font-family:'Sora';font-weight:800;src:url(../../../docs/fonts/sora-latin-800-normal.woff2) format('woff2')}
:root{--bg:#121516;--text:#F2F4F5;--muted:#A3ABAF;--pink:#FF1F5A;--pink-text:#FF4F7B;--head:'Sora',system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 Inter,system-ui,sans-serif}
.wrap{max-width:760px;margin:0 auto;padding:48px 16px 64px}
h2{font-family:var(--head);font-weight:800;font-size:32px;line-height:1.1;margin:0}
.sub{color:var(--muted);margin:8px 0 0}
.tabs{display:flex;gap:8px;overflow-x:auto;margin:24px -16px 0;padding:0 16px 4px;scrollbar-width:none}
.tabs button{all:unset;cursor:pointer;white-space:nowrap;padding:9px 14px;border-radius:999px;border:1px solid #2E3437;color:var(--muted);font-weight:600;font-size:14px}
.tabs button[aria-selected=true]{background:var(--pink);border-color:var(--pink);color:#fff}
.lead{margin:20px 0 0;color:var(--muted)}
.note{margin:8px 0 0;font-size:13px;color:#C9CFD2;border-left:2px solid var(--pink-text);padding-left:10px}
.lb{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:8px;align-items:start}
.c{display:grid;grid-template-columns:44px 1fr auto;align-items:center;gap:12px;padding:14px 16px;border-radius:12px;background:#191C1E;border:1px solid #262B2E;cursor:pointer}
.c:first-child{border-color:rgba(255,31,90,.45);background:#21191D}
.r{font-family:var(--head);font-weight:800;font-size:26px;color:var(--pink-text);text-align:center}
.t{min-width:0}.t b{display:block;font-size:15px;line-height:20px}.t span{display:block;font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.s{text-align:right}.s b{display:block;font-family:var(--head);font-weight:800;font-size:20px}.s span{font-size:11px;color:#8E979B;white-space:nowrap}
.d{grid-column:1/-1;display:none;border-top:1px solid #262B2E;padding-top:12px}
.c.open .d{display:block}
dl{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0}dt{font-size:12px;color:var(--muted)}dd{margin:2px 0 0;font-weight:600}
.w{margin:12px 0 4px;font-size:12px;color:var(--muted)}ul{margin:0;padding-left:18px}li li{margin:2px 0}
.pv{display:inline-block;margin-top:12px;font-size:11px;font-weight:600;color:var(--pink-text);border:1px solid #5A2236;border-radius:999px;padding:2px 8px}
@media (min-width:900px){.wrap{max-width:1100px;padding-top:72px}h2{font-size:44px}.lb{grid-template-columns:1fr 1fr}}
</style></head><body><section class="wrap">
<h2>Top 10 by sector</h2><p class="sub">__TOTAL__ ranked UK infrastructure targets across five sectors. Weekly ranking.</p>
<div class="tabs" role="tablist" aria-label="Sector">__TABS__</div>
__PANELS__
</section>
<script>
document.querySelectorAll('.tabs button').forEach(function(b){b.onclick=function(){
 document.querySelectorAll('.tabs button').forEach(function(x){x.setAttribute('aria-selected',x===b)});
 document.querySelectorAll('.p').forEach(function(p){p.hidden=p.dataset.k!==b.dataset.k})}});
document.querySelectorAll('.c').forEach(function(c){c.onclick=function(){c.classList.toggle('open')}});
</script></body></html>'''

if __name__ == '__main__':
    main()
