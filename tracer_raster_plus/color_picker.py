# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus integration and extensions.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""One-click raw raster color sampling in the QGIS map canvas."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.core import QgsCoordinateTransform,QgsProject,QgsRasterLayer
from qgis.gui import QgsMapTool
from .utils import RasterSource

class ColorPicker(QgsMapTool):
    def __init__(self,canvas,raster,callback,error):
        super().__init__(canvas)
        self.raster_id=raster.id()
        self.source=RasterSource.from_uri(raster.source())
        self.callback=callback;self.error=error
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolName("Tracer Raster Plus: cuentagotas")
    def canvasReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.RightButton:
            self.callback(None);return
        if event.button()!=Qt.MouseButton.LeftButton:return
        try:
            raster=QgsProject.instance().mapLayer(self.raster_id)
            if not isinstance(raster,QgsRasterLayer):raise ValueError("El ráster ya no está disponible.")
            tr=QgsCoordinateTransform(self.canvas().mapSettings().destinationCrs(),raster.crs(),QgsProject.instance())
            pt=tr.transform(event.mapPoint())
            i,j=self.source.to_pixel(pt.x(),pt.y())
            rgb,valid=self.source.read_window(j,i,1,1)
            if not valid[0,0]:raise ValueError("El píxel no tiene datos.")
            self.callback(QColor(*(int(v) for v in rgb[0,0])))
        except Exception as exc:self.error(str(exc))
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.callback(None);event.accept()
        else:super().keyPressEvent(event)
