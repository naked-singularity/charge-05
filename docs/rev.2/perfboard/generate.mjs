// Node.js; run from this directory or repo root.
import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
function solve(L){
const assert=(v,m)=>{if(!v)throw Error(m)}, key=p=>p.x+","+p.y,dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y), pins=L.parts.flatMap(c=>c.pins.map(p=>({...p,ref:c.ref,key:c.ref+"."+p.pin}))),occ=new Map();
const bodyOverlap=(a,b)=>a[0]<b[0]+b[2]&&a[0]+a[2]>b[0]&&a[1]<b[1]+b[3]&&a[1]+a[3]>b[1];
for(const c of L.parts){const [x,y,w,h]=c.body;assert(x>=-.5&&y>=-.5&&x+w<=L.cols-.5&&y+h<=L.rows-.5,"body outside "+c.ref)}
for(let i=0;i<L.parts.length;i++)for(let j=i+1;j<L.parts.length;j++)assert(!bodyOverlap(L.parts[i].body,L.parts[j].body),"body collision "+L.parts[i].ref+" "+L.parts[j].ref);
for(const p of pins){assert(Number.isInteger(p.x)&&Number.isInteger(p.y)&&p.x>=0&&p.x<L.cols&&p.y>=0&&p.y<L.rows,"pin outside "+p.key);assert(!occ.has(key(p)),"pad collision "+p.key);occ.set(key(p),p);for(const c of L.parts){if(c.ref===p.ref)continue;let [x,y,w,h]=c.body;assert(!(p.x>x&&p.x<x+w&&p.y>y&&p.y<y+h),"pin under other body "+p.key+" "+c.ref)}}
const groups={};for(const p of pins)(groups[p.net]??=[]).push(p);
const palette=["#1468a3","#9d4cbd","#008879","#d57c19","#455aa0","#b14b79","#4e871c","#a55a32","#197a83","#7f62a8","#a52f42","#56647a"];
const colors={GND:"#343e4c",VDD5:"#c52b36",VIN_OR:"#b35c15",PSU_AUX:"#d18419",BAT_AUX:"#ad584a"};
let ix=0;for(const n of Object.keys(groups).sort())if(!colors[n])colors[n]=palette[ix++%palette.length];
const wires=[];let seq=0;
for(const [n,pp] of Object.entries(groups).sort(([a],[b])=>a.localeCompare(b))){
let used=new Set([0]),deg=pp.map(()=>0);
while(used.size<pp.length){let best=null;for(const i of used)for(let j=0;j<pp.length;j++)if(!used.has(j)){
// prefer a short branch, penalize stacking >2 wires at component pads
const cost=dist(pp[i],pp[j])+(deg[i]>=2?3:0)+(deg[i]>=3?1000:0);
if(!best||cost<best.cost)best={i,j,cost};}
const {i,j}=best;used.add(j);deg[i]++;deg[j]++;wires.push({id:"W"+String(++seq).padStart(3,"0"),net:n,from:pp[i].key,to:pp[j].key,a:[pp[i].x,pp[i].y],b:[pp[j].x,pp[j].y],lengthMm:Math.round(dist(pp[i],pp[j])*L.pitch*10)/10,side:"bottom",kind:"insulated-wire",color:colors[n]})}
}
const graph=new Map(pins.map(p=>[p.key,new Set()]));
for(const w of wires){assert(graph.has(w.from)&&graph.has(w.to),"unknown endpoint");assert(occ.get(w.a.join(",")).net===w.net&&occ.get(w.b.join(",")).net===w.net,"wrong net "+w.id);graph.get(w.from).add(w.to);graph.get(w.to).add(w.from)}
for(const [n,pp]of Object.entries(groups)){let visited=new Set([pp[0].key]),queue=[pp[0].key];while(queue.length){for(const q of graph.get(queue.shift()))if(!visited.has(q)){visited.add(q);queue.push(q)}}assert(visited.size===pp.length&&pp.every(p=>visited.has(p.key)),"connectivity "+n)}
assert(wires.length===pins.length-Object.keys(groups).length,"tree count");
const maxDegree=Math.max(...[...graph.values()].map(s=>s.size));
return {pins,wires,colors,stats:{parts:L.parts.length,pins:pins.length,nets:Object.keys(groups).length,wires:wires.length,maxWiresPerPad:maxDegree,totalStraightMm:Math.round(wires.reduce((s,w)=>s+w.lengthMm,0)),external:L.external.length}}
}
function render(L,side="top",filter="ALL",selected=""){
const S=solve(L),s=30,margin=62,W=margin*2+(L.cols-1)*s,H=margin*2+(L.rows-1)*s+50,mirror=side==="bottom",X=x=>margin+(mirror?L.cols-1-x:x)*s,Y=y=>margin+y*s;
const esc=v=>String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;"),out=[`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><rect width="${W}" height="${H}" fill="#fff"/><g font-family="Arial,sans-serif"><text x="20" y="25" font-size="19" font-weight="bold" fill="#24394a">CHARGE-05 REV.2 — ${mirror?"BOTTOM / MIRRORED":"TOP / COMPONENT SIDE"} — PROVISIONAL</text><rect x="${margin-s/2}" y="${margin-s/2}" width="${L.cols*s}" height="${L.rows*s}" rx="7" fill="${mirror?"#eaf0ed":"#eff4e9"}" stroke="#6c8573" stroke-width="1.5"/>`];
for(let x=0;x<L.cols;x++){out.push(`<text x="${X(x)}" y="${margin-22}" text-anchor="middle" font-size="11" fill="#475569">${String(x+1).padStart(2,"0")}</text>`);for(let y=0;y<L.rows;y++)out.push(`<circle cx="${X(x)}" cy="${Y(y)}" r="8.4" fill="#b78b42" fill-opacity=".35" stroke="#92774e" stroke-width=".5"/><circle cx="${X(x)}" cy="${Y(y)}" r="3.7" fill="#fff" stroke="#829184" stroke-width=".5"/>`)}
for(let y=0;y<L.rows;y++)out.push(`<text x="${margin-23}" y="${Y(y)+4}" text-anchor="end" font-size="12" fill="#475569">${String.fromCharCode(65+y)}</text>`);
if(!mirror){for(const z of L.zones){out.push(`<rect x="${X(z.x-.45)}" y="${Y(z.y-.45)}" width="${z.w*s}" height="${z.h*s}" fill="none" stroke="#547885" stroke-opacity=".65" stroke-dasharray="7 5"/><text x="${X(z.x)}" y="${Y(z.y)+12}" font-size="11" font-weight="bold" fill="#547885">${esc(z.name)}</text>`)}}
if(mirror){for(const w of S.wires){let active=filter==="ALL"||filter===w.net;out.push(`<g opacity="${active?1:.09}"><title>${esc(w.id+" "+w.net+" "+w.from+" — "+w.to)}</title><path d="M${X(w.a[0])} ${Y(w.a[1])} L${X(w.b[0])} ${Y(w.b[1])}" stroke="white" stroke-width="5.7" stroke-linecap="round"/><path d="M${X(w.a[0])} ${Y(w.a[1])} L${X(w.b[0])} ${Y(w.b[1])}" stroke="${w.color}" stroke-width="3.5" stroke-linecap="round"/></g>`)}}
for(const c of L.parts){let [x,y,w,h]=c.body,px=mirror?X(x+w):X(x),py=Y(y),active=filter==="ALL"||c.pins.some(p=>p.net===filter),color=c.status==="DNP"?"#a6aeb3":c.block==="FB"?"#e8c68b":c.kind==="adapter"?"#90b9c9":c.kind==="header"?"#c5c9cb":"#f4e3bc";
if(!mirror){out.push(`<g data-ref="${esc(c.ref)}" opacity="${active?1:.2}" style="cursor:pointer"><title>${esc(c.ref+" "+c.value+" — "+c.note)}</title><rect x="${px}" y="${py}" width="${w*s}" height="${h*s}" rx="3" fill="${color}" fill-opacity=".88" stroke="${selected===c.ref?"#1666c2":"#53636e"}" stroke-width="${selected===c.ref?3:1.3}" ${c.status==="DNP"?'stroke-dasharray="4 3"':""}/>`);
if(c.kind==="axial"||c.kind==="diode"){const p=c.pins;out.push(`<path d="M${X(p[0].x)} ${Y(p[0].y)} H${px} M${px+w*s} ${Y(p[1].y)} H${X(p[1].x)}" stroke="#5c6870" stroke-width="2"/>`);if(c.kind==="diode")out.push(`<path d="M${px+w*s-6} ${py+1} V${py+h*s-1}" stroke="#526071" stroke-width="4"/>`)}
out.push(`<text x="${px+w*s/2}" y="${py+h*s/2+4}" text-anchor="middle" font-size="${c.kind==="adapter"?13:10.5}" font-weight="bold" fill="#1c303f">${esc(c.ref)}${c.status==="DNP"?" DNP":""}</text></g>`)}
for(const p of c.pins){const active=filter==="ALL"||filter===p.net;out.push(`<g data-ref="${esc(c.ref)}" opacity="${active?1:.15}" style="cursor:pointer"><title>${esc(c.ref+"."+p.pin+" "+p.net+" "+(p.x+1)+String.fromCharCode(65+p.y))}</title><circle cx="${X(p.x)}" cy="${Y(p.y)}" r="6.3" fill="${S.colors[p.net]}" stroke="white" stroke-width="1.2"/><circle cx="${X(p.x)}" cy="${Y(p.y)}" r="2" fill="white"/>`);if(!mirror&&(c.kind==="adapter"||c.kind==="header"||c.kind==="trim"||c.kind==="to220"))out.push(`<text x="${X(p.x)}" y="${Y(p.y)+14}" font-size="9" fill="#182b3a" text-anchor="middle">${esc(p.pin)}</text>`);out.push("</g>")}}
out.push(`<text x="20" y="${H-32}" font-size="12" fill="#475569">2.54 mm pitch | ${L.cols} × ${L.rows} holes | ${mirror?"Only endpoints are soldered; insulated wire crossings are NOT connections.":"Pin geometry and body sizes must be checked against actual components."}</text><text x="20" y="${H-13}" font-size="12" fill="#a15b12">FB baseline / no battery connection release / use pin and wire tables for assembly.</text></g></svg>`);
return out.join("\n")
}
const dir=path.dirname(fileURLToPath(import.meta.url));const L=JSON.parse(fs.readFileSync(path.join(dir,'layout.json'),'utf8'));const S=solve(L);const src=JSON.parse(fs.readFileSync(path.join(dir,'../rev2-draft-netlist.json'),'utf8'));const board=src.components.filter(c=>/board|zone/.test(c.placement));if(board.length!==L.parts.length)throw Error('scope');for(const c of board){const p=L.parts.find(q=>q.ref===c.ref);if(!p||JSON.stringify(p.pins.map(({pin,net})=>({pin,net})))!==JSON.stringify(c.pins))throw Error('netlist mismatch '+c.ref)}
const coord=p=>`${String(p.x+1).padStart(2,"0")}${String.fromCharCode(65+p.y)}`;const csv=rows=>rows.map(row=>row.map(x=>'"'+String(x??"").replace(/"/g,'""')+'"').join(",")).join("\n")+"\n";
fs.writeFileSync(path.join(dir,'top.svg'),render(L));fs.writeFileSync(path.join(dir,'bottom.svg'),render(L,'bottom'));fs.writeFileSync(path.join(dir,'pins.csv'),csv([['Ref','Pin','Net','Top coordinate','x0','y0','Status'],...S.pins.map(p=>[p.ref,p.pin,p.net,coord(p),p.x,p.y,L.parts.find(c=>c.ref===p.ref).status])]));fs.writeFileSync(path.join(dir,'wires.csv'),csv([['Wire','Net','From','From coordinate','To','To coordinate','Straight mm (no slack)','Side','Type'],...S.wires.map(w=>[w.id,w.net,w.from,coord({x:w.a[0],y:w.a[1]}),w.to,coord({x:w.b[0],y:w.b[1]}),w.lengthMm,w.side,w.kind])]));fs.writeFileSync(path.join(dir,'external.csv'),csv([['External ref','Value','Placement','Pin','Net','Board endpoints (if any)'],...L.external.flatMap(c=>c.pins.map(p=>[c.ref,c.value,c.placement,p.pin,p.net,S.pins.filter(q=>q.net===p.net).map(q=>q.key+' '+coord(q)).join('; ')]))]));console.log(S.stats);
