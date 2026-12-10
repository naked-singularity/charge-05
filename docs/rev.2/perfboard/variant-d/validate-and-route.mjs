import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
function build(L,src){
const W=L.cols,H=L.rows,N=W*H,ix=(x,y)=>y*W+x,xy=i=>[i%W,Math.floor(i/W)],ok=(v,m)=>{if(!v)throw Error(m)},adj=i=>{let [x,y]=xy(i);return [x?i-1:-1,x<W-1?i+1:-1,y?i-W:-1,y<H-1?i+W:-1].filter(i=>i>=0)};
const pins=L.parts.flatMap(c=>c.pins.map(p=>({...p,ref:c.ref,key:c.ref+"."+p.pin,i:ix(p.x,p.y)}))),by=new Map(pins.map(p=>[p.key,p])),groups={},occ=new Map();
const mx=(L.physicalBoardMm[0]/L.pitch-(W-1))/2,my=(L.physicalBoardMm[1]/L.pitch-(H-1))/2;
for(let i=0;i<L.parts.length;i++){let a=L.parts[i],[x,y,w,h]=a.body;ok(x>=-mx&&y>=-my&&x+w<=W-1+mx&&y+h<=H-1+my,"body outside physical board "+a.ref);for(let j=i+1;j<L.parts.length;j++){let b=L.parts[j],[u,v,s,t]=b.body;ok(!(x+.035<u+s+.07&&x+w+.035>u-.035&&y+.035<v+t+.07&&y+h+.035>v-.035),"body overlap "+a.ref+" "+b.ref)}}
for(const p of pins){ok(p.x>=0&&p.x<W&&p.y>=0&&p.y<H,"out of grid");ok(!occ.has(p.i),"pad collision");occ.set(p.i,p.net);(groups[p.net]??=[]).push(p)}
const expected=src.components.filter(c=>/board|zone/.test(c.placement));ok(expected.length===L.parts.length,"scope");for(const c of expected)ok(JSON.stringify(L.parts.find(q=>q.ref===c.ref).pins.map(({pin,net})=>({pin,net})))===JSON.stringify(c.pins),"pin mapping "+c.ref);
const external=src.components.filter(c=>!/board|zone/.test(c.placement));ok(external.length===L.external.length,"external count");for(const c of external)ok(JSON.stringify(L.external.find(q=>q.ref===c.ref).pins)===JSON.stringify(c.pins),"external "+c.ref);
const body=new Set();for(const c of L.parts)if(c.status!=="DNP"){let [x,y,w,h]=c.body;for(let i=0;i<N;i++){let [a,b]=xy(i);if(a>x&&a<x+w&&b>y&&b<y+h)body.add(i)}}
const colors={GND:"#91a7b9",VDD5:"#f05b65",VIN_OR:"#f0ad42",PSU_AUX:"#d6a54b",BAT_AUX:"#be8a60",V_PSU_ADC:"#27cbd1",V_BAT_ADC:"#5ba9f7",I_ACS_ADC:"#79ce8d",NTC:"#bd89ef",FB_PWM:"#f5c04a",V_CMD:"#d58df1",ADJ:"#fa8ca8",FB_GATE:"#f1a35e",FB_DRAIN:"#b7a0ed",FB_LIMIT:"#e1b5f4",FB_OP_OUT:"#55d2ca",FB_UNUSED_OUT:"#9fb1c0",UART_TX:"#aad26c",UART_RX:"#65c69c",UPDI:"#c5a7fa",I2C_SDA:"#78aeff",I2C_SCL:"#9ddaf8",CHARGE_EN:"#e8b1ab",HW_FAULT:"#f77a93",ACS_RAW:"#9bdc60"};
function run(order,penalty){
const contacts=new Map(occ),copper=new Map(),wireUse={top:new Map(),bottom:new Map()},routes=[],par=new Map();
const root=i=>{if(!par.has(i))par.set(i,i);while(par.get(i)!==i){par.set(i,par.get(par.get(i)));i=par.get(i)}return i},union=(a,b)=>par.set(root(b),root(a));
function add(net,kind,p,note=""){
const tr=kind==="track"||kind==="bus",side=kind==="top-jumper"?"top":"bottom";
ok(p.length>=2,"short path");
for(let j=0;j<p.length;j++){const i=p[j];ok(i>=0&&i<N&&(!j||adj(p[j-1]).includes(i)),"path");
if(tr||j===0||j===p.length-1){ok(!contacts.has(i)||contacts.get(i)===net,"foreign contact "+net+" "+xy(i));contacts.set(i,net);union(p[0],i)}
if(tr){ok(!copper.has(i)||copper.get(i)===net,"copper overlap");copper.set(i,net)}else wireUse[side].set(i,(wireUse[side].get(i)||0)+1)}
routes.push({net,kind,side,path:p.map(xy),note});
}
function search(net,starts,goals,kind,relax=false){
const tr=kind==="track",side=kind==="top-jumper"?"top":"bottom",goal=new Set(goals),start=new Set(starts),D=new Float64Array(N*5).fill(Infinity),prev=new Int32Array(N*5).fill(-1),heap=[];
function push(a){let i=heap.length;heap.push(a);while(i){let j=(i-1)>>1;if(heap[j][0]<=a[0])break;heap[i]=heap[j];i=j}heap[i]=a}
function pop(){const a=heap[0],v=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let j=i*2+1;if(j+1<heap.length&&heap[j+1][0]<heap[j][0])j++;if(heap[j][0]>=v[0])break;heap[i]=heap[j];i=j}heap[i]=v}return a}
const heur=i=>{let [x,y]=xy(i);let best=1e3;for(const j of goals){let [a,b]=xy(j);best=Math.min(best,Math.abs(x-a)+Math.abs(y-b))}return best};
for(const i of starts){D[i*5+4]=0;push([heur(i),0,i*5+4])}
let end=-1;while(heap.length){const [_,cost,state]=pop();if(D[state]!==cost)continue;let i=Math.floor(state/5),dir=state%5;if(goal.has(i)){end=state;break}for(const j of adj(i)){let terminal=goal.has(j)||start.has(j),delta=j-i,nd=delta===1?0:delta===-1?1:delta===W?2:3;
if(tr&&contacts.has(j)&&contacts.get(j)!==net)continue;
if(!tr&&side==="top"&&!terminal&&(body.has(j)||occ.has(j)))continue;
if(!tr&&side==="bottom"&&!terminal&&occ.has(j)&&!relax)continue;
if(!tr&&!relax&&!terminal&&wireUse[side].has(j))continue;
let step=1+(dir!==4&&nd!==dir?(tr?1.7:2.4):0);
if(tr){step+=adj(j).filter(v=>contacts.has(v)&&contacts.get(v)!==net).length*.12}
else{step+=(wireUse[side].get(j)||0)*6;if(side==="bottom"&&occ.has(j)&&!terminal)step+=6;if(side==="bottom"&&copper.has(j)&&copper.get(j)!==net)step+=.5}
let s=j*5+nd,v=cost+step;if(v<D[s]){D[s]=v;prev[s]=state;push([v+heur(j),v,s])}
}}
if(end<0)return null;const p=[];for(let s=end;s>=0;s=prev[s])p.push(Math.floor(s/5));return {p:p.reverse(),cost:D[end]};
}
function connectPair(a,b,note=""){
const p=by.get(a),q=by.get(b);ok(p.net===q.net,"seed net");if(root(p.i)===root(q.i))return;const tr=search(p.net,[p.i],[q.i],"track"),u=search(p.net,[p.i],[q.i],"top-jumper"),v=search(p.net,[p.i],[q.i],"bottom-jumper",true);const options=[tr&&{...tr,kind:"track",score:tr.cost},u&&{...u,kind:"top-jumper",score:u.cost+6},v&&{...v,kind:"bottom-jumper",score:v.cost+10}].filter(Boolean).sort((a,b)=>a.score-b.score);ok(options.length,"local open");let c=options[0];add(p.net,c.kind==="track"&&["VDD5","GND","VIN_OR"].includes(p.net)&&c.p.length>=4?"bus":c.kind,c.p,note)
}
for(const [a,b]of [["U1.1","C1.1"],["U1.2","C1.2"],["U1.3","C2.1"],["U1.2","C2.2"],["U2.1","C4.1"],["U2.14","C4.2"],["U4.8","C12.1"],["U4.4","C12.2"],["U4.4","U4.5"],["U4.6","U4.7"],["RV1.2","RV1.3"],["U2.2","C5.1"],["U2.4","C6.1"],["U2.5","C9.1"],["U2.3","C10.1"],["R13.2","Q1.G"]])connectPair(a,b,"Local "+a+" / "+b);
for(const n of order){let pp=groups[n],count=0;while(new Set(pp.map(p=>root(p.i))).size>1){ok(++count<pp.length+4,"loop "+n);let gs=new Map();const active=new Set(pp.map(p=>root(p.i)));for(const [i,net]of contacts)if(net===n&&active.has(root(i))){let k=root(i);if(!gs.has(k))gs.set(k,[]);gs.get(k).push(i)}const comps=[...gs.values()];let pair=null;for(let i=0;i<comps.length;i++)for(let j=i+1;j<comps.length;j++){let m=Infinity;for(const a of comps[i])for(const b of comps[j]){let [x,y]=xy(a),[u,v]=xy(b);m=Math.min(m,Math.abs(x-u)+Math.abs(y-v))}if(!pair||m<pair.m)pair={a:comps[i],b:comps[j],m}}
const t=search(n,pair.a,pair.b,"track"),u=search(n,pair.a,pair.b,"top-jumper"),b=search(n,pair.a,pair.b,"bottom-jumper");
let choices=[t&&{...t,kind:"track",score:t.cost},u&&{...u,kind:"top-jumper",score:u.cost+penalty[0]},b&&{...b,kind:"bottom-jumper",score:b.cost+penalty[1]}].filter(Boolean).sort((a,b)=>a.score-b.score);
let c=choices[0];if(!c){const f=search(n,pair.a,pair.b,"bottom-jumper",true);ok(f,"unrouted "+n);c={...f,kind:"bottom-jumper"}}
add(n,c.kind==="track"&&["VDD5","GND","VIN_OR"].includes(n)&&c.p.length>=4?"bus":c.kind,c.p);
}}
for(const [n,pp]of Object.entries(groups))ok(new Set(pp.map(p=>root(p.i))).size===1,"open "+n);
const stats={buses:routes.filter(q=>q.kind==="bus").length,tracks:routes.filter(q=>q.kind==="track").length,top:routes.filter(q=>q.kind==="top-jumper").length,bottom:routes.filter(q=>q.kind==="bottom-jumper").length,steps:routes.reduce((s,q)=>s+q.path.length-1,0),copperHoles:copper.size,maxBottomWireOverlap:Math.max(0,...wireUse.bottom.values()),maxTopWireOverlap:Math.max(0,...wireUse.top.values())};
return {routes,stats};
}
const pri=["V_PSU_ADC","V_BAT_ADC","NTC","I_ACS_ADC","ACS_RAW","FB_PWM","V_CMD","FB_GATE","FB_DRAIN","FB_LIMIT","ADJ","FB_OP_OUT","FB_UNUSED_OUT","PSU_AUX","BAT_AUX","VIN_OR","I2C_SDA","I2C_SCL","UART_TX","UART_RX","UPDI","CHARGE_EN","HW_FAULT"];
const orders=[["GND","VDD5",...pri],[...pri,"VDD5","GND"],[...pri.slice(0,16),"GND","VDD5",...pri.slice(16)],["VDD5","GND",...pri.slice().reverse()],[...pri.slice(16),"VDD5","GND",...pri.slice(0,16)],["VIN_OR","GND","VDD5",...pri.filter(n=>n!=="VIN_OR")]];
let candidates=[],errors=[];for(const o of orders)for(const p of [[8,22],[14,35],[5,15]])try{candidates.push(run(o,p))}catch(e){errors.push(String(e))}
ok(candidates.length,"no routing "+errors.join(";"));const score=s=>s.bottom*29+s.top*12+s.steps+Math.max(0,s.maxBottomWireOverlap-2)*70+Math.max(0,s.maxTopWireOverlap-1)*40;candidates.sort((a,b)=>score(a.stats)-score(b.stats));
return {...candidates[0],colors,pins,alternatives:candidates.map(q=>q.stats),errors}
}
function verify(P,L){const occ=new Map(),par=new Map(),pinAt=new Map(),copper=new Map(),key=q=>q.col+","+q.row,root=i=>{if(!par.has(i))par.set(i,i);while(par.get(i)!==i){par.set(i,par.get(par.get(i)));i=par.get(i)}return i},join=(a,b)=>par.set(root(b),root(a));
for(const c of P.components){const part=L.parts.find(q=>q.ref===c.ref),n=part.pins.length;let off=c.footprintId.startsWith("adp-")?Array.from({length:n},(_,i)=>i<n/2?[0,i]:[c.ref==="U2"?6:4,n-i-1]):c.footprintId.startsWith("hdr-")||c.footprintId==="to220"?Array.from({length:n},(_,i)=>[i,0]):[[0,0],[1,0]];
for(const p of part.pins){let [x,y]=off[+p.nativePin-1];for(let i=0;i<c.rotation/90;i++)[x,y]=[-y,x];x+=c.anchor.col;y+=c.anchor.row;if(x!==p.x||y!==p.y)throw Error("native pin "+c.ref+"."+p.pin);let k=x+","+y;if(occ.has(k))throw Error("duplicate pad");occ.set(k,p.net);pinAt.set(c.ref+"."+p.nativePin,k);root(k)}}
for(const c of P.conductors){let n=P.nets.find(q=>q.id===c.netId).name,tr=c.kind.startsWith("solder-trace");for(let j=0;j<c.path.length;j++){let a=c.path[j],k=key(a);if(a.col<0||a.col>=P.board.cols||a.row<0||a.row>=P.board.rows||j&&Math.abs(a.col-c.path[j-1].col)+Math.abs(a.row-c.path[j-1].row)!==1)throw Error("path "+c.id);if(tr||j===0||j===c.path.length-1){if(occ.has(k)&&occ.get(k)!==n)throw Error("short "+c.id+" "+k);occ.set(k,n);join(key(c.path[0]),k)}if(tr){if(copper.has(k)&&copper.get(k)!==n)throw Error("copper short");copper.set(k,n)}}}
for(const n of P.nets){let ks=n.nodes.map(q=>pinAt.get(q.componentRef+"."+q.pin));if(ks.some(k=>k===undefined)||new Set(ks.map(root)).size!==1)throw Error("open "+n.name)}
return {pins:pinAt.size,nets:P.nets.length,contactHoles:occ.size,copperHoles:copper.size}}
const dir=path.dirname(fileURLToPath(import.meta.url)),L=JSON.parse(fs.readFileSync(path.join(dir,'layout.json'),'utf8')),src=JSON.parse(fs.readFileSync(path.join(dir,'../../rev2-draft-netlist.json'),'utf8'));const R=build(L,src);const P=JSON.parse(fs.readFileSync(path.join(dir,'Charge-05-Rev2-D.perf'),'utf8'));console.log(R.stats,verify(P,L));
