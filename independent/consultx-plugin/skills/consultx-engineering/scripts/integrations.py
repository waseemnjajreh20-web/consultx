"""Optional, cloud-executable engineering adapters. No subscription or desktop.

All dimensional inputs use SI as named. Exports are conceptual, never approved
construction models. Optional imports occur inside adapters, not during core use.
"""
from __future__ import annotations
import importlib.metadata
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

from engineering import number, REVIEW, BAR_PER_M
import layout

PACKAGES = {
    'ifcopenshell': ('ifcopenshell', 'LGPL-3.0-or-later'),
    'ezdxf': ('ezdxf', 'MIT'), 'wntr': ('wntr', 'BSD-3-Clause'),
    'shapely': ('shapely', 'BSD-3-Clause'), 'trimesh': ('trimesh', 'MIT'),
    'pymupdf': ('fitz', 'AGPL-3.0-or-later OR commercial'),
    'pytesseract': ('pytesseract', 'Apache-2.0'),
}

def capabilities():
    result = {}
    for distribution, (module, license_name) in PACKAGES.items():
        available = importlib.util.find_spec(module) is not None
        try: version = importlib.metadata.version(distribution) if available else None
        except importlib.metadata.PackageNotFoundError: version = None
        result[distribution] = dict(status='AVAILABLE' if available else 'UNAVAILABLE',
                                    version=version, license=license_name,
                                    acceptance='NOT_TESTED_BY_DISCOVERY')
    result['sqlite-fts5'] = dict(status='UNAVAILABLE', version=sqlite3.sqlite_version,
                                 license='Public domain', acceptance='NOT_TESTED_BY_DISCOVERY')
    with sqlite3.connect(':memory:') as c:
        try:
            c.execute('CREATE VIRTUAL TABLE test USING fts5(text)')
            c.execute('INSERT INTO test VALUES (?)', ('hydraulic sprinkler',))
            assert c.execute("SELECT count(*) FROM test WHERE test MATCH 'sprinkler'").fetchone()[0] == 1
            result['sqlite-fts5'].update(status='AVAILABLE', acceptance='EXECUTED_SMOKE_TEST')
        except sqlite3.OperationalError: pass
    for binary in ('tesseract', 'fds', 'smokeview', 'cfast'):
        result[binary] = dict(status='AVAILABLE' if shutil.which(binary) else 'UNAVAILABLE',
                              acceptance='NOT_TESTED_BY_DISCOVERY')
    return result

