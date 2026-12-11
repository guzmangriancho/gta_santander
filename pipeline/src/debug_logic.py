"""Per-chunk GTAD debug overlay binary mesh generator for lanes, junction nodes, and shop doors."""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .island_mask import IslandMask


def _simplify_polyline_xz(
    pts: Sequence[Sequence[float]],
    tol_m: float = 0.40,
    y_tol_m: float = 0.15,
) -> list[list[float]]:
    """Simplify a 3D polyline while preserving horizontal bends and vertical grade changes."""
    n = len(pts)
    if n <= 2:
        return [list(p) for p in pts]

    keep = [False] * n
    keep[0] = True
    keep[n - 1] = True
    stack = [(0, n - 1)]

    while stack:
        i0, i1 = stack.pop()
        if i1 - i0 <= 1:
            continue
        ax, ay, az = pts[i0][0], pts[i0][1], pts[i0][2]
        bx, by, bz = pts[i1][0], pts[i1][1], pts[i1][2]
        vx, vz = bx - ax, bz - az
        v2 = vx * vx + vz * vz

        best_idx = -1
        best_score = 0.0
        for i in range(i0 + 1, i1):
            px, py, pz = pts[i][0], pts[i][1], pts[i][2]
            if v2 > 1e-8:
                t = max(0.0, min(1.0, ((px - ax) * vx + (pz - az) * vz) / v2))
                qx, qz = ax + t * vx, az + t * vz
                dxz = math.hypot(px - qx, pz - qz)
                qy = ay + t * (by - ay)
            else:
                dxz = math.hypot(px - ax, pz - az)
                qy = ay
            dy = abs(py - qy)
            score = max(dxz / tol_m, dy / y_tol_m)
            if score > 1.0 and score > best_score:
                best_score = score
                best_idx = i

        if best_idx != -1:
            keep[best_idx] = True
            stack.append((i0, best_idx))
            stack.append((best_idx, i1))

    return [list(pts[i]) for i in range(n) if keep[i]]


def _emit_debug_ribbon_and_arrows(
    pts_local: Sequence[Sequence[float]],
    half_w: float,
    y_bias: float,
    rgba: tuple[float, float, float, float],
    arrow_spacing_m: float,
    pos_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    n = len(pts_local)
    if n < 2:
        return
    c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]

    rb = len(pos_buf)
    for i in range(n):
        cx, cy, cz = pts_local[i][0], pts_local[i][1] + y_bias, pts_local[i][2]
        dx = dz = 0.0
        if i > 0:
            vx, vz = cx - pts_local[i - 1][0], cz - pts_local[i - 1][2]
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        if i < n - 1:
            vx, vz = pts_local[i + 1][0] - cx, pts_local[i + 1][2] - cz
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        dl = math.hypot(dx, dz)
        tx, tz = (dx / dl, dz / dl) if dl > 1e-4 else (1.0, 0.0)
        lx, lz = tz * half_w, -tx * half_w
        pos_buf.extend([[cx + lx, cy, cz + lz], [cx - lx, cy, cz - lz]])
        col_buf.extend([c_list, c_list])

    for i in range(n - 1):
        a0 = rb + 2 * i
        idx_buf.extend([a0, a0 + 2, a0 + 3, a0, a0 + 3, a0 + 1])

    # Periodic directional chevrons pointing forward along lane travel vector
    acc = 0.0
    next_arrow = min(4.0, 0.5 * arrow_spacing_m)
    for i in range(n - 1):
        ax, ay, az = pts_local[i]
        bx, by, bz = pts_local[i + 1]
        dx, dz = bx - ax, bz - az
        sl = math.hypot(dx, dz)
        if sl < 0.8:
            continue
        tx, tz = dx / sl, dz / sl
        lx, lz = tz, -tx
        while acc + sl >= next_arrow:
            t = max(0.0, min(1.0, (next_arrow - acc) / sl))
            mx = ax + t * dx
            my = ay + t * (by - ay) + y_bias + 0.05
            mz = az + t * dz
            tip = [mx + tx * 1.15, my, mz + tz * 1.15]
            rw = [mx - tx * 0.55 - lx * 0.65, my, mz - tz * 0.55 - lz * 0.65]
            lw = [mx - tx * 0.55 + lx * 0.65, my, mz - tz * 0.55 + lz * 0.65]
            cb = len(pos_buf)
            pos_buf.extend([tip, rw, lw])
            col_buf.extend([c_list, c_list, c_list])
            idx_buf.extend([cb, cb + 1, cb + 2])
            next_arrow += arrow_spacing_m
        acc += sl


def _emit_oct_disc(
    cx: float,
    cy: float,
    cz: float,
    radius: float,
    rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]
    sides = 8
    db = len(pos_buf)
    pos_buf.append([cx, cy, cz])
    col_buf.append(c_list)
    for k in range(sides):
        ang = (2.0 * math.pi * k) / sides
        pos_buf.append([cx + math.cos(ang) * radius, cy, cz + math.sin(ang) * radius])
        col_buf.append(c_list)
    for k in range(sides):
        idx_buf.extend([db, db + 1 + k, db + 1 + ((k + 1) % sides)])


