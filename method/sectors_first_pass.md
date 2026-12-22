# New sectors: the first pass (December 2026)

Northing started with UK digital infrastructure. Four more sub-sectors now have a first pass: grid and heat, water and
waste, transport, and social infrastructure. A first pass answers one question per sector: how many realistic,
in-band targets are there? The deep work done for digital (figures checked by hand, sector calls one by one, deal
history, valuations) follows only for the sectors that hold real targets.

Every score in a first pass is **provisional**: figures are read automatically and not checked by hand, sector calls are
automatic, and ownership comes from the Companies House register.

Scope confirmed by William on 16 December 2026: batteries only with contracted income, smart-grid software out,
warehousing, cold storage and road builders kept as adjacent in transport, housing associations removed from the PFI list.

## Same method as digital

- Scoring: method v4, unchanged. Six criteria and weights: revenue visibility 20, growth 15, strategy fit 15, size 15,
  margin quality 20, balance sheet 15. What counts as a good size, margin or debt level depends on the business type
  (network owner, recurring services, contractor, project company).
- Size band: £10–250m of sales. Ranked: profitable (EBITDA above zero), in the sector, and not counted twice (a parent
  in the list files the group accounts). Subsidiaries of larger UK or foreign groups stay ranked, labelled "buyable only
  as a carve-out" with the parent named (same rule as digital, December 2026).
- Confidence and accessibility (ownership) are shown beside the score and never added to it.
- One change for social infrastructure: PFI project companies are normally 85–90% debt-funded, so the debt level a
  project company can carry before it is marked down is raised from 5x to 10x EBITDA in that sector.

## What each sector covers

| Sector | In | Left out |
| --- | --- | --- |
| Grid and heat | Heat networks; electricity distribution and transmission (including offshore transmission owners); gas distribution (adjacent); battery storage; EV charging and metering; contractors that build electricity networks | Solar and wind generation; smart-grid software; battery storage whose income is not contracted (trading-led batteries need a check by hand) |
| Water and waste | Water supply and sewerage networks; waste collection, treatment and disposal; recycling and remediation (adjacent); contractors that build water networks | The large regulated water companies (above the size band) |
| Transport | Ports, airports, rail and bus stations, rail freight terminals, car parks and toll roads, pipelines; cargo handling, storage and rail freight (adjacent); rail, bridge and tunnel contractors; road builders (adjacent) | Airlines, shipping lines, train and bus operators, haulage |
| Social infrastructure | Project companies on the government list of current PFI and PF2 projects (HM Treasury, March 2025) | Housing associations and other registered societies that are partners in a project |

## How companies are found

1. **Industry codes.** The Companies House free company data product (every live company) is filtered to active
   private or public limited companies, at least three years old, filing full, group or medium accounts, under the
   sector's industry codes. Each code has a default sector call in `config/thesis/<sector>.json`.
2. **Broad codes are gated.** Codes that mix infrastructure with other work (electrical installation, electricity
   trading and generation, air-conditioning supply, port and airport services, warehousing, car parks and other land
   transport services, pipe-laying) count a company only if its principal activity, read from its accounts, or its name
   uses the sector's words (for example "substation", "grid connection", "heat network", "airport", "harbour").
   Otherwise the company is out of the sector.
3. **Social infrastructure** comes from the government list of PFI and PF2 projects, matched to Companies House by the
   project company's number or exact name.

## How the accounts are read

- The latest accounts of every company: tagged digital accounts first, else figures read from the text.
- Scanned (PDF) accounts are read by OCR, page by page, with the same reader and checks as digital. Scans under the
  electricity generation code are skipped (almost all solar and wind farms).
- Three filings per ranked company (three to four years of figures, the middle years read twice as a check), with the
  same scripts as digital. Growth, margin stability, interest cover and confidence use them.
- A longer read (more filings) for the top 20 per sector is kept apart and shown, not scored, so every company is
  scored on the same number of years.

## Water and waste: ranked (December 2026)

Water and waste has had the deep pass and is no longer provisional:

- Sector calls made by hand for every ranked company, with the reason recorded.
- Figures and owners of the top 50 checked by hand against the filed accounts (controlling-party notes for owners).
- The whole list checked against the live Companies House register: status, insolvency history, overdue filings, newer
  accounts than the ones ranked, accounts not covering 12 months, who controls the company against our owner label,
  and new charges. Accounts covering more or less than 12 months are scaled to a 12-month year, and noted.
- Price ranges by business type from sector deals and listed peers; valuations (DCF and a buyout model) for the best
  three realistic targets.
- Refreshed every week.

**Correction, 22 December 2026.** A fault treated accounts with no currency recorded as foreign, which marked their
figures as doubtful and scored them zero for size and margin. It hit about half of the water and waste companies. Fixing
it moved 36 companies into the top 50; their figures, owners and business types were then checked against their filings
like the rest. A flag on figures already checked by hand (such as a 50% margin that is real) no longer lowers confidence.

**One limit stays.** Digital's weights were back-tested against 15 real deals. For water and waste only 3 of 17 logged
deals could be matched to companies in the list (most buyers bought companies registered under codes outside the list,
or too small to file full accounts). Three is too few to show that the scoring picks what buyers actually buy, so the
water and waste weights are digital's, unchanged and untested for this sector. The test will be rerun as deals are logged.

## Grid and heat: ranked (December 2026)

