from __future__ import annotations
import re, math, unicodedata, hashlib, json
from dataclasses import asdict
from .ontology import evaluate,graph,POLICY_VERSION
from .retrieval import normalize
MODEL_VERSION="hybrid-tfidf/1.0"

def clarify_query(req):
    """Conservative parsing. Complex or unsupported hard constraints require clarification."""
    q=unicodedata.normalize("NFKC",req.query)
    p=re.search(r"(?:under|below|up to|max(?:imum)?|less than)\s*(£|\$|€|₹|GBP|USD|EUR|INR)?\s*(\d+(?:\.\d{1,2})?)",q,re.I)
    if p:
        currency={"£":"GBP","$":"USD","€":"EUR","₹":"INR"}.get(p[1],p[1].upper() if p[1] else req.currency)
        amount=float(p[2])
        if req.max_price is not None and (abs(req.max_price-amount)>1e-9 or req.currency!=currency):
            return req,q,["Conflicting structured and text budget. Please clarify."]
        req=req.model_copy(update={"max_price":amount,"currency":currency})
        q=q[:p.start()]+" "+q[p.end():]
    if not p and re.search(r"\b(?:under|below|up to|maximum|less than|budget)\b|[£$€₹]",q,re.I):
        return req,q,["Budget expression is ambiguous; enter a structured maximum price and currency."]
    patterns=[r"\b(?:before|deliver(?:y|ed)?|arriv(?:e|al)|by tomorrow)\b",r"\b(?:in stock|available today)\b",r"\b(?:not|except|without|exclude)\b",r"\b(?:compatible|fits|size)\b",r"\b(?:and|or)\b"]
    warnings=[]
    if re.search(patterns[0],q,re.I): warnings.append("Delivery requirement requires a structured deadline and verified live fulfillment data.")
    if re.search(patterns[1],q,re.I): req=req.model_copy(update={"require_in_stock":True});q=re.sub(patterns[1]," ",q,flags=re.I)
    if any(re.search(pat,q,re.I) for pat in patterns[2:]): warnings.append("Complex compatibility, negation or multi-item constraint requires clarification.")
    if re.search(r"[^\W\d_]",q) and not re.search(r"[A-Za-z]",q):
        warnings.append("This historical English catalog has limited multilingual support; provide an English product description.")
    return req,q.strip(),warnings

def make_decision(index,request):
    req,q,questions=clarify_query(request)
    if questions or not q:
        return {"status":"clarify","questions":questions or ["Which product are you looking for?"],"results":[],"blocked":[],"policy_version":POLICY_VERSION,"model_version":MODEL_VERSION,"constraints":req.model_dump(mode="json")}
    candidates=index.search(q, max(100,req.limit*5)); accepted=[]; blocked=[]
    for p,relevance,lex,char in candidates:
        facts=evaluate(p,req);item={"product":p,"relevance":round(relevance,5),"lexical":round(lex,5),"character":round(char,5),"constraints":[asdict(x) for x in facts],"evidence":graph(p)}
        if any(v.status!="pass" for v in facts):
            blocked.append(item);continue
        # Observed historical cancellation fraction is a weak proxy, not return risk or causal margin.
        proxy=p.get("cancellation_proxy")
        penalty=0.0 if proxy is None else min(.10,max(0,proxy)*.10)
        item["rank_score"]=round(relevance*(1-penalty) if req.ranking=="outcome" else relevance,6)
        item["ranking_reason"]="Relevance first; bounded historical cancellation-proxy adjustment (no causal claim)." if req.ranking=="outcome" else "Hybrid lexical and subword retrieval."
        accepted.append(item)
    accepted.sort(key=lambda x:(-x["rank_score"],-x["relevance"],x["product"]["id"]))
    return {"status":"ok" if accepted else "blocked" if blocked else "no_results","questions":[],"results":accepted[:req.limit],"blocked":blocked[:min(req.limit,10)],"candidate_count":len(candidates),"policy_version":POLICY_VERSION,"model_version":MODEL_VERSION,"constraints":req.model_dump(mode="json")}
