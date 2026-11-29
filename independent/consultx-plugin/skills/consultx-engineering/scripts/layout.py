"""Explicit metre-based draft geometry, SVG/DXF and standalone interactive HTML."""
import argparse
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

NOTICE="CONCEPTUAL DRAFT - ENGINEER_REVIEW_REQUIRED"
def num(x,lo,hi):
    if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:
        raise ValueError("Invalid geometry coordinate or dimension")
    return float(x)
def model(data):
    w=num(data["width_m"],0.1,10000); d=num(data["depth_m"],0.1,10000)
    h=num(data["height_m"],0.1,300)
    def point(v,dim):
        if not isinstance(v,list) or len(v)!=dim: raise ValueError("Invalid point")
        return [num(x,0,lim) for x,lim in zip(v,[w,d,h][:dim])]
    def pair(v,dim):
        if not isinstance(v,list) or len(v)!=2: raise ValueError("Invalid segment")
        p,q=[point(x,dim) for x in v]
        if p==q: raise ValueError("Zero length segment")
        return [p,q]
    for k in ("walls","pipes","sprinklers"):
        if not isinstance(data.get(k,[]),list) or len(data.get(k,[]))>5000: raise ValueError("Invalid or excessive geometry")
    walls=[pair(v,2) for v in data.get("walls",[])]
    pipes=[pair(v,3) for v in data.get("pipes",[])]
    sprinklers=[point(v,3) for v in data.get("sprinklers",[])]
    # Exterior is the rectangular extent; no doors, obstructions or structural semantics implied.
    return dict(width_m=w,depth_m=d,height_m=h,walls=walls,pipes=pipes,sprinklers=sprinklers,
                status="CONCEPTUAL_VISUALIZATION",approval="ENGINEER_REVIEW_REQUIRED",
                limitations=["Explicit rectangular envelope and supplied geometry only; no CAD reconstruction, coverage, clashes, code or hydraulic validation."])
def svg(m):
    w,d=m["width_m"],m["depth_m"]
    scale=800/max(w,d); pad=48; W=w*scale+2*pad; H=d*scale+2*pad+50
    def xy(p):return (pad+p[0]*scale,pad+(d-p[1])*scale)
    def line(p,q,c,sw):
        x,y=xy(p);X,Y=xy(q)
        return f'<line x1="{x:.4f}" y1="{y:.4f}" x2="{X:.4f}" y2="{Y:.4f}" stroke="{c}" stroke-width="{sw}"/>'
    items=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.3f} {H:.3f}">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<text x="15" y="22" font-family="sans-serif" font-size="13">{NOTICE}</text>',
        f'<rect x="{pad}" y="{pad}" width="{w*scale}" height="{d*scale}" fill="#f1f5f9" stroke="#334155" stroke-width="2"/>']
    items += [line(p,q,"#334155",2) for p,q in m["walls"]]
    items += [line(p,q,"#b91c1c",2) for p,q in m["pipes"]]
    for p in m["sprinklers"]:
        x,y=xy(p); items.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="4" fill="#f59e0b" stroke="#78350f"/>')
    items += [f'<text x="15" y="{H-30:.2f}" font-family="sans-serif" font-size="12">{w:g} m x {d:g} m | Plan projection</text>',
              f'<text x="15" y="{H-12:.2f}" font-family="sans-serif" font-size="11">Gray: walls | Red: pipes | Amber: sprinklers (system colors, not pressure)</text>','</svg>']
    return '\n'.join(items)
def dxf(m):
    # Minimal R2000 ASCII DXF; all coordinates in metres.
    a=[]
    def add(*v): a.extend(str(x) for x in v)
    add(0,"SECTION",2,"HEADER",9,"$ACADVER",1,"AC1015",9,"$INSUNITS",70,6,0,"ENDSEC")
    add(0,"SECTION",2,"TABLES",0,"TABLE",2,"LAYER",70,5)
    for name,col in [("0",7),("WALL",7),("PIPE",1),("SPRINKLER",2),("NOTICE",7)]:
        add(0,"LAYER",2,name,70,0,62,col,6,"CONTINUOUS")
    add(0,"ENDTAB",0,"ENDSEC",0,"SECTION",2,"ENTITIES")
    def line(p,q,layer):
        p=list(p)+[0]*(3-len(p));q=list(q)+[0]*(3-len(q))
        add(0,"LINE",8,layer,10,p[0],20,p[1],30,p[2],11,q[0],21,q[1],31,q[2])
    w,d=m["width_m"],m["depth_m"]
    corners=[[0,0],[w,0],[w,d],[0,d],[0,0]]
    for p,q in zip(corners,corners[1:]): line(p,q,"WALL")
    for p,q in m["walls"]: line(p,q,"WALL")
    for p,q in m["pipes"]: line(p,q,"PIPE")
    for x,y,z in m["sprinklers"]:
        add(0,"CIRCLE",8,"SPRINKLER",10,x,20,y,30,z,40,0.075)
    add(0,"TEXT",8,"NOTICE",10,0,20,-0.5,30,0,40,0.25,1,NOTICE,0,"ENDSEC",0,"EOF")
    return '\n'.join(a)+'\n'
def html(m):
    # No external URLs or libraries, model contains validated numeric geometry only.
    template=r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ConsultX | Conceptual 3D draft</title><style>