def hydraulic_network(nodes, pipes):
    """EPANET 2.2 steady-state fixed-demand pipes/reservoirs, SI inputs.

    nodes: {id, head_m} reservoirs or {id, elevation_m, demand_lpm} junctions.
    pipes: {id, from, to, length_m, inside_diameter_mm, hazen_williams_c}.
    No implicit pressure minimum or code-compliance decision is made.
    """
    import wntr
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= 1000:
        raise ValueError('Require 2–1000 nodes')
    if not isinstance(pipes, list) or not 1 <= len(pipes) <= 2000:
        raise ValueError('Require 1–2000 pipes')
    def identifier(value):
        if not isinstance(value, str) or not value or len(value) > 31 or not value.isascii() or not all(c.isalnum() or c in '_-' for c in value):
            raise ValueError('IDs must contain 1–31 ASCII letters, digits, underscores or hyphens')
        return value
    wn = wntr.network.WaterNetworkModel()
    seen = set(); reservoirs = 0; junctions = []
    for n in nodes:
        i = identifier(n['id'])
        if i in seen: raise ValueError('Duplicate node')
        seen.add(i)
        if 'head_m' in n:
            if 'demand_lpm' in n or 'elevation_m' in n: raise ValueError('Ambiguous reservoir input')
            wn.add_reservoir(i, base_head=number(n['head_m'], 'head_m', -1000, 10000))
            reservoirs += 1
        else:
            wn.add_junction(i, base_demand=number(n['demand_lpm'], 'demand_lpm', 0, 1e6)/60000,
                            elevation=number(n['elevation_m'], 'elevation_m', -1000, 10000))
            junctions.append(i)
    if not reservoirs or not junctions: raise ValueError('Require reservoir and junction')
    links=set(); graph={n:set() for n in seen}
    for p in pipes:
        i=identifier(p['id']); a=p['from']; b=p['to']
        if i in links or a not in seen or b not in seen or a == b: raise ValueError('Invalid pipe topology')
        links.add(i); graph[a].add(b); graph[b].add(a)
        wn.add_pipe(i,a,b,length=number(p['length_m'],'length_m',.001,1e5),
                    diameter=number(p['inside_diameter_mm'],'inside_diameter_mm',5,3000)/1000,
                    roughness=number(p['hazen_williams_c'],'hazen_williams_c',10,200),minor_loss=0)
    reached={next(iter(seen))}; pending=list(reached)
    for i in pending:
        for j in graph[i]-reached: reached.add(j); pending.append(j)
    if reached != seen: raise ValueError('Disconnected network')
    wn.options.time.duration=0
    wn.options.hydraulic.headloss='H-W'
    wn.options.hydraulic.demand_model='DDA'
    wn.options.hydraulic.accuracy=1e-8
    wn.options.hydraulic.trials=200
    with tempfile.TemporaryDirectory(prefix='consultx-epanet-') as td:
        results=wntr.sim.EpanetSimulator(wn).run_sim(file_prefix=str(Path(td)/'network'),
                                                   version=2.2, convergence_error=True)
    if results.error_code not in (None,0): raise RuntimeError(f'EPANET failed: {results.error_code}')
    pressures={i:float(results.node['pressure'].loc[0,i]) for i in junctions}
    flows={i:float(results.link['flowrate'].loc[0,i])*60000 for i in links}
    if not all(math.isfinite(x) for x in list(pressures.values())+list(flows.values())):
        raise RuntimeError('Nonfinite EPANET result')
    residuals={i:sum((flows[p['id']] if p['to']==i else -flows[p['id']] if p['from']==i else 0) for p in pipes)-next(n['demand_lpm'] for n in nodes if n['id']==i) for i in junctions}
    if max(abs(v) for v in residuals.values()) > .01: raise RuntimeError('Continuity residual exceeds 0.01 L/min')
    return dict(approval=REVIEW, method='EPANET 2.2 via WNTR; steady-state H-W fixed demand',
                pressure_m=pressures, pressure_bar={i:p*BAR_PER_M for i,p in pressures.items()},
                flow_lpm=flows, continuity_residual_lpm=residuals,
                warnings=['No sprinkler pressure-dependent discharge, pumps, fire criteria, transients or demand-area selection in this adapter.']+
                         (['Negative pressure: fixed demand is infeasible.'] if min(pressures.values())<0 else []))

def inspect_dxf(path):
    import ezdxf
    doc=ezdxf.readfile(str(path)); audit=doc.audit()
    if audit.has_errors: raise ValueError('DXF audit failed')
    if doc.units != 6: raise ValueError('DXF units are not metres; explicit conversion required')
    return dict(approval=REVIEW, units='m', counts={kind:len(doc.modelspace().query(kind)) for kind in ('LINE','CIRCLE','TEXT')},
                audit_errors=len(audit.errors), audit_fixes=len(audit.fixes))

