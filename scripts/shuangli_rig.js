'use strict'
// Static proxy weights and support polygon. No IK or cloth simulation.
function assess(r,o){
 const {arms,legs,tail,soles,back,head,pelvis}=r
 let sum=[0,0,0],mass=0
 function weight(p,m){sum=add(sum,mul(p,m));mass+=m}
 weight(head([0,26,0]),8);weight(back([0,-5,0]),34);weight(pelvis([0,6,0]),18)
 for(let {points:[a,b,c],fingers} of arms){weight(lerp(a,b,.44),2.8);weight(lerp(b,c,.43),1.6);weight(fingers[2][0],.6)}
 for(let [a,b,c,d] of legs){weight(lerp(a,b,.43),9.5);weight(lerp(b,c,.43),4.3);weight(lerp(c,d,.45),1.2)}
 for(let w of r.skeleton)weight(lerp(w[0],w[2],.55),o.wm??2)
 if(tail)for(let i=0;i<48;i++)weight(lerp(tail.points[i],tail.points[i+1],.5),(o.tm??5)*tail.radii[i]**2/tail.radii.reduce((s,x)=>s+x*x,0))
 let com=mul(sum,1/mass),floor=o.seated?-48:-92
 const plane=([x,y,z])=>[x,z],P=soles.flat().filter(p=>Math.abs(p[1]-floor)<.4).map(plane)
 if(o.seated)for(let s of [-1,1])for(let z of [-8,-6]){
 let p=pelvis([8*s,-9.8,z]);if(Math.abs(p[1]+9.8)<.5)P.push(plane(p))}
 const turn=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
 function half(ps){let h=[];for(let p of ps){while(h.length>1&&turn(h.at(-2),h.at(-1),p)<=0)h.pop();h.push(p)}h.pop();return h}
 P.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);let hull=half(P).concat(half(P.reverse()))
 let margin=hull.length<3?null:Math.min(...hull.map((a,i)=>{let b=hull[(i+1)%hull.length];return turn(a,b,plane(com))/Math.hypot(a[0]-b[0],a[1]-b[1])}))
 return {com,hull,margin}
}
function collision(groups){
 const hits=[]
 function cuts(a,b,t){
 let [v,w,u]=t,e=sub(w,v),f=sub(u,v),d=sub(b,a),p=cross(d,f),det=dot(e,p)
 if(Math.abs(det)<1e-8)return false
 let s=sub(a,v),x=dot(s,p)/det;if(x<0||x>1)return false
 let q=cross(s,e),y=dot(d,q)/det;if(y<0||y+x>1)return false
 let k=dot(f,q)/det;return k>1e-5&&k<.99999
 }
 function thru(a,b){return cuts(a[0],a[1],b)||cuts(a[1],a[2],b)||cuts(a[2],a[0],b)}
 let grid=new Map()
 for(let [name,tris] of groups){
 let done=new Set()
 for(let tri of tris){
 let t=tri.map(v=>v[0]),[a,b,c]=t
 let lo=a.map((x,i)=>Math.min(x,b[i],c[i])),hi=a.map((x,i)=>Math.max(x,b[i],c[i]))
 for(let x=Math.floor(lo[0]/4);x<=hi[0]/4;x++)for(let y=Math.floor(lo[1]/4);y<=hi[1]/4;y++)for(let z=Math.floor(lo[2]/4);z<=hi[2]/4;z++){
 let key=x*1e6+y*1000+z,bin=grid.get(key)
 if(!bin)grid.set(key,bin=[])
 for(let g of bin){
 if(g.name===name||done.has(g.name))continue
 if((name==='胸肩'&&(/翼|头/.test(g.name)))||(name==='骨盆'&&g.name==='胸肩')||(name.endsWith('腿')&&g.name==='骨盆')||(name==='尾'&&g.name==='骨盆')){done.add(g.name);continue}
 if(lo[0]>g.hi[0]||lo[1]>g.hi[1]||lo[2]>g.hi[2]||hi[0]<g.lo[0]||hi[1]<g.lo[1]||hi[2]<g.lo[2])continue
 if(thru(t,g.t)||thru(g.t,t)){
 let p=lerp(a,b,.5)
 if(name==='胸肩'&&g.name.endsWith('臂')&&len(sub(p,groups.elbows[g.name]))<5)continue
 hits.push([g.name+'·'+name,p]);done.add(g.name)
 }
 }
 bin.push({t,lo,hi,name})
 }
 }
 }
 return hits
}


const rad=Math.PI/180,si=Math.sin,co=Math.cos, mix=(a,b,t)=>a+(b-a)*t,
 add=(a,b)=>a.map((x,i)=>x+b[i]),sub=(a,b)=>a.map((x,i)=>x-b[i]),mul=(a,k)=>a.map(x=>x*k),
 lerp=(a,b,t)=>add(a,mul(sub(b,a),t)),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),
 cross=([x,y,z],[u,v,w])=>[y*w-z*v,z*u-x*w,x*v-y*u],
 len=a=>Math.hypot(...a),norm=a=>mul(a,1/(len(a)||1)),clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const bone=[247,244,255],boneShade=[124,106,171],gold=[255,214,125],plum=[114,75,163],teal=[109,211,210]
