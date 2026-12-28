"""Usure réelle de la chaussée, à sa vraie place : réparations noires, inscriptions peintes, grilles, fissures, gravier et terre (27/12/2026).

    python scripts/usure_reelle.py releve [planche.jpg]     (dans le cloud : écrit data/reference/usure_et_peintures.json d'après les photos)

Le relevé vient des vues de dessus des photos 360° (2 cm par pixel, releve_surface.json, releve_objets.csv). Deux rendus :
  - étape 11 (ajouter) : maillages minces posés sur l'enrobé. Les réparations sont des rectangles d'enrobé plus sombre, de même grain : la
    teinte est le rapport mesuré sur la photo (0,55 à 0,85 fois l'enrobé voisin). Les bandes de couleur unie, gris clair et sans grain, avaient
    été refusées en jeu le 13/11/2026 ; ici, image d'enrobé avec grain, plus sombre que la route, bords un peu irréguliers ;
  - étape 16 (decalques) : fissures, gravier, terre, aiguilles et traces par les décalques du jeu, aux places relevées. Ils remplacent ceux que
    l'étape 16 tirait au sort (le directeur avait trouvé « trop de débris » au Grand Caunet : ici, seulement ce que montrent les photos).
Écart à l'axe en mètres, positif à droite dans le sens de la course ; PK et axe de la chaussée finale. Les photos sont lues depuis l'axe de
relevé, qui passe jusqu'à 1,9 m à côté de l'axe final (0,5 m en moyenne) : chaque élément est reporté par ses coordonnées (28/12/2026).
« suivi_m » : ondulation de l'élément par rapport à cet axe, du début à la fin (absent quand il le suit à 5 cm près).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
FICHIER = REF / "usure_et_peintures.json"
HAUTEUR = {"piece": 0.006, "peinture": 0.0085, "grille": 0.004}
CLASSES = {"reparation_noire": (0.0, 0.70, 0.61), "reparation_sombre": (0.70, 0.86, 0.76)}      # rapport mesuré : de, à, teinte rendue
ENROBE = np.array([0.214, 0.204, 0.187])               # enrobé gris moyen des photos, lumière linéaire
PAVE_M = 1.5
# Inscriptions lues (PK de relevé, écart gauche et droit, texte, sens, couleur). « endroit » : haut des lettres vers la gauche de la route, lecture
# dans le sens de la course ; « envers » : tourné d'un demi-tour. Les rectangles et carrés n'ont pas de texte.
PEINTURES = [
    (2.2, 2.4, 1.75, 2.25, "", "endroit", "jaune", "rectangle jaune en travers du bord, ligne de départ (photo, lig0076)"),
    (31.9, 33.2, 1.75, 2.1, "P.17B", "envers", "blanc", "inscription au pochoir au bord droit (lig0101)"),
    (337.3, 338.7, 1.6, 2.0, "P17C", "envers", "blanc", "lettres de 35 cm, citée par le directeur"), (354.5, 356.1, -1.5, -1.1, "P17C", "endroit", "blanc", "lettres de 35 cm"),
    (496.2, 496.5, -1.8, -1.25, "", "endroit", "blanc", "petit rectangle en travers"), (813.9, 815.2, -0.95, -0.55, "P17D", "endroit", "blanc", "le P est à peine visible"),
    (1010.8, 1011.1, 1.25, 1.7, "", "endroit", "jaune", "petite marque"), (1393.4, 1393.8, -1.75, -1.3, "1", "endroit", "blanc", "petite marque sur la pièce noire (chiffre ou flèche)"),
    (1896.0, 1896.3, -1.55, -1.0, "", "endroit", "jaune", "marque jaune orangé en travers"), (2990.3, 2991.9, -2.4, -2.0, "P18A", "envers", "blanc", "lecture incertaine"),
    (3193.9, 3195.2, -1.7, -1.3, "P17B", "endroit", "blanc", "lue P12B ou P17B"), (3200.6, 3200.9, -1.5, -1.0, "", "endroit", "jaune", "petit rectangle"),
    (4419.5, 4419.8, 0.25, 0.55, "", "endroit", "blanc", "petit carré"), (4429.9, 4430.2, 0.0, 0.3, "", "endroit", "blanc", "petit carré"), (4686.1, 4686.7, -0.22, -0.12, "", "endroit", "blanc", "petit trait"),
    (5923.0, 5923.3, -1.35, -1.05, "", "endroit", "blanc", "petit carré")]
GRILLES = [(3129.2, 3129.9, -2.0, -1.3, 14.0, "sombre"), (4674.1, 4674.8, -1.8, -1.1, 0.0, "claire")]
# Lettres au trait : cadre de 1 de haut, segments (x0, y0, x1, y1), y vers le bas
TRAITS = {"P": (0.62, [(0, 0, 0, 1), (0, 0, .4, 0), (.4, 0, .55, .13), (.55, .13, .55, .38), (.55, .38, .4, .52), (.4, .52, 0, .52)]), "1": (0.34, [(0, .22, .24, 0), (.24, 0, .24, 1)]),
          "7": (0.60, [(0, 0, .55, 0), (.55, 0, .2, 1)]), "C": (0.60, [(.55, .16, .4, 0), (.4, 0, .15, 0), (.15, 0, 0, .18), (0, .18, 0, .82), (0, .82, .15, 1), (.15, 1, .4, 1), (.4, 1, .55, .84)]),
          "D": (0.62, [(0, 0, 0, 1), (0, 0, .35, 0), (.35, 0, .55, .22), (.55, .22, .55, .78), (.55, .78, .35, 1), (.35, 1, 0, 1)]), "A": (0.66, [(0, 1, .3, 0), (.3, 0, .6, 1), (.1, .66, .5, .66)]),
          "B": (0.62, [(0, 0, 0, 1), (0, 0, .38, 0), (.38, 0, .5, .12), (.5, .12, .5, .36), (.5, .36, .38, .48), (0, .48, .38, .48), (.38, .48, .55, .62), (.55, .62, .55, .86), (.55, .86, .4, 1), (.4, 1, 0, 1)]),
          "8": (0.60, [(.14, 0, .42, 0), (.42, 0, .5, .12), (.5, .12, .5, .36), (.5, .36, .38, .48), (.38, .48, .16, .48), (.16, .48, .05, .36), (.05, .36, .05, .12), (.05, .12, .14, 0), (.16, .48, 0, .62), (0, .62, 0, .86), (0, .86, .14, 1), (.14, 1, .42, 1), (.42, 1, .55, .86), (.55, .86, .55, .62), (.55, .62, .38, .48)]),
          ".": (0.22, [(.05, 1, .06, 1)])}


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srvb(c):
    c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def suivi(e, s):
    """Ondulation d'un élément par rapport à l'axe final (m), aux PK demandés."""
    v = e.get("suivi_m"); return np.interp(s, np.linspace(e["pk"][0], e["pk"][1], len(v)), v) if v else np.zeros(np.shape(s))


# --- relevé (cloud) ----------------------------------------------------------------------------------------------
def releve():
    import chaussee_photos as cp
    import pk_releve

    def place(a, b, t0, t1):
        """Élément lu depuis l'axe de relevé, reporté sur l'axe final par ses coordonnées, tous les 2 m."""
        n = max(2, int(math.ceil((b - a) / 2.0)) + 1); s = np.linspace(a, b, n); t = (t0 + t1) / 2; x, y = cp.sur_axe(s, np.full(n, t)); k, u = pk_releve.reperer(np.column_stack([x, y]), "final"); d = u - t; m = float(d.mean())
        return {"pk": [round(float(k[0]), 2), round(float(k[-1]), 2)], "ecart_m": [round(t0 + m, 2), round(t1 + m, 2)], **({"suivi_m": [round(float(v), 2) for v in d - m]} if np.abs(d - m).max() > 0.05 else {})}
    S = json.loads((REF / "releve_surface.json").read_text(encoding="utf-8")); px = cp.RES; P, D = [], []
    for f in S["feuilles"]:
        for e in f.get("elements", []):
            (a, b), (t0, t1), g = e["pk"], e["ecart"], e["genre"]
            if g == "reprise":
                L = _lin(cp.lire(a - 2, b + 2).astype(float) / 255.0); m = L.shape[0] / 2; n = b - a; q = min(0.1, (t1 - t0) / 4)
                r = lambda u0, u1, s0, s1: L[int(m + u0 / px):int(m + u1 / px), int(s0 / px):int(s1 / px)].reshape(-1, 3)                               # noqa: E731
                V = [r(u0, u1, 2, 2 + n) for u0, u1 in ((t0 - 0.7, t0 - 0.2), (t1 + 0.2, t1 + 0.7)) if max(abs(u0), abs(u1)) < 1.75] + [r(t0 + q, t1 - q, 0.2, 1.7), r(t0 + q, t1 - q, 2.3 + n, 3.8 + n)]
                k = np.median(r(t0 + q, t1 - q, 2.15, 1.85 + n), 0) / np.median(np.vstack(V), 0); forme = "ovale" if any(w in e["desc"] for w in ("ovale", "arrondi", "biais")) else "rectangle"
                P.append({**place(a, b, t0, t1), "rapport": round(float(k.mean()), 2), "forme": forme, "confiance": e["conf"], "releve": e["desc"][:90], "rendu": bool(0.3 < k.mean() < 0.86 and not re.search(r"\bombre\b", e["desc"]))})
            elif g in ("fissure_longitudinale", "fissure_transversale", "joint_long", "faiencage", "raccord", "gravillons", "terre", "aiguilles", "traces_pneus", "bord_effrite", "tache"):
                D.append({"genre": g, **place(a, b, t0, t1), "confiance": e["conf"], "releve": e["desc"][:90]})
    J = {"note": "Usure et peintures de la chaussée lues sur les vues de dessus des photos 360° (Région Sud, Panoramax, Etalab 2.0) le 27/12/2026 ; PK de la chaussée finale, écart à l'axe positif à droite. rapport : clarté de la réparation divisée par celle de "
                 "l'enrobé voisin, lumière linéaire. Écrit par scripts/usure_reelle.py releve ; lu par les étapes 11 (maillages) et 16 (décalques).",
         "reparations": P, "peintures": [{**place(*p[:4]), "texte": p[4], "sens": p[5], "couleur": p[6], "releve": p[7]} for p in PEINTURES],
         "grilles": [{**place(*g[:4]), "biais_deg": g[4], "teinte": g[5]} for g in GRILLES], "decalques": D}
    FICHIER.write_text(json.dumps(J, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"{sum(p['rendu'] for p in P)} réparations rendues sur {len(P)}, {len(PEINTURES)} peintures, {len(D)} éléments à décalque")


# --- formes (PK, écart) --------------------------------------------------------------------------------------------
def _lisse(n, rng, pas):
    v = rng.uniform(-1, 1, n // pas + 4); u = np.arange(n) / pas; i = u.astype(int); f = u - i; f = f * f * (3 - 2 * f); return v[i] * (1 - f) + v[i + 1] * f


def _piece(e, rng):
    """Grille (rangs, 5) de points (s, t) d'une réparation et ses triangles."""
    (a, b), (t0, t1) = e["pk"], e["ecart_m"]; n = max(5, int(math.ceil((b - a) / 0.25)) + 1); s = np.linspace(a, b, n); g, d = (0.022 * _lisse(n, rng, 3) + 0.010 * rng.uniform(-1, 1, n) for _ in range(2)); T0, T1 = t0 + g, t1 + d
    if e["forme"] == "ovale":
        s = (a + b) / 2 - (b - a) / 2 * np.cos(np.linspace(0, math.pi, n)); w = np.sqrt(np.clip(1 - ((s - (a + b) / 2) / ((b - a) / 2 + 0.03)) ** 2, 0.002, 1)) ** 0.8; m = (t0 + t1) / 2 + (0.18 * (s - (a + b) / 2) if "biais" in e["releve"] else 0); T0, T1 = m + (T0 - (t0 + t1) / 2) * w, m + (T1 - (t0 + t1) / 2) * w
    f = np.linspace(0, 1, 5); T = T0[:, None] * (1 - f) + T1[:, None] * f; X = np.repeat(s[:, None], 5, 1); X[0] += rng.uniform(-0.03, 0.03, 5); X[-1] += rng.uniform(-0.03, 0.03, 5)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(4), indexing="ij"); k = (i * 5 + j).ravel(); return np.column_stack([X.ravel(), T.ravel()]), np.vstack([np.column_stack([k, k + 1, k + 6]), np.column_stack([k, k + 6, k + 5])])


