"""Dependency-free preliminary calculations; no code criteria or approval."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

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

def network(source, inlet_pressure_bar, nodes, pipes, pressure_demand=None):
    """Solve a steady network using optional WNTR/EPANET 2.2."""
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= 1000:
        raise ValueError("Require 2–1000 nodes")
    if not isinstance(pipes, list) or not len(nodes) - 1 <= len(pipes) <= 5000:
        raise ValueError("Invalid pipe count")
    source_pressure = number(inlet_pressure_bar, "inlet_pressure_bar", 0, 1000)
    elevations = {}
    demands = {}
    for node in nodes:
        name = node["id"]
        if not isinstance(name, str) or not name.strip() or name in elevations:
            raise ValueError("Invalid or duplicate node id")
        elevations[name] = number(node["elevation_m"], "elevation_m", -1000, 1000)
        demands[name] = number(node["demand_lpm"], "demand_lpm", 0, 1000000)
    if not isinstance(source, str) or source not in elevations:
        raise ValueError("Unknown source")
    if pressure_demand is not None:
        if not isinstance(pressure_demand, dict) or pressure_demand.keys() != {
            "minimum_pressure_bar", "full_demand_pressure_bar"
        }:
            raise ValueError("Specify minimum_pressure_bar and full_demand_pressure_bar")
        minimum = number(pressure_demand["minimum_pressure_bar"], "minimum_pressure_bar", 0, 1000)
        full = number(pressure_demand["full_demand_pressure_bar"], "full_demand_pressure_bar", 0, 1000)
        if full - minimum < 0.1 * BAR_PER_M:
            raise ValueError("Full demand pressure must exceed minimum by at least 0.1 m of head")
        if demands[source]:
            raise ValueError("Pressure-dependent demand requires zero demand at the supply node")

    adjacency = {name: set() for name in elevations}
    links = []
    for pipe in pipes:
        start, end = pipe["from"], pipe["to"]
        if start not in adjacency or end not in adjacency or start == end:
            raise ValueError("Invalid pipe endpoints")
        length = number(pipe["length_m"], "length_m", 0.001, 100000)
        length += number(pipe.get("equivalent_length_m", 0), "equivalent_length_m", 0, 100000)
        diameter = number(pipe["inside_diameter_mm"], "inside_diameter_mm", 5, 3000) / 1000
        roughness = number(pipe["hazen_williams_c"], "hazen_williams_c", 10, 200)
        adjacency[start].add(end)
        adjacency[end].add(start)
        links.append((start, end, length, diameter, roughness))
    connected = {source}
    frontier = [source]
    while frontier:
        for name in adjacency[frontier.pop()] - connected:
            connected.add(name)
            frontier.append(name)
    if len(connected) != len(elevations):
        raise ValueError("Disconnected network")

    try:
        import wntr
    except ImportError as err:
        raise RuntimeError("Install the optional WNTR integration to solve networks") from err

    model = wntr.network.WaterNetworkModel()
    model.options.time.duration = 0
    model.options.hydraulic.headloss = "H-W"
    model.options.hydraulic.demand_model = "DDA"
    if pressure_demand is not None:
        model.options.hydraulic.demand_model = "PDA"
        model.options.hydraulic.minimum_pressure = minimum / BAR_PER_M
        model.options.hydraulic.required_pressure = full / BAR_PER_M
        model.options.hydraulic.pressure_exponent = 0.5
    model.options.hydraulic.inpfile_units = "LPS"
    model.options.hydraulic.accuracy = 1e-6
    labels = {name: f"n{index}" for index, name in enumerate(elevations)}
    model.add_reservoir(labels[source], base_head=elevations[source] + source_pressure / BAR_PER_M)
    for name in elevations:
        if name != source:
            model.add_junction(labels[name], base_demand=demands[name] / 60000,
                               elevation=elevations[name])
    for index, (start, end, length, diameter, roughness) in enumerate(links):
        model.add_pipe(f"p{index}", labels[start], labels[end], length=length,
                       diameter=diameter, roughness=roughness)

    with TemporaryDirectory(prefix="consultx-epanet-") as temp:
        results = wntr.sim.EpanetSimulator(model).run_sim(
            file_prefix=str(Path(temp) / "network"), version=2.2, convergence_error=True
        )
    if results.error_code:
        raise RuntimeError("EPANET did not return a converged solution")
    head = {name: float(results.node["head"].loc[0, label]) for name, label in labels.items()}
    pressures = {name: (head[name] - elevation) * BAR_PER_M
                 for name, elevation in elevations.items()}
    flows = [float(results.link["flowrate"].loc[0, f"p{index}"]) * 60000
             for index in range(len(links))]
    delivered = dict(demands)
    if pressure_demand is not None:
        for name in elevations:
            if name != source:
                delivered[name] = float(results.node["demand"].loc[0, labels[name]]) * 60000
    if not all(map(math.isfinite, [*flows, *pressures.values(), *delivered.values()])):
        raise RuntimeError("EPANET returned non-finite results")
    if any(delivered[name] < -0.05 or delivered[name] > demands[name] + 0.05 for name in elevations):
        raise RuntimeError("EPANET returned a demand outside the requested range")

    balance = dict.fromkeys(elevations, 0.0)
    edges = []
    for (start, end, _, diameter, _), flow in zip(links, flows, strict=True):
        balance[start] -= flow
        balance[end] += flow
        edges.append(dict(from_id=start, to_id=end, flow_lpm=flow,
                          signed_head_difference_m=head[start] - head[end],
                          velocity_m_s=abs(flow) / (60000 * math.pi * diameter**2 / 4)))
    source_flow = delivered[source] - balance[source]
    residuals = [abs(balance[name] - delivered[name]) for name in elevations if name != source]
    residual = max(*residuals, abs(source_flow - sum(delivered.values())))
    if residual > 0.05:
        raise RuntimeError("Network mass balance exceeds 0.05 L/min")
    warnings = ["Steady fixed source head; excludes pumps, transients and code compliance."]
    if pressure_demand is not None:
        warnings.append("Pressure-dependent junction demand uses a bounded square-root curve; "
                        "it does not represent sprinkler K-factor discharge.")
    elif min(pressures.values()) < 0:
        warnings.append("Negative calculated pressure; fixed demand is infeasible under these assumptions.")
    node_results = [dict(id=name, pressure_bar=pressures[name], demand_lpm=demands[name])
                    for name in elevations]
    mode = "demand-driven" if pressure_demand is None else "pressure-dependent"
    if pressure_demand is not None:
        for node in node_results:
            name = node["id"]
            node["delivered_lpm"] = delivered[name]
            node["shortfall_lpm"] = max(0.0, demands[name] - delivered[name])
        if any(node["shortfall_lpm"] > 0.05 for node in node_results):
            warnings.append("Delivered flow falls short of the requested demand at one or more nodes.")
    return dict(review_status=REVIEW, approval="NOT_APPROVED",
                method=f"EPANET 2.2, steady {mode} Hazen-Williams",
                wntr_version=wntr.__version__, source_flow_lpm=source_flow,
                max_mass_residual_lpm=residual, nodes=node_results,
                pipes=edges, warnings=warnings)


OPERATIONS={"segment":segment,"sprinkler":sprinkler,"demand":demand,"tree":tree,"network":network}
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
