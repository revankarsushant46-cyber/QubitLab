// Exercise exactly the source ZIP and local companion entry points.
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const root=__dirname;
const localFile=name=>pathToFileURL(path.join(root,name)).href;
async function server(){
 const p=spawn(process.execPath,['lab.cjs'],{cwd:root,stdio:['ignore','pipe','pipe']});
 let out='';
 try {
  const url=await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error('Server start timeout: '+out)),10000);
   p.stdout.on('data',chunk=>{out+=chunk;const m=out.match(/http:\/\/127\.0\.0\.1:\d+/);if(m){clearTimeout(timer);resolve(m[0])}});
   p.once('error',e=>{clearTimeout(timer);reject(e)});
   p.once('exit',code=>{clearTimeout(timer);reject(Error('Server exit '+code))});
  });
  return {p,url};
 }catch(e){p.kill();throw e}
}
async function geometry(page,name,w){
 const m=await page.evaluate(()=>({cw:document.documentElement.clientWidth,sw:document.documentElement.scrollWidth,
  main:document.querySelector('main').getBoundingClientRect().toJSON(),
  padding:parseFloat(getComputedStyle(document.querySelector('main')).paddingLeft),
  color:getComputedStyle(document.querySelector('.primary')).backgroundColor}));
 assert.ok(m.sw<=m.cw+2,name+' horizontal document overflow '+JSON.stringify(m));
 assert.ok(m.main.x<=1 && m.main.width>=w-2,name+' main not full width '+JSON.stringify(m));
 assert.ok(m.padding<=29,name+' too much gutter '+JSON.stringify(m));
 assert.equal(m.color,'rgb(11, 109, 102)',name+' primary color');
}
async function main(){
 fs.mkdirSync('qa',{recursive:true});
 const browser=await chromium.launch({headless:true});
 const {p,url}=await server();
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000},deviceScaleFactor:1});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(localFile('Workbench.html'));
  await page.locator('#compare tbody tr').first().waitFor();
  assert.equal(await page.locator('#compare tbody tr').count(),4);
  await geometry(page,'compiler 1440',1440);
  await page.screenshot({path:'qa/compiler-desktop.png',fullPage:true});
  await page.locator('#routeHint button').click();
  await page.locator('.candidate-chart svg').waitFor();
  assert.ok(await page.locator('.frontier').count()>=1);
  await page.screenshot({path:'qa/placement-frontier.png'});
  await page.locator('#dialog').getByRole('button',{name:'Close',exact:true}).click();
  await page.getByRole('checkbox',{name:'Highlight critical path'}).check();
  await page.locator('#view .op').first().focus();
  await page.keyboard.press('Enter');
  assert.ok((await page.locator('#detail').textContent()).includes('Layer'));
  await page.setViewportSize({width:2560,height:1440});await page.waitForTimeout(180);
  await geometry(page,'compiler 2560',2560);
  await page.screenshot({path:'qa/compiler-wide.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(180);
  await geometry(page,'compiler mobile',390);
  await page.getByRole('button',{name:'Target',exact:true}).click();
  await page.locator('#objective').selectOption('duration');
  await page.screenshot({path:'qa/compiler-mobile.png',fullPage:true});
  await page.goto(localFile('Qubit Lab.html'));
  await page.getByText('Statevector visualizer',{exact:true}).waitFor();
  await geometry(page,'simulator mobile',390);
  await page.screenshot({path:'qa/statevector-mobile.png',fullPage:true});
  await page.setViewportSize({width:1440,height:1000});await page.waitForTimeout(160);
  await geometry(page,'simulator 1440',1440);
  await page.screenshot({path:'qa/statevector-desktop.png',fullPage:true});
  await page.getByRole('button',{name:'Edit circuit'}).click();
  await page.getByRole('button',{name:'Run shots'}).click();
  await page.locator('#toast').waitFor({state:'visible'});
  assert.ok((await page.locator('#toast').textContent()).includes('Run added to your notebook.'));
  await page.screenshot({path:'qa/circuit-desktop.png',fullPage:true});
  await page.goto(url+'/');
  await page.locator('#objective').selectOption('duration');
  const response=page.waitForResponse(r=>r.url().endsWith('/compile')&&r.request().method()==='POST',{timeout:120000});
  await page.getByRole('button',{name:'Compile',exact:true}).click();
  const res=await response;
  assert.equal(res.status(),200,await res.text());
  const output=await res.json();
  assert.equal(output.variants.length,4);
  assert.ok(output.variants.every(v=>v.valid&&v.objective==='duration'&&v.candidates.some(r=>r.pareto)));
  await page.waitForFunction(()=>document.querySelector('#routeHint').textContent.includes('Schedule time ranking'));
  await page.locator('#routeHint button').click();
  await page.getByText(/Rank: Schedule time/).waitFor();
  assert.ok(await page.locator('.candidate-winner').count()===1);
  await page.screenshot({path:'qa/compiled-duration.png'});
  await page.locator('#dialog').getByRole('button',{name:'Close',exact:true}).click();
  await page.locator('#profile').selectOption('manual');
  await page.locator('#src').fill('OPENQASM 3.0; include "stdgates.inc"; qubit[8] q; h q[0]; cx q[0],q[7]; rz(pi/7) q[3]; ry(pi/5) q[4];');
  const probeResponse=page.waitForResponse(r=>r.url().endsWith('/compile')&&r.request().method()==='POST',{timeout:120000});
  await page.getByRole('button',{name:'Compile',exact:true}).click();
  const probeResult=await probeResponse;
  assert.equal(probeResult.status(),200,await probeResult.text());
  const sampled=await probeResult.json();
  assert.equal(sampled.n,8);
  assert.ok(sampled.variants.every(v=>v.valid&&!v.full&&v.verification.probes.length===3&&v.verification.phase_alignment==='shared-zero-input'));
  await page.getByText('3 sampled inputs matched · L2',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Inspect input probes',exact:true}).click();
  await page.getByText('Complex product state',{exact:true}).waitFor();
  assert.ok((await page.locator('#dialog').textContent()).includes('not a proof of equivalence'));
  await page.screenshot({path:'qa/sample-verification.png'});
  assert.deepEqual(errors,[]);
  console.log('Verified source ZIP views at 390, 1440 and 2560 px; statevector-to-circuit/shot run; actual local Qiskit POST and calibrated duration frontier.');
 }finally{
  await browser.close();p.kill();
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
