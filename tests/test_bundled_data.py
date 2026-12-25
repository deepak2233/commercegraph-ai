"""Smoke test the published, attributed real-data artifacts without downloading raw data."""
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from commercegraph.api import build_app,read_artifact

ROOT=Path(__file__).resolve().parent.parent

class BundledDataTests(unittest.TestCase):
    def test_published_artifacts_and_api(self):
        catalog=ROOT/"data/demo/catalog.json.gz"
        data=read_artifact(catalog)
        self.assertEqual(len(data["products"]),4634)
        self.assertEqual(data["manifest"]["source_rows"],1067371)
        self.assertFalse(data["manifest"]["contains_customer_ids"])
        with tempfile.TemporaryDirectory() as tmp:
            with TestClient(build_app(catalog_path=catalog,db_path=Path(tmp)/"ledger.sqlite3",mode="demo")) as client:
                self.assertEqual(client.get("/ready").status_code,200)
                self.assertEqual(client.get("/api/v1/manifest").json()["product_count"],4634)
                rec=client.get("/api/v1/recommendations/21232")
                self.assertEqual(rec.status_code,200)
                self.assertGreater(len(rec.json()["results"]),0)
                self.assertEqual(client.get("/").status_code,200)
                self.assertEqual(client.get("/assets/app.js").status_code,200)

if __name__=="__main__":
    unittest.main()
