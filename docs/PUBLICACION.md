# Publicación de Tracer Raster Plus en GitHub

Guía para EPM — Estudios y Proyectos Medioambientales 2012, SLU.

## Antes de publicar

- [ ] Confirma qué cuenta u organización propietaria de GitHub alojará el proyecto.
- [ ] Confirma con los autores de AutoTracer la discrepancia GPL/MIT, sin eliminar los avisos ya incluidos.
- [ ] Confirma la autorización de distribución pública de la identidad gráfica y deja sus términos por escrito en los avisos. Revisa asimismo quién puede licenciar los nuevos cambios del proyecto.
- [ ] Prueba esta versión en QGIS 4.2.3/Qt6/Windows 11; mientras tanto, mantén la indicación experimental.
- [ ] Comprueba que no se incluyen datos confidenciales ni cartografía de terceros. Los ejemplos incluidos son sintéticos.

## 1. Crear el repositorio

En GitHub crea un repositorio con nombre recomendado `tracer-raster-plus`. Puedes comenzar en privado hasta completar las comprobaciones anteriores. No generes otro README, .gitignore ni LICENSE, pues ya están incluidos.

Descripción recomendada: «Complemento QGIS para trazado de detalle, vectorización automática, reconstrucción de redes y polígonos. Desarrollado por EPM.»

## 2. Completar metadatos

En `tracer_raster_plus/metadata.txt`, rellena las tres propiedades con la URL real del nuevo repositorio (se dejan vacías deliberadamente hasta conocerla):

```ini
repository=https://github.com/TU-CUENTA/tracer-raster-plus
tracker=https://github.com/TU-CUENTA/tracer-raster-plus/issues
homepage=https://github.com/TU-CUENTA/tracer-raster-plus
```

Sustituye TU-CUENTA por el nombre real de usuario u organización. Opcionalmente indica el correo de contacto público de EPM en `email`; no se ha inventado ni incluido un correo personal. No uses las direcciones de los proyectos originales para el soporte de Tracer Raster Plus.

## 3. Subir los archivos

Descomprime el paquete de código fuente. Sube **el contenido de la carpeta tracer-raster-plus**, no el ZIP, de modo que README.md y LICENSE estén en la raíz y `tracer_raster_plus/` sea la subcarpeta instalable.

Con GitHub Desktop se puede agregar la carpeta local y publicar el repositorio. Alternativamente, desde la raíz de la carpeta, con Git configurado y autenticación de la cuenta autorizada:

```bash
git init -b main
git add .
git commit -m "Initial release of Tracer Raster Plus 1.1.0"
git remote add origin https://github.com/TU-CUENTA/tracer-raster-plus.git
git push -u origin main
```

La URL es un ejemplo: sustitúyela por la real. Si ya existe un repositorio no vacío, integra sus cambios; no fuerces el push. La carpeta .github contiene plantillas de incidencias y pull requests.

## 4. Crear versión instalable

Una vez completados los metadatos y hechas las comprobaciones previas, desde la raíz:

```bash
python scripts/build_plugin.py --release
```

Se generan en `dist/` el ZIP instalable de QGIS y su archivo SHA-256. El ZIP de GitHub «Source code (zip)» no sirve para instalar directamente.

En Releases → Draft a new release:

- Etiqueta: `v1.1.0`
- Título: `Tracer Raster Plus 1.1.0 — EPM`
- Descripción: copia el resumen de 1.1.0 en CHANGELOG.md y el estado de validación.
- Adjunta el ZIP generado y SHA-256. No hace falta adjuntar otra copia de la licencia o del manual: están en el código y en el ZIP.
- Mantén la release como **pre-release** mientras no se confirme QGIS 4.2.3.

Verifica que los archivos y el tag correspondan al código comprometido. Guarda un borrador hasta completar todas las comprobaciones. Publica el repositorio y la release solo cuando tengas autorización.

## 5. Visibilidad en QGIS

GitHub es suficiente para distribuir el ZIP manualmente. El repositorio oficial de plugins QGIS es una publicación adicional con su propia revisión y requisitos. Si deseas difundir allí, completa metadatos, contacto, licencia, documentación y pruebas según sus directrices; no se ha solicitado ni realizado ese registro.

Referencias: [GitHub — gestionar releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository), [QGIS — publicación de complementos](https://docs.qgis.org/3.44/en/docs/pyqgis_developer_cookbook/plugins/releasing.html).
