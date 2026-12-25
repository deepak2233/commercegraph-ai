import {mkdir,readFile,writeFile,copyFile,rm} from "node:fs/promises";
import {gunzipSync} from "node:zlib";
await rm("dist",{recursive:true,force:true});
await mkdir("dist/assets",{recursive:true});
await mkdir("dist/data",{recursive:true});
for(const name of ["style.css","app.js","preview-engine.mjs","preview-entry.mjs","temporal-ui.mjs","temporal-engine.mjs","graph-view.mjs","workspace.css"])await copyFile("web/"+name,"dist/assets/"+name);
const html=(await readFile("web/index.html","utf8"))
 .replace("Historical research catalog. No live merchant actions.","Browser-only research preview. No live merchant actions.")
 .replace('<label for="key">API key (optional)</label><input id="key" type="password" autocomplete="off" placeholder="Production key"><button id="connect">Connect</button>','<span class="pill">Research preview · browser only</span><input id="key" type="hidden"><button id="connect">Refresh</button>')
 .replace("Tenant-scoped ledger","Browser-session ledger")
 .replace('<script src="/assets/app.js" defer></script>','<script type="module" src="/assets/preview-entry.mjs"></script>');
await writeFile("dist/search.html",html);
const workbench=(await readFile("web/temporal.html","utf8")).replace('data-preview="false"','data-preview="true"');
await writeFile("dist/index.html",workbench);
await writeFile("dist/temporal.html",workbench);
for(const name of ["catalog","recommendations","monthly"])await writeFile("dist/data/"+name+".json",gunzipSync(await readFile("data/demo/"+name+".json.gz")));
console.log("Built static research preview with real public aggregate artifacts.");
