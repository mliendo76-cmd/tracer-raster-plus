# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus integration and extensions.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Network reconstruction and polygonization GUI (GPL-2.0-or-later)."""
import json
import math
import traceback
from osgeo import gdal
import numpy as np
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtWidgets import (QCheckBox,QComboBox,QDoubleSpinBox,QFormLayout,
    QGroupBox,QHBoxLayout,QLabel,QProgressBar,QPushButton,QScrollArea,QSpinBox,QVBoxLayout,QWidget)
from qgis.core import (Qgis,QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,
    QgsDefaultValue,QgsFeature,QgsField,QgsFillSymbol,QgsGeometry,QgsLineSymbol,
    QgsMessageLog,QgsPointXY,QgsProject,QgsRasterLayer,QgsTask,QgsVectorLayer)
from qgis.gui import QgsMapLayerComboBox
from .utils import RasterSource
from .network_engine import reconstruct,length,MAX_LINES,MAX_VERTICES


def input_parts(layer,selected=False):
    if not isinstance(layer,QgsVectorLayer) or layer.geometryType()!=Qgis.GeometryType.Line:
        raise ValueError("Selecciona una capa vectorial de líneas.")
    if not layer.crs().isValid():raise ValueError("La capa necesita un CRS válido.")
    if selected and not layer.selectedFeatureCount():raise ValueError("No hay entidades seleccionadas.")
    parts=[]
    features=layer.getSelectedFeatures() if selected else layer.getFeatures()
    count=0
    for f in features:
        geom=f.geometry()
        if not geom or geom.isEmpty():continue
        if geom.requiresConversionToStraightSegments():geom.convertToStraightSegment()
        polylines=geom.asMultiPolyline() if geom.isMultipart() else [geom.asPolyline()]
        for line in polylines:
            if len(line)<2:continue
            parts.append([(p.x(),p.y()) for p in line]);count+=len(line)
            if len(parts)>MAX_LINES or count>MAX_VERTICES:
                raise ValueError("Límite de 50.000 líneas/400.000 vértices. Selecciona un sector.")
    if not parts:raise ValueError("No se encontraron geometrías lineales válidas.")
    return parts

def pixel_parts(parts,src,vector_crs,raster_crs):
    transform=QgsCoordinateTransform(vector_crs,raster_crs,QgsProject.instance())
    out=[]
    for line in parts:
        pts=[]
        for x,y in line:
            p=transform.transform(QgsPointXY(x,y))
            c,r=gdal.ApplyGeoTransform(src.inverse,p.x(),p.y())
            pts.append((c-.5,r-.5))
        out.append(pts)
    return out


class WorkTask(QgsTask):
    def __init__(self,mode,parts,source,params,callback):
        super().__init__("Tracer Raster Plus: "+("polígonos" if mode=="polygon" else "reconstrucción de red"),QgsTask.Flag.CanCancel)
        self.mode,self.parts,self.source,self.params,self.callback=mode,parts,source,params,callback
        self.error="";self.phase="Preparando…";self.output=None;self.bridges=[];self.stats={}
    def report(self,p,m):
        self.phase=m;self.setProgress(p)
    def run(self):
        try:
            if self.mode=="polygon":
                self.report(5,"Construyendo geometrías…")
                geoms=[]
                for i,line in enumerate(self.parts):
                    if i%256==0 and self.isCanceled():return False
                    geoms.append(QgsGeometry.fromPolylineXY([QgsPointXY(x,y) for x,y in line]))
                self.report(25,"Nodificando y disolviendo líneas…")
                noded=QgsGeometry.unaryUnion(geoms)
                if self.isCanceled():return False
                if noded.isEmpty():raise ValueError("No se pudo nodificar la red.")
                self.report(65,"Identificando recintos cerrados…")
                polygons=QgsGeometry.polygonize([noded])
                if self.isCanceled():return False
                self.output=[]
                for geom in polygons.asGeometryCollection():
                    if self.isCanceled():return False
                    if geom.type()!=Qgis.GeometryType.Polygon or geom.isEmpty() or not geom.isGeosValid():continue
                    area=geom.area()
                    if area>0 and area>=self.params["min_area"]:
                        self.output.append((bytes(geom.asWkb()),area))
                self.report(100,f"{len(self.output)} recintos calculados.")
            else:
                self.output,self.bridges,self.stats=reconstruct(
                    self.parts,self.source,**self.params,canceled=self.isCanceled,progress=self.report)
            return not self.isCanceled()
        except InterruptedError:return False
        except Exception as exc:
            self.error=str(exc);self.details=traceback.format_exc();return False
    def finished(self,result):
        cb,self.callback=self.callback,None
        if cb:cb(self,result)