def _peinture(e, rng):
    """Points (s, t) et triangles d'une inscription usée : dessin à 4 mm, morsures, contours découpés."""
    import cv2
    import shapely
    (a, b), (t0, t1), mm = e["pk"], e["ecart_m"], 0.004; L, H = b - a, t1 - t0; w, h, m = int(L / mm), int(H / mm), 8; M = np.zeros((h + 2 * m, w + 2 * m), np.uint8)
    if e["texte"]:
        larg = sum(TRAITS[c][0] for c in e["texte"]) + 0.16 * (len(e["texte"]) - 1); ep = 0.045 / mm; k = min((h - ep) , (w - ep) / larg); x = 0.0; sx = (w - ep) / larg if larg * k < 0.7 * (w - ep) else k * min(1.25, (w - ep) / (larg * k))
        for c in e["texte"]:
            for x0, y0, x1, y1 in TRAITS[c][1]:
                q = [(int(round(m + ep / 2 + (x + u) * sx)), int(round(m + ep / 2 + v * (h - ep)))) for u, v in ((x0, y0), (x1, y1))]; cv2.line(M, q[0], q[1], 255, int(round(ep)))
            x += TRAITS[c][0] + 0.16
    else:
        M[m:m + h, m:m + w] = 255
    f = lambda s_: cv2.GaussianBlur(rng.normal(size=M.shape).astype(np.float32), (0, 0), s_) * s_ * 3.5                                       # noqa: E731
    M = ((M > 0) & (0.55 * f(9.0) + 0.6 * f(3.0) > -1.15)).astype(np.uint8) * 255; M = cv2.morphologyEx(M, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    C, hier = cv2.findContours(M, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); P, T, n = [], [], 0
    for i, c in enumerate(C):
        if hier[0][i][3] >= 0 or cv2.contourArea(c) < 40:
            continue
        ap = lambda q: cv2.approxPolyDP(q, 1.1, True)[:, 0, :].astype(float)                                                                # noqa: E731
        trous, j = [], hier[0][i][2]
        while j >= 0:
            if cv2.contourArea(C[j]) > 25 and len(ap(C[j])) >= 3:
                trous.append(ap(C[j]))
            j = hier[0][j][0]
        if len(ap(c)) < 3:
            continue
        g = shapely.Polygon(ap(c), trous).buffer(0)
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            P.append(np.asarray(t.exterior.coords)[:3]); T.append([n, n + 1, n + 2]); n += 3
    if not P:
        return np.zeros((0, 2)), np.zeros((0, 3), int)
    P = (np.vstack(P) - m) * mm; u, v = P[:, 0], P[:, 1]
    return (np.column_stack([a + u, t0 + v]) if e["sens"] == "endroit" else np.column_stack([b - u, t1 - v])), np.array(T)


def _grille(e):
    (a, b), (t0, t1) = e["pk"], e["ecart_m"]; c = np.array([(a + b) / 2, (t0 + t1) / 2]); L, H = b - a, t1 - t0; r = math.radians(e["biais_deg"]); R = np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]]); q = lambda x0, x1, y0, y1: np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) @ R + c      # noqa: E731
    B = [q(-L / 2, L / 2, -H / 2, -H / 2 + 0.04), q(-L / 2, L / 2, H / 2 - 0.04, H / 2), q(-L / 2, -L / 2 + 0.04, -H / 2 + 0.04, H / 2 - 0.04), q(L / 2 - 0.04, L / 2, -H / 2 + 0.04, H / 2 - 0.04)]
    B += [q(-L / 2 + 0.04, L / 2 - 0.04, y - 0.012, y + 0.012) for y in np.arange(-H / 2 + 0.075, H / 2 - 0.05, 0.047)]; return q(-L / 2, L / 2, -H / 2, H / 2), B


