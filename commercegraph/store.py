"""Tenant-scoped transactional SQLite reference ledger (WAL)."""
import sqlite3,json,uuid,hashlib
from datetime import datetime,timezone
from pathlib import Path

def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def utc():return datetime.now(timezone.utc).isoformat()
class Conflict(Exception):pass
class Missing(Exception):pass
class Ledger:
    def __init__(self,path):
        self.path=str(path);Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS decisions(tenant TEXT NOT NULL,id TEXT NOT NULL,created TEXT NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(tenant,id));
            CREATE TABLE IF NOT EXISTS actions(tenant TEXT NOT NULL,idem TEXT NOT NULL,request_hash TEXT NOT NULL,created TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(tenant,idem));
            CREATE TABLE IF NOT EXISTS events(tenant TEXT NOT NULL,event_id TEXT NOT NULL,request_hash TEXT NOT NULL,created TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(tenant,event_id));
            """)
    def connect(self):
        c=sqlite3.connect(self.path,timeout=5);c.row_factory=sqlite3.Row;c.execute("PRAGMA busy_timeout=5000");return c
    def save_decision(self,tenant,decision,decision_id=None):
        d={**decision,"decision_id":decision_id or str(uuid.uuid4()),"created_at":utc()}
        s=canonical(d);digest=hashlib.sha256(s.encode()).hexdigest()
        with self.connect() as c:c.execute("INSERT INTO decisions VALUES (?,?,?,?,?)",(tenant,d["decision_id"],d["created_at"],s,digest))
        return d
    def read(self,tenant,id):
        with self.connect() as c:r=c.execute("SELECT payload,digest FROM decisions WHERE tenant=? AND id=?",(tenant,id)).fetchone()
        if not r:raise Missing("Unknown decision")
        if hashlib.sha256(r["payload"].encode()).hexdigest()!=r["digest"]:raise Conflict("Decision integrity check failed")
        return json.loads(r["payload"])
    def list(self,tenant,limit=20):
        with self.connect() as c:rows=c.execute("SELECT payload FROM decisions WHERE tenant=? AND json_extract(payload,'$.api_version') IS NULL ORDER BY created DESC LIMIT ?",(tenant,limit)).fetchall()
        return [{"decision_id":d["decision_id"],"created_at":d["created_at"],"status":d["status"],"query":d["constraints"]["query"],"result_count":len(d["results"])} for d in map(lambda r:json.loads(r["payload"]),rows)]
    def once(self,table,tenant,key,request,make):
        if table not in ("actions","events"):raise ValueError("invalid table")
        h=hashlib.sha256(canonical(request).encode()).hexdigest()
        keycol="idem" if table=="actions" else "event_id"
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute(f"SELECT request_hash,payload FROM {table} WHERE tenant=? AND {keycol}=?",(tenant,key)).fetchone()
            if r:
                if r["request_hash"]!=h:raise Conflict("Idempotency key reused with different payload")
                return json.loads(r["payload"])
            result=make();c.execute(f"INSERT INTO {table} VALUES(?,?,?,?,?)",(tenant,key,h,utc(),canonical(result)))
            return result
    def metrics(self,tenant):
        with self.connect() as c:
            a=c.execute("SELECT COUNT(*) FROM decisions WHERE tenant=?",(tenant,)).fetchone()[0]
            b=c.execute("SELECT COUNT(*) FROM actions WHERE tenant=?",(tenant,)).fetchone()[0]
            e=c.execute("SELECT COUNT(*) FROM events WHERE tenant=?",(tenant,)).fetchone()[0]
        return {"decisions":a,"actions":b,"events":e}
