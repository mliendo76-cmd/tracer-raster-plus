# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus integration and extensions.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Conservative topology repair in source-raster pixel coordinates (col,row).
Tracer Raster Plus 1.1 — GPL-2.0-or-later.
No QGIS layer objects are accessed in the worker.
"""
from collections import defaultdict
import math
import numpy as np
from .astar import find_path

EPS=1e-7
MAX_LINES=50_000
MAX_VERTICES=400_000
MAX_PAIRS=18_000

def cancel_check(canceled):
    if canceled():raise InterruptedError("Cálculo cancelado.")

def length(line):
    return sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(line,line[1:]))

def key(p):
    return round(p[0],3),round(p[1],3)

def normalise(lines):
    out=[]
    for line in lines:
        pts=[tuple(map(float,p)) for p in line]
        if any(not all(math.isfinite(x) for x in p) for p in pts):continue
        cleaned=[]
        for p in pts:
            if not cleaned or key(p)!=key(cleaned[-1]):cleaned.append(p)
        if len(cleaned)>=2:out.append(cleaned)
    return out

def canonical(line):
    # Ignore redundant collinear vertices at sub-millipixel precision.
    pts=[]
    for p in map(key,line):
        while len(pts)>=2:
            a,b=pts[-2],pts[-1]
            u=(b[0]-a[0],b[1]-a[1]);v=(p[0]-b[0],p[1]-b[1])
            if abs(u[0]*v[1]-u[1]*v[0])<1e-8 and u[0]*v[0]+u[1]*v[1]>=0:pts.pop()
            else:break
        pts.append(p)
    if pts[0]==pts[-1] and len(pts)>3:
        ring=pts[:-1]
        # Rotate both orientations to the lexicographically smallest point.
        variants=[]
        for seq in (ring,ring[::-1]):
            minp=min(seq)
            for i,p in enumerate(seq):
                if p==minp:variants.append(tuple(seq[i:]+seq[:i]))
        return ("ring",min(variants))
    return ("line",min(tuple(pts),tuple(reversed(pts))))

def deduplicate(lines):
    seen=set();out=[]
    for line in lines:
        k=canonical(line)
        if k not in seen:out.append(line);seen.add(k)
    return out,len(lines)-len(out)

def outward(line,side,look=4.0):
    seq=line if side==0 else line[::-1]
    end=seq[0];prev=end;remain=look
    for p in seq[1:]:
        d=math.hypot(p[0]-prev[0],p[1]-prev[1])
        if d< EPS:continue
        if d>=remain:
            t=remain/d
            prev=(prev[0]+t*(p[0]-prev[0]),prev[1]+t*(p[1]-prev[1]));break
        remain-=d;prev=p
    u=(end[0]-prev[0],end[1]-prev[1]);n=math.hypot(*u)
    return (u[0]/n,u[1]/n) if n>EPS else (0.,0.)

def endpoint_nodes(lines):
    incidence=defaultdict(list)
    interior=set()
    for i,line in enumerate(lines):
        incidence[key(line[0])].append((i,0))
        incidence[key(line[-1])].append((i,1))
        interior.update(map(key,line[1:-1]))
    return incidence,interior

def dangling(lines):
    nodes,interior=endpoint_nodes(lines)
    ends=[]
    for k,inc in nodes.items():
        if len(inc)!=1 or k in interior:continue
        i,side=inc[0];p=lines[i][0 if side==0 else -1]
        u=outward(lines[i],side)
        if math.hypot(*u)>.1:ends.append((i,side,p,u))
    return ends

def candidates(lines,ends,distance,angle,canceled):
    cell=max(distance,1.);grid=defaultdict(list);pairs=[]
    cosine=math.cos(math.radians(angle))
    for j,(li,s,p,u) in enumerate(ends):
        if j%256==0:cancel_check(canceled)
        cx,cy=math.floor(p[0]/cell),math.floor(p[1]/cell)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for i in grid[cx+dx,cy+dy]:
                    lj,t,q,v=ends[i]
                    vec=(p[0]-q[0],p[1]-q[1]);d=math.hypot(*vec)
                    if d<EPS or d>distance:continue
                    if li==lj and length(lines[li])<max(4*d,6):continue
                    a=(v[0]*vec[0]+v[1]*vec[1])/d
                    b=-(u[0]*vec[0]+u[1]*vec[1])/d
                    if min(a,b)<cosine:continue
                    score=d/distance+.75*(2-a-b)
                    pairs.append((score,i,j,d))
                    if len(pairs)>MAX_PAIRS:
                        raise ValueError("Demasiadas conexiones posibles. Reduce la distancia o trabaja por sectores.")
        grid[cx,cy].append(j)
    pairs.sort()
    # Restrict evidence checks to a few plausible alternatives per endpoint.
    count=defaultdict(int);short=[]
    for entry in pairs:
        _,i,j,_=entry
        if count[i]>=4 or count[j]>=4:continue
        count[i]+=1;count[j]+=1;short.append(entry)
    return short

def difference(rgb,colors):
    shape=rgb.shape[:2];best=np.full(shape,np.inf,np.float32)
    for color in colors:
        d=rgb.astype(np.float32)-np.asarray(color,dtype=np.float32)
        best=np.minimum(best,np.sum(d*d,axis=2)/3.0)
    return np.sqrt(best)

def raster_bridge(source,a,b,colors,tolerance,min_evidence,canceled):
    # Short A* corridor, not an unconstrained global search.
    p,q=a[2],b[2];u,v=a[3],b[3]
    d=math.hypot(q[0]-p[0],q[1]-p[1])
    if not (.01<d<=250):return None
    margin=max(4,min(15,math.ceil(d*.22)))
    x0=max(0,math.floor(min(p[0],q[0]))-margin);x1=min(source.width,math.ceil(max(p[0],q[0]))+margin+1)
    y0=max(0,math.floor(min(p[1],q[1]))-margin);y1=min(source.height,math.ceil(max(p[1],q[1]))+margin+1)
    if x1<=x0 or y1<=y0:return None
    rgb,valid=source.read_window(x0,y0,x1-x0,y1-y0)
    def cell(pt):
        return int(round(pt[1]))-y0,int(round(pt[0]))-x0
    def in_bounds(rc):
        i,j=rc;return 0<=i<valid.shape[0] and 0<=j<valid.shape[1] and valid[i,j]
    start,goal=cell(p),cell(q)
    if not in_bounds(start) or not in_bounds(goal):return None
    def samples(pt,vec):
        cells=[cell((pt[0]-vec[0]*k,pt[1]-vec[1]*k)) for k in (0,1,2,3)]
        return np.asarray([rgb[i,j] for i,j in cells if in_bounds((i,j))],dtype=np.float32)
    sa,sb=samples(p,u),samples(q,v)
    if len(sa)==0 or len(sb)==0:return None
    if not colors:
        ca,cb=np.median(sa,axis=0),np.median(sb,axis=0)
        if np.sqrt(np.mean((ca-cb)**2))>tolerance*1.6:return None
        targets=[tuple((ca+cb)/2)]
    else:
        # Both endpoints must match at least one selected color, and prefer
        # a shared class. Do not join unrelated classes merely because close.
        ranked=[]
        for color in colors:
            c=np.asarray(color,dtype=np.float32)
            da=float(np.min(np.sqrt(np.mean((sa-c)**2,axis=1))))
            db=float(np.min(np.sqrt(np.mean((sb-c)**2,axis=1))))
            if max(da,db)<=tolerance*1.3:ranked.append((da+db,color))
        if not ranked:return None
        targets=[min(ranked,key=lambda a:a[0])[1]]
    delta=difference(rgb,targets)
    yy,xx=np.ogrid[y0:y1,x0:x1]
    vx,vy=q[0]-p[0],q[1]-p[1]
    projection=np.clip(((xx-p[0])*vx+(yy-p[1])*vy)/(d*d),0,1)
    perpendicular=np.sqrt((xx-p[0]-projection*vx)**2+(yy-p[1]-projection*vy)**2)
    corridor=max(2.5,min(9,d*.22))
    cost=1.0+25.0*(delta/255.0)**2+1.5*(perpendicular/corridor)**2
    cost[(perpendicular>corridor)|(~valid)]=np.inf
    cost[start]=max(1.,float(cost[start])) if np.isfinite(cost[start]) else 1.
    cost[goal]=max(1.,float(cost[goal])) if np.isfinite(cost[goal]) else 1.
    try:path=find_path(cost,start,goal,canceled,max_steps=40_000)
    except ValueError:return None
    points=[p]+[(j+x0,i+y0) for i,j in path[1:-1]]+[q]
    if length(points)>max(d*1.60,d+2.5):return None
    core=path[1:-1] or path
    evidence=100.0*sum(float(delta[i,j])<=tolerance for i,j in core)/len(core)
    if evidence+EPS<min_evidence:return None
    return points,evidence

def orient(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def onseg(a,b,p):
    return abs(orient(a,b,p))<EPS and min(a[0],b[0])-EPS<=p[0]<=max(a[0],b[0])+EPS and min(a[1],b[1])-EPS<=p[1]<=max(a[1],b[1])+EPS

def crossing(a,b,c,d,allowed):
    if max(a[0],b[0])+EPS<min(c[0],d[0]) or max(c[0],d[0])+EPS<min(a[0],b[0]) or max(a[1],b[1])+EPS<min(c[1],d[1]) or max(c[1],d[1])+EPS<min(a[1],b[1]):return False
    o1,o2,o3,o4=orient(a,b,c),orient(a,b,d),orient(c,d,a),orient(c,d,b)
    if o1*o2<-EPS and o3*o4<-EPS:return True
    touches=set()
    for p,x,y in ((a,c,d),(b,c,d),(c,a,b),(d,a,b)):
        if onseg(x,y,p):touches.add(key(p))
    if not touches:return False
    if len(touches)>1:return True
    return not touches.issubset(allowed)

class SegmentGrid:
    def __init__(self,cell=16):
        self.cell=cell;self.grid=defaultdict(list);self.segments=[]
    def cells(self,a,b):
        s=self.cell
        x0,x1=sorted((math.floor(a[0]/s),math.floor(b[0]/s)))
        y0,y1=sorted((math.floor(a[1]/s),math.floor(b[1]/s)))
        if (x1-x0+1)*(y1-y0+1)<=25:
            return {(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)}
        n=max(1,math.ceil(math.hypot(b[0]-a[0],b[1]-a[1])/(s*.5)))
        if n>20000:raise ValueError("Geometría demasiado extensa en píxeles. Limita la capa al ráster.")
        cells=set()
        for i in range(n+1):
            t=i/n;x=math.floor((a[0]+t*(b[0]-a[0]))/s);y=math.floor((a[1]+t*(b[1]-a[1]))/s)
            cells.update((x+dx,y+dy) for dx in (-1,0,1) for dy in (-1,0,1))
        return cells
    def add(self,line):
        for a,b in zip(line,line[1:]):
            n=len(self.segments);self.segments.append((a,b))
            for cell in self.cells(a,b):self.grid[cell].append(n)
    def interior_at(self,p):
        for i in self.grid.get((math.floor(p[0]/self.cell),math.floor(p[1]/self.cell)),()):
            a,b=self.segments[i]
            if key(p) not in (key(a),key(b)) and onseg(a,b,p):return True
        return False

    def intersects(self,line):
        allowed={key(line[0]),key(line[-1])}
        for a,b in zip(line,line[1:]):
            possible=set()
            for cell in self.cells(a,b):possible.update(self.grid.get(cell,()))
            for i in possible:
                c,d=self.segments[i]
                if crossing(a,b,c,d,allowed):return True
        return False

def cleanup_components(lines,min_length,canceled):
    if min_length<=0:return lines,0
    nodes=defaultdict(list)
    for i,line in enumerate(lines):
        for k in set(map(key,line)):nodes[k].append(i)
    visited=set();keep=set()
    for i in range(len(lines)):
        if i in visited:continue
        cancel_check(canceled)
        queue=[i];visited.add(i);comp=[]
        visited_nodes=set()
        while queue:
            j=queue.pop();comp.append(j)
            for p in lines[j]:
                k=key(p)
                if k in visited_nodes:continue
                visited_nodes.add(k)
                for n in nodes[k]:
                    if n not in visited:visited.add(n);queue.append(n)
        if sum(length(lines[j]) for j in comp)>=min_length:keep.update(comp)
    return [l for i,l in enumerate(lines) if i in keep],len(lines)-len(keep)

def merge_degree2(lines,canceled=lambda:False):
    nodes,interior=endpoint_nodes(lines)
    visited=set();result=[]
    def walk(i,side):
        visited.add(i);seq=list(lines[i] if side==0 else reversed(lines[i]))
        while True:
            k=key(seq[-1]);adj=nodes[k]
            if len(adj)!=2 or k in interior:break
            opts=[(j,s) for j,s in adj if j not in visited]
            if len(opts)!=1:break
            j,s=opts[0];visited.add(j)
            nxt=lines[j] if s==0 else lines[j][::-1]
            seq.extend(nxt[1:])
            if len(seq)%1024==0:cancel_check(canceled)
        return seq
    # Start chains at junctions/endpoints; never merge through branches.
    for i,line in enumerate(lines):
        if i%256==0:cancel_check(canceled)
        if i in visited:continue
        for side,pt in ((0,line[0]),(1,line[-1])):
            k=key(pt)
            if len(nodes[k])!=2 or k in interior:
                result.append(walk(i,side));break
    for i in range(len(lines)):
        if i not in visited:result.append(walk(i,0))
    return result

def reconstruct(lines,source,*,distance=15.,angle=35.,colors=(),tolerance=35.,
                min_evidence=55.,merge=True,remove_duplicates=True,
                isolated_min=0.,prevent_cross=True,canceled=lambda:False,
                progress=lambda p,m:None):
    lines=normalise(lines);stats={"input":len(lines),"duplicates":0,"isolated":0,"bridges":0}
    if not lines:raise ValueError("La capa no contiene líneas válidas.")
    if len(lines)>MAX_LINES or sum(map(len,lines))>MAX_VERTICES:
        raise ValueError("La capa supera el límite de 50.000 líneas o 400.000 vértices. Selecciona un sector.")
    if remove_duplicates:lines,stats["duplicates"]=deduplicate(lines)
    progress(6,"Analizando extremos y direcciones…")
    ends=dangling(lines);pairs=candidates(lines,ends,distance,angle,canceled)
    stats["candidates"]=len(pairs)
    if prevent_cross:
        index=SegmentGrid(max(8.,distance))
        for i,l in enumerate(lines):
            if i%128==0:cancel_check(canceled)
            index.add(l)
    else:index=None
    valid=[]
    for n,(score,i,j,d) in enumerate(pairs):
        cancel_check(canceled)
        if n%10==0:progress(12+int(60*n/max(1,len(pairs))),f"Verificando conexiones {n+1}/{len(pairs)}…")
        if index and (index.interior_at(ends[i][2]) or index.interior_at(ends[j][2])):continue
        answer=raster_bridge(source,ends[i],ends[j],colors,tolerance,min_evidence,canceled)
        if answer is None:continue
        path,evidence=answer
        if index and index.intersects(path):continue
        valid.append((score+(1-evidence/100)*.8,i,j,path,evidence))
    # Mutual best with an ambiguity margin. A branch gets at most one connector.
    options=defaultdict(list)
    for item in sorted(valid,key=lambda a:(a[0],a[1],a[2])):
        options[item[1]].append(item);options[item[2]].append(item)
    bridges=[];used=set()
    for item in sorted(valid,key=lambda a:(a[0],a[1],a[2])):
        _,i,j,path,evidence=item
        if i in used or j in used:continue
        if options[i][0] is not item or options[j][0] is not item:continue
        if any(len(options[k])>1 and options[k][1][0]-item[0]<.07 for k in (i,j)):continue
        if index and index.intersects(path):continue
        bridges.append((path,evidence));used.update((i,j))
        if index:index.add(path)
    stats["bridges"]=len(bridges)
    progress(78,"Eliminando fragmentos aislados y fusionando tramos…")
    output=lines+[b[0] for b in bridges]
    if isolated_min>0:output,stats["isolated"]=cleanup_components(output,isolated_min,canceled)
    if merge:output=merge_degree2(output,canceled)
    stats["output"]=len(output);progress(100,"Reconstrucción calculada.")
    return output,bridges,stats
