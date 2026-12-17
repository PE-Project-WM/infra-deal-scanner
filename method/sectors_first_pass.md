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

A weekly job (Mondays, after the digital update) reads any new accounts filed by companies in the lists, checks the
ranked companies for exit signals (a new owner on the register, a new charge for bank or fund debt), rescores and writes
a short note. Signals are reasons to look, not proof. Names of individuals are never published; a lender is named only
when it is a firm.

## Limits

- Provisional scores: automatic figures and sector calls; one wrong figure can move a company far.
- The code net misses companies registered under other codes, and companies younger than three years or filing small
  accounts.
- Scanned accounts that OCR cannot read stay unscored.
- Information only, never investment advice.
