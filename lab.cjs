// Qubit Lab companion. Only this fixed app can submit bounded numeric jobs.
const fs=require('node:fs'), path=require('node:path'),http=require('node:http'),crypto=require('node:crypto');
const {execFile}=require('node:child_process'),run=require('node:util').promisify(execFile);
const exe=process.platform==='win32'?'blood-browser.exe':'blood-browser';
const bin=process.env.BLOOD_BROWSER||(fs.existsSync(path.join(__dirname,exe))?path.join(__dirname,exe):exe);
const html=fs.readFileSync(path.join(__dirname,'Qubit Lab.html'),'utf8');
const studio=fs.readFileSync(path.join(__dirname,'Workbench.html'),'utf8');
const engine=html.split('<script id="engine">')[1].split('</script>')[0];
const token=crypto.randomBytes(24).toString('hex');
async function blood(args){
 const {stdout}=await run(bin,args,{windowsHide:true,timeout:18000,maxBuffer:2e6});
 return stdout.trim()
}
function valid(j){
 const int=(x,max)=>Number.isInteger(x)&&x>=0&&x<=max,c=j?.c;
 return c&&int(c.n,5)&&c.n>0&&Array.isArray(c.g)&&c.g.length<=24&&c.g.every(g=>Array.isArray(g)&&g.length===3&&typeof g[0]==='string'&&['X','H','Y','Z','Rx','Ry','Rz','CX','T','S'].includes(g[0])&&int(g[1],c.n-1)&&(g[0][0]==='R'?Number.isFinite(g[2])&&Math.abs(g[2])<=360:int(g[2],360))&&(g[0]!=='CX'||(g[2]<c.n&&g[1]!==g[2])))&&int(j.shots,4096)&&j.shots>0&&int(j.seed,1000000000)&&j.seed>0&&[15,30,45,60,90].includes(j.step)&&(j.at===-1||(int(j.at,c.g.length-1)&&c.g[j.at][0].startsWith('R')))
}
async function execute(code){
 const doc='<html><body><pre id="data"></pre><script>'+engine+'\ndocument.getElementById("data").textContent=JSON.stringify('+code+');</script></body></html>';
 return JSON.parse(await blood(['text','--html',doc]))
}
async function collect(){
 const root='https://quantum.cloud.ibm.com',url=root+'/learning/en/modules';
 const res=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(12000)});
 if(!res.ok)throw Error('Index unavailable');
 const raw=await res.text();
 // Pass only allowlisted paths from the IBM module index to the experimental engine.
 const list=[...new Set(Array.from(raw.matchAll(/href=["'](\/learning\/en\/modules\/[a-z0-9-]+\/[a-z0-9-]+)["']/gi),m=>m[1]))].slice(0,60);
 if(!list.length)throw Error('Empty index');
 const links=list.map(p=>'<a href="'+root+p+'">'+p.split('/').pop().replaceAll('-',' ')+'</a>');
 const found=JSON.parse(await blood(['links','--html','<body>'+links.join(' ')+'</body>']));
 return found.filter(x=>list.some(p=>x.url===root+p)).map(x=>x.url)
}
async function checks(){
 const cases=[
  [1,[['H',0,0]],[.5,.5]], [1,[['H',0,0],['Z',0,0],['H',0,0]],[0,1]],
  [2,[['H',0,0],['CX',1,0]],[.5,0,0,.5]], [3,[['H',0,0],['CX',1,0],['CX',2,1]],[.5,0,0,0,0,0,0,.5]],
  [1,[['Ry',0,60]],[.75,.25]],[1,[['Rx',0,180]],[0,1]],
  [1,[['H',0,0],['Rz',0,180],['H',0,0]],[0,1]],
  [2,[['X',1,0],['CX',0,1]],[0,0,0,1]]
 ];
 const data=await execute('['+cases.map(([n,g])=>'evolve('+JSON.stringify({n,g})+').p').join(',')+']');
 return cases.map(([n,g,p],i)=>data[i].length===p.length&&p.every((v,k)=>Math.abs(data[i][k]-v)<1e-9))
}
let host,busy=false,auditPath='',auditPage='';
async function runAudit(r){
 const job={n:r.n,edges:r.edges,runs:r.variants.map(v=>({depth:v.depth,ns:v.ns,two:v.two,ops:v.ops.map(({q,t,ns,d})=>({q,t,ns,d}))}))};
 auditPath='/schedule-'+crypto.randomBytes(16).toString('hex');
 auditPage='<html><body><pre id="out"></pre><script>'+"// Run in Blood Browser against compiler-produced numbers on a one-use loopback page.\nfunction auditJob(job){\n var result=[],links={},i,k;\n for(i=0;i<job.edges.length;i++)links[job.edges[i].join('-')]=1;\n for(i=0;i<job.runs.length;i++){\n  var v=job.runs[i],free=[],depth=[],work=0,maxD=0,two=0,errors=[],j;\n  for(j=0;j<job.n;j++){free[j]=0;depth[j]=0}\n  for(j=0;j<v.ops.length;j++){\n   var o=v.ops[j],a=o.q[0],b=o.q.length>1?o.q[1]:a;\n   var first=Math.max(free[a],free[b]),d=Math.max(depth[a],depth[b]);\n   if(o.q.length===2){\n    two++;\n    if(!links[Math.min(a,b)+'-'+Math.max(a,b)])errors.push('Unconnected sites at op '+(j+1))\n   }\n   if(o.t+1e-8<first)errors.push('Site overlap at op '+(j+1));\n   if(Math.abs(o.t-first)>1e-8)errors.push('Start time differs at op '+(j+1));\n   if(o.d!==d)errors.push('Layer differs at op '+(j+1));\n   free[a]=free[b]=first+o.ns;\n   depth[a]=depth[b]=d+1;work=Math.max(work,free[a]);maxD=Math.max(maxD,d+1)\n  }\n  if(Math.abs(work-v.ns)>1e-8||maxD!==v.depth||two!==v.two)errors.push('Job summary differs');\n  result.push({level:i,count:v.ops.length,valid:errors.length===0,errors:errors.slice(0,5)})\n }\n return result\n}"+'\ndocument.getElementById("out").textContent=JSON.stringify(auditJob('+JSON.stringify(job)+'))</script></body></html>';
 try{
  const a=JSON.parse(await blood(auditPage.length<22000?['text','--html',auditPage]:['text','http://'+host+auditPath]));
  if(!Array.isArray(a)||a.length!==4)throw Error('Missing schedule audit');
  return a
 }finally{auditPage='';auditPath=''}
}
const app=http.createServer(async(req,res)=>{
 const send=(status,obj)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(obj))};
 if(req.headers.host!==host)return send(403,{});
 if(auditPath&&req.url===auditPath&&req.method==='GET'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'});return res.end(auditPage)}
 if(['/', '/lab','/Workbench.html','/Qubit%20Lab.html'].includes(req.url)&&req.method==='GET'){
  res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','X-Frame-Options':'DENY','Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"});
  return res.end((['/','/Workbench.html'].includes(req.url)?studio:html).replace('LOCAL_TOKEN_HERE',token))
 }
 if(req.method!=='POST'||req.headers['x-lab']!==token||req.headers.origin!=='http://'+host)return send(403,{});
 if(busy)return send(429,{error:'Wait for the current task to finish.'});
 busy=true;
 try{
  let s='';for await(const part of req){s+=part;if(s.length>250000)return send(400,{})}
  if(req.url==='/compile'){
   const spec=JSON.parse(s);
   if(!spec||typeof spec.source!=='string')return send(400,{error:'Expected an OpenQASM source string.'});
   try{
    const job=run(process.env.QUBIT_PYTHON||'python',[path.join(__dirname,'compile_circuit.py')],{windowsHide:true,timeout:90000,maxBuffer:24e6,env:{...process.env,PYTHONUTF8:'1'}});
    job.child.stdin.on('error',()=>{});
    job.child.stdin.end(JSON.stringify(spec));
    const result=JSON.parse((await job).stdout);
    if(result.variants)try{result.audit=await runAudit(result)}catch(e){result.audit=null}
    return send(result.error?422:200,result)
   }catch(e){
    console.error(e.message.slice(-300));
    return send(503,{error:e.killed?'The compiler exceeded 90 seconds. Reduce the size or complexity of the job.':'Compiler unavailable. Check Python, qiskit and qiskit-qasm3-import in the launch terminal.'})
   }
  }
  if(req.url==='/status')return send(200,await blood(['--version']));
  if(req.url==='/links')return send(200,await collect());
  if(req.url==='/checks')return send(200,await checks());
  if(!['/replay','/qiskit'].includes(req.url))return send(404,{});
  const j=JSON.parse(s);if(!valid(j))return send(400,{error:'Invalid experiment.'});
  const {c:{n,g},shots,seed,step,at}=j;
  if(req.url==='/qiskit'){
   try{
    const result=await run(process.env.QUBIT_PYTHON||'python',[path.join(__dirname,'reference.py'),JSON.stringify({n,g})],{windowsHide:true,timeout:30000,maxBuffer:2e6});
    return send(200,JSON.parse(result.stdout))
   }catch(e){console.error(e.message.slice(0,120));return send(503,{error:'Python Qiskit did not start. Install the qiskit package or set QUBIT_PYTHON to a Python interpreter that has it.'})}
  }
  return send(200,await execute('replay('+JSON.stringify({c:{n,g},shots,seed,step,at})+')'))
 }catch(e){console.error(e.message.slice(0,140));send(503,{error:req.url==='/links'?'Could not refresh IBM modules. The offline list is still available.':'Blood Browser could not complete this task. Check the CLI path and restart the lab.'})}finally{busy=false}
});
let port=47855;
app.on('error',e=>{if(e.code==='EADDRINUSE'&&port===47855){port=0;app.listen(port,'127.0.0.1')}else throw e});
app.on('listening',()=>{
 host='127.0.0.1:'+app.address().port;
 console.log('Qubit Lab is running at http://'+host+'/\nKeep this window open. Press Ctrl+C to stop.');
 if(process.argv.includes('--open')&&process.platform==='win32')execFile('rundll32.exe',['url.dll,FileProtocolHandler','http://'+host+'/'],{windowsHide:true})
});
app.listen(port,'127.0.0.1');

