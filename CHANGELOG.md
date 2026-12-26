# Historial de cambios

## 1.1.0 — 2026-12-26 (estable)

Desarrollo e integración: EPM — Estudios y Proyectos Medioambientales 2012, SLU.

- Cuentagotas del RGB original en Detalle y Automático.
- Paleta de hasta 16 colores y reutilización de la paleta en reconstrucción.
- Vista previa sin añadir capa vectorial.
- Propuestas de uniones mediante proximidad, dirección, búsqueda A* y evidencia RGB.
- Protección frente a cruces existentes; eliminación de duplicados exactos/invertidos, fusión de cadenas de grado 2 y filtrado de componentes aislados.
- Polygonización de recintos cerrados y cálculo de área en unidades cuadradas del CRS.
- Nuevos icono y logotipo en QGIS y datos sintéticos de prueba.
- Preparación del código, avisos de licencias originales, manual, documentación y construcción reproducible para GitHub.
- Pruebas de regresión efectuadas en QGIS 3.40.6/Qt5 (Linux) y validación de motores, geometrías e interfaz en QGIS 4.2.3/Qt6 (Windows 11). [Evidencias](docs/VALIDACION.md).
- Paso de preliminar a estable: metadatos bilingües, documentación de pruebas y preparación para el repositorio oficial QGIS; sin cambios en los motores probados.

## 1.0.0 — 2026-12-26

- Integración de Raster Tracer y AutoTracer.
- Trazado semiautomático, detección por intensidad/RGB, filtros, esqueletización, caminos topológicos y traspaso de resultados a Detalle.
- Prueba de la versión 1.0.0 en QGIS 4.2.3 por el usuario.
