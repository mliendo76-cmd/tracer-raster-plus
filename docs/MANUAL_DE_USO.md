<p align="center">
  <img src="../tracer_raster_plus/branding/Tracer_Raster_Plus_logo.png" alt="Tracer Raster Plus" width="460"/>
</p>

# Manual de usuario · Tracer Raster Plus 1.1.0

**EPM — Estudios y Proyectos Medioambientales 2012, SLU**  
Desarrollo e integración del complemento · Diciembre de 2026  
QGIS 4.2.3 Belém do Pará (validado) · GPL-2.0-or-later · Estable

[Inicio](../README.md) · [Licencia](LICENCIA_ES.md) · [Créditos](../NOTICE.md) · [Validación y capturas](VALIDACION.md)

## 1. Finalidad

Convierte información lineal visible en una cartografía ráster georreferenciada en geometrías vectoriales editables. Utiliza el trazado semiautomático para detalles difíciles, la extracción automática para superficies amplias y la reconstrucción de redes para reparar interrupciones plausibles. La polygonización genera caras cerradas cuando existe una red de límites válida.

No identifica por sí mismo el tipo semántico de cada elemento. Un camino, un rótulo y una curva de nivel del mismo color pueden confundirse. No sustituye una revisión cartográfica ni determina límites legales.

## 2. Requisitos e instalación

- QGIS con complementos Python habilitados; destino principal QGIS 4.2.3 / Qt6 / Python 3.12 en Windows 11.
- Pruebas de esta versión: QGIS 3.40.6 / Qt5 en Linux y QGIS 4.2.3 / Qt 6.11.0 / Python 3.12.15 / GDAL 3.13.3 en Windows 11. Se verificaron los motores y geometrías mediante diagnóstico y los cuatro modos principales a través de la interfaz. No constituye certificación de todas las plataformas o cartografías.
- Bibliotecas PyQGIS, NumPy y GDAL incluidas normalmente en QGIS. No instales dependencias adicionales mediante pip desde la consola de QGIS.
- GeoTIFF local con transformación afín, CRS válido, profundidad Byte (8 bits), RGB, grises o paleta RGB.

**Instalación:** guarda el proyecto y las capas temporales; desactiva la versión anterior; abre Complementos → Administrar e instalar complementos → Instalar a partir de ZIP. Selecciona el ZIP instalable de Tracer Raster Plus (no el ZIP automático «Source code» de GitHub). Activa el complemento. Si se mantiene código anterior en memoria, reinicia QGIS. Abre el panel con el icono del rayo azul y verde con un signo + blanco.

**Desinstalación:** conserva las capas exportadas, finaliza las ediciones y desactiva/desinstala desde el administrador. No hace falta desinstalar Raster Tracer ni AutoTracer originales.

## 3. Preparación de la cartografía

1. Carga el ráster georreferenciado en el proyecto. Verifica que coincide con las referencias espaciales.
2. En **Ráster de origen**, selecciona el archivo. El panel tiene las pestañas **Detalle**, **Automático**, **Red y polígonos** y **Vista previa**.
3. Para mapas obtenidos de servicios web, exporta una copia ráster georreferenciada de 8 bits con los colores que deseas procesar, siempre que tengas autorización para hacerlo. Los valores que el programa usa son los píxeles originales del archivo, no la simbología que se aplica encima.
4. Si necesitas áreas en m², usa un CRS proyectado apropiado para la zona. Un CRS geográfico produce grados² y no m². Revisa las posibles deformaciones del sistema de referencia.
5. En cartografía compleja, empieza por una pequeña zona e identifica la clase que quieres extraer. Evita mezclar por defecto carreteras, ríos, texto y relieve.

## 4. Modo Detalle (trazado semiautomático)

### 4.1. Crear o seleccionar una capa lineal

Crea una capa de líneas 2D (LineString o MultiLineString, sin Z/M) en GeoPackage, o selecciona una capa existente. Activa su edición con el lápiz de QGIS. Mantén seleccionado el ráster de origen en el panel.

### 4.2. Configurar y trazar

