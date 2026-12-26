# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus — regression tests, 2026-12-26.
"""Network tests for Tracer Raster Plus 1.1."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tracer_raster_plus.network_engine import reconstruct,merge_degree2,canonical,deduplicate,cleanup_components
from tracer_raster_plus.automatic_processing import binarize

class Raster:
    def __init__(self,img):
        self.img=img;self.height,self.width=img.shape[:2]
    def read_window(self,x,y,w,h):
        return self.img[y:y+h,x:x+w].copy(),np.ones((h,w),bool)
img=np.full((100,100,3),255,np.uint8)
yellow=(230,220,15);blue=(25,110,220)
img[25,10:66]=yellow
img[25,34:36]=255 # real gap in visible line support
src=Raster(img)
lines=[[(10,25),(30,25)],[(40,25),(65,25)],[(30,25),(20,25),(10,25)],[(10,70),(12,70)]]
out,bridges,s=reconstruct(lines,src,distance=14,angle=30,colors=[yellow],tolerance=16,min_evidence=55,isolated_min=5)
print(s)
assert s["duplicates"]==1 and s["isolated"]==1 and s["bridges"]==1 and len(out)==1,(out,bridges,s)
assert {out[0][0],out[0][-1]}=={(10.,25.),(65.,25.)}
assert bridges[0][1]>=55
print("PASS: color supported repair, dedupe, isolated components and merge")
# Unsupported raster corridor rejected (endpoints still valid).
gone=img.copy();gone[25,31:40]=255
out,br,s=reconstruct(lines[:2],Raster(gone),distance=14,colors=[yellow],tolerance=16,min_evidence=55)
assert not br
# Different colors cannot be joined using palette, even when both explicitly selected.
mixed=img.copy();mixed[25,38:66]=blue
out,br,s=reconstruct(lines[:2],Raster(mixed),distance=14,colors=[yellow,blue],tolerance=16,min_evidence=40)
assert not br
# Crossing existing independent segment rejected.
cross=lines[:2]+[[(35,20),(35,30)]]
img2=img.copy();img2[20:31,35]=blue
out,br,s=reconstruct(cross,Raster(img2),distance=14,colors=[yellow],tolerance=16,min_evidence=55,prevent_cross=True)
assert not br
print("PASS: rejects unsupported, different-color and crossing bridges")
# T topology preserved, short attached edge kept, disconnected loop merges.
t=[[(10,10),(20,10)],[(20,10),(30,10)],[(20,10),(20,12)]]
assert len(merge_degree2(t))==3
assert len(cleanup_components(t,10,lambda:False)[0])==3
ring=[[(0,0),(5,0)],[(5,0),(5,5)],[(5,5),(0,5)],[(0,5),(0,0)]]
merged=merge_degree2(ring)
assert len(merged)==1 and merged[0][0]==merged[0][-1]
print("PASS: branch preservation, isolated filtering, closed chain")
# Selection of two independent colors on same mask.
mask=np.zeros((10,20,3),np.uint8);mask[:]=255;mask[2,2:8]=yellow;mask[7,10:17]=blue
b=binarize(mask,np.ones((10,20),bool),"color",color_tolerance=5,colors=(yellow,blue))
assert b.sum()==13
print("PASS: multiple RGB colors")
print("ALL NETWORK TESTS PASSED")
