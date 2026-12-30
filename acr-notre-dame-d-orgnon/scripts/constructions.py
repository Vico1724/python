"""Constructions du bord de route modelées d'après les photos 360° et le nuage LiDAR brut (27/12/2026).

    python scripts/constructions.py batiments    # refait la rubrique « batiments » de data/reference/constructions.json (BD TOPO)
    python scripts/constructions.py textures     # refait les images (photos et textures CC0 hors dépôt)

Entrée de Notre-Dame d'Orgnon (mur, arche, portail, porte), oratoires, mur de l'oliveraie, glissière en rondins : 16 les pose par
poser(), avec nos matières (couleur et relief) ; 12 ajoute leurs volumes de choc par chocs() et élève les maisons sur leur emprise.
Repère d'une façade : s le long du mur, r vers la route, h au-dessus du sol. Mesures dans data/reference/constructions.json.
"""
from __future__ import annotations

import functools
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
RACINE = ICI.parent
REF, TEX = RACINE / "data" / "reference", RACINE / "data" / "reference" / "textures_projet"
FICHIER = REF / "constructions.json"
# matière : (image, côté de l'image en mètres, rugosité, note)
MATIERES = {
    "enduit_beige": ("construction_enduit_beige", 3.0, 235, "enduit beige rosé de l'entrée de Notre-Dame d'Orgnon"),
    "enduit_gris": ("construction_enduit_gris", 1.5, 240, "pierre et enduit gris des oratoires"),
    "pierre_seche": ("construction_pierre_seche", 2.0, 240, "mur de pierres sèches de l'oliveraie"),
    "rondin": ("construction_rondin", 0.6, 225, "rondins gris de la glissière en bois"),
    "beton": ("construction_beton", 3.0, 215, "cunette en béton usé du bord gauche (PK 4660 à 4890)"),
    "teintes": ("construction_teintes", 1.0, 170, "portail, conteneur, bas-relief (photo Région Sud, Panoramax, Etalab 2.0)"),
}
# cases de l'image « teintes » (512 px, côté 1/8 : huit sur la rangée du bas, les suivantes au-dessus ; bas-relief dans le carré du haut à gauche)
CASES = {"vert": (58, 78, 68), "gris": (70, 74, 77), "couvercle": (26, 61, 51), "blanc": (222, 216, 204), "ombre": (44, 38, 34), "bleu": (52, 104, 158), "boite": (46, 92, 66), "fer": (92, 74, 62),
         "vert_clair": (118, 158, 128), "turquoise": (92, 150, 140), "blanc_vert": (196, 208, 192), "gris_clair": (168, 170, 168), "rouge": (178, 46, 42)}
IMAGES = {"prive": (384, 0, 512, 96), "affiche": (384, 96, 448, 196)}                                    # petits panneaux dessinés, en pixels de l'image « teintes »


def charge():
    return json.loads(FICHIER.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def _sol():
    import mobilier
    return mobilier.Route()


def z_sol(x, y, defaut):
    return float(_sol().z_terrain(float(x), float(y), float(defaut)))


class Pieces:
    """Faces planes et tubes par matière : positions Lambert-93, normales, UV en mètres, triangles."""

    def __init__(self):
        self.m = {}

    def ajoute(self, mat, P, N, UV, T):
        L = self.m.setdefault(mat, [[], [], [], [], 0]); P, T = np.asarray(P, float), np.asarray(T, int); N = np.broadcast_to(np.asarray(N, float), P.shape)
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); env = (fn * N[T].sum(1)).sum(1) < 0; T = np.where(env[:, None], T[:, [0, 2, 1]], T)
        L[0].append(P); L[1].append(N); L[2].append(np.asarray(UV, float)); L[3].append(T + L[4]); L[4] += len(P)

    def lots(self):
        return {k: (np.vstack(v[0]), np.vstack(v[1]), np.vstack(v[2]), np.vstack(v[3])) for k, v in self.m.items()}


class Facade:
    """Repère d'une façade : origine (x, y), direction s, r vers la route (à droite de s si sens = 1), altitude de h = 0."""

    def __init__(self, O, u, z, sens=1):
        self.o, self.z = np.asarray(O, float), float(z); u = np.asarray(u, float); self.u = u / np.linalg.norm(u); self.w = sens * np.array([self.u[1], -self.u[0]])

    def p(self, s, r, h):
        s, r, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(r, float), np.asarray(h, float)); xy = self.o + s[..., None] * self.u + r[..., None] * self.w; return np.concatenate([xy, (self.z + h)[..., None]], -1)

    def n(self, s, r, h):
        v = np.concatenate([s * self.u + r * self.w, [h]]); return v / np.linalg.norm(v)

    def mur(self, M, mat, poly, r0, r1):
        """Contour (s, h), trous compris, épaissi de r0 (dos) à r1 (devant)."""
        for g in getattr(shapely.orient_polygons(poly), "geoms", [shapely.orient_polygons(poly)]):
            t = np.array([np.asarray(q.exterior.coords)[:3] for q in shapely.get_parts(shapely.constrained_delaunay_triangles(g))]).reshape(-1, 2); T = np.arange(len(t)).reshape(-1, 3)
            for r, s in ((r1, 1.0), (r0, -1.0)):
                M.ajoute(mat, self.p(t[:, 0], r, t[:, 1]), self.n(0, s, 0), t * [s, 1.0], T)
            for an in [g.exterior, *g.interiors]:
                A = np.asarray(an.coords)[:, :2]; cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]
                for k in range(len(A) - 1):
                    a, b = A[k], A[k + 1]; L = np.linalg.norm(b - a)
                    if L < 1e-4:
                        continue
                    d = (b - a) / L; q = self.p([a[0], b[0], b[0], a[0]], [r1, r1, r0, r0], [a[1], b[1], b[1], a[1]]); M.ajoute(mat, q, self.n(d[1], 0, -d[0]), [[cum[k], 0], [cum[k + 1], 0], [cum[k + 1], r1 - r0], [cum[k], r1 - r0]], [[0, 1, 2], [0, 2, 3]])

    def boite(self, M, mat, s0, s1, r0, r1, h0, h1, uv=None):
        S, R, H = (s0, s1), (r0, r1), (h0, h1)
        F = [((0, 1, 0), [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)]), ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]), ((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
             ((-1, 0, 0), [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)]), ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]), ((0, 0, -1), [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])]
        for n, c in F:
            V = np.array([[S[a], R[b], H[d]] for a, b, d in c]); q = V[:, [k for k in range(3) if n[k] == 0]]
            M.ajoute(mat, self.p(V[:, 0], V[:, 1], V[:, 2]), self.n(*map(float, n)), q if uv is None else np.tile(uv, (4, 1)), [[0, 1, 2], [0, 2, 3]])


