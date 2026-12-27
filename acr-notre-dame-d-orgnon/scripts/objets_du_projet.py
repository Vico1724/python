"""Objets du bord de route fabriqués par le projet, d'après les photos 360° et les vidéos de course (27/12/2026).

    python scripts/objets_du_projet.py planche sortie.jpg      # la planche de texture commune, pour la regarder

Le jeu n'a ni les vrais panneaux de la D480 (DFCI, forêt domaniale, moutons, chutes de pierres), ni ses bornes, ses poteaux de bois,
ses barrières forestières, ni les panneaux « D.E.S. » et « ATTENTION CELLULE » du rallye. Ils sont dessinés ici : un maillage par
modèle, une seule planche de texture (T_GC_Objets) et une seule matière (MI_GC_Objets, matériau simple du jeu).
Repère d'un modèle (glTF du projet, mètres) : X en largeur, Y vers le haut, Z vers l'avant ; la face lisible regarde +Z.
mobilier_releve.py écrit les types et les poses dans mobilier_bord_de_route.json ; 16_paquet_unreal.py appelle declarer().
"""
from __future__ import annotations

import functools
import math
import sys
from pathlib import Path

import numpy as np

UE_DOSSIER = "/Game/Environments/NotreDameDOrgnon/Props/Roadside"
TAILLE, REDUC = 2048, 0.5                          # côté de la planche ; les faces sont dessinées deux fois plus grandes puis réduites
ROUGE, BLANC, NOIR, GRIS, JAUNE, BRUN, VERT = (178, 26, 34), (236, 236, 232), (24, 24, 26), (150, 154, 156), (228, 172, 34), (96, 44, 34), (22, 66, 52)


# --- planche de texture ---------------------------------------------------------------------------------------
def _police(t, gras=True, italique=False, serif=False):
    from PIL import ImageFont
    n = ("LiberationSerif" if serif else "LiberationSans") + {(1, 0): "-Bold", (0, 0): "-Regular", (1, 1): "-BoldItalic", (0, 1): "-Italic"}[(int(gras), int(italique))]
    for d in ("/usr/share/fonts/truetype/liberation/", ""):
        try:
            return ImageFont.truetype(f"{d}{n}.ttf", t)
        except OSError:
            continue
    for f in (("timesbd.ttf" if gras else "times.ttf") if serif else ("arialbi.ttf" if italique else "arialbd.ttf"), "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, t)
        except OSError:
            continue
    return ImageFont.load_default()


def _toile(w, h, c):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), c); return im, ImageDraw.Draw(im)


def _texte(d, xy, t, taille, c, large=None, **k):
    f = _police(taille, **k)
    while large and d.textlength(t, font=f) > large and taille > 10:
        taille -= 2; f = _police(taille, **k)
    d.text(xy, t, fill=c, font=f, anchor="mm")


def _triangle(dessin):
    """Face d'un triangle de danger dans une image 768 x 680 (sommet en haut) ; le maillage découpe les bords."""
    im, d = _toile(768, 680, BLANC); d.polygon([(384, 14), (754, 664), (14, 664)], fill=ROUGE); d.polygon([(384, 118), (664, 612), (104, 612)], fill=BLANC); dessin(d); return im


def _mouton(d):
    d.ellipse([262, 372, 480, 500], fill=NOIR)
    for x, y, r in ((285, 392, 34), (330, 376, 36), (385, 372, 38), (440, 382, 36), (466, 412, 32), (276, 436, 34), (318, 476, 32), (380, 486, 32), (440, 474, 34)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=NOIR)
    d.polygon([(284, 396), (232, 404), (214, 446), (232, 462), (270, 452), (300, 430)], fill=NOIR); d.polygon([(262, 398), (292, 366), (300, 404)], fill=NOIR)
    for x in (300, 334, 414, 446):
        d.rectangle([x - 9, 480, x + 9, 574], fill=NOIR)


def _pierres(d):
    d.polygon([(470, 292), (640, 594), (404, 594), (430, 520), (418, 452), (448, 380)], fill=NOIR); d.rectangle([150, 576, 640, 596], fill=NOIR)
    for x, y, r in ((400, 330, 17), (376, 392, 22), (392, 460, 16), (352, 470, 20), (318, 536, 24), (268, 552, 18), (372, 548, 16), (226, 560, 12)):
        d.polygon([(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0.3, 6.2, 7)], fill=NOIR)


def _exclamation(d):
    d.polygon([(362, 270), (406, 270), (396, 470), (372, 470)], fill=NOIR); d.ellipse([360, 500, 408, 548], fill=NOIR)


