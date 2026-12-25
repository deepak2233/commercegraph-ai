"""UCI Online Retail II: actual transactions, never live merchandise inventory."""
import argparse,hashlib,json,zipfile
from pathlib import Path
import urllib.request
import pandas as pd
SOURCE="https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def load_transactions(raw):
    with zipfile.ZipFile(raw) as z:
        name=next(x for x in z.namelist() if x.lower().endswith(".xlsx"))
        if z.getinfo(name).file_size>500_000_000:raise ValueError("Unexpected xlsx size")
        with z.open(name) as f:
            sheets=pd.read_excel(f,sheet_name=None,engine="openpyxl")
    frames=[]
    for sheet in sheets.values():
        sheet.columns=[str(c).strip().lower().replace(" ","") for c in sheet.columns]
        sheet=sheet.rename(columns={"invoice":"invoiceno","price":"unitprice"})
        required=["invoiceno","stockcode","description","quantity","invoicedate","unitprice"]
        if not set(required)<=set(sheet):raise ValueError("Unexpected dataset schema")
        frames.append(sheet[required])
    d=pd.concat(frames,ignore_index=True);n=len(d)
    d["unitprice"]=pd.to_numeric(d.unitprice,errors="coerce");d["quantity"]=pd.to_numeric(d.quantity,errors="coerce")
    d["invoicedate"]=pd.to_datetime(d.invoicedate,errors="coerce")
    d=d.dropna(subset=["stockcode","description","invoiceno","quantity","unitprice","invoicedate"])
    d=d[d.unitprice.gt(0)&d.quantity.ne(0)&d.description.astype(str).str.strip().ne("")]
    d["stockcode"]=d.stockcode.astype(str); d["cancelled"]=d.invoiceno.astype(str).str.upper().str.startswith("C")|d.quantity.lt(0)
    d=d[d.stockcode.str.match(r"^[0-9]{5}[A-Za-z0-9]*$")]
    return d,n

def run(raw,out,download=True):
    raw=Path(raw);out=Path(out);raw.parent.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    if not raw.exists():
        if not download:raise FileNotFoundError(raw)
        tmp=raw.with_suffix(".partial")
        try:urllib.request.urlretrieve(SOURCE,tmp);tmp.replace(raw)
        finally:tmp.unlink(missing_ok=True)
    d,n=load_transactions(raw)
    groups=d.groupby("stockcode",sort=True)
    products=[]
    for id,g in groups:
        pos=g[~g.cancelled].sort_values("invoicedate")
        if len(pos)<3:continue
        row=pos.iloc[-1];title=str(row.description).strip()[:240]
        cancel=int(g.cancelled.sum());total=len(g)
        products.append({"id":id,"title":title,"reference_price":round(float(pos.unitprice.median()),2),"currency":"GBP","purchase_lines":int(len(pos)),"cancellation_lines":cancel,"cancellation_proxy":round((cancel+1)/(total+20),6),"last_seen":row.invoicedate.isoformat(),"source":"uci-online-retail-ii","reference_only":True})
    manifest={"dataset":"UCI Online Retail II","doi":"10.24432/C5CG6D","license":"CC BY 4.0","source_url":SOURCE,"sha256":sha(raw),"source_rows":n,"eligible_rows":len(d),"catalog_products":len(products),"source_period":"2009-2011","price_semantics":"Historical median positive transaction unit price, GBP; not current retail offer.","outcome_semantics":"Smoothed cancelled/negative transaction-line fraction; not verified returns, fit or causal effect.","contains_customer_ids":False}
    tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps({"manifest":manifest,"products":products},ensure_ascii=False,allow_nan=False));tmp.replace(out)
    print(json.dumps(manifest,indent=2));return manifest
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",default="data/raw/online_retail_ii.zip");p.add_argument("--out",default="data/artifacts/catalog.json");p.add_argument("--offline",action="store_true");a=p.parse_args();run(a.raw,a.out,not a.offline)