Grid and heat has had the same deep pass as water and waste: sector calls by hand for every ranked company, figures
and owners of the ranked companies checked against the filed accounts, the live register check, 12-month scaling, price
ranges from sector deals, and valuations of the three best realistic targets (all contractors). The deep pass removed
Uniper UK Gas (sales £4.5m, misread as £44.8m) and moved Field Systems Designs to water and waste (98% of its work is
for the water industry).

The same limit applies as for water and waste: only 3 of 18 logged grid and heat deals match a ranked company
(Excalon, HVSS and the Avove group), so its weights are digital's, untested for this sector.

## Transport: ranked (December 2026)

Transport has had the deep pass: a sector call by hand for each of the 283 ranked companies (hauliers, freight
forwarders, bus operators, builders, quarries, manufacturers and fund managers called out; road builders and warehousing
kept as adjacent, as agreed), figures and owners of the leaders checked against their filings, the live register check,
and price ranges from transport deals and listed peers (network owners 10-13-16x, recurring services 6-7.5-9x,
contractors 4.5-5.5-7x; road concessions are project companies, valued by DCF). Several airports and their car parks
are owned by councils or a government (Manchester Airports Group, Newcastle, Cardiff), so they carry the
"Council-owned" or "Public-sector owned" label and cannot be bought in an ordinary sale.

Checking the filings changed several leaders' figures, now corrected by hand: a road concession whose operating loss the
scan had read as a profit; an airport whose EBITDA came from a government rescue grant (ranked before the grant); a port
whose operating profit included a property revaluation and a land-sale gain (both taken out); an airport ranked on
operating profit alone (depreciation added back); and two companies whose prior period was 9 months (growth now on a
12-month basis). Two companies whose results sit inside another group (an airport's car-park company and a group
service company) are listed as duplicates (`config/sectors/<sector>_duplicates.csv`), and two businesses that are
winding down (a road concession that ends in 2026 and a ground handler sold to Swissport) are called out. The valuation
workbook covers the three best realistic targets: Cullen Group (Solent Stevedores), Bridgeway Consulting and Victoria
Wharves.

## Social infrastructure: ranked (December 2026)

Social infrastructure is the PFI and PF2 project companies on the HM Treasury list. The deep pass named the owner of
each from the register and the filings: most are held by infrastructure funds (HICL and InfraRed, International Public
Partnerships, Innisfree, Semperian, Equitix, Dalmore, DIF, BIIF, abrdn) and carry the "Fund-owned project company"
label; others belong to construction or services groups (Veolia, SUEZ, Bouygues, BAE Systems). Figures of the leaders
were checked against their filings. Two companies were called out: a fund manager the group rule had climbed to, and a
diversified group with one PFI care home.

Project companies are not priced on a multiple of EBITDA. Their equity is valued by discounting the remaining
distributions to the end of each contract; listed PFI funds used discount rates of 7.6-9.1% in 2024-26. That needs each
project's financial model, which the filed accounts do not give, so no per-company valuation is shown. One company,
Healthcare Support (Newcastle), reports events of default under its loans.

The checks also found: a plc whose latest filing was a half-year interim report (interim accounts are no longer read as
a year's results, and are held out of the ranking until the annual accounts are read); a prior-year turnover the scan
misread; and owners that had changed since the register entry used (for example KKR, through John Laing, and InfraRed,
owned by Sun Life). Each leader has an infrastructure label (contract, inflation linkage, remaining term) and the flags an
investor should know, such as concessions ending within about three years, qualified audits and lender waivers.

## Deal history and price benchmarks

`config/deals/<sector>.csv` lists 65 sourced UK deals from 2023 to 2026. Most bought companies are registered under
industry codes the sector lists do not cover, so testing the weights against them needs the codes widened or the
targets added by name; that is part of the deep pass. Benchmarks found (indicative only):

| Sector | Benchmark | Source |
| --- | --- | --- |
| Grid contractors | about 3.8x to 8.7x EBITDA | Mitie / ESM Power (business-sale.com); Renew / Excalon (Yorkshire Post, own arithmetic) |
| Heat networks | about £0.5m per MW of heat | Equans portfolio, £225m for 432MW (IPE Real Assets; rough) |
| Smart meters | about £333 per installed meter | Iberdrola sale of 2.7m meters for £900m |
| Waste | 5.5x to 6.6x EBITDA (listed European specialty waste, median 6.1x) | Raymond James, Fall 2025 |
| Water | about 10.8x EBITDA (deals worldwide, small sample) | Roland Berger, May 2026 |
| Regional airports | about 16x EBITDA | Macquarie / Bristol and Birmingham stakes (Infralogic) |
| PFI equity | discount rates 7.6% to 9.1% | BBGI, HICL and INPP reports, 2024 to 2026 |

Until each sector's deep pass, the price check uses digital's ranges by business type.

## Kept up to date

A weekly job (Sunday evenings, before the Monday digital update) reads any new accounts filed by companies in the lists, checks the
ranked companies for exit signals (a new owner on the register, a new charge for bank or fund debt), rescores and writes
a short note. Signals are reasons to look, not proof. Names of individuals are never published; a lender is named only
when it is a firm.

## Limits

- Below the leaders (about the top 50 in each sector), figures are read automatically and not checked by hand; one
  wrong figure can move a company far.
- Water and waste, and grid and heat, weights are untested against their own deals (3 matched in each); see above.
- The code net misses companies registered under other codes, and companies younger than three years or filing small
  accounts.
- Scanned accounts that OCR cannot read stay unscored. A scan can drop the brackets that mark a loss; the leaders were
  checked for this, the rest were not.
- A figure checked by hand counts as checked for the whole row, so a check should cover every figure that was flagged.
- Information only, never investment advice.
