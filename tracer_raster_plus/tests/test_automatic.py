# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus — regression tests, 2026-12-26.
"""Reproducible tests for the automatic image pipeline (NumPy only)."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tracer_raster_plus.automatic_processing import (binarize,box_sum,run_pipeline,
                                                     vectorize,skeletonize_image,
                                                     smooth,close_gaps)

def image(mask,fg=(0,0,0),bg=(255,255,255)):
    return np.where(mask[:,:,None],np.array(fg,dtype=np.uint8),np.array(bg,dtype=np.uint8))

def lines(mask,**kwargs):
    return run_pipeline(image(mask),np.ones(mask.shape,bool),min_contour_length=1,**kwargs)

# Mixed graph: disconnected ring, T-junction, diagonal and thin line.
mask=np.zeros((120,180),bool)
mask[15,20:61]=True;mask[45,20:61]=True
mask[15:46,20]=True;mask[15:46,60]=True
mask[65,12:53]=True;mask[65:96,32]=True
for n in range(20):mask[75+n,100+n]=True
mask[20:40,140]=True
result=vectorize(mask,smooth_lines=False,min_contour_length=1)
assert len(result)==6,len(result)
rings=[pts for pts,l in result if np.array_equal(pts[0],pts[-1])]
assert len(rings)==1
# Every undirected edge represented only once.
edges=set()
for pts,length in result:
    for a,b in zip(pts[:-1],pts[1:]):
        p,q=tuple(a),tuple(b);edge=tuple(sorted((p,q)))
        assert edge not in edges
        edges.add(edge)
assert len(edges)==140+70+19+19,len(edges)
print("PASS: disconnected rings, junctions, diagonals, one traversal per edge")
valid=np.ones(mask.shape,bool)
rgb=image(mask)
assert np.array_equal(binarize(rgb,valid),mask)
assert np.array_equal(binarize(image(mask,(255,255,255),(0,0,0)),valid,invert=True),mask)
assert np.array_equal(binarize(rgb,valid,"manual",128),mask)
assert not binarize(np.full_like(rgb,255),valid).any()
color=(45,110,210)
rgb=image(mask,color)
assert np.array_equal(binarize(rgb,valid,"color",color=color,color_tolerance=5),mask)
valid[15,20]=False
assert not binarize(rgb,valid,"color",color=color,color_tolerance=5)[15,20]
print("PASS: dark/bright polarity, Otsu, manual, RGB, uniform image, no-data")
# Thick curve: skeleton becomes thin and is retained end-to-end.
mask2=np.zeros((150,220),bool)
for j in range(12,207):
    i=round(75-30*np.sin(j*np.pi/220))
    mask2[i-3:i+4,j]=True
features,preview=lines(mask2,smooth_method="median",smooth_kernel=3)
assert len(features)==1,len(features)
assert features[0][1]>185
assert set(preview)=={"binary","smoothed","skeleton"}
assert (preview["skeleton"]==0).sum()<(preview["binary"]==0).sum()/3
assert len(features[0][0])<50
print("PASS: median, skeletonization, simplification and preview")
# Box filtering and gap closure.
broken=np.zeros((25,40),bool);broken[12,3:17]=1;broken[12,19:34]=1
closed=close_gaps(broken,3,np.ones_like(broken),lambda: False)
assert closed[12,17:19].all()
assert box_sum(np.ones((3,4),bool),3).shape==(3,4)
a=binarize(image(mask2),np.ones(mask2.shape,bool),"adaptive")
assert a.any() and a.sum()<mask2.size*.4
try:run_pipeline(rgb,valid,canceled=lambda:True);raise AssertionError("Cancellation not respected")
except InterruptedError:pass
print("PASS: gap closure, adaptive threshold and cancel")
print("ALL AUTOMATIC TESTS PASSED")
