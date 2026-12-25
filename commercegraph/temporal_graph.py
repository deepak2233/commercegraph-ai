"""Persistent, indexed, bitemporal property-graph reference.

The public graph is a read-only materialized dataset version, not merchant truth.
Temporal assertions do not manufacture live prices, stock, or verified attributes.
"""
from __future__ import annotations
from datetime import datetime, timezone
from contextlib import closing
from dataclasses import dataclass, asdict
from pathlib import Path
import hashlib, json, sqlite3
from .store import canonical
from .retrieval import normalize

GRAPH_VERSION = "temporal-property-graph/2.0"

def stamp(value: datetime | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError("Time must have an offset")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

def now() -> str:
    return stamp(datetime.now(timezone.utc))

@dataclass(frozen=True)
class Fact:
    subject: str
    predicate: str
    object: str
    value: dict
    source: str
    evidence_class: str
    valid_from: str
    valid_to: str | None = None
    supersedes: str | None = None

    def normalized(self):
        start = stamp(self.valid_from)
        end = stamp(self.valid_to) if self.valid_to else None
        if end is not None and end <= start:
            raise ValueError("Invalid half-open validity interval")
        if not all((self.subject,self.predicate,self.object,self.source,self.evidence_class)):
            raise ValueError("Missing fact identity")
        return {**asdict(self),"valid_from":start,"valid_to":end}

class TemporalGraph:
    def __init__(self,path):
        self.path=str(path)
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as c, c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS graph_batches(scope TEXT PRIMARY KEY, recorded_at TEXT NOT NULL, count INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_facts(
              scope TEXT NOT NULL, id TEXT NOT NULL, subject TEXT NOT NULL,
              predicate TEXT NOT NULL, object TEXT NOT NULL, payload TEXT NOT NULL,
              valid_from TEXT NOT NULL, valid_to TEXT, recorded_at TEXT NOT NULL,
              supersedes TEXT, PRIMARY KEY(scope,id),
              FOREIGN KEY(scope,supersedes) REFERENCES graph_facts(scope,id));
            CREATE INDEX IF NOT EXISTS graph_out ON graph_facts(scope,subject,predicate,recorded_at,valid_from);
            CREATE INDEX IF NOT EXISTS graph_in ON graph_facts(scope,predicate,object,recorded_at,valid_from);
            CREATE UNIQUE INDEX IF NOT EXISTS graph_correction ON graph_facts(scope,supersedes) WHERE supersedes IS NOT NULL;
            """)
    def connect(self):
        c=sqlite3.connect(self.path,timeout=30);c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c

    def import_version(self, scope, facts, *, recorded_at=None):
        """Atomic, immutable artifact version. Reopening never changes knowledge time."""
        with closing(self.connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            batch=c.execute("SELECT * FROM graph_batches WHERE scope=?",(scope,)).fetchone()
            if batch:return dict(batch)
            at=stamp(recorded_at) if recorded_at else now()
            rows=[]
            for f in facts:
                data=f.normalized()
                if f.supersedes:raise ValueError("Version import cannot contain corrections")
                ident=hashlib.sha256(canonical(data).encode()).hexdigest()
                rows.append((scope,ident,f.subject,f.predicate,f.object,canonical(data),data["valid_from"],data["valid_to"],at,None))
            c.executemany("INSERT OR IGNORE INTO graph_facts VALUES (?,?,?,?,?,?,?,?,?,?)",rows)
            count=c.execute("SELECT COUNT(*) FROM graph_facts WHERE scope=?",(scope,)).fetchone()[0]
            c.execute("INSERT INTO graph_batches VALUES (?,?,?)",(scope,at,count))
            return {"scope":scope,"recorded_at":at,"count":count}

    def append(self,scope,fact,*,recorded_at=None):
        """Append or correct an entire assertion, preserving old knowledge snapshots.

        A correction may change object/value/validity, never subject/predicate/source.
        Partial interval corrections require an explicit split in a later version.
        Not exposed to public clients.
        """
        data=fact.normalized();ident=hashlib.sha256(canonical(data).encode()).hexdigest()
        with closing(self.connect()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            existing=c.execute("SELECT id FROM graph_facts WHERE scope=? AND id=?",(scope,ident)).fetchone()
            if existing:return ident
            at=stamp(recorded_at) if recorded_at else now()
            latest=c.execute("SELECT MAX(recorded_at) FROM graph_facts WHERE scope=?",(scope,)).fetchone()[0]
            if latest and at<latest:raise ValueError("Knowledge clock cannot move backward")
            if fact.supersedes:
                old=c.execute("SELECT * FROM graph_facts WHERE scope=? AND id=?",(scope,fact.supersedes)).fetchone()
                if not old or at<=old["recorded_at"]:raise ValueError("Invalid correction reference or knowledge time")
                original=json.loads(old["payload"])
                if (fact.subject,fact.predicate,fact.source,fact.evidence_class)!=(original["subject"],original["predicate"],original["source"],original["evidence_class"]):raise ValueError("Correction must preserve assertion scope and provenance class")
                if c.execute("SELECT 1 FROM graph_facts WHERE scope=? AND supersedes=?",(scope,fact.supersedes)).fetchone():raise ValueError("Assertion already superseded")
            c.execute("INSERT INTO graph_facts VALUES (?,?,?,?,?,?,?,?,?,?)",(scope,ident,fact.subject,fact.predicate,fact.object,canonical(data),data["valid_from"],data["valid_to"],at,fact.supersedes))
        return ident

    def snapshot(self,scope,valid_at,known_at):
        return Snapshot(self,scope,stamp(valid_at),stamp(known_at))

    def timeline(self,scope,subject,predicate,known_at,limit=100):
        """Visible history, including all valid periods, as known at the cutoff."""
        return self._read(scope,stamp(known_at),None,subject,predicate,None,limit)
    def _read(self,scope,known_at,valid_at=None,subject=None,predicate=None,objects=None,limit=10000):
        where=["f.scope=?","f.recorded_at<=?","NOT EXISTS (SELECT 1 FROM graph_facts c WHERE c.scope=f.scope AND c.supersedes=f.id AND c.recorded_at<=?)"]
        args=[scope,known_at,known_at]
        if valid_at is not None:
            where+=["f.valid_from<=?","(f.valid_to IS NULL OR ?<f.valid_to)"];args += [valid_at,valid_at]
        if subject is not None:where.append("f.subject=?");args.append(subject)
        if predicate is not None:where.append("f.predicate=?");args.append(predicate)
        if objects is not None:
            if not objects:return []
            where.append("f.object IN ("+",".join("?" for _ in objects)+")");args+=list(objects)
        with closing(self.connect()) as c:
            rows=c.execute("SELECT f.* FROM graph_facts f WHERE "+" AND ".join(where)+" ORDER BY f.valid_from,f.id LIMIT ?",args+[limit]).fetchall()
        return [{**json.loads(r["payload"]),"fact_id":r["id"],"recorded_at":r["recorded_at"]} for r in rows]

class Snapshot:
    def __init__(self,graph,scope,valid_at,known_at):
        self.graph=graph;self.scope=scope;self.valid_at=valid_at;self.known_at=known_at
    def outgoing(self,subject,predicate=None,limit=100):
        return self.graph._read(self.scope,self.known_at,self.valid_at,subject,predicate,None,limit)
    def incoming(self,predicate,objects,limit=10000):
        return self.graph._read(self.scope,self.known_at,self.valid_at,None,predicate,objects,limit)

def product_node(sku):return "product:"+sku

def materialize(catalog,recommendations,monthly):
    """Only real source relations. Month windows are observation aggregation windows."""
    manifest=catalog["manifest"];products=catalog["products"]
    source="uci:"+str(manifest.get("sha256","fixture"))
    # All-history aggregate cannot be used as a historical point-in-time catalog.
    # Source dates are timezone-naive; use next calendar day UTC as a conservative
    # date boundary convention, not an inferred time of the underlying transaction.
    from datetime import date,timedelta
    end=max((str(p.get("last_seen") or "2011-12-09")[:10] for p in products),default="2011-12-09")
    cutoff=(date.fromisoformat(end)+timedelta(days=1)).isoformat()+"T00:00:00+00:00"
    for p in products:
        subject=product_node(p["id"])
        yield Fact(subject,"HISTORICAL_TITLE","title:"+p["id"],{"title":p["title"]},source,"historical_aggregate",cutoff)
        for term in sorted(set(normalize(p["title"]).split())):
            yield Fact(subject,"TITLE_TOKEN","term:"+term,{"token":term},source,"lexical_observation",cutoff)
        if p.get("reference_price") is not None:
            yield Fact(subject,"HISTORICAL_REFERENCE_PRICE","price:"+p["id"],{"amount":p["reference_price"],"currency":p["currency"]},source,"historical_aggregate",cutoff)
    rec_manifest=recommendations.get("manifest",{})
    rec_source="uci-co-purchase:"+hashlib.sha256(canonical(rec_manifest).encode()).hexdigest()
    ids={p["id"] for p in products}
    for sku,neighbors in sorted(recommendations.get("neighbors",{}).items()):
        if sku not in ids:continue
        for row in neighbors:
            if row["product_id"] not in ids:continue
            yield Fact(product_node(sku),"CO_PURCHASED_WITH",product_node(row["product_id"]),{"joint_baskets":row["joint_baskets"],"score":row["score"]},rec_source,"behavioral_association",cutoff)
    monthly_source="uci-monthly:"+str(monthly.get("manifest",{}).get("raw_sha256","fixture"))
    for sku,month,median,count,minimum,maximum in monthly.get("observations",[]):
        if sku not in ids:continue
        y,m=map(int,month.split("-"));ny,nm=(y+1,1) if m==12 else (y,m+1)
        yield Fact(product_node(sku),"OBSERVED_MONTH_PRICE","month:"+month,{"month":month,"median_gbp":median,"positive_lines":count,"min_gbp":minimum,"max_gbp":maximum,"semantics":"Monthly aggregation window, not continuous offer validity."},monthly_source,"observed_aggregate",f"{y:04d}-{m:02d}-01T00:00:00+00:00",f"{ny:04d}-{nm:02d}-01T00:00:00+00:00")
