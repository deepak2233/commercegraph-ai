import tempfile,unittest,json,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from commercegraph.temporal_graph import TemporalGraph,Fact,product_node
from commercegraph.proof import ProofService,evaluate
from commercegraph.api import build_app,read_artifact

A="2020-01-01T00:00:00+00:00";B="2020-02-01T00:00:00+00:00";C="2020-03-01T00:00:00+00:00";D="2020-04-01T00:00:00+00:00"
class TemporalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.graph=TemporalGraph(Path(self.tmp.name)/"graph.db")
    def tearDown(self):self.tmp.cleanup()
    def test_late_arrival_and_correction(self):
        g=self.graph
        f=Fact("p","PRICE","price",{"amount":10},"source","verified",A,C)
        original=g.append("tenant-a",f,recorded_at=B)
        self.assertEqual(g.snapshot("tenant-a",A,A).outgoing("p"),[])
        self.assertEqual(g.snapshot("tenant-a",A,B).outgoing("p")[0]["value"]["amount"],10)
        new=g.append("tenant-a",Fact("p","PRICE","price",{"amount":12},"source","verified",A,C,original),recorded_at=C)
        self.assertNotEqual(original,new)
        self.assertEqual(g.snapshot("tenant-a",A,B).outgoing("p")[0]["value"]["amount"],10)
        self.assertEqual(g.snapshot("tenant-a",A,C).outgoing("p")[0]["value"]["amount"],12)
        self.assertEqual(g.snapshot("tenant-a",C,C).outgoing("p"),[])
        self.assertEqual(g.snapshot("tenant-b",A,C).outgoing("p"),[])
        self.assertEqual(g.snapshot("tenant-a",A,C).incoming("PRICE",["price"])[0]["fact_id"],new)
        with self.assertRaises(ValueError):g.append("tenant-a",Fact("p","PRICE","price",{"amount":15},"source","verified",A,C,original),recorded_at=D)
    def test_invalid_past_knowledge_clock_and_intervals(self):
        g=self.graph;g.append("s",Fact("p","R","o",{},"s","test",A),recorded_at=C)
        with self.assertRaises(ValueError):g.append("s",Fact("p","R","o2",{},"s","test",A),recorded_at=B)
        with self.assertRaises(ValueError):g.append("s",Fact("p","R","o3",{},"s","test",B,A),recorded_at=D)
    def test_cert_tamper_tenant_expiry_and_changed_evidence(self):
        g=self.graph;sku="x";sub=product_node(sku)
        g.append("s",Fact(sub,"HISTORICAL_TITLE","title:x",{"title":"Mug"},"src","historical_aggregate",A),recorded_at=A)
        old=g.append("s",Fact(sub,"HISTORICAL_REFERENCE_PRICE","price:x",{"amount":2,"currency":"GBP"},"src","historical_aggregate",A),recorded_at=A)
        clock=datetime.fromisoformat(B);snap=g.snapshot("s",B,B)
        req={"max_price":3,"price_kind":"historical_reference","currency":"GBP"}
        svc=ProofService(b"x"*32);cert=svc.issue("tenant","decision",sku,snap,req,evaluate(snap,sku,req),clock=clock)
        self.assertTrue(svc.verify(cert,"tenant",g,"s",clock=clock)["valid"])
        self.assertFalse(svc.verify(cert,"other",g,"s",clock=clock)["valid"])
        self.assertFalse(svc.verify(cert,"tenant",g,"s",clock=clock+timedelta(minutes=5))["valid"])
        tampered=copy.deepcopy(cert);tampered["payload"]["requirements"]["max_price"]=999
        self.assertEqual(svc.verify(tampered,"tenant",g,"s",clock=clock)["reason"],"signature_mismatch")
        t=clock+timedelta(seconds=1)
        g.append("s",Fact(sub,"HISTORICAL_REFERENCE_PRICE","price:x",{"amount":4,"currency":"GBP"},"src","historical_aggregate",A,None,old),recorded_at=t)
        self.assertEqual(svc.verify(cert,"tenant",g,"s",clock=t)["reason"],"evidence_changed")
    def test_certificate_missing_or_conflicting_evidence(self):
        g=self.graph;sub=product_node("x")
        for i in range(2):g.append("s",Fact(sub,"HISTORICAL_TITLE","title:"+str(i),{"title":"Mug"},"src","historical_aggregate",A),recorded_at=A)
        v=evaluate(g.snapshot("s",B,B),"x",{})
        self.assertEqual(v[0]["status"],"unknown")

class RealGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.app=build_app(Path(__file__).resolve().parents[1]/"data/demo/catalog.json.gz",Path(cls.tmp.name)/"db.sqlite",mode="demo")
        cls.client=TestClient(cls.app);cls.client.__enter__()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None);cls.tmp.cleanup()
    def search(self,**kw):
        r=self.client.post("/api/v2/search",json=kw);self.assertEqual(r.status_code,200,r.text);return r.json()
    def test_materialized_graph_and_real_timeline(self):
        g=self.client.get("/api/v2/graph").json();self.assertGreater(g["count"],100000);self.assertEqual(g["monthly"]["observation_count"],66500)
        result=self.client.get("/api/v2/products/21066/timeline").json();self.assertGreater(len(result["observations"]),1)
        self.assertTrue(all(x["predicate"]=="OBSERVED_MONTH_PRICE" for x in result["observations"]))
        self.assertEqual(self.client.get("/api/v2/products/21066/timeline",params={"known_at":"2011-12-31T00:00:00+00:00"}).json()["observations"],[])
        self.assertEqual(self.client.get("/temporal.html").status_code,200)
    def test_graph_only_related_and_proof(self):
        d=self.search(related_to="21066")
        self.assertEqual(d["status"],"ok")
        self.assertGreater(d["retrieval_counts"]["graph_only"],0)
        self.assertEqual(d["results"][0]["product"]["id"],"21067")
        c=d["results"][0]["certificate"];v=self.client.post("/api/v2/verify",json={"certificate":c}).json()
        self.assertTrue(v["valid"],v);self.assertFalse(v["external_action_allowed"])
        self.assertEqual(self.client.get("/api/v2/decisions/"+d["decision_id"]).json(),d)
        self.assertEqual(self.client.get("/api/v1/decisions/"+d["decision_id"]).status_code,404)
    def test_requirements_do_not_promote_title_to_attribute(self):
        d=self.search(query="ceramic mug",required_attributes={"material":"ceramic"})
        self.assertEqual(d["status"],"blocked");self.assertFalse(d["results"])
        self.assertTrue(all("certificate" not in x for x in d["blocked"]))
        self.assertEqual(self.search(query="mug",require_in_stock=True)["status"],"blocked")
        self.assertEqual(self.search(query="mug",max_price=3)["status"],"blocked")
        self.assertEqual(self.search(query="mug",max_price=3,price_kind="historical_reference")["status"],"ok")
        self.assertEqual(self.search(query="mug under £3")["status"],"clarify")
    def test_exact_title_token_and_no_results(self):
        d=self.search(query="vintage mug",required_title_terms=["vintage","mug"])
        self.assertEqual(d["status"],"ok")
        self.assertTrue(all(any(v["code"]=="title_token:vintage" and v["status"]=="pass" for v in x["verdicts"]) for x in d["results"]))
        self.assertEqual(self.search(query="zzzzzzqxqp")["status"],"no_results")