def export_ifc(data, path):
    """IFC4 spatial hierarchy with explicit metre geometry, conceptual proxies."""
    import ifcopenshell
    import ifcopenshell.api
    import numpy as np
    m=layout.model(data)
    f=ifcopenshell.api.run('project.create_file', version='IFC4')
    project=ifcopenshell.api.run('root.create_entity',f,ifc_class='IfcProject',name='ConsultX conceptual draft')
    unit=ifcopenshell.api.run('unit.add_si_unit',f,unit_type='LENGTHUNIT')
    ifcopenshell.api.run('unit.assign_unit',f,units=[unit])
    context=ifcopenshell.api.run('context.add_context',f,context_type='Model')
    body=ifcopenshell.api.run('context.add_context',f,context_type='Model',context_identifier='Body',target_view='MODEL_VIEW',parent=context)
    site=ifcopenshell.api.run('root.create_entity',f,ifc_class='IfcSite',name='Concept site')
    building=ifcopenshell.api.run('root.create_entity',f,ifc_class='IfcBuilding',name='Concept building')
    storey=ifcopenshell.api.run('root.create_entity',f,ifc_class='IfcBuildingStorey',name='Concept level')
    for parent,child in ((project,site),(site,building),(building,storey)):
        ifcopenshell.api.run('aggregate.assign_object',f,products=[child],relating_object=parent)
    # Proxies deliberately avoid asserting wall/pipe/sprinkler design semantics.
    for i,(a,b) in enumerate(m['pipes']):
        a=np.array(a); delta=np.array(b)-a; length=float(np.linalg.norm(delta))
        item=ifcopenshell.api.run('root.create_entity',f,ifc_class='IfcBuildingElementProxy',name=f'Concept pipe {i+1}')
        rep=ifcopenshell.api.run('geometry.add_wall_representation',f,context=body,length=length,height=.05,thickness=.05)
        ifcopenshell.api.run('geometry.assign_representation',f,product=item,representation=rep)
        x=delta/length; seed=np.array([0.,0.,1.]) if abs(x[2])<.95 else np.array([0.,1.,0.])
        y=np.cross(seed,x); y/=np.linalg.norm(y); z=np.cross(x,y)
        matrix=np.eye(4); matrix[:3,:3]=np.column_stack((x,y,z)); matrix[:3,3]=a
        ifcopenshell.api.run('geometry.edit_object_placement',f,product=item,matrix=matrix,is_si=True)
        ifcopenshell.api.run('spatial.assign_container',f,products=[item],relating_structure=storey)
        pset=ifcopenshell.api.run('pset.add_pset',f,product=item,name='ConsultXStatus')
        ifcopenshell.api.run('pset.edit_pset',f,pset=pset,properties={'Approval':REVIEW,'Classification':'CONCEPTUAL','Units':'m'})
    f.write(str(path))
    check=ifcopenshell.open(str(path))
    if len(check.by_type('IfcBuildingElementProxy')) != len(m['pipes']): raise RuntimeError('IFC round-trip count mismatch')
    return dict(approval=REVIEW,status='CONCEPTUAL',schema=check.schema,units='m',proxies=len(m['pipes']),
                limitations=['Only supplied pipe centre lines exported as rectangular conceptual proxies; no MEP connectivity or code compliance.'])

def export_glb(data,path):
    import numpy as np
    import trimesh
    m=layout.model(data); scene=trimesh.Scene()
    # Transparent conceptual envelope; actual dimensions in metres.
    mesh=trimesh.creation.box(extents=[m['width_m'],m['depth_m'],m['height_m']])
    mesh.apply_translation([m['width_m']/2,m['depth_m']/2,m['height_m']/2]); mesh.visual.face_colors=[150,170,200,45]
    scene.add_geometry(mesh,node_name='conceptual-envelope')
    for i,(a,b) in enumerate(m['pipes']):
        mesh=trimesh.creation.cylinder(radius=.025,segment=np.array([a,b]),sections=12)
        mesh.visual.face_colors=[220,40,40,255];scene.add_geometry(mesh,node_name=f'concept-pipe-{i+1}')
    scene.metadata.update(approval=REVIEW,units='m',classification='CONCEPTUAL')
    payload=scene.export(file_type='glb');Path(path).write_bytes(payload)
    check=trimesh.load(str(path),force='scene')
    if len(check.geometry)!=len(scene.geometry):raise RuntimeError('GLB round-trip count mismatch')
    return dict(approval=REVIEW,units='m',classification='CONCEPTUAL',geometry_count=len(check.geometry),bounds=check.bounds.tolist())

