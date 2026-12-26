# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus — regression tests, 2026-12-26.
"""Integration tests with real PyQGIS layers, task manager and map canvas."""
import os,sys,time,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qgis.core import (QgsApplication,QgsProject,QgsRasterLayer,QgsVectorLayer,QgsFeature,
    QgsGeometry,QgsPointXY,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsRectangle,Qgis)
from qgis.gui import QgsMapCanvas,QgsMapTool,QgsMessageBar,QgsMapMouseEvent
from qgis.PyQt.QtWidgets import QMainWindow
from qgis.PyQt.QtCore import Qt,QEvent
from qgis.PyQt.QtGui import QColor
from osgeo import gdal,osr
import numpy as np
from tracer_raster_plus import classFactory
from tracer_raster_plus.utils import RasterSource

app=QgsApplication([],True);app.initQgis()
p=QgsProject.instance()
crs=QgsCoordinateReferenceSystem("EPSG:25830")
web=QgsCoordinateReferenceSystem("EPSG:3857")
p.setCrs(web)
window=QMainWindow();canvas=QgsMapCanvas(window);canvas.setDestinationCrs(web)
window.setCentralWidget(canvas);window.resize(1200,850);window.show()
class Iface:
    def __init__(self):
        self.menu=window.menuBar().addMenu("Complementos");self.tb=window.addToolBar("Plugins")
        self.bar=QgsMessageBar(window)
    def mapCanvas(self):return canvas
    def mainWindow(self):return window
    def addPluginToMenu(self,_,a):self.menu.addAction(a)
    def removePluginMenu(self,_,a):self.menu.removeAction(a)
    def addToolBarIcon(self,a):self.tb.addAction(a)
    def removeToolBarIcon(self,a):self.tb.removeAction(a)
    def addDockWidget(self,area,dock):window.addDockWidget(area,dock)
    def removeDockWidget(self,dock):window.removeDockWidget(dock)
    def messageBar(self):return self.bar
    def activeLayer(self):return canvas.currentLayer()
    def setActiveLayer(self,l):canvas.setCurrentLayer(l);return True
iface=Iface()
def wait(panel):
    end=time.monotonic()+15
    while panel.task is not None and time.monotonic()<end:
        app.processEvents();time.sleep(.02)
    assert panel.task is None,panel.status.text()