let transform=p=>p
let faces=[],skins=[],markers=[],wingData=[],bounds=[]
function lit(p,n,light,shadow,mem=false){
 let k=dot(norm(sub(transform(n),transform([0,0,0]))),[-.46,.8,-.36])
 if(mem)k=.10+.88*Math.abs(k)
 else k=clamp(.62+.38*k,0,1)
 const c=lerp(shadow,light,k)
 return [transform(p),c]
}
function surface(m,n,fn,light,shadow,skin=false){
 let prev,cur
 for(let i=0;i<=m;i++){
  cur=[]
  for(let j=0;j<=n;j++){
   const a=fn(i/m,j/n)
   cur.push(lit(a[0],a[1],light,shadow,skin))
   if(i&&j)(skin?skins:faces).push([prev[j-1],prev[j],cur[j]],[prev[j-1],cur[j],cur[j-1]])
  }
  prev=cur
 }
}
function ball(p,r,c=bone,d=boneShade,a=1,b=1){
 surface(7,10,(u,v)=>{
  const k=Math.PI*(u-.5),w=2*Math.PI*v,h=[co(k)*co(w),si(k),co(k)*si(w)]
  return [add(p,[r*h[0]*a,r*h[1],r*h[2]*b]),h]
 },c,d)
}
function rod(A,B,r,s,c=bone,d=boneShade){
 const dir=norm(sub(B,A)),q=norm(cross(Math.abs(dir[1])>.95?[1,0,0]:[0,1,0],dir)),k=cross(dir,q)
 surface(1,9,(u,v)=>{
  const t=v*2*Math.PI,h=add(mul(q,si(t)),mul(k,co(t)))
  return [add(lerp(A,B,u),mul(h,mix(r,s,u))),h]
 },c,d)
}
function loft(profiles,c,d){
 for(let i=1;i<profiles.length;i++){
  const L=profiles[i-1],H=profiles[i]
  surface(1,32,(u,v)=>{
   const [x,y,z,w,l]=lerp(L,H,u),A=2*Math.PI*v
   const dx=(H[0]-L[0])+(H[3]-L[3])*co(A),dz=(H[2]-L[2])+(H[4]-L[4])*si(A)
   const N=[co(A)*l,0,si(A)*w];N[1]=-(dx*N[0]+dz*N[2])/(H[1]-L[1])
   return [[x+w*co(A),y,z+l*si(A)],N]
  },c,d)
 }
}
function makeWing(s,t,mode){
 t=Math.pow(t,.72);const sweep=rad*mix(63,10,Math.pow(t,.53)), X=[s*co(sweep),0,si(sweep)],Y=[0,1,0],Z=[-s*si(sweep),0,co(sweep)]
 const vec=(a,w=0)=>add(mul(add(mul(X,si(a*rad)),mul(Y,-co(a*rad))),co(w*rad)),mul(Z,si(w*rad)))
 const root=[s*5.8,0,8.78]
 const elbow=add(root,mul(vec(mix(55,81,t),-6),10.6))
 const wrist=add(elbow,mul(vec(mix(158,140,t),4),20.8))
 const hook=add(wrist,mul(vec(203),3.2)),claw=add(hook,mul(vec(226),2.8))
 const digits=[[[14,-2,-17,0]],[[14,-3,12,3],[14,-5,5,5],[8,-6,0,6]],[[19,2,32,0],[17,1,21,0],[12,0,10,0]],[[28,10,62,-3],[25,8,42,-4],[22,5,27,-4],[7,1,8,-3]]]
 const rays=digits.map((d,i)=>{
  const arr=[i?wrist:elbow]
  for(const [l,a,b,w] of d)arr.push(add(arr.at(-1),mul(vec(mix(a,b,t),w),l)))
  return arr
 })
 const lengths=[len(sub(elbow,root)),len(sub(wrist,elbow)),...rays.flatMap(ray=>ray.slice(1).map((p,i)=>len(sub(p,ray[i]))))]
 wingData.push({root,elbow,wrist,rays,lengths,s})
 const dotcol=s===-1?[100,227,207]:[225,175,251]
 markers.push([root,dotcol,s],[elbow,gold,s],[wrist,gold,s])
 bounds.push(root,elbow,wrist,claw,...rays.flat())
 rod(root,elbow,1.87,1.37); rod(elbow,wrist,1.32,1.55)
 ball(elbow,1.55);ball(wrist,2);rod(wrist,hook,1.48,1.07);ball(hook,1.09);rod(hook,claw,1.1,.04)
 for(let j=1;j<=4;j++){
  const p=lerp(root,elbow,j*.14)
  ball(p,1.99-.13*j,bone,[130,117,176])
 }
 for(let [i,r] of rays.entries()){
  let size=i==3?1.36:.9
  for(let j=1;j<r.length;j++){
   const next=j===r.length-1?.08:size*.80
   rod(r[j-1],r[j],size,next)
   if(j<r.length-1)ball(r[j],size*1.08)
   size=next
  }
 }
 function sample(ray,t){
  const x=t*(ray.length-1),k=Math.min(ray.length-2,Math.floor(x))
  return lerp(ray[k],ray[k+1],x-k)
 }

 // Proximal membrane, attached to the short bone, with a floating scalloped lower edge.
 const innerTip=add(root,mul(vec(1),11.5))
 const inner=(u,v)=>add(lerp(lerp(root,innerTip,v),lerp(elbow,rays[0][1],v),u),
       add(mul(Y,Math.pow(Math.max(0,si(Math.PI*u)),.7)*v*v*5.8),mul(Z,v*si(u*Math.PI)*1.1)))
 surface(10,16,(v,u)=>[inner(u,v),Z],[211,199,251],[148,121,199],true)
 rod(root,innerTip,.77,.06)
 if(mode!==1)for(let i=0;i<16;i++)rod(inner(i/16,1),inner((i+1)/16,1),.14,.14)
 for(let i=0;i<3;i++){
  const a=rays[i],b=rays[i+1]
  function patch(u,v){
   const A=sample(a,v),B=sample(b,v), w=lerp(A,B,u)
   const edge=si(Math.PI*u),space=len(sub(B,A))
   const lift=[6,7,11][i]*v*v*Math.pow(edge,.73)*(.20+.80*t)
   const pleat=Math.min(space*.65,10)*(.8-.75*t)*si(2*Math.PI*u)*v
   return add(add(w,mul(Y,lift)),mul(Z,pleat+edge*space*.085))
  }
  const N=(v,u)=>{const h=.0001;return cross(sub(patch(Math.min(u+h,1),v),patch(Math.max(u-h,0),v)),sub(patch(u,Math.min(1,v+h)),patch(u,Math.max(0,v-h))))}
  surface(12,26,(v,u)=>[patch(u,v),N(v,u)],s<0?[218,212,255]:[229,209,255],s<0?[103,94,188]:[138,89,198],true)
  if(mode!==1)for(let k=0;k<26;k++)rod(patch(k/26,1),patch((k+1)/26,1),.15,.15,[238,232,255],[128,95,170])
 }
}
// Local coordinates in cm: +x anatomical right, +y up, +z back.
// Tilt in the local frame, then twist about the pelvis vertical.
function rotate(p,yaw,pitch,roll){
 const a=yaw*rad,b=pitch*rad,c=roll*rad
 const v=p[1]*co(b)-p[2]*si(b),z=p[1]*si(b)+p[2]*co(b)
 const x=p[0]*co(c)-v*si(c),y=p[0]*si(c)+v*co(c)
 return [x*co(a)+z*si(a),y,z*co(a)-x*si(a)]
}
// Arm: lift from hanging arm, plane (0 forward, 90 outward), elbow bend,
 // bend-plane rotation, forearm rotation, wrist flex. Leg: hip flex, abduction,
 // knee flex, outward twist, ankle flex. All are local degrees.