def plan_geometry(data):
    from shapely.geometry import Polygon,LineString
    m=layout.model(data)
    envelope=Polygon([(0,0),(m['width_m'],0),(m['width_m'],m['depth_m']),(0,m['depth_m'])])
    wall_lengths=[LineString(points).length for points in m['walls']]
    return dict(approval=REVIEW,units='m',floor_area_m2=envelope.area,interior_wall_length_m=sum(wall_lengths),
                status='EXPLICIT_GEOMETRY_ONLY',limitations=['No automatic exits, travel paths, coverage or code assessment.'])

def extract_pdf(path,max_pages=100):
    import fitz
    max_pages=int(number(max_pages,'max_pages',1,1000))
    path=Path(path)
    if path.stat().st_size>100*1024*1024:raise ValueError('PDF exceeds 100 MiB limit')
    with fitz.open(path) as doc:
        if doc.needs_pass:raise ValueError('Encrypted PDF requires authorized decryption')
        if len(doc)>max_pages:raise ValueError('PDF exceeds explicit page limit')
        return dict(source=str(path),pages=[dict(pdf_page=i+1,text=page.get_text('text')) for i,page in enumerate(doc)],
                    page_count=len(doc),verification='EXTRACTED_NOT_NORMATIVE_VERIFICATION')

def ocr_image(path,language='eng',timeout_seconds=30):
    """Explicit local/cloud Tesseract execution; never shell-interpolates input."""
    from PIL import Image
    if language not in ('eng','ara','eng+ara','ara+eng'):raise ValueError('Unsupported OCR language selection')
    timeout=number(timeout_seconds,'timeout_seconds',1,120)
    path=Path(path)
    if path.stat().st_size>20*1024*1024:raise ValueError('Image exceeds 20 MiB limit')
    with Image.open(path) as im:
        if im.width*im.height>40_000_000:raise ValueError('Image exceeds pixel limit')
    binary=shutil.which('tesseract')
    if not binary:raise RuntimeError('Tesseract is unavailable')
    run=subprocess.run([binary,str(path),'stdout','-l',language,'--psm','6'],capture_output=True,text=True,timeout=timeout,check=True)
    return dict(text=run.stdout,language=language,verification='OCR_REQUIRES_VISUAL_VERIFICATION',approval=REVIEW)

def threejs_scene(data):
    """Three.js ObjectLoader-compatible explicit line model, metres, no CDN."""
    m=layout.model(data)
    positions=[]
    w,d,h=m['width_m'],m['depth_m'],m['height_m']
    corners=[[0,0,0],[w,0,0],[w,d,0],[0,d,0]]
    for k in range(4):
        a,b=corners[k],corners[(k+1)%4]
        positions += a+b+[a[0],a[1],h]+[b[0],b[1],h]+a+[a[0],a[1],h]
    for a,b in m['pipes']:positions+=a+b
    for a,b in m['walls']:positions+=a+[0]+b+[0]
    return dict(metadata={'version':4.6,'type':'Object','generator':'ConsultX Engineering'},
                geometries=[{'uuid':'geometry-consultx','type':'BufferGeometry','data':{'attributes':{'position':{'itemSize':3,'type':'Float32Array','array':positions,'normalized':False}}}}],
                materials=[{'uuid':'material-consultx','type':'LineBasicMaterial','color':0xE87171}],
                object={'uuid':'scene-consultx','type':'Scene','userData':{'approval':REVIEW,'classification':'CONCEPTUAL','units':'m'},
                        'children':[{'uuid':'lines-consultx','type':'LineSegments','geometry':'geometry-consultx','material':'material-consultx'}]})

