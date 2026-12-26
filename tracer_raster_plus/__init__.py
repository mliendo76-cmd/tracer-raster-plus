# SPDX-License-Identifier: GPL-2.0-or-later
# Tracer Raster Plus integration and extensions.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Tracer Raster Plus — GPL-2.0-or-later. See COPYRIGHT.md."""

def classFactory(iface):
    from .raster_tracer import RasterTracer
    return RasterTracer(iface)
