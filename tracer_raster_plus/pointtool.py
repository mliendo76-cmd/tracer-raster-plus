# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Interactive map digitizing, adapted from Raster Tracer 0.3.3 (MIT).
Original author: Mikhail Kondratyev. QGIS API and Qt6 adaptation.
"""
from dataclasses import dataclass
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.core import (Qgis, QgsApplication, QgsCoordinateTransform, QgsGeometry,
                       QgsPointXY, QgsPointLocator, QgsProject, QgsRectangle,
                       QgsTask, QgsVectorLayer, QgsVectorLayerUtils)
from qgis.gui import QgsMapTool, QgsRubberBand, QgsVertexMarker
from .utils import RasterSource, trace_segment
from .line_simplification import smooth


@dataclass
class Anchor:
    map_point: QgsPointXY
    pixel: tuple
    vector_snapped: bool = False


class TraceTask(QgsTask):
    """Only GDAL/NumPy and plain values on the worker thread."""
    def __init__(self, source, start, goal, color, snap, snap_start, callback):
        super().__init__("Tracer Raster Plus: buscar trayectoria", QgsTask.Flag.CanCancel)
        self.args = (source, start, goal, color, snap, snap_start)
        self.callback = callback
        self.path = None
        self.error = None

    def run(self):
        try:
            self.path = trace_segment(*self.args, canceled=self.isCanceled)
            return not self.isCanceled()
        except InterruptedError:
            return False
        except Exception as exc:
            self.error = str(exc)
            return False

    def finished(self, result):
        callback, self.callback = self.callback, None
        if callback is not None:
            callback(self, result)


class PointTool(QgsMapTool):
    def __init__(self, canvas, iface, dock):
        super().__init__(canvas)
        self.iface = iface
        self.dock = dock
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolName("Tracer Raster Plus")
        self.raster_id = None
        self.source = None
        self.anchor = None
        self.layer_id = None
        self.feature_id = None
        self.points = []
        self.history = []
        self.task = None
        self.last_index = None
        self.last_geometry = None
        self.disposed = False

        self.rubber = QgsRubberBand(canvas, Qgis.GeometryType.Line)
        self.rubber.setColor(QColor(220, 40, 35, 200))
        self.rubber.setWidth(2)
        self.marker = QgsVertexMarker(canvas)
        self.marker.setColor(QColor(220, 40, 35))
        self.marker.setIconSize(9)
        self.marker.hide()
        self.rubber.hide()

    def status(self, text, warning=False):
        if self.disposed:
            return
        self.dock.status.setText(text)
        if warning:
            self.iface.messageBar().pushMessage("Tracer Raster Plus", text, Qgis.MessageLevel.Warning, 5)

    def set_raster(self, layer):
        self.reset()
        self.raster_id, self.source = None, None
        if layer is None:
            self.status("Selecciona el ráster georreferenciado.")
            return
        try:
            if layer.providerType() != "gdal":
                raise ValueError("Se necesita un ráster local abierto con GDAL (por ejemplo, GeoTIFF).")
            if not layer.isValid() or not layer.crs().isValid():
                raise ValueError("El ráster debe tener un CRS válido.")
            self.source = RasterSource.from_uri(layer.source())
            self.raster_id = layer.id()
            self.status("Selecciona la capa vectorial en edición y marca el inicio.")
        except Exception as exc:
            self.status(str(exc), True)

    def project_layer(self, layer_id):
        return QgsProject.instance().mapLayer(layer_id) if layer_id else None

    def current_layer(self, notify=True):
        layer = self.iface.activeLayer()
        if not isinstance(layer, QgsVectorLayer) or layer.wkbType() not in (
                Qgis.WkbType.LineString, Qgis.WkbType.MultiLineString):
            if notify:
                self.status("Selecciona una capa vectorial de líneas 2D (LineString/MultiLineString).", True)
            return None
        if not layer.isEditable():
            if notify:
                self.status("Activa la edición de la capa vectorial.", True)
            return None
        return layer

    def map_crs(self):
        return self.canvas().mapSettings().destinationCrs()

    def transform(self, from_crs, to_crs):
        return QgsCoordinateTransform(from_crs, to_crs, QgsProject.instance())

    def pixel_to_map(self, pixel):
        raster = self.project_layer(self.raster_id)
        if raster is None:
            raise ValueError("El ráster ha sido eliminado.")
        x, y = self.source.to_coords(*pixel)
        return self.transform(raster.crs(), self.map_crs()).transform(QgsPointXY(x, y))

    def make_anchor(self, point, layer):
        raster = self.project_layer(self.raster_id)
        if self.source is None or raster is None:
            raise ValueError("Selecciona el ráster a trazar.")
        snapped = False
        if self.dock.vector_snap.isChecked():
            radius = self.dock.vector_radius.value() * self.canvas().mapUnitsPerPixel()
            area = QgsRectangle(point.x()-radius, point.y()-radius, point.x()+radius, point.y()+radius)
            locator = QgsPointLocator(layer, self.map_crs(), QgsProject.instance().transformContext(), area)
            match = locator.nearestVertex(point, radius)
            if match.isValid():
                point = match.point()
                snapped = True
        p = self.transform(self.map_crs(), raster.crs()).transform(point)
        return Anchor(QgsPointXY(point), self.source.to_pixel(p.x(), p.y()), snapped)

    def canvasReleaseEvent(self, event):
        button = event.button()
        if button == Qt.MouseButton.RightButton:
            if self.task is not None:
                self.status("Espera al resultado o pulsa Esc para cancelar.")
                return
            self.reset()
            self.status("Línea finalizada. Marca otro inicio.")
        elif button == Qt.MouseButton.LeftButton:
            self.click_point(event.mapPoint())

    def click_point(self, point):
        if self.disposed:
            return
        if self.task is not None:
            self.status("Buscando trayectoria. Espera o pulsa Esc.")
            return
        layer = self.current_layer()
        if layer is None:
            return
        if self.layer_id and self.layer_id != layer.id():
            self.reset()
        try:
            goal = self.make_anchor(point, layer)
            if self.anchor is None:
                self.anchor, self.layer_id = goal, layer.id()
                self.last_index = layer.undoStack().index()
                self.show_anchor()
                self.status("Inicio marcado. Marca el siguiente punto.")
                return
            if not self.edit_state_matches(layer):
                self.reset()
                self.status("La capa ha cambiado externamente. Marca un nuevo inicio.", True)
                return
            if self.dock.straight.isChecked():
                self.apply_segment(layer, [self.anchor.map_point, goal.map_point], goal)
            else:
                fixed = self.dock.fixed_color.isChecked()
                color = self.dock.color.color().getRgb()[:3] if fixed else None
                snap = self.dock.snap_radius.value() if fixed and self.dock.snap.isChecked() else 0
                snap_start = not self.points and not self.anchor.vector_snapped
                self.rubber.hide()
                self.task_goal = goal
                self.task_smooth = self.dock.smooth.isChecked()
                self.task = TraceTask(self.source, self.anchor.pixel, goal.pixel,
                                      color, snap, snap_start, self.task_finished)
                self.task.setDependentLayers([layer, self.project_layer(self.raster_id)])
                QgsApplication.taskManager().addTask(self.task)
                self.status("Buscando trayectoria… Esc para cancelar.")
        except Exception as exc:
            self.status(str(exc), True)

    def task_finished(self, task, result):
        if task is not self.task or self.disposed:
            return
        self.task = None
        if not result:
            self.status(task.error or "Trazado cancelado.", bool(task.error))
            return
        layer = self.current_layer(False)
        if layer is None or layer.id() != self.layer_id or self.anchor is None:
            self.reset()
            self.status("La capa de destino ha cambiado. Marca un nuevo inicio.", True)
            return
        if not self.edit_state_matches(layer):
            self.reset()
            self.status("La capa cambió durante el cálculo. Marca otro inicio.", True)
            return
        try:
            raw_path = task.path
            if len(raw_path) < 2:
                raise ValueError("Los puntos coinciden. Marca un punto más alejado.")
            path = raw_path
            if self.task_smooth and len(path) >= 11:
                path = smooth(path, size=2)
            # Original smoothing keeps endpoints; always transform through map CRS.
            points = [self.pixel_to_map(p) for p in path]
            if self.points or self.anchor.vector_snapped:
                points[0] = self.anchor.map_point
            goal = self.task_goal
            if goal.vector_snapped:
                points[-1] = goal.map_point
            new_goal = Anchor(QgsPointXY(points[-1]), goal.pixel if goal.vector_snapped else raw_path[-1], goal.vector_snapped)
            self.apply_segment(layer, points, new_goal)
        except Exception as exc:
            self.status(str(exc), True)

    def apply_segment(self, layer, segment, goal):
        # Keep the actual entity ID; never infer it from feature iteration order.
        if len(segment) < 2:
            raise ValueError("El tramo necesita dos puntos distintos.")
        if self.points:
            merged = self.points + segment[1:]
        else:
            merged = segment[:]
        distinct = [merged[0]]
        for point in merged[1:]:
            if point != distinct[-1]:
                distinct.append(point)
        if len(distinct) == len(self.points) or len(distinct) < 2:
            raise ValueError("El tramo no aporta longitud.")
        conversion = self.transform(self.map_crs(), layer.crs())
        vector_points = [conversion.transform(p) for p in distinct]
        geom = QgsGeometry.fromPolylineXY(vector_points)
        if layer.wkbType() == Qgis.WkbType.MultiLineString:
            if not geom.convertToMultiType():
                raise ValueError("No se pudo crear una geometría multilínea.")
        if geom.isEmpty():
            raise ValueError("La geometría resultante está vacía.")
        previous = (self.anchor, self.points[:], self.feature_id, self.last_index, self.last_geometry)
        layer.beginEditCommand("Tracer Raster Plus: añadir tramo")
        try:
            if self.feature_id is None:
                feature = QgsVectorLayerUtils.createFeature(layer, geom)
                if not layer.addFeature(feature):
                    raise ValueError("No se pudo añadir la entidad a la capa.")
                fid = feature.id()
                if not layer.getFeature(fid).isValid():
                    raise ValueError("No se pudo recuperar el identificador de la entidad.")
            else:
                fid = self.feature_id
                if not layer.getFeature(fid).isValid() or not layer.changeGeometry(fid, geom):
                    raise ValueError("La entidad ha cambiado o ya no existe.")
        except Exception:
            layer.destroyEditCommand()
            raise
        layer.endEditCommand()
        self.history.append(previous)
        self.points, self.anchor, self.feature_id = distinct, goal, fid
        self.last_index = layer.undoStack().index()
        self.last_geometry = bytes(layer.getFeature(fid).geometry().asWkb())
        layer.triggerRepaint()
        self.show_anchor()
        self.rubber.hide()
        self.status("Tramo añadido. Clic izquierdo: continuar; derecho: terminar.")

    def show_anchor(self):
        if self.anchor is not None:
            self.marker.setCenter(self.anchor.map_point)
            self.marker.show()
        else:
            self.marker.hide()

    def canvasMoveEvent(self, event):
        if self.anchor is None or self.task is not None:
            return
        point = event.mapPoint()
        self.rubber.setLineStyle(Qt.PenStyle.SolidLine if self.dock.straight.isChecked() else Qt.PenStyle.DotLine)
        self.rubber.setToGeometry(QgsGeometry.fromPolylineXY([self.anchor.map_point, point]), self.map_crs())
        self.rubber.show()

    def edit_state_matches(self, layer):
        if self.last_index is not None and layer.undoStack().index() != self.last_index:
            return False
        if self.feature_id is not None:
            current = layer.getFeature(self.feature_id)
            return current.isValid() and bytes(current.geometry().asWkb()) == self.last_geometry
        return True

    def undo_segment(self):
        if self.task is not None:
            self.cancel_task()
            return
        if not self.history:
            self.reset()
            self.status("No hay tramos activos para deshacer.")
            return
        layer = self.current_layer(False)
        if layer is None or layer.id() != self.layer_id or not self.edit_state_matches(layer):
            self.reset()
            self.status("La capa cambió. Usa Deshacer de QGIS si corresponde.", True)
            return
        layer.undoStack().undo()
        self.anchor, self.points, self.feature_id, self.last_index, self.last_geometry = self.history.pop()
        layer.triggerRepaint()
        self.show_anchor()
        self.rubber.hide()
        self.status("Último tramo deshecho.")

    def cancel_task(self):
        if self.task is not None:
            task, self.task = self.task, None
            task.callback = None
            task.cancel()
            self.status("Cálculo cancelado. Puedes marcar otro punto.")
            return True
        return False

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_B):
            self.undo_segment()
        elif key == Qt.Key.Key_A:
            self.dock.straight.toggle()
        elif key == Qt.Key.Key_S:
            if self.dock.fixed_color.isChecked():
                self.dock.snap.toggle()
        elif key == Qt.Key.Key_Escape:
            if not self.cancel_task():
                self.reset()
                self.status("Línea finalizada. Marca otro inicio.")
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def reset(self):
        self.cancel_task()
        self.anchor, self.layer_id, self.feature_id, self.last_index = None, None, None, None
        self.points, self.history, self.last_geometry = [], [], None
        self.marker.hide()
        self.rubber.hide()

    def deactivate(self):
        if not self.disposed:
            self.reset()
        super().deactivate()

    def dispose(self):
        if self.disposed:
            return
        self.reset()
        self.disposed = True
        for item in (self.marker, self.rubber):
            self.canvas().scene().removeItem(item)
