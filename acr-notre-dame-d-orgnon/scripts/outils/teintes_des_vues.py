"""Écarts de teinte entre photos et rendus, matière par matière (28/12/2026).

    python scripts/outils/teintes_des_vues.py <dossier de comparaison> [--detail]

Après comparaison_photos.py (panoramas) : chaque pixel du rendu sait quelle matière il montre (passes de Blender). On compare, dans la même
direction, la photo et le rendu, chacun rapporté à la clarté de sa route. Médianes sur toutes les vues : le soleil et l'ombre s'équilibrent.
Facteur > 1 : la vraie matière est plus claire que la nôtre. Colonnes R, V, B en lumière linéaire.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import comparaison_photos as cmp  # noqa: E402

DIST = ((0, 6), (6, 15), (15, 40), (40, 200))
CLASSES = (("enrobé", ("MI_GC_Enrobe", "reprise", "MI_GC_Reprise", "MI_GC_Reparation")), ("roche", ("MI_GC_Calcaire",)), ("sol", ("MI_Sol_",)), ("liseré", ("MI_GC_Litiere",)), ("murs des ponts", ("MI_GC_Pont", "pont_")), ("béton", ("MI_GC_ConstructionBeton",)),
           ("troncs", ("MI_GC_Ecorce", "ecorce_")), ("pins", ("AleppoPine", "Blackpine", "Cypress")), ("chêne vert", ("Boxthorn", "Olivetree")), ("chêne blanc", ("Blackmaple", "Fig")), ("buissons", ("Willow", "Hedge", "Ivy")), ("herbes", ("herbe", "Drygrass", "Greengrass", "HighGrass", "touffe", "Grass", "grass")), ("lointain", ("ointain",)), ("ciel", ()))
L = np.array([0.0722, 0.7152, 0.2126])


def lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def classe(nom):
    return next((k for k, (_, m) in enumerate(CLASSES) if any(nom.startswith(q) or q in nom for q in m)), None)


def lire(f):
    """(indice de matière, distance) d'un rendu."""
    import OpenEXR
    with OpenEXR.File(str(f), separate_channels=True) as e:
        c = e.channels(); c = {k: v.pixels for k, v in c.items()}
    m = next(v for k, v in c.items() if "aterial" in k); z = next(v for k, v in c.items() if k.rsplit(".", 1)[0].endswith(("Depth", "Z")) or k.endswith("Depth.V"))
    return np.rint(np.asarray(m, float)).astype(int).squeeze(), np.asarray(z, float).squeeze()


def vues(D):
    import cv2
    for f in sorted(D.glob("cameras_*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")):
            r = D / "rendus" / f"{c['nom']}.hdr"
            if c["regard"] == "tour" and r.exists() and r.with_suffix(".exr").exists():
                m, z = lire(r.with_suffix(".exr")); noms = {int(k): v for k, v in json.loads(r.with_suffix(".json").read_text(encoding="utf-8")).items()}
                yield c, lin(cmp.photo_pano(c) / 255.0), np.nan_to_num(np.maximum(cv2.imread(str(r), cv2.IMREAD_UNCHANGED)[..., :3].astype(float), 0)), m, z, noms


def main():
    D = Path(sys.argv[1]); S = {}; inconnus = {}
    for c, P, H, m, z, noms in vues(D):
        k = np.full(m.shape, -1); h, w = m.shape
        for i in np.unique(m):
            n = noms.get(int(i), ""); q = len(CLASSES) - 1 if i == 0 else classe(n)
            if q is None:
                inconnus[n] = inconnus.get(n, 0) + int((m == i).sum())
            else:
                k[m == i] = q
        el = c["el"][1] - (np.arange(h) + .5) / h * (c["el"][1] - c["el"][0]); az = np.abs((c["az"][0] + (np.arange(w) + .5) / w * (c["az"][1] - c["az"][0]) + 180) % 360 - 180); voiture = (el[:, None] < np.interp(az, [0, 45, 90, 135, 180], [-26, -30, -44, -34, -26])[None])          # la voiture du relevé
        r = (k == 0) & (z < 15) & ~voiture
        if r.sum() < 300:
            continue
        a, b = (np.exp(np.log(X[r] @ L + 1e-4).mean()) for X in (P, H))
        for q in range(len(CLASSES)):
            for j, (d0, d1) in enumerate(DIST):
                s = (k == q) & ~voiture & (((z >= d0) & (z < d1)) if q != len(CLASSES) - 1 else (j == 3))
                if s.sum() >= 150:
                    x, y = np.log(P[s] / a + 1e-3), np.log(H[s] / b + 1e-3); S.setdefault((q, j), []).append((s.sum(), np.median(x, 0), np.median(y, 0), np.percentile(x @ L, 85) - np.percentile(x @ L, 15), np.percentile(y @ L, 85) - np.percentile(y @ L, 15), c["pk_final"]))
    print(f"{'matière':16s} {'distance':>9s} {'vues':>5s}   photo / route (R V B)    rendu / route (R V B)    facteur (R V B)       contraste photo, rendu")
    for (q, j), v in sorted(S.items()):
        n = np.sqrt([x[0] for x in v]); med = lambda K: np.array([wmed(np.array([x[K][b] for x in v]), n) for b in (2, 1, 0)]) if np.ndim(v[0][K]) else wmed(np.array([x[K] for x in v]), n); p, r = np.exp(med(1)), np.exp(med(2))  # noqa: E731
        print(f"{CLASSES[q][0]:16s} {DIST[j][0]:4d}-{DIST[j][1]:<4d} {len(v):5d}   {p[0]:5.2f} {p[1]:5.2f} {p[2]:5.2f}        {r[0]:5.2f} {r[1]:5.2f} {r[2]:5.2f}        {p[0] / r[0]:5.2f} {p[1] / r[1]:5.2f} {p[2] / r[2]:5.2f}        {med(3):.2f} {med(4):.2f}")
        if "--detail" in sys.argv:
            print("      ", " ".join(f"{x[5]:.0f}:{np.exp((x[1] - x[2]) @ L):.2f}" for x in sorted(v, key=lambda x: x[5])))
    if inconnus:
        print("matières non classées :", sorted(inconnus.items(), key=lambda x: -x[1])[:12])


def wmed(x, w):
    o = np.argsort(x); c = np.cumsum(w[o]); return float(x[o][np.searchsorted(c, c[-1] / 2)])


if __name__ == "__main__":
    main()