def _faces():
    F = {}
    F["mouton"], F["pierres"], F["danger"] = _triangle(_mouton), _triangle(_pierres), _triangle(_exclamation)
    im, d = _toile(768, 680, (206, 200, 184)); d.polygon([(384, 14), (754, 664), (14, 664)], fill=(196, 180, 164)); d.polygon([(384, 118), (664, 612), (104, 612)], fill=(212, 207, 192)); F["efface"] = im        # panneaux décolorés, devenus unis (vus sur les photos)
    im, d = _toile(512, 160, BLANC); d.rectangle([6, 6, 505, 153], outline=NOIR, width=6); _texte(d, (256, 82), "1300 m", 88, NOIR)
    for s in (-1, 1):
        x = 256 + s * 200; d.line([(x, 34), (x, 126)], fill=NOIR, width=9); d.polygon([(x - 18, 56), (x + 18, 56), (x, 24)], fill=NOIR)
    F["p_1300"] = im
    im, d = _toile(320, 200, (208, 202, 186)); d.line([(70, 96), (130, 84), (176, 100), (240, 92)], fill=(44, 44, 48), width=15); F["p_efface"] = im
    im, d = _toile(512, 512, (30, 78, 150)); d.ellipse([4, 4, 507, 507], fill=ROUGE); d.ellipse([62, 62, 449, 449], fill=(30, 78, 150)); d.line([(118, 118), (394, 394)], fill=ROUGE, width=48); d.line([(394, 118), (118, 394)], fill=ROUGE, width=48); F["arret"] = im
    im, d = _toile(512, 512, BLANC); d.ellipse([4, 4, 507, 507], fill=ROUGE); d.ellipse([84, 84, 427, 427], fill=BLANC); F["interdit"] = im
    for n, fond in (("dfci", ROUGE), ("dfci_orange", (214, 66, 34))):
        im, d = _toile(640, 256, BLANC); d.polygon([(14, 14), (508, 14), (590, 128), (508, 242), (14, 242)], fill=fond); _texte(d, (268, 132), "DFCI", 150, BLANC, italique=True); F[n] = im
    im, d = _toile(640, 256, BLANC); d.polygon([(625, 14), (131, 14), (49, 128), (131, 242), (625, 242)], fill=ROUGE); _texte(d, (371, 132), "DFCI", 150, BLANC, italique=True); F["dfci_g"] = im
    im, d = _toile(1024, 440, (200, 196, 186)); d.rectangle([20, 20, 1003, 419], fill=BRUN); _texte(d, (512, 98), "Forêt Communale", 98, BLANC, serif=True, large=900); _texte(d, (512, 196), "de Saint-Zacharie", 98, BLANC, serif=True, large=900); d.rectangle([452, 262, 572, 402], fill=(222, 226, 226)); d.rectangle([466, 274, 558, 390], fill=(58, 122, 158)); d.rectangle([500, 274, 524, 390], fill=(120, 190, 214)); F["communale"] = im
    rng = np.random.default_rng(3)

    def planches(w, h, c, n):
        im, d = _toile(w, h, c)
        for k in range(n):
            y0, y1 = h * k // n, h * (k + 1) // n; t = 1 + rng.uniform(-0.10, 0.10); d.rectangle([0, y0, w, y1 - 5], fill=tuple(int(v * t) for v in c)); d.rectangle([0, y1 - 5, w, y1], fill=(40, 26, 18))
            for _ in range(90):
                x, y = rng.integers(0, w), rng.integers(y0, y1 - 6); d.line([(x, y), (x + int(rng.integers(40, 260)), y + int(rng.integers(-1, 2)))], fill=tuple(int(v * t * rng.uniform(0.78, 1.12)) for v in c), width=1)
        return im, d
    im, d = planches(1024, 780, (124, 74, 46), 4); _texte(d, (512, 100), "Forêt Domaniale", 116, (232, 228, 214), serif=True, large=900); _texte(d, (512, 290), "de la", 104, (232, 228, 214), serif=True); _texte(d, (512, 480), "Sainte Baume", 116, (232, 228, 214), serif=True, large=900); d.ellipse([482, 600, 542, 660], fill=(70, 150, 96)); _texte(d, (512, 710), "Office national des forêts", 46, (150, 200, 150), gras=False); F["domaniale"] = im
    im, d = _toile(1400, 900, (58, 48, 40)); _texte(d, (700, 84), "LE PAS DE PEYRUIS", 92, (214, 206, 190), serif=True); d.rectangle([40, 190, 1360, 800], fill=(226, 224, 208)); d.rectangle([40, 190, 1360, 250], fill=(70, 60, 50)); _texte(d, (700, 220), "FORÊT DOMANIALE DE LA SAINTE-BAUME", 44, (230, 226, 214))
    d.rectangle([70, 280, 660, 770], fill=(206, 214, 180)); d.rectangle([720, 280, 1330, 520], fill=(120, 140, 96)); d.rectangle([720, 700, 1330, 770], fill=(178, 60, 40))
    for _ in range(46):
        a = rng.uniform(0, 1, 8); d.line([(70 + 590 * a[i], 280 + 490 * a[i + 1]) for i in range(0, 8, 2)], fill=tuple(int(v) for v in rng.integers(90, 190, 3)), width=3)
    for k in range(9):
        d.line([(730, 546 + 16 * k), (1300 - 60 * (k % 3), 546 + 16 * k)], fill=(70, 70, 70), width=4)
    F["peyruis"] = im
    im, d = _toile(512, 420, (226, 224, 214)); d.rectangle([8, 8, 503, 411], outline=(120, 60, 50), width=8); _texte(d, (256, 70), "FORÊT DOMANIALE", 46, (120, 40, 36)); [d.line([(50, 120 + 30 * k), (460 - 70 * (k % 3), 120 + 30 * k)], fill=(90, 90, 92), width=7) for k in range(9)]; F["texte"] = im
    im, d = _toile(512, 340, (222, 178, 40)); [d.line([(46, 60 + 42 * k), (466 - 80 * (k % 2), 60 + 42 * k)], fill=(50, 46, 40), width=12) for k in range(6)]; F["texte_jaune"] = im
    im, d = _toile(512, 420, (226, 224, 214)); d.polygon([(16, 18), (496, 14), (498, 232), (330, 246), (150, 236), (14, 244)], fill=(28, 28, 30)); d.line([(70, 320), (180, 300), (300, 322), (420, 304)], fill=(28, 28, 30), width=26); F["noirci"] = im
    for n in range(2, 8):                           # bornes : tête jaune « D480 », corps blanc, flèche et numéro (vu sur la borne 4)
        im, d = _toile(384, 700, (238, 234, 232)); d.rectangle([0, 0, 384, 190], fill=JAUNE); _texte(d, (192, 118), "D480", 116, NOIR, gras=False, large=330); d.polygon([(158, 330), (236, 366), (158, 402)], fill=(90, 88, 92)); _texte(d, (196, 500), str(n), 150, (56, 54, 60), gras=False); F[f"borne{n}"] = im
    im, d = _toile(900, 640, (238, 238, 234)); d.ellipse([290, 14, 610, 334], fill=(196, 24, 32)); _texte(d, (450, 174), "D.E.S.", 104, BLANC); _texte(d, (450, 486), "PK00,000", 176, NOIR, large=820); F["des"] = im
    im, d = _toile(900, 640, (238, 238, 234)); _texte(d, (450, 130), "ATTENTION", 140, (196, 24, 32), large=820); _texte(d, (450, 320), "CELLULE", 160, NOIR, large=820); _texte(d, (450, 520), "PASSAGE INTERDIT", 116, NOIR, large=850); F["cellule"] = im
    for n, s in (("chevron_d", 1), ("chevron_g", -1)):
        im, d = _toile(640, 640, (240, 240, 238))
        for x in (120, 360):
            p = [(x, 60), (x + 110, 60), (x + 270, 320), (x + 110, 580), (x, 580), (x + 160, 320)]; d.polygon([(a if s > 0 else 640 - a, b) for a, b in p], fill=(200, 26, 34))
        F[n] = im
    im, d = _toile(160, 640, (240, 240, 238)); [d.polygon([(0, y), (160, y - 110), (160, y), (0, y + 110)], fill=(200, 26, 34)) for y in range(0, 800, 220)]; F["balise"] = im
    im, d = _toile(256, 256, (236, 126, 20)); d.ellipse([30, 30, 226, 226], fill=(255, 176, 60)); F["feu"] = im
    im, d = _toile(256, 420, (36, 74, 150)); [d.line([(40, 90 + 70 * k), (216, 90 + 70 * k)], fill=(210, 216, 230), width=8) for k in range(4)]; F["plaque_bleue"] = im
    im, d = _toile(900, 330, (238, 190, 40)); _texte(d, (400, 110), "Saint-Zacharie", 84, NOIR, large=640); _texte(d, (400, 226), "La Sainte-Baume", 84, NOIR, large=640); d.polygon([(760, 100), (880, 165), (760, 230)], fill=NOIR); F["rando"] = im

    def matiere(w, h, c, grain, fil=0.0, taches=0.0):
        from PIL import Image
        from scipy.ndimage import gaussian_filter
        n = gaussian_filter(rng.normal(size=(h, w)), 0.8); n /= n.std(); f = gaussian_filter(rng.normal(size=(h, w)), (60, 1.2)); f /= f.std(); t = gaussian_filter(rng.normal(size=(h, w)), 26); t /= t.std(); return Image.fromarray(np.clip(np.array(c, float) * (1 + grain * n + fil * f + taches * t)[..., None], 0, 255).astype(np.uint8))
    F["m_bois"], F["m_bois_brun"], F["m_galva"], F["m_vert"] = matiere(256, 1024, (122, 108, 90), 0.05, 0.13, 0.06), matiere(256, 512, (108, 66, 42), 0.05, 0.12, 0.05), matiere(256, 512, (158, 163, 166), 0.02, 0.02, 0.05), matiere(256, 512, VERT, 0.03, 0.02, 0.09)
    F["m_rouille"], F["m_dos"], F["m_blanc"], F["m_noir"], F["m_brun"] = matiere(256, 512, (118, 66, 42), 0.06, 0.03, 0.14), matiere(512, 512, (156, 158, 158), 0.015, 0.0, 0.04), matiere(256, 256, (226, 226, 222), 0.015, 0.0, 0.03), matiere(256, 256, (34, 34, 36), 0.05, 0.0, 0.06), matiere(256, 512, BRUN, 0.03, 0.02, 0.06)
    F["m_rouge"], F["m_beton"] = matiere(256, 256, (190, 30, 36), 0.02, 0.0, 0.03), matiere(256, 512, (168, 160, 146), 0.05, 0.0, 0.07)
    im = matiere(1400, 700, (52, 62, 54), 0.03, 0.02, 0.12); from PIL import ImageDraw; d = ImageDraw.Draw(im)
    for x, y, c, t in ((220, 300, (190, 200, 206), "SKAE"), (620, 420, (150, 60, 50), "RZO"), (1010, 260, (196, 200, 204), "NEK"), (1240, 460, (120, 150, 190), "OTIS"), (420, 540, (180, 60, 48), "KA2")):
        f = _police(150, italique=True); d.text((x, y), t, font=f, anchor="mm", fill=None, stroke_width=0) if False else d.text((x, y), t, font=f, anchor="mm", fill=(40, 48, 44), stroke_width=7, stroke_fill=c)
    F["citerne"] = im
    return F


