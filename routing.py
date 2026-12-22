"""Topology-conservative walking routes on the existing OSM snapshot."""
from collections import defaultdict
from functools import lru_cache
from heapq import heappop, heappush
from math import dist

from shapely.geometry import Point, LineString
from shapely.strtree import STRtree

from gis import layer

WALKABLE = frozenset("footway pedestrian steps path residential living_street service track unclassified tertiary tertiary_link secondary secondary_link primary primary_link".split())
ALLOW = {"yes", "designated", "permissive"}
DENY = {"no", "private", "customers", "delivery", "agricultural", "forestry", "permit"}

def permitted(tags):
    road = tags.get("highway")
    foot = tags.get("foot")
    if foot in DENY or tags.get("foot:conditional") or tags.get("access:conditional") or tags.get("motorroad")=="yes":
        return False
    if road in {"construction","proposed","motorway","motorway_link","trunk","trunk_link"}:
        return False
    if foot in ALLOW:
        return True
    return road in WALKABLE and tags.get("access") not in DENY

def graph_from_roads(roads):
    graph = defaultdict(dict)
    for geom, tags in roads:
        if not permitted(tags):
            continue
        level = tags.get("layer") or ("1" if tags.get("bridge") not in {None,"no"} else
                                      "-1" if tags.get("tunnel") not in {None,"no"} else "0")
        direction = tags.get("oneway:foot")
        for line in getattr(geom,"geoms",[geom]):
            if line.geom_type != "LineString":
                continue
            # Shared vertices at the same level are the only graph junctions.
            nodes = [(x,y,level) for x,y,*_ in line.coords]
            for a,b in zip(nodes,nodes[1:]):
                if a == b:
                    continue
                cost = dist(a[:2],b[:2])
                graph[a]
                graph[b]
                if direction != "-1":
                    graph[a][b] = cost
                if direction not in {"yes","1","true"}:
                    graph[b][a] = cost
    return dict(graph)

def shortest(graph, start, targets):
    todo = [(0,start)]
    best = {start:0}
    previous = {}
    while todo:
        length,node = heappop(todo)
        if length != best[node]:
            continue
        if node in targets:
            path = [node]
            while node in previous:
                node = previous[node]
                path.append(node)
            return length,list(reversed(path))
        for other,weight in graph[node].items():
            total = length+weight
            if total < best.get(other,float("inf")):
                best[other] = total
                previous[other] = node
                heappush(todo,(total,other))
    return None

@lru_cache(maxsize=1)
def network():
    roads,source = layer("roads")
    graph = graph_from_roads(roads)
    nodes = list(graph)
    return graph,nodes,STRtree([Point(node[:2]) for node in nodes]),source

def walk(origin, destinations, snap_limit=75):
    graph,nodes,tree,source = network()
    if not nodes:
        return None
    start = nodes[tree.nearest(origin)]
    origin_gap = origin.distance(Point(start[:2]))
    if origin_gap > snap_limit:
        return None
    targets = {}
    for geometry,props in destinations:
        for index in tree.query(geometry,predicate="dwithin",distance=snap_limit):
            node = nodes[index]
            gap = geometry.distance(Point(node[:2]))
            if node not in targets or gap < targets[node][0]:
                targets[node] = (gap,props)
    # A nominal zero-length network connection is not a walking itinerary.
    targets.pop(start,None)
    best = shortest(graph,start,targets)
    if not best:
        return None
    distance,route = best
    gap,props = targets[route[-1]]
    return LineString([node[:2] for node in route]),dict(
        name=props.get("name"),name_ar=props.get("name:ar"),facility_type=props.get("category"),
        network_distance_m=round(distance,2),origin_snap_m=round(origin_gap,2),
        destination_snap_m=round(gap,2),category="walking_route")
