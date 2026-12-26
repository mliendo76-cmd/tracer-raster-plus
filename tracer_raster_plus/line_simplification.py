# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""Optional line smoothing, adapted from Raster Tracer 0.3.3 (MIT)."""

def smooth(path, size=2):
    """Symmetric moving average in pixel coordinates; preserve both endpoints."""
    if len(path) < 3:
        return list(path)
    output = [path[0]]
    for i in range(1, len(path)-1):
        radius = min(size, i, len(path)-1-i)
        values = path[i-radius:i+radius+1]
        output.append((sum(x for x, _ in values)/len(values),
                       sum(y for _, y in values)/len(values)))
    output.append(path[-1])
    return output