@functools.lru_cache(maxsize=1)
def planche():
    """(image, {nom: (u0, v0, u1, v1)}) : rangement par étagères, vieilli d'un voile de poussière."""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    F = {n: im.resize((max(8, round(im.size[0] * REDUC)), max(8, round(im.size[1] * REDUC))), Image.LANCZOS) for n, im in _faces().items()}; B = 4; I = Image.new("RGB", (TAILLE, TAILLE), (120, 120, 118)); R = {}
    ciel = np.zeros(TAILLE, int)                    # ligne d'horizon : chaque face va à la place libre la plus basse
    for n, im in sorted(F.items(), key=lambda a: (-a[1].size[1], a[0])):
        w, h = im.size[0] + 2 * B, im.size[1] + 2 * B; c = np.lib.stride_tricks.sliding_window_view(ciel, w).max(1); x = int(c.argmin()); y = int(c[x])
        if y + h > TAILLE:
            raise SystemExit("planche des objets pleine")
        ciel[x:x + w] = y + h; a = np.pad(np.asarray(im), ((B, B), (B, B), (0, 0)), mode="edge"); I.paste(Image.fromarray(a), (x, y)); R[n] = ((x + B) / TAILLE, (y + B) / TAILLE, (x + w - B) / TAILLE, (y + h - B) / TAILLE)
    bas = int(ciel.max()); A = np.asarray(I)[:bas].astype(np.float32); r = np.random.default_rng(5); s = gaussian_filter(r.normal(size=(bas // 4 + 1, TAILLE // 4)), 7); s = np.kron(s / s.std(), np.ones((4, 4)))[:bas]
    p = np.clip(0.10 + 0.05 * s, 0.02, 0.28)[..., None]; A = A * (1 - p) + np.array([150, 138, 118], np.float32) * p; J = np.asarray(I).copy(); J[:bas] = np.clip(A, 0, 255); return Image.fromarray(J), R


# --- maillages ------------------------------------------------------------------------------------------------
class Piece:
    def __init__(self):
        self.p, self.n, self.uv = [], [], []

    def quad(self, P, face, uv=((0, 1), (1, 1), (1, 0), (0, 0))):
        """Quatre sommets (bas gauche, bas droit, haut droit, haut gauche vus de face)."""
        P = np.asarray(P, float); u0, v0, u1, v1 = planche()[1][face]; n = np.cross(P[1] - P[0], P[2] - P[0]); n /= max(np.linalg.norm(n), 1e-9); U = [(u0 + (u1 - u0) * a, v0 + (v1 - v0) * b) for a, b in uv]
        for k in (0, 1, 2, 0, 2, 3):
            self.p.append(P[k]); self.n.append(n); self.uv.append(U[k])

    def poly(self, XY, z, face, w, h, y0, devant=True):
        """Plaque plane (polygone convexe) à la cote z ; la texture couvre le rectangle w x h posé à y0."""
        u0, v0, u1, v1 = planche()[1][face]; XY = np.asarray(XY, float); n = np.array([0, 0, 1.0 if devant else -1.0])
        for k in range(1, len(XY) - 1):
            for q in ((0, k, k + 1) if devant else (0, k + 1, k)):
                x, y = XY[q]; self.p.append([x, y, z]); self.n.append(n); a = x / w + 0.5; self.uv.append((u0 + (u1 - u0) * (a if devant else 1 - a), v0 + (v1 - v0) * (1 - (y - y0) / h)))

    def plaque(self, XY, face, w, h, y0, z=0.045, ep=0.012, dos="m_dos"):
        XY = np.asarray(XY, float); self.poly(XY, z, face, w, h, y0); self.poly(XY, z - ep, dos, w, h, y0, False)
        for a, b in zip(XY, np.roll(XY, -1, 0)):
            self.quad([[a[0], a[1], z - ep], [b[0], b[1], z - ep], [b[0], b[1], z], [a[0], a[1], z]], "m_dos", ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6)))

    def rect(self, face, w, h, y0, **k):
        self.plaque([(-w / 2, y0), (w / 2, y0), (w / 2, y0 + h), (-w / 2, y0 + h)], face, w, h, y0, **k)

    def tube(self, A, B, r0, r1, mat, cotes=8, rep=1.0, bouts=True):
        """Fût ou tube d'un point à l'autre ; la matière suit la longueur."""
        A, B = np.asarray(A, float), np.asarray(B, float); d = (B - A) / max(np.linalg.norm(B - A), 1e-9); w = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0, 0]); w /= np.linalg.norm(w); v = np.cross(d, w); u0, v0, u1, v1 = planche()[1][mat]; a = np.linspace(0, 2 * np.pi, cotes + 1); C = np.outer(np.cos(a), w) + np.outer(np.sin(a), v)
        for k in range(cotes):
            Q = [A + r0 * C[k], A + r0 * C[k + 1], B + r1 * C[k + 1], B + r1 * C[k]]; N = [C[k], C[k + 1], C[k + 1], C[k]]; U = [(k / cotes, 1), ((k + 1) / cotes, 1), ((k + 1) / cotes, 1 - rep), (k / cotes, 1 - rep)]; q = (0, 1, 2, 0, 2, 3)
            if np.dot(np.cross(Q[1] - Q[0], Q[2] - Q[0]), N[0]) < 0:
                q = (0, 2, 1, 0, 3, 2)
            for j in q:
                self.p.append(Q[j]); self.n.append(N[j]); self.uv.append((u0 + (u1 - u0) * U[j][0], v0 + (v1 - v0) * U[j][1]))
        if bouts:
            for P, r, s in ((A, r0, -1), (B, r1, 1)):
                for k in range(1, cotes - 1):
                    T = [P + r * C[0], P + r * C[k], P + r * C[k + 1]]; T = T if np.dot(np.cross(T[1] - T[0], T[2] - T[0]), d) * s > 0 else T[::-1]
                    for t in T:
                        self.p.append(t); self.n.append(s * d); self.uv.append((u0 + (u1 - u0) * 0.5, v0 + (v1 - v0) * 0.5))

    def boite(self, lo, hi, mat):
        (x0, y0, z0), (x1, y1, z1) = lo, hi; c = lambda x, y, z: [x, y, z]  # noqa: E731
        for Q in ([c(x0, y0, z1), c(x1, y0, z1), c(x1, y1, z1), c(x0, y1, z1)], [c(x1, y0, z0), c(x0, y0, z0), c(x0, y1, z0), c(x1, y1, z0)], [c(x1, y0, z1), c(x1, y0, z0), c(x1, y1, z0), c(x1, y1, z1)],
                  [c(x0, y0, z0), c(x0, y0, z1), c(x0, y1, z1), c(x0, y1, z0)], [c(x0, y1, z1), c(x1, y1, z1), c(x1, y1, z0), c(x0, y1, z0)], [c(x0, y0, z0), c(x1, y0, z0), c(x1, y0, z1), c(x0, y0, z1)]):
            self.quad(Q, mat)

    def fini(self):
        p, n, uv = np.array(self.p), np.array(self.n), np.array(self.uv); return p, n, uv, np.arange(len(p)).reshape(-1, 3)


