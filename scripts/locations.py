"""Where each ranked company is registered, for the map on the home page.

Source: the registered office postcode on Companies House (company profile API), resolved with
postcodes.io (open data from the ONS Postcode Directory). We keep only the postcode DISTRICT
(the outward code, e.g. "RG12") and its centre point, never the full postcode or street, so a
marker shows the area a company is registered in, not an address. Region is the ONS region
(ITL1): the nine English regions plus Scotland, Wales and Northern Ireland.

A registered office is a legal address. It is often, but not always, where the business operates.

Output: data/outputs/locations.csv (cached; only companies not yet located are looked up).
"""
import os, time, csv, datetime
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/data/outputs/locations.csv'
API = 'https://api.company-information.service.gov.uk'
PIO = 'https://api.postcodes.io'
KEY = os.environ.get('CH_API_KEY', '')
COLS = ['CompanyNumber', 'district', 'region', 'country', 'lat', 'lon', 'status', 'checked_on']

S = requests.Session()
S.auth = (KEY, '')


def get(url, session=S, **kw):
    for attempt in range(5):
        try:
            r = session.get(url, timeout=30, **kw)
        except requests.RequestException:
            time.sleep(5); continue
        if r.status_code == 429:
            time.sleep(60); continue
        return r
    return None


def region_of(res):
    """ONS region for England, the nation elsewhere."""
    country = res.get('country')
    if country == 'England':
        return res.get('region') or ''
    return country or ''


def locate(num):
    row = {'CompanyNumber': num, 'checked_on': datetime.date.today().isoformat()}
    r = get(f'{API}/company/{num}')
    if r is None or r.status_code != 200:
        return {**row, 'status': f'profile not read ({getattr(r, "status_code", "no reply")})'}
    pc = (r.json().get('registered_office_address') or {}).get('postal_code', '')
    pc = ' '.join(pc.upper().split())
    if not pc:
        return {**row, 'status': 'no postcode on the register'}
    p = get(f'{PIO}/postcodes/{requests.utils.quote(pc)}', session=requests)
    district = pc.split(' ')[0] if ' ' in pc else pc[:-3].strip()
    region = country = ''
    if p is not None and p.status_code == 200:
        res = p.json()['result']
        district, region, country = res['outcode'], region_of(res), res.get('country', '')
    o = get(f'{PIO}/outcodes/{requests.utils.quote(district)}', session=requests)
    if o is None or o.status_code != 200:
        return {**row, 'district': district, 'status': 'postcode district not found'}
    oc = o.json()['result']
    if not country:   # postcode itself not found (e.g. retired): fall back to the district's country only
        country = (oc.get('country') or [''])[0]
        region = '' if country == 'England' else country
    if oc.get('latitude') is None:
        return {**row, 'district': district, 'region': region, 'country': country, 'status': 'district has no centre point'}
    return {**row, 'district': district, 'region': region, 'country': country,
            'lat': round(oc['latitude'], 4), 'lon': round(oc['longitude'], 4),
            'status': 'located' if region else 'located, region not confirmed'}


def main():
    rank = pd.read_csv(f'{ROOT}/data/outputs/ranking_latest.csv', dtype={'CompanyNumber': str})
    have = pd.read_csv(OUT, dtype={'CompanyNumber': str}) if os.path.exists(OUT) else pd.DataFrame(columns=COLS)
    done = set(have.loc[have['status'].astype(str).str.startswith('located'), 'CompanyNumber'])
    todo = [n for n in rank['CompanyNumber'] if n not in done]
    if todo and not KEY:
        print('CH_API_KEY not set: locations not refreshed'); return
    rows = []
    for n in todo:
        rows.append(locate(n)); time.sleep(0.6)
    keep = have[~have['CompanyNumber'].isin(todo)]
    out = pd.concat([keep, pd.DataFrame(rows, columns=COLS)], ignore_index=True)
    out = out[out['CompanyNumber'].isin(set(rank['CompanyNumber']))].sort_values('CompanyNumber')
    out[COLS].to_csv(OUT, index=False, quoting=csv.QUOTE_MINIMAL)
    ok = out['status'].astype(str).str.startswith('located').sum()
    print(f'Locations: {ok} of {len(rank)} ranked companies placed by registered-office postcode district; looked up {len(todo)} this run')
    for _, r in out[~out['status'].astype(str).str.startswith('located')].iterrows():
        print(f'  not placed: {r["CompanyNumber"]} ({r["status"]})')


if __name__ == '__main__':
    main()