def ajouter(m11, ch, ref, rg, ruban):
    """Maillages de l'étape 11 (réparations, peintures, grilles) et bilan."""
    if not FICHIER.exists():
        return [], {}
    J = json.loads(FICHIER.read_text(encoding="utf-8")); rng = np.random.default_rng(1996); parts, bilan = {}, {}

    def pose(P, T, dz, mat, e):
        if not len(T):
            return
        P = P[np.asarray(T).ravel()] if len(P) > 4 * len(T) else P; s, t = P[:, 0], P[:, 1] + suivi(e, P[:, 0]); _, _, _, hG, hD = rg(s); t = np.clip(t, -hG + 0.02, hD - 0.02); pos = m11.m08.to_gltf(rg.point(s, t, dz), ref).astype(np.float64)
        ec = m11.hauteur_sur_ruban(ruban["pos"].astype(np.float64), ruban["idx"], pos, s, ch["pk"]) - dz; pos[:, 1] -= np.nan_to_num(ec); tri = m11.oriente(pos, np.asarray(T, dtype=np.int64), np.array([0.0, 1.0, 0.0]))
        parts.setdefault(mat, []).append({"pos": pos.astype(np.float32), "nrm": np.tile([0, 1, 0], (len(P), 1)).astype(np.float32), "uv": np.column_stack([t / PAVE_M, s / PAVE_M]), "idx": tri}); bilan[mat] = bilan.get(mat, 0) + 1
    ok = lambda e: e["pk"][0] > ch["pk"][0] + 1 and e["pk"][1] < ch["pk"][-1] - 1                                                            # noqa: E731
    for e in J["reparations"]:
        if e["rendu"] and ok(e):
            mat = "reparation_noire" if e["rapport"] < CLASSES["reparation_noire"][1] else "reparation_sombre"; pose(*_piece(e, rng), HAUTEUR["piece"], mat, e)
    for e in J["peintures"]:
        if ok(e):
            pose(*_peinture(e, rng), HAUTEUR["peinture"], "peinture_blanche" if e["couleur"] == "blanc" else "peinture_jaune", e)
    for e in J["grilles"]:
        if ok(e):
            f, B = _grille(e); Q = np.array([[0, 1, 2], [0, 2, 3]]); pose(f, Q, HAUTEUR["grille"], "grille_fond", e); [pose(b, Q, HAUTEUR["grille"] + 0.006, "grille_barre", e) for b in B]
    return [m11.fusion(p, f"usure_{n}", n) for n, p in parts.items()], bilan


