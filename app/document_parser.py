"""Shared document extraction used by HTTP and Celery workers."""
import re
from app import document_text

LABELS={'exporter':r'(?:exporter|eksportir|seller|penjual)','destination':r'(?:destination|tujuan|negara tujuan)','product':r'(?:product|produk|description)','net_weight_kg':r'(?:net weight|berat bersih|net weight kg)'}
def extract(text):
    out={}
    for key,label in LABELS.items():
        m=re.search(r'^\s*'+label+r'\s*(?:\(kg\))?\s*[:=]\s*([^\r\n]+)',text,re.I|re.M)
        out[key]=m.group(1).strip() if m else ''
    if out['net_weight_kg']:
        m=re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(?:kg)?\s*',out['net_weight_kg'],re.I)
        out['net_weight_kg']=m.group(1) if m else ''
    return out


def parse_document(data, filename, suffix):
    pages=document_text.read_pages(data,suffix)
    fields={key:'' for key in LABELS}
    evidence={}
    for page in pages:
        for key,value in extract(page.text).items():
            if value and not fields[key]:
                fields[key]=value
                evidence[key]={'page':page.number,'method':page.method,'value':value}
    return {'filename':filename,'fields':fields,'evidence':evidence,
            'note':'Ekstraksi otomatis belum memverifikasi keaslian; periksa nilai terhadap dokumen asli.'}
