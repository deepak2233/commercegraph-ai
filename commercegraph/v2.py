"""Graph-grounded discovery and executable typed policy program."""
from __future__ import annotations
from datetime import datetime
from typing import Literal, Annotated
import re
from collections import defaultdict
from pydantic import Field,field_validator,model_validator,StringConstraints
from .contracts import StrictModel
from .retrieval import normalize
from .temporal_graph import product_node,now
from .proof import evaluate,eligible,POLICY
Term=Annotated[str,StringConstraints(min_length=1,max_length=64)]
Sku=Annotated[str,StringConstraints(min_length=1,max_length=128)]

class GraphSearch(StrictModel):
    query: str=Field(default="",max_length=400)
    related_to: Sku|None=None
    required_title_terms: list[Term]=Field(default_factory=list,max_length=10)
    required_attributes: dict[Literal["material","color","compatibility","size"],Term]=Field(default_factory=dict,max_length=4)
    max_price: float|None=Field(default=None,ge=0,le=1_000_000,allow_inf_nan=False)
    price_kind: Literal["live_offer","historical_reference"]="live_offer"
    currency: Literal["GBP","INR","EUR","USD"]="GBP"
    require_in_stock: bool=False
    delivery_by: datetime|None=None
    limit: int=Field(default=10,ge=1,le=20)
    @field_validator("required_title_terms")
    @classmethod
    def normalize_terms(cls,v):
        terms=[normalize(x) for x in v]
        if any(len(x.split())!=1 for x in terms):raise ValueError("Each required title term must normalize to one token")
        return sorted(set(terms))
    @field_validator("delivery_by")
    @classmethod
    def timezone_required(cls,v):
        if v is not None and v.tzinfo is None:raise ValueError("Timezone required")
        return v
    @model_validator(mode="after")
    def has_seed(self):
        if not normalize(self.query) and not self.related_to:raise ValueError("Query or related_to required")
        return self

class VerifyRequest(StrictModel):
    certificate: dict

def discover(index,products,graph,scope,svc,tenant,did,request):
    """Two actual retrieval paths: lexical index and indexed graph traversal."""
    cutoff=now()
    snapshot=graph.snapshot(scope,cutoff,cutoff)
    req=request.model_dump(mode="json")
    # This API accepts a structured hard-constraint program. Never silently discard
    # a recognizable natural-language constraint that the typed program cannot parse.
    if re.search(r"\b(?:under|below|maximum|budget|less than|at most|in stock|deliver\w*|compatible|fits|without|except|exclude|must|not|only|before|after|or|and)\b|[£$€₹]",request.query,re.I):
        return {"status":"clarify","questions":["Enter discovery text only; express requirements in the typed constraint fields."],"constraints":req,"results":[],"blocked":[],"policy_version":POLICY,"graph_scope":scope,"candidate_count":0}
    if request.related_to and request.related_to not in products:
        return {"status":"clarify","questions":["Unknown seed product."],"constraints":req,"results":[],"blocked":[],"policy_version":POLICY,"graph_scope":scope,"candidate_count":0}
    tokens=sorted(set(normalize(request.query).split()))[:16]
    wordmatches=defaultdict(list)
    for edge in snapshot.incoming("TITLE_TOKEN",["term:"+w for w in tokens],limit=25000):
        wordmatches[edge["subject"].removeprefix("product:")].append(edge)
    graph_scores={sku:len({e["object"] for e in edges})/max(1,len(tokens)) for sku,edges in wordmatches.items()}
    graph_top=sorted(graph_scores,key=lambda x:(-graph_scores[x],x))[:100]
    lex={p["id"]:(s,w,c) for p,s,w,c in index.search(request.query,100)}
    related={}
    if request.related_to:
        related={e["object"].removeprefix("product:"):e for e in snapshot.outgoing(product_node(request.related_to),"CO_PURCHASED_WITH",limit=100)}
    candidates=set(lex)|set(graph_top)|set(related)
    items=[];blocked=[]
    for sku in sorted(candidates):
        if sku not in products:continue
        relevance,word,char=lex.get(sku,(0.,0.,0.));edge=related.get(sku)
        g=graph_scores.get(sku,0.)
        score=(.75*relevance+.25*g) if tokens else float(edge["value"]["score"]) if edge else 0.
        verdicts=evaluate(snapshot,sku,req)
        evidence={f["fact_id"]:f for f in snapshot.outgoing(product_node(sku),limit=500) if f["fact_id"] in {i for v in verdicts for i in v["fact_ids"]}}
        if edge:evidence[edge["fact_id"]]=edge
        for e in wordmatches.get(sku,[]):evidence[e["fact_id"]]=e
        item={"product":products[sku],"score":round(score,6),"lexical_score":round(relevance,6),"graph_score":round(g,6),"paths":[name for name,flag in [("lexical",sku in lex),("title_graph",sku in graph_top),("co_purchase_graph",edge is not None)] if flag],"verdicts":verdicts,"evidence":list(evidence.values())}
        (items if eligible(verdicts) else blocked).append(item)
    key=lambda x:(-x["score"],x["product"]["id"])
    items.sort(key=key);blocked.sort(key=key)
    items=items[:request.limit]
    for item in items:item["certificate"]=svc.issue(tenant,did,item["product"]["id"],snapshot,req,item["verdicts"])
    return {"status":"ok" if items else "blocked" if blocked else "no_results","questions":[],"constraints":req,"results":items,"blocked":blocked[:request.limit],"candidate_count":len(candidates),"retrieval_counts":{"lexical":len(lex),"graph_title":len(graph_top),"graph_related":len(related),"graph_only":len((set(graph_top)|set(related))-set(lex))},"policy_version":POLICY,"graph_scope":scope,"valid_at":cutoff,"known_at":cutoff,"note":"Historical discovery only. No certificate authorizes a live commercial action."}