| Control | Función y valor inicial |
|---|---|
| Color fijo | Desactivado de inicio. Si se activa, selecciona el color de la línea. |
| Cuentagotas | Toma el RGB original del píxel marcado. Activa Color fijo al muestrear. |
| Ajustar al color | Busca el píxel más próximo al color objetivo; radio inicial 3 px del ráster. Depende de Color fijo. |
| Ajustar a vértices | Ajusta a vértices de la capa de destino; radio inicial 8 px de pantalla. |
| Suavizar líneas | Suavizado local, activado por defecto; conserva extremos del tramo. |
| Tramo recto (A) | Permite dibujar una unión recta sin buscar píxeles en ese tramo. |

1. Pulsa **Activar trazado**.
2. Clic izquierdo en el punto inicial. Clic izquierdo sobre un punto posterior de la misma línea; A* busca un recorrido penalizando los colores distintos.
3. Añade puntos intermedios en intersecciones, curvas largas, lugares ruidosos y líneas de color variable.
4. Clic derecho para finalizar la línea. Comprueba el resultado sobre el ráster. Empieza otra línea cuando proceda.
5. Guarda o descarta las ediciones con las herramientas de QGIS. El complemento no las confirma automáticamente.

### 4.3. Atajos

| Acción | Entrada |
|---|---|
| Añadir inicio o tramo | Clic izquierdo |
| Finalizar línea | Clic derecho |
| Alternar recto / trazado | A |
| Deshacer último tramo activo | B o Retroceso |
| Alternar ajuste al color fijo | S |
| Cancelar el cálculo/trazado activo | Esc |

Los atajos funcionan mientras la herramienta está activa. Deshacer una línea ya finalizada se realiza desde QGIS.

## 5. Modo Automático

### 5.1. Área de trabajo y detección

Selecciona **Ráster completo** o **Vista actual** (envolvente del área visible en coordenadas del ráster). Vista actual es útil para probar sectores y evitar límites de tamaño.

| Método | Cuándo usarlo |
|---|---|
| Otsu (automático) | Líneas oscuras de una imagen relativamente homogénea, con contraste claro. |
| Adaptativo | Cambios locales de iluminación o contraste. |
| Umbral manual | Intensidad 0–255; los píxeles que cumplen el umbral forman la máscara. Valor inicial 128. |
| Color similar (RGB) | Cartografía multicolor cuando se quiere seleccionar un tono específico, no todos los trazos oscuros. |

Activa **Líneas claras sobre fondo oscuro** únicamente para los métodos de intensidad si corresponde. En RGB, el umbral de tolerancia es una distancia RMS de los canales de color (0–255; inicial 35), no un porcentaje.

### 5.2. Selección de carreteras, ríos o curvas por color

1. Selecciona **Color similar (RGB)** y pulsa Cuentagotas.
2. Marca en el mapa un píxel representativo de la clase buscada (por ejemplo, carretera amarilla), evitando bordes y etiquetas.
3. Para una segunda tonalidad de la clase, pulsa Añadir color actual, luego selecciona el nuevo color. Repite según necesidad. La paleta admite hasta 16 colores incluido el color objetivo actual.
4. Selecciona Quitar para retirar los colores adicionales no deseados.
5. Empieza por tolerancia 20–35 y ajusta según los resultados. Una tolerancia baja puede cortar las líneas; una alta puede capturar el fondo o otras clases. No hay un valor universal.
6. Si necesitas conservar clases temáticas distintas, conviene ejecutar una vectorización por clase. Una paleta multicolor crea una máscara combinada, no atribuye automáticamente una categoría temática a cada línea.

### 5.3. Limpieza y salida

| Control | Recomendación inicial |
|---|---|
| Filtro | Ninguno (líneas finas). Mediana para ruido puntual; gaussiano para suavizar. |
| Tamaño | 3 × 3 si se filtra; ventanas mayores pueden borrar detalles. |
| Cerrar huecos | Desactivado inicialmente. Prueba 3 × 3, 5 × 5 o 7 × 7 si hay pequeños cortes. Puede conectar líneas que no corresponden. |
| Simplificar líneas | Activado; tolerancia inicial 1,50 px. Disminuye para conservar curvas de detalle. |
| Longitud mínima | 10 px por defecto. Disminuye si faltan tramos pequeños; aumenta para eliminar fragmentos de ruido. |

