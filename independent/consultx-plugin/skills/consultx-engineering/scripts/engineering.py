"""Dependency-free preliminary calculations; no code criteria or approval."""
import argparse
import json
import math
from pathlib import Path

REVIEW = "ENGINEER_REVIEW_REQUIRED"
BAR_PER_M = 0.0980665

def number(x, name, lo=0, hi=1e8):
    if type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError("Invalid " + name)
    return float(x)

def segment(length_m, inside_diameter_mm, flow_lpm, hazen_williams_c,
            elevation_rise_m=0, inlet_pressure_bar=0, equivalent_length_m=0):
    L = number(length_m,"length_m",0,100000)+number(equivalent_length_m,"equivalent_length_m",0,100000)
    D = number(inside_diameter_mm,"inside_diameter_mm",5,3000)/1000
    Q = number(flow_lpm,"flow_lpm",0,1000000)/60000
    C = number(hazen_williams_c,"hazen_williams_c",10,200)
    z = number(elevation_rise_m,"elevation_rise_m",-1000,1000)
    p = number(inlet_pressure_bar,"inlet_pressure_bar",0,1000)
    h = 10.67*L*Q**1.852/(C**1.852*D**4.87)
    out = p-(h+z)*BAR_PER_M
    return dict(approval=REVIEW, method="Hazen-Williams, SI", friction_head_m=h,
                velocity_m_s=4*Q/(math.pi*D*D), friction_loss_bar=h*BAR_PER_M,
                elevation_loss_bar=z*BAR_PER_M, outlet_pressure_bar=out,
                warnings=["Fixed flow; no pump curve, velocity-head change, transients or devices beyond supplied equivalent length."]+
                (["Negative outlet pressure: assumed demand cannot be accepted."] if out<0 else []))

def sprinkler(k_metric, pressure_bar):
    k=number(k_metric,"k_metric",0.01,5000)
    p=number(pressure_bar,"pressure_bar",0,1000)
    return dict(approval=REVIEW, method="Q = K sqrt(P)", flow_lpm=k*math.sqrt(p),
                warnings=["Metric K in L/min/sqrt(bar); not a code minimum pressure or listing check."])

def demand(density_lpm_m2, design_area_m2, additional_flow_lpm, duration_min):
    q=number(density_lpm_m2,"density_lpm_m2",0,1000)*number(design_area_m2,"design_area_m2",0,100000)
    total=q+number(additional_flow_lpm,"additional_flow_lpm",0,1000000)
    d=number(duration_min,"duration_min",0.01,1440)
    return dict(approval=REVIEW, method="Density x area + additional simultaneous flow",
                density_area_flow_lpm=q,total_flow_lpm=total,usable_volume_m3=total*d/1000,
                warnings=["Preliminary demand only; establish actual demand, allowances, duration, tank effective volume and replenishment separately."])

def tree(source, inlet_pressure_bar, nodes, pipes):
    """Fixed-demand rooted tree; no loops or pressure-dependent outlets."""
    if not isinstance(nodes,list) or not isinstance(pipes,list) or not 1<=len(nodes)<=1000 or len(pipes)!=len(nodes)-1:
        raise ValueError("Require a tree with 1–1000 nodes and N-1 pipes.")
    p0=number(inlet_pressure_bar,"inlet_pressure_bar",0,1000)
    byid={}
    for n in nodes:
        i=n["id"]
        if not isinstance(i,str) or not i or i in byid: raise ValueError("Invalid or duplicate node id")
        byid[i]=(number(n["elevation_m"],"elevation_m",-1000,1000),
                 number(n["demand_lpm"],"demand_lpm",0,1000000))
    if source not in byid: raise ValueError("Unknown source")
    children={i:[] for i in byid}; parent={}
    for e in pipes:
        a,b=e["from"],e["to"]
        if a not in byid or b not in byid or a==b or b==source or b in parent:
            raise ValueError("Invalid directed tree edge")
        parent[b]=a; children[a].append((b,e))
    order=[source]; seen={source}
    for a in order:
        for b,e in children[a]:
            if b in seen: raise ValueError("Cycle")
            seen.add(b);order.append(b)
    if len(order)!=len(byid): raise ValueError("Disconnected or cyclic network")
    flows={i:byid[i][1] for i in byid}
    for b in reversed(order[1:]): flows[parent[b]]+=flows[b]
    pressure={source:p0}; edges=[]
    # Compute from friction and signed static head; negative pressure is flagged,
    # not passed to the nonnegative single-pipe inlet validator.
    for a in order:
        for b,e in children[a]:
            result=segment(e["length_m"],e["inside_diameter_mm"],flows[b],
                e["hazen_williams_c"],byid[b][0]-byid[a][0],0,e.get("equivalent_length_m",0))
            pressure[b]=pressure[a]-result["friction_loss_bar"]-result["elevation_loss_bar"]
            edges.append(dict(from_id=a,to_id=b,flow_lpm=flows[b],friction_loss_bar=result["friction_loss_bar"],
                              elevation_loss_bar=result["elevation_loss_bar"],velocity_m_s=result["velocity_m_s"]))
    return dict(approval=REVIEW, method="Fixed-demand directed tree (continuity + Hazen-Williams)",
                source_flow_lpm=flows[source],nodes=[dict(id=i,pressure_bar=pressure[i],demand_lpm=byid[i][1]) for i in order],
                pipes=edges,warnings=["Not a full sprinkler hydraulic solver: no loops, pump curves, pressure-dependent discharge or remote area selection."]+
                (["One or more nodes have negative calculated pressure; demand infeasible under assumptions."] if min(pressure.values())<0 else []))

OPERATIONS={"segment":segment,"sprinkler":sprinkler,"demand":demand,"tree":tree}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    data=json.loads(a.input.read_text(encoding="utf-8"))
    result=OPERATIONS[data["operation"]](**data["inputs"])
    result["inputs"]=data["inputs"]
    a.output.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf-8")
if __name__=="__main__": main()
