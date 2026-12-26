# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus — regression tests, 2026-12-26.
import os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2])) if Path(__file__).resolve().parents[1].name == "tracer_raster_plus" else sys.path.insert(0, os.path.abspath("plus_build"))
from qgis.core import (QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer,
                       QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY, QgsRectangle, Qgis)
from qgis.gui import QgsMapCanvas, QgsMapTool, QgsMessageBar, QgsMapMouseEvent
from qgis.PyQt.QtWidgets import QMainWindow
from qgis.PyQt.QtCore import Qt, QEvent
from qgis.PyQt.QtGui import QKeyEvent
from osgeo import gdal, osr
import numpy as np
from tracer_raster_plus import classFactory
from tracer_raster_plus.utils import RasterSource, trace_segment
from tracer_raster_plus.astar import find_path

app = QgsApplication([], True)
app.initQgis()
p = QgsProject.instance()
crs = QgsCoordinateReferenceSystem("EPSG:25830")
webcrs = QgsCoordinateReferenceSystem("EPSG:3857")
geo = QgsCoordinateReferenceSystem("EPSG:4326")
p.setCrs(webcrs)
window = QMainWindow()
canvas = QgsMapCanvas(window)
canvas.setDestinationCrs(webcrs)
window.setCentralWidget(canvas)
window.resize(800, 600)
window.show()

class Iface:
    def __init__(self):
        self.menu = window.menuBar().addMenu("Complementos")
        self.tb = window.addToolBar("Plugins")
        self.bar = QgsMessageBar(window)
    def mapCanvas(self): return canvas
    def mainWindow(self): return window
    def addPluginToMenu(self, _, action): self.menu.addAction(action)
    def removePluginMenu(self, _, action): self.menu.removeAction(action)
    def addToolBarIcon(self, action): self.tb.addAction(action)
    def removeToolBarIcon(self, action): self.tb.removeAction(action)
    def addDockWidget(self, area, dock): window.addDockWidget(area, dock)
    def removeDockWidget(self, dock): window.removeDockWidget(dock)
    def messageBar(self): return self.bar
    def activeLayer(self): return canvas.currentLayer()
    def setActiveLayer(self,layer): canvas.setCurrentLayer(layer); return True

