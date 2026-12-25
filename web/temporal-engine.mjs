// Browser-only graph projection and discovery over the actual public artifacts.
// It deliberately never produces a signed certificate or claims live inventory.
import {norm,createIndex} from "./preview-engine.mjs";
const words=s=>[...new Set(norm(String(s??"")).split(/\s+/).filter(Boolean))];
const graphPath="title_graph",relatedPath="co_purchase_graph";
const clarify=q=>({status:"clarify",questions:[q],results:[],blocked:[],candidate_count:0,retrieval_counts:{lexical:0,graph_title:0,graph_related:0,graph_only:0}});
const humanFact=(subject,predicate,object,value,evidence_class)=>({subject,predicate,object,value,evidence_class,source:"UCI Online Retail II (public aggregate)"});
export function createTemporalPreview(catalog,recs,monthly){
 const products=new Map(catalog.products.map(p=>[p.id,p])),tokenIndex=new Map(),monthlyIndex=new Map();
 let tokenFacts=0,titleFacts=0,priceFacts=0,relationFacts=0;
 for(const p of products.values()){
  titleFacts++;if(p.reference_price!=null)priceFacts++;
  for(const t of words(p.title)){tokenFacts++;if(!tokenIndex.has(t))tokenIndex.set(t,[]);tokenIndex.get(t).push(p.id);}
 }
 for(const [id,edges] of Object.entries(recs.neighbors||{})) if(products.has(id))relationFacts+=edges.filter(x=>products.has(x.product_id)).length;
 for(const r of monthly.observations){if(!products.has(r[0]))continue;if(!monthlyIndex.has(r[0]))monthlyIndex.set(r[0],[]);monthlyIndex.get(r[0]).push({month:r[1],median_gbp:r[2],positive_lines:r[3],min_gbp:r[4],max_gbp:r[5]});}
 const retrieve=createIndex(catalog.products);
 function related(id){return (recs.neighbors[id]||[]).filter(e=>products.has(e.product_id)).map(e=>({product:products.get(e.product_id),score:e.score,joint_baskets:e.joint_baskets}));}
 function search(request){
  const q=request.query.trim(),seed=request.related_to;
  if(!words(q).length&&!seed)return clarify("Enter product keywords or a related SKU.");
  if(/\b(?:under|below|maximum|budget|less than|at most|in stock|deliver\w*|compatible|fits|without|except|exclude|must|not|only|before|after|or|and)\b|[£$€₹]/i.test(q))return clarify("Enter discovery keywords only. Use the constraint controls for budget, stock or other requirements.");
  if(seed&&!products.has(seed))return clarify("That SKU is not in the historical catalog.");
  if(request.max_price!==null&&(!Number.isFinite(request.max_price)||request.max_price<0||request.max_price>1e6))return clarify("Enter a valid historical budget.");
  if(request.required_title_terms.length>10||request.required_title_terms.some(t=>words(t).length!==1))return clarify("Use up to ten individual, comma-separated title tokens.");
  const required=request.required_title_terms.map(t=>words(t)[0]),queryTokens=words(q).sort().slice(0,16),matches=new Map();
  for(const t of queryTokens)for(const sku of tokenIndex.get(t)||[]){if(!matches.has(sku))matches.set(sku,[]);matches.get(sku).push(t);}
  const graphTop=[...matches].sort((a,b)=>b[1].length-a[1].length||a[0].localeCompare(b[0])).slice(0,100),graphIds=new Set(graphTop.map(x=>x[0]));
  const lexical=new Map(q?retrieve(q).map(x=>[x.product.id,x.relevance]):[]),rel=new Map(seed?related(seed).map(e=>[e.product.id,e]):[]);
  const ids=new Set([...lexical.keys(),...graphIds,...rel.keys()]),result=[],blocked=[];
  for(const sku of ids){
   const p=products.get(sku),subject="product:"+sku,graphScore=(matches.get(sku)||[]).length/Math.max(1,queryTokens.length),lexScore=lexical.get(sku)||0,association=rel.get(sku),title=words(p.title);
   const verdicts=[{code:"catalog_identity",status:"pass",reason:"Historical catalog identity only; not a current listing."}];
   const evidence=[humanFact(subject,"HISTORICAL_TITLE","title:"+sku,{title:p.title},"historical_aggregate")];
   const found=new Set([...(matches.get(sku)||[]),...required.filter(t=>title.includes(t))]);
   for(const t of found)evidence.push(humanFact(subject,"TITLE_TOKEN","term:"+t,{token:t},"lexical_observation"));
   for(const t of required)verdicts.push({code:"title_token:"+t,status:title.includes(t)?"pass":"fail",reason:title.includes(t)?"Required token is present in the historical title.":"Required token is absent from the title."});
   for(const attr of Object.keys(request.required_attributes))verdicts.push({code:"verified_attribute:"+attr,status:"unknown",reason:"No authoritative attribute evidence. Title words do not verify material."});
   if(request.max_price!==null){const pass=p.reference_price!=null&&p.currency==="GBP"&&request.price_kind==="historical_reference";verdicts.push({code:"budget",status:!pass?"unknown":p.reference_price<=request.max_price?"pass":"fail",reason:"Historical reference-price check; not a current offer."});if(p.reference_price!=null)evidence.push(humanFact(subject,"HISTORICAL_REFERENCE_PRICE","price:"+sku,{amount:p.reference_price,currency:p.currency},"historical_aggregate"));}
   if(request.require_in_stock)verdicts.push({code:"stock",status:"unknown",reason:"No verified current inventory."});
   if(seed){verdicts.push({code:"historical_association",status:association?"pass":"fail",reason:association?"Shared historical baskets, not compatibility.":"No supported co-purchase path."});if(association)evidence.push(humanFact("product:"+seed,"CO_PURCHASED_WITH",subject,{joint_baskets:association.joint_baskets,score:association.score},"behavioral_association"));}
   const score=queryTokens.length?.75*lexScore+.25*graphScore:association?.score||0;
   const item={product:p,score,lexical_score:lexScore,graph_score:graphScore,paths:[...(lexical.has(sku)?["lexical"]:[]),...(graphIds.has(sku)?[graphPath]:[]),...(association?[relatedPath]:[])],verdicts,evidence};
   (verdicts.every(v=>v.status==="pass")?result:blocked).push(item);
  }
  const rank=(a,b)=>b.score-a.score||a.product.id.localeCompare(b.product.id);result.sort(rank);blocked.sort(rank);
  return {status:result.length?"ok":blocked.length?"blocked":"no_results",results:result.slice(0,10),blocked:blocked.slice(0,10),candidate_count:ids.size,retrieval_counts:{lexical:lexical.size,graph_title:graphIds.size,graph_related:rel.size,graph_only:[...new Set([...graphIds,...rel.keys()])].filter(id=>!lexical.has(id)).length},questions:[],constraints:request,note:"Browser projection of historical evidence; not server-signed."};
 }
 return {search,related,timeline:id=>monthlyIndex.get(id)||[],manifest:{products:products.size,count:titleFacts+priceFacts+tokenFacts+relationFacts+monthly.observations.length,monthly:monthly.manifest,catalog:catalog.manifest}};
}
