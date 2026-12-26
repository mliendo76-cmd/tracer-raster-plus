# SPDX-License-Identifier: GPL-2.0-or-later
# Derived from Raster Tracer 0.3.3, copyright (c) 2019 mkondratyev85 (Mikhail Kondratyev).
# Original MIT notice: LICENSE_RASTER_TRACER_MIT.
# Integration / modification: EPM (Estudios y Proyectos Medioambientales 2012, SLU), 2026-12-26. See COPYRIGHT.md and LICENSE.
"""A* raster path search, derived from Raster Tracer 0.3.3 (MIT).
Original author: Mikhail Kondratyev. Adapted for Qt6/QGIS 4.
"""
import heapq
import math
import numpy as np


def find_path(cost, start, goal, canceled=lambda: False, max_steps=900_000):
    """Return row/column coordinates. Nonfinite costs are impassable."""
    rows, cols = cost.shape
    for i, j in (start, goal):
        if not (0 <= i < rows and 0 <= j < cols) or not np.isfinite(cost[i, j]):
            raise ValueError("El punto está fuera del ráster o sobre un píxel sin datos.")
    if start == goal:
        return [start]
    def heuristic(i, j):
        return math.hypot(i-goal[0], j-goal[1])
    neighbors = [(di, dj, math.hypot(di, dj)) for di in (-1, 0, 1)
                 for dj in (-1, 0, 1) if di or dj]
    distance = np.full(cost.shape, np.inf, dtype=np.float64)
    parents = np.full(cost.shape, -1, dtype=np.int32)
    distance[start] = 0
    queue = [(heuristic(*start), 0.0, *start)]
    steps = 0
    while queue:
        _, current_cost, i, j = heapq.heappop(queue)
        if current_cost > distance[i, j]:
            continue
        if steps % 256 == 0 and canceled():
            raise InterruptedError()
        if (i, j) == goal:
            path = [(i, j)]
            while (i, j) != start:
                i, j = divmod(int(parents[i, j]), cols)
                path.append((i, j))
            return path[::-1]
        steps += 1
        if steps > max_steps:
            raise ValueError("Tramo demasiado complejo. Marca puntos intermedios más próximos.")
        for di, dj, length in neighbors:
            ni, nj = i+di, j+dj
            if not (0 <= ni < rows and 0 <= nj < cols):
                continue
            c = float(cost[ni, nj])
            if not math.isfinite(c):
                continue
            candidate = current_cost + length * c
            if candidate < distance[ni, nj]:
                distance[ni, nj] = candidate
                parents[ni, nj] = i*cols+j
                heapq.heappush(queue, (candidate + heuristic(ni, nj), candidate, ni, nj))
    raise ValueError("No se encontró un camino entre los puntos seleccionados.")