Pulsa **Previsualizar**. En **Vista previa**, compara la máscara del umbral, filtro y esqueleto (negro = línea; blanco = fondo). Esta operación no crea una capa vectorial. Vuelve a Automático, ajusta y pulsa **Vectorizar**.

La salida es una capa LineString temporal en el CRS del ráster. La esqueletización reduce líneas gruesas a ejes y el grafo extrae cadenas de píxeles, nodos y ciclos. Las etiquetas, bordes y sombras todavía pueden generar líneas falsas. Si hay muchas, cambia el método o limita el área de trabajo. **Editar el resultado en Detalle** activa la edición de la salida para corregir y añadir tramos.

## 6. Reconstrucción automática de redes

Pensada para reparar discontinuidades tras extraer carreteras, senderos, ríos u otras líneas, evitando en lo posible conectar elementos ajenos. El algoritmo compara extremos libres, tangentes, distancia y color; busca caminos A* en corredores limitados y acepta parejas compatibles con apoyo ráster.

### 6.1. Seleccionar la entrada

- Abre **Red y polígonos**. Selecciona la capa lineal de entrada o **Usar capa activa**.
- Selecciona el mismo ráster de origen para aportar evidencia de los píxeles.
- Opcional: activa **Solo entidades seleccionadas** para trabajar en un sector. La capa de entrada no se altera. El resultado representa lo procesado, no una copia de todas las entidades no seleccionadas.

### 6.2. Parámetros

| Control | Inicial / rango | Interpretación |
|---|---|---|
| Distancia máxima | 15 px / 1–150 | Separación máxima de extremos en píxeles de ráster. Empieza por 8–15 px. |
| Desviación máxima | 35° / 5–85° | Compatibilidad entre direcciones; aumenta solo con revisión. |
| Referencia de color | Inferir en los extremos | Muestrea colores próximos a los extremos, útil con líneas sin paleta. |
| Paleta de la capa / Automático | Alternativa | Reutiliza la paleta almacenada en la capa o la configurada en Automático. |
| Tolerancia RGB | 35 / 1–255 | Admite variación de color. |
| Evidencia ráster mínima | 55 % / 0–100 % | Proporción mínima de píxeles afines en la conexión. 0 % puede unir sin apoyo; evita usarlo indiscriminadamente. |
| Evitar cruzar otras líneas | Activado | Rechaza conexiones que cruzan o se solapan con segmentos detectados. |
| Mostrar las uniones en otra capa | Activado | Permite inspeccionar las conexiones por separado. |
| Eliminar líneas duplicadas | Activado | Quita duplicados exactos/invertidos, incluida redundancia colineal. No elimina solapes parciales. |
| Fusionar cadenas sin bifurcación | Activado | Une cadenas con nodos de grado 2, no atraviesa ramificaciones. |
| Fragmentos aislados | 0 px | Conserva todos por defecto; valores mayores eliminan componentes cuya longitud total es menor que el umbral. |

**Unidades:** distancia, tolerancia geométrica y longitud son píxeles del archivo, no metros ni píxeles de pantalla. En un ráster cuadrado de 2 m por píxel, 12 px corresponden a unos 24 m de separación máxima; comprueba el tamaño real de píxel.

### 6.3. Ejecutar y verificar

1. Pulsa **Proponer uniones**. Se genera una capa temporal de propuestas naranja con el campo evidencia (%).
2. Superpón la capa de propuestas al ráster. Revisa cruces, bifurcaciones, carreteras paralelas, líneas de distinto color, textos y huecos amplios. Si observas conexiones erróneas, reduce ajustes o trabaja por sectores.
3. Pulsa **Reconstruir red** cuando estés conforme. Se crea una nueva capa de líneas en el CRS del ráster. La entrada queda intacta. Las propuestas se calculan antes de eliminar componentes aislados; una propuesta puede desaparecer de la red final.
4. Usa **Editar red en Detalle** para completar los tramos que no pudieron reconstruirse.
5. En la tabla de atributos y con las herramientas de topología de QGIS, inspecciona duplicados, nodos libres, cruces y entidades demasiado cortas.