class Onglet(Facade):
    """Tronçon d'une façade coudée : aux deux bouts, l'épaisseur suit la bissectrice du coude (m0, m1)."""

    def __init__(self, f, s0, s1, m0, m1):
        self.o, self.u, self.w, self.z, self.b = f.o, f.u, f.w, f.z, (s0, s1, m0, m1)

    def p(self, s, r, h):
        s, r, h = np.broadcast_arrays(np.asarray(s, float), np.asarray(r, float), np.asarray(h, float)); s0, s1, m0, m1 = self.b; t = np.clip((s - s0) / (s1 - s0), 0, 1)[..., None]
        return np.concatenate([self.o + s[..., None] * self.u + r[..., None] * ((1 - t) * m0 + t * m1), (self.z + h)[..., None]], -1)


class Pliee:
    """Façade coudée : sommets de la face avant, de gauche à droite vus de la route ; s est l'abscisse totale. de(s) rend la façade droite du tronçon, avec le même s."""

    def __init__(self, sommets, z):
        q = np.asarray(sommets, float); d = np.diff(q, axis=0); L = np.linalg.norm(d, axis=1); self.s = np.r_[0.0, np.cumsum(L)]; self.f = [Facade(a - s0 * u, u, z) for a, u, s0 in zip(q[:-1], d / L[:, None], self.s)]
        w = np.array([f.w for f in self.f]); self.m = np.vstack([w[:1], (w[:-1] + w[1:]) / (1 + (w[:-1] * w[1:]).sum(1))[:, None], w[-1:]])

    def de(self, s):
        return self.f[int(np.clip(np.searchsorted(self.s, s, side="right") - 1, 0, len(self.f) - 1))]

    def mur(self, M, mat, poly, r0, r1):
        """Contour (s, h) coupé à chaque coude."""
        for k, f in enumerate(self.f):
            g = [x for x in shapely.get_parts(poly.intersection(shapely.box(self.s[k], -99, self.s[k + 1], 99))) if x.area > 1e-4]
            if g:
                Onglet(f, self.s[k], self.s[k + 1], self.m[k], self.m[k + 1]).mur(M, mat, shapely.MultiPolygon(g), r0, r1)


