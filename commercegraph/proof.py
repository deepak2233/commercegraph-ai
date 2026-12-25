"""Proof-carrying recommendation reference: signed policy evidence, not a truth oracle."""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
import hashlib,hmac
from .store import canonical
from .temporal_graph import stamp,product_node
from .retrieval import normalize

POLICY="commerce-evidence/2.0"
def evaluate(snapshot,sku,requirements):
    """No inference from title tokens or behavioral associations to verified attributes."""
    facts=snapshot.outgoing(product_node(sku),limit=500)
    out=[]
    def verdict(code,status,reason,edges=()):
        out.append({"code":code,"status":status,"reason":reason,"fact_ids":sorted(f["fact_id"] for f in edges)})
    titlefacts=[f for f in facts if f["predicate"]=="HISTORICAL_TITLE"]
    if len(titlefacts)!=1:verdict("catalog_identity","unknown","Missing or conflicting historical title evidence.",titlefacts)
    else:verdict("catalog_identity","pass","Product identity is supported by the historical catalog, not a live listing.",titlefacts)
    for word in requirements.get("required_title_terms",[]):
        matched=[f for f in facts if f["predicate"]=="TITLE_TOKEN" and f["object"]=="term:"+word]
        verdict("title_token:"+word,"pass" if matched else "fail","Historical title contains required token." if matched else "Required title token not observed.",matched)
    amount=requirements.get("max_price")
    if amount is not None:
        prices=[f for f in facts if f["predicate"]=="HISTORICAL_REFERENCE_PRICE"]
        if requirements.get("price_kind")!="historical_reference":verdict("budget","unknown","No current offer evidence.")
        elif len(prices)!=1 or prices[0]["value"].get("currency")!=requirements.get("currency"):verdict("budget","unknown","Missing, conflicting or wrong-currency historical price.",prices)
        else:verdict("budget","pass" if prices[0]["value"]["amount"]<=amount else "fail","Historical reference price evaluated, not a current price.",prices)
    for attr in sorted(requirements.get("required_attributes",{})):
        verdict("verified_attribute:"+attr,"unknown","No authoritative attribute evidence; historical title text is not verification.")
    if requirements.get("require_in_stock"):verdict("stock","unknown","No verified current inventory.")
    if requirements.get("delivery_by"):
        deadline=stamp(requirements["delivery_by"])
        verdict("delivery","fail" if deadline<=snapshot.valid_at else "unknown","Deadline has passed." if deadline<=snapshot.valid_at else "No verified fulfillment evidence.")
    if requirements.get("related_to"):
        edges=[f for f in snapshot.outgoing(product_node(requirements["related_to"]),"CO_PURCHASED_WITH",limit=100) if f["object"]==product_node(sku)]
        verdict("historical_association","pass" if edges else "fail","Historical shared baskets are behavioral evidence only, not compatibility." if edges else "No supported co-purchase path.",edges)
    return out

def eligible(verdicts):return bool(verdicts) and all(v["status"]=="pass" for v in verdicts)

class ProofService:
    def __init__(self,key:bytes):
        if len(key)<32:raise ValueError("Proof key must contain at least 32 bytes")
        self.key=key
    def sign(self,payload):return hmac.new(self.key,canonical(payload).encode(),hashlib.sha256).hexdigest()
    def issue(self,tenant,decision_id,sku,snapshot,requirements,verdicts,*,clock=None):
        if not eligible(verdicts):raise ValueError("Cannot certify blocked decision")
        t=clock or datetime.now(timezone.utc)
        payload={"version":"cg-proof/1","policy":POLICY,"tenant":tenant,"decision_id":decision_id,"product_id":sku,"scope":snapshot.scope,"valid_at":snapshot.valid_at,"known_at":snapshot.known_at,"requirements":requirements,"verdicts":verdicts,"issued_at":stamp(t),"expires_at":stamp(t+timedelta(minutes=5)),"permission":"historical_discovery_only"}
        return {"payload":payload,"signature":self.sign(payload)}
    def verify(self,certificate,tenant,graph,scope,*,clock=None):
        """Re-evaluate independent of candidate ranking, then check present evidence.
        No inventory reservation or external side effect is authorized by this proof.
        """
        failure=lambda reason:{"valid":False,"reason":reason,"external_action_allowed":False}
        try:
            payload=certificate["payload"]
            if not hmac.compare_digest(self.sign(payload),certificate["signature"]):return failure("signature_mismatch")
            if payload["tenant"]!=tenant:return failure("tenant_mismatch")
            if payload["policy"]!=POLICY or payload["scope"]!=scope or payload["version"]!="cg-proof/1":return failure("policy_or_graph_changed")
            t=stamp(clock or datetime.now(timezone.utc))
            if not payload["issued_at"]<=t<payload["expires_at"]:return failure("certificate_expired_or_future")
            snap=graph.snapshot(scope,payload["valid_at"],payload["known_at"])
            original=evaluate(snap,payload["product_id"],payload["requirements"])
            if original!=payload["verdicts"] or not eligible(original):return failure("historical_replay_mismatch")
            fresh=evaluate(graph.snapshot(scope,t,t),payload["product_id"],payload["requirements"])
            if fresh!=original or not eligible(fresh):return failure("evidence_changed")
            return {"valid":True,"reason":"signature_snapshot_and_current_evidence_match","external_action_allowed":False,"permission":payload["permission"],"fact_count":len({f for v in original for f in v["fact_ids"]})}
        except (ValueError,KeyError,TypeError,AttributeError):
            return failure("malformed_certificate")
