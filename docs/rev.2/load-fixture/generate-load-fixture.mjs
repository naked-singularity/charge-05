import fs from 'node:fs';
function build(){
 const W=1400,H=1050,shape=[],pins=[],nets=new Map(),segments=[],used=new Set();let seq=0;
 const id=()=>`gge${++seq}`, ink='#243949',brown='#8a3529',green='#147047';
 const T=(s,x,y,n=10,a='start',m='L',c=ink)=>`T~${m}~${x}~${y}~0~${c}~Arial~${n}pt~normal~normal~~comment~${s}~1~${a}~${id()}~0`;
 const R=(x,y,w,h,c=brown,f='none')=>`R~${x}~${y}~0~0~${w}~${h}~${c}~1~0~${f}~${id()}~0`;
 const PL=(...p)=>`PL~${p.join(' ')}~${brown}~1~0~none~${id()}~0`;
 const wire=(n,...p)=>{for(let i=2;i<p.length;i+=2)if(p[i]!==p[i-2]&&p[i+1]!==p[i-1])throw Error('diagonal');for(let i=2;i<p.length;i+=2)segments.push({n,a:[p[i-2],p[i-1]],b:[p[i],p[i+1]]});shape.push(`W~${p.join(' ')}~#008800~1~0~none~${id()}~0`);};
 const label=(n,x,y,a='start')=>{shape.push(`N~${x}~${y}~0~${green}~${n}~${id()}~${a}~${x+(a==='end'?-3:3)}~${y-5}~Arial~8pt~0`);nets.set(n,(nets.get(n)||0)+1)};
 const P=(ref,num,name,x,y,ix,iy,n,visible=true)=>{let dx=Math.sign(x-ix),dy=Math.sign(y-iy),rot=dx===1?0:dx===-1?180:dy===1?270:90; pins.push({ref,num,n,x,y,dx,dy});return `P~show~0~${num}~${x}~${y}~${rot}~${id()}~0^^${x}~${y}^^M ${x} ${y} L ${ix} ${iy}~${brown}^^${visible?1:0}~${ix-dx*5}~${iy-dy*5+4}~0~${name}~${dx<0?'start':dx>0?'end':'middle'}~Arial~8pt^^${visible?1:0}~${x-dx*9}~${y-dy*9-5}~0~${num}~middle~Arial~7pt^^0~${ix}~${iy}^^0~M ${ix} ${iy} L ${ix} ${iy}`};
 const lib=(ref,val,x,y,a)=>shape.push(`LIB~${x}~${y}~nameAlias\`Value\`Value\`${val}~~0~${id()}#@$${a.join('#@$')}`);
 const block=(ref,val,x,y,w,h,defs)=>{let a=[R(x,y,w,h,brown,'#f7fafb'),T(ref,x+10,y+18,11,'start','P'),T(val,x+10,y+36,10,'start','N')];for(let [num,name,side,off,n] of defs){let ix=side==='L'?x:x+w,iy=y+off;a.push(P(ref,num,name,ix+(side==='L'?-20:20),iy,ix,iy,n))}lib(ref,val,x,y,a)};
 const two=(ref,val,x,y,vert,n1,n2)=>{let p=vert?[x,y-40,x,y-20,x,y+40,x,y+20]:[x-40,y,x-20,y,x+40,y,x+20,y];let a=[P(ref,1,'1',...p.slice(0,4),n1,false),P(ref,2,'2',...p.slice(4),n2,false),vert?R(x-7,y-20,14,40):R(x-20,y-7,40,14),T(ref,vert?x+16:x,vert?y-8:y-18,10,vert?'start':'middle','P'),T(val,vert?x+16:x,vert?y+8:y+24,9,vert?'start':'middle','N')];if(ref.startsWith('F'))a.push(vert?PL(x,y-20,x,y+20):PL(x-20,y,x+20,y));lib(ref,val,x,y,a)};
 const fet=(ref,x,y,g,d)=>{lib(ref,'UF3205L',x,y,[P(ref,1,'G',x-40,y,x-18,y,g),P(ref,2,'D',x+10,y-40,x+10,y-20,d),P(ref,3,'S',x+10,y+40,x+10,y+20,'GND'),PL(x-18,y-20,x-18,y+20),PL(x-7,y-20,x-7,y-7),PL(x-7,y-4,x-7,y+4),PL(x-7,y+7,x-7,y+20),PL(x+10,y-20,x-7,y-20),PL(x+10,y+20,x-7,y+20),PL(x+10,y+20,x+10,y,x-7,y,x-1,y-4,x-7,y,x-1,y+4),T(ref,x+35,y-10,11,'start','P'),T('UF3205L',x+35,y+9,10,'start','N')])};
 const note=(s,x,y,n=10,c=ink)=>shape.push(T(s,x,y,n,'start','L',c));
 const panel=(x,y,w,h,title)=>{shape.push(R(x,y,w,h,'#a9bbc6'));note(title,x+15,y+26,15)};
 note('CHARGE-05 / S72 — SWITCHED LOAD FIXTURE',30,35,22);note('Editable EasyEDA Standard schematic | low-frequency switching only | experimental',30,60,12);
 panel(20,85,680,525,'01  CONTROL AND GATE DRIVER');
 block('J1','axon GPIO header',110,140,175,185,[[29,'PA7','R',65,'CTRL_A'],[31,'PA8','R',95,'CTRL_B'],[33,'PA9','R',125,'ENABLE'],[30,'GND','R',155,'GND']]);
 block('U1','L298N MODULE',460,140,145,415,[['IN1','IN1','L',65,'CTRL_A'],['IN2','IN2','L',95,'GND'],['IN3','IN3','L',125,'CTRL_B'],['IN4','IN4','L',155,'GND'],['ENA','ENA','L',185,'ENABLE'],['ENB','ENB','L',215,'ENABLE'],['VS','12V','L',255,'DRV_12V'],['VSS','5V','L',285,'DRV_5V'],['GND','GND','L',315,'GND'],['OUT1','OUT1','R',65,'DRIVE_A'],['OUT2','OUT2 NC','R',105,null],['OUT3','OUT3','R',145,'DRIVE_B'],['OUT4','OUT4 NC','R',185,null]]);
 two('R1','10k',105,410,true,'CTRL_A','GND');two('R2','10k',220,410,true,'CTRL_B','GND');two('R3','10k',335,410,true,'ENABLE','GND');
 note('Remove ENA / ENB jumpers and 5V-EN regulator jumper.',40,520,10,'#a15c19');note('GPIO pins are candidates: check pinmux and idle state on axon.',40,542,10);note('ENABLE low at boot; GPIO high is 3.3V, never 5V/12V.',40,564,10);note('Pull-downs do not protect against a hung GPIO held high.',40,586,10);
 panel(20,630,680,235,'02  SEPARATE LOW-VOLTAGE SUPPLIES');
 block('J2','Independent regulated supplies',110,680,260,145,[[1,'+12V','R',60,'DRV_12V'],[2,'+5V','R',90,'DRV_5V'],[3,'GND','R',120,'GND']]);
 note('Use regulated external 12V / 5V.',440,705,10);note('Do not feed 5V into a regulator output.',440,727,10);note('Check module jumper and pin markings.',440,749,10);note('Common RET; power current must not',440,785,10);note('return through axon GPIO header.',440,807,10);
 panel(720,85,660,780,'03  POWER LOADS — after ACS712');
 block('J3','Charge-05 output',770,135,200,105,[[1,'VOUT+','R',60,'LOAD_POS'],[2,'VOUT-','R',85,'GND']]);
 for(let k=0;k<2;k++){let y=355+k*245,ch=k?'B':'A';two('F'+(k+1),'DC fuse TBD',860,y,false,'LOAD_POS','FUSED_'+ch);block('J'+(4+k),'Strip '+(k+1),950,y-65,125,105,[[1,'+','L',65,'FUSED_'+ch],[2,'-','R',65,'DRAIN_'+ch]]);fet('Q'+(k+1),1190,y+115,'GATE_'+ch,'DRAIN_'+ch);two('R'+(4+k*2),'100R',1000,y+115,false,'DRIVE_'+ch,'GATE_'+ch);two('R'+(5+k*2),'10k',1090,y+165,true,'GATE_'+ch,'GND');
 const get=(r,num)=>{let p=pins.find(p=>p.ref===r&&String(p.num)===String(num));used.add(p);return [p.x,p.y]};
 let f=get('F'+(k+1),2),lp=get('J'+(4+k),1),lm=get('J'+(4+k),2),d=get('Q'+(k+1),2),g=get('Q'+(k+1),1),rg=get('R'+(4+k*2),2),pd=get('R'+(5+k*2),1);
 wire('FUSED_'+ch,...f,...lp);wire('DRAIN_'+ch,...lm,d[0],lm[1],...d);wire('GATE_'+ch,...rg,1090,g[1],...g);wire('GATE_'+ch,1090,g[1],...pd);shape.push(`J~1090~${g[1]}~2.5~#008800~${id()}~0`);}

 note('UF3205L TO-220: 1=G, 2=D, 3=S. Tab = drain.',740,814,11);note('Use rated DC fuse / disconnect; no high-current breadboard paths.',740,836,10,'#a15c19');
 note('Before connecting strips: verify VGS ON >=10V, OFF near 0V, and default OFF with axon reboot/unpowered.',30,907,12,'#a15c19');
 note('Do not switch both strips on at high voltage. 10A / 105W ceilings; 9A / 90W working limits.',30,933,11);note('Driver supply independent of VOUT. No battery/inverter. No automatic or high-frequency PWM until validated.',30,958,11);note('Same net labels are electrically connected. Module terminal names are logical labels, not IC pin numbers.',30,983,11);note('Schematic only, no PCB footprints. Hardware and editor import not qualified.',30,1008,10);
 // Use named nets, with short editable orthogonal stubs on each pin.
 for(const p of pins){if(!p.n||used.has(p))continue;let x=p.x+p.dx*20,y=p.y+p.dy*20;wire(p.n,p.x,p.y,x,y);label(p.n,x,y,p.dx<0?'end':'start');}
 for(const [n,k] of nets)if(k<2)throw Error('unpaired net '+n);
 const on=(p,s)=>p[0]>=Math.min(s.a[0],s.b[0])&&p[0]<=Math.max(s.a[0],s.b[0])&&p[1]>=Math.min(s.a[1],s.b[1])&&p[1]<=Math.max(s.a[1],s.b[1])&&(s.a[0]===s.b[0]?p[0]===s.a[0]:p[1]===s.a[1]);
 for(let p of pins){let hits=segments.filter(s=>on([p.x,p.y],s));if(p.n&&(!hits.length||hits.some(s=>s.n!==p.n))||!p.n&&hits.length)throw Error('pin contact '+p.ref+'.'+p.num);}
 for(let i=0;i<segments.length;i++)for(let j=i+1;j<segments.length;j++){let a=segments[i],b=segments[j];if(a.n===b.n)continue;if([a.a,a.b].some(p=>on(p,b))||[b.a,b.b].some(p=>on(p,a)))throw Error('short '+a.n+' '+b.n);let av=a.a[0]===a.b[0],bv=b.a[0]===b.b[0];if(av!==bv){let v=av?a:b,h=av?b:a,p=[v.a[0],h.a[1]];if(on(p,v)&&on(p,h))throw Error('cross '+a.n+' '+b.n)}}
 const keys=new Set();for(const p of pins){let k=p.ref+'.'+p.num;if(keys.has(k))throw Error('duplicate pin '+k);keys.add(k)}
 return {head:{docType:'1',editorVersion:'6.5.40',newgId:true,c_para:{'Prefix Start':'1'},c_spiceCmd:null},canvas:`CA~${W}~${H}~#FFFFFF~yes~#CCCCCC~5~${W}~${H}~line~5~pixel~5~0~0`,shape,BBox:{x:0,y:0,width:W,height:H},colors:{}};
}
const doc=build();fs.writeFileSync(new URL('./Charge-05_Load_Fixture_EasyEDA.json',import.meta.url),JSON.stringify(doc,null,2)+'\n');console.log(doc.shape.length+' shapes');