def case(nom):
    """Centre (u, v) en mètres d'une case de l'image « teintes » (côté de l'image : 1 m)."""
    k = list(CASES).index(nom); return np.array([(k % 8 + 0.5) / 8, 1 - (k // 8 + 0.5) / 8])


def tube(M, mat, A, B, r0, r1=None, n=10, bouts=True, l0=0.0, uv0=None):
    """Cylindre (ou tronc de cône) de A à B, normales lisses, UV : u autour, v le long (ou un seul point uv0 de l'image : couleur unie)."""
    A, B = np.asarray(A, float), np.asarray(B, float); r1 = r0 if r1 is None else r1; d = B - A; L = np.linalg.norm(d); d /= L; a = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
    t = np.linspace(0, 2 * np.pi, n + 1); e = np.cos(t)[:, None] * a + np.sin(t)[:, None] * b; P = np.vstack([A + r0 * e, B + r1 * e]); uv = np.column_stack([np.tile(t * (r0 + r1) / 2, 2), np.repeat([l0, l0 + L], n + 1)]); k = np.arange(n)
    if uv0 is not None:
        uv = np.tile(uv0, (len(uv), 1))
    M.ajoute(mat, P, np.vstack([e, e]), uv, np.vstack([np.column_stack([k, k + n + 1, k + n + 2]), np.column_stack([k, k + n + 2, k + 1])]))
    if bouts:
        for C, r, s in ((A, r0, -1.0), (B, r1, 1.0)):
            P = np.vstack([C + r * e[:-1], C]); M.ajoute(mat, P, s * d, np.column_stack([P @ a, P @ b]) - [C @ a, C @ b], np.column_stack([k, (k + 1) % n, np.full(n, n)]))


def _arc(s0, s1, h0, h1, n=16):
    """Arc de cercle de (s0, h0) à (s1, h0) passant par le sommet (milieu, h1)."""
    c, f = (s1 - s0) / 2, h1 - h0; R = (c * c + f * f) / (2 * f); a = math.asin(min(c / R, 1.0)); t = np.linspace(-a, a, n + 1); return np.column_stack([(s0 + s1) / 2 + R * np.sin(t), h1 - R + R * np.cos(t)])


def _portail(e):
    W = Pliee(e["sommets_l93"], e["z_sol"]); M = Pieces(); A, D, X = e["arche"], e["porte"], e["arche_exterieure"]; s = np.linspace(X["de"], X["a"], 18)
    haut = e["dessus"] + [[float(a), float(X["sommet"][1] - X["chute"] * (a - X["sommet"][0]) ** 2)] for a in s] + e["dessus_apres"]; bas = -0.6
    corps = Polygon([(haut[0][0], bas), (haut[-1][0], bas)] + haut[::-1])
    for o in (A, D):
        corps = corps.difference(Polygon([(o["de"], bas - 1), (o["a"], bas - 1)] + _arc(o["de"], o["a"], o["naissance_m"], o["sommet_m"])[::-1].tolist()))
    W.mur(M, "enduit_beige", corps, -e["epaisseur_m"], 0.0); v = case("vert"); V = e["vantaux"]; r = -0.24; F = W.de((A["de"] + A["a"]) / 2)
    # portail : deux vantaux à bas plein, barreaux et dessus cintré ; petite porte de même facture
    m = (A["de"] + A["a"]) / 2; dessus = lambda q: V["haut_milieu_m"] - (V["haut_milieu_m"] - V["haut_bord_m"]) * ((q - m) / (m - A["de"])) ** 2  # noqa: E731
    F.boite(M, "teintes", A["de"] - 0.02, A["a"] + 0.02, r - 0.03, r + 0.03, 0.05, V["bas_plein_m"], v)
    for a, b in ((A["de"] + 0.02, A["de"] + 0.07), (m - 0.10, m - 0.03), (m + 0.03, m + 0.10), (A["a"] - 0.07, A["a"] - 0.02)):
        F.boite(M, "teintes", a, b, r - 0.035, r + 0.035, 0.04, float(dessus((a + b) / 2)) + 0.03, v)
    for h in (V["bas_plein_m"] + 0.02, V["bas_plein_m"] + 0.17):
        F.boite(M, "teintes", A["de"], A["a"], r - 0.03, r + 0.03, h - 0.02, h + 0.02, v)
    q = np.linspace(A["de"] + 0.05, A["a"] - 0.05, 25); H = dessus(q)
    for a, b, h0, h1 in zip(q[:-1], q[1:], H[:-1], H[1:]):
        tube(M, "teintes", F.p(a, r, h0), F.p(b, r, h1), 0.022, n=6, bouts=False, uv0=v)
    for a in np.arange(A["de"] + 0.12, A["a"] - 0.08, V["pas_barreaux_m"]):
        if abs(a - m) > 0.11:
            tube(M, "teintes", F.p(a, r, V["bas_plein_m"]), F.p(a, r, float(dessus(a))), 0.009, n=5, bouts=False, uv0=v)
    F = W.de((D["de"] + D["a"]) / 2); F.boite(M, "teintes", D["de"] - 0.02, D["a"] + 0.02, r - 0.025, r + 0.025, 0.0, 0.92, v); arc = _arc(D["de"], D["a"], D["naissance_m"] - 0.05, D["sommet_m"] - 0.06, 8)
    for a, b in zip(arc[:-1], arc[1:]):
        tube(M, "teintes", F.p(a[0], r, a[1]), F.p(b[0], r, b[1]), 0.022, n=6, bouts=False, uv0=v)
    for a in np.arange(D["de"] + 0.10, D["a"] - 0.05, 0.12):
        tube(M, "teintes", F.p(a, r, 0.9), F.p(a, r, float(np.interp(a, arc[:, 0], arc[:, 1]))), 0.009, n=5, bouts=False, uv0=v)
    for a in (D["de"] + 0.02, D["a"] - 0.02):
        F.boite(M, "teintes", a - 0.03, a + 0.03, r - 0.03, r + 0.03, 0.0, D["naissance_m"] - 0.04, v)
    b = e["bas_relief"]; F = W.de(b["de"])                                        # plaque photographiée, dans son cadre
    F.boite(M, "teintes", b["de"], b["a"], 0.0, 0.035, b["bas_m"], b["haut_m"], case("fer")); q = np.array([[b["de"], b["bas_m"]], [b["a"], b["bas_m"]], [b["a"], b["haut_m"]], [b["de"], b["haut_m"]]])
    M.ajoute("teintes", F.p(q[:, 0], 0.037, q[:, 1]), F.n(0, 1, 0), [[0.0, 0.75], [0.75, 0.75], [0.75, 0.0], [0.0, 0.0]], [[0, 1, 2], [0, 2, 3]])
    c = e["conteneur"]; F = W.de(c["s"]); a0, a1, r0, r1 = c["s"] - c["longueur_m"] / 2, c["s"] + c["longueur_m"] / 2, c["recul"] - c["profondeur_m"] / 2, c["recul"] + c["profondeur_m"] / 2; hs = z_sol(*F.p(c["s"], c["recul"], 0)[:2], e["z_sol"]) - e["z_sol"]
    F.boite(M, "teintes", a0 + 0.06, a1 - 0.06, r0 + 0.05, r1 - 0.05, hs + 0.14, hs + 0.62, case("gris")); F.boite(M, "teintes", a0, a1, r0, r1, hs + 0.62, hs + c["hauteur_m"] - 0.10, case("gris")); F.boite(M, "teintes", a0 - 0.02, a1 + 0.02, r0 - 0.02, r1 + 0.04, hs + c["hauteur_m"] - 0.10, hs + c["hauteur_m"], case("couvercle"))
    for a in (a0 + 0.12, a1 - 0.12):
        for d in (r0 + 0.1, r1 - 0.1):
            F.boite(M, "teintes", a - 0.03, a + 0.03, d - 0.09, d + 0.09, hs, hs + 0.17, case("ombre"))
    # à gauche : muret de retour, vu en arrivant, avec les boîtes aux lettres, un boîtier sur piquet, deux panneaux et les coffrets du poteau
    g = e["muret"]; P0, P1 = (np.asarray(g[k], float) for k in ("de", "a")); G = Facade(P0, P1 - P0, e["z_sol"]); L = float(np.linalg.norm(P1 - P0)); G.mur(M, "enduit_beige", Polygon([(0, -0.3), (L, -0.3), (L, g["dessus"][-1][1])] + [q for q in g["dessus"][::-1] if q[0] < L]), -g["epaisseur_m"], 0.0)
    g = e["boites_aux_lettres"]; (s0, s1), (r0, r1), h0, h1 = g["s"], g["recul"], g["bas_m"], g["haut_m"]; ds, dh = (s1 - s0) / 2, (h1 - h0) / 2
    for i, rang in enumerate(g["couleurs"]):
        for j, coul in enumerate(rang):
            a, h = s0 + j * ds, h1 - (i + 1) * dh; G.boite(M, "teintes", a + 0.004, a + ds - 0.004, r0, r1, h + 0.004, h + dh - 0.004, case(coul)); G.boite(M, "teintes", a + 0.06, a + ds - 0.06, r1, r1 + 0.004, h + dh - 0.075, h + dh - 0.045, case("ombre")); G.boite(M, "teintes", a + 0.06, a + 0.17, r1, r1 + 0.004, h + dh - 0.13, h + dh - 0.10, case("blanc"))
    for a in (s0 + 0.12, s1 - 0.12):
        G.boite(M, "teintes", a - 0.025, a + 0.025, 0.24, 0.29, -0.2, h0, case("fer"))
    g = e["boitier_blanc"]; a, r = g["s"], g["recul"]; G.boite(M, "teintes", a - 0.10, a + 0.10, r - 0.05, r + 0.07, g["bas_m"], g["haut_m"], case("blanc")); G.boite(M, "teintes", a - 0.02, a + 0.02, r - 0.02, r + 0.02, 0.2, g["bas_m"], case("gris_clair"))
    for g in e["panneaux"]:
        P0, P1 = (np.asarray(g[k], float) for k in ("de", "a")); Q = Facade(P0, P1 - P0, e["z_sol"]); L = float(np.linalg.norm(P1 - P0)); h0, h1 = g["bas_m"], g["haut_m"]; Q.boite(M, "teintes", 0, L, -0.02, 0.0, h0, h1, case("blanc")); u0, v0, u1, v1 = (x / 512 for x in IMAGES[g["image"]])
        M.ajoute("teintes", Q.p([0, L, L, 0], 0.003, [h0, h0, h1, h1]), Q.n(0, 1, 0), [[u0, v1], [u1, v1], [u1, v0], [u0, v0]], [[0, 1, 2], [0, 2, 3]])
        for a in g["pieds"]:
            Q.boite(M, "teintes", a * L - 0.03, a * L + 0.03, -0.06, -0.02, 0.2, h0 + 0.3, case("blanc"))
    for x, y, h0, h1 in e["coffrets"]:
        Facade((x, y), (0.0, -1.0), e["z_sol"]).boite(M, "teintes", -0.13, 0.13, -0.08, 0.08, h0, h1, case("gris_clair"))
    return M, W


def _oratoire(e):
    c = np.asarray(e["centre_l93"], float); az = e["azimut_face_deg"]
    if az is None:
        A = _sol().A[:, :2]; d = A[np.argmin(np.linalg.norm(A - c, axis=1))] - c; az = math.degrees(math.atan2(d[0], d[1]))
    w = np.array([math.sin(math.radians(az)), math.cos(math.radians(az))]); u = np.array([-w[1], w[0]]); F = Facade(c, u, z_sol(*c, 0.0)); M = Pieces(); a, H = e["cote_m"] / 2, e["hauteur_m"]; g = "enduit_gris"
    b = lambda k, h0, h1: F.boite(M, g, -k * a, k * a, -k * a, k * a, h0 * H, h1 * H)  # noqa: E731
    b(1.0, -0.12, 0.14); b(0.86, 0.14, 0.47); b(0.94, 0.47, 0.51); b(1.02, 0.80, 0.835)
    k = 0.84 * a; n0, n1, nh = 0.42 * k, 0.56 * H, 0.71 * H; f = Polygon([(-k, 0.51 * H), (k, 0.51 * H), (k, 0.80 * H), (-k, 0.80 * H)]).difference(Polygon([(-n0, n1), (n0, n1)] + _arc(-n0, n0, nh, nh + n0 * 0.95, 10)[::-1].tolist()))
    F.mur(M, g, f, 0.35 * k, k); F.boite(M, g, -k, k, -k, 0.35 * k, 0.51 * H, 0.80 * H); F.boite(M, "teintes", -n0, n0, 0.35 * k, 0.40 * k, n1, nh + n0 * 0.95, case("ombre"))
    cadre = Polygon([(-1.35 * n0, n1 - 0.03), (1.35 * n0, n1 - 0.03)] + _arc(-1.35 * n0, 1.35 * n0, nh, nh + n0 * 1.35, 10)[::-1].tolist()).difference(Polygon([(-n0, n1 - 1), (n0, n1 - 1)] + _arc(-n0, n0, nh, nh + n0 * 0.95, 10)[::-1].tolist())); F.mur(M, g, cadre, k, k + 0.03)
    F.mur(M, g, Polygon([(-0.96 * a, 0.835 * H), (0.96 * a, 0.835 * H), (0, 0.965 * H)]), -0.9 * a, 0.92 * a)       # fronton
    for s in (-1, 1):                                                              # deux dalles de toit
        P = np.array([[s * 1.08 * a, 0.835 * H], [0, 0.985 * H], [0, H], [s * 1.08 * a, 0.862 * H]]); F.mur(M, g, Polygon(P), -1.0 * a, 1.06 * a)
    return M, F, az


def _mur_de_pierres(e):
    R = _sol(); cote = {"g": "gauche", "d": "droite"}[e["cote"]]; M = Pieces(); Q = []
    for pk, d in e["points_pk_decalage"]:
        x, y, zb, _ = R.point(pk, cote, d); xb, yb, *_ = R.point(pk, cote, d - 0.5); xh, yh, *_ = R.point(pk, cote, d + 0.8); z0, z1 = R.z_terrain(xb, yb, zb), R.z_terrain(xh, yh, zb); Q.append([x, y, z0 - 0.3, max(z1 + 0.12, z0 + 0.7), xh, yh])
    Q = np.array(Q); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]; t = np.arange(0, s[-1], 0.5); Q = np.column_stack([np.interp(t, s, Q[:, k]) for k in range(6)]); rng = np.random.default_rng(3); Q[:, 3] += rng.normal(0, 0.05, len(Q)); n = len(Q); T = np.gradient(Q[:, :2], axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    f = R.point(e["points_pk_decalage"][0][0], cote, 0)[:2] - Q[0, :2]; N = np.column_stack([T[:, 1], -T[:, 0]]); N *= np.sign(N[0] @ f); fr = 0.12                                    # fruit : le haut recule
    B, H = np.column_stack([Q[:, :2] + N * fr, Q[:, 2]]), np.column_stack([Q[:, :2] - N * fr, Q[:, 3]]); D = np.column_stack([H[:, :2] - N * 0.55, Q[:, 3] - 0.03]); i = np.arange(n - 1); T2 = np.vstack([np.column_stack([i, i + 1, i + 1 + n]), np.column_stack([i, i + 1 + n, i + n])])
    h = np.linalg.norm(H - B, axis=1); M.ajoute("pierre_seche", np.vstack([B, H]), np.vstack([np.column_stack([N, np.full(n, 0.12)])] * 2), np.vstack([np.column_stack([t, np.zeros(n)]), np.column_stack([t, h])]), T2); M.ajoute("pierre_seche", np.vstack([H, D]), [0, 0, 1.0], np.vstack([np.column_stack([t, np.zeros(n)]), np.column_stack([t, np.full(n, 0.55)])]), T2)
    return M, Q


def _rondins(e):
    """Rondins posés devant des poteaux ronds, aux deux bouts couchés au sol ; renvoie aussi l'axe des rondins."""
    R = _sol(); cote = {"g": "gauche", "d": "droite"}[e["cote"]]; p0, p1 = e["pk_debut_m"], e["pk_fin_m"]; pk = np.linspace(p0, p1, max(int(round((p1 - p0) / e["poteaux_tous_les_m"])), 2) + 1); M = Pieces(); P = []
    for p in pk:
        x, y, zb, _ = R.point(p, cote, e["decalage_m"]); P.append([x, y, R.z_terrain(x, y, zb)])
    P = np.array(P); A = P.copy(); A[1:-1, 2] += e["hauteur_axe_m"]; A[[0, -1], 2] += 0.03; k = np.arange(len(A)); r = e["diametre_m"] / 2; T = np.gradient(P[:, :2], axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; dehors = np.column_stack([-T[:, 1], T[:, 0]]) * (1 if e["cote"] == "g" else -1)
    for i in k[:-1]:
        d = (A[i + 1] - A[i]) / np.linalg.norm(A[i + 1] - A[i]); tube(M, "rondin", A[i] - 0.02 * d, A[i + 1] + 0.02 * d, r, r * 0.97, n=14, l0=float(i) * 0.37)
    for i in k[1:-1]:
        q = np.array([*(P[i, :2] + dehors[i] * (r + e["diametre_poteau_m"] / 2 - 0.02)), P[i, 2]]); h = e["hauteur_poteau_m"]; rp = e["diametre_poteau_m"] / 2; tube(M, "rondin", q - [0, 0, 0.4], q + [0, 0, h - 0.05], rp, n=12, bouts=False, l0=float(i) * 0.21); tube(M, "rondin", q + [0, 0, h - 0.05], q + [0, 0, h], rp, rp * 0.55, n=12)
    return M, A, pk


def _cunette(e, sol=None):
    """Dalle de béton en creux léger, du bord de l'enrobé au pied du talus. Largeurs : [[PK, m], …], lues sur les photos vues de dessus.
    sol : hauteur du terrain du paquet (16) ; la dalle reste toujours au-dessus. Le chant enterré ne compte pas dans l'éclairage du dessus
    (sinon une ligne noire court le long du talus)."""
    R = _sol(); cote = {"g": "gauche", "d": "droite"}[e["cote"]]; W = np.array(e["largeurs"], float); pk = np.arange(W[0, 0], W[-1, 0] + 1e-6, 0.5); n = len(pk); rng = np.random.default_rng(11); br = np.convolve(rng.normal(size=n + 8), np.ones(5) / 5, "valid")[:n]
    larg = np.maximum(np.interp(pk, W[:, 0], W[:, 1]) * (1 + 0.10 * br), 0.15); PROFIL = ((-0.03, -0.020, 0), (0.0, -0.012, 0), (0.30, -0.030, 1), (0.60, -0.035, 1), (0.88, -0.005, 1), (1.0, 0.012, 1), (1.0, -0.25, 1)); m = len(PROFIL); P = np.zeros((n, m, 3)); UV = np.zeros((n, m, 2)); s = np.r_[0.0, np.cumsum(np.diff(pk))]
    for i in range(n):
        for j, (a, h, rel) in enumerate(PROFIL):
            d = a * larg[i] if rel else a; x, y, zb, _ = R.point(pk[i], cote, d); P[i, j] = x, y, zb + h; UV[i, j] = s[i], a * larg[i] if rel else a
    if sol is not None:
        z = sol(P[..., 0].ravel(), P[..., 1].ravel()).reshape(n, m); k = np.isfinite(z) & (np.arange(m) < m - 1)[None] & (np.arange(m) > 1)[None]; P[..., 2] = np.where(k, np.maximum(P[..., 2], z + 0.012), P[..., 2])
    P[:, -1, 2] = P[:, -2, 2] - 0.25; UV[:, -1, 1] += 0.25; du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1); N = np.cross(du, dv); N *= np.sign(N[..., 2:]) + (N[..., 2:] == 0); N[:, -2] = N[:, -1] = N[:, -3]; N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    a, b = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); q = lambda i, j: (i * m + j).ravel(); T = np.vstack([np.column_stack([q(a, b), q(a + 1, b), q(a + 1, b + 1)]), np.column_stack([q(a, b), q(a + 1, b + 1), q(a, b + 1)])]); M = Pieces(); M.ajoute("beton", P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), T); return M      # noqa: E731


def cunettes():
    """[(côté, PK de début, PK de fin)] : pas de liseré de feuilles ni d'herbe rase sur le béton (litiere.py, 16)."""
    return [(e["cote"], e["largeurs"][0][0], e["largeurs"][-1][0], e) for e in charge().get("cunettes", [])]


def contours_cunettes():
    """Emprise de chaque cunette (polygones Lambert-93) : ni herbe, ni plante, ni pierre dessus."""
    import shapely
    out = []; R = _sol()
    for c, a, b, e in cunettes():
        cote = {"g": "gauche", "d": "droite"}[c]; W = np.array(e["largeurs"], float); pk = np.arange(a, b + 0.01, 1.0); larg = np.interp(pk, W[:, 0], W[:, 1]); I, X = ([R.point(p, cote, d)[:2] for p, d in zip(pk, D)] for D in (np.zeros(len(pk)), larg)); out.append(shapely.Polygon(I + X[::-1]).buffer(0))
    return out


def ensembles(sol=None):
    """Liste de (nom de maillage, pièces, PK de début, PK de fin)."""
    c = charge(); R = _sol(); out = [("NotreDameGate", _portail(c["portail_orgnon"])[0], 997.0, 1013.0)]; ax = R.A[:, :2]
    for k, e in enumerate(c["oratoires"]):
        pk = float(R.pk[np.argmin(np.linalg.norm(ax - np.asarray(e["centre_l93"]), axis=1))]); out.append((f"Oratory_{k + 1:02d}", _oratoire(e)[0], pk - 2, pk + 2))
    for k, e in enumerate(c["murs_de_pierres"]):
        q = [p for p, _ in e["points_pk_decalage"]]; out.append((f"DryStoneWall_{k + 1:02d}", _mur_de_pierres(e)[0], min(q), max(q)))
    for k, e in enumerate(c["glissieres_en_rondins"]):
        out.append((f"LogRail_{k + 1:02d}", _rondins(e)[0], e["pk_debut_m"], e["pk_fin_m"]))
    for k, e in enumerate(c.get("cunettes", [])):
        L = np.array(e["largeurs"], float); coupes = np.linspace(L[0, 0], L[-1, 0], max(1, round((L[-1, 0] - L[0, 0]) / 60)) + 1)                          # morceaux de 60 m : le jeu cesse de dessiner ceux que l'on ne voit pas
        for i, (a, b) in enumerate(zip(coupes[:-1], coupes[1:])):
            p = np.unique(np.r_[a, L[(L[:, 0] > a) & (L[:, 0] < b), 0], b]); out.append((f"Gutter_{k + 1:02d}_{i + 1:02d}", _cunette(e | {"largeurs": np.column_stack([p, np.interp(p, L[:, 0], L[:, 1])]).tolist()}, sol), a, b))
    return out


def relief_propre(im, z_mini=0.22, cases=1):
    """Image de relief nettoyée : aucune face tournée vers l'arrière (bleu au-dessus du gris moyen), normales de longueur 1, et normale MOYENNE bien droite.
    Une image prise sur un sol en pente garde un penchant d'ensemble : toute la pièce prend alors la lumière de travers (30/12/2026 : le liseré de gravier du bord gauche,
    penché de 24°, sortait presque noir au soleil). cases : l'image en porte cases × cases, chacune redressée pour elle-même."""
    from PIL import Image
    n = np.asarray(im.convert("RGB")).astype(np.float32) / 127.5 - 1

    def finir(n):
        n[..., 2] = np.maximum(n[..., 2], z_mini); n /= np.linalg.norm(n, axis=2, keepdims=True); bas = n[..., 2] < z_mini
        if bas.any():
            h = np.sqrt((1 - z_mini ** 2) / np.maximum(n[bas, 0] ** 2 + n[bas, 1] ** 2, 1e-9)); n[bas, 0] *= h; n[bas, 1] *= h; n[bas, 2] = z_mini
        return n
    n = finir(n); H, L = n.shape[0] // cases, n.shape[1] // cases
    for i in range(cases):
        for j in range(cases):
            v = n[i * H:(i + 1) * H, j * L:(j + 1) * L]
            for _ in range(3):                                       # trois passes : la remise au-dessus de z_mini déplace un peu la moyenne
                m = v.mean((0, 1), dtype=np.float64); m /= np.linalg.norm(m); x, y, z = m; k = 1.0 / (1.0 + z)          # rotation qui amène la normale moyenne à la verticale
                R = np.array([[1 - k * x * x, -k * x * y, -x], [-k * x * y, 1 - k * y * y, -y], [x, y, z]], np.float32); v = finir((v @ R.T).astype(np.float32))
            n[i * H:(i + 1) * H, j * L:(j + 1) * L] = v
    return Image.fromarray(np.clip((n + 1) * 127.5 + 0.5, 0, 255).astype(np.uint8))


def poser(P, m16, ref, sol=None):
    """Images, matières et maillages (16_paquet_unreal.py)."""
    from PIL import Image
    T, D, essais = f"{m16.UE}/Shared/Textures", f"{m16.UE}/Buildings/Meshes", ["complet"]; E = ensembles(None if sol is None else lambda x, y: np.asarray(sol(x - ref["x0"], ref["y0"] - y)) + ref["z0"]); n = 0
    for mat in sorted({k for _, M, _, _ in E for k in M.m}):
        f, _, rug, note = MATIERES[mat]; nom = "T_GC_" + "".join(x.capitalize() for x in f.split("_")); orm = f"T_GC_ORM_R{rug:03d}M000"
        P.texture(nom, "constructions", T, Image.open(TEX / f"{f}.jpg").convert("RGB"), essais, qualite=92); d = {"couleur": nom, "orm": orm}
        if (TEX / f"{f}_relief.png").exists():
            P.texture(nom + "_N", "constructions", T, relief_propre(Image.open(TEX / f"{f}_relief.png")), essais, relief=True); d["relief"] = nom + "_N"
        if orm not in P.vus:
            P.texture(orm, "commun", T, m16.image_unie((255, rug, 0)), essais)
        P.materiau("MI" + nom[1:], f"{m16.UE}/Shared/Materials", d, essais, note=note)
    for nom, M, a, b in E:
        for mat, (p, nr, uv, tri) in M.lots().items():
            f, cote, *_ = MATIERES[mat]; g = m16.m08.to_gltf(p, ref).astype(float); q = np.column_stack([nr[:, 0], nr[:, 2], -nr[:, 1]]); q /= np.linalg.norm(q, axis=1)[:, None]
            P.maillage(f"SM_{m16.NOM}{nom}_{mat.title().replace('_', '')}", "constructions", D, g, q, uv / cote, tri.astype(np.uint32), "MI_GC_" + "".join(x.capitalize() for x in f.split("_")), essais, pk=(a, b)); n += len(tri)
    print(f"  constructions du projet : {len(E)} ensembles, {n} triangles"); return {"ensembles": len(E), "triangles": n}


def chocs(m12, ref):
    """Volumes de choc pour annexes_collision.glb : liste de ([pavés], matière), un pavé par mètre et par assise de 1,25 m."""
    c = charge(); e = c["portail_orgnon"]; W = Pliee(e["sommets_l93"], e["z_sol"]); out, ep = [], e["epaisseur_m"]; h = np.array([[a, min(b, 2.6)] for a, b in e["dessus"] + e["dessus_apres"]]); B = []      # portail et porte fermés : un mur plein

    def paves(p, q, large, z0, z1):
        p, q = np.asarray(p, float), np.asarray(q, float); L = np.linalg.norm(q - p); k = max(int(math.ceil(L / 1.0)), 1); t = (q - p) / L; a = max(int(math.ceil((z1 - z0) / 1.25)), 1); d = (z1 - z0) / a
        return [m12._bloc(p + t * L * (i + 0.5) / k, t, L / k, large, z0 + d * j, z0 + d * (j + 1), z0 + d * (j + 1), ref) for i in range(k) for j in range(a)]
    for f, s0, s1 in zip(W.f, W.s[:-1], W.s[1:]):
        s = np.linspace(s0, s1, max(int(math.ceil(s1 - s0)), 1) + 1)
        for a, b in zip(s[:-1], s[1:]):
            p, q = f.p([a, b], -ep / 2, 0)[:, :2]; z = min(z_sol(*p, e["z_sol"]), z_sol(*q, e["z_sol"])); B += paves(p, q, ep, z - 0.3, e["z_sol"] + float(np.interp((a + b) / 2, h[:, 0], h[:, 1])))
    k = e["muret"]; G = Facade(k["de"], np.subtract(k["a"], k["de"]), e["z_sol"]); s = np.linspace(0, np.linalg.norm(np.subtract(k["a"], k["de"])), 5)
    for a, b in zip(s[:-1], s[1:]):
        p, q = G.p([a, b], -k["epaisseur_m"] / 2, 0)[:, :2]; B += paves(p, q, k["epaisseur_m"], min(z_sol(*p, e["z_sol"]), z_sol(*q, e["z_sol"])) - 0.3, e["z_sol"] + float(np.interp((a + b) / 2, *np.array(k["dessus"]).T)))
    k = e["conteneur"]; F = W.de(k["s"]); p, q = F.p([k["s"] - k["longueur_m"] / 2, k["s"] + k["longueur_m"] / 2], k["recul"], 0)[:, :2]; z = z_sol(*((p + q) / 2), e["z_sol"]); B += paves(p, q, k["profondeur_m"], z, z + 1.2); out.append((B, "beton")); B = []
    for o in c["oratoires"]:
        _, G, _ = _oratoire(o); a = 0.9 * o["cote_m"] / 2; p, q = G.p([-a, a], 0, 0)[:, :2]; B += paves(p, q, 2 * a, G.z - 0.2, G.z + 0.8 * o["hauteur_m"])
    out.append((B, "pierre"))
    for g in c["glissieres_en_rondins"]:
        _, A, _ = _rondins(g); B = []
        for p, q in zip(A[:-1], A[1:]):
            L = np.linalg.norm(q[:2] - p[:2]); m = max(int(round(L)), 1); t = (q[:2] - p[:2]) / L
            for i in range(m):
                z = p + (q - p) * (i + 0.5) / m; B.append(m12._bloc(z[:2], t, L / m, 0.28, z[2] - 0.45, z[2] + 0.12, z[2] + 0.12, ref))
        out.append((B, "metal_glissiere"))
    return out


# --- maisons ---------------------------------------------------------------------------------------------------
TOLE = {5974, 5998, 6148}                         # hangars à toit de tôle vus sur les photos (PK du centre)


def batiments(rayon=170.0):
    """Emprises BD TOPO à moins de « rayon » de la route : écrites dans constructions.json, élevées par l'étape 12 (hauteur du laser)."""
    import pyproj
    j = json.loads((RACINE / "data" / "raw" / "batiment.geojson").read_text(encoding="utf-8")); T = pyproj.Transformer.from_crs(4326, 2154, always_xy=True); R = _sol(); L = LineString(R.A[:, :2]); S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R.A[:, :2], axis=0), axis=1))]; out = []
    for g in j["features"]:
        for P in getattr(shapely.geometry.shape(g["geometry"]), "geoms", [shapely.geometry.shape(g["geometry"])]):
            x, y = T.transform(*np.asarray(P.exterior.coords)[:, :2].T); Q = Polygon(np.column_stack([x, y])).simplify(0.15); d = Q.distance(L)
            if d < rayon and Q.area > 8:
                pk = float(np.interp(L.project(Q.centroid), S, R.pk)); a = g["properties"]; grand = Q.area > 250 or a.get("nature") == "Industriel, agricole ou commercial"
                out.append({"type": "batiment", "nom": f"bâtiment {a['cleabs'][-8:]}, PK {pk:.0f}, à {d:.0f} m", "polygone_l93": [[round(float(u), 2), round(float(v), 2)] for u, v in np.asarray(Q.exterior.coords)[:-1]], "hauteur_bd_topo_m": a.get("hauteur"), "toit": "deux_pans", "pente_toit": 0.16 if grand else 0.30, "materiau_murs": "enduit_maison", "materiau_toit": "tole_claire" if any(abs(pk - t) < 6 for t in TOLE) else "tuile", "materiau_collision": "beton"})
    c = charge(); c["batiments"] = sorted(out, key=lambda e: float(e["nom"].split("PK ")[1].split(",")[0])); t = json.dumps({k: v for k, v in c.items() if k != "batiments"}, ensure_ascii=False, indent=1)[:-2]
    FICHIER.write_text(t + ',\n "batiments": [\n  ' + ",\n  ".join(json.dumps(e, ensure_ascii=False) for e in c["batiments"]) + "\n ]\n}\n", encoding="utf-8", newline="\n"); print(len(out), "bâtiments")


