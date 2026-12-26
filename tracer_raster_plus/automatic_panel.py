# SPDX-License-Identifier: GPL-2.0-or-later
# Adapted from AutoTracer 1.5.0 by Pradip and Suchita Mitra.
# Original notices: LICENSE_AUTOTRACER and README_AUTOTRACER_ORIGINAL.md.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Automatic-mode controller for Tracer Raster Plus (GPL-2.0-or-later).
Integrates the automatic algorithm adapted from AutoTracer 1.5.0.
"""
import math
import json
import traceback
import numpy as np
from osgeo import gdal
from qgis.PyQt.QtCore import QMetaType, Qt
from qgis.PyQt.QtGui import QColor, QImage, QPixmap
from qgis.PyQt.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
                                 QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QProgressBar,
                                 QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)
from qgis.core import (Qgis, QgsApplication, QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform, QgsDefaultValue, QgsFeature, QgsField, QgsGeometry,
                       QgsLineSymbol, QgsPointXY, QgsProject, QgsRasterLayer,
                       QgsTask, QgsVectorLayer, QgsMessageLog)
from qgis.gui import QgsColorButton
from .utils import RasterSource
from .automatic_processing import run_pipeline, MAX_PIXELS


class AutoTask(QgsTask):
    def __init__(self, source, window, params, callback):
        super().__init__("Tracer Raster Plus: vectorización automática", QgsTask.Flag.CanCancel)
        self.source, self.window, self.params = source, window, params
        self.callback = callback
        self.polylines = []
        self.previews = {}
        self.phase = "Leyendo ráster…"
        self.error = ""

    def report(self, percentage, message):
        self.phase = message
        self.setProgress(percentage)

    def run(self):
        try:
            self.report(3, "Leyendo ráster…")
            rgb, valid = self.source.read_window(*self.window)
            self.polylines, self.previews = run_pipeline(
                rgb, valid, **self.params,
                progress_callback=self.report, canceled=self.isCanceled)
            return not self.isCanceled()
        except InterruptedError:
            return False
        except Exception as exc:
            self.error = str(exc)
            self.details = traceback.format_exc()
            return False

    def finished(self, result):
        callback, self.callback = self.callback, None
        if callback: callback(self,result)


def raster_window(source, raster, canvas, visible):
    if not visible:
        window=(0,0,source.width,source.height)
    else:
        rect = canvas.extent()
        transform=QgsCoordinateTransform(canvas.mapSettings().destinationCrs(),
                                         raster.crs(), QgsProject.instance())
        r=transform.transformBoundingBox(rect)
        corners=[gdal.ApplyGeoTransform(source.inverse,x,y)
                 for x in (r.xMinimum(),r.xMaximum())
                 for y in (r.yMinimum(),r.yMaximum())]
        x0=max(0,math.floor(min(v[0] for v in corners)))
        x1=min(source.width,math.ceil(max(v[0] for v in corners)))
        y0=max(0,math.floor(min(v[1] for v in corners)))
        y1=min(source.height,math.ceil(max(v[1] for v in corners)))
        window=x0,y0,x1-x0,y1-y0
    if window[2]<=0 or window[3]<=0:
        raise ValueError("La vista actual no intersecta el ráster.")
    if window[2]*window[3]>MAX_PIXELS:
        raise ValueError("Área superior a 8 millones de píxeles. Amplía el zoom y utiliza Vista actual.")
    return window


def create_result(source, window, polylines, crs, raster_name, raster_id):
    """Create one editable temporary layer in the source raster CRS."""
    layer=QgsVectorLayer("LineString",f"TRP · {raster_name} – líneas","memory")
    if not layer.isValid():
        raise ValueError("No se pudo crear la capa de líneas.")
    layer.setCrs(crs)
    provider=layer.dataProvider()
    if not provider.addAttributes([QgsField("origen",QMetaType.Type.QString),
                                   QgsField("long_px",QMetaType.Type.Double)]):
        raise ValueError("No se pudieron crear los campos del resultado.")
    layer.updateFields()
    layer.setDefaultValueDefinition(0,QgsDefaultValue("'Detalle'"))
    features=[]
    x0,y0,_,_=window
    for points,length in polylines:
        coords=[QgsPointXY(*source.to_coords(float(r)+y0,float(c)+x0)) for c,r in points]
        if len(coords)<2:continue
        geometry=QgsGeometry.fromPolylineXY(coords)
        if geometry.isEmpty():continue
        ft=QgsFeature(layer.fields())
        ft.setGeometry(geometry)
        ft.setAttributes(["Automático",round(length,3)])
        features.append(ft)
    if not features:
        raise ValueError("No se han encontrado líneas válidas.")
    result=provider.addFeatures(features)
    ok=result[0] if isinstance(result,tuple) else bool(result)
    if not ok or layer.featureCount()!=len(features):
        raise ValueError("No se pudieron crear todas las entidades de salida.")
    layer.updateExtents()
    layer.setCustomProperty("tracer_raster_plus/source_layer",raster_id)
    layer.setCustomProperty("tracer_raster_plus/source_window",",".join(map(str,window)))
    symbol=QgsLineSymbol.createSimple({"line_color":"12,145,143,255","line_width":"0.40"})
    if symbol and layer.renderer():layer.renderer().setSymbol(symbol)
    return layer


class PreviewPanel(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.images={}
        self.pixmap=None
        layout=QVBoxLayout(self)
        self.stage=QComboBox()
        for title,key in [("Umbral / color","binary"),("Filtrado","smoothed"),("Esqueleto","skeleton")]:
            self.stage.addItem(title,key)
        layout.addWidget(self.stage)
        self.label=QLabel("Ejecuta la vectorización automática para ver el resultado.")
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setMinimumHeight(180)
        layout.addWidget(self.label,1)
        self.caption=QLabel("Negro: píxeles de línea. Blanco: fondo. Vista reducida.")
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.summary=QLabel("");self.summary.setWordWrap(True);layout.addWidget(self.summary)
        self.stage.currentIndexChanged.connect(self.render)

    def set_images(self,images,summary=""):
        self.images=images
        self.summary.setText(summary)
        self.render()

    def render(self,*args):
        data=self.images.get(self.stage.currentData())
        if data is None:
            self.pixmap=None
            self.label.clear()
            self.label.setText("Ejecuta la vectorización automática para ver el resultado.")
            return
        data=np.ascontiguousarray(data,dtype=np.uint8)
        h,w=data.shape
        image=QImage(data.tobytes(),w,h,w,QImage.Format.Format_Grayscale8).copy()
        self.pixmap=QPixmap.fromImage(image)
        self.fit()

    def fit(self):
        if self.pixmap is not None:
            self.label.setPixmap(self.pixmap.scaled(
                max(40,self.label.width()-4),max(40,self.label.height()-4),
                Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()


class AutomaticPanel(QWidget):
    def __init__(self,iface,dock,preview):
        super().__init__(dock)
        self.iface,self.dock,self.preview=iface,dock,preview
        self.task=None
        self.result_id=None
        self.result_raster_id=None
        self.disposed=False
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        scroll=QScrollArea(self)
        scroll.setWidgetResizable(True)
        root.addWidget(scroll,1)
        body=QWidget(scroll)
        scroll.setWidget(body)
        layout=QVBoxLayout(body)
        layout.setContentsMargins(6,6,6,6)

        scope=QGroupBox("Área de trabajo")
        scope_form=QFormLayout(scope)
        self.scope=QComboBox()
        self.scope.addItem("Ráster completo",False)
        self.scope.addItem("Vista actual",True)
        scope_form.addRow("Procesar",self.scope)
        layout.addWidget(scope)

        selection=QGroupBox("Detección de líneas")
        f=QFormLayout(selection)
        self.threshold=QComboBox()
        for title,key in [("Otsu (automático)","otsu"),("Adaptativo","adaptive"),
                          ("Umbral manual","manual"),("Color similar (RGB)","color")]:
            self.threshold.addItem(title,key)
        f.addRow("Método",self.threshold)
        self.manual=QSpinBox()
        self.manual.setRange(0,255);self.manual.setValue(128)
        f.addRow("Umbral",self.manual)
        self.invert=QCheckBox("Líneas claras sobre fondo oscuro")
        f.addRow(self.invert)
        self.color=QgsColorButton();self.color.setColor(QColor(0,0,0))
        color_row=QHBoxLayout();color_row.addWidget(self.color,1)
        self.pick=QPushButton("Cuentagotas");color_row.addWidget(self.pick)
        f.addRow("Color objetivo",color_row)
        self.extra_colors=QListWidget();self.extra_colors.setMaximumHeight(85)
        f.addRow("Colores adicionales",self.extra_colors)
        palette_buttons=QHBoxLayout();self.add_color=QPushButton("Añadir color actual");self.remove_color=QPushButton("Quitar")
        palette_buttons.addWidget(self.add_color,1);palette_buttons.addWidget(self.remove_color)
        f.addRow(palette_buttons)
        self.color_tol=QSpinBox();self.color_tol.setRange(0,255);self.color_tol.setValue(35)
        f.addRow("Tolerancia RGB",self.color_tol)
        layout.addWidget(selection)

        filtering=QGroupBox("Limpieza del ráster")
        f=QFormLayout(filtering)
        self.filter=QComboBox()
        for title,key in [("Ninguno (líneas finas)","none"),("Mediana","median"),("Gaussiano","gaussian")]:
            self.filter.addItem(title,key)
        f.addRow("Filtro",self.filter)
        self.kernel=QComboBox()
        for k in (3,5,7,9,11,15,21):self.kernel.addItem(f"{k} × {k}",k)
        f.addRow("Tamaño",self.kernel)
        self.close_gaps=QComboBox()
        self.close_gaps.addItem("Desactivado",0)
        for k in (3,5,7):self.close_gaps.addItem(f"{k} × {k} px",k)
        self.close_gaps.setToolTip("Puede unir líneas próximas. Revisa antes de guardar.")
        f.addRow("Cerrar huecos",self.close_gaps)
        layout.addWidget(filtering)

        vector=QGroupBox("Salida vectorial")
        f=QFormLayout(vector)
        self.simplify=QCheckBox("Simplificar líneas")
        self.simplify.setChecked(True)
        f.addRow(self.simplify)
        self.epsilon=QDoubleSpinBox();self.epsilon.setDecimals(2)
        self.epsilon.setRange(.1,10);self.epsilon.setSingleStep(.25);self.epsilon.setValue(1.5)
        self.epsilon.setSuffix(" px")
        f.addRow("Tolerancia",self.epsilon)
        self.min_len=QSpinBox();self.min_len.setRange(1,10000);self.min_len.setValue(10)
        self.min_len.setSuffix(" px")
        f.addRow("Longitud mínima",self.min_len)
        layout.addWidget(vector)
        layout.addStretch()

        self.progress=QProgressBar();self.progress.setRange(0,100)
        root.addWidget(self.progress)
        self.status=QLabel("Se creará una capa temporal de líneas.");self.status.setWordWrap(True)
        root.addWidget(self.status)
        buttons=QHBoxLayout()
        self.run_button=QPushButton("Vectorizar")
        self.preview_button=QPushButton("Previsualizar")
        self.cancel_button=QPushButton("Cancelar");self.cancel_button.setEnabled(False)
        buttons.addWidget(self.preview_button);buttons.addWidget(self.run_button,1);buttons.addWidget(self.cancel_button)
        root.addLayout(buttons)
        self.edit_button=QPushButton("Editar el resultado en Detalle")
        self.edit_button.setEnabled(False)
        root.addWidget(self.edit_button)
        self.threshold.currentIndexChanged.connect(self.update_options)
        self.filter.currentIndexChanged.connect(self.update_options)
        self.simplify.toggled.connect(self.update_options)
        self.run_button.clicked.connect(self.run)
        self.preview_button.clicked.connect(lambda:self.start(True))
        self.pick.clicked.connect(lambda:self.dock.pickColorRequested.emit(self.set_picked_color))
        self.add_color.clicked.connect(self.add_current_color)
        self.remove_color.clicked.connect(self.remove_current_color)
        self.cancel_button.clicked.connect(self.cancel)
        self.edit_button.clicked.connect(self.edit_result)
        self.update_options()

    def set_picked_color(self,color):
        self.threshold.setCurrentIndex(3)
        self.color.setColor(color)
        self.message(f"Color muestreado: {color.name().upper()}.")

    def palette(self):
        colors=[tuple(self.color.color().getRgb()[:3])]
        for i in range(self.extra_colors.count()):
            value=self.extra_colors.item(i).data(Qt.ItemDataRole.UserRole)
            if value is not None:
                rgb=tuple(value)
                if rgb not in colors:colors.append(rgb)
        return colors

    def add_current_color(self,*args):
        rgb=tuple(self.color.color().getRgb()[:3])
        if any(tuple(self.extra_colors.item(i).data(Qt.ItemDataRole.UserRole))==rgb
               for i in range(self.extra_colors.count())):return
        if self.extra_colors.count()>=15:
            self.message("Máximo 16 colores por operación.",True);return
        color=QColor(*rgb)
        item=QListWidgetItem(color.name().upper()+"  ·  "+str(rgb))
        item.setData(Qt.ItemDataRole.UserRole,rgb)
        item.setBackground(color)
        item.setForeground(QColor("black") if sum(rgb)>360 else QColor("white"))
        self.extra_colors.addItem(item)

    def remove_current_color(self,*args):
        row=self.extra_colors.currentRow()
        if row>=0:self.extra_colors.takeItem(row)

    def update_options(self,*args):
        method=self.threshold.currentData()
        self.manual.setEnabled(method=="manual")
        self.invert.setEnabled(method!="color")
        self.color.setEnabled(method=="color")
        for w in (self.pick,self.extra_colors,self.add_color,self.remove_color):
            w.setEnabled(method=="color")
        self.color_tol.setEnabled(method=="color")
        self.kernel.setEnabled(self.filter.currentData()!="none")
        self.epsilon.setEnabled(self.simplify.isChecked())

    def message(self,text,warning=False):
        if self.disposed:return
        self.status.setText(text)
        if warning:self.iface.messageBar().pushMessage("Tracer Raster Plus",text,Qgis.MessageLevel.Warning,6)

    def params(self):
        return dict(threshold_method=self.threshold.currentData(),
                    manual_threshold=self.manual.value(),invert=self.invert.isChecked(),
                    color=self.color.color().getRgb()[:3],colors=self.palette() if self.threshold.currentData()=="color" else (),
                    color_tolerance=self.color_tol.value(),
                    smooth_method=self.filter.currentData(),smooth_kernel=self.kernel.currentData(),
                    close_kernel=self.close_gaps.currentData(),smooth_lines=self.simplify.isChecked(),
                    dp_epsilon=self.epsilon.value(),min_contour_length=self.min_len.value())

    def set_busy(self,busy):
        self.run_button.setEnabled(not busy)
        self.preview_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        self.dock.raster.setEnabled(not busy)
        self.edit_button.setEnabled(not busy and self.result_id is not None)

    def run(self,*args):
        self.start(False)

    def start(self,preview_only=False):
        if self.disposed or self.task is not None:return
        if getattr(self.dock,"network",None) is not None and self.dock.network.task is not None:
            self.message("Espera a que termine el cálculo de red.",True);return
        self.pending_preview=preview_only
        raster=self.dock.raster.currentLayer()
        try:
            if not isinstance(raster,QgsRasterLayer) or not raster.isValid() or raster.providerType()!="gdal":
                raise ValueError("Selecciona un ráster local georreferenciado abierto con GDAL.")
            if not raster.crs().isValid():raise ValueError("El ráster necesita un CRS válido.")
            source=RasterSource.from_uri(raster.source())
            window=raster_window(source,raster,self.iface.mapCanvas(),self.scope.currentData())
            self.pending_raster_id=raster.id()
            self.pending_raster_name=raster.name()
            self.pending_crs=QgsCoordinateReferenceSystem(raster.crs())
            self.task=AutoTask(source,window,self.params(),self.finished)
            self.task.setDependentLayers([raster])
            self.task.progressChanged.connect(self.on_progress)
            self.set_busy(True)
            self.progress.setValue(0)
            self.preview.set_images({})
            self.message(f"Procesando {window[2]:,} × {window[3]:,} píxeles…")
            task_id=QgsApplication.taskManager().addTask(self.task)
            if task_id==0:raise ValueError("No se pudo iniciar la tarea.")
        except Exception as exc:
            self.detach_task()
            self.set_busy(False)
            self.message(str(exc),True)

    def on_progress(self,percentage):
        if not self.disposed and self.task is not None:
            self.progress.setValue(round(percentage))
            if not self.task.isCanceled():self.message(self.task.phase)

    def finished(self,task,result):
        if self.task is not task or self.disposed:return
        self.task=None
        self.set_busy(False)
        if not result:
            if task.error:
                QgsMessageLog.logMessage(getattr(task,"details",task.error),
                                         "Tracer Raster Plus",Qgis.MessageLevel.Warning)
                self.message(task.error,True)
            else:self.message("Vectorización cancelada. No se ha añadido ninguna capa.")
            return
        self.preview.set_images(task.previews, f"{len(task.polylines)} líneas detectadas." +
            (" Vista previa: no se creó capa. Vuelve a Automático para vectorizar." if self.pending_preview else ""))
        self.progress.setValue(100)
        if self.pending_preview:
            self.message(f"Vista previa: {len(task.polylines)} líneas potenciales. No se creó ninguna capa.")
            self.dock.tabs.setCurrentWidget(self.preview)
            return
        if not task.polylines:
            self.message("No se encontraron líneas. Ajusta el umbral, color o longitud mínima.",True)
            return
        try:
            if QgsProject.instance().mapLayer(self.pending_raster_id) is None:
                raise ValueError("El ráster de origen ya no está en el proyecto.")
            layer=create_result(task.source,task.window,task.polylines,self.pending_crs,
                                self.pending_raster_name,self.pending_raster_id)
            if task.params.get("threshold_method")=="color":
                layer.setCustomProperty("tracer_raster_plus/palette",json.dumps(task.params.get("colors") or [task.params["color"]]))
            QgsProject.instance().addMapLayer(layer)
            if getattr(self.dock,"network",None) is not None:self.dock.network.layer.setLayer(layer)
            self.result_id=layer.id()
            self.result_raster_id=self.pending_raster_id
            self.edit_button.setEnabled(True)
            self.message(f"{layer.featureCount()} líneas creadas. Guarda la capa temporal como GeoPackage.")
        except Exception as exc:
            self.message(str(exc),True)

    def cancel(self,*args):
        if self.task is not None:
            task=self.task
            self.cancel_button.setEnabled(False)
            self.message("Cancelando…")
            task.cancel()

    def detach_task(self):
        if self.task is not None:
            t,self.task=self.task,None
            t.callback=None
            try:t.progressChanged.disconnect(self.on_progress)
            except (TypeError,RuntimeError):pass
            t.cancel()

    def shutdown(self):
        self.detach_task()
        self.set_busy(False)
        self.message("Vectorización detenida al cerrar el panel.")

    def dispose(self):
        self.detach_task()
        self.disposed=True

    def edit_result(self,*args):
        project=QgsProject.instance()
        result=project.mapLayer(self.result_id) if self.result_id else None
        raster=project.mapLayer(self.result_raster_id) if self.result_raster_id else None
        if result is None or raster is None:
            self.message("La capa de resultado o su ráster ya no están en el proyecto.",True)
            self.edit_button.setEnabled(False)
            return
        if not result.isEditable() and not result.startEditing():
            self.message("No se ha podido activar la edición.",True)
            return
        self.dock.raster.setLayer(raster)
        self.iface.setActiveLayer(result)
        self.dock.tabs.setCurrentIndex(0)
        self.dock.activate.click()