def make_network_layer(source,lines,crs,name,raster_id,origin="Reconstrucción",evidences=None):
    layer=QgsVectorLayer("LineString",name,"memory")
    if not layer.isValid():raise ValueError("No se pudo crear la capa de líneas.")
    layer.setCrs(crs);provider=layer.dataProvider()
    fields=[QgsField("origen",QMetaType.Type.QString),
            QgsField("long_px",QMetaType.Type.Double)]
    if evidences is not None:fields.append(QgsField("evidencia",QMetaType.Type.Double))
    if not provider.addAttributes(fields):raise ValueError("No se pudieron crear los atributos.")
    layer.updateFields();layer.setDefaultValueDefinition(0,QgsDefaultValue("'Detalle'"))
    features=[]
    for i,line in enumerate(lines):
        points=[QgsPointXY(*source.to_coords(y,x)) for x,y in line]
        if len(points)<2:continue
        f=QgsFeature(layer.fields());f.setGeometry(QgsGeometry.fromPolylineXY(points))
        attributes=[origin,round(length(line),3)]
        if evidences is not None:attributes.append(round(evidences[i],1))
        f.setAttributes(attributes);features.append(f)
    if not features:raise ValueError("No hay líneas de salida.")
    if not provider.addFeatures(features)[0] or layer.featureCount()!=len(features):
        raise ValueError("No se pudieron agregar todas las líneas.")
    layer.updateExtents();layer.setCustomProperty("tracer_raster_plus/source_layer",raster_id)
    color="224,143,20,255" if evidences is not None else "12,145,143,255"
    if layer.renderer():layer.renderer().setSymbol(QgsLineSymbol.createSimple({"line_color":color,"line_width":"0.55"}))
    return layer

def make_polygon_layer(polygons,crs,name):
    layer=QgsVectorLayer("MultiPolygon",name,"memory")
    if not layer.isValid():raise ValueError("No se pudo crear la capa de polígonos.")
    layer.setCrs(crs);pr=layer.dataProvider()
    if not pr.addAttributes([QgsField("recinto",QMetaType.Type.Int),QgsField("area_crs2",QMetaType.Type.Double)]):
        raise ValueError("No se pudieron crear los atributos.")
    layer.updateFields();features=[]
    for i,(wkb,area) in enumerate(polygons,1):
        geom=QgsGeometry();geom.fromWkb(wkb)
        if not geom.convertToMultiType():raise ValueError("Geometría de recinto no compatible.")
        f=QgsFeature(layer.fields());f.setGeometry(geom);f.setAttributes([i,float(area)]);features.append(f)
    if not pr.addFeatures(features)[0] or layer.featureCount()!=len(features):
        raise ValueError("No se pudieron agregar todos los polígonos.")
    layer.updateExtents()
    if layer.renderer():layer.renderer().setSymbol(QgsFillSymbol.createSimple({
        "color":"22,156,142,75","outline_color":"12,108,109,255","outline_width":"0.35"}))
    return layer