body{font:15px system-ui;margin:0;background:#0f172a;color:#e2e8f0} header{padding:14px 18px;background:#172554}
h1{font-size:20px;margin:0 0 6px} small{color:#fcd34d} #controls{display:flex;flex-wrap:wrap;gap:14px;align-items:center;padding:12px 18px} button{padding:7px 12px;cursor:pointer} canvas{width:100%;height:70vh;display:block;touch-action:none;background:#111827} footer{padding:14px 18px;font-size:13px}
</style><header><h1>ConsultX Engineering | 3D Draft</h1><small>CONCEPTUAL VISUALIZATION — ENGINEER_REVIEW_REQUIRED</small></header>
<div id="controls"><label><input id="walls" type="checkbox" checked> Walls</label><label><input id="pipes" type="checkbox" checked> Pipes</label><label><input id="sprinklers" type="checkbox" checked> Sprinklers</label><label>Zoom <input id="zoom" type="range" min="0.4" max="3" step=".05" value="1"></label><button id="reset">Reset view</button><button id="save">Export PNG</button></div>
<canvas id="scene" aria-label="Interactive conceptual three dimensional line model"></canvas>
<footer>Drag to orbit; use zoom slider. Grey: walls; red: pipes; amber: sprinklers. Colors identify systems, not hydraulic pressure. Geometry is explicit input only; no code, spacing, collision or hydraulic validation. Dimensions in metres.</footer>
<script>
const m=__MODEL__, c=document.getElementById('scene'),ctx=c.getContext('2d');
let yaw=-.65,pitch=.65,drag=null;
const $=id=>document.getElementById(id);
function draw(){
 const W=c.clientWidth,H=c.clientHeight,r=window.devicePixelRatio||1;
 c.width=Math.round(W*r);c.height=Math.round(H*r);ctx.setTransform(r,0,0,r,0,0);
 ctx.fillStyle='#111827';ctx.fillRect(0,0,W,H);
 const w=m.width_m,d=m.depth_m,h=m.height_m;
 const scale=Math.min(W,H)*.74/Math.hypot(w,d,h)*Number($('zoom').value);
 function project(p){
  let x=p[0]-w/2,y=p[1]-d/2,z=p[2]-h/2;
  let u=x*Math.cos(yaw)-y*Math.sin(yaw),v=x*Math.sin(yaw)+y*Math.cos(yaw);
  return [W/2+u*scale,H/2+(v*Math.sin(pitch)-z*Math.cos(pitch))*scale];
 }
 function line(p,q,col,width){let a=project(p),b=project(q);ctx.strokeStyle=col;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();}
 let corners=[[0,0],[w,0],[w,d],[0,d]];
 if($('walls').checked){
  for(let i=0;i<4;i++){
   let a=corners[i],b=corners[(i+1)%4];
   line([...a,0],[...b,0],'#94a3b8',2);line([...a,h],[...b,h],'#64748b',1);line([...a,0],[...a,h],'#64748b',1);
  }
  for(let [a,b] of m.walls){line([...a,0],[...b,0],'#94a3b8',2);line([...a,h],[...b,h],'#64748b',1);line([...a,0],[...a,h],'#64748b',1);line([...b,0],[...b,h],'#64748b',1);}
 }
 if($('pipes').checked)for(let [a,b] of m.pipes)line(a,b,'#ef4444',3);
 if($('sprinklers').checked)for(let p of m.sprinklers){let [x,y]=project(p);ctx.fillStyle='#fbbf24';ctx.beginPath();ctx.arc(x,y,4,0,Math.PI*2);ctx.fill();}
 ctx.fillStyle='#e2e8f0';ctx.font='13px system-ui';ctx.fillText(`${w} × ${d} × ${h} m | Draft only`,14,20);
 ctx.fillStyle='#fcd34d';ctx.font='11px system-ui';ctx.fillText('ENGINEER_REVIEW_REQUIRED',14,38);
}
c.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY];c.setPointerCapture(e.pointerId)});
c.addEventListener('pointermove',e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.008;pitch=Math.max(.05,Math.min(1.52,pitch+(e.clientY-drag[1])*.008));drag=[e.clientX,e.clientY];draw()});
for(let n of ['pointerup','pointercancel','lostpointercapture'])c.addEventListener(n,()=>{drag=null});
for(let id of ['walls','pipes','sprinklers','zoom'])$(id).addEventListener('input',draw);
$('reset').onclick=()=>{yaw=-.65;pitch=.65;$('zoom').value=1;draw()};
$('save').onclick=()=>{let a=document.createElement('a');a.download='consultx-draft.png';a.href=c.toDataURL('image/png');a.click()};
window.addEventListener('resize',draw);draw();
</script></html>"""
    return template.replace("__MODEL__",json.dumps(m,allow_nan=False).replace("<","\\u003c"))
def export(data,out):
    m=model(data);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,content in [("layout.svg",svg(m)),("layout.dxf",dxf(m)),("viewer.html",html(m)),
                         ("model.json",json.dumps(m,indent=2,allow_nan=False))]:
        (out/name).write_text(content,encoding="utf-8")
    return m
def main():
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);p.add_argument("output_dir",type=Path)
    a=p.parse_args();export(json.loads(a.input.read_text(encoding="utf-8")),a.output_dir)
if __name__=="__main__":main()
