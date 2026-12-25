import json,tempfile,unittest,zipfile
from pathlib import Path
import pandas as pd
from pipelines.recommend import build
from pipelines.retail import run
from pipelines.esci import main
class PipelineTests(unittest.TestCase):
    def test_uci_pipeline_and_temporal_recommendations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);xlsx=root/"data.xlsx";zip_path=root/"data.zip"
            rows=[]
            # Synthetic unit-test fixture only; no claims about real performance.
            for n in range(8):
                for code,title in [("10001","MUG"),("10002","CUP"),("10003","PLATE")]:
                    rows.append({"Invoice":str(500000+n),"StockCode":code,"Description":title,"Quantity":1,"InvoiceDate":pd.Timestamp("2011-01-01" if n<5 else "2011-10-01"),"Price":2.0})
            rows.append({"Invoice":"C500099","StockCode":"10001","Description":"MUG","Quantity":-1,"InvoiceDate":pd.Timestamp("2011-10-05"),"Price":2})
            pd.DataFrame(rows).to_excel(xlsx,index=False)
            with zipfile.ZipFile(zip_path,"w") as z:z.write(xlsx,"data.xlsx")
            run(zip_path,root/"catalog.json",False)
            d=json.loads((root/"catalog.json").read_text());self.assertEqual(len(d["products"]),3);self.assertEqual(d["manifest"]["source_rows"],25);self.assertNotIn("customer_id",d["products"][0])
            build(zip_path,root/"rec.json",root/"report.json")
            r=json.loads((root/"report.json").read_text());self.assertEqual(r["train_baskets"],5);self.assertEqual(r["test_baskets"],3);self.assertGreaterEqual(r["cooccurrence_recall_at_10"],0)
    def test_esci_official_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            e=[]
            for q,split in [(1,"train"),(2,"test")]:
                for p,l in [("p1","E"),("p2","I")]:
                    e.append({"query_id":q,"query":"mug","product_id":p,"product_locale":"us","small_version":1,"split":split,"esci_label":l})
            pd.DataFrame(e).to_parquet(root/"shopping_queries_dataset_examples.parquet")
            pd.DataFrame([{"product_id":"p1","product_locale":"us","product_title":"red mug"},{"product_id":"p2","product_locale":"us","product_title":"candle"}]).to_parquet(root/"shopping_queries_dataset_products.parquet")
            main(root,root/"report.json","us",10)
            r=json.loads((root/"report.json").read_text());self.assertEqual(r["train_pairs"],2);self.assertEqual(r["test_pairs"],2);self.assertEqual(r["ridge_ndcg_at_10"],1)
if __name__=="__main__":unittest.main()
