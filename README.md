<p align="center">
  <img src="tracer_raster_plus/branding/Tracer_Raster_Plus_logo.png" alt="Tracer Raster Plus" width="460"/>
</p>

# Tracer Raster Plus

**Digitalización de cartografía ráster en QGIS: trazado de detalle, vectorización automática, reconstrucción de redes y polígonos.**

Versión **1.1.0** · GPL-2.0-or-later · Estable

**Desarrollado e integrado por EPM — Estudios y Proyectos Medioambientales 2012, SLU.**

[Manual de uso (ES)](docs/MANUAL_DE_USO.md) · [English overview](docs/README_EN.md) · [Licencia](LICENSE) · [Historial de cambios](CHANGELOG.md) · [Validación y capturas](docs/VALIDACION.md)

## Qué permite hacer

Tracer Raster Plus combina las ideas y el código adaptado de **Raster Tracer** y **AutoTracer** en un complemento independiente. Está orientado a digitalizar mapas topográficos escaneados, cartografía histórica, redes de caminos, hidrografía, límites y otros elementos lineales.

| Modo | Función |
|---|---|
| Detalle | Trazado semiautomático entre puntos sobre el ráster, con A*, selección de color y ajuste a vértices. |
| Automático | Detección Otsu, adaptativa, manual o RGB multicolor; filtros, cierre de huecos, esqueletización y extracción de líneas. |
| Red y polígonos | Propuestas de unión con evidencia cromática, reconstrucción conservadora de extremos, eliminación de duplicados, limpieza, fusión y polygonización. |
| Vista previa | Inspección de máscara, filtrado y esqueleto antes de vectorizar. |

Flujo recomendado: **seleccionar ráster → previsualizar → vectorizar → proponer uniones → reconstruir → corregir en Detalle → generar polígonos → exportar a GeoPackage**.

## Compatibilidad

- Destino principal: QGIS **4.2.3 Belém do Pará**, Qt6, Python 3.12 y Windows 11.
- **1.1.0 validada:** pruebas de regresión PyQGIS 3.40.6/Qt5 en Linux; diagnóstico y pruebas manuales de detalle, automático RGB, reconstrucción y polygonización en QGIS 4.2.3/Qt6/Windows 11. No se han probado exhaustivamente las versiones intermedias ni macOS. El máximo de metadatos se limita a 4.2.3, última versión probada.
- Utiliza PyQGIS, NumPy y GDAL, normalmente instalados con QGIS. No necesita instalar Raster Tracer, AutoTracer, OpenCV ni scikit-image por separado.
- Entrada recomendada: GeoTIFF local georreferenciado de 8 bits (Byte), RGB, escala de grises o paleta RGB. No procesa directamente servicios WMS/WMTS/XYZ ni el estilo renderizado de una capa.

## Instalación

1. Desde **Releases** de este repositorio, descarga el ZIP instalable del complemento. No descargues el archivo automático «Source code (zip)» para instalarlo.
2. En QGIS: **Complementos → Administrar e instalar complementos → Instalar a partir de ZIP**.
3. Selecciona el ZIP sin descomprimirlo, activa Tracer Raster Plus y pulsa su icono.
4. Si actualizas una versión previa, guarda las capas y el proyecto, desactiva el complemento anterior, instala el ZIP y reinicia QGIS si es necesario.

También puedes construir el ZIP a partir del código fuente:

```bash
python scripts/build_plugin.py
```

El ZIP se genera en `dist/`. Para trabajar directamente con el código, copia la carpeta `tracer_raster_plus/` al directorio de complementos Python del perfil QGIS y reinicia.

Consulta el [manual](docs/MANUAL_DE_USO.md) para configuración, ejercicios, límites y solución de problemas.

## Soporte

- Contacto del complemento: **tracerrasterplus.epm@outlook.com**.
- [Incidencias y sugerencias](https://github.com/mliendo76-cmd/tracer-raster-plus/issues).

## Ejemplos y desarrollo

En [tracer_raster_plus/ejemplo](tracer_raster_plus/ejemplo/) hay datos sintéticos georreferenciados. El ejemplo de red partida permite comprobar la reconstrucción y obtener un recinto de 14.400 m² en EPSG:25830.

- [Arquitectura, construcción y pruebas](docs/DESARROLLO.md)
- [Cómo contribuir](CONTRIBUTING.md)
- [Validación funcional y capturas](docs/VALIDACION.md)
- [Preparación para la publicación oficial en QGIS](docs/PUBLICACION.md)

El procesamiento automático no modifica las capas originales; las salidas son temporales. Las ediciones en Detalle sí afectan al búfer de edición de la capa elegida. Revisa exactitud, topología y CRS antes de usar los resultados como cartografía definitiva.

## Validación de la versión 1.1.0

![Resultado de polygonización del recinto de demostración en QGIS 4.2.3](docs/validacion/06-poligono.webp)

La prueba sintética produjo un recinto válido de 14.400 m². En un ensayo con una red de carreteras, 18 entidades iniciales se redujeron a 12 mediante 4 uniones y limpieza. Consulta las [capturas, parámetros y límites del ensayo](docs/VALIDACION.md).

## Autoría y licencia

- **Raster Tracer 0.3.3** — Mikhail Kondratyev (mkondratyev85). [Proyecto original](https://github.com/mkondratyev85/raster_tracer). MIT.
- **AutoTracer 1.5.0** — Pradip y Suchita Mitra. [Proyecto original](https://github.com/Pradipkraze/autotracer) · [Versión QGIS](https://plugins.qgis.org/plugins/AutoTracer/version/1.5.0/). El archivo LICENSE de la versión distribuida dice GPL v2 o posterior; su README menciona MIT. Ambas menciones se conservan.
- **EPM — Estudios y Proyectos Medioambientales 2012, SLU** — desarrollo de la integración independiente Tracer Raster Plus y sus extensiones, 2026.

El código combinado se prepara bajo **GNU General Public License, versión 2 o posterior (GPL-2.0-or-later)**; los avisos MIT originales se mantienen. El complemento no es una actualización oficial de los proyectos originales ni de QGIS.

Consulta el [texto de licencia](LICENSE), [créditos y avisos](NOTICE.md) y [explicación en español](docs/LICENCIA_ES.md), incluidos los términos autorizados por EPM para la identidad gráfica. No se ofrece garantía de adecuación de los resultados a fines técnicos, catastrales o regulatorios.