def _image(m11, n, moyenne, seed, trous=0.0):
    """Image répétable d'enrobé (grain de 11) ramenée à une teinte moyenne linéaire ; trous : part où la peinture laisse voir l'enrobé."""
    import cv2
    im = _lin(cv2.imdecode(np.frombuffer(m11.tex_enrobe(n, seed), np.uint8), cv2.IMREAD_COLOR)[..., ::-1] / 255.0); g = im.mean(2); g = g / g.mean(); c = np.asarray(moyenne)[None, None] * g[..., None] ** 1.3
    if trous:
        r = np.random.default_rng(seed).normal(size=(n, n)); F = np.fft.fft2(r); k = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n))) * n; b = np.real(np.fft.ifft2(F * np.exp(-(k / 110.0) ** 2))); b /= b.std(); m = 1 / (1 + np.exp((b - 0.9) * 7)); c = np.asarray(moyenne)[None, None] * (0.88 + 0.12 * g[..., None]) * m[..., None] + ENROBE * (1 - m[..., None])
    return m11.jpeg(_srvb(c))


def matieres(m11, px):
    n = px // 2
    M = {nom: {"jpeg": _image(m11, n, ENROBE * t, 31 + i), "rough": 0.9} for i, (nom, (_, _, t)) in enumerate(CLASSES.items())}
    M.update(peinture_blanche={"jpeg": _image(m11, n, (0.52, 0.51, 0.48), 41, 0.2), "rough": 0.75}, peinture_jaune={"jpeg": _image(m11, n, (0.52, 0.33, 0.05), 42, 0.2), "rough": 0.75}, grille_fond={"color": [0.03, 0.028, 0.026], "rough": 0.95}, grille_barre={"color": [0.30, 0.29, 0.28], "rough": 0.6})
    return M


