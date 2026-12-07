#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["trimesh","numpy","scipy","pillow","embreex"]
# ///
"""Flat-pack-manual line drawings of meshes, by ray casting (no Blender, no GPU).

An orthographic camera fires one ray per pixel (trimesh's embree backend) and records which part and which face it
hit, and where. The lines are FOUND from that, not guessed from shading:
  - an OUTLINE where the hit part changes, where a part meets the background, or where one surface is in front of
    another (the two hit points are off each other's planes);
  - a thinner FOLD where two faces of one part meet at more than `fold_deg` (32).
Faces are plain white with a little light from the upper left; parts fitted in earlier steps are a shade greyer and
the hardware darker still. Everything is drawn at `ssaa` x the size and scaled down, so the lines come out smooth.
The camera's projection is returned, so callouts, arrows and detail circles can be placed exactly (page.py).

  from lineart import draw
  d = draw([(part, "new"), (base, "fitted"), (screw, "hardware")], view=(1, -1.2, 0.9))
  d.image.save("step.png"); px = d.project(points_xyz)     # (N, 2) pixels in d.image
"""
from dataclasses import dataclass
from typing import Callable
import numpy as np, trimesh
from PIL import Image
from scipy.ndimage import distance_transform_edt

TONES = dict(new=1.0, fitted=0.85, hardware=0.55)                 # grey of a face lit straight on
LINE = np.array([0.08, 0.08, 0.09])


@dataclass
class Drawing:
    image: Image.Image                                            # RGBA, transparent round the parts
    mm_per_px: float                                              # the scale: equal numbers = equal scale
    project: Callable                                             # (N, 3) world mm -> (N, 2) pixels (x right, y down)
    view: np.ndarray                                              # unit vector from the scene toward the camera


def _basis(view, up):
    v = np.asarray(view, float); v /= np.linalg.norm(v)
    r = np.cross(-v, np.asarray(up, float)); r /= np.linalg.norm(r)
    return r, np.cross(r, -v), v                                  # right, up, toward the camera


