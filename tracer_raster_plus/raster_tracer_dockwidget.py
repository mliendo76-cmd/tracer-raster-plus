# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Unified Qt5/Qt6 dock for Tracer Raster Plus, GPL-2.0-or-later."""
import os
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QIcon, QPixmap
from qgis.PyQt.QtWidgets import (QCheckBox, QDockWidget, QFormLayout, QLabel,
                                 QPushButton, QSpinBox, QVBoxLayout, QWidget,
                                 QTabWidget, QHBoxLayout)
from qgis.core import Qgis
from qgis.gui import QgsColorButton, QgsMapLayerComboBox
from .automatic_panel import AutomaticPanel, PreviewPanel
from .network_panel import NetworkPanel


class RasterTracerDockWidget(QDockWidget):
    closingPlugin = pyqtSignal()
    pickColorRequested = pyqtSignal(object)

    def __init__(self, iface, parent=None):
        super().__init__("Tracer Raster Plus", parent)
        self.setObjectName("TracerRasterPlusDock")
        body=QWidget(self)
        self.setWidget(body)
        layout=QVBoxLayout(body)
        layout.setContentsMargins(8,8,8,8)
        layout.setSpacing(7)

        base = os.path.dirname(__file__)
        self.setWindowIcon(QIcon(os.path.join(base, "icon.png")))
        self.brand_logo = QLabel(body)
        self.brand_logo.setObjectName("TracerRasterPlusLogo")
        self.brand_logo.setAccessibleName("Tracer Raster Plus")
        self.brand_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo = QPixmap(os.path.join(base, "branding", "Tracer_Raster_Plus_logo.png"))
        if not logo.isNull():
            self.brand_logo.setPixmap(logo.scaled(
                216, 68, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
            self.brand_logo.setStyleSheet(
                "QLabel#TracerRasterPlusLogo { background: white; border-radius: 4px; padding: 2px; }")
            brand_row = QHBoxLayout()
            brand_row.setContentsMargins(0, 0, 0, 0)
            brand_row.addWidget(self.brand_logo)
            brand_row.addStretch(1)
            layout.addLayout(brand_row)
        else:
            self.brand_logo.hide()

        top=QFormLayout()
        layout.addLayout(top)
        self.raster=QgsMapLayerComboBox(body)
        self.raster.setFilters(Qgis.LayerFilter.RasterLayer)
        self.raster.setAllowEmptyLayer(True)
        top.addRow("Ráster de origen",self.raster)

        self.tabs=QTabWidget(body)
        layout.addWidget(self.tabs,1)
        detail=QWidget()
        dlayout=QVBoxLayout(detail)
        dlayout.setContentsMargins(7,7,7,7)
        form=QFormLayout()
        dlayout.addLayout(form)

        self.fixed_color=QCheckBox("Color fijo",detail)
        self.color=QgsColorButton(detail)
        self.color.setColor(QColor(0,0,0))
        color_row=QHBoxLayout();color_row.addWidget(self.color,1)
        self.pick_detail=QPushButton("Cuentagotas");color_row.addWidget(self.pick_detail)
        form.addRow(self.fixed_color,color_row)
        self.pick_detail.clicked.connect(lambda:self.pickColorRequested.emit(self.set_detail_color))
        self.snap=QCheckBox("Ajustar al color",detail)
        self.snap.setChecked(True)
        self.snap_radius=QSpinBox(detail)
        self.snap_radius.setRange(1,50)
        self.snap_radius.setValue(3)
        self.snap_radius.setSuffix(" px")
        form.addRow(self.snap,self.snap_radius)
        self.vector_snap=QCheckBox("Ajustar a vértices",detail)
        self.vector_radius=QSpinBox(detail)
        self.vector_radius.setRange(1,50)
        self.vector_radius.setValue(8)
        self.vector_radius.setSuffix(" px")
        form.addRow(self.vector_snap,self.vector_radius)
        self.smooth=QCheckBox("Suavizar líneas",detail)
        self.smooth.setChecked(True)
        form.addRow(self.smooth)
        self.straight=QCheckBox("Tramo recto (A)",detail)
        form.addRow(self.straight)

        self.activate=QPushButton("Activar trazado",detail)
        dlayout.addWidget(self.activate)
        self.status=QLabel("Selecciona una capa de líneas en edición.",detail)
        self.status.setWordWrap(True)
        dlayout.addWidget(self.status)
        help_label=QLabel("Clic izquierdo: añade tramo.\nClic derecho: termina línea.\nA: recto/trazado · B: deshacer tramo\nS: ajustar al color · Esc: cancelar",detail)
        help_label.setWordWrap(True)
        dlayout.addWidget(help_label)
        dlayout.addStretch()

        self.preview=PreviewPanel(self.tabs)
        self.automatic=AutomaticPanel(iface,self,self.preview)
        self.tabs.addTab(detail,"Detalle")
        self.tabs.addTab(self.automatic,"Automático")
        self.network=NetworkPanel(iface,self)
        self.tabs.addTab(self.network,"Red y polígonos")
        self.tabs.addTab(self.preview,"Vista previa")

        self.fixed_color.toggled.connect(self.update_options)
        self.snap.toggled.connect(self.update_options)
        self.vector_snap.toggled.connect(self.update_options)
        self.update_options()

    def set_detail_color(self,color):
        self.fixed_color.setChecked(True)
        self.color.setColor(color)
        self.status.setText(f"Color muestreado: {color.name().upper()}. Marca el inicio.")

    def update_options(self,*args):
        fixed=self.fixed_color.isChecked()
        self.color.setEnabled(fixed)
        self.snap.setEnabled(fixed)
        self.snap_radius.setEnabled(fixed and self.snap.isChecked())
        self.vector_radius.setEnabled(self.vector_snap.isChecked())

    def closeEvent(self,event):
        self.closingPlugin.emit()
        super().closeEvent(event)
