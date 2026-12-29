"""Houppiers de pin tenus par de vraies branches (appelé par 10b, après feuillage_manquant.raccrocher).

Un grand pin est fait d'un fût et de plusieurs petits pins du jeu, posés là où le laser et les photos voient du feuillage. Debout et loin du fût, un petit pin montre son
propre pied coupé en plein ciel : au tour 1 de comparaison (29/12/2026), cinq vues en montraient (PK 4200, 4302, 4499, 4600). Ici, chacun est couché dans le sens de la
branche : son pied part du fût, sa cime va où était son feuillage. Le feuillage reste à sa place, l'échelle reste uniforme."""
import math

import numpy as np

PORTEE = 9.0                                                 # m : longueur maximale d'une branche, du fût au milieu du feuillage
MONTE, SOUPLE = 28.0, 40.0                                   # degrés : une branche de pin monte d'environ 28° ; écart qui double le coût d'une attache
COUCHE_MAX = 78.0                                            # degrés depuis la verticale
MODELES = ("SM_AleppoPine02", "SM_AleppoPine03", "SM_AleppoPine07", "SM_AleppoPine08", "SM_AleppoPine09", "SM_AleppoPine10", "SM_AleppoPine11", "SM_AleppoPine14", "SM_AleppoPine15")


def axe(r):
    """(pied Est Nord altitude, direction du modèle) d'une ligne d'arbres.csv, comme paquet_vegetation.py la pose."""
    v = lambda k: float(r.get(k) or 0)  # noqa: E731
    a, l, h = math.radians(-v("tangage_deg")), math.radians(v("lacet_deg")), v("rehausse_m"); u = np.array([math.sin(a) * math.cos(l), -math.sin(a) * math.sin(l), math.cos(a)])
    return np.array([v("x_l93") + v("decale_x_m"), v("y_l93") + v("decale_y_m"), v("z_sol_m")]) + u * h, u


def brancher(F, arbres):
    """Couche les feuillages de pin sans fût dans le sens de leur branche. Modifie les lignes ; rend le bilan."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    v = lambda r, k: float(r.get(k) or 0)  # noqa: E731
    X, D = [], []
    for r in arbres:                                         # points des fûts de pin, du tiers de la hauteur à la tête
        if "Pin" in (r.get("tronc") or ""):
            d = pb.MODELES_DE_TRONC[r["tronc"]]; haut = v(r, "tronc_base_m") + d["long"] * v(r, "tronc_echelle"); m = r["maillage"].rsplit("/", 1)[-1]
            if m in F:
                haut = min(haut, v(r, "rehausse_m") + 0.6 * F[m][1] * v(r, "echelle"))
            h = np.arange(max(1.6, 0.33 * haut), haut, 0.4)
            if len(h):
                for q in pb.axes_des_troncs(r, h):
                    X.append(np.array([v(r, "x_l93"), v(r, "y_l93"), v(r, "z_sol_m")]) + np.column_stack([q, h])); D.append(np.full(len(h), v(r, "tronc_diam_m") or 0.2))
    bilan = {"feuillages_de_pin_en_l_air": 0, "couches_en_branche": 0, "contre_le_fut": 0, "sans_fut_a_portee": 0}
    if not X:
        return bilan
    X, D = np.concatenate(X), np.concatenate(D); K = cKDTree(X); forme = {m: (F[m][1], float(F[m][2].max()), F[m][3]) for m in MODELES if m in F}; longs = []
    for r in arbres:
        m = r["maillage"].rsplit("/", 1)[-1] if r["maillage"] else ""
        if "AleppoPine" not in m or r.get("tronc") or v(r, "rehausse_m") < 1.5 or m not in F:
            continue
        bilan["feuillages_de_pin_en_l_air"] += 1; b, u = axe(r); s = v(r, "echelle"); H, R, nu = F[m][1] * s, F[m][2] * s, F[m][3]; f = (np.arange(10) + 0.5) / 10; c = b + u * H * float((f * R ** 2).sum() / (R ** 2).sum()); rp, hv = float(R.max()), 0.5 * (1 - nu) * H
        k = np.array(K.query_ball_point(c, PORTEE), int)
        if not len(k):
            bilan["sans_fut_a_portee"] += 1; continue
        w = c - X[k]; l = np.linalg.norm(w, axis=1); th = np.degrees(np.arcsin(np.clip(w[:, 2] / np.maximum(l, 1e-6), -1, 1))); j = int((l * (1 + ((th - MONTE) / SOUPLE) ** 2)).argmin()); w, l = w[j], float(l[j]); plan = float(np.hypot(w[0], w[1]))
        if plan < max(0.6, 0.45 * rp):
            bilan["contre_le_fut"] += 1; continue
        a = min(math.acos(np.clip(w[2] / l, -1, 1)), math.radians(COUCHE_MAX)); e = w[:2] / plan; u = np.array([e[0] * math.sin(a), e[1] * math.sin(a), math.cos(a)]); demi = math.hypot(rp * math.sin(a), hv * math.cos(a)); travers = math.sqrt(rp * max(hv, 0.4 * rp)); long = l + 0.75 * demi
        n = min(forme, key=lambda q: abs(math.log(forme[q][1] / forme[q][0] / (travers / long))) + 1.0 * max(math.log(0.62 / (long / forme[q][0])), 0) + 0.5 * max(math.log(long / forme[q][0] / 1.7), 0) + 0.25 * (forme[q][2] < 0.15)); s = long / forme[n][0]; p = c - u * l; zs = v(r, "z_sol_m")
        h = (p[2] - zs) / math.cos(a); dec = p[:2] - np.array([v(r, "x_l93"), v(r, "y_l93")]) - u[:2] * h
        r |= {"maillage": r["maillage"].rsplit("/", 1)[0] + "/" + n, "echelle": f"{s:.3f}", "rehausse_m": f"{h:.2f}", "lacet_deg": f"{math.degrees(math.atan2(-u[1], u[0])):.1f}", "tangage_deg": f"{-math.degrees(a):.1f}", "decale_x_m": f"{dec[0]:.2f}", "decale_y_m": f"{dec[1]:.2f}"}
        bilan["couches_en_branche"] += 1; longs.append(l)
    if longs:
        bilan["longueur_m_quantiles_10_50_90"] = [round(float(q), 1) for q in np.percentile(longs, (10, 50, 90))]
    return bilan
