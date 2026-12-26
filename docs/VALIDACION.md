# Validación funcional — Tracer Raster Plus 1.1.0

**EPM — Estudios y Proyectos Medioambientales 2012, SLU**  
26 de diciembre de 2026 · Resultado: versión estable para los flujos comprobados.

[Inicio](../README.md) · [Manual](MANUAL_DE_USO.md) · [Diagnóstico reproducible](../scripts/diagnose_installed.py)

## Entornos y alcance

- Linux: QGIS 3.40.6 / Qt 5.15.15; cuatro baterías de regresión (motor de redes, procesamiento automático, integración PyQGIS y GUI) superadas con el ZIP preliminar.
- Windows 11: QGIS 4.2.3 Belém do Pará, Qt y PyQt 6.11.0, Python 3.12.15, GDAL 3.13.3. El usuario ejecutó el script de diagnóstico dentro de QGIS y comprobó los modos del panel de forma manual.
- La estabilización conserva los motores Python previamente probados; cambia metadatos y documentación. La batería local se repite sobre el nuevo ZIP.
- No se ha certificado macOS, cada versión intermedia de QGIS, todos los tipos de cartografía ni la exactitud de cartografía oficial.

## 1. Trazado de detalle

Diagnóstico sintético: **381 puntos, 100 % sobre píxeles negros**. Prueba manual con carretera amarilla: selección de color fijo, ajuste de 3 px y suavizado; línea continua después de ocultar el ráster.

![Trazado de detalle completado, capa vectorial aislada](validacion/01-detalle.webp)

## 2. Vectorización automática RGB

Diagnóstico: **5 líneas azules** y tres imágenes de vista previa en el ejemplo multicolor. Prueba manual en mapa de carreteras: **18 líneas**. Vista actual, color RGB amarillo (paleta #FCFC51), tolerancia 35, sin filtro, cierre 3 × 3, simplificación 0,75 px y longitud mínima 5 px.

![Extracción automática de 18 líneas](validacion/02-automatico.webp)

## 3. Propuestas y reconstrucción de red

Con distancia de 15 px, desviación 35°, referencia a la paleta, tolerancia RGB 35 y evidencia mínima del 45 %, se propusieron **4 de 7 conexiones candidatas**. La capa naranja permite revisar los tramos antes de consolidar.

![Cuatro uniones propuestas sobre la red](validacion/03-propuestas.webp)

La reconstrucción produjo **12 líneas**, cuatro uniones, cero duplicadas y un fragmento aislado eliminado; la capa de entrada permaneció intacta. La reducción del número de entidades fue del 33,3 %. No todos los cortes son reparables: debe revisarse su apoyo cartográfico.

![Panel con resultado de la reconstrucción](validacion/04-red-reconstruida.webp)

## 4. Polygonización de la red reconstruida

Ejemplo sintético incluido en el ZIP: `demo_recintos.tif` y `demo_red_partida.gpkg`, EPSG:25830. El diagnóstico de Windows creó una unión con evidencia del 77,8 %, eliminó un duplicado y un fragmento aislado, obtuvo una línea cerrada y generó **un recinto válido de 14.400 m²**. No modificó el proyecto ni las geometrías de entrada.

![Recinto sintético y unión de la discontinuidad superior](validacion/05-recinto-reconstruido.webp)

La prueba manual del panel confirmó la creación de **1 polígono**, con relleno visible y barra al 100 %. El área numérica procede del diagnóstico automatizado, no de una tabla de atributos visible en esta captura.

![Generación de un polígono en la interfaz QGIS 4.2.3](validacion/06-poligono.webp)

## Resumen

| Función | Resultado |
|---|---|
| Trazado A*, ajuste y suavizado | Correcto en diagnóstico y prueba manual |
| Color RGB, previsualización y vectorización | Correcto |
| Propuestas, reparación y limpieza | Correcto |
| Polygonización y área (CRS proyectado) | Correcto |
| Conservación de la capa de entrada | Correcto en pruebas automatizadas |

## Reproducción

Instala el ZIP y abre el complemento. Ejecuta `scripts/diagnose_installed.py` desde el editor de consola Python de QGIS; no modifica el proyecto ni lo cierra. Los datos se encuentran dentro de `tracer_raster_plus/ejemplo/`. Para las interacciones manuales, sigue los ejercicios del [manual](MANUAL_DE_USO.md). Las pruebas independientes de regresión se describen en [DESARROLLO.md](DESARROLLO.md).

Las imágenes son capturas reales aportadas durante la validación. Se incluyen las vistas vectoriales sin mapa base visible y los ejemplos sintéticos; se excluye la captura de la consola con la ruta personal de Windows. Las capturas son evidencia de funcionamiento, no mediciones de precisión geográfica.
