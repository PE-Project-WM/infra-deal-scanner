# UK Digital Infrastructure Screen

**Live site: https://pe-project-wm.github.io/infra-deal-scanner/**

A thesis-led deal screen for UK digital infrastructure (fibre, wireless, data centres, satellite, network build and maintenance). It turns a written investment thesis into a ranked list of companies using only public Companies House data, then checks for changes every week and explains every move in the ranking.

Built by William Mikollovci with Python, GitHub Actions and Claude.

## What it does

| Step | What happens | Code |
|---|---|---|
| 1. Thesis | A testable claim about the sector, with kill criteria, turned into a criteria file: industry codes, £10–250m turnover, hard stops, scoring weights, business types, price ranges. One file per sector; the general method and the sector appendix are in `method/` | `config/thesis/digital.json`, `scripts/settings.py`, `method/METHOD.md` |
| 2. Universe | Companies House bulk data: 48,467 companies in the six industry codes → 1,209 active, private, full-accounts filers | notebook (Colab) |
| 3. Accounts | Latest accounts read for every company: digital (iXBRL) tags first, the accounts text as a backup, plus a currency check | `scripts/accounts.py` |
| 4. Clean | Implausible numbers flagged, owners traced through parent companies (PSC register), duplicates merged, off-thesis firms removed with a logged reason | `scripts/clean.py` |
| 4b. Three years and EBITDA rules (v4) | The last three filings of every company going forward, tagged or scanned, each year checked against the next filing; one set of EBITDA rules for every company (missing D&A, R&D credits, IFRS 16, one-year margin jumps, checked exceptional items) | `scripts/history_fetch.py` (Actions: deep_dive.yml, mode history), `scripts/history_parse.py`, `scripts/history.py`, `scripts/normalise.py`, `config/ebitda_adjustments.csv` |
| 5. Score | Six weighted criteria out of 100 (method v4, 26 Nov 2026): repeat revenue (read from the accounts for most), sales growth, fit, EBITDA size, margin, balance sheet, each judged against the company's business type (network owner, recurring services, contractor, project company). Network owners still building go on their own list. Accessibility and confidence are shown beside the score, never blended in. Weights back-tested against 2023-26 deals | `scripts/score.py`, `scripts/backtest.py`, `config/business_type.csv`, `config/deal_history.csv` |
| 6. Weekly update | New accounts, owners, charges, directors and status changes; re-rank and explain each move from the points that changed | `scripts/monitor.py`, `scripts/compare.py` |
| 6b. Deal types and correlation (Version 2) | Each company labelled Steady compounder, Fixable dip or High-growth (which kind of fund it suits) and tagged with its main demand driver; the top 10 is tested for hidden concentration on one macro factor (amber at 30%, red at 50%) | `scripts/lenses.py`, `config/demand_drivers.json`, `config/demand_driver_overrides.csv` |
| 6c. Profiles | Why each company is on the list and what to check first (ownership, interest cover, margin swings, estimated figures, growth source) | `scripts/profiles.py`, `config/company_notes.csv` |
| 6d. Price check | Indicative price range from listed peers and deal multiples, plus a sponsor returns check (walk-away multiple for a 20% IRR, exit flat to entry, debt fixed in pounds). Kept separate from the score | `scripts/valuation.py`, `config/valuation.json` |
| 6e. Size check | Likely deal size for every ranked company: EBITDA times the services or contractor range, or a 12–18x range for owners of towers and fibre networks, using a public deal value where one exists. Flags companies probably above £250m or below £10m. Does not change the score | `scripts/size_check.py`, `config/asset_owners.csv` |
| 6f. Sectors | Places every company in one of the sectors in `config/sectors.json` by its main activity: checked companies from `config/sector_map.csv`, the rest by industry code only (and marked so). Adding a sector means adding one entry to the config; the website builds its sector table and sector page from it. Does not change the score | `scripts/sectors.py`, `config/sectors.json`, `config/sector_map.csv` |
| 6e. Net debt and cash conversion | Debt, cash, cash from operations and capital spending transcribed from each top-ten company's latest accounts (non-pound accounts converted); turns the price for the business into a price for the shares, sets each company's cash conversion in the buyer's case, and reduces the balance-sheet score where net debt is above 1x EBITDA | `config/balance_sheet.csv` |
| 6g. Infrastructure test (v4.1) | Four labels an infrastructure investor would use, per ranked company: revenue type (contracted, regulated, merchant, mixed), typical contract length, inflation linkage and tier (core, core-plus, value-add, hybrid), each with a basis and confidence. Shown on the profiles and in the workbook, not scored | `scripts/infra_test.py`, `config/infra_test.csv` |
| 6h. Data-centre check (v4.1) | Companies whose accounts link them to data centres (operator, power, cooling, fit-out, connectivity, or users of data-centre space), and whether each is ranked or why not | `scripts/dc_adjacent.py`, `config/dc_adjacent.csv` |
| Memo template | One-page screening memo, with an infrastructure-characteristics section and seven risk headings | `method/memo_template.md` |
| 7a. Landing page | Public home page built from the same data: proposition, funnel, process, method, top 10 with reasons, sector coverage, FAQ. The dashboard is now the platform at `platform.html` | `scripts/landing.py`, `scripts/landing_template.html`, `config/site.json` |
| 7b. Opportunity map | Interactive UK map on the home page: every ranked company at its registered-office postcode district (Companies House + ONS postcode data via postcodes.io; district only, never the full address), top 10 in pink, sector and region filters, details panel, clickable top-10 strip. Region outlines from Natural Earth (public domain) | `scripts/locations.py`, `scripts/landing_map.py`, `config/uk_regions.json`, `scripts/make_uk_regions.py` |
| 7. Website | Rebuilt from the latest run and published with GitHub Pages | `scripts/site.py` + `scripts/site_template.html` → `docs/` |

