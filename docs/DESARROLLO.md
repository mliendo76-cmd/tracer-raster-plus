# Desarrollo y pruebas

## Estructura

| Archivo / carpeta | Función |
|---|---|
| tracer_raster_plus/__init__.py | Punto de entrada classFactory de QGIS |
| raster_tracer.py + raster_tracer_dockwidget.py | Ciclo de vida y panel unificado |
| pointtool.py, astar.py, utils.py, line_simplification.py | Trazado semiautomático, lectura GDAL, coordenadas y suavizado |
| automatic_processing.py | Detección, filtros, esqueletización, grafo y simplificación |
| automatic_panel.py | Parámetros, tareas, vistas previas y salida automática |
| color_picker.py | Muestreo RGB de píxel original sobre el lienzo |
| network_engine.py | Extremos, tangentes, elección de parejas, A*, evidencia, fusión y limpieza |
| network_panel.py | Tareas de reconstrucción, control de capas y polygonización GEOS/PyQGIS |
| branding/ | Recursos gráficos originales y PNG de visualización |
| ejemplo/ | GeoTIFF y GeoPackage sintéticos |
| tests/ | Pruebas de regresión, motores e interfaz |
| scripts/build_plugin.py | Empaquetado reproducible con Python estándar |

Los archivos de los módulos del cuadro están dentro de `tracer_raster_plus/`.

La lógica de cálculo NumPy/GDAL se separa de la gestión de capas QGIS. Las tareas QgsTask permiten cancelación cooperativa y la creación/edición de capas se realiza en el hilo de interfaz. La polygonización usa geometrías PyQGIS y GEOS; la cancelación se comprueba entre fases.

## Preparar el entorno

Utiliza el intérprete Python suministrado con QGIS que pueda importar `qgis.core`, `osgeo.gdal` y `numpy`. En Linux con paquetes del sistema de QGIS puede ser `/usr/bin/python3`; en Windows usa la consola OSGeo4W de la instalación adecuada. No uses un Python sin PyQGIS ni instales PyQGIS desde pip.

Desde la raíz del repositorio:

```bash
python -c "from qgis.core import Qgis; print(Qgis.QGIS_VERSION)"
python tracer_raster_plus/tests/test_network.py
python tracer_raster_plus/tests/test_automatic.py
python tracer_raster_plus/tests/smoke_test.py
python tracer_raster_plus/tests/test_v11_gui.py
```

En Linux sin pantalla, define `QT_QPA_PLATFORM=offscreen` antes de las pruebas de interfaz. Mantén un entorno de prueba separado de proyectos reales. Los scripts de GUI crean capas temporales y cierran su proceso al finalizar.

## Construcción

El empaquetado no requiere QGIS ni bibliotecas externas:

```bash
python scripts/build_plugin.py
```

El ZIP de salida se construye a partir de la carpeta fuente, con raíz `tracer_raster_plus/`; excluye cachés, bytecode y scripts de regresión (conservados en el repositorio), e incluye licencias, documentación, datos sintéticos y originales gráficos. También escribe la suma SHA-256. El modo `--release` comprueba que hayas completado las direcciones de repositorio, incidencias, página del proyecto, correo público y estado estable. No realiza publicaciones ni resuelve permisos legales.

No confundir con el ZIP automático "Source code" de GitHub, que contiene el repositorio entero y no es un ZIP instalable de QGIS.

## Pruebas disponibles

- test_network.py: reparación conservadora, rechazo de cruces y colores distintos, duplicados, componentes aislados, fusión, ciclos y multicolor.
- test_automatic.py: intensidad y RGB, polaridad, NoData, grafos, bucles, filtros, esqueletización, cierre y cancelación.
- smoke_test.py: integración de QGIS, trazado con diferentes CRS, eventos, edición, vectorización, cancelación y restauración de la herramienta.
- test_v11_gui.py: iconos, logotipo, cuentagotas, paleta, previsualización, red reconstruida y polygonización de recinto válido.

Entornos comprobados: QGIS 3.40.6 / Qt5 en Linux (las cuatro baterías anteriores) y QGIS 4.2.3 / Qt6 en Windows 11 (diagnóstico instalado y pruebas manuales). Consulta [VALIDACION.md](VALIDACION.md). No se afirma que la batería completa independiente se ejecutara en Windows. Revisa nuevos avisos y cambios de API; no amplíes el rango declarado de compatibilidad sin probarlo.

El diagnóstico de la instalación se proporciona en [scripts/diagnose_installed.py](../scripts/diagnose_installed.py). Se ejecuta desde el editor de la consola Python del QGIS abierto, no cierra QGIS y no incorpora capas al proyecto.