const ARM_REST=[17,90,8,90,0,0], LEG_REST=[0,1,0,0,0]
const armPresets={
 neutral:[ARM_REST,ARM_REST],
 stretch:[[150,76,20,15,28,-12],[150,76,20,15,28,-12]],
 hug:[[75,55,70,90,15,0],[75,55,70,90,15,0]],
 wave:[[98,88,88,4,15,7],ARM_REST]
}
const defaults={armR:ARM_REST,armL:ARM_REST,legR:null,legL:null,headYaw:0,headPitch:0,headRoll:0,twist:0,lean:0,roll:0,right:0,left:0,bendR:0,bendL:0,az:180,el:0,distance:260,open:44,wings:true}
const suit=[189,184,224],shade=[69,61,115],pearl=[246,241,252]
function profile(rows,light=suit){
 loft(rows.map(([y,w,d,z=0])=>[0,y,z,w,d]),light,shade)
}
// One right half in head-local coordinates, mirrored after ring construction.
function makeHorns(head){
 const axis=t=>[6.45+3.55*t+1.15*si(2*Math.PI*t),29.4+15.1*t,0.4+8.5*t+3.1*t*t]
 const curves=[]
 for(const side of [-1,1]){
  const mirror=([x,y,z])=>[side*x,y,z]
  // Six continuous ridges. Each plate has a curved lip and a short bevel.
  const steps=[0,.05,.20,.45,.70,.85,.94,1]
  for(let i=0;i<7;i++){
   const point=(s,v)=>{
    const u=v*Math.PI/3, edge=co(6*u), base=(i+s)/7
    const t=base-.013*edge*si(Math.PI*base)
    const tangent=norm(sub(axis(t+.001),axis(t-.001)))
    const a=norm(cross(tangent,[0,0,1])),b=cross(tangent,a)
    const normal=add(mul(a,co(u)),mul(b,si(u)))
    const lip=Math.max(0,1-Math.abs(s-.94)/(s>.94?.06:.28))
    const flare=(1-t)**.6
    const radius=2.78*(1-t)**.83*(.93+.08*s+.035*(1-t)**4+
     .052*edge+lip*flare*(.135+.085*edge))
    return [add(axis(t),mul(normal,radius)),normal]
   }
   for(let facet=0;facet<6;facet++){
    // Separate normals at crease lines, identical positions on shared edges.
    const panel=(lo,hi,light,dark)=>surface(hi-lo,6,(x,y)=>{
     const s=steps[lo+Math.round(x*(hi-lo))],v=facet+y
     const [p,n]=point(s,v)
     const q=Math.min(s,.995),w=facet+.5
     const along=sub(point(Math.min(steps[hi],q+.001),w)[0],
                     point(Math.max(steps[lo],q-.001),w)[0])
     const across=sub(point(q,facet+1)[0],point(q,facet)[0])
     const flat=norm(cross(across,along))
     return [mirror(p),mirror(norm(add(mul(flat,dot(flat,n)<0?-.82:.82),mul(n,.18))))]
    },light,dark)
    panel(0,5,bone,[155,126,197])
    panel(5,6,[221,202,241],[129,99,172])
    panel(6,7,[207,186,229],[107,86,158])
   }
  }
  curves.push(Array.from({length:71},(_,k)=>head(mirror(axis(k/70)))))
 }
 return curves
}
// Orthonormal limb frame; each link has a fixed length. Shoulder and wrist use separate local frames.
function limbAngles(values,limits){
 if(!Array.isArray(values)||values.length!==limits.length||
    values.some((v,i)=>!Number.isFinite(v)||v<limits[i][0]||v>limits[i][1]))
  throw Error("四肢关节参数超出范围")
 return values.map(v=>v*rad)
}
function makeArm(side,values,back,on,parts,o){
 const [e,p,b,t,r,w]=limbAngles(values,[[0,175],[-90,180],[0,145],[-180,180],[-90,90],[-60,60]])
 const q=clamp((values[0]-17)/143,0,1),up=q*q*(3-2*q)
 const forward=Math.max(0,co(p))*si(e)*Math.min(1,q*4)
 const dy=on?3.2*up:0,dz=on?-3*forward:0
 const A=[side*15*co(Math.asin(dz/9)),5+dy,dz]

 const upper=[side*si(e)*si(p),-co(e),-si(e)*co(p)]
 const tangent=[side*co(e)*si(p),si(e),-co(e)*co(p)]
 // Mirroring is anatomical; positive axial rotation turns the elbow bend towards the front.
 const bend=add(mul(tangent,co(t)),mul(cross(upper,tangent),-side*si(t)))
 const B=add(A,mul(upper,27))
 const lower=add(mul(upper,co(b)),mul(bend,si(b)))
 const flex=add(mul(upper,-si(b)),mul(bend,co(b)))
 const C=add(B,mul(lower,24))
 const palmBend=add(mul(flex,co(r)),mul(cross(lower,flex),-side*si(r)))
 const hand=add(mul(lower,co(w)),mul(palmBend,si(w)))
 const pad=add(mul(lower,-si(w)),mul(palmBend,co(w)))
 const wide=mul(cross(hand,pad),side)
 const D=add(C,mul(hand,15.5))
 parts.push([A,B])
 rod(B,C,3.1,2.1,pearl,shade);ball(C,2.1,pearl,shade)
 const start=faces.length
 const at=(x,y,z)=>add(C,add(mul(wide,x),add(mul(hand,y),mul(pad,z))))
 surface(10,18,(u,v)=>{
 const a=2*Math.PI*v, k=Math.min(1,.56+u*1.2)*Math.min(1,(1-u)*8)
 return [at(3.55*k*co(a),9*u,1.45*k*si(a)),add(mul(wide,co(a)),mul(pad,si(a)))]
 },pearl,shade)
 const fingers=[]
 let grip=side>0?o.gr:o.gl,f=(o['flex'+(side>0?'R':'L')]??24)/100
 for(let i=0;i<5;i++){
 let h=([f,0,1,[.72,.66,.52,.55,.66][i],[.79,.81,.84,.88,.92][i]][grip||0])
 let pos=i?at(4.25-i*1.7,8.35-Math.max(0,i-3)*.6,0):at(2.3,3.2,.65)
 const path=[back(pos)],lengths=[[3.4,2.8,2.1],[3.8,2.4,1.8],[4.2,2.7,1.9],[3.9,2.5,1.8],[3.1,1.9,1.6]][i]
 let prev=i?.79:1.04
 for(let j=0;j<3;j++){
 let ang=h*[78,172,234][j]*rad, spread=(2.4-i)*.08*(1-h)
 let dir=i?add(mul(hand,co(ang)),add(mul(pad,si(ang)),mul(wide,spread))):
 add(mul(hand,[.88,.85,.74][j]),add(mul(wide,[.65,.31,.15][j]-h*[.65,1.35,2.1][j]),mul(pad,[.18,.05,0][j]+h*[.88,.27,-.08][j])))
 let end=add(pos,mul(norm(dir),lengths[j])),next=prev*.91
 ball(pos,prev,pearl,shade);rod(pos,end,prev,next,pearl,shade);pos=end;prev=next;path.push(back(end))
 }
 ball(pos,prev,pearl,shade);fingers.push(path)
 }
 const result={points:[A,B,C,D].map(back),palm:back(add(C,mul(pad,4))),thumb:fingers[0][3],fingers}
 Object.defineProperties(result,{start:{value:start},end:{value:faces.length}})
 return result
}
// Surface nets: one connected implicit shoulder girdle and upper arms.
let cacheKey='',cacheMesh
function torsoMesh(parts){
 const key=JSON.stringify(parts)
 if(key!==cacheKey){
 const smooth=(a,b,k)=>Math.min(a,b)-Math.max(0,k-Math.abs(a-b))**2/(4*k)
 const seg=(a,b,r,t)=>{
  const [x,y,z]=a,[u,v,w]=sub(b,a),l=u*u+v*v+w*w
  return (X,Y,Z)=>{let i=X-x,j=Y-y,h=Z-z,f=clamp((i*u+j*v+h*w)/l,0,1)
   return Math.sqrt((i-u*f)**2+(j-v*f)**2+(h-w*f)**2)-mix(r,t,f)}
 }
 const pairs=parts.map(([a,b],i)=>[seg([i?4:-4,8,0],a,3.5,4.65),seg(a,b,4.45,3.12)])
 const rows=[[-24,8.4,6.1],[-20,8.6,6.5],[-14,10,7.8],[-6,13,9],[0,14.7,9.5],[6,16,8],[9,14,6],[12,5,4],[15,4,4]]
 function field(x,y,z){
  let j=1;while(j<rows.length-1&&rows[j][0]<y)j++
  let a=rows[j-1],b=rows[j],f=clamp((y-a[0])/(b[0]-a[0]),0,1),w=mix(a[1],b[1],f),h=mix(a[2],b[2],f)
  let d=Math.max((Math.sqrt((x/w)**2+(z/h)**2)-1)*h,y-15,-24-y)
  for(const [c,r] of pairs)d=smooth(d,smooth(c(x,y,z),r(x,y,z),1.55),3.4)
  return d
 }
 const step=1.25,dim=[0,1,2],lo=dim.map(i=>Math.floor(Math.min([-19,-26,-12][i],...parts.map(p=>p[1][i]-6))/step)),[nx,ny,nz]=dim.map(i=>Math.ceil(Math.max([19,18,12][i],...parts.map(p=>p[1][i]+6))/step)-lo[i]+1)
 const ds=[1,nx,nx*ny],N=nx*ny*nz,F=new Float32Array(N),V=[],T=[],offset=Array.from({length:8},(_,i)=>(i&1)+((i>>1)&1)*nx+(i>>2)*nx*ny)
 for(let z=0,k=0;z<nz;z++)for(let y=0;y<ny;y++)for(let x=0;x<nx;x++,k++)F[k]=field((lo[0]+x)*step,(lo[1]+y)*step,(lo[2]+z)*step)
 for(let z=0;z<nz-1;z++)for(let y=0;y<ny-1;y++)for(let x=0;x<nx-1;x++){
  let k=x+y*nx+z*nx*ny,mask=0
  for(let i=0;i<8;i++)if(F[k+offset[i]]<0)mask|=1<<i
  if(!mask||mask===255)continue
  let p=[0,0,0],cnt=0
  for(let i=0;i<8;i++)for(let j=0;j<3;j++){
   if(i&(1<<j))continue
   let a=F[k+offset[i]],b=F[k+offset[i]+ds[j]]
   if((a<0)===(b<0))continue
   cnt++;for(let h=0;h<3;h++)p[h]+=h===j?a/(a-b):(i>>h)&1
  }
  let point=dim.map(i=>(lo[i]+[x,y,z][i]+p[i]/cnt)*step)
  let normal=dim.map(i=>{let v=point.slice();v[i]+=.25;let a=field(...v);v[i]-=.5;return a-field(...v)})
  V[k]=[point,normal]
  for(let j=0;j<3;j++)if((F[k]<0)!==(F[k+ds[j]]<0)){
   let a=ds[(j+1)%3],b=ds[(j+2)%3]
   if(V[k-a]&&V[k-b]&&V[k-a-b])T.push([k,k-a,k-a-b],[k,k-a-b,k-b])
  }
 }
 cacheKey=key;cacheMesh={V,T}
 }
 const cols=cacheMesh.V.map(([p,n])=>lit(p,n,suit,shade))
 for(let tri of cacheMesh.T)faces.push(tri.map(k=>cols[k]))
}
function tailMesh(o,hip){
 const chain=[[0,6,8]],radii=[],frames=[],n=48,L=o.length||126
 let side=[1,0,0],prevAxis=[0,0,1],spines=[]
 for(let i=0;i<n;i++){
  const t=(i+.5)/n
  const yaw=rad*(o.sweep??68)*Math.sin(Math.PI*.78*t)+rad*(o.curl??25)*Math.sin(2*Math.PI*t)
  const pitch=rad*Math.min(78,(o.seated?-10:-31)-32*si(Math.PI*t*1.65)+ (o.lift||0)*si(Math.PI*t)+79*Math.pow(t,16))
  const dir=[si(yaw)*co(pitch),si(pitch),co(yaw)*co(pitch)]
  chain.push(add(chain[i],mul(norm(lerp([0,0,1],dir,Math.min(1,t*9))),L/n)))
 }
 for(let i=0;i<=n;i++){
  let t=i/n,axis=norm(sub(chain[Math.min(n,i+1)],chain[Math.max(0,i-1)]))
  // Minimal rotation parallel transport, then independent axial roll.
  const c=clamp(dot(prevAxis,axis),-1,1),v=cross(prevAxis,axis)
  if(len(v)>1e-9)side=add(add(mul(side,c),cross(v,side)),mul(v,dot(v,side)/(1+c)))
  side=norm(sub(side,mul(axis,dot(side,axis))))
  prevAxis=axis
  const dorsal0=cross(axis,side),roll=(o.tailRoll||0)*rad*t*t*(3-2*t)
  const lateral=add(mul(side,co(roll)),mul(dorsal0,si(roll)))
  const dorsal=cross(axis,lateral)
  frames.push([lateral,dorsal]);radii.push((8.2-3.8*Math.exp(-t*32))*(1-t)**.87)
  if(i>=2&&i<43&&i%3===2){
   const radius=radii[i],height=3.6*(1-t)*.55
   const foot=add(chain[i],mul(dorsal,radius-.12))
   const tip=add(foot,add(mul(dorsal,height),mul(axis,1.25*(1-t))))
   // A flattened, broad-root fin rather than a tall cylindrical spike.
   surface(7,14,(u,v)=>{
    const z=2*Math.PI*v,k=Math.pow(1-u,.85),mid=lerp(foot,tip,u*u)
    const rim=add(mul(axis,1.85*(1-t)*co(z)),mul(lateral,.85*(1-t)*si(z)))
    return [add(mid,mul(rim,k)),add(mul(axis,.6*co(z)),add(mul(lateral,si(z)),mul(dorsal,.35)))]
   },pearl,boneShade)
   spines.push({i,foot:hip(foot),tip:hip(tip),dorsal:sub(hip(dorsal),hip([0,0,0])),height})
  }
 }
 for(let i=0;i<n;i++)surface(1,18,(u,v)=>{
  const rim=k=>add(mul(frames[k][0],co(2*Math.PI*v)),mul(frames[k][1],si(2*Math.PI*v)))
  let h=lerp(rim(i),rim(i+1),u)
  return [add(lerp(chain[i],chain[i+1],u),mul(h,mix(radii[i],radii[i+1],u))),h]
 },i>=40?[221,194,255]:bone,boneShade)
 if(o.dorsalGuide)for(let i=0;i<43;i++)surface(1,4,(u,v)=>{
  const a=Math.PI/2+(v-.5)*.15, rim=k=>add(mul(frames[k][0],co(a)),mul(frames[k][1],si(a)))
  const h=norm(lerp(rim(i),rim(i+1),u))
  return [add(lerp(chain[i],chain[i+1],u),mul(h,mix(radii[i],radii[i+1],u)+.13)),h]
 },[170,108,210],[108,63,156])
 return {points:chain.map(hip),radii,spines,frames}
}