**Límites:** evita parámetros excesivos. El motor no conoce los niveles verticales de puentes, túneles o pasos a distinto nivel ni garantiza cerrar todos los cortes. La salida no conserva los atributos temáticos originales tras la fusión. Mantén la capa de origen y transfiere los atributos tras revisar la correspondencia.

## 7. Generación de polígonos

1. Selecciona una red lineal delimitando recintos cerrados. Es preferible revisar y reconstruir primero; la polygonización también admite una capa lineal cerrada directamente, sin necesidad de ráster.
2. En **Red y polígonos**, configura **Área mínima (u. CRS²)**. 0 conserva todas las caras con área positiva. Si el CRS está en metros, 100 significa 100 m².
3. Pulsa **Generar polígonos de la entrada**. PyQGIS/GEOS nodifica y disuelve las líneas, polygoniza caras cerradas y descarta geometrías vacías o inválidas.
4. Aparece una capa temporal MultiPolygon en el CRS de las líneas de entrada, con identificador de recinto y área planimétrica.
5. Revisa los límites, huecos, islas, solapamientos, caras pequeñas y partes sin cerrar; verifica la superficie en un CRS adecuado.

El proceso genera caras de líneas cerradas, no polígonos de manchas rellenas del ráster. Las líneas abiertas no generan recintos por sí solas. Los anillos interiores se tratan como caras de la red y no se clasifican por significado (hueco, isla, parcela). Los cruces se nodifican en 2D: separa las vías a distinto nivel si procede. La herramienta no certifica superficies oficiales.

## 8. Ejercicios reproducibles

Los archivos de la carpeta [ejemplo](../tracer_raster_plus/ejemplo/) contienen datos sintéticos, no cartografía oficial. Extrae los ficheros del ZIP instalable si no tienes el repositorio completo.

### A. Trazado de curvas

Carga `demo_curva.tif` (EPSG:25830) y crea una capa de líneas 2D. En Detalle activa Color fijo negro, ajuste al color 3 px y suavizado. Marca inicio, algunos puntos de control y fin de una curva. Comprueba su ajuste; guarda el resultado.

### B. Selección multicolor

Carga `demo_red_multicolor.tif` (EPSG:25830). Prueba Otsu para contraste general y RGB azul (aprox. 35,105,205) o marrón (aprox. 137,86,46) para aislar trazos. Empieza con tolerancia 25, sin filtro ni cierre, y longitud mínima 5 px. Previsualiza cada resultado. Para una máscara combinada, añade ambos colores a la paleta y vectoriza.

### C. Reconstrucción y polygonización comprobables

Carga `demo_recintos.tif` y `demo_red_partida.gpkg` (EPSG:25830). La capa contiene tres entidades: recinto abierto, duplicado invertido y fragmento aislado.

En Automático elige Color similar (RGB), color objetivo **230,220,15**, sin necesidad de vectorizar. En Red y polígonos selecciona la capa red_partida y el ráster de origen demo_recintos.

| Parámetro | Valor de prueba |
|---|---|
| Distancia máxima | 12 px |
| Desviación máxima | 35° |
| Referencia de color | Paleta de la capa / Automático |
| Tolerancia RGB | 16 |
| Evidencia mínima | 55 % |
| Evitar cruzar otras líneas | Sí |
| Eliminar duplicados / Fusionar | Sí / Sí |
| Fragmentos aislados | 5 px |
| Área mínima | 0 |

Resultados esperados: **1 unión propuesta**, eliminación de **1 duplicado y 1 fragmento aislado**, **1 línea cerrada** y **1 recinto válido de 14.400 m²** (60 × 60 píxeles de 2 m). Comprueba los campos recinto y area_crs2 y que la entrada siga teniendo sus tres entidades. Estos resultados han sido verificados con datos equivalentes en las pruebas PyQGIS.

