# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Tracer Raster Plus — unified plugin entry/controller, GPL-2.0-or-later.
Based on Raster Tracer by Mikhail Kondratyev (MIT).
"""
import os
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction
from qgis.core import QgsProject, QgsRasterLayer, Qgis
from .color_picker import ColorPicker
from .raster_tracer_dockwidget import RasterTracerDockWidget
from .pointtool import PointTool


class RasterTracer:
    def __init__(self,iface):
        self.iface=iface
        self.canvas=iface.mapCanvas()
        self.action=None
        self.dock=None
        self.tool=None
        self.previous_tool=None
        self.picker=None;self.picker_previous=None;self.picker_callback=None
        self.menu="&Tracer Raster Plus"

    def initGui(self):
        icon=QIcon(os.path.join(os.path.dirname(__file__),"icon.png"))
        self.action=QAction(icon,"Tracer Raster Plus",self.iface.mainWindow())
        self.action.setToolTip("Trazado de detalle, vectorización, reconstrucción de redes y polígonos")
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(self.menu,self.action)
        self.iface.addToolBarIcon(self.action)

    def run(self,*args):
        if self.dock is None:
            self.dock=RasterTracerDockWidget(self.iface,self.iface.mainWindow())
            self.tool=PointTool(self.canvas,self.iface,self.dock)
            self.dock.closingPlugin.connect(self.on_close)
            self.dock.pickColorRequested.connect(self.start_pick)
            self.dock.activate.clicked.connect(self.activate_tool)
            self.dock.raster.layerChanged.connect(self.tool.set_raster)
            self.dock.raster.layerChanged.connect(self.on_raster_change)
            self.dock.tabs.currentChanged.connect(self.on_tab_changed)
            self.canvas.destinationCrsChanged.connect(self.on_crs_change)
            self.canvas.currentLayerChanged.connect(self.on_layer_change)
            self.iface.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea,self.dock)
            layers=[l for l in QgsProject.instance().mapLayers().values()
                    if isinstance(l,QgsRasterLayer) and l.providerType()=="gdal"]
            if layers:self.dock.raster.setLayer(layers[0])
            self.tool.set_raster(self.dock.raster.currentLayer())
        self.dock.show()
        self.dock.raise_()
        if self.dock.tabs.currentIndex()==0:self.activate_tool()

    def activate_tool(self,*args):
        self.cancel_pick()
        if self.dock.tabs.currentIndex()!=0:self.dock.tabs.setCurrentIndex(0)
        if self.canvas.mapTool() is not self.tool:
            self.previous_tool=self.canvas.mapTool()
            self.canvas.setMapTool(self.tool)
        if self.tool.source is not None:
            self.tool.status("Marca el inicio sobre el ráster con una capa de líneas en edición.")

    def release_tool(self):
        if self.tool is not None and self.canvas.mapTool() is self.tool:
            try:
                if self.previous_tool is not None:self.canvas.setMapTool(self.previous_tool)
                else:self.canvas.unsetMapTool(self.tool)
            except RuntimeError:
                self.canvas.unsetMapTool(self.tool)
        if self.tool is not None:self.tool.reset()
        self.previous_tool=None

    def on_tab_changed(self,index):
        self.cancel_pick()
        if index==0:self.activate_tool()
        else:
            self.release_tool()
            if index==2 and self.dock.network.layer.currentLayer() is None:self.dock.network.use_active()

    def start_pick(self,callback):
        self.cancel_pick()
        raster=self.dock.raster.currentLayer()
        try:
            if not isinstance(raster,QgsRasterLayer) or raster.providerType()!="gdal":
                raise ValueError("Selecciona un ráster local abierto con GDAL.")
            self.picker_previous=self.canvas.mapTool()
            self.picker_callback=callback
            self.picker=ColorPicker(self.canvas,raster,self.finish_pick,self.pick_error)
            self.canvas.setMapTool(self.picker)
            self.iface.messageBar().pushMessage("Tracer Raster Plus","Clic sobre el píxel del ráster. Esc o clic derecho para cancelar.",Qgis.MessageLevel.Info,6)
        except Exception as e:
            self.cancel_pick();self.pick_error(str(e))

    def pick_error(self,msg):
        self.iface.messageBar().pushMessage("Tracer Raster Plus",msg,Qgis.MessageLevel.Warning,6)

    def finish_pick(self,color):
        callback=self.picker_callback
        self.cancel_pick()
        if color is not None and callback is not None:callback(color)

    def cancel_pick(self):
        if self.picker is None:return
        picker,previous=self.picker,self.picker_previous
        self.picker=self.picker_previous=self.picker_callback=None
        if self.canvas.mapTool() is picker:
            try:
                if previous is not None:self.canvas.setMapTool(previous)
                else:self.canvas.unsetMapTool(picker)
            except RuntimeError:self.canvas.unsetMapTool(picker)
        picker.deleteLater()

    def on_close(self):
        self.cancel_pick()
        self.release_tool()
        if self.dock is not None and self.dock.automatic.task is not None:
            self.dock.automatic.shutdown()
        if self.dock is not None and self.dock.network.task is not None:
            self.dock.network.shutdown()

    def on_raster_change(self,*args):
        self.cancel_pick()

    def on_crs_change(self,*args):
        self.cancel_pick()
        if self.tool is not None:
            self.tool.reset()
            self.tool.status("Ha cambiado el CRS del mapa. Marca un nuevo inicio.")

    def on_layer_change(self,*args):
        if self.tool is not None and self.tool.layer_id is not None:
            active=self.iface.activeLayer()
            if active is None or active.id()!=self.tool.layer_id:self.tool.reset()

    def unload(self):
        if self.dock is not None:
            self.on_close()
            self.canvas.destinationCrsChanged.disconnect(self.on_crs_change)
            self.canvas.currentLayerChanged.disconnect(self.on_layer_change)
            self.dock.closingPlugin.disconnect(self.on_close)
            self.dock.tabs.currentChanged.disconnect(self.on_tab_changed)
            self.dock.automatic.dispose()
            self.dock.network.dispose()
            self.dock.pickColorRequested.disconnect(self.start_pick)
            self.tool.dispose()
            self.dock.raster.layerChanged.disconnect(self.tool.set_raster)
            self.dock.raster.layerChanged.disconnect(self.on_raster_change)
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.tool.deleteLater()
            self.tool=self.dock=None
        if self.action is not None:
            self.iface.removePluginMenu(self.menu,self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.deleteLater()
            self.action=None