def draw(parts, view=(1.0, -1.2, 0.9), up=(0, 0, 1), mm_per_px=None, width=1400, ssaa=2, fold_deg=32.0,
         outline=2.6, fold=1.2, light=(-0.6, 0.8, 0.6), shade=0.16, margin=14, window=None, background=None):
    """parts: [(mesh, tone)], tone a name in TONES or a grey 0..1. view: from the scene toward the camera (world).
    mm_per_px: the scale (pass the same number to draw several pictures at one scale); else `width` px across.
    outline, fold: line widths in final px. light: (right, up, toward the viewer) in the picture's own axes.
    window: (centre_xyz, radius_mm) draws only a disc round a point, for a detail circle (pass a smaller mm_per_px).
    background: None for transparent, or an RGB tuple 0..1."""
    meshes = [m for m, _ in parts]
    tone = np.array([TONES[t] if isinstance(t, str) else float(t) for _, t in parts])
    scene = trimesh.util.concatenate(meshes)
    part_of = np.repeat(np.arange(len(meshes)), [len(m.faces) for m in meshes])
    r, u, v = _basis(view, up)
    V = scene.vertices; X, Y, Z = V @ r, V @ u, V @ v
    if window is None: x0, x1, y0, y1 = X.min(), X.max(), Y.min(), Y.max()
    else:
        c = np.asarray(window[0], float); cx, cy, rad = c @ r, c @ u, float(window[1])
        x0, x1, y0, y1 = cx - rad, cx + rad, cy - rad, cy + rad
    if mm_per_px is None: mm_per_px = (x1 - x0)/max(width - 2*margin, 16)
    ox, oy = x0 - margin*mm_per_px, y1 + margin*mm_per_px        # the picture's top-left corner, in (right, up)
    W, H = int(np.ceil((x1 - x0)/mm_per_px)) + 2*margin, int(np.ceil((y1 - y0)/mm_per_px)) + 2*margin
    s = mm_per_px/ssaa; Ws, Hs = W*ssaa, H*ssaa

    # one ray per (supersampled) pixel, straight in along -v
    jj, ii = np.mgrid[0:Hs, 0:Ws]
    px, py = ox + (ii.ravel() + 0.5)*s, oy - (jj.ravel() + 0.5)*s
    O = px[:, None]*r + py[:, None]*u + (Z.max() + 10.0)*v
    hit = np.full(len(O), -1)
    P = np.zeros((len(O), 3))
    keep = np.ones(len(O), bool) if window is None else (px - cx)**2 + (py - cy)**2 <= rad**2
    idx = np.flatnonzero(keep)
    for k in range(0, len(idx), 1 << 20):
        sel = idx[k:k + (1 << 20)]
        loc, ray, tri = scene.ray.intersects_location(O[sel], np.tile(-v, (len(sel), 1)), multiple_hits=False)
        hit[sel[ray]], P[sel[ray]] = tri, loc
    hit, P = hit.reshape(Hs, Ws), P.reshape(Hs, Ws, 3)
    on = hit >= 0
    part = np.where(on, part_of[np.maximum(hit, 0)], -1)
    N = scene.face_normals[np.maximum(hit, 0)]
    N = np.where((N @ v)[..., None] < 0, -N, N)                   # seen from behind: face the camera

    # the lines, at the boundaries between each pixel and its right and lower neighbour
    out_m, fold_m = np.zeros((Hs, Ws), bool), np.zeros((Hs, Ws), bool)
    cos_f, tol = np.cos(np.radians(fold_deg)), 2.0*s
    for a, b in (((slice(None), slice(0, -1)), (slice(None), slice(1, None))),
                 ((slice(0, -1), slice(None)), (slice(1, None), slice(None)))):
        pa, pb = part[a], part[b]
        both = (pa >= 0) & (pb >= 0) & (pa == pb)
        dP = P[b] - P[a]
        apart = (np.abs((dP*N[a]).sum(-1)) > tol) & (np.abs((dP*N[b]).sum(-1)) > tol)   # one in front of the other
        o = (pa != pb) | (both & apart)
        f = both & ~apart & ((N[a]*N[b]).sum(-1) < cos_f)
        for m, e in ((out_m, o), (fold_m, f)):
            m[a] |= e; m[b] |= e

    def cover(mask, w):                                           # soft coverage of a line w final px wide
        if not mask.any(): return np.zeros(mask.shape)
        rr = max(w*ssaa/2 - 1.0, 0.0)
        return np.clip(rr + 0.5 - distance_transform_edt(~mask), 0.0, 1.0)
    line = np.maximum(cover(out_m, outline), cover(fold_m, fold))

    L = light[0]*r + light[1]*u + light[2]*v; L /= np.linalg.norm(L)
    lam = np.clip(N @ L, 0.0, 1.0)
    grey = np.where(on, tone[np.maximum(part, 0)]*(1.0 - shade*(1.0 - lam)), 1.0)
    rgb = grey[..., None]*np.ones(3)
    rgb = rgb*(1 - line[..., None]) + LINE*line[..., None]
    alpha = np.maximum(on.astype(float), line)
    if background is not None:
        rgb = rgb*alpha[..., None] + np.asarray(background, float)*(1 - alpha[..., None]); alpha = np.ones_like(alpha)
    # down to the final size: premultiplied box filter
    pre = np.concatenate([rgb*alpha[..., None], alpha[..., None]], -1).reshape(H, ssaa, W, ssaa, 4).mean((1, 3))
    a_ = pre[..., 3:]; col = np.where(a_ > 0, pre[..., :3]/np.maximum(a_, 1e-9), 1.0)
    img = Image.fromarray((np.concatenate([col, a_], -1)*255 + 0.5).clip(0, 255).astype(np.uint8), "RGBA")

    def project(pts):
        q = np.atleast_2d(np.asarray(pts, float))
        return np.stack([(q @ r - ox)/mm_per_px, (oy - q @ u)/mm_per_px], -1)
    return Drawing(img, mm_per_px, project, v)


if __name__ == "__main__":                                        # lineart.py part.stl [out.png]: a quick look
    import sys
    d = draw([(trimesh.load(sys.argv[1]), "new")], background=(1, 1, 1))
    d.image.save(sys.argv[2] if len(sys.argv) > 2 else "lineart.png")
