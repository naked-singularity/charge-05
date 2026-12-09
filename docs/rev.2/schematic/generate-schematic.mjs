// Node.js, no dependencies. Source of truth: ../rev2-draft-netlist.json
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
function generate(src){
const parts=src.components,by=Object.fromEntries(parts.map(c=>[c.ref,c])),W=2240,H=1750,shape=[],svg=[],pins={},wires=[],labels=[],placed=new Set();let seq=0;
const id=()=>`gge${++seq}`, ink="#243949",brown="#8a3529",green="#147047",muted="#536b7b",esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
const add=(q)=>{shape.push(q[0]);svg.push(q[1])};
const pathSvg=(ps,c=green,w=1.6)=>`<polyline points="${ps.map(p=>p.join(",")).join(" ")}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
function txt(s,x,y,n=10,anchor="start",color=ink,mark="L",bold=false){return [`T~${mark}~${x}~${y}~0~${color}~Arial~${n}pt~${bold?"bold":"normal"}~normal~~comment~${s}~1~${anchor}~${id()}~0`,`<text x="${x}" y="${y}" font-size="${n*1.24}" text-anchor="${anchor}" fill="${color}"${bold?' font-weight="bold"':''}>${esc(s)}</text>`]}
const note=(s,x,y,n=10,c=muted,b=false)=>add(txt(s,x,y,n,"start",c,"L",b));
function rect(x,y,w,h,fill="none",c=brown){return [`R~${x}~${y}~0~0~${w}~${h}~${c}~1~0~${fill}~${id()}~0`,`<rect x="${x}" y="${y}" width="${w}" height="${h}" stroke="${c}" fill="${fill}" stroke-width="1.3"/>`]}
function panel(x,y,w,h,t,sub){add(rect(x,y,w,h,"none","#a9bbc6"));note(t,x+20,y+29,15,ink,true);note(sub,x+20,y+51,10)}
function poly(ps){return [`PL~${ps.flat().join(" ")}~${brown}~1~0~none~${id()}~0`,pathSvg(ps,brown)]}
function pin(ref,num,outer,inner,name="",visible=true){const k=`${ref}.${num}`,p=by[ref].pins.find(p=>p.pin===String(num));if(!p||pins[k])throw Error("unknown/duplicate "+k);const [x,y]=outer,[ix,iy]=inner,dx=Math.sign(x-ix),dy=Math.sign(y-iy),rot=dx===1?0:dx===-1?180:dy===1?270:90,ax=ix-dx*5,ay=iy+4-dy*5,an=dx<0?"start":dx>0?"end":"middle",nx=x-dx*9,ny=y-dy*9-5;
pins[k]={pt:outer,dir:[dx,dy],net:p.net,used:false};
return [`P~show~0~${num}~${x}~${y}~${rot}~${id()}~0^^${x}~${y}^^M ${x} ${y} L ${ix} ${iy}~${brown}^^${visible?1:0}~${ax}~${ay}~0~${name||num}~${an}~Arial~8pt^^${visible?1:0}~${nx}~${ny}~0~${num}~middle~Arial~7pt^^0~${ix}~${iy}^^0~M ${ix} ${iy} L ${ix} ${iy}`,pathSvg([outer,inner],brown)+(visible?`<text x="${ax}" y="${ay}" text-anchor="${an}" font-size="10.5" fill="${ink}">${esc(name||num)}</text><text x="${nx}" y="${ny}" font-size="8.5" text-anchor="middle" fill="${muted}">${esc(num)}</text>`:"")]}
function lib(ref,x,y,a){if(placed.has(ref))throw Error("duplicate "+ref);placed.add(ref);shape.push(`LIB~${x}~${y}~nameAlias\`Value\`Value\`${by[ref].value}~~0~${id()}#@$${a.map(q=>q[0]).join("#@$")}`);svg.push(a.map(q=>q[1]).join(""))}
function block(ref,x,y,w,h,defs,value=by[ref].value){const a=[rect(x,y,w,h,"#f7fafb"),txt(ref,x+8,y+16,10,"start",ink,"P",true),txt(value,x+8,y+31,9,"start",ink,"N")];for(const [n,side,off,name]of defs){const ix=side==="L"?x:x+w,iy=y+off;a.push(pin(ref,n,[ix+(side==="L"?-20:20),iy],[ix,iy],name))}lib(ref,x,y,a)}
function header(ref,x,y,names){block(ref,x,y,100,45+names.length*22,by[ref].pins.map((p,i)=>[p.pin,"R",45+i*22,names[i]]),"pads / header")}
function two(ref,x,y,axis="H",value=by[ref].value){const v=axis==="V",t=(a,b)=>v?[x-b,y+a]:[x+a,y+b],c=by[ref],a=[pin(ref,c.pins[0].pin,t(-40,0),t(-20,0),"",false),pin(ref,c.pins[1].pin,t(40,0),t(20,0),"",false)];const pl=ps=>a.push(poly(ps.map(q=>t(...q))));
if(ref.startsWith("C")){pl([[-20,0],[-5,0]]);pl([[-5,-12],[-5,12]]);pl([[5,-12],[5,12]]);pl([[5,0],[20,0]]);if(["C3","C11"].includes(ref)){const p=t(-12,-13);a.push(txt("+",p[0],p[1],8,"middle",brown))}}
else if(ref.startsWith("D")){pl([[-20,0],[-13,0]]);pl([[-13,-12],[12,0],[-13,12],[-13,-12]]);pl([[12,-13],[12,13]]);pl([[12,0],[20,0]])}
else if(ref==="W1"){pl([[-20,0],[20,0]]);pl([[-12,-4],[-12,4]]);pl([[12,-4],[12,4]])}
else {a.push(rect(...(v?[x-7,y-20,14,40]:[x-20,y-7,40,14])));if(ref.startsWith("F"))pl([[-20,0],[20,0]]);if(ref.startsWith("TH"))pl([[-15,15],[15,-15],[22,-15]])}
const val=value+(c.status==="DNP"?" DNP":"");a.push(txt(ref,v?x+16:x,v?y-10:y-18,10,v?"start":"middle",ink,"P",true),txt(val,v?x+16:x,v?y+5:y+22,9,v?"start":"middle",ink,"N"));lib(ref,x,y,a)}
const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
function wire(net,points){let ps=points.filter((p,i)=>!i||!eq(p,points[i-1]));if(ps.length<2)return;for(let i=1;i<ps.length;i++){let a=ps[i-1],b=ps[i];if(a[0]!==b[0]&&a[1]!==b[1])throw Error("diagonal "+net);wires.push({net,a,b})}add([`W~${ps.flat().join(" ")}~#008800~1~0~none~${id()}~0`,pathSvg(ps,green,/^(PSU_POS|BAT_POS|ACS_.*_POWER)$/.test(net)?3:1.8)])}
function label(net,p,anchor="start",ox=3,oy=-5){labels.push({net,pt:p});const [x,y]=p;add([`N~${x}~${y}~0~${green}~${net}~${id()}~${anchor}~${x+ox}~${y+oy}~Arial~8pt~0`,`<text x="${x+ox}" y="${y+oy}" font-size="10.7" text-anchor="${anchor}" fill="${green}">${esc(net)}</text>`])}
function dot(p){add([`J~${p[0]}~${p[1]}~2.5~#008800~${id()}~0`,`<circle cx="${p[0]}" cy="${p[1]}" r="3" fill="${green}"/>`])}
function at(k,n){const p=pins[k];if(!p||p.net!==n)throw Error("net mismatch "+k+" "+n);p.used=true;return p.pt}
const route=(n,...ps)=>wire(n,ps.map(p=>typeof p==="string"?at(p,n):p));
function stub(k){const p=pins[k],n=p.net,[x,y]=at(k,n),[dx,dy]=p.dir,end=[x+dx*25,y+dy*25];wire(n,[[x,y],end]);label(n,end,dx<0?"end":"start",dx<0?-3:3,dy>0?13:-5)}
note("CHARGE-05 / REV.2",35,38,24,ink,true);note("Editable schematic | 2026-12-10 | FB working baseline (ADR-0027)",35,65,12);note("NOT A BATTERY CONNECTION RELEASE",1660,38,12,"#a15c19",true);
panel(20,90,2200,310,"01  EXTERNAL POWER PATH","High-current wiring outside perfboard. F1 at battery. Inverter across BAT_POS / GND, not through ACS.");
block("PSU1",90,150,170,145,[["+","R",50,"OUT+"],["-","R",80,"OUT-"],["ADJ","R",110,"ADJ"],["RET","R",135,"RET"]],"LRS-100-12");
two("W1",430,200,"H","removable link");
block("U3",680,145,200,215,[[1,"L",55,"IP+"],[2,"L",85,"IP+"],[3,"R",55,"IP-"],[4,"R",85,"IP-"],[5,"R",115,"GND"],[6,"R",145,"FILTER"],[7,"R",175,"OUT"],[8,"R",200,"VCC"]],"ACS712 range TBD");
two("F1",1200,200,"H","DC fuse TBD");block("BAT1",1530,150,190,120,[["+","L",50,"+"],["-","L",85,"-"]],"12V battery bank");
route("PSU_POS","PSU1.+",[340,200],"W1.1");label("PSU_POS",[340,200],"start",0,-8);
route("ACS_IN_POWER","W1.2",[510,200],[610,200],"U3.1");route("ACS_IN_POWER",[610,200],[610,230],"U3.2");dot([610,200]);label("ACS_IN_POWER",[510,200],"start",0,-8);
route("ACS_OUT_POWER","U3.3",[940,200],[1040,200],"F1.1");route("ACS_OUT_POWER","U3.4",[1040,230],[1040,200]);dot([1040,200]);label("ACS_OUT_POWER",[940,200],"start",0,-8);
route("BAT_POS","F1.2",[1360,200],"BAT1.+");label("BAT_POS",[1360,200],"start",0,-8);
two("C7",1240,295,"H","100nF FILTER");two("C8",1520,330,"H","100nF VCC");note("Reuse C7/C8 if already on module.",1760,320);
panel(20,420,710,475,"02  LOGIC POWER","F2/F3 at sources. No charge current here.");
header("J_PWR",95,470,["PSU","BAT","GND"]);two("F2",400,505,"H","DC fuse TBD");two("F3",590,565,"H","DC fuse TBD");
two("D1",190,650);two("D2",190,710);block("U1",420,605,150,140,[[1,"L",45,"IN"],[2,"L",105,"GND"],[3,"R",45,"OUT"]],"LM7805");
route("VIN_OR","D1.2",[320,650],"U1.1");route("VIN_OR","D2.2",[320,710],[320,650]);dot([320,650]);label("VIN_OR",[320,650],"start",3,-9);
two("C1",140,815);two("C2",360,815);two("C3",590,815);note("D1/D2 stripes toward VIN_OR. Verify U1 marking.",40,880);
panel(750,420,650,475,"03  CONTROLLER","ADR-0021: hardware TWI, UPDI retained.");
block("U2",950,480,240,340,[[1,"L",60,"VDD"],[2,"L",100,"PA4"],[3,"L",140,"PA5"],[4,"L",180,"PA6"],[5,"L",220,"PA7"],[6,"L",260,"PB3"],[7,"L",300,"PB2"],[8,"R",60,"PB1"],[9,"R",100,"PB0"],[10,"R",140,"PA0"],[11,"R",180,"PA1"],[12,"R",220,"PA2"],[13,"R",260,"PA3"],[14,"R",300,"GND"]],"ATtiny404 SOIC-14");
two("C4",1070,860,"H","100nF at VDD");
panel(1420,420,800,475,"04  INTERFACES","5V logic; VDD_REF is not an external supply input.");
header("J_UART",1510,480,["GND","TX","RX","REF"]);header("J_UPDI",1880,480,["GND","UPDI","REF"]);
header("J_TWI",1510,645,["GND","5V","SDA","SCL"]);header("J_PROT",1880,645,["GND","REF","EN","FAULT"]);
two("R1",1700,860,"H","4.7k");two("R2",2060,860,"H","4.7k");
panel(20,915,1060,745,"05  MEASUREMENTS","Independent voltage channels, signed current, NTC on safe secondary heatsink.");
note("PSU voltage",65,995,13,ink,true);note("Battery voltage",395,995,13,ink,true);note("Temperature",725,995,13,ink,true);
for(const [upper,lower,cap,x,n]of [["R3","R4","C5",140,"V_PSU_ADC"],["R5","R6","C6",470,"V_BAT_ADC"],["R8","TH1","C10",800,"NTC"]]){
two(upper,x,1060,"V");two(lower,x,1200,"V");two(cap,x+160,1200,"V");
route(n,upper+".2",[x,1130],lower+".1");route(n,[x,1130],[x+75,1130],[x+160,1130],cap+".1");dot([x,1130]);label(n,[x+75,1130],"start",0,-7);
route("GND",lower+".2",[x,1270],[x+70,1270],[x+160,1270],cap+".2");label("GND",[x+70,1270],"start",0,14)}
note("R3 at PSU+",55,1016,9);note("R5 at BAT+",385,1016,9);note("TH1 external / insulated",715,1016,9);
header("J_SENSE",95,1320,["PSU","BAT"]);header("J_NTC",395,1320,["NTC","GND"]);header("J_ACS",95,1480,["5V","GND","OUT"]);
two("R7",530,1530,"H","1k");two("C9",720,1580,"V","100nF");
route("I_ACS_ADC","R7.2",[650,1530],[720,1530],"C9.1");label("I_ACS_ADC",[650,1530],"start",0,-8);
note("Upper sense resistors at sources.",730,1365);note("ADC = VDD; calibrated INTREF.",730,1390);note("ACS power pins in panel 01.",730,1415);
panel(1100,915,1120,745,"06  FEEDBACK ACTUATOR / BASELINE","LM258 + S72; provisional values, separate bench validation.");
two("R15",1210,1050,"V","4.7k pull-up");two("R11",1360,1120,"H","47k");two("R12",1470,1210,"V","10k");two("C11",1580,1210,"V","10uF");
route("FB_PWM","R15.2",[1210,1120],[1230,1120],"R11.1");label("FB_PWM",[1230,1120],"start",0,-7);
route("V_CMD","R11.2",[1470,1120],[1510,1120],[1580,1120],"C11.1");route("V_CMD",[1470,1120],"R12.1");dot([1470,1120]);label("V_CMD",[1510,1120],"start",0,-8);
route("GND","R12.2",[1470,1270],[1520,1270],[1580,1270],"C11.2");label("GND",[1520,1270],"start",0,14);
block("U4",1790,1000,200,270,[[2,"L",55,"A -"],[3,"L",85,"A +"],[5,"L",125,"B +"],[6,"L",155,"B -"],[1,"R",55,"A OUT"],[7,"R",155,"B OUT"],[8,"R",195,"V+"],[4,"R",235,"V-"]],"LM258DR2G");
two("R9",1200,1390,"V","6.2k R0");two("R10",1380,1330,"H","1.5k initial");
{const x=1580,y=1330;lib("RV1",x,y,[rect(x-20,y-7,40,14),pin("RV1",1,[x-40,y],[x-20,y],"",false),pin("RV1",3,[x+40,y],[x+20,y],"",false),pin("RV1",2,[x,y-40],[x,y-20],"",false),poly([[x,y-20],[x,y-7],[x-4,y-13],[x,y-7],[x+4,y-13]]),txt("RV1",x,y+24,10,"middle",ink,"P",true),txt("1k trimmer",x,y+39,9,"middle",ink,"N")])}
route("FB_LIMIT","R10.2",[1450,1330],"RV1.1");label("FB_LIMIT",[1450,1330],"start",0,-7);
route("FB_DRAIN","RV1.2",[1580,1285],[1650,1285],[1650,1330],"RV1.3");label("FB_DRAIN",[1650,1330],"start",3,-8);
{const x=1980,y=1430;lib("Q1",x,y,[pin("Q1","G",[x-40,y],[x-18,y],"",true),pin("Q1","D",[x+10,y-40],[x+10,y-20],"",true),pin("Q1","S",[x+10,y+40],[x+10,y+20],"",true),poly([[x-18,y-19],[x-18,y+19]]),poly([[x-7,y-20],[x-7,y-7]]),poly([[x-7,y-4],[x-7,y+4]]),poly([[x-7,y+7],[x-7,y+20]]),poly([[x+10,y-20],[x-7,y-20]]),poly([[x+10,y+20],[x-7,y+20]]),poly([[x+10,y+20],[x+10,y],[x-7,y],[x-1,y-4],[x-7,y],[x-1,y+4]]),txt("Q1",x+30,y-10,10,"start",ink,"P",true),txt("S72",x+30,y+8,9,"start",ink,"N")])}
two("R13",1770,1430,"H","1k gate");two("R14",1870,1520,"V","100k G-S");
route("FB_GATE","R13.2",[1870,1430],"Q1.G");route("FB_GATE",[1870,1430],"R14.1");dot([1870,1430]);label("FB_GATE",[1870,1430],"start",3,-8);
two("C12",1530,1540,"H","100nF");header("J_FB",1210,1510,["ADJ","RET"]);
note("R9 at PSU; R10/RV1 accessible near ADJ.",1120,1635);note("Q1 logical G/S/D: physical pads TBD.",1670,1635);note("R10 430R later candidate only; initial bench 1.5k.",1120,1607,10,"#a15c19");
note("Equal net names connect electrically. DNP = do not populate. No mains circuit or final footprints.",35,1695,11);note("Rev.2 electrical design baseline; no physical placement implied.",35,1720);
for(const [k,p]of Object.entries(pins))if(!p.used)stub(k);
if(placed.size!==parts.length)throw Error("missing "+parts.filter(c=>!placed.has(c.ref)).map(c=>c.ref));
const on=(p,w)=>p[0]>=Math.min(w.a[0],w.b[0])&&p[0]<=Math.max(w.a[0],w.b[0])&&p[1]>=Math.min(w.a[1],w.b[1])&&p[1]<=Math.max(w.a[1],w.b[1])&&(w.a[0]===w.b[0]?p[0]===w.a[0]:p[1]===w.a[1]);
for(const [k,p]of Object.entries(pins)){const h=wires.filter(w=>on(p.pt,w));if(!h.length||h.some(w=>w.net!==p.net))throw Error("pin wiring "+k+" "+JSON.stringify(h))}
for(const l of labels){const h=wires.filter(w=>on(l.pt,w));if(!h.length||h.some(w=>w.net!==l.net))throw Error("label wiring "+l.net+" "+l.pt)}
for(let i=0;i<wires.length;i++)for(let j=i+1;j<wires.length;j++){const a=wires[i],b=wires[j];if(a.net===b.net)continue;if([a.a,a.b].some(p=>on(p,b))||[b.a,b.b].some(p=>on(p,a)))throw Error("unintended contact "+JSON.stringify([a,b]));const av=a.a[0]===a.b[0],bv=b.a[0]===b.b[0];if(av!==bv){const v=av?a:b,h=av?b:a,p=[v.a[0],h.a[1]];if(on(p,v)&&on(p,h))throw Error("crossing "+JSON.stringify([a,b]))}}
// Verify physical connected components all have exactly one net label; includes branch/interior endpoints.
const nodes=[...Object.values(pins).map(p=>p.pt),...wires.flatMap(w=>[w.a,w.b]),...labels.map(l=>l.pt)];const unique=[...new Map(nodes.map(p=>[p.join(","),p])).values()],idx=new Map(unique.map((p,i)=>[p.join(","),i])),par=unique.map((_,i)=>i);
function root(i){while(par[i]!==i){par[i]=par[par[i]];i=par[i]}return i}
function union(a,b){par[root(a)]=root(b)}
for(const w of wires){let first=idx.get(w.a.join(","));unique.forEach((p,i)=>{if(on(p,w))union(first,i)})}
const compLabels=new Map();for(const l of labels){let k=root(idx.get(l.pt.join(",")));if(!compLabels.has(k))compLabels.set(k,new Set());compLabels.get(k).add(l.net)}
for(const [k,p]of Object.entries(pins)){const ls=compLabels.get(root(idx.get(p.pt.join(","))));if(!ls||ls.size!==1||!ls.has(p.net))throw Error("unlabelled/shorted component "+k)}
const doc={head:{docType:"1",editorVersion:"6.5.40",newgId:true,c_para:{"Prefix Start":"1"},c_spiceCmd:null},canvas:`CA~${W}~${H}~#FFFFFF~yes~#CCCCCC~5~${W}~${H}~line~5~pixel~5~0~0`,shape,BBox:{x:0,y:0,width:W,height:H},colors:{}};
const outSvg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><rect width="${W}" height="${H}" fill="white"/><g font-family="Arial,sans-serif">${svg.join("\n")}</g></svg>\n`;
return {doc,svg:outSvg,stats:{parts:placed.size,pins:Object.keys(pins).length,nets:new Set(Object.values(pins).map(p=>p.net)).size,wires:wires.length,labels:labels.length},pins,wires,labels};
}
const dir=path.dirname(fileURLToPath(import.meta.url));
const input=JSON.parse(fs.readFileSync(path.join(dir,'../rev2-draft-netlist.json'),'utf8')));
const v=generate(input);
fs.writeFileSync(path.join(dir,'Charge-05_Rev2_EasyEDA.json'),JSON.stringify(v.doc,null,2)+'\n');
fs.writeFileSync(path.join(dir,'Charge-05_Rev2.svg'),v.svg);
console.log(JSON.stringify(v.stats));
