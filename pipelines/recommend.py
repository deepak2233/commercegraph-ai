"""Temporal basket recommender: co-occurrence vs popularity, real UCI purchases only."""
import argparse,json,zipfile
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import pandas as pd

def build(raw,out,report,cutoff="2011-09-01"):
    with zipfile.ZipFile(raw) as z:
        name=next(x for x in z.namelist() if x.lower().endswith(".xlsx"))
        with z.open(name) as f:sheets=pd.read_excel(f,sheet_name=None,engine="openpyxl")
    frames=[]
    for s in sheets.values():
        s.columns=[str(c).strip().lower().replace(" ","") for c in s.columns]
        s=s.rename(columns={"invoice":"invoiceno","price":"unitprice"})
        s=s[["invoiceno","stockcode","quantity","invoicedate","unitprice"]].copy()
        frames.append(s)
    x=pd.concat(frames,ignore_index=True).dropna()
    x["stockcode"]=x.stockcode.astype(str);x["invoice"]=x.invoiceno.astype(str)
    x["invoicedate"]=pd.to_datetime(x.invoicedate,errors="coerce")
    x=x[x.stockcode.str.match(r"^[0-9]{5}[A-Za-z0-9]*$")&~x.invoice.str.upper().str.startswith("C")&pd.to_numeric(x.quantity,errors="coerce").gt(0)&pd.to_numeric(x.unitprice,errors="coerce").gt(0)].dropna(subset=["invoicedate"])
    # Split entire invoices by their first timestamp, never individual lines.
    first=x.groupby("invoice").invoicedate.transform("min")
    tr=x[first<pd.Timestamp(cutoff)];te=x[first>=pd.Timestamp(cutoff)]
    def baskets(df):
        return [sorted(set(g)) for _,g in df.groupby("invoice").stockcode if 2<=g.nunique()<=100]
    train=baskets(tr);test=baskets(te)
    pop=Counter();edges=defaultdict(Counter)
    for row in train:
        pop.update(row)
        for a,b in combinations(row,2):edges[a][b]+=1;edges[b][a]+=1
    top=[p for p,n in pop.most_common(30)]
    # Cosine-normalized basket co-occurrence. Require at least two shared baskets.
    rec={p:[{"product_id":q,"score":round(n/(pop[p]*pop[q])**.5,6),"joint_baskets":n} for q,n in sorted(neighbors.items(),key=lambda kv:(-kv[1]/(pop[p]*pop[kv[0]])**.5,kv[0]))[:20] if n>=2] for p,neighbors in edges.items()}
    def preds(seed,kind):
        ranked=[z["product_id"] for z in rec.get(seed,[])] if kind=="graph" else []
        return list(dict.fromkeys(ranked+[p for p in top if p!=seed]))[:10]
    hits={"popularity":0.0,"graph":0.0};count=0
    # deterministic, one seed per basket; tests only on items present in train
    for b in test:
        seed=next((p for p in b if p in pop),None)
        if seed is None:continue
        relevant={p for p in b if p!=seed and p in pop}
        if not relevant:continue
        for name in hits:hits[name]+=len(set(preds(seed,name))&relevant)/len(relevant)
        count+=1
    result={"dataset":"UCI Online Retail II","cutoff":cutoff,"train_baskets":len(train),"test_baskets":len(test),"evaluated_test_baskets":count,"popularity_recall_at_10":hits["popularity"]/count if count else None,"cooccurrence_recall_at_10":hits["graph"]/count if count else None,"scope":"Basket item completion with temporal holdout. Known-item subset, deterministic seed; not personalized recommendation or causal lift."}
    Path(out).parent.mkdir(parents=True,exist_ok=True);Path(out).write_text(json.dumps({"manifest":result,"neighbors":rec,"popularity":top}))
    Path(report).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",default="data/raw/online_retail_ii.zip");p.add_argument("--out",default="data/artifacts/recommendations.json");p.add_argument("--report",default="data/artifacts/recommend_report.json");p.add_argument("--cutoff",default="2011-09-01");a=p.parse_args();build(a.raw,a.out,a.report,a.cutoff)
