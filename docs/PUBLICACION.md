# Publicación de Tracer Raster Plus 1.1.0

EPM — Estudios y Proyectos Medioambientales 2012, SLU.

## Identidad y enlaces

| Campo | Valor |
|---|---|
| Nombre | Tracer Raster Plus |
| Versión | 1.1.0 |
| Estado | Estable; experimental=False |
| Desarrollador e integrador | EPM — Estudios y Proyectos Medioambientales 2012, SLU |
| Contacto | tracerrasterplus.epm@outlook.com |
| Código y página principal | https://github.com/mliendo76-cmd/tracer-raster-plus |
| Incidencias | https://github.com/mliendo76-cmd/tracer-raster-plus/issues |
| Licencia del conjunto y gráficos autorizados | GPL-2.0-or-later |
| Categoría | Raster |
| QGIS mínimo/máximo | 3.40 / 4.2.3 |
| Descripción (EN) | Semi-automatic raster tracing, automatic line vectorization, network reconstruction and polygonization. |

## Preparación

- [x] Repositorio público con código fuente, manual y licencias.
- [x] Correo exclusivo de soporte proporcionado y confirmado por EPM.
- [x] Distribución de logotipo e icono autorizada por EPM bajo GPL-2.0-or-later, manteniendo los derechos de marca.
- [x] Metadatos en inglés y español, enlaces reales, dependencias y restricciones.
- [x] Pruebas de regresión Linux y diagnóstico y pruebas manuales en QGIS 4.2.3 / Qt6 / Windows 11. Véase [VALIDACION.md](VALIDACION.md).
- [x] Ejemplos sintéticos mínimos; documentación con capturas sin el mapa base visible ni los datos personales de la consola.
- [ ] Aclarar con los autores de AutoTracer la discrepancia entre LICENSE (GPL v2 o posterior) y README (MIT), conservando ambos textos y atribuciones. Documentar la respuesta para los revisores; no se presupone una licencia dual.
- [ ] Confirmar las pruebas adicionales que soliciten los revisores (macOS, otras versiones o flujos).

## Construcción reproducible

Desde la raíz del código fuente:

```bash
python scripts/build_plugin.py --release
```

Se generan el ZIP instalable y una suma SHA-256 en `dist/`. El ZIP contiene una sola carpeta raíz `tracer_raster_plus/` con `metadata.txt`, Python fuente, recursos, licencias y muestras sintéticas. No incluye ejecutables, bibliotecas compiladas ni cachés; los scripts de regresión permanecen en el repositorio. Los archivos PNG, WebP, GeoTIFF y GeoPackage son recursos y datos de prueba, no binarios ejecutables. No utilizar el ZIP automático «Source code (zip)» de GitHub para instalar el complemento.

## Publicación en GitHub

La etiqueta preliminar `v1.1.0` conserva la revisión histórica. La etiqueta final `1.1.0` identifica el código estable sin reescribir la historia publicada. La rama principal contiene el código y evidencias; el instalador puede distribuirse como activo de release o mediante un enlace GitHub a un commit de distribución.

## Presentación en el catálogo oficial QGIS (pendiente)

1. Crea o utiliza una cuenta OSGeo: https://id.osgeo.org/
2. Accede a https://plugins.qgis.org/ con esa cuenta y selecciona **Upload a plugin**.
3. Selecciona el ZIP instalable construido con `--release`. Revisa metadatos, licencia, correo y las URL.
4. Si el formulario lo solicita, aporta el manual, las capturas y el resumen técnico de este repositorio. Conviene adjuntar la respuesta de los autores de AutoTracer al resolver la discrepancia ya documentada.
5. Presenta el complemento. Espera al análisis automático de seguridad y a la revisión de QGIS; responde a las observaciones que puedan emitir sus responsables.

No se considera publicado en el catálogo oficial hasta obtener su aprobación. EPM debe confirmar la presentación y aceptar los términos aplicables con su cuenta OSGeo.

Directrices oficiales: [publicar un complemento](https://plugins.qgis.org/docs/publish), [proceso de aprobación](https://plugins.qgis.org/docs/approval), [seguridad](https://plugins.qgis.org/docs/security-scanning), [compatibilidad QGIS 4](https://plugins.qgis.org/docs/migrate-qgis4/).
