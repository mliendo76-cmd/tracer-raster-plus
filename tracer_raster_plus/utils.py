# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Raster access: GDAL windows and affine coordinate transforms.
Based on Raster Tracer 0.3.3 by Mikhail Kondratyev (MIT).
"""
from dataclasses import dataclass
import math
import numpy as np
from osgeo import gdal


@dataclass(frozen=True)
class RasterSource:
    uri: str
    width: int
    height: int
    transform: tuple
    inverse: tuple

    @classmethod
    def from_uri(cls, uri):
        ds = gdal.OpenEx(uri, gdal.OF_RASTER | gdal.OF_READONLY)
        if ds is None:
            raise ValueError("No se puede abrir el ráster con GDAL. Utiliza un GeoTIFF local.")
        gt = ds.GetGeoTransform(can_return_null=True)
        if gt is None:
            raise ValueError("El ráster no tiene transformación geográfica.")
        inverse = gdal.InvGeoTransform(gt)
        if inverse is None:
            raise ValueError("La georreferenciación del ráster no es invertible.")
        result = cls(uri, ds.RasterXSize, ds.RasterYSize, tuple(gt), tuple(inverse))
        ds = None
        return result

    def to_pixel(self, x, y):
        col, row = gdal.ApplyGeoTransform(self.inverse, x, y)
        i, j = math.floor(row), math.floor(col)
        if not (0 <= i < self.height and 0 <= j < self.width):
            raise ValueError("El punto está fuera del ráster.")
        return i, j

    def to_coords(self, i, j):
        return gdal.ApplyGeoTransform(self.transform, j+0.5, i+0.5)

    def read_window(self, x, y, w, h):
        ds = gdal.OpenEx(self.uri, gdal.OF_RASTER | gdal.OF_READONLY)
        if ds is None:
            raise ValueError("No se puede leer el archivo ráster.")
        if (ds.RasterXSize, ds.RasterYSize, tuple(ds.GetGeoTransform())) != (self.width, self.height, self.transform):
            raise ValueError("El archivo ráster ha cambiado. Selecciónalo de nuevo.")
        bands = [ds.GetRasterBand(n) for n in range(1, ds.RasterCount+1)]
        if not bands:
            raise ValueError("Ráster sin bandas.")
        by_type = {b.GetColorInterpretation(): b for b in bands}
        valid = np.ones((h, w), dtype=bool)

        def read(band):
            if band.DataType != gdal.GDT_Byte:
                raise ValueError("Se necesita un ráster RGB, gris o indexado de 8 bits. Exporta una copia GeoTIFF Byte.")
            a = band.ReadAsArray(x, y, w, h)
            if a is None:
                raise ValueError("Error al leer la ventana ráster.")
            if not (band.GetMaskFlags() & gdal.GMF_ALL_VALID):
                valid[:] &= band.GetMaskBand().ReadAsArray(x, y, w, h) != 0
            return a

        if all(n in by_type for n in (gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand)):
            rgb = np.stack([read(by_type[n]) for n in (gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand)], -1)
        elif bands[0].GetColorTable() is not None:
            index = read(bands[0])
            table = bands[0].GetColorTable()
            if table.GetPaletteInterpretation() != gdal.GPI_RGB:
                raise ValueError("Paleta no RGB: exporta el ráster como RGB.")
            lookup = np.zeros((256, 4), dtype=np.uint8)
            for n in range(min(256, table.GetCount())):
                lookup[n] = table.GetColorEntry(n)
            valid &= lookup[index, 3] != 0
            rgb = lookup[index, :3]
        elif gdal.GCI_GrayIndex in by_type or len(bands) <= 2:
            gray = read(by_type.get(gdal.GCI_GrayIndex, bands[0]))
            rgb = np.repeat(gray[:, :, None], 3, axis=2)
        elif len(bands) >= 3:
            rgb = np.stack([read(b) for b in bands[:3]], -1)
        else:
            raise ValueError("Formato de color no compatible.")
        if gdal.GCI_AlphaBand in by_type:
            valid &= read(by_type[gdal.GCI_AlphaBand]) != 0
        return rgb, valid


def nearest_color(rgb, valid, point, color, radius):
    i, j = point
    if radius <= 0:
        return point
    h, w = valid.shape
    i0, i1 = max(0, i-radius), min(h, i+radius+1)
    j0, j1 = max(0, j-radius), min(w, j+radius+1)
    a = rgb[i0:i1, j0:j1].astype(np.float32)
    dist = np.sum((a - np.asarray(color, dtype=np.float32))**2, axis=2)
    dist[~valid[i0:i1, j0:j1]] = np.inf
    if not np.any(np.isfinite(dist)):
        return point
    rows, cols = np.where(dist == np.min(dist))
    k = np.argmin((rows+i0-i)**2 + (cols+j0-j)**2)
    return int(rows[k]+i0), int(cols[k]+j0)


def trace_segment(source, start, goal, color=None, snap=0, snap_start=False, canceled=lambda: False):
    from .astar import find_path
    if canceled():
        raise InterruptedError()
    separation = max(abs(start[0]-goal[0]), abs(start[1]-goal[1]))
    margin = max(48, int(separation*0.65), snap+2)
    y0 = max(0, min(start[0], goal[0])-margin)
    y1 = min(source.height, max(start[0], goal[0])+margin+1)
    x0 = max(0, min(start[1], goal[1])-margin)
    x1 = min(source.width, max(start[1], goal[1])+margin+1)
    if (y1-y0)*(x1-x0) > 3_000_000:
        raise ValueError("La ventana de búsqueda es demasiado grande. Marca puntos intermedios.")
    rgb, valid = source.read_window(x0, y0, x1-x0, y1-y0)
    a = (start[0]-y0, start[1]-x0)
    b = (goal[0]-y0, goal[1]-x0)
    if color is None:
        if not valid[b]:
            raise ValueError("El punto final no tiene datos. Haz clic sobre la línea.")
        color = rgb[b].copy()
    else:
        if snap:
            if snap_start:
                a = nearest_color(rgb, valid, a, color, snap)
            b = nearest_color(rgb, valid, b, color, snap)
    difference = rgb.astype(np.float32)-np.asarray(color, dtype=np.float32)
    cost = 1.0 + 100.0 * np.sum(difference*difference, axis=2)/(3.0*255.0**2)
    cost[~valid] = np.inf
    if canceled():
        raise InterruptedError()
    path = find_path(cost, a, b, canceled)
    return [(i+y0, j+x0) for i, j in path]