with tempfile.TemporaryDirectory() as d:
    name=os.path.join(d,'test.tif')
    ds=gdal.GetDriverByName('GTiff').Create(name,120,120,3,gdal.GDT_Byte)
    ds.SetGeoTransform((600000,2,0,4600000,0,-2));srs=osr.SpatialReference();srs.ImportFromEPSG(25830);ds.SetProjection(srs.ExportToWkt())
    data=np.full((120,120,3),255,np.uint8);yellow=(230,220,15);blue=(25,110,220)
    data[20,20:81]=yellow;data[80,20:81]=yellow;data[20:81,20]=yellow;data[20:81,80]=yellow
    data[20,45:47]=255;data[95,10:65]=blue
    for ix in range(3):ds.GetRasterBand(ix+1).WriteArray(data[:,:,ix])
    ds=None
    source=RasterSource.from_uri(name)
    raster=QgsRasterLayer(name,"Raster prueba");p.addMapLayer(raster)
    layer=QgsVectorLayer("LineString?crs=EPSG:25830","Red partida","memory");p.addMapLayer(layer)
    def mappt(x,y):return QgsPointXY(*source.to_coords(y,x))
    ring=[(52,20),(80,20),(80,80),(20,80),(20,20),(42,20)]
    feats=[]
    for line in (ring,ring[::-1],[(10,100),(12,100)]):
        f=QgsFeature();f.setGeometry(QgsGeometry.fromPolylineXY([mappt(*pt) for pt in line]));feats.append(f)
    assert layer.dataProvider().addFeatures(feats)[0];layer.updateExtents()
    original_wkb=[bytes(f.geometry().asWkb()) for f in layer.getFeatures()]
    canvas.setLayers([layer,raster]);canvas.setCurrentLayer(layer)
    tr=QgsCoordinateTransform(crs,web,p);canvas.setExtent(tr.transformBoundingBox(raster.extent()))
    prior=QgsMapTool(canvas);canvas.setMapTool(prior)
    plugin=classFactory(iface);plugin.initGui();plugin.run();app.processEvents()
    dock=plugin.dock;auto=dock.automatic;net=dock.network
    assert dock.tabs.count()==4
    assert not plugin.action.icon().isNull()
    assert not dock.windowIcon().isNull()
    assert dock.brand_logo.pixmap() is not None and not dock.brand_logo.pixmap().isNull()
    print("PASS: new toolbar icon, dock icon and full wordmark",flush=True)
    dock.tabs.setCurrentIndex(1);auto.threshold.setCurrentIndex(3)
    auto.pick.click();assert plugin.picker is not None
    pt=tr.transform(mappt(30,20))
    e=QgsMapMouseEvent(canvas,QEvent.Type.MouseButtonRelease,plugin.picker.toCanvasCoordinates(pt),Qt.MouseButton.LeftButton)
    e.setMapPoint(pt);plugin.picker.canvasReleaseEvent(e)
    assert plugin.picker is None and canvas.mapTool() is prior
    assert tuple(auto.color.color().getRgb()[:3])==yellow
    auto.add_current_color();auto.color.setColor(QColor(*blue));assert set(auto.palette())=={yellow,blue}
    count=len(p.mapLayers());auto.preview_button.click();wait(auto)
    assert len(p.mapLayers())==count and len(auto.preview.images)==3
    assert dock.tabs.currentWidget() is auto.preview
    dock.tabs.setCurrentIndex(1);auto.min_len.setValue(2);auto.run_button.click();wait(auto)
    assert auto.result_id and p.mapLayer(auto.result_id).featureCount()>=2
    assert p.mapLayer(auto.result_id).customProperty("tracer_raster_plus/palette")
    print("PASS: raw pixel eyedropper, multiple colors, preview without layer, actual vectorization",flush=True)
    dock.tabs.setCurrentIndex(2);net.layer.setLayer(layer);net.color_mode.setCurrentIndex(1)
    net.distance.setValue(12);net.rgb_tol.setValue(16);net.evidence.setValue(55);net.isolated.setValue(5)
    net.preview_button.click();wait(net)
    proposals=[l for l in p.mapLayers().values() if l.name().endswith("– uniones")]
    assert len(proposals)==1 and proposals[0].featureCount()==1,net.status.text()
    assert layer.featureCount()==3 and not layer.isEditable()
    net.run_button.click();wait(net)
    assert net.result_id,net.status.text()
    result=p.mapLayer(net.result_id);assert result.featureCount()==1,net.status.text()
    assert result.crs()==crs
    polyline=next(result.getFeatures()).geometry().asPolyline()
    assert polyline[0]==polyline[-1]
    assert [bytes(f.geometry().asWkb()) for f in layer.getFeatures()]==original_wkb
    assert net.layer.currentLayer()==result
    print("PASS: proposals and network reconstruction, duplicate cleanup, merge, isolation, source unchanged",flush=True)
    net.poly_button.click();wait(net)
    polys=[l for l in p.mapLayers().values() if l.name().endswith("– polígonos")]
    assert len(polys)==1 and polys[0].featureCount()==1,net.status.text()
    polygon=next(polys[0].getFeatures())
    assert polygon.geometry().isGeosValid()
    assert abs(polygon.geometry().area()-14400)<1e-5,polygon.geometry().area()
    assert abs(polygon["area_crs2"]-14400)<1e-5
    print("PASS: polygonization of rebuilt ring; correct georeferenced area and geometry",flush=True)
    # Cancel: no new layer after cancelling from queued state.
    count=len(p.mapLayers());net.run_button.click();net.cancel();wait(net)
    assert len(p.mapLayers())==count
    # Return to detail after network.
    net.edit_button.click();assert result.isEditable() and iface.activeLayer() is result
    assert dock.tabs.currentIndex()==0 and canvas.mapTool() is plugin.tool
    dock.pick_detail.click();assert plugin.picker is not None
    plugin.finish_pick(QColor(*yellow));assert canvas.mapTool() is plugin.tool
    assert dock.fixed_color.isChecked() and tuple(dock.color.color().getRgb()[:3])==yellow
    result.rollBack();plugin.unload();app.processEvents();assert canvas.mapTool() is prior
    canvas.setLayers([]);p.clear()
print("ALL V1.1 GUI TESTS PASSED",flush=True)
os._exit(0)
