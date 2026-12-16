"""Fetch the latest accounts of named companies for a check by hand (accuracy check, Dec 2026).

NUMBERS=<comma-separated company numbers>. Digital (iXBRL) accounts: the tagged figures are parsed and the text kept;
scans: the PDF's text layer, else OCR. Writes data/verify/filings/<number>_<filed>.txt and data/verify/filings/parsed.csv.
"""
import os, sys, tempfile
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import accounts as A
import ocr_fetch as O
from bs4 import BeautifulSoup

OUT = f'{A.ROOT}/data/verify/filings'
os.makedirs(OUT, exist_ok=True)
rows = []
for num in [n.strip() for n in os.environ.get('NUMBERS', '').split(',') if n.strip()]:
    item, err = A.latest_accounts(num)
    if not item:
        rows.append({'CompanyNumber': num, 'error': err})
        continue
    filed = item.get('date')
    doc_id = item['links']['document_metadata'].rstrip('/').split('/')[-1]
    m = A.get(A.DOC_API + doc_id)
    res = m.json().get('resources', {}) if m is not None and m.status_code == 200 else {}
    row = {'CompanyNumber': num, 'filed': filed, 'made_up_to': item.get('description_values', {}).get('made_up_date')}
    if 'application/xhtml+xml' in res:
        c = A.get(A.DOC_API + doc_id + '/content', headers={'Accept': 'application/xhtml+xml'})
        raw = c.content
        row.update(A.parse_ixbrl(raw))
        row['currency'] = A.currency_of(raw)
        text = BeautifulSoup(raw, 'lxml').get_text('\n')
        row['format'] = 'ixbrl'
    else:
        c = A.get(A.DOC_API + doc_id + '/content', headers={'Accept': 'application/pdf'})
        with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
            f.write(c.content)
            f.flush()
            n = O.pages_in(f.name)
            layer = O.text_layer(f.name, n)
            pages = layer if sum(len(x.strip()) for x in layer) > 300 * max(1, min(n, 5)) else O.ocr_pages(f.name, 60)
        text = ''.join(f'=== page {i + 1} ===\n{x}\n' for i, x in enumerate(pages) if x.strip())
        row['format'] = 'pdf'
    open(f'{OUT}/{num}_{filed}.txt', 'w').write(text)
    rows.append(row)
    print(num, filed, row['format'], row.get('turnover'), flush=True)
pd.DataFrame(rows).to_csv(f'{OUT}/parsed.csv', index=False)