def _danger(face, bas=1.55, dessous=None, larg=0.90):
    q = Piece(); h = larg * 680 / 768; q.tube((0, -0.3, 0), (0, bas + h * 0.92, 0), 0.030, 0.030, "m_galva", 8); r = 0.035
    XY = [(-larg / 2 + r, bas), (larg / 2 - r, bas), (larg / 2, bas + 0.4 * r), (r * 0.7, bas + h), (-r * 0.7, bas + h), (-larg / 2, bas + 0.4 * r)]; q.plaque(XY, face, larg, h, bas)
    if dessous:
        f, w, hh = dessous; q.rect(f, w, hh, bas - hh - 0.04)
    return q


def _rect_sur_mat(face, w, h, bas, mat="m_galva", mats=1, r=0.03, haut=0.0, xm=0.0):
    q = Piece(); q.rect(face, w, h, bas, z=0.05)
    for x in ((xm,) if mats == 1 else (-w / 2 * 0.72, w / 2 * 0.72)):
        q.tube((x, -0.3, 0), (x, bas + h + haut, 0), r, r, mat, 8)
    return q


def _dfci(face="dfci", bas=1.55, haut=0.10):
    w, h = 0.52, 0.208; q = Piece(); XY = [(-w / 2, bas), (w / 2, bas), (w / 2, bas + h), (-w / 2, bas + h)]; q.plaque(XY, face, w, h, bas, z=0.05); q.tube((0, -0.3, 0), (0, bas + h + haut, 0), 0.030, 0.030, "m_galva", 8)
    return q


