import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
function build(L,src){
const W=L.cols,H=L.rows,N=W*H,ix=(x,y)=>y*W+x,xy=i=>[i%W,Math.floor(i/W)],key=p=>p.join(","),ok=(v,m)=>{if(!v)throw Error(m)},adj=i=>{let [x,y]=xy(i);return [x?i-1:-1,x<W-1?i+1:-1,y?i-W:-1,y<H-1?i+W:-1].filter(i=>i>=0)};
const pins=L.parts.flatMap(c=>c.pins.map(p=>({...p,ref:c.ref,key:c.ref+"."+p.pin,i:ix(p.x,p.y)}))),by=new Map(pins.map(p=>[p.key,p])),groups={},occ=new Map();
for(const p of pins){ok(!occ.has(p.i),"pad collision");occ.set(p.i,p.net);(groups[p.net]??=[]).push(p)}
const expected=src.components.filter(c=>/board|zone/.test(c.placement));ok(expected.length===L.parts.length,"scope");for(const c of expected)ok(JSON.stringify(L.parts.find(q=>q.ref===c.ref).pins.map(({pin,net})=>({pin,net})))===JSON.stringify(c.pins),"pin mapping");
const body=new Set();for(const c of L.parts)if(c.status!=="DNP"){let [x,y,w,h]=c.body;for(let i=0;i<N;i++){let [a,b]=xy(i);if(a>x&&a<x+w&&b>y&&b<y+h)body.add(i)}}
const colors={GND:"#8da6b9",VDD5:"#f05b65",VIN_OR:"#f0ad42",PSU_AUX:"#d6a54b",BAT_AUX:"#be8a60",V_PSU_ADC:"#27cbd1",V_BAT_ADC:"#5ba9f7",I_ACS_ADC:"#79ce8d",NTC:"#bd89ef",FB_PWM:"#f5c04a",V_CMD:"#d58df1",ADJ:"#fa8ca8",FB_GATE:"#f1a35e",FB_DRAIN:"#b7a0ed",FB_LIMIT:"#e1b5f4",FB_OP_OUT:"#55d2ca",FB_UNUSED_OUT:"#9fb1c0",UART_TX:"#aad26c",UART_RX:"#65c69c",UPDI:"#c5a7fa",I2C_SDA:"#78aeff",I2C_SCL:"#9ddaf8",CHARGE_EN:"#e8b1ab",HW_FAULT:"#f77a93",ACS_RAW:"#9bdc60"};
function run(order){
const contacts=new Map(occ),copper=new Map(),wireUse={top:new Map(),bottom:new Map()},routes=[],par=new Map();
const root=i=>{if(!par.has(i))par.set(i,i);while(par.get(i)!==i){par.set(i,par.get(par.get(i)));i=par.get(i)}return i},union=(a,b)=>par.set(root(b),root(a));
function add(net,kind,p,note=""){
const tr=kind==="track"||kind==="bus",side=kind==="top-jumper"?"top":"bottom";
for(let j=0;j<p.length;j++){const i=p[j];ok(i>=0&&i<N&&(!j||adj(p[j-1]).includes(i)),"path");
if(tr||j===0||j===p.length-1){ok(!contacts.has(i)||contacts.get(i)===net,"foreign contact "+net+" "+xy(i));contacts.set(i,net);union(p[0],i)}
if(tr){ok(!copper.has(i)||copper.get(i)===net,"copper overlap");copper.set(i,net)}else wireUse[side].set(i,(wireUse[side].get(i)||0)+1)}
routes.push({net,kind,side,path:p.map(xy),note});
}
function straight(a,b){let p=[a];while(a!==b){let [x,y]=xy(a),[u,v]=xy(b);ok(x===u||y===v,"seed diagonal");a+=x===u?Math.sign(v-y)*W:Math.sign(u-x);p.push(a)}return p}
function seed(n,q,note,kind="track"){let p=q.map(v=>ix(...v)),path=[p[0]];for(let i=1;i<p.length;i++)path.push(...straight(p[i-1],p[i]).slice(1));add(n,kind,path,note)}
for(const b of L.rails){let p=b.taps.map(k=>by.get(k));seed(b.net,[[p[0].x,p[0].y],[p.at(-1).x,p.at(-1).y]],b.id,"bus")}
seed("VDD5",[[23,4],[23,5],[32,5]],"Interface 5V trunk","bus");
seed("VIN_OR",[[5,4],[7,4],[7,6],[5,6],[5,7]],"OR cathodes","bus");seed("VIN_OR",[[7,4],[8,4]],"U1 IN");
seed("VDD5",[[30,15],[32,15]],"U4 bypass");seed("GND",[[26,18],[30,18]],"LM258 return");seed("FB_UNUSED_OUT",[[30,16],[30,17]],"LM258B follower");seed("FB_DRAIN",[[30,24],[31,24]],"RV1 wiper");seed("V_CMD",[[25,10],[27,10],[27,13],[30,13],[30,12]],"PWM filter");seed("V_CMD",[[30,12],[30,11],[32,11],[32,10]],"C11");seed("FB_GATE",[[26,20],[26,21],[29,21]],"Gate");seed("I_ACS_ADC",[[8,20],[10,20]],"ACS filter");seed("NTC",[[8,24],[10,24]],"NTC filter");
function search(net,starts,goals,kind,relax=false){
const tr=kind==="track",side=kind==="top-jumper"?"top":"bottom",goal=new Set(goals),start=new Set(starts),D=new Float64Array(N*5).fill(Infinity),prev=new Int32Array(N*5).fill(-1),heap=[];
function push(a){let i=heap.length;heap.push(a);while(i){let j=(i-1)>>1;if(heap[j][0]<=a[0])break;heap[i]=heap[j];i=j}heap[i]=a}
function pop(){const a=heap[0],v=heap.pop();if(heap.length){let i=0;while(i*2+1<heap.length){let j=i*2+1;if(j+1<heap.length&&heap[j+1][0]<heap[j][0])j++;if(heap[j][0]>=v[0])break;heap[i]=heap[j];i=j}heap[i]=v}return a}
const heur=i=>{let [x,y]=xy(i);return Math.min(...goals.map(j=>{let [a,b]=xy(j);return Math.abs(x-a)+Math.abs(y-b)}))};
for(const i of starts){D[i*5+4]=0;push([heur(i),0,i*5+4])}
let end=-1;while(heap.length){const [_,cost,state]=pop();if(D[state]!==cost)continue;let i=Math.floor(state/5),dir=state%5;if(goal.has(i)){end=state;break}for(const j of adj(i)){let terminal=goal.has(j)||start.has(j),delta=j-i,nd=delta===1?0:delta===-1?1:delta===W?2:3;
if(tr&&contacts.has(j)&&contacts.get(j)!==net)continue;
if(!tr&&side==="top"&&!terminal&&(body.has(j)||occ.has(j)))continue;
if(!tr&&side==="bottom"&&!terminal&&occ.has(j)&&!relax)continue;
if(!tr&&!relax&&!terminal&&wireUse[side].has(j))continue;
let step=1+(dir!==4&&nd!==dir?(tr?1.3:2.2):0);
if(tr){step+=adj(j).filter(v=>contacts.has(v)&&contacts.get(v)!==net).length*.09}
else{step+=(wireUse[side].get(j)||0)*7;if(side==="bottom"&&occ.has(j)&&!terminal)step+=5;if(side==="bottom"&&copper.has(j)&&copper.get(j)!==net)step+=.7}
let s=j*5+nd,v=cost+step;if(v<D[s]){D[s]=v;prev[s]=state;push([v+heur(j),v,s])}
}}
if(end<0)return null;const p=[];for(let s=end;s>=0;s=prev[s])p.push(Math.floor(s/5));return {p:p.reverse(),cost:D[end]};
}
for(const n of order){let pp=groups[n],count=0;while(new Set(pp.map(p=>root(p.i))).size>1){ok(++count<pp.length+4,"loop "+n);let gs=new Map();const active=new Set(pp.map(p=>root(p.i)));for(const [i,net]of contacts)if(net===n&&active.has(root(i))){let k=root(i);if(!gs.has(k))gs.set(k,[]);gs.get(k).push(i)}const comps=[...gs.values()];let pair=null;for(let i=0;i<comps.length;i++)for(let j=i+1;j<comps.length;j++){let m=Infinity;for(const a of comps[i])for(const b of comps[j]){let [x,y]=xy(a),[u,v]=xy(b);m=Math.min(m,Math.abs(x-u)+Math.abs(y-v))}if(!pair||m<pair.m)pair={a:comps[i],b:comps[j],m}}
const t=search(n,pair.a,pair.b,"track"),u=search(n,pair.a,pair.b,"top-jumper"),b=search(n,pair.a,pair.b,"bottom-jumper");
let choices=[t&&{...t,kind:"track",score:t.cost},u&&{...u,kind:"top-jumper",score:u.cost+10},b&&{...b,kind:"bottom-jumper",score:b.cost+25}].filter(Boolean).sort((a,b)=>a.score-b.score);
let c=choices[0];if(!c){const f=search(n,pair.a,pair.b,"bottom-jumper",true);ok(f,"unrouted "+n);c={...f,kind:"bottom-jumper"}}
add(n,c.kind,c.p);
}}
for(const [n,pp]of Object.entries(groups))ok(new Set(pp.map(p=>root(p.i))).size===1,"open "+n);
const stats={buses:routes.filter(q=>q.kind==="bus").length,tracks:routes.filter(q=>q.kind==="track").length,top:routes.filter(q=>q.kind==="top-jumper").length,bottom:routes.filter(q=>q.kind==="bottom-jumper").length,steps:routes.reduce((s,q)=>s+q.path.length-1,0),copperHoles:copper.size};
return {routes,stats};
}
const pri=["V_PSU_ADC","V_BAT_ADC","NTC","I_ACS_ADC","ACS_RAW","FB_PWM","V_CMD","FB_GATE","FB_DRAIN","FB_LIMIT","ADJ","FB_OP_OUT","FB_UNUSED_OUT","PSU_AUX","BAT_AUX","VIN_OR","I2C_SDA","I2C_SCL","UART_TX","UART_RX","UPDI","CHARGE_EN","HW_FAULT"];
const orders=[["GND","VDD5",...pri],[...pri,"VDD5","GND"],[...pri.slice(0,16),"GND","VDD5",...pri.slice(16)],["VDD5","GND",...pri.slice().reverse()]];
let candidates=[],errors=[];for(const o of orders)try{candidates.push(run(o))}catch(e){errors.push(String(e))}
ok(candidates.length,"no routing "+errors.join(";"));candidates.sort((a,b)=>a.stats.bottom*45+a.stats.top*15+a.stats.steps-b.stats.bottom*45-b.stats.top*15-b.stats.steps);
return {...candidates[0],colors,pins,alternatives:candidates.map(q=>q.stats),errors}
}
const dir=path.dirname(fileURLToPath(import.meta.url)),L=JSON.parse(fs.readFileSync(path.join(dir,'layout.json'),'utf8')),src=JSON.parse(fs.readFileSync(path.join(dir,'../../rev2-draft-netlist.json'),'utf8'));const R=build(L,src);fs.writeFileSync(path.join(dir,'routing.json'),JSON.stringify(R,null,2)+'\n');console.log(R.stats);