The weekly run is `.github/workflows/weekly.yml` (Mondays, 05:30 UTC). Each run commits its results to `data/` and opens an issue with the update.

## Outputs

- `data/outputs/ranking_latest.csv`: the current ranking, with points per criterion
- `data/outputs/rankings/`: a dated copy of every ranking
- `data/outputs/excluded_log.csv`: every company removed, with the reason
- `data/outputs/lenses_latest.csv`: deal type, demand driver and macro factor for every ranked and watchlist company
- `data/outputs/correlation_report.md`: the top-10 correlation test, weighting each company by the share of its sales tied to each macro factor (splits in `config/demand_driver_split.csv`; also added to each weekly issue)
- `data/updates/`: each week's "what changed and why", as Markdown and JSON

## Known limits

- 842 of the 1,209 companies file scanned PDF accounts. Text recognition (OCR, `scripts/ocr_fetch.py`, `ocr_parse.py`, workflow `ocr.yml`) read turnover for 607 of them; their figures are labelled "OCR, check". The OCR figures for the 16 highest-ranked of these were checked by eye against images of the filings (`data/ocr/verified.csv`, rendered with `ocr_pages.yml`): two depreciation misreads and one currency error were found and the reader fixed. Sector calls for companies found this way were confirmed against the principal activity stated in each filing or by web checks; calls still marked "draft" are unconfirmed.
- The price check is a first pass: ranges come from listed peers and deal averages. Net debt is read from each top-ten company's latest accounts (up to two years old); debt held by owners' holding companies is not visible.
- 12 profitable companies still await a check that they really trade in the sector (`data/outputs/sector_check.csv`): web checks on 24 Nov 2026 found no clear description of what they do. The other 29 of the 41 were settled that day (3 IN, 12 ADJACENT, 14 OUT, reasons in `config/relevance_draft.csv`).
- Accounts filed in another currency are listed in `config/company_currency.csv` and converted to pounds (rate in `config/valuation.json`) before anything is compared; Satcom Global is the only one so far.
- Repeat revenue is read from the accounts for the leading companies (`config/revenue_mix.csv`: sales split, income paid in advance, contracts and concentration as described in the filings) and estimated from business type for the rest; renewal rates are rarely disclosed; balance sheet resilience is a proxy, not true debt capacity; figures read from the accounts text are labelled and should be checked against the filing.
- Ownership comes from the register of people with significant control (from April 2016), corrected by web checks and the accounts where noted.

## Data and terms

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), from Companies House.

Illustrative analysis from public information only. Not investment advice, and not a view on any company's prospects.

© 2026 William Mikollovci. All rights reserved. The code is shared for viewing; please ask before reusing it.