def _emit_pillar(
    cx: float,
    y_bot: float,
    y_top: float,
    cz: float,
    half_s: float,
    rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]
    # CW ring viewed from +Y
    ring = [
        (cx - half_s, cz - half_s),
        (cx + half_s, cz - half_s),
        (cx + half_s, cz + half_s),
        (cx - half_s, cz + half_s),
    ]
    for i in range(4):
        ax, az = ring[i]
        bx, bz = ring[(i + 1) % 4]
        fb = len(pos_buf)
        pos_buf.extend(
            [
                [ax, y_top, az],
                [ax, y_bot, az],
                [bx, y_top, bz],
                [bx, y_bot, bz],
            ]
        )
        col_buf.extend([c_list] * 4)
        idx_buf.extend([fb + 1, fb + 2, fb, fb + 1, fb + 3, fb + 2])

    tb = len(pos_buf)
    pos_buf.extend([[rx, y_top, rz] for rx, rz in ring])
    col_buf.extend([c_list] * 4)
    idx_buf.extend([tb, tb + 1, tb + 2, tb, tb + 2, tb + 3])


def _write_debug_bin(
    path: Path,
    pos: list[list[float]],
    col: list[list[float]],
    idx: list[int],
) -> None:
    """Write GTAD v3 unshaded indexed binary mesh (header <4sIIII -> v3, group=1, vc, ic; pos+col+idx only)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        if not pos or not idx:
            f.write(struct.pack("<4sIIII", b"GTAD", 3, 1, 0, 0))
            return
        f.write(struct.pack("<4sIIII", b"GTAD", 3, 1, len(pos), len(idx)))
        f.write(np.asarray(pos, dtype=np.float32).tobytes())
        f.write(np.asarray(col, dtype=np.float32).tobytes())
        f.write(np.asarray(idx, dtype=np.int32).tobytes())


def export_debug_logic_meshes(
    island_mask: IslandMask,
    debug_road_by_chunk: dict[tuple[int, int], dict[str, Any]],
    shop_access_by_chunk: dict[tuple[int, int], list[dict[str, Any]]],
    out_dir: Path,
) -> dict[str, int]:
    """Bake per-chunk GTAD v3 unshaded indexed debug geometry: lane arrows, junction nodes, connectors, and shop doors."""
    fwd_col = (0.12, 0.94, 0.98, 1.0)
    bwd_col = (0.28, 0.62, 1.00, 1.0)
    conn_col = (0.85, 0.96, 0.22, 1.0)
    junc_col = (0.96, 0.22, 0.85, 1.0)
    door_col = (0.22, 0.98, 0.42, 1.0)

    chunks_written = 0
    total_verts = 0

    for cx, cy in island_mask.active_chunks:
        r_dbg = debug_road_by_chunk.get((cx, cy), {})
        doors = shop_access_by_chunk.get((cx, cy), [])

        pos: list[list[float]] = []
        col: list[list[float]] = []
        idx: list[int] = []

        for ln in r_dbg.get("lanes", []):
            lc = fwd_col if ln["direction"] == "forward" else bwd_col
            l_pts = _simplify_polyline_xz(ln["points_local"], tol_m=0.85, y_tol_m=0.25)
            _emit_debug_ribbon_and_arrows(l_pts, 0.14, 0.35, lc, 26.0, pos, col, idx)

        for cn in r_dbg.get("connectors", []):
            if int(cn.get("junction_degree", 3)) < 3:
                continue
            c_pts = cn["points_local"]
            if len(c_pts) > 3:
                c_pts = [c_pts[0], c_pts[len(c_pts) // 2], c_pts[-1]]
            _emit_debug_ribbon_and_arrows(c_pts, 0.11, 0.38, conn_col, 10.0, pos, col, idx)

        for jn in r_dbg.get("junction_nodes", []):
            jp = jn["pos_local"]
            _emit_oct_disc(jp[0], jp[1] + 0.44, jp[2], 1.5, junc_col, pos, col, idx)

        for acc in doors:
            dp = acc["door_pos_local"]
            sp = acc["sidewalk_pos_local"]
            _emit_pillar(dp[0], dp[1], dp[1] + 3.2, dp[2], 0.24, door_col, pos, col, idx)
            if math.hypot(sp[0] - dp[0], sp[2] - dp[2]) >= 0.4:
                _emit_debug_ribbon_and_arrows([dp, sp], 0.16, 0.48, door_col, 6.0, pos, col, idx)

        if idx:
            chunks_written += 1
            total_verts += len(pos)
            chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"
            _write_debug_bin(chunk_dir / "debug_logic_mesh.bin", pos, col, idx)

    return {"chunks_with_debug_logic": chunks_written, "total_debug_verts": total_verts}
