"""Create auditable line-item/value candidates from reviewed primary-statement pages.

This is a review aid, not an accounting approval engine. It never promotes a
candidate to identity_checked/hand_verified and never guesses which comparative
column is the current financial year.
"""
from __future__ import annotations
import argparse, csv, re
from pathlib import Path
import yaml

NUMBER = re.compile(r"(?<![A-Za-z])\(?-?\d[\d,]*(?:\.\d+)?\)?(?![A-Za-z])|(?<!\w)[—–-](?!\w)")

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip().lower()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--queue', default='reports/primary_statement_review_queue.csv')
    p.add_argument('--line-map', default='configs/line_item_map.yaml')
    p.add_argument('--output', default='reports/financial_fact_candidate_review.csv')
    args = p.parse_args()
    queue = Path(args.queue)
    line_map = yaml.safe_load(Path(args.line_map).read_text(encoding='utf-8'))
    with queue.open('r', encoding='utf-8-sig', newline='') as f:
        pages = list(csv.DictReader(f))
    out=[]
    for page in pages:
        lines=[re.sub(r'\s+', ' ', x).strip() for x in (page.get('source_text') or '').splitlines() if x.strip()]
        aliases=line_map.get(page.get('statement_type'), {})
        for canonical, variants in aliases.items():
            for i,line in enumerate(lines):
                ln=norm(line).strip(' :.;')
                matched=next((a for a in variants if ln == norm(a).strip(' :.;')), None)
                if not matched:
                    continue
                # Preserve the matched row and nearby text; table columns can wrap.
                context=lines[i:min(i+5, len(lines))]
                raw_numbers=[]
                for c in context:
                    raw_numbers.extend(NUMBER.findall(c))
                out.append({
                    'company':page.get('company',''), 'ticker':page.get('ticker',''),
                    'financial_year':page.get('financial_year',''),
                    'statement_type':page.get('statement_type',''),
                    'line_item':canonical, 'matched_label':line,
                    'candidate_tokens':' | '.join(raw_numbers),
                    'context_lines':' || '.join(context),
                    'source_file':page.get('source_file',''),
                    'document_id':page.get('document_id',''),
                    'pdf_page':page.get('pdf_page',''),
                    'printed_page':page.get('printed_page',''),
                    'unit_evidence':page.get('unit_evidence',''),
                    'reporting_basis':page.get('reporting_basis',''),
                    'accounting_framework':page.get('accounting_framework',''),
                    'fact_role':'primary',
                    'current_year_value_as_printed':'',
                    'unit_as_printed':'',
                    'review_status':'candidate_only_manual_column_and_value_review_required',
                })
    output=Path(args.output); output.parent.mkdir(parents=True,exist_ok=True)
    fields=list(out[0]) if out else ['company','financial_year','statement_type','line_item','review_status']
    with output.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(out)
    print(f'Financial fact line-item candidates: {len(out)}')
    print(f'Output: {output.resolve()}')
    print('Values and comparative-year columns remain unapproved; review source pages before populating current_year_value_as_printed.')
if __name__=='__main__': main()