# --- décalques du jeu (étape 16) -----------------------------------------------------------------------------------
def decalques(poser, bande, couleur, s_min, s_max):
    """Pose les éléments relevés avec les décalques du jeu. Renvoie {genre : nombre}."""
    if not FICHIER.exists():
        return {}
    rng = np.random.default_rng(77); bilan = {}; U = (1.0, 1.0, 1.0, 1.0)

    def suite(a, b, pas):
        n = max(1, int(round((b - a) / pas))); return a + (np.arange(n) + 0.5) * (b - a) / n, (b - a) / n
    for e in json.loads(FICHIER.read_text(encoding="utf-8"))["decalques"]:
        g, (a, b), (t0, t1) = e["genre"], e["pk"], e["ecart_m"]; a, b, t, w = max(a, s_min + 1), min(b, s_max - 1), (t0 + t1) / 2, t1 - t0; sens = lambda: 1.0 if rng.random() < 0.5 else -1.0; n = 0       # noqa: E731
        if b <= a or e["confiance"] == "faible" and g not in ("gravillons", "terre", "aiguilles"):
            continue
        if g in ("fissure_longitudinale", "joint_long") and b - a >= 2.0:
            S, p = suite(a, b, 7.0); n = sum(poser("fissures_longues", float(s), t + float(suivi(e, s)), p * 1.04, 1.0, 0.3, U, rng.uniform(-1.5, 1.5), sens=sens(), ordre=1) for s in S)
        elif g in ("fissure_transversale", "raccord"):
            n = poser("fissures_longues", (a + b) / 2, t, max(w, 1.0), 0.8, 0.3, U, 90.0 + rng.uniform(-4, 4), ordre=1)
        elif g == "faiencage":
            S, p = suite(a, b, 3.4); n = sum(poser("fissures" if rng.random() < 0.5 else "fissures_b", float(s), t + float(suivi(e, s)), p * 1.1, max(w, 1.2), 0.3, U, rng.uniform(-6, 6), sens=sens(), ordre=1) for s in S)
        elif g in ("gravillons", "terre", "aiguilles", "bord_effrite"):
            role = "gravillons" if g == "bord_effrite" else g; c = couleur(role); S, p = suite(a, b, 9.0); n = sum(poser(role, float(s), t + float(suivi(e, s)) + math.copysign(0.25, t), max(p * 1.12, 2.5), max(w * 1.5, 1.4), 0.5, c, rng.uniform(-2, 2), ordre=2) for s in S)
        elif g in ("traces_pneus", "tache"):
            role = "pneus" if g == "traces_pneus" else "gomme"; S, p = suite(a, b, 9.0); n = sum(poser(role, float(s), t + float(suivi(e, s)), max(p, 1.2 if role == "gomme" else 3.0), max(w, 0.6 if role == "gomme" else 1.4), 0.3, couleur(role), rng.uniform(-2, 2), ordre=2) for s in S)
        bilan[g] = bilan.get(g, 0) + int(n)
    return bilan


if __name__ == "__main__":
    if sys.argv[1:2] == ["releve"]:
        releve()
    else:
        raise SystemExit(__doc__)
