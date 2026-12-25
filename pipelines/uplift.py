"""Research-only Criteo T-learner holdout; no integration with retail customer data."""
import argparse,json
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import HistGradientBoostingClassifier
def main(path,out,max_rows):
    d=pd.read_csv(path,nrows=max_rows);cols=[c for c in d if c.startswith("f") and c[1:].isdigit()]
    if not cols or not {"treatment","conversion"}<=set(d):raise ValueError("Unexpected Criteo schema")
    d=d.dropna(subset=cols+["treatment","conversion"])
    tr,te=train_test_split(d,test_size=.25,random_state=42,stratify=d.treatment)
    models=[]
    for a in [0,1]:
        g=tr[tr.treatment==a]
        if g.conversion.nunique()<2:raise ValueError("Each arm must contain both outcomes")
        m=HistGradientBoostingClassifier(max_iter=60,random_state=42).fit(g[cols],g.conversion);models.append(m)
    te=te.copy();te["uplift"]=models[1].predict_proba(te[cols])[:,1]-models[0].predict_proba(te[cols])[:,1]
    top=te.nlargest(max(1,len(te)//5),"uplift")
    def diff(x):
        means=x.groupby("treatment").conversion.mean()
        return float(means.loc[1]-means.loc[0]) if len(means)==2 else None
    report={"license":"CC BY-NC-SA 4.0; research only","rows":len(d),"test_rows":len(te),"holdout_difference":diff(te),"top_quintile_difference":diff(top),"warning":"Subsampled randomized advertising benchmark; not merchant ROI, commerce margin or original population treatment effect."}
    Path(out).parent.mkdir(parents=True,exist_ok=True);Path(out).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--csv",required=True);p.add_argument("--out",default="data/artifacts/uplift_report.json");p.add_argument("--max-rows",type=int,default=300000);a=p.parse_args();main(a.csv,a.out,a.max_rows)
