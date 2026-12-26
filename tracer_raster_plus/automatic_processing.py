# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Adapted from AutoTracer 1.5.0 by Pradip and Suchita Mitra.
# Original notices: LICENSE_AUTOTRACER and README_AUTOTRACER_ORIGINAL.md.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Automatic raster-to-vector pipeline adapted from AutoTracer 1.5.0
(Pradip and Suchita Mitra, GPL-2.0-or-later). Modified 2026.

Stages: binarization/thresholding, smoothing, skeletonization, vectorization.
NumPy-only implementation, valid-data masking, explicit foreground polarity,
RGB selection, cooperative cancellation and complete graph edge traversal.
"""
import math
import numpy as np

MAX_PIXELS = 8_000_000
MAX_SKELETON_PIXELS = 350_000
MAX_FEATURES = 50_000


def check_cancel(canceled):
    if canceled():
        raise InterruptedError("Cálculo cancelado.")


def gray_image(rgb):
    # BT.601 luma; RGB as returned by the shared GDAL RasterSource.
    return np.rint(rgb[...,0].astype(np.float32)*.299 +
                   rgb[...,1].astype(np.float32)*.587 +
                   rgb[...,2].astype(np.float32)*.114).astype(np.uint8)


def otsu_value(gray, valid):
    hist = np.bincount(gray[valid], minlength=256).astype(np.float64)
    if np.count_nonzero(hist) < 2:
        return None
    count = np.cumsum(hist)
    weighted = np.cumsum(hist*np.arange(256))
    total = count[-1]
    between = (weighted[-1]*count-weighted*total)**2
    divisor = count*(total-count)
    score = np.divide(between, divisor, out=np.zeros_like(between), where=divisor>0)
    return int(np.argmax(score))


def gaussian_filter(image, size=5, canceled=lambda: False):
    radius = size//2
    weights = np.exp(-.5*(np.arange(-radius,radius+1,dtype=np.float32)/max(.8,size/6))**2)
    weights /= weights.sum()
    result = image.astype(np.float32, copy=False)
    for axis in (0,1):
        pad = [(0,0),(0,0)]
        pad[axis] = (radius,radius)
        expanded = np.pad(result,pad,mode="edge")
        dest = np.zeros_like(result,dtype=np.float32)
        h,w=result.shape
        for k, weight in enumerate(weights):
            check_cancel(canceled)
            shifted = expanded[k:k+h,:] if axis==0 else expanded[:,k:k+w]
            dest += shifted * weight
        result = dest
    return result


def binarize(image_array, valid, threshold_method="otsu", manual_threshold=128,
             invert=False, color=(0,0,0), color_tolerance=35,
             adaptive_size=15, canceled=lambda: False, colors=()):
    """Return bool foreground pixels (True = lines, not background)."""
    check_cancel(canceled)
    if not valid.any():
        return np.zeros(valid.shape,dtype=bool)
    if threshold_method == "color":
        binary=np.zeros(valid.shape,dtype=bool)
        for target in (colors or (color,)):
            check_cancel(canceled)
            squared=np.zeros(valid.shape,dtype=np.float32)
            for channel in range(3):
                squared+=(image_array[...,channel].astype(np.float32)-target[channel])**2
            binary |= squared<=3.0*color_tolerance**2
    else:
        gray = gray_image(image_array)
        if threshold_method == "otsu":
            cutoff = otsu_value(gray,valid)
            if cutoff is None:
                return np.zeros(valid.shape,dtype=bool)
            binary = gray > cutoff if invert else gray <= cutoff
        elif threshold_method == "adaptive":
            weights = gaussian_filter(valid, adaptive_size,canceled)
            mean = gaussian_filter(gray.astype(np.float32)*valid,adaptive_size,canceled)
            mean = np.divide(mean,weights,out=np.zeros_like(mean),where=weights>0)
            binary = gray > mean+5 if invert else gray < mean-5
        elif threshold_method == "manual":
            binary = gray > manual_threshold if invert else gray <= manual_threshold
        else:
            raise ValueError("Método de umbral no reconocido.")
    return binary & valid


def box_sum(binary, size, mode="edge"):
    """Fast binary neighbourhood counts; int32 safe at MAX_PIXELS."""
    r=size//2
    padded = np.pad(binary, ((r,r),(r,r)), mode=mode)
    totals=np.pad(padded,((1,0),(1,0)),mode="constant").cumsum(0,dtype=np.int32).cumsum(1,dtype=np.int32)
    return totals[size:,size:]-totals[:-size,size:]-totals[size:,:-size]+totals[:-size,:-size]


def smooth(binary, method="none", kernel_size=3, canceled=lambda: False):
    check_cancel(canceled)
    if method=="none":
        return binary.copy()
    ksize = int(kernel_size)|1
    if method=="median":
        return box_sum(binary,ksize)>=ksize*ksize//2+1
    if method=="gaussian":
        return gaussian_filter(binary,ksize,canceled)>=.5
    raise ValueError("Filtro de suavizado no reconocido.")


def close_gaps(binary, kernel, valid, canceled):
    if kernel<3:
        return binary
    check_cancel(canceled)
    # Binary morphological closing. Preserve the validity mask.
    expanded=box_sum(binary,kernel)>0
    check_cancel(canceled)
    return (box_sum(expanded,kernel)==kernel*kernel)&valid


def skeletonize_image(binary, canceled=lambda: False, progress_callback=None):
    """Zhang–Suen thinning, with stable boundaries and cancellation."""
    work=np.pad(binary.astype(bool,copy=False),1,mode="constant")
    if not work.any():
        return binary.copy()
    # Restrict the calculation to the foreground bounding rectangle.
    rows=np.flatnonzero(work.any(axis=1)); cols=np.flatnonzero(work.any(axis=0))
    y0,y1=max(0,rows[0]-1),min(work.shape[0],rows[-1]+2)
    x0,x1=max(0,cols[0]-1),min(work.shape[1],cols[-1]+2)
    cut=work[y0:y1,x0:x1]
    center=cut[1:-1,1:-1]
    for iteration in range(512):
        check_cancel(canceled)
        changed=False
        for phase in (0,1):
            p2=cut[:-2,1:-1];p3=cut[:-2,2:];p4=cut[1:-1,2:];p5=cut[2:,2:]
            p6=cut[2:,1:-1];p7=cut[2:,:-2];p8=cut[1:-1,:-2];p9=cut[:-2,:-2]
            nearby=(p2,p3,p4,p5,p6,p7,p8,p9)
            count=p2.astype(np.uint8)
            transitions=np.zeros(center.shape,dtype=np.uint8)
            for i,n in enumerate(nearby):
                if i: count += n
                transitions += (~n & nearby[(i+1)%8])
            remove=center & (count>=2) & (count<=6) & (transitions==1)
            if phase==0:
                remove &= ~(p2&p4&p6) & ~(p4&p6&p8)
            else:
                remove &= ~(p2&p4&p8) & ~(p2&p6&p8)
            if remove.any():
                center[remove]=False
                changed=True
        if not changed:
            return work[1:-1,1:-1].copy()
        if progress_callback and iteration%8==0:
            progress_callback(min(69,51+iteration//8),"Esqueletización…")
    raise ValueError("El ráster contiene áreas demasiado gruesas. Ajusta el umbral o utiliza una ventana menor.")


_N8 = [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]


def _rdp_open(points, epsilon, canceled):
    """Douglas–Peucker simplification, keeping exact endpoints."""
    if len(points)<3 or epsilon<=0:
        return points
    keep=np.zeros(len(points),dtype=bool)
    keep[0]=keep[-1]=True
    todo=[(0,len(points)-1)]
    count=0
    while todo:
        a,b=todo.pop()
        if b<=a+1: continue
        count+=1
        if count%128==0:check_cancel(canceled)
        start=points[a];delta=points[b]-start
        offsets=points[a+1:b]-start
        denom=float(np.dot(delta,delta))
        if denom:
            t=np.clip((offsets[:,0]*delta[0]+offsets[:,1]*delta[1])/denom,0,1)
            offsets=offsets-t[:,None]*delta
        dist=np.sum(offsets**2,axis=1)
        idx=int(np.argmax(dist))
        if dist[idx]>epsilon**2:
            i=a+1+idx;keep[i]=True
            todo.extend(((a,i),(i,b)))
    return points[keep]


def simplify(points, epsilon, canceled):
    if not np.array_equal(points[0],points[-1]):
        return _rdp_open(points,epsilon,canceled)
    if len(points)<5:return points
    distances=np.sum((points-points[0])**2,axis=1)
    pivot=int(np.argmax(distances))
    if pivot==0:return points
    a=_rdp_open(points[:pivot+1],epsilon,canceled)
    b=_rdp_open(points[pivot:],epsilon,canceled)
    result=np.concatenate((a,b[1:]),axis=0)
    return result if len(result)>=4 else points


def vectorize(skeleton, smooth_lines=True, dp_epsilon=1.5,
              min_contour_length=10, canceled=lambda: False, progress_callback=None):
    """AutoTracer topological graph approach, improved to walk every
    undirected edge once and preserve all disconnected closed rings.
    Returns (Nx2 array [col,row], original length in pixels) per line."""
    rows, cols=np.where(skeleton)
    if len(rows)>MAX_SKELETON_PIXELS:
        raise ValueError("Demasiados píxeles de línea. Reduce el área o ajusta el umbral.")
    on_set=set(zip(rows.tolist(),cols.tolist()))
    if not on_set:return []
    nbr_map={}
    for index,(r,c) in enumerate(on_set):
        if index%2048==0:check_cancel(canceled)
        nbrs=[]
        for dr,dc in _N8:
            q=(r+dr,c+dc)
            if q not in on_set:continue
            # Suppress diagonal shortcuts across an existing orthogonal edge;
            # otherwise ordinary corners create artificial triangular junctions.
            if dr and dc and ((r+dr,c) in on_set or (r,c+dc) in on_set):
                continue
            nbrs.append(q)
        nbr_map[(r,c)]=nbrs
    degree={px:len(nbrs) for px,nbrs in nbr_map.items()}
    nodes={px for px,d in degree.items() if d!=2}
    visited=set()
    polylines=[]
    def edge(p,q):return (p,q) if p<q else (q,p)
    def walk(node, first):
        path=[node,first];visited.add(edge(node,first))
        prev,cur=node,first
        while cur not in nodes and cur!=node:
            if len(path)%2048==0:check_cancel(canceled)
            nxt=next((n for n in nbr_map[cur] if n!=prev and edge(cur,n) not in visited),None)
            if nxt is None:break
            visited.add(edge(cur,nxt));path.append(nxt);prev,cur=cur,nxt
        return path
    def add_path(path):
        pts=np.asarray([(c,r) for r,c in path],dtype=np.float32)
        if len(pts)<2:return
        length=float(np.hypot(*(np.diff(pts,axis=0).T)).sum())
        if length<min_contour_length:return
        if smooth_lines:pts=simplify(pts,dp_epsilon,canceled)
        if len(pts)>=2:
            polylines.append((pts,length))
            if len(polylines)>MAX_FEATURES:
                raise ValueError("Demasiados elementos. Aumenta la longitud mínima o reduce el área.")
    for i,node in enumerate(sorted(nodes)):
        if i%1024==0:check_cancel(canceled)
        for first in nbr_map[node]:
            if edge(node,first) not in visited:add_path(walk(node,first))
    # Traverse loops even when other components have endpoints.
    for i,node in enumerate(sorted(on_set)):
        if i%2048==0:check_cancel(canceled)
        for first in nbr_map[node]:
            if edge(node,first) not in visited:add_path(walk(node,first))
    return polylines


def preview_thumbnail(binary, limit=720):
    """Black lines on white; pooled downsampling retains thin lines."""
    h,w=binary.shape
    scale=max(1,math.ceil(max(h,w)/limit))
    if scale==1:return np.where(binary,0,255).astype(np.uint8)
    pad_h=(-h)%scale;pad_w=(-w)%scale
    pooled=np.pad(binary,((0,pad_h),(0,pad_w)),mode="constant").reshape(
        (h+pad_h)//scale,scale,(w+pad_w)//scale,scale).any(axis=(1,3))
    return np.where(pooled,0,255).astype(np.uint8)


def run_pipeline(image_array, valid, threshold_method="otsu", manual_threshold=128,
                 invert=False, color=(0,0,0), color_tolerance=35, adaptive_size=15,
                 smooth_method="none", smooth_kernel=3, close_kernel=0,
                 smooth_lines=True, dp_epsilon=1.5, min_contour_length=10,
                 progress_callback=None, canceled=lambda: False, colors=()):
    """Run AutoTracer's processing stages, with safe memory limits."""
    if valid.size>MAX_PIXELS:
        raise ValueError("Área superior a 8 millones de píxeles. Amplía el zoom y utiliza Vista actual.")
    def _progress(step,msg):
        check_cancel(canceled)
        if progress_callback:progress_callback(step,msg)
    _progress(12,"Binarización y umbral…")
    binary=binarize(image_array,valid,threshold_method,manual_threshold,invert,
                    color,color_tolerance,adaptive_size,canceled,colors)
    if np.count_nonzero(binary)>max(1,np.count_nonzero(valid))*.70:
        raise ValueError("El umbral selecciona más del 70 % de la imagen. Revisa la polaridad, el color y el umbral.")
    _progress(32,"Filtrado y cierre de huecos…")
    smoothed=smooth(binary,smooth_method,smooth_kernel,canceled)&valid
    smoothed=close_gaps(smoothed,close_kernel,valid,canceled)
    _progress(51,"Esqueletización…")
    skeleton=skeletonize_image(smoothed,canceled,_progress)
    _progress(75,"Vectorización de ramas y anillos…")
    polylines=vectorize(skeleton,smooth_lines,dp_epsilon,min_contour_length,canceled,_progress)
    _progress(95,"Generando vistas previas…")
    intermediates={name:preview_thumbnail(a) for name,a in (
        ("binary",binary),("smoothed",smoothed),("skeleton",skeleton))}
    _progress(100,f"Se han calculado {len(polylines)} líneas.")
    return polylines,intermediates
