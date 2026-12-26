# Tracer Raster Plus — English overview

[Español](../README.md) · [User manual (Spanish)](MANUAL_DE_USO.md)

**Developed and integrated by EPM — Estudios y Proyectos Medioambientales 2012, SLU.**

Tracer Raster Plus 1.1.0 is an independent QGIS plugin combining adapted Raster Tracer and AutoTracer functionality. It supports point-to-point raster tracing, automatic thresholding and RGB multicolor extraction, skeleton-based line vectorization, conservative network reconstruction, duplicate cleanup, chain merging and polygonization of closed linework.

**Stable release:** QGIS 4.2.3 / Qt 6.11.0 / Python 3.12.15 on Windows 11: the installed diagnostic and manual main-workflow tests passed. Version 1.1.0 also passed the four regression suites on QGIS 3.40.6 / Qt5 on Linux. See the [validation report and screenshots](VALIDACION.md). Other versions and macOS have not been exhaustively tested.

Use an 8-bit georeferenced local raster (RGB, grayscale or indexed RGB); direct web map services and rendered layer styles are not processed. QGIS, GDAL and NumPy are required.

## Quick start

1. Download the installable ZIP from this repository's Releases, or run `python scripts/build_plugin.py` from the repository root.
2. Install via QGIS Plugins → Manage and Install Plugins → Install from ZIP.
3. Select the input raster. In **Automático**, choose an intensity or RGB detection method, preview and vectorize.
4. In **Red y polígonos**, propose connections, inspect their evidence, then rebuild the network. Refine in **Detalle**.
5. Polygonize closed linework and export reviewed temporary layers to GeoPackage.

## Support

Contact: tracerrasterplus.epm@outlook.com · [Issue tracker](https://github.com/mliendo76-cmd/tracer-raster-plus/issues).

## License and credits

The combined code is prepared under GPL-2.0-or-later, retaining Raster Tracer's original MIT notice (Mikhail Kondratyev, 2019). AutoTracer 1.5.0 (Pradip and Suchita Mitra) includes a GPL v2-or-later LICENSE while its README refers to MIT; both statements are preserved. See [NOTICE](../NOTICE.md), [LICENSE](../LICENSE) and [Spanish license notes](LICENCIA_ES.md). EPM has explicitly authorised distribution of its project graphics under GPL-2.0-or-later; trademark rights are not granted.

This is not an official release of either original project or QGIS. No warranty. See the [Spanish manual](MANUAL_DE_USO.md) for limitations, reproducible examples and recommended quality checks.
