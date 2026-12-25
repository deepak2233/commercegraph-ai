// Read-only public research preview. All decisions stay in the browser.
// The Python FastAPI engine remains the authoritative service implementation.
const synonyms={present:"gift",gifts:"gift",mugs:"mug",cups:"cup",jewellery:"jewelry",xmas:"christmas",colour:"color",candleholder:"candle holder"};
const policy="commerce-policy/1.0",model="browser-hybrid-tfidf/1.0";
function norm(s){return (s.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]).map(w=>Object.hasOwn(synonyms,w)?synonyms[w]:w).join(" ");}
function grams(s,chars){
 const words=s.split(/\s+/).filter(Boolean),r=[];
 if(!chars){for(let i=0;i<words.length;i++){r.push(words[i]);if(i+1<words.length)r.push(words[i]+" "+words[i+1]);}return r;}
 for(const word of words){const w=" "+word+" ";for(let n=2;n<=4;n++){if(w.length<n)break;for(let i=0;i+n<=w.length;i++)r.push(w.slice(i,i+n));}}return r;
}
function counts(terms){const a=new Map();for(const t of terms)a.set(t,(a.get(t)||0)+1);return a;}
function vector(count,idf){const a=new Map();let sum=0;for(const [t,c] of count){if(!idf.has(t))continue;const v=(1+Math.log(c))*idf.get(t);a.set(t,v);sum+=v*v;}const mag=Math.sqrt(sum);if(mag)for(const [k,v] of a)a.set(k,v/mag);return a;}
function createIndex(products){
 const docs=products.map(p=>norm(p.title)||p.id);
 function fit(chars){const all=docs.map(s=>counts(grams(s,chars)));const df=new Map();for(const d of all)for(const t of d.keys())df.set(t,(df.get(t)||0)+1);const idf=new Map([...df].map(([t,n])=>[t,1+Math.log((docs.length+1)/(n+1))]));return {idf,vecs:all.map(d=>vector(d,idf))};}
 const word=fit(false),char=fit(true);
 function dot(a,b){let x=0;for(const [k,v] of a)x+=v*(b.get(k)||0);return x;}
 return q=>{const w=vector(counts(grams(norm(q),false)),word.idf),c=vector(counts(grams(norm(q),true)),char.idf);return products.map((p,i)=>{const l=dot(w,word.vecs[i]),h=dot(c,char.vecs[i]);return {product:p,lexical:l,character:h,relevance:.67*l+.33*h};}).sort((a,b)=>b.relevance-a.relevance).slice(0,100).filter(x=>x.relevance>=.06&&(x.lexical>0||x.character>=.22));};
}
function requestQuery(input){
 let q=String(input.query||"").normalize("NFKC").trim();
 const req={query:q,max_price:input.max_price??null,currency:"GBP",require_in_stock:Boolean(input.require_in_stock),allow_historical_price:Boolean(input.allow_historical_price),ranking:input.ranking==="relevance"?"relevance":"outcome"};
 if(!q||q.length>400)throw Error("Enter a query of 1–400 characters.");
 if(req.max_price!==null&&(!Number.isFinite(req.max_price)||req.max_price<0||req.max_price>1000000))throw Error("Invalid reference price.");
 const p=q.match(/(?:under|below|up to|max(?:imum)?|less than)\s*(£|\$|€|₹|GBP|USD|EUR|INR)?\s*(\d+(?:\.\d{1,2})?)/i),questions=[];
 if(p){const currency=({"£":"GBP","$":"USD","€":"EUR","₹":"INR"})[p[1]]||p[1]?.toUpperCase()||"GBP";const amount=Number(p[2]);if(req.max_price!==null&&(req.max_price!==amount||currency!=="GBP"))questions.push("Conflicting structured and text budget. Please clarify.");req.max_price=amount;req.currency=currency;q=q.replace(p[0]," ");}
 else if(/\b(?:under|below|up to|maximum|less than|budget)\b|[£$€₹]/i.test(q))questions.push("Budget expression is ambiguous; enter a structured maximum price.");
 if(/\b(?:before|deliver(?:y|ed)?|arriv(?:e|al)|by tomorrow)\b/i.test(q))questions.push("Delivery requirement needs verified fulfillment data.");
 if(/\b(?:in stock|available today)\b/i.test(q)){req.require_in_stock=true;q=q.replace(/\b(?:in stock|available today)\b/gi," ");}
 if(/\b(?:not|except|without|exclude|compatible|fits|size|and|or)\b/i.test(q))questions.push("Complex compatibility, negation or multi-item constraint requires clarification.");
 if(/\p{L}/u.test(q)&&!/[a-z]/i.test(q))questions.push("Please provide an English product description for this historical English catalog.");
 return {req,q:q.trim(),questions};
}
function constraints(p,r){
 const a=[];const add=(code,status,reason)=>a.push({code,status,reason});
 if(r.max_price!==null){if(p.currency!==r.currency)add("currency","unknown","No verified currency conversion.");else if(p.reference_price==null)add("budget","unknown","Missing price.");else if(!r.allow_historical_price)add("budget","unknown","Historical price is not a current offer. Opt into reference-price filtering.");else if(p.reference_price>r.max_price)add("budget","fail","Reference price exceeds requested budget.");else add("budget","pass","Reference price satisfies budget, not a live offer.");}
 if(r.require_in_stock)add("inventory","unknown","No live inventory evidence.");
 return a;
}
function evidence(p){const pid=p.id;const nodes=[{id:pid,type:"Product",label:p.title},{id:"source:uci",type:"Dataset",label:"UCI Online Retail II"},{id:"fact:"+pid,type:"HistoricalTransactionEvidence",label:"Historical item evidence"},{id:"policy:"+policy,type:"Policy",label:policy}];const edges=[{source:pid,relation:"SUPPORTED_BY",target:"fact:"+pid},{source:"fact:"+pid,relation:"DERIVED_FROM",target:"source:uci"},{source:pid,relation:"EVALUATED_UNDER",target:"policy:"+policy}];if(p.reference_price!=null){nodes.push({id:"price:"+pid,type:"ReferencePrice",label:`GBP ${p.reference_price.toFixed(2)}`});edges.push({source:pid,relation:"HAS_HISTORICAL_PRICE",target:"price:"+pid});}return {nodes,edges,live_stock:"unknown",live_delivery:"unknown",valid_time:p.last_seen};}
export function createPreview(catalog,recommendations){
 const retrieve=createIndex(catalog.products),products=new Map(catalog.products.map(p=>[p.id,p])),decisions=new Map(),actions=new Map();let sequence=0;
 function decide(body){
  const {req,q,questions}=requestQuery(body),d={status:"clarify",questions,results:[],blocked:[],policy_version:policy,model_version:model,constraints:req,candidate_count:0,created_at:new Date().toISOString(),decision_id:"preview-"+(++sequence),query:req.query};
  if(questions.length||!norm(q)) {if(!questions.length)d.questions=["Which product are you looking for?"];}
  else {const list=retrieve(q);d.candidate_count=list.length;for(const x of list){const p=x.product,f=constraints(p,req),item={...x,constraints:f,evidence:evidence(p)};if(f.some(v=>v.status!=="pass")){d.blocked.push(item);continue;}item.rank_score=x.relevance*(req.ranking==="outcome"?1-Math.min(.10,Math.max(0,p.cancellation_proxy||0)*.10):1);item.ranking_reason=req.ranking==="outcome"?"Relevance first; bounded historical cancellation-proxy adjustment (no causal claim).":"Hybrid lexical and subword retrieval.";d.results.push(item);}d.results.sort((a,b)=>b.rank_score-a.rank_score||b.relevance-a.relevance||a.product.id.localeCompare(b.product.id));d.status=d.results.length?"ok":d.blocked.length?"blocked":"no_results";d.results=d.results.slice(0,10);d.blocked=d.blocked.slice(0,10);}
  decisions.set(d.decision_id,d);if(decisions.size>100)decisions.delete(decisions.keys().next().value);return d;
 }
 return {request(path,method="GET",body){
  if(path==="manifest")return {...catalog.manifest,product_count:products.size,mode:"browser research preview",ledger:"Session memory only; no queries are transmitted or persisted",model_version:model};
  if(path==="metrics")return {decisions:decisions.size,actions:actions.size,events:0};
  if(path==="search"&&method==="POST")return decide(body);
  if(path==="decisions")return [...decisions.values()].reverse().map(d=>({decision_id:d.decision_id,query:d.query,status:d.status,result_count:d.results.length,created_at:d.created_at}));
  if(path.startsWith("decisions/")){const d=decisions.get(decodeURIComponent(path.split("/")[1]));if(!d)throw Error("Unknown preview decision");return d;}
  if(path.startsWith("recommendations/")){const id=decodeURIComponent(path.split("/")[1]);if(!products.has(id))throw Error("Unknown product");return {results:(recommendations.neighbors[id]||[]).filter(x=>products.has(x.product_id)).slice(0,5).map(x=>({product:products.get(x.product_id),score:x.score,joint_baskets:x.joint_baskets})),manifest:recommendations.manifest};}
  if(path==="actions"&&method==="POST"){const d=decisions.get(body.decision_id),p=d?.results.find(x=>x.product.id===body.product_id);if(!d)throw Error("Unknown decision");const prev=actions.get(body.idempotency_key);if(prev){if(prev.body!==JSON.stringify(body))throw Error("Idempotency conflict");return prev.response;}const allowed=body.action==="explain"&&Boolean(p);const response={state:allowed?"explained":"blocked",reason:allowed?p.ranking_reason:"No live merchant connector or authorization; no external side effect.",external_effect:false,policy_version:policy};actions.set(body.idempotency_key,{body:JSON.stringify(body),response});if(actions.size>1000)actions.delete(actions.keys().next().value);return response;}
  throw Error("Not supported in the browser research preview.");
 }};
}
export {norm,createIndex};