function buildRig(options={}){
 const parts=[],feet=[],groups=[];groups.elbows={}
 const o={...defaults,...options}
 faces=[];skins=[];markers=[];wingData=[];bounds=[]
 // Waist pivot. Torso, arms and every vertex of both wings use this one transform.
 const back=p=>add([0,19,0],rotate(add(p,[0,20,0]),o.twist,o.lean,o.roll))
 transform=back
 if(o.wings)for(const side of [-1,1]){let f=faces.length,k=skins.length;makeWing(side,o.open/100,0);groups.push([side<0?"左翼":"右翼",faces.slice(f).concat(skins.slice(k))])}
 const skeleton=wingData.map(w=>[w.root,w.elbow,w.wrist,...w.rays.flat()].map(back))
 const pivot=[0,18,1]
 const head=p=>back(add(pivot,rotate(sub(p,pivot),o.headYaw,o.headPitch,o.headRoll)))
 const startHead=faces.length
 transform=head
 const horns=makeHorns(head)
 profile([[14.6,2,3,-2],[17,5.6,7,-1],[22,7.6,9],[28,8,9],[33,6,7],[36,3,4],[37,.1,.1]],pearl)
 ball([0,22,-9],1.1,gold,plum)
 for(const side of [-1,1])rod([side*1.6,24,-8.9],[side*5.1,24,-7.05],.23,.17,plum,shade)
 const endHead=faces.length;groups.push(["头角",faces.slice(startHead)])
 transform=back
 const arms=[makeArm(-1,o.armL,back,true,parts,o),makeArm(1,o.armR,back,true,parts,o)]
 arms.forEach((a,i)=>{let n=i?"右臂":"左臂";groups.elbows[n]=a.points[1];groups.push([n,faces.slice(i?arms[0].end:endHead,a.end)])})
 const ts=faces.length
 torsoMesh(parts)
 groups.push(["胸肩",faces.slice(ts)])
 const startLower=faces.length
 const pelvis=p=>add([0,19,0],rotate(sub(p,[0,19,0]),o.py||0,o.pp||0,o.pr||0))
 const soles=[]
 transform=pelvis
 // Pelvis stays independent of rib cage twist. Hip centres 92 cm above floor.
 ball([0,18,0],8.6,suit,shade,1,.79)
 profile([[-6,10,7,1],[-2,15,10,1],[4,15.6,10.4,1],[10,12.8,9],[17,9.2,6.9],[21,8.6,6.5]])
 groups.push(["骨盆",faces.slice(startLower)]);const legs=[]
 for(const side of [-1,1]){
  const ls=faces.length;const controls=(side>0?o.legR:o.legL) || [side>0?o.right:o.left,1,side>0?o.bendR:o.bendL,0,0]
  limbAngles(controls,[[-40,125],[-20,65],[0,150],[-45,45],[-45,35]])
  const [lift,abduct,kneeBend,yaw,ankleFlex]=controls
  const hip=[side*8,0,0], thigh=p=>add(hip,rotate(p,-side*yaw,lift,side*abduct))
  transform=p=>pelvis(thigh(p))
  // Constant elliptical cross sections in the femur frame, proximal to distal.
  profile([[-45,4.6,4.8],[-39,4.9,5.3],[-30,5.9,6.6],[-20,7.1,8.4],[-12,7.8,9.4],[-6,7.83,9.8],[0,7.8,9.1],[5,6.8,7],[8,3,4]],side>0?[148,220,211]:[191,183,245])
  const knee=thigh([0,-44,0]), shin=p=>add(knee,rotate(p,-side*yaw,lift-kneeBend,side*abduct))
  transform=p=>pelvis(shin(p))
  ball([0,0,0],4.8,pearl,shade)
  profile([[-42,2.9,3],[-36,2.7,3.4],[-26,4,4.9,1],[-16,5.8,6.4,1.6],[-10,5.4,5.5,1],[-4,4.2,4.6],[0,4.5,4.5]],pearl)
  const ankle=shin([0,-42,0])
  transform=p=>pelvis(add(ankle,rotate(p,-side*yaw,lift-kneeBend+ankleFlex,side*abduct)))
  ball([0,0,0],2.9,pearl,shade)
 const fs0=faces.length,ang=(o.toes||0)*rad
 ball([0,-3,0],3,suit,shade,1.08,1.48)
 ball([0,-2.9,-6.3],2.65,suit,shade,1.31,2.9)
 ball([0,-3.9,-12.4],2.1,suit,shade,2.17,1.86)
 let pts=[[-1.6,-6,1.7],[1.6,-6,1.7],[-3.55,-6,-12.4],[3.55,-6,-12.4]]
 for(let i=0;i<5;i++){
 const x=side*[-3.27,-1.27,.52,2.13,3.54][i],r=[1.08,.91,.84,.74,.65][i],l=[3.6,3.7,3.25,2.85,2.28][i]
 let a=[x,-6+r,-14.5+.18*i],b=add(a,[0,l*si(ang),-l*co(ang)])
 ball(a,r,pearl,shade);rod(a,b,r,r,pearl,shade);ball(b,r,pearl,shade)
 pts.push([x,b[1]-r,b[2]])
 }
 soles.push(pts.map(transform));feet.push([fs0,faces.length])
  groups.push([side<0?"左腿":"右腿",faces.slice(ls)]);legs.push([pelvis(hip),pelvis(knee),pelvis(ankle),transform([0,-3,-18.8])])
 }
 transform=pelvis
 const tt=faces.length;const tail=o.tail===false?null:tailMesh(o,pelvis)
 if(tail)groups.push(["尾",faces.slice(tt)]); const tailEnd=faces.length
 const seat=pelvis([0,-9.8,0]),floor=o.seated?-48:-92
 const gaps=soles.map(s=>Math.min(...s.map(p=>p[1]))-floor)
 transform=p=>p
 if(o.support){
  const bar=(x,y,z,w,d,c)=>{for(let a of [-1,1]){
   rod([x-w,y,z+a*d],[x+w,y,z+a*d],.32,.32,c,shade)
   rod([x+a*w,y,z-d],[x+a*w,y,z+d],.32,.32,c,shade)}}
  if(o.seated)bar(0,-9.8,-11,18,16,gold)
  for(let i=0;i<2;i++){let [x,y,z]=lerp(soles[i][0],soles[i][3],.5);bar(x,floor,z,6,13,Math.abs(gaps[i])<.4?teal:gold)}
 }
 const report=assess({arms,legs,tail,soles,back,head,pelvis,skeleton},o)
 report.hits=o.detect?collision(groups):[]
 if(o.support){
 let {com:[x,y,z],hull:h,margin:m}=report,ink=m!=null&&m>=0?teal:[255,95,95]
 h.forEach(([x,z],i)=>{let [u,v]=h[(i+1)%h.length];rod([x,floor,z],[u,floor,v],.45,.45,ink,shade)})
 ball([x,floor+.5,z],1.65,ink,shade)
 for(let j=0;j<10;j++)ball([x,floor+1+j*(y-floor)/10,z],.51,ink,shade)
 }
 if(o.support)for(let [n,p] of report.hits)ball(p,2.2,[255,55,61],[173,22,63])
 // Fit using the same perspective projection for every surface.
 for(const triangles of [faces,skins])for(const tri of triangles)for(const vertex of tri)bounds.push(vertex[0])
 return {report,feet,skeleton,legs,arms,pelvis,tail,gaps,seat,soles,back,head,horns,startHead,endHead,startLower,tt,tailEnd}
}
function render(options,W=900,H=1080){
 const o={...defaults,...options}
 const rig=buildRig(o)
 const center=o.close && !o.cropFromBody?rig.head([0,29,0]):[0,-6,0]
 const yaw=rad*o.az,pitch=rad*o.el,D=o.distance
 function cam(point){
  const [x,y,z]=sub(point,center)
  const a=x*co(yaw)-z*si(yaw),b=x*si(yaw)+z*co(yaw),c=y
  const depth=b*co(pitch)+c*si(pitch)
  if(depth>=D-2)throw Error("相机过近，请增加距离")
  const q=D/(D-depth)
  return [a*q,(b*si(pitch)-c*co(pitch))*q,depth,q]
 }
 const detail=o.detail,idx=detail==="左手"||detail==="左脚"?0:1,arm=rig.arms[idx];if(o.callback)o.callback(rig);const opaque=o.tailOnly?faces.slice(rig.tt,rig.tailEnd):detail?faces.slice(...(detail.endsWith("手")?[arm.start,arm.end]:rig.feet[idx])):o.close?faces.slice(rig.startHead,rig.endHead):o.lowerBody?faces.slice(rig.startLower):o.upperBody?faces.slice(0,rig.startLower):faces
 const frame=o.tailOnly?opaque.flatMap(f=>f.map(v=>v[0])):detail?opaque.flatMap(f=>f.map(v=>v[0])):o.close||o.upperBody||o.lowerBody?[...opaque,...(o.close||o.lowerBody?[]:skins)].flatMap(f=>f.map(v=>v[0])):bounds
 const raw=frame.map(cam),xs=raw.map(x=>x[0]),ys=raw.map(x=>x[1])
 const l=xs.reduce((a,v)=>Math.min(a,v),Infinity),r=xs.reduce((a,v)=>Math.max(a,v),-Infinity),u=ys.reduce((a,v)=>Math.min(a,v),Infinity),b=ys.reduce((a,v)=>Math.max(a,v),-Infinity)
 const S=.88*Math.min(W/(r-l),H/(b-u))
 function project(p){
   const [x,y,z,q]=cam(p)
   return [W*.5+(x-(l+r)/2)*S,H*.5+(y-(u+b)/2)*S,z,q]
 }
 const img={data:new Uint8ClampedArray(W*H*4)},pix=img.data
 const depth=new Float32Array(W*H).fill(-1e6),surfaceZ=new Float32Array(W*H).fill(-1e6),temp=new Uint8ClampedArray(W*H*4)
 function fill(tris,zmap,rgba,transparent){
  const cache=new Map()
  function get(p){if(!cache.has(p))cache.set(p,project(p));return cache.get(p)}
  for(const [[a,c0],[p,c1],[q,c2]] of tris){
   const [ax,ay,az]=get(a),[bx,by,bz]=get(p),[cx,cy,cz]=get(q)
   const x0=Math.max(0,Math.ceil(Math.min(ax,bx,cx))),x1=Math.min(W-1,Math.floor(Math.max(ax,bx,cx)))
   const y0=Math.max(0,Math.ceil(Math.min(ay,by,cy))),y1=Math.min(H-1,Math.floor(Math.max(ay,by,cy)))
   const det=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
   if(Math.abs(det)<.00001)continue
   const m0=(by-cy)/det,m1=(cx-bx)/det,n0=(cy-ay)/det,n1=(ax-cx)/det
   for(let y=y0;y<=y1;y++){
    let U=(x0-cx)*m0+(y-cy)*m1,V=(x0-cx)*n0+(y-cy)*n1
    for(let x=x0;x<=x1;x++,U+=m0,V+=n0){
     if(U<-.00001||V<-.00001||U+V>1.00001)continue
     const T=1-U-V,i=y*W+x,z=D-1/(U/(D-az)+V/(D-bz)+T/(D-cz))
     if(z<=zmap[i]||(transparent&&z<=depth[i]))continue
     zmap[i]=z
     let k=i*4
     for(let j=0;j<3;j++)rgba[k+j]=U*c0[j]+V*c1[j]+T*c2[j]
     rgba[k+3]=255
    }
   }
  }
 }
 // Isolate the local detail from foreground limbs and membranes.
 fill(opaque,depth,pix,false)
 if(!o.tailOnly&&!detail&&!o.close&&!o.lowerBody)fill(skins,surfaceZ,temp,true)
 for(let i=W;i<W*H-W;i++){
  const k=i*4
  if(depth[i]>-1e5){
   const edge=depth[i]-Math.min(depth[i-1],depth[i+1],depth[i-W],depth[i+W])
   if(edge>2.6){pix[k]*=.65;pix[k+1]*=.62;pix[k+2]*=.77}
  }
  if(temp[k+3]){
   const alpha=.68
   if(pix[k+3]){
    for(let j=0;j<3;j++)pix[k+j]=mix(pix[k+j],temp[k+j],alpha)
   }else{
    pix[k]=temp[k];pix[k+1]=temp[k+1];pix[k+2]=temp[k+2];pix[k+3]=255*alpha
   }
  }
 }
 return pix
}
if(typeof module!=='undefined'){
 module.exports={buildRig,render,defaults,armPresets,ARM_REST,LEG_REST}
 if(require.main===module){
  const options=JSON.parse(process.argv[2])
  if(options.detect)options.callback=r=>process.stderr.write(JSON.stringify({
   ...r.report,gaps:r.gaps,tailMin:r.tail?Math.min(...r.tail.points.map((p,i)=>p[1]-r.tail.radii[i]+(options.seated?48:92))):null
  }))
  process.stdout.write(Buffer.from(render(options)))
 }
}