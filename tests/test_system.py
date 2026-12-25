import json,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from commercegraph.api import build_app
from commercegraph.store import Ledger,Conflict,Missing
# Synthetic fixtures are tests only; never training data or merchant metrics.
PRODUCT={"id":"test-1","title":"CERAMIC MUG","reference_price":2.5,"currency":"GBP","purchase_lines":10,"cancellation_lines":1,"cancellation_proxy":.06,"last_seen":"2011-01-01T00:00:00","source":"test-fixture","reference_only":True}
class TestSystem(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();p=Path(self.tmp.name)
        (p/"catalog.json").write_text(json.dumps({"manifest":{"dataset":"test only"},"products":[PRODUCT,{**PRODUCT,"id":"test-2","title":"CHRISTMAS CANDLE HOLDER","reference_price":4.0}]}))
        self.app=build_app(p/"catalog.json",p/"db.sqlite");self.client=TestClient(self.app);self.client.__enter__()
    def tearDown(self):self.client.__exit__(None,None,None);self.tmp.cleanup()
    def search(self,**kw):
        r=self.client.post("/api/v1/search",json={"query":"ceramic mug",**kw});self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_health_ui(self):
        self.assertEqual(self.client.get("/ready").status_code,200);self.assertIn("CommerceGraph",self.client.get("/").text);self.assertIn("Decision lab",self.client.get("/").text);self.assertEqual(self.client.get("/search.html").status_code,200);self.assertEqual(self.client.get("/assets/workspace.css").status_code,200)
    def test_search_and_replay(self):
        d=self.search();self.assertEqual(d["status"],"ok");self.assertEqual(d["results"][0]["product"]["id"],"test-1");self.assertEqual(self.client.get("/api/v1/decisions/"+d["decision_id"]).json(),d)
    def test_unknown_stock_fails_closed(self):
        d=self.search(require_in_stock=True);self.assertEqual(d["status"],"blocked");self.assertEqual(d["results"],[])
    def test_historical_budget_opt_in(self):
        self.assertEqual(self.search(max_price=3)["status"],"blocked");self.assertEqual(self.search(max_price=3,allow_historical_price=True)["status"],"ok")
        self.assertEqual(self.search(max_price=1,allow_historical_price=True)["status"],"blocked")
    def test_text_budget_conflict(self):self.assertEqual(self.search(query="mug under £3",max_price=4)["status"],"clarify")
    def test_currency_unknown(self):self.assertEqual(self.search(max_price=5,currency="EUR",allow_historical_price=True)["status"],"blocked")
    def test_delivery_unknown(self):self.assertEqual(self.search(delivery_by=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat())["status"],"blocked")
    def test_negation_and_multilingual(self):
        self.assertEqual(self.search(query="mug without handle")["status"],"clarify");self.assertEqual(self.search(query="カップ")["status"],"clarify")
    def test_zero(self):self.assertEqual(self.search(query="zzzzqqqq")["status"],"no_results")
    def test_bad_inputs(self):self.assertEqual(self.client.post("/api/v1/search",json={"query":"","limit":1000}).status_code,422)
    def test_actions_idempotency_and_no_effect(self):
        d=self.search();p={"decision_id":d["decision_id"],"product_id":"test-1","action":"reserve","idempotency_key":"test-unique-key"}
        a=self.client.post("/api/v1/actions",json=p);self.assertEqual(a.status_code,200);self.assertFalse(a.json()["external_effect"]);self.assertEqual(a.json(),self.client.post("/api/v1/actions",json=p).json())
        p["action"]="refund";self.assertEqual(self.client.post("/api/v1/actions",json=p).status_code,409)
    def test_event_never_training(self):
        d=self.search();p={"decision_id":d["decision_id"],"product_id":"test-1","outcome":"clicked","event_id":"event-unique","occurred_at":datetime.now(timezone.utc).isoformat()}
        r=self.client.post("/api/v1/events",json=p);self.assertEqual(r.status_code,200,r.text);self.assertFalse(r.json()["eligible_for_training"])
        p["product_id"]="not-shown";self.assertEqual(self.client.post("/api/v1/events",json=p).status_code,422)
    def test_tenant_isolation(self):
        l=self.app.state.ledger;d=l.save_decision("a",{"results":[],"status":"ok","constraints":{"query":"x"}})
        with self.assertRaises(Missing):l.read("b",d["decision_id"])
    def test_production_auth_required(self):
        with self.assertRaises(RuntimeError):build_app(mode="production",keys={})
if __name__=="__main__":unittest.main()
