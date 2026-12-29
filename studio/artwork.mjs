// Offline illustration source. Render with lab/render_art.py from a local Vite preview.
import * as T from "three"
import {RoundedBoxGeometry} from "three/examples/jsm/geometries/RoundedBoxGeometry.js"
import {RoomEnvironment} from "three/examples/jsm/environments/RoomEnvironment.js"
import {sculpture} from "./src/sculpture.ts"
export function render(name){
 const canvas=document.createElement('canvas')
 document.body.replaceChildren(canvas)
 if(['range','ready','live'].includes(name)){canvas.width=1210;canvas.height=800;sculpture(canvas,name,true);return canvas.toDataURL("image/webp",.97)}
 const r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true,canvas})
 r.setSize(1000,540)
 const scene=new T.Scene(),camera=new T.OrthographicCamera(-3.5,3.5,1.89,-1.89,.01,50)
 camera.position.set(4,4.4,9);camera.lookAt(0,0,0)
 scene.environment=new T.PMREMGenerator(r).fromScene(new RoomEnvironment()).texture
 scene.environmentIntensity=.64
 r.shadowMap.enabled=true;r.shadowMap.type=T.PCFShadowMap
 const light=new T.DirectionalLight(0xfffaff,2.7)
 light.position.set(-4,7,5);light.castShadow=true;light.shadow.mapSize.set(2048,2048);light.shadow.normalBias=.018
 scene.add(light)
 const floor=new T.Mesh(new T.PlaneGeometry(25,25),new T.ShadowMaterial({opacity:.19,color:0x373063}));floor.rotation.x=-Math.PI/2;floor.position.y=-1.22;floor.receiveShadow=true;scene.add(floor)
 const white=0xf9faff,navy=0x1c245b,gold=0xffad24,sky=0x46bafe,blue=0x3049ed,green=0x05ad81,pink=0xf24280,purple=0x8954fb,orange=0xff6338
 function add(g,x,y,z,col,m=.18){
 let s=new T.Mesh(g,new T.MeshPhysicalMaterial({color:col,metalness:m,roughness:.29,clearcoat:.42}))
 s.position.set(x,y,z);s.castShadow=s.receiveShadow=true;scene.add(s);return s}
 const box=(x,y,z,w,h,d,c,b=.06)=>add(new RoundedBoxGeometry(w,h,d,4,b),x,y,z,c)
 const ball=(x,y,z,r,c)=>add(new T.SphereGeometry(r,48,28),x,y,z,c,.33)
 const cyl=(x,y,z,r,h,c,m=.18)=>add(new T.CylinderGeometry(r,r,h,72),x,y,z,c,m)
 const ring=(x,y,z,r,t,c)=>add(new T.TorusGeometry(r,t,16,88),x,y,z,c,.42)
 function coin(x,y,z,s){
 const group=new T.Group()
 let all=[cyl(0,0,0,.59,.13,gold,.65),ring(0,.077,0,.52,.031,0xffd470)]
 all[1].rotation.x=-Math.PI/2
 for(const [x,z,w,d] of [[0,-.22,.46,.049],[0,-.095,.46,.044],[-.07,.053,.27,.042]]){
 all.push(box(x,.09,z,w,.04,d,0xffdf86,.01))}
 const arc=add(new T.TorusGeometry(.133,.024,10,24,Math.PI),.04,.09,-.081,0xffdf86)
 arc.rotation.set(-Math.PI/2,0,-Math.PI/2);all.push(arc)
 const leg=box(-.025,.09,.18,.37,.045,.053,0xffdf86,.014);leg.rotation.y=-.72;all.push(leg)
 group.add(...all);group.position.set(x,y,z);group.rotation.set(1.26,.1,-.19);group.scale.setScalar(s);scene.add(group)}
 if(name==='bank'){
 box(-.24,-1,0,2.74,.26,1.56,blue);box(-.24,-.8,0,2.45,.16,1.29,white)
 for(let x of [-1.11,-.53,.05,.63]){
 cyl(x,-.12,.32,.176,1.26,white);for(let y of [-.67,.43])cyl(x,y,.32,.237,.12,sky)}
 box(-.24,.62,0,2.69,.25,1.44,blue)
 const shape=new T.Shape();shape.moveTo(-1.33,0);shape.lineTo(0,.68);shape.lineTo(1.33,0);shape.closePath()
 add(new T.ExtrudeGeometry(shape,{depth:1.17,bevelThickness:.07,bevelSize:.06,bevelSegments:4}),-.24,.79,-.57,0x7187ff)
 ball(-.24,1.02,.65,.136,white);coin(1.18,-.27,.96,1.42)
 }else if(name==='shop'){
 box(-.22,-.16,0,2.31,2.02,1.25,green,.2)
 box(-.22,-.01,.28,2.38,1.84,.95,0x50debb,.17)
 for(let z of [-.38,.49]){ring(-.22,.78,z,.56,.077,navy);for(let x of [-.78,.34])ball(x,.79,z+.24,.091,gold)}
 box(-.23,-.05,.765,1.11,.41,.05,white);box(-.23,-.05,.8,.66,.09,.04,green)
 box(1.15,-.36,.96,.98,1.32,.36,orange,.12).rotation.z=-.22;ball(1.04,.04,1.16,.11,white)
 }else if(name==='files'){
 box(-.12,-.18,-.61,2.84,1.9,.29,gold,.12);box(-.9,.75,-.61,1.28,.58,.29,gold,.12)
 for(let i=0;i<3;i++){box(-.13,.08+i*.09,.2-i*.29,2.44,1.95,.14,[white,sky,white][i]);}
 for(let i=0;i<3;i++)box(-.5,.91-i*.21,.28,1.25,.07,.04,blue)
 box(-.12,-.4,.58,2.88,1.46,.27,orange,.14).rotation.x=.24
 ring(1.18,.17,1.21,.6,.106,navy);box(1.8,-.56,1.21,.2,.85,.22,blue).rotation.z=.71
 }else if(name==='access'){
 box(-.35,.04,0,2.46,2.14,.36,blue,.2);box(-.35,.04,.2,2.27,1.93,.15,white,.18)
 box(-.35,.93,0,.89,.44,.48,navy,.15)
 ball(-.84,.25,.33,.32,sky);box(-.84,-.36,.32,.93,.44,.19,blue,.19)
 for(let i=0;i<3;i++)box(.13,.38-i*.23,.32,.69-i*.08,.078,.05,navy)
 ring(1.07,.25,.87,.46,.17,gold);box(1.07,-.63,.87,.31,1.12,.3,gold);for(let y of [-.75,-1.06])box(1.27,y,.87,.51,.17,.28,gold)
 }else if(name==='office'){
 for(const [x,y,z,h,c] of [[-1,-.22,0,1.84,pink],[0,.16,-.4,2.61,purple],[.97,-.41,.18,1.47,orange]]){
 box(x,y,z,.98,h,1,c,.11);box(x,y+h*.5,z,.83,.12,.84,white)
 for(let j=0;j<h/.34-1;j++)for(let i of [-1,1])box(x+i*.18,y+h*.5-.29-j*.34,z+.502,.19,.15,.04,white,.02)
 }
 for(const [x,y] of [[-1,.2],[0,-.46],[1,.2]])ball(x,y,1,.19,gold)
 for(const x of [-.5,.5])box(x,-.13,1,1.23,.075,.074,navy).rotation.z=.58*Math.sign(x)
 }else{
 for(let i=0;i<6;i++){
 const x=(i-2.5)*.53,h=[.56,.96,.77,1.64,1.36,2.26][i]
 box(x,-1.12+h/2,0,.43,h,.96,[sky,blue,purple,blue,sky,blue][i],.09)
 ball(x,-.71+h,.02,.16,i===5?orange:navy)
 if(i){const d=h-[.56,.96,.77,1.64,1.36][i-1];box(x-.265,-.71+h-d/2,.02,Math.hypot(.53,d),.062,.06,navy).rotation.z=Math.atan2(d,.53)}
 }}
 r.render(scene,camera);return canvas.toDataURL('image/webp',.975)
}
