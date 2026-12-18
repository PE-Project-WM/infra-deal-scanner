"""Live Companies House check of the top-ranked companies (accuracy check, 16 Dec 2026).

For the top N of a ranking (default: digital, data/outputs/ranking_latest.csv, N = 30) it reads the live register and
flags anything that would make the page wrong: company not active, insolvency history, overdue accounts or
confirmation statement, newer accounts filed than the ones ranked, who controls it (company or individuals) against
our ownership label, the length of the latest accounting period, and charges (bank or fund debt) created in the last 180 days.
Names of individuals are never written: individuals are counted, companies are named.
Usage: CH_API_KEY=... python scripts/register_check.py [ranking.csv] [N] [out_prefix]
Writes <out_prefix>.csv and <out_prefix>.md (default data/verify/register_check).
"""
import os, sys, datetime
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import accounts as A

ROOT = A.ROOT
INDIVIDUAL_LABELS = ('Founder or family-owned', 'Founder-led, minority investor', 'UK group, owner-managed')


def check(num, r):
    out = {'rank': r['rank'], 'CompanyName': r['CompanyName'], 'CompanyNumber': num, 'flags': []}
    p = A.get(f'{A.API}/company/{num}')
    pj = p.json() if p is not None and p.status_code == 200 else {}
    out['status'] = pj.get('company_status', 'not found')
    if out['status'] != 'active':
        out['flags'].append(f"status is {out['status']}")
    if pj.get('has_insolvency_history'):
        out['flags'].append('insolvency history on the register')
    if (pj.get('accounts') or {}).get('overdue'):
        out['flags'].append('accounts overdue')
    if (pj.get('confirmation_statement') or {}).get('overdue'):
        out['flags'].append('confirmation statement overdue')
    la = (pj.get('accounts') or {}).get('last_accounts') or {}
    out['period_start'], out['period_end'] = la.get('period_start_on'), la.get('period_end_on') or la.get('made_up_to')
    try:
        days = (pd.to_datetime(out['period_end']) - pd.to_datetime(out['period_start'])).days + 1
        out['period_months'] = round(days / 30.44, 1)
    except Exception:
        out['period_months'] = None
    if out['period_months'] and not 11.5 <= out['period_months'] <= 12.5:
        out['flags'].append(f"latest accounts cover {out['period_months']:.0f} months ({out['period_start']} to {out['period_end']}): "
                            f"turnover and profit are not a 12-month year, so growth and size need scaling")
    fh = A.get(f'{A.API}/company/{num}/filing-history', params={'category': 'accounts', 'items_per_page': 5})
    items = [i for i in (fh.json().get('items', []) if fh is not None and fh.status_code == 200 else []) if i.get('type') == 'AA']
    latest = items[0].get('date') if items else None
    out['latest_accounts_filed'] = latest
    if latest and str(latest) > str(r.get('accounts_filed', ''))[:10]:
        out['flags'].append(f"newer accounts filed {latest} than the ones ranked ({str(r.get('accounts_filed'))[:10]})")
    ps = A.get(f'{A.API}/company/{num}/persons-with-significant-control', params={'items_per_page': 25})
    items = [i for i in (ps.json().get('items', []) if ps is not None and ps.status_code == 200 else []) if not i.get('ceased_on')]
    corps = [i.get('name', '') for i in items if 'corporate' in i.get('kind', '') or 'legal-person' in i.get('kind', '')]
    people = sum(1 for i in items if 'individual' in i.get('kind', ''))
    statements = A.get(f'{A.API}/company/{num}/persons-with-significant-control-statements')
    st = [s.get('statement', '') for s in (statements.json().get('items', []) if statements is not None and statements.status_code == 200 else []) if not s.get('ceased_on')]
    out['controllers'] = '; '.join(corps) + (f'{"; " if corps else ""}{people} individual(s)' if people else '') or ('; '.join(st) or 'none recorded')
    own = str(r.get('ownership', ''))
    if own in INDIVIDUAL_LABELS and corps and not people:
        out['flags'].append('we say owned by individuals, but the register shows a company in control')
    if own not in INDIVIDUAL_LABELS and own not in ('Unknown', 'Employee-owned (EOT)') and people and not corps:
        out['flags'].append(f'we say "{own}", but the register shows only individuals in control (check the chain above them)')
    ch = A.get(f'{A.API}/company/{num}/charges', params={'items_per_page': 25})
    since = (datetime.date.today() - datetime.timedelta(days=180)).isoformat()
    new = [c for c in (ch.json().get('items', []) if ch is not None and ch.status_code == 200 else []) if str(c.get('created_on', '')) >= since]
    if new:
        out['flags'].append(f'{len(new)} charge(s) created since {since}')
    out['flags'] = '; '.join(out['flags'])
    return out


def main(path=f'{ROOT}/data/outputs/ranking_latest.csv', n='30', prefix=f'{ROOT}/data/verify/register_check'):
    R = pd.read_csv(path, dtype={'CompanyNumber': str}).head(int(n))
    rows = [check(r['CompanyNumber'], r) for _, r in R.iterrows()]
    O = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(prefix), exist_ok=True)
    O.to_csv(f'{prefix}.csv', index=False)
    flagged = O[O['flags'] != '']
    L = [f'# Live register check, top {n} ({datetime.date.today().isoformat()})', '',
         f'{len(flagged)} of {len(O)} companies have something to look at.', '']
    L += [f"- {r.rank}. {str(r.CompanyName).title()}: {r.flags} (controllers: {r.controllers})" for r in flagged.itertuples()] or ['- Nothing flagged.']
    L += ['', 'Checked: status, insolvency history, overdue filings, newer accounts than ranked, accounts not covering 12 months, who is in control against our label, charges in the last 180 days. Individuals are counted, never named.']
    open(f'{prefix}.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main(*sys.argv[1:4])