iface=Iface()
with tempfile.TemporaryDirectory() as d:
    name=os.path.join(d,'curve.tif')
    ds=gdal.GetDriverByName('GTiff').Create(name,220,150,3,gdal.GDT_Byte)
    ds.SetGeoTransform((600000, 2, 0, 4600000, 0, -2))
    srs=osr.SpatialReference(); srs.ImportFromEPSG(25830);ds.SetProjection(srs.ExportToWkt())
    data=np.full((150,220),255,dtype=np.uint8)
    def row(j): return round(75 - 30*np.sin((j-20)*np.pi/180))
    for j in range(20,201):
        i=row(j);data[i,j]=0;data[i-1,j]=0;data[i+1,j]=0
    for n in range(1,4): ds.GetRasterBand(n).WriteArray(data)
    ds=None
    source=RasterSource.from_uri(name)
    path=trace_segment(source,(row(20),20),(row(200),200),(0,0,0),3,True)
    assert len(path)>180 and sum(data[i,j]==0 for i,j in path)/len(path)>0.98
    for ij in [(0,0),(149,219),(row(20),20)]:
        assert source.to_pixel(*source.to_coords(*ij))==ij
    try: source.to_pixel(599999,4600001); raise AssertionError("Out-of-bounds accepted")
    except ValueError: pass
    try: trace_segment(source,(row(20),20),(row(200),200),canceled=lambda:True); raise AssertionError("Cancellation not respected")
    except InterruptedError: pass
    print("PASS: A* follows curve, round-trip pixel coordinates, bounds and cancellation",flush=True)
    # Gray raster and palette raster
    for typ in ("gray","palette"):
        fn=os.path.join(d,typ+'.tif')
        ds=gdal.GetDriverByName('GTiff').Create(fn,220,150,1,gdal.GDT_Byte)
        ds.SetGeoTransform(source.transform);ds.SetProjection(srs.ExportToWkt())
        band=ds.GetRasterBand(1)
        if typ=="palette":
            ct=gdal.ColorTable(); ct.SetColorEntry(0,(0,0,0,255));ct.SetColorEntry(1,(255,255,255,255))
            band.SetRasterColorTable(ct);band.SetRasterColorInterpretation(gdal.GCI_PaletteIndex)
            band.WriteArray((data>0).astype(np.uint8))
        else: band.WriteArray(data)
        band=None;ds=None
        src=RasterSource.from_uri(fn)
        pp=trace_segment(src,(row(20),20),(row(200),200),(0,0,0))
        assert sum(data[i,j]==0 for i,j in pp)/len(pp)>0.98
    print("PASS: grayscale and indexed rasters",flush=True)
    raster=QgsRasterLayer(name,"raster")
    assert raster.isValid()
    p.addMapLayer(raster)
    layer=QgsVectorLayer("MultiLineString?crs=EPSG:4326&field=test:string","trace","memory")
    assert layer.isValid()
    p.addMapLayer(layer)
    canvas.setLayers([layer,raster]);canvas.setCurrentLayer(layer)
    tr=QgsCoordinateTransform(crs,webcrs,p)
    canvas.setExtent(tr.transformBoundingBox(raster.extent()))
    canvas.refresh()
    assert layer.startEditing()
    prior=QgsMapTool(canvas);canvas.setMapTool(prior)
    plugin=classFactory(iface);plugin.initGui();plugin.run()
    app.processEvents()
    tool=plugin.tool
    assert canvas.mapTool() is tool
    assert tool.source is not None,plugin.dock.status.text()
    assert tool.raster_id==raster.id()
    plugin.dock.fixed_color.setChecked(True)
    plugin.dock.smooth.setChecked(False)
    def mp(j,offset=0):
        return tr.transform(QgsPointXY(*source.to_coords(row(j)+offset,j)))
    def wait():
        deadline=time.monotonic()+15
        while tool.task is not None and time.monotonic()<deadline:
            app.processEvents();time.sleep(.02)
        assert tool.task is None, "task timeout"
    tool.click_point(mp(20,1));tool.click_point(mp(100,2));wait()
    assert layer.featureCount()==1,plugin.dock.status.text()
    feature_id=tool.feature_id
    feature=layer.getFeature(feature_id)
    assert feature.geometry().isMultipart()
    original_count=len(tool.points)
    assert original_count>75
    # CRS check: convert geometry to raster coordinate space, verify it follows black trace.
    back=QgsCoordinateTransform(geo,crs,p)
    coords=feature.geometry().asMultiPolyline()[0]
    ratio=sum(data[source.to_pixel(*(lambda q:(q.x(),q.y()))(back.transform(q))) ]==0 for q in coords)/len(coords)
    assert ratio>.98,ratio
    tool.click_point(mp(200));wait()
    assert layer.featureCount()==1 and tool.feature_id==feature_id
    assert len(tool.points)>original_count+80
    tool.undo_segment()
    assert layer.featureCount()==1 and len(tool.points)==original_count
    tool.undo_segment();assert layer.featureCount()==0 and tool.anchor is not None
    print("PASS: async task, multifragment edit, exact feature ID, three CRSs, undo",flush=True)
    # Straight line mode and close/open
    plugin.dock.straight.setChecked(True)
    tool.click_point(mp(100));assert layer.featureCount()==1
    tool.reset();tool.click_point(mp(100));tool.click_point(mp(150))
    assert layer.featureCount()==2
    plugin.dock.close();app.processEvents(); assert canvas.mapTool() is prior
    plugin.run();assert canvas.mapTool() is tool
    # single line output
    single=QgsVectorLayer("LineString?crs=EPSG:25830","single","memory")
    p.addMapLayer(single); canvas.setLayers([single,layer,raster]);canvas.setCurrentLayer(single)
    assert single.startEditing()
    def click(j, button=Qt.MouseButton.LeftButton, offset=0):
        pos=tool.toCanvasCoordinates(mp(j,offset))
        e=QgsMapMouseEvent(canvas, QEvent.Type.MouseButtonRelease, pos, button)
        e.setMapPoint(mp(j,offset))
        tool.canvasReleaseEvent(e)
    click(30);click(50);assert single.featureCount()==1
    assert not next(single.getFeatures()).geometry().isMultipart()
    tool.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_B, Qt.KeyboardModifier.NoModifier))
    assert single.featureCount()==0
    click(50);assert single.featureCount()==1
    click(50,Qt.MouseButton.RightButton)
    assert tool.anchor is None
    plugin.dock.vector_snap.setChecked(True)
    plugin.dock.vector_radius.setValue(20)
    click(30,offset=1)
    assert tool.anchor.vector_snapped
    click(70); assert single.featureCount()==2
    tool.undo_segment();assert single.featureCount()==1
    plugin.dock.vector_snap.setChecked(False)
    tool.reset()
    tool.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier))
    assert not plugin.dock.straight.isChecked()
    print("PASS: mouse/keyboard events, straight mode, vector snapping, separate features, reopen, single-line layer",flush=True)
    plugin.dock.straight.setChecked(False)
    tool.reset();tool.click_point(mp(20));tool.click_point(mp(200));assert tool.task is not None
    tool.cancel_task();assert tool.task is None
    for _ in range(40): app.processEvents();time.sleep(.025)
    assert single.featureCount()==1
    # Switch to automatic: the detail map tool must be released.
    from tracer_raster_plus.automatic_panel import raster_window
    from tracer_raster_plus.automatic_processing import run_pipeline,vectorize,box_sum
    auto=plugin.dock.automatic
    plugin.dock.tabs.setCurrentIndex(1)
    assert canvas.mapTool() is prior
    assert plugin.dock.raster.currentLayer().id()==raster.id()
    assert raster_window(source,raster,canvas,False)==(0,0,220,150)
    original_extent=canvas.extent()
    canvas.setExtent(tr.transformBoundingBox(QgsRectangle(600100,4599870,600200,4599930)))
    cropped=raster_window(source,raster,canvas,True)
    assert cropped[0]>0 and cropped[1]>0 and cropped[2]<source.width and cropped[3]<source.height,cropped
    # Pixel-centre conversion in a cropped output.
    from tracer_raster_plus.automatic_panel import create_result
    sample=np.array([[0,0],[3,4]],np.float32)
    temp_result=create_result(source,cropped,[(sample,5)],crs,"crop",raster.id())
    first=next(temp_result.getFeatures()).geometry().asPolyline()[0]
    assert first==QgsPointXY(*source.to_coords(cropped[1],cropped[0]))
    canvas.setExtent(original_extent)
    auto.min_len.setValue(5)
    auto.run()
    deadline=time.monotonic()+15
    while auto.task is not None and time.monotonic()<deadline:
        app.processEvents();time.sleep(.02)
    assert auto.task is None, "auto task timeout"
    assert auto.result_id,auto.status.text()
    out=p.mapLayer(auto.result_id)
    assert out.isValid() and out.featureCount()==1,(auto.status.text(),out.featureCount())
    assert out.crs()==raster.crs()
    original_result_count=out.featureCount()
    g=next(out.getFeatures())
    assert g["origen"]=="Automático" and g["long_px"]>100
    original_pts=g.geometry().asPolyline()
    assert all(600000<pt.x()<600440 and 4599700<pt.y()<4600000 for pt in original_pts)
    assert len(auto.preview.images)==3
    plugin.dock.tabs.setCurrentIndex(3);auto.preview.stage.setCurrentIndex(2);app.processEvents()
    assert auto.preview.pixmap is not None and not auto.preview.pixmap.isNull()
    plugin.dock.tabs.setCurrentIndex(1)
    auto.edit_result();assert out.isEditable() and canvas.currentLayer() is out
    assert plugin.dock.tabs.currentIndex()==0 and canvas.mapTool() is tool
    tool.click_point(mp(30));tool.click_point(mp(70));wait()
    assert out.featureCount()==original_result_count+1,plugin.dock.status.text()
    assert any(f["origen"]=="Detalle" for f in out.getFeatures())
    tool.undo_segment();assert out.featureCount()==original_result_count
    print("PASS: automatic task, preview, output CRS/attributes, detail handoff and undo",flush=True)
    plugin.dock.tabs.setCurrentIndex(1);auto.run();assert auto.task is not None
    auto.cancel()
    deadline=time.monotonic()+15
    while auto.task is not None and time.monotonic()<deadline:
        app.processEvents();time.sleep(.02)
    assert auto.task is None and auto.result_id==out.id()
    assert "cancelada" in auto.status.text(),auto.status.text()
    # Closing while the background processing runs must not create another layer.
    count=len(p.mapLayers());auto.run();assert auto.task is not None
    plugin.dock.close()
    assert auto.task is None
    for _ in range(40):app.processEvents();time.sleep(.025)
    assert len(p.mapLayers())==count
    out.rollBack()
    plugin.unload();app.processEvents();assert canvas.mapTool() is prior
    print("PASS: cancel pending task, unload and restore previous map tool",flush=True)
    single.rollBack();layer.rollBack();p.clear();canvas.setLayers([])
window.close()
print("ALL TESTS PASSED",flush=True)
# QGIS embedding occasionally fails during interpreter shutdown; QGIS objects
# have been exercised and unloaded, so exit explicitly after successful assertions.
os._exit(0)