def _domaniale():
    q = Piece(); q.rect("domaniale", 1.20, 0.92, 0.35, z=0.04, ep=0.05, dos="m_bois_brun")
    for x in (-0.66, 0.66):
        q.boite((x - 0.06, -0.3, -0.06), (x + 0.06, 1.42, 0.06), "m_bois_brun")
    return q


def _peyruis():
    q = Piece(); q.rect("peyruis", 2.30, 1.48, 0.70, z=0.05, ep=0.08, dos="m_bois_brun")
    for x in (-1.20, 0.0, 1.20):
        q.boite((x - 0.07, -0.3, -0.10), (x + 0.07, 2.35, 0.0), "m_bois_brun")
    return q


def _borne(n):
    """Borne kilométrique : corps blanc de 0,32 x 0,58 x 0,20 m à tête arrondie jaune, sur un court pied de métal."""
    q = Piece(); w, h, e, y0 = 0.32, 0.585, 0.17, 0.10; a = np.linspace(0, np.pi, 13); arc = [(w / 2 * math.cos(t), y0 + h - w / 2 + w / 2 * math.sin(t)) for t in a]; XY = [(-w / 2, y0), (w / 2, y0)] + arc; q.poly(XY, e / 2, f"borne{n}", w, h, y0); q.poly(XY, -e / 2, f"borne{n}", w, h, y0, False)
    for s, t in zip(XY, XY[1:] + XY[:1]):
        haut = min(s[1], t[1]) > y0 + h - w / 2 - 0.01; q.quad([[s[0], s[1], e / 2], [s[0], s[1], -e / 2], [t[0], t[1], -e / 2], [t[0], t[1], e / 2]], f"borne{n}", ((0.05, 0.12),) * 4 if haut else ((0.05, 0.93),) * 4)
    q.tube((0, -0.3, 0), (0, y0 + 0.02, 0), 0.03, 0.03, "m_galva", 6); return q


