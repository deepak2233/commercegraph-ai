// Canvas-based, accessible alternative controls are rendered in the UI module.
const colors={product:"#aa9af9",token:"#68d7c2",related:"#77aaf5",evidence:"#f0bd7a"};
const shorten=(str,n=23)=>str.length>n?str.slice(0,n-1)+"…":str;
const labelOf=s=>String(s).replace(/_/g," ").replace(/^(product|term|title|price):/,"");
export function neighborhood(item,related){
 const p=item.product,root={id:"product:"+p.id,label:p.title,short:"SKU "+p.id,kind:"product",description:"Historical product identity. Not a live offer.",sku:p.id,x:400,y:155};
 const ns=[root],links=[],seen=new Set([root.id]);const add=(n,rel)=>{if(seen.has(n.id))return;seen.add(n.id);ns.push(n);links.push({from:root.id,to:n.id,label:rel});};
 const tokens=(item.evidence||[]).filter(f=>f.predicate==="TITLE_TOKEN").slice(0,4);
 tokens.forEach((f,i)=>add({id:f.object,label:labelOf(f.object),short:labelOf(f.object),kind:"token",description:"Observed historical title token. Not a verified product attribute.",x:120,y:tokens.length===1?155:64+i*58},"title token"));
 const rels=related.slice(0,4);
 const seed=(item.evidence||[]).find(f=>f.predicate==="CO_PURCHASED_WITH"&&f.subject!==root.id);
 if(seed){const sku=labelOf(seed.subject);add({id:seed.subject,label:"Seed SKU "+sku,short:"Seed "+sku,kind:"related",description:"The original product with a historical shared-basket relationship.",sku,x:650,y:50},"shared baskets");}
 rels.forEach((r,i)=>add({id:"product:"+r.product.id,label:r.product.title,short:"SKU "+r.product.id,kind:"related",description:r.joint_baskets+" shared training-period baskets. Association is not compatibility.",sku:r.product.id,x:680,y:(seed?105:65)+i*(seed?49:58)},"shared baskets"));
 add({id:"source:uci",label:"UCI Online Retail II",short:"UCI source",kind:"evidence",description:"Licensed historical retail research dataset (CC BY 4.0).",x:300,y:55},"catalog source");
 if(p.reference_price!=null)add({id:"price:"+p.id,label:"Historical reference "+p.currency+" "+Number(p.reference_price).toFixed(2),short:"£"+Number(p.reference_price).toFixed(2)+" reference",kind:"evidence",description:"Median historical positive transaction unit price. Not a current offer.",x:500,y:245},"price evidence");
 return {nodes:ns,links};
}
export function network(canvas,onSelect){
 const ctx=canvas.getContext("2d");let graph={nodes:[],links:[]},chosen=null,zoom=1,pan={x:0,y:0},drag=null,projected=[],size={w:1,h:1};
 function draw(){
  const box=canvas.getBoundingClientRect();if(box.width<1||box.height<1)return;const dpr=Math.min(devicePixelRatio||1,2);if(canvas.width!==Math.round(box.width*dpr)||canvas.height!==Math.round(box.height*dpr)){canvas.width=Math.round(box.width*dpr);canvas.height=Math.round(box.height*dpr);}size={w:box.width,h:box.height};ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,size.w,size.h);
  ctx.fillStyle="#29374c";for(let x=12;x<size.w;x+=22)for(let y=11;y<size.h;y+=22){ctx.beginPath();ctx.arc(x,y,.7,0,Math.PI*2);ctx.fill();}
  const scale=Math.min(size.w/800,size.h/330)*zoom,ox=size.w/2-400*scale+pan.x,oy=size.h/2-155*scale+pan.y;
  projected=graph.nodes.map(n=>({...n,sx:n.x*scale+ox,sy:n.y*scale+oy,r:(n.kind==="product"?26:n.kind==="related"?14:11)*Math.max(.8,Math.min(1.45,scale))}));
  const map=new Map(projected.map(n=>[n.id,n]));
  ctx.font="10px system-ui";ctx.textAlign="center";ctx.textBaseline="middle";
  for(const edge of graph.links){const a=map.get(edge.from),b=map.get(edge.to);if(!a||!b)continue;ctx.strokeStyle=chosen===b.id?"#b7c7ea":"#536681";ctx.lineWidth=chosen===b.id?1.8:1;ctx.beginPath();ctx.moveTo(a.sx,a.sy);ctx.lineTo(b.sx,b.sy);ctx.stroke();}
  for(const n of projected){
   const color=colors[n.kind];if(n.kind==="product"||chosen===n.id){ctx.fillStyle=color+"23";ctx.beginPath();ctx.arc(n.sx,n.sy,n.r+7,0,Math.PI*2);ctx.fill();}
   ctx.fillStyle=color+"40";ctx.strokeStyle=color;ctx.lineWidth=chosen===n.id?2.5:1.6;ctx.beginPath();ctx.arc(n.sx,n.sy,n.r,0,Math.PI*2);ctx.fill();ctx.stroke();
   ctx.fillStyle=color;ctx.font=n.kind==="product"?"bold 15px system-ui":"bold 9px system-ui";ctx.fillText(n.kind==="product"?"SKU":n.kind==="token"?"T":n.kind==="related"?"P":"E",n.sx,n.sy+.5);
   const font=n.kind==="product"?11:9;ctx.font=(n.kind==="product"?"600 ":"")+font+"px system-ui";ctx.fillStyle="#e3eaf7";const label=n.kind==="product"?n.short:shorten(n.short,Math.max(10,Math.floor(size.w/42)));ctx.fillText(label,n.sx,n.sy+n.r+12);
  }
  if(!projected.length){ctx.font="13px system-ui";ctx.fillStyle="#a6b4ca";ctx.fillText("Run discovery to explore the graph",size.w/2,size.h/2);}
 }
 const ro=new ResizeObserver(draw);ro.observe(canvas);
 function select(id,notify=true){chosen=id;draw();if(notify){const n=graph.nodes.find(x=>x.id===id);if(n)onSelect(n);}}
 canvas.addEventListener("pointerdown",e=>{canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,startX:pan.x,startY:pan.y,moved:false};});
 canvas.addEventListener("pointermove",e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.hypot(dx,dy)>4)drag.moved=true;if(drag.moved){pan={x:drag.startX+dx,y:drag.startY+dy};draw();}});
 canvas.addEventListener("pointerup",e=>{if(!drag)return;const moved=drag.moved;drag=null;if(moved)return;const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;const n=[...projected].reverse().find(n=>Math.hypot(n.sx-x,n.sy-y)<n.r+10);if(n)select(n.id);});
 canvas.addEventListener("pointercancel",()=>{drag=null;});
 canvas.addEventListener("wheel",e=>{if(!e.ctrlKey&&!e.metaKey)return;e.preventDefault();zoom=Math.min(2.5,Math.max(.65,zoom*(e.deltaY<0?1.1:.9)));draw();},{passive:false});
 canvas.addEventListener("keydown",e=>{if(e.key==="+"||e.key==="="){e.preventDefault();changeZoom(1.15);}else if(e.key==="-"){e.preventDefault();changeZoom(.87);}else if(e.key==="Escape"){fit();}else if(e.key==="ArrowRight"||e.key==="ArrowLeft"){e.preventDefault();const i=graph.nodes.findIndex(n=>n.id===chosen);const n=graph.nodes[(i+(e.key==="ArrowRight"?1:-1)+graph.nodes.length)%graph.nodes.length];if(n)select(n.id);}});
 function changeZoom(f){zoom=Math.min(2.5,Math.max(.65,zoom*f));draw();}
 function fit(){zoom=1;pan={x:0,y:0};draw();}
 return {set(g){graph=g;chosen=g.nodes[0]?.id;fit();if(g.nodes[0])onSelect(g.nodes[0]);},select,zoom:changeZoom,fit,draw};
}
export function timelineChart(canvas,onSelect){
 const ctx=canvas.getContext("2d");let rows=[],selected=0,points=[];
 function draw(){const b=canvas.getBoundingClientRect();if(b.width<1||b.height<1)return;const dpr=Math.min(devicePixelRatio||1,2);canvas.width=Math.round(b.width*dpr);canvas.height=Math.round(b.height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);const w=b.width,h=b.height;ctx.clearRect(0,0,w,h);ctx.font="10px system-ui";ctx.fillStyle="#78849a";ctx.textAlign="center";if(!rows.length){points=[];ctx.fillText("No dated observations for this SKU",w/2,h/2);return;}
 const left=40,right=w-12,top=10,bottom=h-27,lo=0,hi=Math.max(.5,...rows.map(r=>r.max_gbp))*1.08;
 const x=i=>rows.length===1?(left+right)/2:left+i*(right-left)/(rows.length-1),y=v=>bottom-(v-lo)/(hi-lo)*(bottom-top);
 for(let k=0;k<=4;k++){const value=hi*k/4,yy=y(value);ctx.strokeStyle="#e6eaf2";ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(left,yy);ctx.lineTo(right,yy);ctx.stroke();ctx.fillStyle="#78849a";ctx.textAlign="right";ctx.fillText("£"+value.toFixed(1),left-6,yy+3);}
 ctx.beginPath();rows.forEach((r,i)=>i?ctx.lineTo(x(i),y(r.max_gbp)):ctx.moveTo(x(i),y(r.max_gbp)));for(let i=rows.length-1;i>=0;i--)ctx.lineTo(x(i),y(rows[i].min_gbp));ctx.closePath();ctx.fillStyle="#6251c81d";ctx.fill();
 ctx.beginPath();rows.forEach((r,i)=>i?ctx.lineTo(x(i),y(r.median_gbp)):ctx.moveTo(x(i),y(r.median_gbp)));ctx.lineWidth=2;ctx.strokeStyle="#6251c8";ctx.stroke();
 points=rows.map((r,i)=>({x:x(i),y:y(r.median_gbp),idx:i}));const p=points[Math.min(selected,points.length-1)];if(p){ctx.strokeStyle="#bcb1f3";ctx.beginPath();ctx.moveTo(p.x,top);ctx.lineTo(p.x,bottom);ctx.stroke();ctx.fillStyle="#6251c8";ctx.beginPath();ctx.arc(p.x,p.y,4.5,0,Math.PI*2);ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=2;ctx.stroke();}
 ctx.fillStyle="#78849a";ctx.textAlign="center";const ticks=[...new Set([0,Math.floor((rows.length-1)/2),rows.length-1])];ticks.forEach(i=>{ctx.textAlign=rows.length===1?"center":i===0?"left":i===rows.length-1?"right":"center";ctx.fillText(rows[i].month,x(i),h-8);});}
 const ro=new ResizeObserver(draw);ro.observe(canvas);
 function hit(e){if(!points.length)return;const rect=canvas.getBoundingClientRect(),px=e.clientX-rect.left;const p=points.reduce((a,b)=>Math.abs(b.x-px)<Math.abs(a.x-px)?b:a);onSelect(p.idx);}
 canvas.addEventListener("pointermove",e=>{if(e.pointerType==="mouse")hit(e);});canvas.addEventListener("click",hit);
 return {set(r,i){rows=r;selected=i;draw();},select(i){selected=i;draw();},draw};
}
