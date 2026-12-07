import {test} from "node:test";
import {strict as assert} from "node:assert";
import {spawn} from "node:child_process";
import * as http from "node:http";
import * as net from "node:net";
test("server binds loopback and denies traversal/source paths",async()=>{
  const probe=net.createServer();await new Promise<void>(resolve=>probe.listen(0,"127.0.0.1",resolve));
  const port=(probe.address() as net.AddressInfo).port;await new Promise<void>(resolve=>probe.close(()=>resolve()));
  const child=spawn(process.execPath,["serve.mjs"],{env:{...process.env,PORT:String(port)},stdio:["ignore","pipe","pipe"]});
  const request=(path:string)=>new Promise<number>((resolve,reject)=>{http.get({host:"127.0.0.1",port,path},res=>{res.resume();resolve(res.statusCode!);}).on("error",reject);});
  try {
    for(let i=0;i<50;i++){try{await request("/");break;}catch{await new Promise(resolve=>setTimeout(resolve,30));}}
    assert.equal(await request("/"),200);
    for(const path of ["/../app.py","/%2e%2e/app.py","/package.json","/src/main.ts","/dist/app.test.js","/%ZZ"]) assert.ok([400,403,404].includes(await request(path)),path);
  } finally {child.kill("SIGTERM");await new Promise<void>(resolve=>child.once("exit",()=>resolve()));}
});