def _poteau(h=7.2, r0=0.125, r1=0.085, mat="m_bois", plaque=True, tete=True):
    q = Piece(); q.tube((0, -0.4, 0), (0, h, 0), r0, r1, mat, 12)
    if plaque:
        q.boite((-0.05, 1.95, r0 * 0.9), (0.05, 2.12, r0 * 0.9 + 0.008), "plaque_bleue")
    if tete:                                        # attache des câbles
        q.boite((-0.05, h - 0.42, -r1 - 0.05), (0.05, h - 0.34, r1 + 0.05), "m_noir")
    return q


def _barriere(larg=4.2, mat="m_vert", disque=None):
    """Barrière forestière : poteaux, cadre et contrefiches de tube ; la route est devant (+Z)."""
    q = Piece(); r = 0.032
    for x in (-larg / 2, larg / 2):
        q.tube((x, -0.3, 0), (x, 1.12, 0), 0.055, 0.055, mat, 8)
    for y in (0.42, 1.02):
        q.tube((-larg / 2, y, 0), (larg / 2, y, 0), r, r, mat, 8, bouts=False)
    n = max(2, round(larg / 1.05))
    for k in range(1, n):
        x = -larg / 2 + larg * k / n; q.tube((x, 0.42, 0), (x, 1.02, 0), r * 0.8, r * 0.8, mat, 6, bouts=False)
        if k % 2:
            q.tube((x, 1.02, 0), (x + larg / n, 0.42, 0), r * 0.7, r * 0.7, mat, 6, bouts=False)
    if disque:
        a = np.linspace(0, 2 * np.pi, 21)[:-1]; q.plaque([(0.23 * math.cos(t), 0.74 + 0.23 * math.sin(t)) for t in a], disque, 0.46, 0.46, 0.51, z=0.06)
    return q


def _interdit(bas=1.35, mat="m_bois_brun"):
    q = Piece(); a = np.linspace(0, 2 * np.pi, 25)[:-1]; R = 0.32; q.plaque([(R * math.cos(t), bas + R + R * math.sin(t)) for t in a], "interdit", 2 * R, 2 * R, bas, z=0.06); q.tube((0, -0.3, 0), (0, bas + 1.5 * R, 0), 0.04, 0.04, mat, 8); return q


def _citerne():
    """Cuve incendie couchée le long de X : 6,2 m de long, 2,3 m de diamètre, échelle et trou d'homme, tags."""
    q = Piece(); R, L, y = 1.15, 5.4, 1.25; u0, v0, u1, v1 = planche()[1]["citerne"]; n = 28; a = np.linspace(0, 2 * np.pi, n + 1); prof = [(-L / 2 - 0.42, 0.02), (-L / 2 - 0.36, 0.55), (-L / 2 - 0.2, 0.88), (-L / 2, R), (0, R), (L / 2, R), (L / 2 + 0.2, 0.88), (L / 2 + 0.36, 0.55), (L / 2 + 0.42, 0.02)]
    for (x0, r0), (x1, r1) in zip(prof[:-1], prof[1:]):
        for k in range(n):
            P = [np.array([x, y + r * math.cos(t), r * math.sin(t)]) for x, r, t in ((x0, r0, a[k]), (x1, r1, a[k]), (x1, r1, a[k + 1]), (x0, r0, a[k + 1]))]; N = np.cross(P[1] - P[0], P[2] - P[0]); m = np.array([(x0 + x1) / 2 / L * 0.4, math.cos((a[k] + a[k + 1]) / 2), math.sin((a[k] + a[k + 1]) / 2)]); q_ = (0, 1, 2, 0, 2, 3) if N @ m > 0 else (0, 2, 1, 0, 3, 2); U = lambda x, t: (u0 + (u1 - u0) * (0.5 + x / (L + 0.9)), v0 + (v1 - v0) * abs(1 - t / np.pi))  # noqa: E731
            for j in q_:
                x, t = ((x0, a[k]), (x1, a[k]), (x1, a[k + 1]), (x0, a[k + 1]))[j]; q.p.append(P[j]); s = (x1 - x0) and (r0 - r1) / max(x1 - x0, 1e-6); v = np.array([s, math.cos(t), math.sin(t)]); q.n.append(v / np.linalg.norm(v)); q.uv.append(U(x, t))
    q.tube((-0.4, y + R - 0.05, 0), (-0.4, y + R + 0.22, 0), 0.32, 0.32, "m_vert", 14)
    for x in (-1.7, 1.7):
        q.boite((x - 0.15, -0.3, -0.9), (x + 0.15, 0.35, 0.9), "m_beton")
    return q


def _chevalet(face, w=0.70):
    """Chevalet de la chicane : plaque à chevrons posée sur la route, deux pieds."""
    q = Piece(); q.rect(face, w, w, 0.10, z=0.03, ep=0.03, dos="m_blanc")
    for x in (-w / 2 + 0.08, w / 2 - 0.08):
        q.boite((x - 0.02, 0.0, -0.28), (x + 0.02, 0.05, 0.28), "m_blanc"); q.boite((x - 0.02, 0.0, -0.03), (x + 0.02, 0.14, 0.0), "m_blanc")
    return q


