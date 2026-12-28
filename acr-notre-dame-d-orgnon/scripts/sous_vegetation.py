"""Sol sous la végétation des versants : une seule teinte de sous-bois sombre, au lieu de la photo aérienne (28/12/2026).

Repris de La Sainte Baume (SOUS_VEG, cycle 6), à la demande du directeur. Constat en jeu là-bas : l'image du lointain passait, sur un seuil, de la
photo du sol clair de la garrigue au vert de la pinède, en plaques à bord net (« aspect photo collée »). Là où des arbres sont plantés en 3D, l'image
n'est plus que le sol vu entre eux : partout où le laser voit de la végétation, une teinte de sous-bois à l'ombre, un bruit à trois échelles et un peu
du détail de la photo. Différence avec La Sainte Baume : nos arbres 3D s'arrêtent vers 880 m (ARBRES_LOIN de l'étape 16) ; au-delà, la surface est
celle des cimes, et le sous-bois se fond donc dans la canopée entre 620 et 880 m au lieu de 4 300 à 4 600 m.

Appelé par 16_paquet_unreal.py (dalles du lointain). Le couloir de la route est traité par carte_du_sol.py, avec les teintes mesurées sur les photos.
Pour revenir en arrière : SOUS_VEG["taux"] = 0.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

BRUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "lointain"
SOUS_VEG = {"couleur": (68, 74, 45), "mnh_m": (0.12, 0.6), "taux": 0.92, "detail": 0.30, "bruit": (0.10, (6.0, 24.0, 90.0)), "fondu_m": (620.0, 880.0)}


class Hauteur:
    """Hauteur de végétation en un point Lambert-93 : la plus grande de MNS - MNT à 2 m et du MNH de l'IGN à 5 m."""

    def __init__(self):
        import rasterio
        from scipy import ndimage
        self.couches = []; a, b, c = (BRUT / f for f in ("mnt_lidarhd_2m.tif", "mns_lidarhd_2m.tif", "mnh_5m.tif"))
        if a.exists() and b.exists():
            with rasterio.open(a) as d:
                sol, t = d.read(1).astype(np.float32), d.transform
            with rasterio.open(b) as d:
                haut = d.read(1).astype(np.float32)
            ok = (sol > -1000) & (haut > -1000) & (sol < 5000) & (haut < 5000); h = ndimage.median_filter(np.clip(np.where(ok, haut - sol, 0.0), 0.0, 40.0), 3).astype(np.float32); h[~ok] = np.nan; self.couches.append((h, t))
        if c.exists():
            with rasterio.open(c) as d:
                h, t, vide = d.read(1).astype(np.float32), d.transform, d.nodata
            ok = np.isfinite(h) & (h > -100) & ((h != vide) if vide is not None else True); self.couches.append((np.where(ok, np.clip(h, 0, 40), np.nan).astype(np.float32), t))

    def __call__(self, x, y):
        """(hauteur, point connu ou non)."""
        out = np.zeros(len(x), np.float32); connu = np.zeros(len(x), bool)
        for h, t in self.couches:
            k, l = np.floor((x - t.c) / t.a).astype(np.int64), np.floor((y - t.f) / t.e).astype(np.int64); ok = (k >= 0) & (l >= 0) & (k < h.shape[1]) & (l < h.shape[0]); v = np.full(len(x), np.nan, np.float32); v[ok] = h[l[ok], k[ok]]
            connu |= np.isfinite(v); out = np.maximum(out, np.nan_to_num(v))
        return out, connu


def teinter(im, uv, pos, ref, hauteur, arbre_axe):
    """Image d'une dalle du lointain (PIL, RVB), avec le sous-bois là où il y a de la végétation. uv, pos : sommets de la dalle (glTF) ; arbre_axe :
    KD-tree de l'axe de la route en (X, Z) glTF. Renvoie (image, part de la dalle reteintée)."""
    from PIL import Image
    from scipy import ndimage
    uv = np.asarray(uv, np.float64)
    if SOUS_VEG["taux"] <= 0 or np.ptp(uv[:, 0]) < 1e-6 or np.ptp(uv[:, 1]) < 1e-6:
        return im, 0.0
    f0, f1 = SOUS_VEG["fondu_m"]
    if float(arbre_axe.query(pos[:, [0, 2]])[0].min()) > f1:                                       # dalle entière au-delà des arbres 3D
        return im, 0.0
    ax, bx = np.polyfit(uv[:, 0], pos[:, 0] + ref["x0"], 1); ay, by = np.polyfit(uv[:, 1], ref["y0"] - pos[:, 2], 1); W, H = im.size; m_px = abs(ax) / W
    n = max(1, int(round(2.0 / max(m_px, 1e-3)))); x, y = np.meshgrid(ax * (np.arange(0, W, n) + 0.5) / W + bx, ay * (np.arange(0, H, n) + 0.5) / H + by)      # lecture tous les 2 m au plus fin
    h, connu = hauteur(x.ravel(), y.ravel()); a0, a1 = SOUS_VEG["mnh_m"]; w = np.clip((h - a0) / (a1 - a0), 0.0, 1.0).reshape(x.shape); w = ndimage.gaussian_filter(w * w * (3 - 2 * w), 0.8)
    d = arbre_axe.query(np.column_stack([x.ravel() - ref["x0"], ref["y0"] - y.ravel()]))[0].reshape(x.shape); f = np.clip((f1 - d) / (f1 - f0), 0.0, 1.0); w = w * f * f * (3 - 2 * f) * connu.reshape(x.shape)
    if w.max() <= 0:
        return im, 0.0
    w = np.asarray(Image.fromarray(w.astype(np.float32), "F").resize((W, H), Image.BILINEAR), np.float32); a = np.asarray(im, np.float32) / 255.0; lum = a @ np.array([0.30, 0.59, 0.11], np.float32)
    detail = np.clip(lum / np.maximum(ndimage.gaussian_filter(lum, max(8.0 / max(m_px, 1e-3), 1.0)), 1e-3), 0.6, 1.5) - 1.0; amp, tailles = SOUS_VEG["bruit"]; rng = np.random.default_rng(301 + W * 3 + int(abs(bx)) % 997); b = np.zeros(lum.shape, np.float32)
    for t in tailles:
        s = t / max(m_px, 1e-3) / 2.0
        if s >= 0.75:                                                                               # grandes taches calculées en petit, puis agrandies
            q = max(1, int(s / 3)); o = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (H // q + 2, W // q + 2)).astype(np.float32), s / q, mode="wrap"); o = np.asarray(Image.fromarray(o, "F").resize((W, H), Image.BILINEAR), np.float32) if q > 1 else o[:H, :W]; b += o / max(float(o.std()), 1e-6)
    b = np.clip(b / len(tailles) ** 0.5, -2.0, 2.0); c = np.array(SOUS_VEG["couleur"], np.float32) / 255.0; teinte = c * (1.0 + SOUS_VEG["detail"] * detail + amp * b)[..., None]; k = (SOUS_VEG["taux"] * w)[..., None]
    return Image.fromarray(np.clip(255.0 * (a * (1.0 - k) + teinte * k) + 0.5, 0, 255).astype(np.uint8), "RGB"), float((w > 0.5).mean())