class NetworkPanel(QWidget):
    def __init__(self,iface,dock):
        super().__init__(dock)
        self.iface,self.dock=iface,dock
        self.task=None;self.result_id=None;self.result_raster_id=None;self.disposed=False
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0)
        scroll=QScrollArea(self);scroll.setWidgetResizable(True);root.addWidget(scroll,1)
        body=QWidget(scroll);scroll.setWidget(body);layout=QVBoxLayout(body);layout.setContentsMargins(6,6,6,6)
        g=QGroupBox("Capa de líneas a procesar");f=QFormLayout(g)
        self.layer=QgsMapLayerComboBox();self.layer.setFilters(Qgis.LayerFilter.LineLayer);self.layer.setAllowEmptyLayer(True)
        f.addRow("Entrada",self.layer)
        self.active_button=QPushButton("Usar capa activa");f.addRow(self.active_button)
        self.selected=QCheckBox("Solo entidades seleccionadas");f.addRow(self.selected)
        layout.addWidget(g)
        g=QGroupBox("Reconstrucción de red");f=QFormLayout(g)
        self.distance=QDoubleSpinBox();self.distance.setRange(1,150);self.distance.setValue(15);self.distance.setSuffix(" px")
        f.addRow("Distancia máxima",self.distance)
        self.angle=QSpinBox();self.angle.setRange(5,85);self.angle.setValue(35);self.angle.setSuffix("°")
        f.addRow("Desviación máxima",self.angle)
        self.color_mode=QComboBox()
        self.color_mode.addItem("Inferir en los extremos","sample")
        self.color_mode.addItem("Paleta de la capa / Automático","palette")
        f.addRow("Referencia de color",self.color_mode)
        self.rgb_tol=QSpinBox();self.rgb_tol.setRange(1,255);self.rgb_tol.setValue(35)
        f.addRow("Tolerancia RGB",self.rgb_tol)
        self.evidence=QSpinBox();self.evidence.setRange(0,100);self.evidence.setValue(55);self.evidence.setSuffix(" %")
        self.evidence.setToolTip("Proporción mínima de píxeles de la conexión que coincide con el color. 0 permite huecos sin evidencia.")
        f.addRow("Evidencia ráster mínima",self.evidence)
        self.no_cross=QCheckBox("Evitar cruzar otras líneas");self.no_cross.setChecked(True);f.addRow(self.no_cross)
        self.show_bridges=QCheckBox("Mostrar las uniones en otra capa");self.show_bridges.setChecked(True);f.addRow(self.show_bridges)
        layout.addWidget(g)
        g=QGroupBox("Limpieza y fusión");f=QFormLayout(g)
        self.dedupe=QCheckBox("Eliminar líneas duplicadas");self.dedupe.setChecked(True);f.addRow(self.dedupe)
        self.merge=QCheckBox("Fusionar cadenas sin bifurcación");self.merge.setChecked(True);f.addRow(self.merge)
        self.isolated=QDoubleSpinBox();self.isolated.setRange(0,10000);self.isolated.setValue(0);self.isolated.setSuffix(" px")
        self.isolated.setToolTip("Elimina solo componentes aislados cuya longitud total sea inferior al umbral. 0 conserva todos.")
        f.addRow("Fragmentos aislados",self.isolated)
        layout.addWidget(g)
        g=QGroupBox("Polígonos por recintos cerrados");f=QFormLayout(g)
        self.min_area=QDoubleSpinBox();self.min_area.setDecimals(6);self.min_area.setRange(0,1e15);self.min_area.setValue(0)
        f.addRow("Área mínima (u. CRS²)",self.min_area)
        self.poly_button=QPushButton("Generar polígonos de la entrada");f.addRow(self.poly_button)
        note=QLabel("Nodifica cruces en 2D y crea caras cerradas; no interpreta pasos a distinto nivel.")
        note.setWordWrap(True);f.addRow(note)
        layout.addWidget(g);layout.addStretch()
        self.progress=QProgressBar();root.addWidget(self.progress)
        self.status=QLabel("Selecciona líneas de entrada. Las capas originales no se modifican.");self.status.setWordWrap(True)
        root.addWidget(self.status)
        br=QHBoxLayout();self.preview_button=QPushButton("Proponer uniones")
        self.run_button=QPushButton("Reconstruir red")
        br.addWidget(self.preview_button);br.addWidget(self.run_button);root.addLayout(br)
        br=QHBoxLayout();self.cancel_button=QPushButton("Cancelar");self.cancel_button.setEnabled(False)
        self.edit_button=QPushButton("Editar red en Detalle");self.edit_button.setEnabled(False)
        br.addWidget(self.cancel_button);br.addWidget(self.edit_button,1);root.addLayout(br)
        self.active_button.clicked.connect(self.use_active)
        self.run_button.clicked.connect(lambda:self.start("network"))
        self.preview_button.clicked.connect(lambda:self.start("proposal"))
        self.poly_button.clicked.connect(lambda:self.start("polygon"))
        self.cancel_button.clicked.connect(self.cancel)
        self.edit_button.clicked.connect(self.edit_result)

    def use_active(self,*args):
        layer=self.iface.activeLayer()
        if isinstance(layer,QgsVectorLayer) and layer.geometryType()==Qgis.GeometryType.Line:self.layer.setLayer(layer)
        else:self.message("Selecciona una capa de líneas en el panel Capas.",True)

    def message(self,msg,warning=False):
        if self.disposed:return
        self.status.setText(msg)
        if warning:self.iface.messageBar().pushMessage("Tracer Raster Plus",msg,Qgis.MessageLevel.Warning,6)

    def busy(self,yes):
        for widget in (self.run_button,self.preview_button,self.poly_button,self.layer,self.active_button):
            widget.setEnabled(not yes)
        self.cancel_button.setEnabled(yes)
        self.edit_button.setEnabled(not yes and self.result_id is not None)

    def start(self,mode):
        if self.disposed or self.task is not None:return
        if self.dock.automatic.task is not None:
            self.message("Espera a que termine el cálculo automático.",True);return
        layer=self.layer.currentLayer()
        try:
            parts=input_parts(layer,self.selected.isChecked());src=None
            self.input_id=layer.id();self.input_name=layer.name()
            self.output_crs=QgsCoordinateReferenceSystem(layer.crs())
            self.pending_mode=mode;self.source_raster_id=None
            if mode=="polygon":
                params={"min_area":self.min_area.value()}
                depend=[layer]
            else:
                raster=self.dock.raster.currentLayer()
                if not isinstance(raster,QgsRasterLayer) or raster.providerType()!="gdal" or not raster.crs().isValid():
                    raise ValueError("Selecciona el ráster georreferenciado de origen.")
                src=RasterSource.from_uri(raster.source())
                parts=pixel_parts(parts,src,layer.crs(),raster.crs())
                self.output_crs=QgsCoordinateReferenceSystem(raster.crs());self.source_raster_id=raster.id()
                colors=[]
                if self.color_mode.currentData()=="palette":
                    stored=layer.customProperty("tracer_raster_plus/palette","")
                    if stored:
                        try:colors=json.loads(stored)
                        except (TypeError,ValueError):pass
                    if not colors:colors=self.dock.automatic.palette()
                self.pending_palette=colors
                params=dict(distance=self.distance.value(),angle=self.angle.value(),colors=tuple(colors),
                            tolerance=self.rgb_tol.value(),min_evidence=self.evidence.value(),
                            merge=self.merge.isChecked(),remove_duplicates=self.dedupe.isChecked(),
                            isolated_min=self.isolated.value(),prevent_cross=self.no_cross.isChecked())
                self.pending_bridges=self.show_bridges.isChecked()
                depend=[layer,raster]
            self.task=WorkTask(mode,parts,src,params,self.finished)
            self.task.setDependentLayers(depend);self.task.progressChanged.connect(self.progress_changed)
            self.busy(True);self.progress.setValue(0)
            if not QgsApplication.taskManager().addTask(self.task):raise ValueError("No se pudo iniciar la tarea.")
        except Exception as e:
            self.detach();self.busy(False);self.message(str(e),True)

    def progress_changed(self,p):
        if self.task is not None and not self.disposed:
            self.progress.setValue(round(p))
            if not self.task.isCanceled():self.message(self.task.phase)

    def finished(self,task,result):
        if self.task is not task or self.disposed:return
        self.task=None;self.busy(False)
        if not result:
            if task.error:
                QgsMessageLog.logMessage(getattr(task,"details",task.error),"Tracer Raster Plus",Qgis.MessageLevel.Warning)
                self.message(task.error,True)
            else:self.message("Cálculo cancelado. No se añadió ninguna capa.")
            return
        try:
            project=QgsProject.instance()
            if project.mapLayer(self.input_id) is None:raise ValueError("La capa de entrada ya no está en el proyecto.")
            self.progress.setValue(100)
            if task.mode=="polygon":
                if not task.output:
                    self.message("No se detectaron recintos cerrados válidos. Reconstruye y revisa la red.",True);return
                layer=make_polygon_layer(task.output,self.output_crs,f"TRP · {self.input_name} – polígonos")
                project.addMapLayer(layer)
                self.message(f"{layer.featureCount()} polígonos creados. Exporta la capa a GeoPackage.")
                return
            if project.mapLayer(self.source_raster_id) is None:raise ValueError("El ráster de origen ya no está.")
            bridge_layer=None;network=None
            if task.bridges and (task.mode=="proposal" or self.pending_bridges):
                bridge_layer=make_network_layer(task.source,[p for p,e in task.bridges],self.output_crs,
                    f"TRP · {self.input_name} – uniones",self.source_raster_id,"Conexión",[e for p,e in task.bridges])
            if task.mode=="network" and task.output:
                network=make_network_layer(task.source,task.output,self.output_crs,
                    f"TRP · {self.input_name} – reconstruida",self.source_raster_id)
                if self.pending_palette:network.setCustomProperty("tracer_raster_plus/palette",json.dumps(self.pending_palette))
            if network is not None:
                project.addMapLayer(network);self.result_id=network.id();self.result_raster_id=self.source_raster_id
                self.layer.setLayer(network);self.selected.setChecked(False);self.edit_button.setEnabled(True)
            if bridge_layer is not None:project.addMapLayer(bridge_layer)
            s=task.stats
            if task.mode=="proposal":
                self.message(f"{s['bridges']} uniones propuestas de {s['candidates']} candidatas. Revisa las líneas naranjas; no se ha creado una red nueva.")
            else:
                self.message(f"Red: {s['output']} líneas · {s['bridges']} uniones · {s['duplicates']} duplicadas · {s['isolated']} aisladas eliminadas. Entrada intacta.")
        except Exception as e:self.message(str(e),True)

    def cancel(self,*args):
        if self.task is not None:
            t=self.task;self.cancel_button.setEnabled(False);self.message("Cancelando…");t.cancel()
    def detach(self):
        if self.task is not None:
            t,self.task=self.task,None;t.callback=None
            try:t.progressChanged.disconnect(self.progress_changed)
            except (TypeError,RuntimeError):pass
            t.cancel()
    def shutdown(self):
        self.detach();self.busy(False);self.message("Cálculo detenido al cerrar el panel.")
    def dispose(self):
        self.detach();self.disposed=True
    def edit_result(self):
        project=QgsProject.instance();l=project.mapLayer(self.result_id) if self.result_id else None
        r=project.mapLayer(self.result_raster_id) if self.result_raster_id else None
        if l is None or r is None:self.message("Ya no existe el resultado o el ráster.",True);return
        if not l.isEditable() and not l.startEditing():self.message("No se pudo activar edición.",True);return
        self.dock.raster.setLayer(r);self.iface.setActiveLayer(l);self.dock.tabs.setCurrentIndex(0);self.dock.activate.click()
