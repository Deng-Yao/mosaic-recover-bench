"""Detection of pixelated (pixelation-mosaic) text rectangles in a screenshot.

A pixelation mosaic has signatures that ordinary screenshot content lacks:
every B x B block is perfectly flat (std ~ 0) and the blocks sit on one global
B-pixel grid.  Ink blocks are blocks that differ noticeably from the chat
bubble background (brighter for light text on dark bubbles, darker for dark
text on light bubbles).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class MosaicRegion:
    """One pixelated rectangle on the global block grid."""

    row: int          # index on the block grid
    col: int
    rows: int
    cols: int
    x0: int           # pixel of the first block column
    y0: int
    block: int
    values: np.ndarray   # (rows, cols) float, mean of the analysed channel

    @property
    def width(self) -> int:
        return self.cols * self.block

    @property
    def height(self) -> int:
        return self.rows * self.block

    @property
    def n_blocks(self) -> int:
        return self.rows * self.cols


def _block_std(blk: np.ndarray) -> float:
    return float(blk.std())


def detect_mosaic_regions(rgb: np.ndarray, block: int = 9,
                          flat_std: float = 0.6,
                          channel: int = 0,
                          bg_value: float = 238.0,
                          ink_sign: int = -1,
                          ink_thresh: float = 2.5,
                          min_level: float = 40.0,
                          min_cells: int = 2,
                          max_std: float = 0.0) -> tuple[list[MosaicRegion], dict]:
    """Locate mosaic rectangles.

    Parameters
    ----------
    rgb : (H, W, 3) array.
    block : mosaic block size in pixels.
    channel : which channel to analyse (0=R, 1=G, 2=B).  For a green weChat
        bubble use 1; for neutral grey bubbles any channel works.
    bg_value : bubble background value in that channel.
    ink_sign : -1 when text is darker than the background, +1 when text is
        brighter (dark mode).
    ink_thresh : minimum deviation from bg_value for a block to count as ink.

    Returns (regions, info).  Pass max_std=0 for the strictest flatness test.
    """
    g = rgb[..., channel].astype(np.float32)
    h, w = g.shape
    best = None
    for oy in range(block):
        ys = list(range(oy, h - block + 1, block))
        for ox in range(block):
            xs = list(range(ox, w - block + 1, block))
            if not xs or not ys:
                continue
            hits = 0
            for y in ys:
                for x in xs:
                    blk = g[y:y + block, x:x + block]
                    if blk.std() <= flat_std:
                        m = float(blk.mean())
                        if (m - bg_value) * ink_sign >= ink_thresh and m >= min_level:
                            hits += 1
            if best is None or hits > best[0]:
                best = (hits, ox, oy, xs, ys)
    if best is None:
        return [], dict(ox=0, oy=0, rows=0, cols=0, ink_cells=0)
    hits, ox, oy, xs, ys = best
    R, C = len(ys), len(xs)
    stds = np.zeros((R, C), dtype=np.float32)
    means = np.zeros((R, C), dtype=np.float32)
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            blk = g[y:y + block, x:x + block]
            stds[i, j] = blk.std()
            means[i, j] = blk.mean()
    flat = stds <= flat_std
    ink = flat & ((means - bg_value) * ink_sign >= ink_thresh) & (means >= min_level)
    if max_std > 0:
        ink &= stds <= max_std

    visited = np.zeros_like(flat)
    regions: list[MosaicRegion] = []
    for i in range(R):
        for j in range(C):
            if not ink[i, j] or visited[i, j]:
                continue
            stack = [(i, j)]
            comp = []
            visited[i, j] = True
            while stack:
                ci, cj = stack.pop()
                comp.append((ci, cj))
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ni, nj = ci + di, cj + dj
                    if 0 <= ni < R and 0 <= nj < C and ink[ni, nj] and not visited[ni, nj]:
                        visited[ni, nj] = True
                        stack.append((ni, nj))
            if len(comp) < min_cells:
                continue
            ri = [c[0] for c in comp]
            cj = [c[1] for c in comp]
            r0, r1, c0, c1 = min(ri), max(ri), min(cj), max(cj)
            regions.append(MosaicRegion(row=r0, col=c0, rows=r1 - r0 + 1, cols=c1 - c0 + 1,
                                        x0=xs[c0], y0=ys[r0], block=block,
                                        values=means[r0:r1 + 1, c0:c1 + 1].copy()))
    regions.sort(key=lambda r: (r.y0, r.x0))
    info = dict(ox=ox, oy=oy, rows=R, cols=C, ink_cells=int(hits))
    return regions, info
