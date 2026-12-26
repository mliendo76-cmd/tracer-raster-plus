# -*- coding: utf-8 -*-
"""Diagnóstico de Tracer Raster Plus 1.1.0 (EPM) en el QGIS abierto.
Ejecutar desde su consola Python. No añade capas, guarda archivos
ni cambia ajustes o ediciones del proyecto. No cierra QGIS.
"""
from pathlib import Path
import traceback
import platform
import importlib

def probar_trp():
    import numpy as np
    from qgis.core import Qgis, QgsRasterLayer, QgsVectorLayer, QgsProject
    from qgis.PyQt.QtCore import QT_VERSION_STR, PYQT_VERSION_STR
    from osgeo import gdal
    paquete = importlib.import_module("tracer_raster_plus")
    base = Path(paquete.__file__).resolve().parent
    from tracer_raster_plus.utils import RasterSource, trace_segment
    from tracer_raster_plus.automatic_processing import run_pipeline
    from tracer_raster_plus.network_panel import (
        input_parts, pixel_parts, WorkTask, make_network_layer,
        make_polygon_layer)
    from tracer_raster_plus.network_engine import reconstruct

    proyecto = QgsProject.instance()
    ids = set(proyecto.mapLayers())
    dirty = proyecto.isDirty()
    print("\n=== DIAGNÓSTICO TRACER RASTER PLUS — EPM ===")
    print(f"QGIS {Qgis.QGIS_VERSION} | Qt {QT_VERSION_STR} | PyQt {PYQT_VERSION_STR}")
    print(f"Python {platform.python_version()} | {platform.platform()} | GDAL {gdal.VersionInfo('RELEASE_NAME')}")
    metadata = (base / "metadata.txt").read_text(encoding="utf-8")
    version = next((line.split("=", 1)[1].strip() for line in metadata.splitlines() if line.startswith("version=")), "?")
    print("Versión instalada:", version)
    print("Ruta instalada:", base)
    if version != "1.1.0":
        raise RuntimeError("Esta prueba corresponde a Tracer Raster Plus 1.1.0.")

    # 1. Trazado de una curva de la muestra oficial del ZIP.
    curva = RasterSource.from_uri(str(base / "ejemplo" / "demo_curva.tif"))
    pix, valid = curva.read_window(0, 0, curva.width, curva.height)
    path = trace_segment(curva, (86, 20), (54, 400), (0, 0, 0), 3, True)
    assert len(path) >= 380, f"Trayectoria demasiado corta: {len(path)}"
    porcentaje = 100 * sum(np.all(pix[r,c] == 0) and valid[r,c] for r,c in path)/len(path)
    assert porcentaje >= 98, f"Ajuste insuficiente: {porcentaje:.2f}%"
    print(f"CORRECTO — Detalle: {len(path)} puntos, {porcentaje:.2f}% sobre píxeles negros.")

    # 2. Extracción en el mapa multicolor de demostración.
    multi = RasterSource.from_uri(str(base / "ejemplo" / "demo_red_multicolor.tif"))
    pix, valid = multi.read_window(0,0,multi.width,multi.height)
    lines, preview = run_pipeline(pix, valid, threshold_method="color", color=(35,105,205),
                                 color_tolerance=20, min_contour_length=5)
    assert len(lines) == 5, f"Esperadas 5 líneas azules, obtenidas {len(lines)}"
    assert set(preview) == {"binary","smoothed","skeleton"}
    print(f"CORRECTO — Automático RGB: {len(lines)} líneas azules y 3 vistas previas.")

    # 3. Reconstrucción del recinto real incluido en el instalador.
    raster_path = str(base / "ejemplo" / "demo_recintos.tif")
    raster = QgsRasterLayer(raster_path, "prueba ráster — no incorporada")
    entrada = QgsVectorLayer(str(base / "ejemplo" / "demo_red_partida.gpkg"),
                            "prueba entrada — no incorporada", "ogr")
    assert raster.isValid() and entrada.isValid()
    assert entrada.featureCount() == 3
    originales = [bytes(f.geometry().asWkb()) for f in entrada.getFeatures()]
    src = RasterSource.from_uri(raster_path)
    partes = pixel_parts(input_parts(entrada), src, entrada.crs(), raster.crs())
    red, puentes, stats = reconstruct(partes, src, distance=12, angle=35,
        colors=[(230,220,15)], tolerance=16, min_evidence=55, isolated_min=5)
    assert (stats["bridges"], stats["duplicates"], stats["isolated"], len(red)) == (1,1,1,1), stats
    salida = make_network_layer(src, red, raster.crs(), "red temporal", raster.id())
    assert salida.isValid() and salida.featureCount() == 1
    linea = next(salida.getFeatures()).geometry().asPolyline()
    assert linea[0] == linea[-1], "La red no quedó cerrada."
    print(f"CORRECTO — Red: 1 unión ({puentes[0][1]:.1f}% evidencia), 1 duplicado y 1 fragmento eliminados; 1 línea cerrada.")

    # 4. Misma ruta PyQGIS/GEOS y salida vectorial que usa el complemento.
    task = WorkTask("polygon", input_parts(salida), None, {"min_area":0}, None)
    assert task.run(), task.error
    poli = make_polygon_layer(task.output, salida.crs(), "polígono temporal")
    assert poli.isValid() and poli.featureCount() == 1
    f = next(poli.getFeatures())
    assert f.geometry().isGeosValid()
    assert abs(f.geometry().area() - 14400) < 1e-5, f.geometry().area()
    assert abs(f["area_crs2"] - 14400) < 1e-5
    print(f"CORRECTO — Polígonos: 1 recinto válido de {f.geometry().area():,.2f} m².")
    assert [bytes(f.geometry().asWkb()) for f in entrada.getFeatures()] == originales
    assert set(proyecto.mapLayers()) == ids and proyecto.isDirty() == dirty
    print("CORRECTO — Proyecto e información de origen sin cambios.")
    print("RESULTADO: TODAS LAS PRUEBAS DE MOTORES Y GEOMETRÍAS SUPERADAS.")
    print("Nota: quedan fuera de este diagnóstico las interacciones manuales con el lienzo y el panel.")
    
try:
    probar_trp()
except Exception:
    print("RESULTADO: ERROR. Copia el diagnóstico completo para su revisión.")
    traceback.print_exc()
