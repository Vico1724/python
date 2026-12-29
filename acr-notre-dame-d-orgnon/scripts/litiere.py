"""Liseré du bord de l'enrobé : aiguilles de pin, feuilles mortes, gravier et terre, comme sur les photos 360° (27/12/2026).

    python scripts/litiere.py planche      (dans le cloud : refait les deux images de data/reference/textures_projet/)

Demande du directeur : « bords irréguliers couverts d'aiguilles de pin et de terre rouge ». Le bord du modèle est une ligne nette. Une bande de
sol découpée tous les 25 cm avait donné un zigzag en jeu (essai du 13/11/2026) : ici, de petites plaques minces au contour fin (2,5 cm), posées
bout à bout sur l'enrobé, 5 mm au-dessus, avec quelques feuilles, amas et cailloux détachés. Leur sorte et leur densité viennent du relevé photo
par photo (data/reference/releve_bords). Aucune collision : la physique de la route n'en sait rien.
Images : feuilles, gravier et terre de Poly Haven (CC0 : forest_leaves_04, gravel_ground_01, forrest_ground_03) ramenées aux teintes mesurées sur
les photos (teinte_du_bord.py) ; aiguilles dessinées ici.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "data" / "reference" / "textures_projet"
BRUTES = Path("/home/user/donnees/cc0/sols")
PX, COTE_M = 1024, 1.5                                 # chaque quart de l'image : 1 024 pixels pour 1,50 m
QUART = {"feuilles": (0, 0), "aiguilles": (1, 0), "gravier": (0, 1), "terre": (1, 1)}
# teintes voulues (lumière linéaire) : rapport sol / enrobé mesuré x enrobé gris moyen (0,214 ; 0,204 ; 0,187) ; éclaircies d'un sixième et moins orangées
# le 28/12, avec plus de contraste, après mesure sur huit panoramas (photo / rendu, outils/teintes_des_vues.py : 1,4 à 1,8 fois trop sombres)
TEINTE = {"feuilles": (0.288, 0.214, 0.150), "aiguilles": (0.276, 0.202, 0.139), "gravier": (0.318, 0.273, 0.220), "terre": (0.280, 0.202, 0.144)}          # encore un sixième plus clair après r8
CONTRASTE = 1.35
# Largeur d'enrobé couverte, m : trois tailles de plaque. Le bord du modèle est à 20 cm au-delà de l'enrobé VISIBLE sur les photos (bords_chaussee.RECOUVERT) ;
# jusqu'au 29/12 les plaques n'en couvraient que 11 cm en moyenne, et pas partout : la route paraissait 25 cm trop large.
TAILLES = {"Etroit": (0.01, 0.20), "Moyen": (0.10, 0.32), "Large": (0.25, 0.51)}
MODELES = {f"{n}{t}{v}": (g, 100 * k + 10 * i + j, t) for k, (g, n) in enumerate((("feuilles", "LisereFeuilles"), ("aiguilles", "LisereAiguilles"), ("gravier", "LisereGravier"), ("terre", "LisereTerre"))) for i, t in enumerate(TAILLES) for j, v in enumerate("ABC")}
DEMI_LONG = 0.70
# part du bord garnie, par sorte de sol au premier mètre : (sorte de plaque, part, part ajoutée sous un couvert complet)
SELON_LE_SOL = {"feuilles_mortes": ("feuilles", 0.92, 0.08), "aiguilles": ("aiguilles", 0.95, 0.05), "gravier_clair": ("gravier", 0.62, 0.0), "terre_rouge": ("terre", 0.75, 0.0), "terre_brune": ("terre", 0.65, 0.0),
                "herbe_seche": ("litiere", 0.22, 0.50), "herbe_verte": ("litiere", 0.12, 0.35), "beton": ("litiere", 0.08, 0.20), "roche": ("gravier", 0.35, 0.0)}
PAS_M, DESSUS_M = 1.05, 0.004
DISPARITION_CM = [6000, 9000]


# --- images ----------------------------------------------------------------------------------------------------
def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srvb(c):
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def _aiguilles():
    """Tapis d'aiguilles de pin d'Alep (deux par deux, 6 à 10 cm, 1 à 1,5 mm) : couleur (RVB 0-1) et relief."""
    import cv2
    rng = np.random.default_rng(8); n = 2 * PX; mm = COTE_M * 1000 / n; im = np.full((n, n, 3), (0.20, 0.145, 0.10), np.float32); h = np.zeros((n, n), np.float32)
    tons = np.array([(0.56, 0.38, 0.22), (0.50, 0.33, 0.19), (0.62, 0.45, 0.28), (0.46, 0.36, 0.26), (0.40, 0.27, 0.17), (0.66, 0.52, 0.36)], np.float32)
    for k in range(15000):
        c = rng.uniform(-60, n + 60, 2); a = rng.uniform(0, 2 * math.pi); L = rng.uniform(60, 100) / mm; ton = tons[rng.integers(len(tons))] * rng.uniform(0.75, 1.2) * (0.55 + 0.45 * k / 15000); haut = 0.35 + 0.65 * k / 15000
        for da in (-rng.uniform(0.04, 0.16), rng.uniform(0.04, 0.16)):
            s = np.linspace(0, 1, 7)[:, None]; courbe = rng.uniform(-0.25, 0.25); b = a + da + courbe * s; p = c + np.cumsum(np.hstack([np.cos(b), np.sin(b)]) * L / 6, 0); q = np.round(p * 8).astype(np.int32)[None]
            cv2.polylines(im, np.round((p + 1.5) * 8).astype(np.int32)[None], False, tuple(float(x) for x in ton * 0.35), 3, cv2.LINE_AA, 3); cv2.polylines(im, q, False, tuple(float(x) for x in ton), 2, cv2.LINE_AA, 3); cv2.polylines(h, q, False, haut, 2, cv2.LINE_AA, 3)
    f = lambda x: cv2.resize(x, (PX, PX), interpolation=cv2.INTER_AREA)                                  # noqa: E731
    h = f(cv2.GaussianBlur(h, (0, 0), 0.8)); gy, gx = np.gradient(h * 5.0); N = np.dstack([-gx, -gy, np.ones_like(h)]); return f(im), N / np.linalg.norm(N, axis=2, keepdims=True)


def planche():
    """(couleur, relief DirectX) : images PIL de 2 048 pixels. Dans le cloud : les images libres d'origine sont hors du dépôt."""
    import cv2
    from PIL import Image
    C, R = np.zeros((2 * PX, 2 * PX, 3), np.float32), np.zeros((2 * PX, 2 * PX, 3), np.float32)
    for g, (i, j) in QUART.items():
        if g == "aiguilles":
            c, N = _aiguilles()
        else:
            n = {"feuilles": "forest_leaves_04", "gravier": "gravel_ground_01", "terre": "forrest_ground_03"}[g]; c = cv2.imread(str(BRUTES / f"{n}_2k.jpg"))[..., ::-1] / 255.0; N = cv2.imread(str(BRUTES / f"{n}_nor_2k.jpg"))[..., ::-1] / 127.5 - 1.0; N[..., 1] *= -1          # OpenGL -> DirectX
            c, N = (cv2.resize(x, (PX, PX), interpolation=cv2.INTER_AREA) if g == "feuilles" else x[300:300 + PX, 300:300 + PX] for x in (c, N)); N = N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6)
        l = _lin(np.clip(c, 0, 1)); m = l.mean((0, 1)); v = np.array(TEINTE[g]); gris = l @ np.array([0.2126, 0.7152, 0.0722]); l = l * (v / m) * 0.8 + (gris / gris.mean())[..., None] * v * 0.2; k = np.clip(l / v, 1e-3, None) ** CONTRASTE; l = v * k / k.mean((0, 1))
        C[j * PX:(j + 1) * PX, i * PX:(i + 1) * PX] = _srvb(np.clip(l, 0, 1)); R[j * PX:(j + 1) * PX, i * PX:(i + 1) * PX] = N
    return Image.fromarray((np.clip(C, 0, 1) * 255 + 0.5).astype(np.uint8)), Image.fromarray(np.clip((R * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8))


# --- formes ----------------------------------------------------------------------------------------------------
def _bruit(x, periode, rng):
    k = int(np.ptp(x) / periode) + 4; v = rng.uniform(-1, 1, k); u = (x - x.min()) / periode; i = u.astype(int); f = u - i; f = f * f * (3 - 2 * f); return v[i] * (1 - f) + v[i + 1] * f


@lru_cache(maxsize=None)
def forme(nom):
    """(positions glTF, normales, UV, triangles) : x le long de la route, y en haut, z vers l'extérieur (0 au bord de l'enrobé)."""
    import shapely
    from scipy.spatial import Delaunay
    genre, graine, taille = MODELES[nom]; rng = np.random.default_rng(4100 + graine); w0, w1 = TAILLES[taille]; x = np.arange(-DEMI_LONG, DEMI_LONG + 1e-6, 0.025); V, T, U, d = [], [], [], 0
    b = 0.45 * _bruit(x, 0.45, rng) + 0.28 * _bruit(x, 0.18, rng) + 0.22 * _bruit(x, 0.07, rng) + 0.18 * rng.uniform(-1, 1, len(x)); w = (w0 + (w1 - w0) * np.clip(0.5 + 0.62 * b, 0, 1)) * np.clip((DEMI_LONG - np.abs(x)) * 3.2, 0.02, 1.0) ** 0.8; ext = 0.07 + 0.025 * _bruit(x, 0.12, rng)
    o = np.array([rng.uniform(0.02, 0.08), rng.uniform(0.40 if taille != "Large" else 0.56, 0.80 if taille != "Large" else 0.86)]); i, j = QUART[genre]

    def uv(P, decal=(0.0, 0.0)):
        u = np.clip((P[:, 0] + DEMI_LONG) / COTE_M + o[0] + decal[0], 0.01, 0.99); v = np.clip(P[:, 1] / COTE_M + o[1] + decal[1], 0.01, 0.99); return np.column_stack([(i + u) / 2, (j + v) / 2])
    # corps : contour fin, un peu bombé
    C = np.vstack([np.column_stack([x, -w]), np.column_stack([x[::-2], ext[::-2]])]); poly = shapely.Polygon(C).buffer(0); g = np.stack(np.meshgrid(np.arange(-DEMI_LONG, DEMI_LONG, 0.075), np.arange(-0.56, 0.12, 0.06)), -1).reshape(-1, 2); g += rng.uniform(-0.02, 0.02, g.shape)
    g = g[shapely.contains_xy(poly.buffer(-0.018), g[:, 0], g[:, 1])]; P = np.vstack([C, g]); t = Delaunay(P).simplices; m = P[t].mean(1); t = t[shapely.contains_xy(poly, m[:, 0], m[:, 1])]; bord = shapely.distance(shapely.boundary(poly), shapely.points(P)); z = 0.001 + np.clip(bord / 0.06, 0, 1) * rng.uniform(0.004, 0.011, len(P))
    V.append(np.column_stack([P, z])); T.append(t); U.append(uv(P)); d += len(P)
    # amas détachés, de plus en plus rares vers le milieu de la route
    for _ in range({"feuilles": 15, "aiguilles": 18, "gravier": 8, "terre": 11}[genre]):                     # petits et serrés contre la bande : de 5 à 20 cm, on les prenait pour des feuilles géantes (vue du PK 136)
        a = rng.uniform(-0.64, 0.64); c = np.array([a, -np.interp(a, x, w) - 0.008 - 0.24 * rng.random() ** 2.4]); r = rng.uniform(0.006, 0.021) * (1 + 0.45 * rng.uniform(-1, 1, 9)); th = np.linspace(0, 2 * math.pi, 10)[:-1]; e = rng.uniform(1.0, 1.8); ro = rng.uniform(0, math.pi)
        q = np.column_stack([r * e * np.cos(th), r * np.sin(th)]) @ np.array([[math.cos(ro), math.sin(ro)], [-math.sin(ro), math.cos(ro)]]) + c; P = np.vstack([q, c]); V.append(np.column_stack([P, np.r_[np.full(9, 0.001), 0.006]])); T.append(d + np.array([[k, (k + 1) % 9, 9] for k in range(9)])); U.append(uv(P)); d += 10
    if genre == "gravier":                             # cailloux
        for _ in range(26):
            a = rng.uniform(-0.65, 0.65); c = np.array([a, -np.interp(a, x, w) * rng.uniform(0.3, 1.0) - 0.28 * rng.random() ** 2.2]); r = rng.uniform(0.006, 0.017); ro = rng.uniform(0, 2 * math.pi); th = ro + np.arange(4) * math.pi / 2 + rng.uniform(-0.3, 0.3, 4); q = np.column_stack([c[0] + r * np.cos(th) * 1.3, c[1] + r * np.sin(th)])
            P = np.vstack([q, c]); V.append(np.column_stack([P, np.r_[np.full(4, 0.0015), 1.1 * r]])); T.append(d + np.array([[k, (k + 1) % 4, 4] for k in range(4)])); U.append(uv(P)); d += 5
    elif genre != "terre":                             # feuilles seules : quatre coins, un peu relevées
        for _ in range(16 if genre == "feuilles" else 5):
            a = rng.uniform(-0.68, 0.68); c = np.array([a, -np.interp(a, x, w) - 0.02 - 0.55 * rng.random() ** 1.7]); L, l = rng.uniform(0.022, 0.036), rng.uniform(0.011, 0.019); ro = rng.uniform(0, 2 * math.pi); R = np.array([[math.cos(ro), math.sin(ro)], [-math.sin(ro), math.cos(ro)]]); q = np.array([[-L, 0], [0.1 * L, l], [L, 0], [-0.1 * L, -l]])
            P = q @ R + c; V.append(np.column_stack([P, rng.uniform(0.002, 0.013, 4)])); T.append(d + np.array([[0, 1, 2], [0, 2, 3]])); u = rng.uniform(0.05, 0.92, 2); U.append(np.column_stack([(QUART["feuilles"][0] + u[0] + (q[:, 0] + L) / COTE_M) / 2, (QUART["feuilles"][1] + u[1] + (q[:, 1] + l) / COTE_M) / 2])); d += 4
    V, U, T = np.vstack(V), np.vstack(U), np.vstack(T); G = V[:, [0, 2, 1]]; n = np.cross(G[T[:, 1]] - G[T[:, 0]], G[T[:, 2]] - G[T[:, 0]]); r = n[:, 1] < 0; T[r] = T[r][:, [0, 2, 1]]; n[r] *= -1
    N = np.zeros_like(G); [np.add.at(N, T[:, k], n) for k in range(3)]; N += np.array([0, 1e-7, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True); return G.astype(np.float32), N.astype(np.float32), U.astype(np.float32), T.astype(np.int32)


# --- pose --------------------------------------------------------------------------------------------------------
def au_pied_des_murs():
    """[(côté, PK de début, PK de fin)] des murs des ponts : 30 à 60 cm d'aiguilles et de feuilles s'y accumulent (photos aux PK 112 à 131 et 1905)."""
    J = json.loads((ROOT / "data" / "reference" / "ponts.json").read_text(encoding="utf-8")); out = []
    for e in J["murs"]:
        if e["pont"] != "Peyruis":                                                  # troisième pont : garde-corps à claire-voie, rien ne s'y arrête
            pk = pk_releve.convertir(np.array([e["points"]["pk"][0], e["points"]["pk"][-1]], float), "releve", "final"); out.append((e["cote"][0], float(pk[0]), float(pk[1])))
    return out


def sans_plaque(s, c):
    """Vrai là où le bord reste net : devant une aire de gravier clair (l'enrobé y finit par une bande sombre) et devant la cunette en béton."""
    import constructions
    import plantes_du_bord as pb
    import regles_arbres
    import shapely
    pk, L = pb.bords(); B = L["gauche" if c == "g" else "droite"]; sg = np.full(len(s), -1.0 if c == "g" else 1.0); xy = np.column_stack([np.interp(s, pk, B[:, j]) for j in (0, 1)]) + 0.8 * pb.vers_l_exterieur(s, sg)
    U = shapely.union_all([p for p, _ in regles_arbres.emprises_degagees(ROOT)]); shapely.prepare(U); r = shapely.contains_xy(U, xy[:, 0], xy[:, 1])
    for cote, a, b, _ in constructions.cunettes():
        r |= (cote == c) & (s > a) & (s < b)
    return r


def couvert_reel(s, c):
    """Largeur d'enrobé cachée par la terre et les feuilles au PK final `s` : du bord du modèle au bord VISIBLE lu sur les photos (bords_mesures.csv), m."""
    import bords_mesures
    import plantes_du_bord as pb
    from scipy.ndimage import median_filter
    B = bords_mesures.lire(); cote, k, sg = ("gauche", 0, -1.0) if c == "g" else ("droite", 1, 1.0); pk, t = pk_releve.reperer(np.asarray(B[cote]), "final"); ok = np.abs(t) < 12; o = np.argsort(pk[ok]); vis = (sg * t - np.asarray(B["recouvert"], float)[:, k])[ok][o]
    pf, L = pb.bords(); e = sg * np.array(pk_releve.reperer(L[cote][:, :2], "final")[1]); return np.interp(s, pf, e) - np.interp(s, pk[ok][o], median_filter(vis, 3, mode="nearest"))


SOL_NU = {"gravier_clair": "gravier", "terre_rouge": "terre", "terre_brune": "terre", "herbe_seche": "terre", "herbe_verte": "terre", "beton": "gravier", "roche": "gravier"}


def places(pk0, pk1):
    """[(modèle, pk, côté, échelle, angle)] le long des deux bords, tirés au sort (graine fixe) : la sorte selon le relevé des photos, la largeur selon l'enrobé réellement caché."""
    import bords_lus
    B = bords_lus.Bords(); rng = np.random.default_rng(1307); noms = {(g, t): [m for m, (h, _, u) in MODELES.items() if (h, u) == (g, t)] for g in QUART for t in TAILLES}; milieu = {t: 0.5 * (a + b) for t, (a, b) in TAILLES.items()}; L = []
    for c, cote in (("g", "gauche"), ("d", "droite")):
        s = np.arange(pk0 + 1.0, pk1 - 1.0, PAS_M); s = s + rng.uniform(-0.18, 0.18, len(s)); i = B.rang(s + rng.normal(0, 3.0, len(s))); sol, couvert, pins = (B.t[c][k][i] for k in ("sol", "couvert", "pins")); u = rng.random((len(s), 4)); net = sans_plaque(s, c); mur = np.zeros(len(s), bool); cache = couvert_reel(s, c)
        for cc, a, b in au_pied_des_murs():
            mur |= (cc == c) & (s > a) & (s < b)
        for k in range(len(s)):
            if net[k] or cache[k] < 0.03:
                continue
            g, p, q = SELON_LE_SOL.get(sol[k], ("litiere", 0.2, 0.4))
            if mur[k]:
                g = "aiguilles" if u[k, 0] < 0.55 else "feuilles"
            elif u[k, 0] > p + q * couvert[k]:
                g = "litiere" if u[k, 1] <= 0.30 * couvert[k] else SOL_NU.get(sol[k], "terre")
            if g == "litiere":
                g = "aiguilles" if u[k, 2] < pins[k] else "feuilles"
            elif g in ("gravier", "terre") and u[k, 1] < 0.22 * couvert[k]:
                g = "aiguilles" if u[k, 2] < pins[k] else "feuilles"
            v = float(np.clip(cache[k], 0.05, 0.62)); t = min(milieu, key=lambda n: abs(np.clip(v / milieu[n], 0.8, 1.3) * milieu[n] - v)); ech = float(np.clip(v / milieu[t], 0.8, 1.3 if v < 0.5 else 1.6)) * float(rng.uniform(0.93, 1.07)); m = noms[g, t]
            L.append((m[int(u[k, 3] * len(m))], float(s[k]), cote, ech, float(rng.uniform(-3.0, 3.0))))
            if mur[k]:                                                              # au pied des murs, une seconde plaque ferme les vides
                L.append((m[int(rng.integers(len(m)))], float(s[k] + rng.uniform(-0.5, 0.5)), cote, ech * float(rng.uniform(0.8, 1.0)), float(rng.uniform(-3.0, 3.0))))
    return L


def poser(P, m16, ref, ch):
    """Déclare l'image, la matière et les plaques, puis écrit une table d'instances par plaque. Renvoie {groupe : nombre}."""
    import constructions
    from PIL import Image
    T, essais = f"{m16.UE}/Shared/Textures", ["complet"]; P.texture("T_GC_Litiere", "commun", T, Image.open(IMAGES / "litiere_couleur.jpg").convert("RGB"), essais, qualite=92); P.texture("T_GC_LitiereRelief", "commun", T, constructions.relief_propre(Image.open(IMAGES / "litiere_relief.jpg")), essais, relief=True)
    if "T_GC_ORM_R200M000" not in P.vus:
        P.texture("T_GC_ORM_R200M000", "commun", T, m16.image_unie((255, 200, 0)), essais)
    P.materiau("MI_GC_Litiere", f"{m16.UE}/Shared/Materials", {"couleur": "T_GC_Litiere", "orm": "T_GC_ORM_R200M000", "relief": "T_GC_LitiereRelief"}, essais, note="aiguilles, feuilles, gravier et terre du bord de l'enrobé (litiere.py)")
    route = m16._Bande(ch); L = places(float(ch["pk"][0]), float(ch["pk"][-1])); vu = lambda v: np.array([v[0], -v[1], v[2]]); G, bilan = {}, {}                                                 # noqa: E731
    for nom in sorted({x[0] for x in L}):
        V, N, U, F = forme(nom); e = P.maillage(f"SM_{m16.NOM}{nom}", "litiere", f"{m16.UE}/Props/Roadside", V, N, U, F, "MI_GC_Litiere", essais, extra={"modele_d_instances": True}); e["acteur"] = None; ue = m16.Axes.ue(V); lo, hi = ue.min(0), ue.max(0)
        G[nom] = (e["chemin_ue"], np.round(np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])), [])
    for nom, s, cote, ech, angle in L:
        sg = 1.0 if cote == "droite" else -1.0; demi = float(route.demi(s, cote)[0]); p, n, t = (a[0] for a in route.point(s, sg * demi)); a = math.radians(angle); y = np.cross(t, n) * sg; x = sg * t; x, y = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
        x = x - (x @ n) * n; x /= np.linalg.norm(x); y = y - (y @ n) * n - (y @ x) * x; y /= np.linalg.norm(y); X, Y, Z = vu(x), vu(y), vu(n); rot = m16._rotateur_ue(X, Y, Z)
        if max(float(np.abs(a_ - b_).max()) for a_, b_ in zip(m16._axes_ue(*rot), (X, Y, Z))) > 1e-6:
            raise SystemExit(f"litière : rotateur faux au PK {s:.0f} {cote}")
        chemin, piv, lot = G[nom]; q = 100.0 * np.array([p[0] - ref["x0"], ref["y0"] - p[1], p[2] - ref["z0"]]) + 100 * DESSUS_M * Z + ech * (piv[0] * X + piv[1] * Y + piv[2] * Z)
        lot.append([len(lot), *(f"{v:.1f}" for v in q), f"{rot[1]:.2f}", "1.00", f"{s:.0f}", f"{ech:.3f}", f"{rot[0]:.2f}", f"{rot[2]:.2f}"])
    for nom, (chemin, _, lot) in sorted(G.items()):
        f = Path("instances") / "litiere" / f"SM_{m16.NOM}{nom}.csv"; (P.sortie / f).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"]); w.writerows(lot)
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Litiere_{nom}", "maillage_jeu": chemin, "present_au_catalogue": False, "fichier": f.as_posix(), "nombre": len(lot), "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                      "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel", "distances_de_disparition_cm": DISPARITION_CM, "ombre_dynamique": False, "retirees_sur_chaussee": 0, "essais": essais}); bilan[e["nom"]] = len(lot)
    print(f"  liseré du bord de l'enrobé : {sum(bilan.values())} plaques, {len(bilan)} modèles"); return bilan


if __name__ == "__main__":
    if sys.argv[1:2] == ["planche"]:
        c, r = planche(); c.save(IMAGES / "litiere_couleur.jpg", quality=92); r.save(IMAGES / "litiere_relief.jpg", quality=93, subsampling=0); print("images écrites")
    import collections
    print({m: (len(forme(m)[0]), len(forme(m)[3])) for m in MODELES}); L = places(-125, 6160); print(len(L), collections.Counter(MODELES[x[0]][0] for x in L))
