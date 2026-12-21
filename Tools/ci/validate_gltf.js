#!/usr/bin/env node
const fs=require("fs"), path=require("path"), cp=require("child_process");
const globalRoot=cp.execFileSync("npm",["root","-g"],{encoding:"utf8"}).trim();
const validator=require(require.resolve("gltf-validator",{paths:[globalRoot]}));
const file=process.argv[2];
if(!file||!fs.existsSync(file)){console.error("Usage: node validate_gltf.js <asset.glb>");process.exit(2);}
(async()=>{
 const bytes=fs.readFileSync(file);
 const report=await validator.validateBytes(new Uint8Array(bytes),{
  uri:file,
  externalResourceFunction:async(uri)=>new Uint8Array(fs.readFileSync(path.resolve(path.dirname(file),uri)))
 });
 console.log(JSON.stringify({asset:file,errors:report.issues.numErrors,warnings:report.issues.numWarnings,infos:report.issues.numInfos}));
 if(report.issues.numErrors>0)process.exit(1);
})().catch(e=>{console.error(e.stack||String(e));process.exit(1);});