def _panneau_au_sol(face, w, h, pied=0.18):
    q = Piece(); q.rect(face, w, h, pied, z=0.02, ep=0.02, dos="m_blanc")
    for x in (-w / 2 + 0.10, w / 2 - 0.10):
        q.tube((x, 0.0, 0.18), (x, pied + 0.12, 0.0), 0.012, 0.012, "m_noir", 5); q.tube((x, 0.0, -0.30), (x, pied + h * 0.8, -0.005), 0.012, 0.012, "m_noir", 5)
    return q


def _cellule(boite="m_noir"):
    """Cellule de chronométrage : petit trépied de 0,65 m et son boîtier."""
    q = Piece()
    for t in (0.5, 2.6, 4.7):
        q.tube((0.26 * math.cos(t), 0.0, 0.26 * math.sin(t)), (0.0, 0.52, 0.0), 0.010, 0.013, "m_galva", 6)
    q.boite((-0.05, 0.50, -0.09), (0.05, 0.64, 0.09), boite); return q


def _feu():
    q = Piece(); q.boite((-0.16, 0.0, -0.16), (0.16, 0.07, 0.16), "m_blanc"); q.tube((0, 0.0, 0), (0, 0.86, 0), 0.025, 0.025, "m_rouge", 8); q.tube((0, 0.95, -0.05), (0, 0.95, 0.05), 0.10, 0.10, "m_noir", 14); a = np.linspace(0, 2 * np.pi, 17)[:-1]; q.poly([(0.085 * math.cos(t), 0.95 + 0.085 * math.sin(t)) for t in a], 0.053, "feu", 0.17, 0.17, 0.865); q.poly([(0.085 * math.cos(t), 0.95 + 0.085 * math.sin(t)) for t in a], -0.053, "feu", 0.17, 0.17, 0.865, False); return q


def _balise():
    q = Piece(); q.boite((-0.14, 0.0, -0.14), (0.14, 0.06, 0.14), "m_noir"); q.rect("balise", 0.17, 0.72, 0.05, z=0.015, ep=0.03, dos="balise"); return q


def _rando():
    q = Piece(); q.boite((-0.05, -0.3, -0.05), (0.05, 1.95, 0.05), "m_bois"); q.boite((-0.052, 1.85, -0.052), (0.052, 1.97, 0.052), "m_blanc")
    q.rect("rando", 0.55, 0.20, 1.50, z=0.07, ep=0.02, dos="m_bois"); return q


def _jambe(h=6.2, portee=2.4):
    """Jambe de force d'un poteau d'angle : même bois, inclinée vers X."""
    q = Piece(); q.tube((portee, -0.4, 0.0), (0.06, h, 0.0), 0.11, 0.08, "m_bois", 10); return q


# nom : (constructeur, description, collision ou None)
_rond = lambda d, h, paroi="PM_WallMetalPole": {"forme": "cylinder", "paroi": paroi, "diametre_m": d, "hauteur_m": h, "enfoui_m": 0.3}  # noqa: E731
_pave = lambda L, l, h, paroi: {"forme": "box", "paroi": paroi, "largeur_m": l, "longueur_m": L, "hauteur_m": h, "enfoui_m": 0.0}  # noqa: E731
MODELES = {
    "DangerMouton": (lambda: _danger("mouton"), "triangle « moutons » (passage de troupeaux), mât galvanisé", True), "DangerPierres": (lambda: _danger("pierres"), "triangle « chutes de pierres »", True),
    "DangerPierres1300": (lambda: _danger("pierres", 1.75, ("p_1300", 0.70, 0.22)), "triangle « chutes de pierres » et panonceau « 1300 m »", True), "DangerEfface": (lambda: _danger("efface", 1.75, ("p_efface", 0.66, 0.40)), "triangle de danger et panonceau entièrement décolorés", True), "DangerEffaceCarre": (lambda: _danger("efface", 1.75, ("p_efface", 0.42, 0.38), 0.80), "triangle de danger décoloré et petit panonceau", True),
    "DFCI": (_dfci, "flèche rouge « DFCI » vers la droite", True), "DFCIGauche": (lambda: _dfci("dfci_g"), "flèche rouge « DFCI » vers la gauche", True),
    "DFCIHaut": (lambda: _dfci(bas=2.10, haut=0.25), "flèche rouge « DFCI » sur haut mât", True), "DFCIOrange": (lambda: _dfci("dfci_orange", 1.45), "plaque orangée « DFCI »", True), "ForetCommunale": (lambda: _rect_sur_mat("communale", 1.35, 0.58, 1.02, "m_brun", 2, 0.03), "panneau brun « Forêt Communale de Saint-Zacharie »", None),
    "ForetDomaniale": (_domaniale, "panneau de bois « Forêt Domaniale de la Sainte Baume »", None), "PasDePeyruis": (_peyruis, "double panneau d'information « Le Pas de Peyruis »", None), "Reglement": (lambda: _rect_sur_mat("texte", 0.50, 0.41, 1.05), "panneau blanc de règlement forestier", None),
    "ReglementHaut": (lambda: _rect_sur_mat("texte", 0.60, 0.49, 1.95), "panneau d'interdiction (risque d'incendie) sur mât", None), "PanneauJaune": (lambda: _rect_sur_mat("texte_jaune", 0.60, 0.40, 1.75), "panneau jaune rectangulaire sur mât", None), "PanneauNoirci": (lambda: _rect_sur_mat("noirci", 0.50, 0.41, 1.25), "panneau blanc couvert de peinture noire", None),
    "Interdit": (_interdit, "disque « circulation interdite » sur piquet de bois", None), "Randonnee": (_rando, "poteau de randonnée à flèche jaune", None), **{f"Borne{n}": ((lambda n=n: _borne(n)), f"borne kilométrique D480 n° {n}", None) for n in range(2, 8)},
    "PoteauBois": (_poteau, "poteau de bois gris-brun de 7,2 m, plaque bleue (ligne téléphonique)", _rond(0.25, 3.5, "PM_WallWoodPole")), "PoteauGris": (lambda: _poteau(7.2, 0.105, 0.075, "m_galva"), "poteau métallique gris de 7,2 m", _rond(0.21, 3.5)), "JambeDeForce": (_jambe, "jambe de force d'un poteau de bois", None),
    "BarriereForestiere": (_barriere, "barrière forestière verte", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")), "BarriereInterdite": (lambda: _barriere(disque="interdit"), "barrière forestière verte, disque « circulation interdite »", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")),
    "BarriereDFCI": (lambda: _barriere(disque="arret"), "barrière DFCI verte, disque « arrêt interdit »", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")), "BarriereRouillee": (lambda: _barriere(4.2, "m_rouille"), "barrière de fer rouillé", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")),
    "Citerne": (_citerne, "cuve incendie verte couchée, taguée", _pave(6.2, 2.3, 2.4, "PM_WallMetalBigObject")), "PanneauDES": (lambda: _panneau_au_sol("des", 0.90, 0.64), "panneau de départ « D.E.S. PK00,000 »", None), "PanneauCellule": (lambda: _panneau_au_sol("cellule", 0.90, 0.64), "panneau « ATTENTION CELLULE PASSAGE INTERDIT »", None),
    "Cellule": (_cellule, "cellule de chronométrage sur petit trépied", None), "ChevaletDroite": (lambda: _chevalet("chevron_d"), "chevalet de chicane, chevrons vers la droite", _pave(0.7, 0.3, 0.7, "PM_WallPlasticBarrier")), "ChevaletGauche": (lambda: _chevalet("chevron_g"), "chevalet de chicane, chevrons vers la gauche", _pave(0.7, 0.3, 0.7, "PM_WallPlasticBarrier")),
    "FeuOrange": (_feu, "feu orange sur piquet rouge à pied blanc", None), "Balise": (_balise, "balise blanche à bandes rouges", None),
}
CABLE = {"PoteauBois": {"hauteur_m": 6.82, "ecarts_m": [-0.10, 0.0, 0.10]}, "PoteauGris": {"hauteur_m": 6.82, "ecarts_m": [-0.10, 0.0, 0.10]}}


