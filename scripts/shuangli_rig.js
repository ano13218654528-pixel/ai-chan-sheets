'use strict'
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
 hug:[[75,40,85,90,15,0],[75,40,85,90,15,0]],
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
  const ring=(t,v)=>{
   const tangent=norm(sub(axis(t+.001),axis(t-.001)))
   const a=norm(cross(tangent,[0,0,1])),b=cross(tangent,a)
   const u=2*Math.PI*v
   const normal=add(mul(a,co(u)),mul(b,si(u)))
   const r=2.78*(1-t)**.83*(1+.06*co(6*u))*(1-.085*co(t*14*Math.PI))
   return [mirror(add(axis(t),mul(normal,r))),mirror(normal)]
  }
  for(let i=0;i<7;i++){
   surface(5,18,(u,v)=>ring((i+u)/7,v),bone,[155,126,197])
   if(i)surface(1,18,(u,v)=>{const [p,n]=ring((i+.076*u)/7,v);return [add(p,mul(n,.044)),n]},[207,186,229],[107,86,158])
  }
  curves.push(Array.from({length:71},(_,k)=>head(mirror(axis(k/70)))))
 }
 return curves
}
// Orthonormal limb frame; each link has a fixed length. No IK or finger articulation.
function limbAngles(values,limits){
 if(!Array.isArray(values)||values.length!==limits.length||
    values.some((v,i)=>!Number.isFinite(v)||v<limits[i][0]||v>limits[i][1]))
  throw Error("四肢关节参数超出范围")
 return values.map(v=>v*rad)
}
function makeArm(side,values,back){
 const [e,p,b,t,r,w]=limbAngles(values,[[0,175],[-90,180],[0,145],[-180,180],[-90,90],[-60,60]])
 const A=[side*15,5,0]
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
 ball(A,4.6,suit,shade);rod(A,B,4.5,3.1,suit,shade);ball(B,3.15,suit,shade)
 rod(B,C,3.1,2.1,pearl,shade);ball(C,2.1,pearl,shade)
 // A simple palm/finger envelope plus thumb direction, not a finger rig.
 const mid=add(C,mul(hand,7.75))
 surface(9,14,(u,v)=>{
  const a=Math.PI*(u-.5),q=v*2*Math.PI
  const x=add(mul(wide,co(a)*co(q)),mul(pad,co(a)*si(q)))
  return [add(mid,add(mul(hand,7.75*si(a)),add(mul(wide,3.45*co(a)*co(q)),mul(pad,1.65*co(a)*si(q))))),add(mul(hand,si(a)),x)]
 },pearl,shade)
 const thumb=add(add(C,mul(hand,4.8)),mul(wide,2.3))
 const thumbTip=add(add(C,mul(hand,9.7)),mul(wide,4.25))
 rod(thumb,thumbTip,1.25,.65,pearl,shade);ball(thumbTip,.65,pearl,shade)
 return {points:[A,B,C,D].map(back), palm:back(add(C,mul(pad,4))), thumb:back(thumbTip)}
}
function buildRig(options={}){
 const o={...defaults,...options}
 faces=[];skins=[];markers=[];wingData=[];bounds=[]
 // Waist pivot. Torso, arms and every vertex of both wings use this one transform.
 const back=p=>add([0,19,0],rotate(add(p,[0,20,0]),o.twist,o.lean,o.roll))
 transform=back
 profile([[-24,8.4,6.1],[-20,8.6,6.5],[-14,10,7.8],[-6,13,9],[0,14.7,9.5],[6,16,8],[9,14,6],[12,5,4],[15,4,4]])
 if(o.wings)for(const side of [-1,1])makeWing(side,o.open/100,0)
 const skeleton=wingData.map(w=>[w.root,w.elbow,w.wrist,...w.rays.flat()].map(back))
 const pivot=[0,18,1]
 const head=p=>back(add(pivot,rotate(sub(p,pivot),o.headYaw,o.headPitch,o.headRoll)))
 const startHead=faces.length
 transform=head
 const horns=makeHorns(head)
 profile([[14.6,2,3,-2],[17,5.6,7,-1],[22,7.6,9],[28,8,9],[33,6,7],[36,3,4],[37,.1,.1]],pearl)
 ball([0,22,-9],1.1,gold,plum)
 for(const side of [-1,1])rod([side*1.6,24,-8.9],[side*5.1,24,-7.05],.23,.17,plum,shade)
 const endHead=faces.length
 transform=back
 const arms=[makeArm(-1,o.armL,back),makeArm(1,o.armR,back)]
 const startLower=faces.length
 transform=p=>p
 // Pelvis stays independent of rib cage twist. Hip centres 92 cm above floor.
 ball([0,18,0],8.6,suit,shade,1,.79)
 profile([[-6,10,7,1],[-2,15,10,1],[4,15.6,10.4,1],[10,12.8,9],[17,9.2,6.9],[21,8.6,6.5]])
 const legs=[]
 for(const side of [-1,1]){
  const controls=(side>0?o.legR:o.legL) || [side>0?o.right:o.left,1,side>0?o.bendR:o.bendL,0,0]
  limbAngles(controls,[[-40,125],[-20,65],[0,150],[-45,45],[-45,35]])
  const [lift,abduct,kneeBend,yaw,ankleFlex]=controls
  const hip=[side*8,0,0], thigh=p=>add(hip,rotate(p,-side*yaw,lift,side*abduct))
  transform=thigh
  // Constant elliptical cross sections in the femur frame, proximal to distal.
  profile([[-45,4.6,4.8],[-39,4.9,5.3],[-30,5.9,6.6],[-20,7.1,8.4],[-12,7.9,9.4],[-6,8.1,9.8],[0,7.9,9.1],[5,6.8,7],[8,3,4]],side>0?[148,220,211]:[191,183,245])
  const knee=thigh([0,-44,0]), shin=p=>add(knee,rotate(p,-side*yaw,lift-kneeBend,side*abduct))
  transform=shin
  ball([0,0,0],4.8,pearl,shade)
  profile([[-42,2.9,3],[-36,2.7,3.4],[-26,4,4.9,1],[-16,5.8,6.4,1.6],[-10,5.4,5.5,1],[-4,4.2,4.6],[0,4.5,4.5]],pearl)
  const ankle=shin([0,-42,0])
  transform=p=>add(ankle,rotate(p,-side*yaw,lift-kneeBend+ankleFlex,side*abduct))
  ball([0,0,0],2.9,pearl,shade)
  profile([[-6,4.2,11.5,-7],[-3,4.4,11.8,-7],[0,3.3,6,-2],[2,2.7,3]],suit)
  legs.push([hip,knee,ankle,transform([0,-3,-18.8])])
 }
 // Fit using the same perspective projection for every surface.
 for(const triangles of [faces,skins])for(const tri of triangles)for(const vertex of tri)bounds.push(vertex[0])
 return {skeleton,legs,arms,back,head,horns,startHead,endHead,startLower}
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
 const opaque=o.close?faces.slice(rig.startHead,rig.endHead):o.lowerBody?faces.slice(rig.startLower):o.upperBody?faces.slice(0,rig.startLower):faces
 const frame=o.close||o.upperBody||o.lowerBody?[...opaque,...(o.close||o.lowerBody?[]:skins)].flatMap(f=>f.map(v=>v[0])):bounds
 const raw=frame.map(cam),xs=raw.map(x=>x[0]),ys=raw.map(x=>x[1])
 const l=xs.reduce((a,v)=>Math.min(a,v),Infinity),r=xs.reduce((a,v)=>Math.max(a,v),-Infinity),u=ys.reduce((a,v)=>Math.min(a,v),Infinity),b=ys.reduce((a,v)=>Math.max(a,v),-Infinity)
 const S=Math.min(.83*W/(r-l),.79*H/(b-u))
 function project(p){
   const [x,y,z,q]=cam(p)
   return [W*.5+(x-(l+r)*.5)*S,H*.5+(y-(u+b)*.5)*S,z,q]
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
 if(!o.close&&!o.lowerBody)fill(skins,surfaceZ,temp,true)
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
 if(require.main===module)process.stdout.write(Buffer.from(render(JSON.parse(process.argv[2]))))
}
