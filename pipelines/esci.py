"""Separate, supervised ESCI benchmark; train/test official splits, no transaction joins."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import ndcg_score
from commercegraph.retrieval import query_features
def main(data,out,locale,max_queries):
    root=Path(data)
    examples=pd.read_parquet(root/"shopping_queries_dataset_examples.parquet")
    products=pd.read_parquet(root/"shopping_queries_dataset_products.parquet",columns=["product_id","product_locale","product_title"])
    e=examples[(examples.product_locale==locale)&examples.small_version.eq(1)]
    # Keep complete query groups, rather than sampling individual pairs.
    train=e[e.split=="train"];test=e[e.split=="test"]
    def cap(x):
        return x[x.query_id.isin(x.query_id.drop_duplicates().sort_values().iloc[:max_queries])]
    train=cap(train);test=cap(test)
    if set(train.query_id)&set(test.query_id):raise ValueError("Query IDs overlap across splits")
    def pairs(x):
        x=x.merge(products[["product_id","product_locale","product_title"]],on=["product_id","product_locale"],how="inner",validate="many_to_one")
        x=x.dropna(subset=["query","product_title"]);x["gain"]=x.esci_label.map({"E":3,"S":2,"C":1,"I":0})
        x=x.dropna(subset=["gain"])
        f=np.array([query_features(q,t) for q,t in zip(x["query"],x["product_title"])])
        return x,f
    t,X=pairs(train);v,V=pairs(test)
    if not len(t) or not len(v):raise ValueError("Empty official train or test split")
    model=Ridge(alpha=1.0).fit(X,t.gain);v=v.copy();v["baseline"]=V[:,0];v["model"]=model.predict(V)
    def score(col):
        vals=[ndcg_score([g.gain.to_numpy()],[g[col].to_numpy()],k=10) for _,g in v.groupby("query_id") if len(g)>1 and g.gain.max()>0]
        return float(np.mean(vals)) if vals else None
    report={"dataset":"Amazon ESCI","locale":locale,"train_pairs":len(t),"test_pairs":len(v),"train_queries":t.query_id.nunique(),"test_queries":v.query_id.nunique(),"baseline_ndcg_at_10":score("baseline"),"ridge_ndcg_at_10":score("model"),"weights":model.coef_.tolist(),"intercept":float(model.intercept_),"scope":"Judged-pair reranking only; not full catalog retrieval, sales, or causal effect."}
    Path(out).parent.mkdir(parents=True,exist_ok=True);Path(out).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--out",default="data/artifacts/esci_report.json");p.add_argument("--locale",default="us");p.add_argument("--max-queries",type=int,default=5000);a=p.parse_args();main(a.data,a.out,a.locale,a.max_queries)
