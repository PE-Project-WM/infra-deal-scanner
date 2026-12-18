# Deal history for the new sectors (first pass, 16 Dec 2026)

UK deals from January 2023 to December 2026, one file per sector, each with a source page that states the deal
(web research, 16 Dec 2026). `CompanyNumber` is filled where the target (or its operating company) is in that
sector's company list (data/sectors/<sector>/universe.csv); blank means the target is registered under an industry
code the first pass does not cover, or as a holding company outside the list.

Only 10 of 65 deals match a company in the lists. Most targets are registered under other codes (contractors under
general construction or engineering codes, airports and car parks under property or holding-company codes), so the
industry-code net misses many of the companies buyers actually bought. A back-test needs more matches: widen the
codes or add the deal targets by name in the deep pass.

## Valuation benchmarks found (for the deep pass price ranges)
- Grid contractors: EV/EBITDA about 3.8x (Mitie / ESM Power, stated by business-sale.com) to about 8.7x (Renew /
  Excalon: up to £26m on an EBITDA floor of £3m, own arithmetic from the Yorkshire Post report).
- Heat networks: about £0.60m per MW of heat (enterprise value about £260m for Equans' 12 networks, 432MW of heat,
  per Bouygues' market filing of 18 Sep 2023; the £225m in the press is a headline figure; rough, the price also
  covers cooling and electricity). Smart meters: about £333 per installed meter (£900m for 2.7m, Iberdrola).
- Waste: listed European specialty-waste companies at 5.5–6.6x 2025E EV/EBITDA, median 6.1x (Raymond James,
  Fall 2025). Water deals worldwide averaged about 10.8x EBITDA in 2025 (Roland Berger, May 2026; small sample).
- Airports: Bristol and Birmingham stakes reported at about 16x EBITDA (Macquarie, June 2025, Infralogic).
- Rail and road contractors: no published multiple; Octavius EBITDA margin under 3% (FY24); Babcock rail sold for
  about 0.24x sales while loss-making (Dec 2026).
- PFI equity: valued by DCF; listed funds' weighted discount rates 7.6% (BBGI, Dec 2024), 8.4–8.5% (HICL, Mar 2025
  and Mar 2026), 9.1% (INPP, FY25); secondary sales at or above carrying value.

## Where the bought companies are registered (data/sectors/deal_codes.csv, 16 Dec 2026)
41 of the 65 targets were found on the register by name. 20 of those 41 are registered under a code the sector lists
already cover; most of the other 21 are holding companies (70100 head office activities, 64209 holding companies,
82990 business support), not companies under a missing operating code. So the fix is not more industry codes but
climbing from each listed operating company to its UK holding company (the register walk already finds the parent
numbers) and ranking the group where the holding company files group accounts. Social: the PFI list names project
companies, while deals are struck at fund or holding level, so matches need the project name, not the buyer.