def threejs_html(data):
    m=layout.model(data)
    vendor=Path(__file__).resolve().parents[3]/'assets'/'vendor'/'three.bundle.js'
    if not vendor.is_file():raise RuntimeError('Bundled Three.js asset unavailable')
    # Model is validated numeric data; vendor is the fixed MIT distribution.
    code=vendor.read_text(encoding='utf-8').replace('</script','<\\/script')
    scene=json.dumps(threejs_scene(data),allow_nan=False).replace('<','\\u003c')
    dimensions=json.dumps([m['width_m'],m['depth_m'],m['height_m']])
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ConsultX Three.js Concept</title>
<style>body{margin:0;background:#101827;color:white;font:16px system-ui}header{padding:16px}canvas{display:block;width:100%;height:75vh}button,input{margin:8px}</style>
<header>CONCEPTUAL — ENGINEER_REVIEW_REQUIRED<br><label>Orbit <input id="orbit" type="range" min="0" max="360" value="40"></label><label>Zoom <input id="zoom" type="range" min="0.5" max="3" step="0.1" value="1"></label><button id="reset">Reset</button><span id="status">Metres; explicit geometry only. No coverage or hydraulic validation.</span></header><canvas id="view" aria-label="Conceptual 3D model"></canvas>
<script>'''+code+'''</script><script>
const scene=new THREE.ObjectLoader().parse('''+scene+''');const dimensions='''+dimensions+''';
const canvas=document.getElementById('view');
try {const renderer=new THREE.WebGLRenderer({canvas,antialias:true});renderer.setClearColor(0x101827);
const camera=new THREE.PerspectiveCamera(45,1,.01,100000);const center=new THREE.Vector3(...dimensions.map(v=>v/2));const radius=Math.hypot(...dimensions)*1.5;
function draw(){const w=canvas.clientWidth,h=canvas.clientHeight;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();let theta=Number(document.getElementById('orbit').value)*Math.PI/180;let r=radius/Number(document.getElementById('zoom').value);camera.up.set(0,0,1);camera.position.set(center.x+r*Math.cos(theta),center.y+r*Math.sin(theta),center.z+r*.6);camera.lookAt(center);renderer.render(scene,camera)}
for (const id of ['orbit','zoom']) document.getElementById(id).addEventListener('input',draw);document.getElementById('reset').onclick=()=>{document.getElementById('orbit').value=40;document.getElementById('zoom').value=1;draw()};window.addEventListener('resize',draw);draw();
} catch(e){document.getElementById('status').textContent='WebGL unavailable. Use the dependency-free canvas viewer or SVG export.'}
</script></html>'''

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=['status','hydraulics','dxf-inspect','ifc','glb','geometry','pdf','ocr','threejs'])
    p.add_argument('input',nargs='?',type=Path)
    p.add_argument('output',nargs='?',type=Path)
    a=p.parse_args()
    if a.operation=='status':print(json.dumps(capabilities(),indent=2));return
    if not a.input:p.error('input is required')
    if a.operation in ('hydraulics','ifc','glb','geometry','threejs'):
        data=json.loads(a.input.read_text(encoding='utf-8'))
    if a.operation in ('ifc','glb','threejs') and a.output is None:p.error('output is required')
    if a.operation=='hydraulics':result=hydraulic_network(**data)
    elif a.operation=='ifc':result=export_ifc(data,a.output)
    elif a.operation=='glb':result=export_glb(data,a.output)
    elif a.operation=='geometry':result=plan_geometry(data)
    elif a.operation=='dxf-inspect':result=inspect_dxf(a.input)
    elif a.operation=='pdf':result=extract_pdf(a.input)
    elif a.operation=='ocr':result=ocr_image(a.input)
    elif a.operation=='threejs':
        a.output.write_text(threejs_html(data),encoding='utf-8')
        result=dict(approval=REVIEW,output=str(a.output),classification='CONCEPTUAL')
    text=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)
    if a.output and a.operation not in ('ifc','glb','threejs'):a.output.write_text(text,encoding='utf-8')
    else:print(text)

if __name__=='__main__':main()
