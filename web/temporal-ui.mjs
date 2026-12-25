const $=id=>document.getElementById(id);
const preview=document.body.dataset.preview==="true";
let catalog,monthly,recs,selected;
const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
const format=n=>Number(n).toLocaleString();
function error(e){$("temporal-error").hidden=!e;$("temporal-error").textContent=e||"";}
async function api(path,method="GET",body){const headers={};if($("temporal-key").value)headers.Authorization="Bearer "+$("temporal-key").value;if(body)headers["Content-Type"]="application/json";const r=await fetch("/api/v2/"+path,{method,headers,body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==="string"?d.detail:JSON.stringify(d.detail));return d;}
async function get(path){const r=await fetch(path);if(!r.ok)throw Error("Historical data unavailable");return r.json();}
const tokens=s=>new Set((s.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]).map(t=>t==="mugs"?"mug":t));
function browserDiscover(q){
 const seed=q.related_to, terms=tokens(q.query), edges=new Map((recs.neighbors[seed]||[]).map(e=>[e.product_id,e]));
 const results=[];
 for(const p of catalog.products){const title=tokens(p.title),matched=[...terms].filter(t=>title.has(t)),rel=edges.get(p.id);if(!matched.length&&!rel)continue;
 const verdicts=[{code:"catalog_identity",status:"pass",reason:"Historical catalog record only"}];
 for(const t of q.required_title_terms)verdicts.push({code:"title_token:"+t,status:title.has(t)?"pass":"fail",reason:"Title token check only"});
 if(q.required_attributes.material)verdicts.push({code:"verified_material",status:"unknown",reason:"No authoritative material evidence"});
 if(q.require_in_stock)verdicts.push({code:"inventory",status:"unknown",reason:"No current inventory"});
 if(q.max_price!=null)verdicts.push({code:"reference_budget",status:p.reference_price==null?"unknown":p.reference_price<=q.max_price?"pass":"fail",reason:"Historical reference price, GBP"});
 if(seed)verdicts.push({code:"historical_association",status:rel?"pass":"fail",reason:"Shared baskets, not verified compatibility"});
 results.push({product:p,score:terms.size?matched.length/terms.size:rel?.score||0,paths:[...(matched.length?["title_graph"]:[]),...(rel?["co_purchase_graph"]:[])],verdicts,evidence:[...matched.map(t=>({subject:"product:"+p.id,predicate:"TITLE_TOKEN",object:"term:"+t,evidence_class:"lexical observation"})),...(rel?[{subject:"product:"+seed,predicate:"CO_PURCHASED_WITH",object:"product:"+p.id,evidence_class:rel.joint_baskets+" shared baskets"}]:[])]});}
 results.sort((a,b)=>b.score-a.score||a.product.id.localeCompare(b.product.id));
 const yes=results.filter(r=>r.verdicts.every(v=>v.status==="pass")),no=results.filter(r=>r.verdicts.some(v=>v.status!=="pass"));
 return {status:yes.length?"ok":no.length?"blocked":"no_results",results:yes.slice(0,10),blocked:no.slice(0,10),candidate_count:results.length};
}
async function inspect(item){
 selected=item;const d=$("graph-detail");d.replaceChildren(node("h3",item.product.title));
 for(const v of item.verdicts)d.append(node("p",v.status.toUpperCase()+" · "+v.code+" · "+v.reason,"subtle status-"+v.status));
 for(const f of item.evidence){const n=node("div",null,"trace-node");n.append(node("strong",f.predicate),node("small",f.subject+" → "+f.object),node("small",f.evidence_class));if(f.fact_id)n.append(node("code",f.fact_id));if(f.recorded_at)n.append(node("p","Recorded "+f.recorded_at+" · Valid from "+f.valid_from,"subtle"));d.append(n);}
 if(item.certificate){const b=node("button","Verify signed decision");b.onclick=async()=>{b.disabled=true;try{const v=await api("verify","POST",{certificate:item.certificate});if(selected===item)d.append(node("p",(v.valid?"VERIFIED":"REJECTED")+" · "+v.reason+" · External actions disabled","action-out"));}catch(e){error(e.message);}finally{b.disabled=false;}};d.append(b);}
 else if(preview)d.append(node("p","Browser preview: no server-signed certificate. Run the local FastAPI workbench for proof verification.","subtle"));
 const host=$("months");host.replaceChildren(node("p","Loading…","subtle"));
 try{const rows=preview?monthly.observations.filter(r=>r[0]===item.product.id).map(r=>({month:r[1],median_gbp:r[2],positive_lines:r[3],min_gbp:r[4],max_gbp:r[5]})):(await api("products/"+encodeURIComponent(item.product.id)+"/timeline")).observations.map(r=>r.value);
 if(selected!==item)return;host.replaceChildren();if(!rows.length){host.append(node("p","No dated price observations.","subtle"));return;}
 const table=node("table",null,"temporal-table"),head=node("tr");["Month","Median GBP","Min–max GBP","Lines"].forEach(x=>head.append(node("th",x)));const thead=node("thead");thead.append(head);table.append(thead);const body=node("tbody");for(const r of rows){const tr=node("tr");[r.month,r.median_gbp.toFixed(2),r.min_gbp.toFixed(2)+"–"+r.max_gbp.toFixed(2),format(r.positive_lines)].forEach(x=>tr.append(node("td",x)));body.append(tr);}table.append(body);host.append(table,node("p","Calendar-month transaction aggregates, not live offers.","subtle"));}catch(e){if(selected===item)host.replaceChildren(node("p",e.message,"notice"));}
}
function render(r){$("v2-state").textContent=r.status;$("v2-summary").textContent=(r.questions||[]).join(" ")||r.candidate_count+" candidate paths · "+r.results.length+" eligible results";const host=$("graph-results");host.replaceChildren();for(const [items,blocked] of [[r.results,false],[r.blocked,true]]){if(blocked&&items.length)host.append(node("h3","Blocked by policy"));for(const x of items){const row=node("div",null,"result"+(blocked?" blocked":"")),info=node("div");info.append(node("h3",x.product.title),node("small","SKU "+x.product.id+" · "+x.paths.join(" / ")),node("p","Score "+x.score.toFixed(3),"score"));const b=node("button","Inspect");b.onclick=()=>inspect(x);row.append(info,b);host.append(row);}}if(r.results.length)inspect(r.results[0]);else if(r.blocked.length)inspect(r.blocked[0]);else{selected=null;$("graph-detail").replaceChildren(node("p","No candidate selected.","subtle"));$("months").replaceChildren();}}
async function init(){try{if(preview){$("auth").hidden=true;$("subtitle").textContent="Browser-only historical graph explorer. Server proofs are available in the locally run backend.";[catalog,recs,monthly]=await Promise.all([get("/data/catalog.json"),get("/data/recommendations.json"),get("/data/monthly.json")]);$("mode-label").textContent="Browser";$("proof-mode").textContent="Not signed";$("monthly-count").textContent=format(monthly.manifest.observation_count);$("rows-count").textContent=format(monthly.manifest.source_rows);}else{const g=await api("graph");$("mode-label").textContent=format(g.count);$("scope-note").textContent="Materialized graph facts";$("proof-mode").textContent="HMAC";$("monthly-count").textContent=format(g.monthly.observation_count||0);$("rows-count").textContent=format(g.monthly.source_rows||0);}error("");$("temporal-form").requestSubmit();}catch(e){error(e.message);}}
$("load").onclick=init;
$("temporal-form").onsubmit=async ev=>{ev.preventDefault();try{const q={query:$("temporal-query").value,related_to:$("related-sku").value||null,required_title_terms:$("terms").value.split(",").map(t=>t.trim().toLowerCase()).filter(Boolean),required_attributes:$("material").value.trim()?{material:$("material").value.trim()}:{},max_price:$("price").value?Number($("price").value):null,price_kind:"historical_reference",require_in_stock:$("needs-stock").checked};if(preview&&!catalog)throw Error("Data still loading");render(preview?browserDiscover(q):await api("search","POST",q));error("");}catch(e){error(e.message);}};
init();
