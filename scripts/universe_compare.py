"""Compare two digital rankings, e.g. main before and a branch after the universe extension (method v4.1).

Usage: python scripts/universe_compare.py <old ranking csv> <new ranking csv> [<out.md>]
Reports: ranked count before and after; who entered and left the top 10 and why (new company, or a move);
the newly ranked companies (in the new file, not the old one) with their rank, score, segment and sector call;
and the biggest moves among companies ranked in both.
Skills: deal-screening.
"""
import sys
import pandas as pd


def load(p):
    return pd.read_csv(p, dtype={'CompanyNumber': str})


def main(old_p, new_p, out_p=None):
    O, N = load(old_p), load(new_p)
    o, n = O.set_index('CompanyNumber'), N.set_index('CompanyNumber')
    added = N[~N['CompanyNumber'].isin(O['CompanyNumber'])]
    dropped = O[~O['CompanyNumber'].isin(N['CompanyNumber'])]
    t_old, t_new = set(O.head(10)['CompanyNumber']), set(N.head(10)['CompanyNumber'])
    name = lambda num: (n['CompanyName'].get(num) if num in n.index else o['CompanyName'].get(num)).title()
    L = [f'# Digital ranking: before and after', '',
         f'Ranked companies: {len(O)} before, {len(N)} after ({len(added)} newly ranked, {len(dropped)} no longer ranked).', '',
         '## Top 10', '']
    for num in sorted(t_new - t_old, key=lambda x: n.at[x, 'rank']):
        why = 'newly ranked (extra industry codes)' if num in added['CompanyNumber'].values else f"up from rank {int(o.at[num, 'rank'])}"
        L.append(f"- Enters at {int(n.at[num, 'rank'])}: {name(num)} ({n.at[num, 'score']}; {why})")
    for num in sorted(t_old - t_new, key=lambda x: o.at[x, 'rank']):
        now = f"now rank {int(n.at[num, 'rank'])}" if num in n.index else 'no longer ranked'
        L.append(f"- Leaves (was {int(o.at[num, 'rank'])}): {name(num)} ({now})")
    if t_old == t_new:
        L.append('- No change to the top 10.')
    L += ['', '## Newly ranked companies', '']
    if len(added):
        L += ['| Rank | Company | Score | Segment | Sector call | Ownership |', '| --- | --- | --- | --- | --- | --- |']
        for r in added.head(25).itertuples():
            L.append(f"| {r.rank} | {r.CompanyName.title()} | {r.score} | {getattr(r, 'segment', '')} | {getattr(r, 'relevance', '')} | {getattr(r, 'ownership', '')} |")
    else:
        L.append('None.')
    both = N[N['CompanyNumber'].isin(O['CompanyNumber'])].copy()
    both['move'] = both['CompanyNumber'].map(o['rank']) - both['rank']
    big = both.reindex(both['move'].abs().sort_values(ascending=False).index).head(10)
    L += ['', '## Biggest moves among companies ranked before and after', '']
    L += [f"- {r.CompanyName.title()}: {int(r.rank + r.move)} to {r.rank}" for r in big.itertuples() if r.move]
    text = '\n'.join(L) + '\n'
    if out_p:
        open(out_p, 'w').write(text)
    print(text)


if __name__ == '__main__':
    main(*sys.argv[1:4])
