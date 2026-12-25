"""Build dated monthly observations from public positive UCI transaction lines.

Periods describe the aggregation window, never uninterrupted offer validity.
Source timestamps are timezone-naive; use calendar months without inventing offsets.
"""
import argparse, gzip, json, hashlib
from pathlib import Path
from .retail import load_transactions, sha

def run(raw, catalog, out):
    d,n=load_transactions(Path(raw))
    with gzip.open(catalog,"rt") as f: ids={p["id"] for p in json.load(f)["products"]}
    d=d[~d.cancelled & d.stockcode.isin(ids)].copy()
    d["month"]=d.invoicedate.dt.to_period("M")
    groups=d.groupby(["stockcode","month"],sort=True).unitprice.agg(["median","count","min","max"])
    records=[]
    for (sku,month),r in groups.iterrows():
        records.append([sku,str(month),round(float(r["median"]),4),int(r["count"]),round(float(r["min"]),4),round(float(r["max"]),4)])
    payload={"manifest":{"dataset":"UCI Online Retail II","license":"CC BY 4.0","doi":"10.24432/C5CG6D","raw_sha256":sha(Path(raw)),"source_rows":n,"positive_lines":len(d),"observation_count":len(records),"columns":["sku","calendar_month","median_gbp","positive_lines","min_gbp","max_gbp"],"semantics":"Observed positive transaction prices aggregated by source-local calendar month; no continuous price or stock validity inferred."},"observations":records}
    target=Path(out);target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(payload,separators=(",",":"),allow_nan=False).encode(),mtime=0));tmp.replace(target)
    print(json.dumps(payload["manifest"],indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",default="data/raw/online_retail_ii.zip");p.add_argument("--catalog",default="data/demo/catalog.json.gz");p.add_argument("--out",default="data/demo/monthly.json.gz");a=p.parse_args();run(a.raw,a.catalog,a.out)