# --- images ------------------------------------------------------------------------------------------------------
def petits_panneaux(I):
    """« Propriété privée » en rouge au bas d'un panneau blanc, et affiche bleue et verte sans texte lisible (muret d'Orgnon)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.fromarray(I); d = ImageDraw.Draw(im); x0, y0, x1, y1 = IMAGES["prive"]; d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(232, 230, 222)); police = next((q for q in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf") if Path(q).exists()), None)
    f = ImageFont.truetype(police, 12) if police else ImageFont.load_default(); m = "PROPRIÉTÉ PRIVÉE"; w = d.textlength(m, font=f); d.text(((x0 + x1 - w) / 2, y0 + 72), m, fill=(182, 44, 40), font=f)
    x0, y0, x1, y1 = IMAGES["affiche"]
    for y in range(y0, y1):
        k = (y - y0) / (y1 - y0); d.line((x0, y, x1 - 1, y), fill=tuple(int(a + (b - a) * min(k / 0.62, 1)) for a, b in zip((36, 104, 168), (150, 200, 216))) if k < 0.62 else (74, 128, 62))
    for k, l in ((0.10, 0.7), (0.17, 0.5), (0.80, 0.8), (0.88, 0.6)):
        d.line((x0 + 32 - 32 * l, y0 + 100 * k, x0 + 32 + 32 * l, y0 + 100 * k), fill=(238, 240, 236), width=3)
    I[:] = np.asarray(im)


def textures(cc0=Path("/home/user/donnees/cc0/murs")):
    """Textures CC0 (Poly Haven) ramenées aux teintes lues sur les photos ; bas-relief redressé depuis la photo du PK 1006."""
    import cv2
    lin = lambda x: np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4); srgb = lambda c: np.where(c <= .0031308, 12.92 * c, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - .055)  # noqa: E731
    def ecrire(sortie, source, cible, px, contraste=1.0, garde=0.25, sale=0.0):
        A = lin(cv2.imread(str(cc0 / f"{source}_Diffuse.jpg"))[..., ::-1].astype(np.float32) / 255); N = cv2.imread(str(cc0 / f"{source}_nor_gl.jpg"))[..., ::-1].astype(np.float32); A, N = (cv2.resize(v, (px, px), interpolation=cv2.INTER_AREA) for v in (A, N))
        Y = A @ np.array([.2126, .7152, .0722], np.float32); t = A / np.maximum(Y[..., None], 1e-4); t = 1 + garde * (t / t.mean((0, 1)) - 1); c = lin(np.array(cible, float) / 255); f = (np.maximum(Y, 1e-4) / np.exp(np.log(np.maximum(Y, 1e-4)).mean())) ** contraste
        if sale:                                                                    # nuances larges, sans raccord visible
            r = np.random.default_rng(7).normal(size=(px, px)).astype(np.float32); g = sum(cv2.GaussianBlur(np.tile(r, (3, 3)), (0, 0), s)[px:2 * px, px:2 * px] * s for s in (px / 40, px / 14)); f = f * np.exp(sale * g / g.std())
        I = np.clip(srgb(c * t * f[..., None]) * 255 + .5, 0, 255).astype(np.uint8); cv2.imwrite(str(TEX / f"{sortie}.jpg"), I[..., ::-1], [1, 90]); N = N / 127.5 - 1; N[..., 1] *= -1; N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6); cv2.imwrite(str(TEX / f"{sortie}_relief.png"), np.clip(N * 127.5 + 128, 0, 255).astype(np.uint8)[..., ::-1])
    ecrire("construction_enduit_beige", "beige_wall_002", (206, 187, 168), 1024, 1.6, sale=0.05); ecrire("construction_enduit_gris", "beige_wall_002", (158, 152, 137), 512, 2.2, sale=0.12)
    ecrire("construction_pierre_seche", "stacked_stone_wall", (186, 171, 146), 1024, 0.75, 0.3); ecrire("construction_rondin", "rough_wood", (139, 126, 110), 512, 0.8, 0.5)
    I = np.zeros((512, 512, 3), np.uint8)
    for k, c in enumerate(CASES.values()):
        I[448 - 64 * (k // 8):512 - 64 * (k // 8), 64 * (k % 8):64 * (k % 8) + 64] = c
    petits_panneaux(I); e = charge()["portail_orgnon"]; b = e["bas_relief"]; F = Pliee(e["sommets_l93"], e["z_sol"]).de(b["de"]); u, v = np.meshgrid((np.arange(384) + .5) / 384, (np.arange(384) + .5) / 384); P = F.p(b["de"] + (b["a"] - b["de"]) * u, 0.03, b["haut_m"] - (b["haut_m"] - b["bas_m"]) * v)
    import chaussee_photos as cp
    import photos360 as p3
    import pk_releve
    ids, q, C, sp = cp.poses(); i = int(np.abs(sp - pk_releve.convertir(1006.0, "final", "releve")).argmin()); im = cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg")); az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], C[i]); h, w = im.shape[:2]
    I[:384, :384] = cv2.remap(im, ((az / 360 + .5) * w - .5).reshape(384, 384).astype(np.float32), ((.5 - el / 180) * h - .5).reshape(384, 384).astype(np.float32), cv2.INTER_LINEAR)[..., ::-1]; cv2.imwrite(str(TEX / "construction_teintes.jpg"), I[..., ::-1], [1, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    f = REF / "ressources_cc0.json"; J = json.loads(f.read_text(encoding="utf-8")); T = J.setdefault("textures_projet", {}); a = json.loads((cc0 / "assets.json").read_text(encoding="utf-8"))
    for n, role in (("beige_wall_002", "enduits des constructions"), ("stacked_stone_wall", "mur de l'oliveraie"), ("rough_wood", "rondins de la glissière")):
        T[n] = {"role": role, "nom": a[n]["name"], "auteurs": list(a[n]["authors"]), "licence": "CC0 1.0 (domaine public), Poly Haven", "page": f"https://polyhaven.com/a/{n}", "fichiers": {k: f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{n}/{n}_{s}_1k.jpg" for k, s in (("diff", "diff"), ("nor_gl", "nor_gl"))}}
    f.write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def beton(cc0=Path("/home/user/donnees/cc0/murs")):
    """Béton usé de la cunette : grain d'un enduit libre (Poly Haven), joints tous les 3 m, taches de terre, fissures ; teinte mesurée par rapport à l'enrobé : 1,8 fois plus clair en plein soleil (dix photos, PK 4660 à 4890, 29/12/2026)."""
    import cv2
    import roche_lidar as rl
    lin = lambda x: np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4); n = 1024; A = lin(cv2.resize(cv2.imread(str(cc0 / "beige_wall_002_Diffuse.jpg")), (n // 2, n // 2), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255); Y = np.tile(np.log(np.maximum(A @ np.array([.2126, .7152, .0722]), 1e-4)), (2, 2)); Y -= Y.mean()      # noqa: E731
    rng = np.random.default_rng(5); fl = lambda s: (lambda g: g / g.std())(cv2.GaussianBlur(np.tile(rng.normal(size=(n, n)).astype(np.float32), (3, 3)), (0, 0), s)[n:2 * n, n:2 * n]); grain = 0.9 * fl(1.2) + 0.7 * fl(3.0); tache, large = fl(26), fl(90); h = 0.004 * grain + 0.006 * fl(8)      # noqa: E731
    ombre = np.zeros((n, n), np.float32); yy = np.arange(n); x0 = n // 2 + 2.5 * np.cumsum(rng.normal(size=n)) * 0.12; x0 -= np.linspace(0, x0[-1] - x0[0], n); xx = np.arange(n)[None]; ombre = np.maximum(ombre, np.exp(-((xx - x0[:, None]) / 2.2) ** 2))                                              # joint de coulée
    for k in range(3):                                                                                                                                                       # fissures en long et en biais, qui se referment aux bords de l'image
        a = rng.uniform(0, n); y = a + 26 * np.sin(2 * np.pi * (np.arange(n) / n + rng.random())) + 9 * np.sin(2 * np.pi * (3 * np.arange(n) / n + rng.random())) + 3 * np.sin(2 * np.pi * (11 * np.arange(n) / n + rng.random())); d = np.abs((yy[:, None] - y[None] + n / 2) % n - n / 2); part = np.clip(fl(60)[int(a) % n] + 0.4, 0, 1)[None]; ombre = np.maximum(ombre, np.exp(-(d / 1.3) ** 2) * part)
    f = np.exp(0.55 * Y + 0.055 * grain + 0.07 * tache + 0.05 * large - 0.95 * ombre)[..., None]; terre = np.clip(0.30 * np.maximum(large, 0) + 0.20 * np.maximum(tache, 0), 0, 0.45)[..., None]; c = np.asarray(rl.ENROBE) * np.array([1.80, 1.62, 1.56]); I = c * f * (1 - terre) + c * np.array([0.92, 0.76, 0.58]) * f * terre
    cv2.imwrite(str(TEX / "construction_beton.jpg"), (np.clip(rl.srgb(I), 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1], [1, 90]); h = h - 0.012 * ombre + 0.004 * Y; g = 9.0; gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * g, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * g; N = np.dstack([-gx, -gy, np.ones_like(gx)]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    cv2.imwrite(str(TEX / "construction_beton_relief.png"), np.clip(N * 127.5 + 128, 0, 255).astype(np.uint8)[..., ::-1]); print("béton : moyenne sRVB", (rl.srgb(I).mean((0, 1)) * 255).round())


if __name__ == "__main__":
    if "beton" in sys.argv[1:]:
        beton()
    if "batiments" in sys.argv[1:]:
        batiments()
    if "textures" in sys.argv[1:]:
        textures()
    for n, M, a, b in ensembles():
        for k, (p, _, _, t) in M.lots().items():
            print(f"{n:18s} {k:13s} {len(t):6d} triangles  {np.ptp(p, 0).round(2)}  z {p[:, 2].min():.2f} à {p[:, 2].max():.2f}")
