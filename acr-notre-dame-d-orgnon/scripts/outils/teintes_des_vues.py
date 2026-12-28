"""Écarts de teinte entre photos et rendus, matière par matière (28/12/2026).

    python scripts/outils/teintes_des_vues.py <dossier de comparaison> [--detail]

Après comparaison_photos.py (panoramas) : chaque pixel du rendu sait quelle matière il montre (passes de Blender). On compare, dans la même
direction, la photo et le rendu, chacun rapporté à la clarté de sa route. Deux mesures : « soleil » (le cinquième le plus clair de la matière,
rapporté au cinquième le plus clair de la route) et « ombre » (le quart le plus sombre). Médianes sur toutes les vues.
Facteur > 1 : la vraie matière est plus claire que la nôtre. Colonnes R, V, B en lumière linéaire. Les plantes ne sont comparées que là où
la photo est verte (entre les branches, elle montre le ciel) ; les autres matières, là où elle ne l'est pas.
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
    with OpenEXR.File(str(f), separate_channels=True) as e:                    # une partie du fichier par passe
        c = {k: v.pixels for p in e.parts for k, v in p.channels.items()}
    return np.rint(np.asarray(c["ViewLayer.Material Index.X"], float)).astype(int).squeeze(), np.asarray(c["ViewLayer.Depth.Z"], float).squeeze()


def vues(D):
    import cv2
    for f in sorted(D.glob("cameras_*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")):
            r = D / "rendus" / f"{c['nom']}.hdr"
            if c["regard"] == "tour" and r.exists() and r.with_suffix(".exr").exists():
                m, z = lire(r.with_suffix(".exr")); noms = {int(k): v for k, v in json.loads(r.with_suffix(".json").read_text(encoding="utf-8")).items()}
                yield c, lin(cmp.photo_pano(c) / 255.0), np.nan_to_num(np.maximum(cv2.imread(str(r), cv2.IMREAD_UNCHANGED)[..., :3].astype(float), 0)), m, z, noms


def bouts(X, k):
    """Couleur moyenne (log) du cinquième le plus clair et du quart le plus sombre des pixels k."""
    x = np.log(X[k] + 1e-4); l = x @ L; return x[l >= np.percentile(l, 80)].mean(0), x[l <= np.percentile(l, 25)].mean(0)


def main():
    from vert_des_photos import feuillage
    D = Path(sys.argv[1]); S = {}; inconnus = {}; plantes = {k for k, (n, _) in enumerate(CLASSES) if n in ("pins", "chêne vert", "chêne blanc", "buissons", "herbes")}
    for c, P, H, m, z, noms in vues(D):
        k = np.full(m.shape, -1); h, w = m.shape
        for i in np.unique(m):
            n = noms.get(int(i), ""); q = len(CLASSES) - 1 if i == 0 else classe(n)
            if q is None:
                inconnus[n] = inconnus.get(n, 0) + int((m == i).sum())
            else:
                k[m == i] = q
        el = c["el"][1] - (np.arange(h) + .5) / h * (c["el"][1] - c["el"][0]); az = np.abs((c["az"][0] + (np.arange(w) + .5) / w * (c["az"][1] - c["az"][0]) + 180) % 360 - 180); voiture = (el[:, None] < np.interp(az, [0, 45, 90, 135, 180], [-26, -30, -44, -34, -26])[None])          # la voiture du relevé
        r = (k == 0) & (z < 25) & ~voiture; vert = feuillage(P[..., ::-1]); clair = P @ L > 0.75
        if r.sum() < 300:
            continue
        a, b = bouts(P, r), bouts(H, r)
        for q in range(len(CLASSES)):
            for j, (d0, d1) in enumerate(DIST):
                s = (k == q) & ~voiture & (((z >= d0) & (z < d1)) if q != len(CLASSES) - 1 else (j == 3))
                if q != len(CLASSES) - 1:
                    s &= ~clair & ((vert > 0.4) if q in plantes else (vert < 0.3))
                if s.sum() >= 150:
                    x, y = bouts(P, s), bouts(H, s); S.setdefault((q, j), []).append((s.sum(), x[0] - a[0], y[0] - b[0], x[1] - a[1], y[1] - b[1], c["pk_final"]))
    print("rapport à la route, R V B                 AU SOLEIL                                             A L'OMBRE")
    print(f"{'matière':15s} {'distance':>8s} {'vues':>4s}    photo              rendu              facteur            photo              rendu              facteur")
    for (q, j), v in sorted(S.items()):
        n = np.sqrt([x[0] for x in v]); med = lambda K: np.exp([wmed(np.array([x[K][b] for x in v]), n) for b in (2, 1, 0)]); f = lambda x: " ".join(f"{u:5.2f}" for u in x)  # noqa: E731
        print(f"{CLASSES[q][0]:15s} {DIST[j][0]:3d}-{DIST[j][1]:<4d} {len(v):4d}   {f(med(1))}  {f(med(2))}  {f(med(1) / med(2))}  {f(med(3))}  {f(med(4))}  {f(med(3) / med(4))}")
        if "--detail" in sys.argv:
            print("      ", " ".join(f"{x[5]:.0f}:{np.exp((x[1] - x[2]) @ L):.2f}" for x in sorted(v, key=lambda x: x[5])))
    if inconnus:
        print("matières non classées :", sorted(inconnus.items(), key=lambda x: -x[1])[:12])


def wmed(x, w):
    o = np.argsort(x); c = np.cumsum(w[o]); return float(x[o][np.searchsorted(c, c[-1] / 2)])


if __name__ == "__main__":
    main()