## 9. Campos de salida, almacenamiento y calidad

| Campo | Significado |
|---|---|
| origen | Método de creación, p. ej. Automático, Reconstrucción o Detalle. |
| long_px | Longitud de la trayectoria en píxeles al generar la entidad (antes de simplificar en Automático); no se recalcula al editar. |
| evidencia | Porcentaje de respaldo cromático de una propuesta de unión. |
| recinto | Identificador secuencial del polígono. |
| area_crs2 | Área planimétrica en unidades cuadradas del CRS original. No se recalcula automáticamente tras editar. |

Las capas automáticas, de propuestas, reconstruidas y de polígonos son **temporales**. Guarda las ediciones en QGIS; después clic derecho sobre la salida → Exportar → Guardar objetos como… → selecciona GeoPackage y CRS. Guarda también el proyecto. El complemento no sobrescribe archivos ni guarda las capas automáticamente.

Antes de incorporar resultados a un estudio ambiental, valida la resolución y georreferenciación del ráster, comprueba los tramos visualmente, identifica falsos positivos, revisa topología y geometrías válidas y calcula distancias o áreas en las unidades adecuadas. Documenta procedencia, versión, método y parámetros.

## 10. Solución de problemas y límites

| Problema | Solución |
|---|---|
| No se abre el ráster / servicio WMS o XYZ | Exporta un GeoTIFF georreferenciado local de 8 bits, con CRS válido y derecho de uso. |
| Se extrae el relieve o el fondo | En cartografía multicolor, usa RGB y cuentagotas; cambia polaridad o método de intensidad, revisa la máscara. |
| Faltan tramos de carretera | Ajusta tolerancia RGB, usa menos filtrado o longitud mínima menor, previsualiza; reconstruye tras vectorizar. |
| Aparecen textos y trazos falsos | Selecciona color más específico, baja la tolerancia, trabaja por sectores y verifica manualmente. |
| Conexiones incorrectas | Reduce distancia, ángulo o tolerancia; aumenta evidencia; activa evitar cruces y revisa propuestas. |
| No aparecen polígonos | Comprueba cierres reales, cruces en 2D, capa de entrada y área mínima. |
| Área inverosímil | Comprueba CRS y unidades; reproyecta a un sistema apropiado antes de polygonizar. |
| Modo Detalle sin edición | Selecciona una capa lineal 2D y activa edición. |
| Exceso de tamaño | Usa Vista actual o entidades seleccionadas por sectores. |
| Al cancelar sigue calculando | Los algoritmos nativos de geometría pueden tardar hasta finalizar una fase; espera a que se detenga. |

Límites por operación: Automático, 8.000.000 píxeles por ventana, 350.000 píxeles de esqueleto y 50.000 líneas; la detección se detiene si selecciona más del 70 % de píxeles válidos. Detalle, 3.000.000 píxeles por ventana y 900.000 pasos de búsqueda A*. Red, 50.000 partes lineales, 400.000 vértices y 18.000 parejas iniciales. No fusiona por sí solo las fronteras entre sectores. Salidas 2D.

## 11. Autoría, licencia y soporte

Desarrollador de la integración y las extensiones: **EPM — Estudios y Proyectos Medioambientales 2012, SLU**. Basado en Raster Tracer 0.3.3, de Mikhail Kondratyev (MIT), y AutoTracer 1.5.0, de Pradip y Suchita Mitra (archivo LICENSE GPL v2 o posterior; mención MIT en su README). Ambas referencias originales se conservan. Código combinado bajo GPL-2.0-or-later.

Consulta los avisos y la licencia en el repositorio. Reporta errores mediante Issues de Tracer Raster Plus una vez exista el repositorio; incluye versión, sistema y pasos reproducibles, sin datos confidenciales. No dirijas incidencias del complemento integrado a los autores originales.

**Sin garantía.** Revisa los resultados antes de aplicarlos a cartografía de carácter técnico o administrativo.