def nom_ue(n):
    return f"SM_NotreDameDOrgnon{n}"


@functools.lru_cache(maxsize=None)
def maillage(n):
    return MODELES[n][0]().fini()


def types():
    """Entrées « types » de mobilier_bord_de_route.json, une par modèle (clé « projet_<nom> »)."""
    T = {}
    for n, (_, desc, col) in MODELES.items():
        p = maillage(n)[0]; b = {"min": [int(round(100 * v)) for v in (p[:, 0].min(), p[:, 2].min(), p[:, 1].min())], "max": [int(round(100 * v)) for v in (p[:, 0].max(), p[:, 2].max(), p[:, 1].max())]}
        c = _rond(0.10, 2.2) if col is True else col; T[f"projet_{n}"] = {"maillage_jeu": f"{UE_DOSSIER}/{nom_ue(n)}", "maillage_du_projet": True, "description": desc + " (scripts/objets_du_projet.py)", "lacet_relatif_deg": 90, "enfoncement_m": 0.0, "bornes_cm": b, **({"collision": c} if c else {}), **({"cable": CABLE[n]} if n in CABLE else {})}
    return T


def declarer(P, m16, noms=None):
    """Texture, matière et maillages des modèles employés (jamais posés seuls : modèles d'instances)."""
    noms = sorted(MODELES) if noms is None else sorted(set(noms) & set(MODELES)); T, essais = f"{m16.UE}/Shared/Textures", ["complet"]
    if not noms:
        return
    im, _ = planche(); P.texture("T_GC_Objets", "commun", T, im, essais, qualite=92)
    if "T_GC_ORM_R200M000" not in P.vus:
        P.texture("T_GC_ORM_R200M000", "commun", T, m16.image_unie((255, 200, 0)), essais)
    P.materiau("MI_GC_Objets", f"{m16.UE}/Shared/Materials", {"couleur": "T_GC_Objets", "orm": "T_GC_ORM_R200M000"}, essais, note="panneaux, bornes, poteaux et barrières du projet, dessinés d'après les photos 360° et les vidéos")
    for n in noms:
        p, nr, uv, tri = maillage(n); e = P.maillage(nom_ue(n), "objets", UE_DOSSIER, p, nr, uv, tri, "MI_GC_Objets", essais, extra={"modele_d_instances": True}); e["acteur"] = None


if __name__ == "__main__":
    if sys.argv[1:2] == ["planche"]:
        planche()[0].save(sys.argv[2], quality=88)
    for n in MODELES:
        p = maillage(n)[0]; print(f"{n:20s} {len(p) // 3:5d} triangles  {np.ptp(p, 0).round(2)}")
