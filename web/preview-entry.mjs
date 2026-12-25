import {createPreview} from "./preview-engine.mjs";
try{
 const load=async path=>{const response=await fetch(path);if(!response.ok)throw Error("Could not load historical research artifacts.");return response.json();};
 const [catalog,recommendations]=await Promise.all([load("/data/catalog.json"),load("/data/recommendations.json")]);
 globalThis.CommerceGraphPreview=createPreview(catalog,recommendations);
 await import("./app.js");
 document.getElementById("form").requestSubmit();
}catch(e){const error=document.getElementById("error");error.hidden=false;error.textContent=e.message;document.getElementById("connection").textContent="Preview unavailable";}
