// Loopback-only development server; expose only UI and built non-test modules.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
const ROOT=path.dirname(fileURLToPath(import.meta.url));
const PORT=Number(process.env.PORT)||4173;
http.createServer((req,res)=>{
  let url;
  try {url=decodeURIComponent((req.url||"/").split("?")[0]);} catch {res.writeHead(400).end("Invalid URL");return;}
  if (!(url==="/"||url==="/index.html"||/^\/dist\/[a-z_]+\.js$/.test(url)) || url.includes(".test.")) {
    res.writeHead(404).end("Not found");return;
  }
  const target=path.join(ROOT,url==="/"?"index.html":url);
  fs.readFile(target,(error,data)=>{
    if(error){res.writeHead(404).end("Not found");return;}
    res.writeHead(200,{"Content-Type":target.endsWith(".html")?"text/html; charset=utf-8":"text/javascript; charset=utf-8","X-Content-Type-Options":"nosniff","Cache-Control":"no-store","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"});
    res.end(data);
  });
}).listen(PORT,"127.0.0.1",()=>console.log(`Serving http://localhost:${PORT}`));
