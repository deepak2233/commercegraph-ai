"""Deterministic ontology facts and closed-world guardrails.
Missing evidence is unknown, never equivalent to true.
"""
from __future__ import annotations
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Any
POLICY_VERSION = "commerce-policy/1.0"
@dataclass(frozen=True)
class Verdict:
    code: str
    status: str
    reason: str
    evidence: str | None = None

def evaluate(product: dict[str, Any], req, now: datetime | None=None) -> list[Verdict]:
    now = now or datetime.now(timezone.utc)
    out = []
    if req.max_price is not None:
        if product.get("currency") != req.currency:
            out.append(Verdict("currency","unknown","No verified currency conversion."))
        elif product.get("reference_price") is None:
            out.append(Verdict("budget","unknown","Missing price."))
        elif not req.allow_historical_price:
            out.append(Verdict("budget","unknown","Historical price is not a current offer. Opt into reference-price filtering."))
        elif product["reference_price"] > req.max_price:
            out.append(Verdict("budget","fail","Reference price exceeds requested budget.","historical_transaction"))
        else:
            out.append(Verdict("budget","pass","Reference price satisfies budget, not a live offer.","historical_transaction"))
    if req.require_in_stock:
        out.append(Verdict("inventory","unknown","No live inventory evidence."))
    if req.delivery_by is not None:
        if req.delivery_by <= now:
            out.append(Verdict("delivery","fail","Requested deadline is in the past."))
        else:
            out.append(Verdict("delivery","unknown","No verified live delivery estimate."))
    return out

def graph(product: dict) -> dict:
    pid=product["id"]
    nodes=[{"id":pid,"type":"Product","label":product["title"]},
           {"id":"source:uci","type":"Dataset","label":"UCI Online Retail II"},
           {"id":"fact:"+pid,"type":"HistoricalTransactionEvidence","label":"Historical item evidence"},
           {"id":"policy:"+POLICY_VERSION,"type":"Policy","label":POLICY_VERSION}]
    edges=[{"source":pid,"relation":"SUPPORTED_BY","target":"fact:"+pid},
           {"source":"fact:"+pid,"relation":"DERIVED_FROM","target":"source:uci"},
           {"source":pid,"relation":"EVALUATED_UNDER","target":"policy:"+POLICY_VERSION}]
    if product.get("reference_price") is not None:
        nodes.append({"id":"price:"+pid,"type":"ReferencePrice","label":f"{product['currency']} {product['reference_price']:.2f}"})
        edges.append({"source":pid,"relation":"HAS_HISTORICAL_PRICE","target":"price:"+pid})
    return {"nodes":nodes,"edges":edges,"valid_time":product.get("last_seen"),"live_stock":"unknown","live_delivery":"unknown"}
