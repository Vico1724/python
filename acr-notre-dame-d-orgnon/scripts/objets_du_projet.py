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


def _tasse(im, xy, t, larg, haut, c, serif=True):
    """Texte ajusté à une largeur et une hauteur données (lettres étroites des panneaux du rallye)."""
    from PIL import Image, ImageDraw
    f = _police(200, serif=serif); x0, y0, x1, y1 = ImageDraw.Draw(im).textbbox((0, 0), t, font=f); m = Image.new("L", (x1 - x0, y1 - y0), 0); ImageDraw.Draw(m).text((-x0, -y0), t, fill=255, font=f); m = m.resize((larg, haut), Image.LANCZOS); im.paste(Image.new("RGB", m.size, c), (int(xy[0] - larg / 2), int(xy[1] - haut / 2)), m)


def _eclair(d, cx, cy, s, c, w):
    """Éclair en Z des panneaux de point radio."""
    d.line([(cx + 0.55 * s, cy - 0.62 * s), (cx - 0.50 * s, cy - 0.10 * s), (cx + 0.50 * s, cy + 0.12 * s), (cx - 0.42 * s, cy + 0.66 * s)], fill=c, width=w, joint="curve"); d.polygon([(cx - 0.60 * s, cy + 0.80 * s), (cx - 0.12 * s, cy + 0.66 * s), (cx - 0.50 * s, cy + 0.36 * s)], fill=c)


def _glissante(d, c=NOIR):
    d.polygon([(330, 330), (424, 306), (470, 340), (480, 392), (338, 428), (300, 392)], fill=c)
    for x0, y0 in ((318, 452), (424, 424)):
        d.line([(x0 + 14 * math.sin(a / 2), y0 + a * 12) for a in range(12)], fill=c, width=16)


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
    im, d = _toile(768, 680, (212, 207, 194)); d.polygon([(384, 14), (754, 664), (14, 664)], fill=(204, 156, 142)); d.polygon([(384, 118), (664, 612), (104, 612)], fill=(216, 212, 198)); _glissante(d, (150, 146, 140)); F["efface"] = im        # « chaussée glissante », rouge et noir passés (photos ; lisible aux phares sur la vidéo)
    im, d = _toile(512, 160, BLANC); d.rectangle([6, 6, 505, 153], outline=NOIR, width=6); _texte(d, (256, 82), "1300 m", 88, NOIR)
    for s in (-1, 1):
        x = 256 + s * 200; d.line([(x, 34), (x, 126)], fill=NOIR, width=9); d.polygon([(x - 18, 56), (x + 18, 56), (x, 24)], fill=NOIR)
    F["p_1300"] = im
    im, d = _toile(320, 200, (212, 207, 194)); d.rectangle([5, 5, 314, 194], outline=(168, 162, 152), width=4); _texte(d, (160, 66), "VERGLAS", 54, (146, 142, 136), large=270); _texte(d, (160, 134), "FRÉQUENT", 54, (146, 142, 136), large=270); F["p_efface"] = im
    for n, fond, disque, trait in (("radio_jaune", BLANC, (244, 200, 20), NOIR), ("radio_bleu", BLANC, (34, 92, 186), (20, 26, 40))):
        im, d = _toile(512, 512, fond); d.ellipse([44, 44, 468, 468], fill=disque); _eclair(d, 256, 250, 150, trait, 30); F[n] = im
    im, d = _toile(512, 512, BLANC); d.ellipse([44, 44, 468, 468], fill=(196, 28, 34)); d.ellipse([84, 84, 428, 428], fill=(228, 226, 220)); _eclair(d, 256, 250, 110, (70, 70, 74), 24); F["radio_fin"] = im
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
    im, d = _toile(720, 720, (238, 238, 234)); d.ellipse([70, 80, 650, 660], fill=(190, 22, 30), outline=(40, 30, 32), width=8); d.rectangle([190, 40, 470, 250], fill=(236, 238, 242)); _texte(d, (330, 92), "D.E.S.", 78, (40, 46, 96), gras=False); _texte(d, (330, 188), "PK00,000", 62, (40, 46, 96), gras=False, large=268); F["des"] = im      # panneau de départ à disque rouge, étiquette blanche (vidéo de nuit, 3 s)
    im, d = _toile(720, 720, (240, 240, 238)); [_tasse(im, (360, y), s, w, h, (182, 22, 40)) for s, y, w, h in (("ATTENTION", 150, 540, 128), ("CELLULE", 345, 400, 134), ("PASSAGE INTERDIT", 545, 640, 122))]; F["cellule"] = im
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
    F["m_rouge"], F["m_beton"], F["m_jaune"], F["m_bleu"] = matiere(256, 256, (190, 30, 36), 0.02, 0.0, 0.03), matiere(256, 512, (172, 164, 150), 0.05, 0.0, 0.07), matiere(256, 256, (232, 178, 30), 0.02, 0.0, 0.03), matiere(256, 256, (46, 96, 158), 0.02, 0.0, 0.06)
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
    B, G = 4, 8; faces = _faces()                    # rangement : ligne d'horizon, au pas de 8 px, la place la plus basse puis la moins gaspillée
    for reduc in (REDUC, 0.47, 0.44, 0.41, 0.38):
        F = {n: im.resize((max(8, round(im.size[0] * reduc)), max(8, round(im.size[1] * reduc))), Image.LANCZOS) for n, im in faces.items()}; ciel = np.zeros(TAILLE // G, int); R, C = {}, []
        for n, im in sorted(F.items(), key=lambda a: (-a[1].size[1], -a[1].size[0], a[0])):
            w, h = im.size[0] + 2 * B, im.size[1] + 2 * B; k = -(-w // G); V = np.lib.stride_tricks.sliding_window_view(ciel, k); c = V.max(1); perte = c * k - V.sum(1); i = int(np.lexsort((perte, c + perte / k))[0]); x, y = i * G, int(c[i])
            if y + h > TAILLE:
                break
            ciel[i:i + k] = y + h; C.append((n, x, y, w, h)); R[n] = ((x + B) / TAILLE, (y + B) / TAILLE, (x + w - B) / TAILLE, (y + h - B) / TAILLE)
        else:
            break
    else:
        raise SystemExit("planche des objets pleine")
    I = Image.new("RGB", (TAILLE, TAILLE), (120, 120, 118))
    for n, x, y, w, h in C:
        I.paste(Image.fromarray(np.pad(np.asarray(F[n]), ((B, B), (B, B), (0, 0)), mode="edge")), (x, y))
    planche.reduc = reduc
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


def _dfci_info():
    """PK 1906 à droite : flèche DFCI et, au-dessus, un étroit panneau d'information blanchi (photos 360°)."""
    q = _dfci("dfci_g", 1.23, 0.68); q.rect("texte", 0.32, 0.66, 1.46, z=0.05); return q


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


def _poteau(h=7.2, r0=0.092, r1=0.066, mat="m_bois", plaque=True, tete=True):                 # 17 cm de large à 1,3 m du sol : 18 poteaux mesurés sur les photos (29/12/2026)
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


def _barriere_trapeze(larg=4.2):
    """Barrière verte basse du PK 297 : cadre en trapèze (lisse basse oblique), bande rouge et blanche au milieu de la lisse haute et sur le poteau du bout."""
    q = Piece(); a = larg / 2; q.boite((-a - 0.05, -0.3, -0.05), (-a + 0.05, 0.70, 0.05), "m_vert"); q.boite((a - 0.06, -0.3, -0.06), (a + 0.06, 0.74, 0.06), "m_vert"); q.boite((-a, 0.56, -0.035), (a, 0.63, 0.035), "m_vert"); bas = lambda x: 0.27 - 0.19 * (x + a) / larg  # noqa: E731
    q.tube((-a, bas(-a), 0), (a, bas(a), 0), 0.045, 0.045, "m_vert", 4)
    for x in (-a + 0.19 * larg, -a + 0.45 * larg, -a + 0.72 * larg):
        q.boite((x - 0.035, bas(x), -0.03), (x + 0.035, 0.57, 0.03), "m_vert")
    for k in range(16):
        x = -a + larg * (0.25 + 0.47 * k / 16); q.boite((x, 0.565, -0.040), (x + larg * 0.47 / 16, 0.625, 0.040), "m_rouge" if k % 2 else "m_blanc")
    for k in range(5):
        q.boite((a - 0.035, 0.08 + 0.12 * k, 0.055), (a + 0.035, 0.20 + 0.12 * k, 0.066), "m_blanc" if k % 2 else "m_rouge")
    return q


def _barriere_levante(larg=4.4):
    """Barrière levante de la piste du PK 822 : barre rouge et blanche sur un poteau blanc et un poteau de bois qui porte le disque « circulation interdite », contrepoids au bout."""
    q = Piece(); a = larg / 2; q.boite((-a - 0.065, -0.3, -0.065), (-a + 0.065, 0.80, 0.065), "m_blanc"); q.tube((a, -0.3, 0), (a, 2.42, 0), 0.065, 0.06, "m_bois_brun", 8); x0, x1 = -a - 0.10, a + 0.75; n = 11
    for k in range(n):
        q.boite((x0 + (x1 - x0) * k / n, 0.80, 0.07), (x0 + (x1 - x0) * (k + 1) / n, 0.90, 0.13), "m_rouge" if k % 2 else "m_blanc")
    q.boite((x1, 0.76, 0.04), (x1 + 0.45, 0.93, 0.16), "m_blanc"); c = np.linspace(0, 2 * np.pi, 21)[:-1]; k0 = len(q.p); q.plaque([(0.24 * math.cos(t), 2.10 + 0.24 * math.sin(t)) for t in c], "interdit", 0.48, 0.48, 1.86, z=0.075)
    q.p[k0:] = [[p[0] + a, p[1], p[2]] for p in q.p[k0:]]; return q                    # le disque se dessine au milieu puis glisse sur son poteau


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


def _batterie():
    q = Piece(); q.boite((-0.16, 0.0, -0.10), (0.16, 0.17, 0.10), "m_noir"); q.boite((-0.16, 0.17, -0.10), (0.16, 0.21, 0.10), "m_jaune"); return q


def _balai():
    q = Piece(); q.tube((0.0, 0.06, 0.0), (0.30, 1.42, 0.0), 0.013, 0.013, "m_jaune", 6); q.boite((-0.17, 0.0, -0.035), (0.15, 0.09, 0.035), "m_bois_brun"); return q


def _groupe():
    q = Piece(); q.boite((-0.30, 0.08, -0.20), (0.30, 0.44, 0.20), "m_rouge"); q.boite((-0.27, 0.0, -0.17), (0.27, 0.08, 0.17), "m_noir"); q.tube((-0.28, 0.48, 0.0), (0.28, 0.48, 0.0), 0.018, 0.018, "m_noir", 6); return q


def _tente(l=3.0, h0=2.0, h1=2.9, toit="m_bleu"):
    """Tente pliante à toit bleu : quatre pieds, bandeau et toit à quatre pans (vus dessus et dessous)."""
    q = Piece(); a = l / 2
    for x in (-a, a):
        for z in (-a, a):
            q.boite((x - 0.02, -0.2, z - 0.02), (x + 0.02, h0, z + 0.02), "m_galva")
    C = [(-a, a), (a, a), (a, -a), (-a, -a)]
    for (x0, z0), (x1, z1) in zip(C, C[1:] + C[:1]):
        b0, b1, t0, t1 = [x0, h0 - 0.22, z0], [x1, h0 - 0.22, z1], [x0, h0, z0], [x1, h0, z1]; q.quad([b0, b1, t1, t0], toit); q.quad([b1, b0, t0, t1], toit); q.quad([t0, t1, [0, h1, 0], [0, h1, 0]], toit); q.quad([t1, t0, [0, h1, 0], [0, h1, 0]], toit)
    return q


def _glaciere():
    q = Piece(); q.boite((-0.28, 0.0, -0.18), (0.28, 0.32, 0.18), "m_bleu"); q.boite((-0.29, 0.32, -0.19), (0.29, 0.40, 0.19), "m_blanc"); return q


def _poteau_a_trous(h=9.0):
    """Poteau électrique en béton ajouré (deux membrures reliées par des traverses), coffret gris au pied."""
    q = Piece(); w0, w1, e0, e1 = 0.40, 0.20, 0.13, 0.09; L = lambda y: (w0 + (w1 - w0) * y / h) / 2; E = lambda y: (e0 + (e1 - e0) * y / h) / 2; N = 15  # noqa: E731
    Y = np.linspace(-0.4, h, N + 1)
    for y0, y1 in zip(Y[:-1], Y[1:]):
        for s in (-1, 1):
            xa, xb = sorted((s * L(y0), s * (L(y0) - 0.075))); q.boite((xa, y0, -E(y0)), (xb, y1, E(y0)), "m_beton")
        c = 0.30 if y0 > 0.3 else 0.62; q.boite((-L(y0) + 0.07, y0, -E(y0) * 0.8), (L(y0) - 0.07, y0 + c * (y1 - y0), E(y0) * 0.8), "m_beton")
    q.boite((-0.16, 1.45, e0 / 2), (0.16, 1.95, e0 / 2 + 0.20), "m_dos"); q.boite((-0.55, h - 0.35, -0.04), (0.55, h - 0.27, 0.04), "m_galva"); return q


def _portail_de_champ():
    """Portail de l'oliveraie : deux hauts poteaux rouillés, cadre à une diagonale, petit disque rouge."""
    q = Piece(); l = 1.7
    for x in (-l, l):
        q.tube((x, -0.3, 0), (x, 1.95, 0), 0.045, 0.045, "m_rouille", 8)
    for y in (0.28, 1.28):
        q.tube((-l, y, 0), (l, y, 0), 0.026, 0.026, "m_rouille", 6, bouts=False)
    q.tube((-l, 0.28, 0), (l, 1.28, 0), 0.022, 0.022, "m_rouille", 6, bouts=False); a = np.linspace(0, 2 * np.pi, 17)[:-1]; q.plaque([(0.12 * math.cos(t), 1.10 + 0.12 * math.sin(t)) for t in a], "interdit", 0.24, 0.24, 0.98, z=0.045); q.plaque([(-1.15, 0.72), (-0.85, 0.72), (-0.85, 1.14), (-1.15, 1.14)], "m_blanc", 2.4, 0.42, 0.72, z=0.045); return q


def _grillage(h=1.35, l=2.5, fanion=False):
    """Travée de grillage : un piquet de fer rouillé, fils tendus et mailles larges (fils pleins : pas d'image percée dans M_Simple)."""
    q = Piece(); q.tube((-l / 2, -0.35, 0), (-l / 2, h + 0.06, 0), 0.02, 0.02, "m_rouille", 6)
    for y in np.linspace(0.08, h, 4 if fanion else 7):
        q.tube((-l / 2, y, 0), (l / 2, y, 0), 0.0022, 0.0022, "m_galva", 3, bouts=False)
    for x in ([] if fanion else np.arange(-l / 2 + 0.25, l / 2, 0.25)):
        q.tube((x, 0.08, 0), (x, h, 0), 0.0016, 0.0016, "m_galva", 3, bouts=False)
    if fanion:
        q.rect("interdit", 0.16, 0.10, h - 0.10, z=0.004, ep=0.004, dos="m_rouge")
    return q


def _radio_sur_mat(face, bas=0.90, w=0.60):
    q = Piece(); q.rect(face, w, w, bas, z=0.03, ep=0.008, dos="m_blanc"); q.tube((0, -0.3, 0), (0, bas + w * 0.9, 0), 0.018, 0.018, "m_bois", 6); return q


def _feu():
    q = Piece(); q.boite((-0.16, 0.0, -0.16), (0.16, 0.07, 0.16), "m_blanc"); q.tube((0, 0.0, 0), (0, 0.86, 0), 0.025, 0.025, "m_rouge", 8); q.tube((0, 0.95, -0.05), (0, 0.95, 0.05), 0.10, 0.10, "m_noir", 14); a = np.linspace(0, 2 * np.pi, 17)[:-1]; q.poly([(0.085 * math.cos(t), 0.95 + 0.085 * math.sin(t)) for t in a], 0.053, "feu", 0.17, 0.17, 0.865); q.poly([(0.085 * math.cos(t), 0.95 + 0.085 * math.sin(t)) for t in a], -0.053, "feu", 0.17, 0.17, 0.865, False); return q


def _balise():
    q = Piece(); q.boite((-0.14, 0.0, -0.14), (0.14, 0.06, 0.14), "m_noir"); q.rect("balise", 0.17, 0.72, 0.05, z=0.015, ep=0.03, dos="balise"); return q


def _rando():
    q = Piece(); q.boite((-0.05, -0.3, -0.05), (0.05, 1.95, 0.05), "m_bois"); q.boite((-0.052, 1.85, -0.052), (0.052, 1.97, 0.052), "m_blanc")
    q.rect("rando", 0.55, 0.20, 1.55, z=0.07, ep=0.02, dos="m_bois"); g = Piece(); g.rect("rando", 0.50, 0.18, 1.33, z=0.07, ep=0.02, dos="m_bois"); q.p += [[-a[0], a[1], -a[2]] for a in g.p]; q.n += [[-a[0], a[1], -a[2]] for a in g.n]; q.uv += g.uv; return q


def _jambe(h=6.2, portee=1.25):
    """Jambe de force d'un poteau d'angle : même bois, inclinée vers X."""
    q = Piece(); q.tube((portee, -0.4, 0.0), (0.06, h, 0.0), 0.088, 0.066, "m_bois", 10); return q


def _buse(L=2.45, R=0.475, ep=0.09, y=0.175, n=20):
    """Tuyau de béton couché suivant X, enterré d'un tiers, ouvert aux deux bouts."""
    q = Piece(); q.tube((-L / 2, y, 0), (L / 2, y, 0), R, R, "m_beton", n, 0.8, False); a = np.linspace(0, 2 * np.pi, n + 1); C = np.column_stack([np.zeros(n + 1), np.sin(a), np.cos(a)]); m = np.array([0, y, 0]); X = np.array([L / 2, 0, 0]); c = ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6))
    for i in range(n):
        A, B = m + (R - ep) * C[i], m + (R - ep) * C[i + 1]; U, V = m + R * C[i], m + R * C[i + 1]; dedans = [A - X, A + X, B + X, B - X]; dedans = dedans if np.dot(np.cross(dedans[1] - dedans[0], dedans[2] - dedans[0]), C[i]) < 0 else dedans[::-1]; q.quad(dedans, "m_beton", ((0, 1), (0.8, 1), (0.8, 0.9), (0, 0.9)))
        for s in (1.0, -1.0):
            Q = [A + s * X, U + s * X, V + s * X, B + s * X]; q.quad(Q if np.cross(Q[1] - Q[0], Q[2] - Q[0])[0] * s > 0 else Q[::-1], "m_beton", c)
    return q


def _brindille(q, g, A, az, el, L, r, mat, rameaux):
    """Une branche en trois segments un peu tordus, et ses rameaux."""
    P = np.asarray(A, float); d = np.array([math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az)]); n = 3
    for k in range(n):
        d = d + g.normal(0, 0.13, 3) * (1, 0.3, 1); d /= np.linalg.norm(d); B = P + d * L / n; B[1] = max(B[1], 0.01); r0, r1 = r * (1 - 0.27 * k), r * (1 - 0.27 * (k + 1)); q.tube(P, B, r0, r1, mat, 5 if r > 0.02 else 4, L / n / 2, k == 0)
        for _ in range(rameaux if k else 0):
            u = g.uniform(0.1, 0.9); e = d + g.normal(0, 0.65, 3) * (1, 0.35, 1); e /= np.linalg.norm(e); M = P + (B - P) * u; F = M + e * L * g.uniform(0.12, 0.30); F[1] = max(F[1], 0.01); q.tube(M, F, r1 * 0.6, r1 * 0.25, mat, 3, 0.3, False)
        P = B


def _tas_de_branches(graine, nb=46, L=2.2, l=0.9, h=0.45):
    """Branches de coupe entassées, à peu près dans le sens de X, sèches et grises."""
    q, g = Piece(), np.random.default_rng(graine)
    for _ in range(nb):
        long = g.uniform(0.5, 1.5) * L / 2.2; x, z = g.uniform(-0.5, 0.35) * L, g.normal(0, 0.24) * l; y = h * max(0.0, 1 - (2 * z / l) ** 2) * g.uniform(0.0, 0.8) + 0.02; az = g.normal(0, 0.45) + (math.pi if g.random() < 0.35 else 0); _brindille(q, g, (x if abs(az) < 1.6 else x + 0.4 * L, y, z), az, g.normal(0.0, 0.06), long, g.uniform(0.005, 0.016), "m_bois" if g.random() < 0.75 else "m_bois_brun", 1)
    return q


def _branche_morte():
    """Grande branche tombée, blanchie, de 3,5 m, à trois fourches."""
    q, g = Piece(), np.random.default_rng(12); _brindille(q, g, (-1.75, 0.05, 0.0), 0.0, 0.02, 3.5, 0.050, "m_bois", 3)
    for x, z, az, L in ((-0.75, 0.02, 0.60, 1.7), (-0.10, -0.03, -0.55, 1.5), (0.55, 0.05, 0.35, 1.2)):
        _brindille(q, g, (x, 0.07, z), az, 0.13, L, 0.028, "m_bois", 2)
    return q


def _parpaings():
    """Deux parpaings creux de 50 x 20 x 20 cm, posés l'un contre l'autre."""
    q = Piece()
    for x, y, z, a in ((-0.16, 0.0, 0.0, 0.10), (0.24, 0.0, 0.23, 1.15)):
        p = Piece()
        for lo, hi in (((-0.25, 0.0, -0.10), (0.25, 0.20, -0.07)), ((-0.25, 0.0, 0.07), (0.25, 0.20, 0.10)), ((-0.25, 0.0, -0.07), (-0.22, 0.20, 0.07)), ((-0.015, 0.0, -0.07), (0.015, 0.20, 0.07)), ((0.22, 0.0, -0.07), (0.25, 0.20, 0.07))):
            p.boite(lo, hi, "m_beton")
        c, s = math.cos(a), math.sin(a); M = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]); q.p += [M @ np.asarray(v) + (x, y, z) for v in p.p]; q.n += [M @ np.asarray(v) for v in p.n]; q.uv += p.uv
    return q


# nom : (constructeur, description, collision ou None)
_rond = lambda d, h, paroi="PM_WallMetalPole": {"forme": "cylinder", "paroi": paroi, "diametre_m": d, "hauteur_m": h, "enfoui_m": 0.3}  # noqa: E731
_pave = lambda L, l, h, paroi: {"forme": "box", "paroi": paroi, "largeur_m": l, "longueur_m": L, "hauteur_m": h, "enfoui_m": 0.0}  # noqa: E731
MODELES = {
    "DangerMouton": (lambda: _danger("mouton"), "triangle « moutons » (passage de troupeaux), mât galvanisé", True), "DangerPierres": (lambda: _danger("pierres"), "triangle « chutes de pierres »", True),
    "DangerPierres1300": (lambda: _danger("pierres", 1.75, ("p_1300", 0.70, 0.22)), "triangle « chutes de pierres » et panonceau « 1300 m »", True), "DangerEfface": (lambda: _danger("efface", 1.75, ("p_efface", 0.66, 0.40)), "triangle de danger et panonceau entièrement décolorés", True), "DangerEffaceCarre": (lambda: _danger("efface", 1.75, ("p_efface", 0.42, 0.38), 0.80), "triangle de danger décoloré et petit panonceau", True),
    "DFCI": (_dfci, "flèche rouge « DFCI » vers la droite", True), "DFCIGauche": (lambda: _dfci("dfci_g"), "flèche rouge « DFCI » vers la gauche", True),
    "DFCIGaucheHaut": (lambda: _dfci("dfci_g", 1.97, 0.32), "flèche rouge « DFCI » vers la gauche, sur haut mât", True), "DFCIInfo": (_dfci_info, "flèche « DFCI » et panneau d'information étroit", True),
    "DFCIHaut": (lambda: _dfci(bas=2.10, haut=0.25), "flèche rouge « DFCI » sur haut mât", True), "DFCIOrange": (lambda: _dfci("dfci_orange", 1.45), "plaque orangée « DFCI »", True), "ForetCommunale": (lambda: _rect_sur_mat("communale", 1.35, 0.58, 1.02, "m_brun", 2, 0.03), "panneau brun « Forêt Communale de Saint-Zacharie »", None),
    "ForetDomaniale": (_domaniale, "panneau de bois « Forêt Domaniale de la Sainte Baume »", None), "PasDePeyruis": (_peyruis, "double panneau d'information « Le Pas de Peyruis »", None), "Reglement": (lambda: _rect_sur_mat("texte", 0.50, 0.41, 1.05), "panneau blanc de règlement forestier", None),
    "ReglementHaut": (lambda: _rect_sur_mat("texte", 0.60, 0.49, 1.95), "panneau d'interdiction (risque d'incendie) sur mât", None), "PanneauJaune": (lambda: _rect_sur_mat("texte_jaune", 0.60, 0.40, 1.75), "panneau jaune rectangulaire sur mât", None), "PanneauNoirci": (lambda: _rect_sur_mat("noirci", 0.50, 0.41, 1.25), "panneau blanc couvert de peinture noire", None),
    "Interdit": (_interdit, "disque « circulation interdite » sur piquet de bois", None), "Randonnee": (_rando, "poteau de randonnée à flèche jaune", None), **{f"Borne{n}": ((lambda n=n: _borne(n)), f"borne kilométrique D480 n° {n}", None) for n in range(2, 8)},
    "PoteauBois": (_poteau, "poteau de bois gris-brun de 7,2 m, plaque bleue (ligne téléphonique)", _rond(0.19, 3.5, "PM_WallWoodPole")), "PoteauGris": (lambda: _poteau(7.2, 0.080, 0.060, "m_galva"), "poteau métallique gris de 7,2 m", _rond(0.16, 3.5)), "JambeDeForce": (_jambe, "jambe de force d'un poteau de bois", None), "JambeDeForceLongue": (lambda: _jambe(6.2, 2.25), "jambe de force d'un poteau de bois, pied écarté", None),
    "PoteauAjoure": (_poteau_a_trous, "poteau électrique en béton ajouré, coffret gris", _rond(0.40, 3.5, "PM_WallConcrete")), "PortailDeChamp": (_portail_de_champ, "portail de fer rouillé de l'oliveraie", _pave(3.5, 0.15, 1.4, "PM_WallMetalBigObject")),
    "PiquetBois": (lambda: _poteau(2.0, 0.07, 0.06), "piquet de bois rond de 2 m", None),
    "PanneauVert": (lambda: _rect_sur_mat("m_vert", 0.9, 0.6, 1.3), "panneau d'information", None),
    "RadioAnnonce": (lambda: _panneau_au_sol("radio_jaune", 0.60, 0.60, 0.08), "panneau d'annonce de point radio (disque jaune, éclair)", None), "RadioAnnonceMat": (lambda: _radio_sur_mat("radio_jaune"), "panneau d'annonce de point radio sur piquet", None),
    "RadioPoint": (lambda: _panneau_au_sol("radio_bleu", 0.60, 0.60, 0.08), "panneau de point radio (disque bleu, éclair)", None), "RadioFin": (lambda: _panneau_au_sol("radio_fin", 0.60, 0.60, 0.08), "panneau de fin de zone radio (cercle rouge, éclair)", None),
    "Batterie": (_batterie, "batterie au pied de l'horloge", None), "Balai": (_balai, "balai à manche jaune", None), "GroupeElectrogene": (_groupe, "groupe électrogène rouge", None), "TenteBleue": (_tente, "tente pliante à toit bleu, 3 x 3 m", None), "Glaciere": (_glaciere, "glacière", None),
    "CelluleClaire": (lambda: _cellule("m_blanc"), "petit appareil blanc sur trépied", None),
    "BarriereTrapeze": (_barriere_trapeze, "barrière verte basse en trapèze, bandes rouge et blanc", _pave(4.2, 0.15, 0.75, "PM_WallMetalBigObject")), "BarriereLevante": (_barriere_levante, "barrière levante rouge et blanche, disque « circulation interdite »", _pave(5.4, 0.15, 0.95, "PM_WallMetalBigObject")),
    "BarriereForestiere": (_barriere, "barrière forestière verte", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")), "BarriereInterdite": (lambda: _barriere(disque="interdit"), "barrière forestière verte, disque « circulation interdite »", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")),
    "BarriereDFCI": (lambda: _barriere(disque="arret"), "barrière DFCI verte, disque « arrêt interdit »", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")), "BarriereRouillee": (lambda: _barriere(4.2, "m_rouille"), "barrière de fer rouillé", _pave(4.2, 0.15, 1.1, "PM_WallMetalBigObject")),
    "Citerne": (_citerne, "cuve incendie verte couchée, taguée", _pave(6.2, 2.3, 2.4, "PM_WallMetalBigObject")), "PanneauDES": (lambda: _panneau_au_sol("des", 0.72, 0.72, 0.10), "panneau de départ « D.E.S. PK00,000 »", None), "PanneauCellule": (lambda: _panneau_au_sol("cellule", 0.72, 0.72, 0.10), "panneau « ATTENTION CELLULE PASSAGE INTERDIT »", None),
    "Cellule": (_cellule, "cellule de chronométrage sur petit trépied", None), "ChevaletDroite": (lambda: _chevalet("chevron_d"), "chevalet de chicane, chevrons vers la droite", _pave(0.3, 0.7, 0.75, "PM_WallPlasticBarrier")), "ChevaletGauche": (lambda: _chevalet("chevron_g"), "chevalet de chicane, chevrons vers la gauche", _pave(0.3, 0.7, 0.75, "PM_WallPlasticBarrier")),
    "Grillage": (_grillage, "travée de grillage de 2,5 m sur piquets rouillés", None), "GrillageBas": (lambda: _grillage(0.70, 2.5, True), "clôture basse à fanions rouges", None),
    "Buse": (_buse, "tuyau de béton couché, 2,45 m", _pave(2.45, 0.95, 0.65, "PM_WallConcrete")), "TasDeBranchesA": (lambda: _tas_de_branches(5), "tas de branches de coupe, 2,2 m", None), "TasDeBranchesB": (lambda: _tas_de_branches(9, 38, 2.0, 1.1, 0.35), "tas de brindilles", None),
    "BrancheMorte": (_branche_morte, "grande branche tombée, 3,5 m", None), "Parpaings": (_parpaings, "deux parpaings creux au bord du talus", None),
    "FeuOrange": (_feu, "feu orange sur piquet rouge à pied blanc", None), "Balise": (_balise, "balise blanche à bandes rouges", None),
}
CABLE = {"PoteauAjoure": {"hauteur_m": 8.72, "ecarts_m": [-0.45, 0.0, 0.45]}, "PoteauBois": {"hauteur_m": 6.82, "ecarts_m": [-0.10, 0.0, 0.10]}, "PoteauGris": {"hauteur_m": 6.82, "ecarts_m": [-0.10, 0.0, 0.10]}}


def nom_ue(n):
    return f"SM_NotreDameDOrgnon{n}"


@functools.lru_cache(maxsize=None)
def maillage(n):
    return MODELES[n][0]().fini()


def types():
    """Entrées « types » de mobilier_bord_de_route.json, une par modèle (clé « projet_<nom> »)."""
    T = {}
    for n, (_, desc, col) in MODELES.items():
        p = maillage(n)[0]; lo, hi = p.min(0), p.max(0); m = (lo + hi) / 2; f = lambda v: int(round(100 * v)); c = _rond(0.10, 2.2) if col is True else col  # noqa: E731
        T[f"projet_{n}"] = {"maillage_jeu": f"{UE_DOSSIER}/{nom_ue(n)}", "maillage_du_projet": True, "description": desc + " (scripts/objets_du_projet.py)", "lacet_relatif_deg": 90, "enfoncement_m": round(max(0.0, -float(lo[1])), 2),
                            "bornes_cm": {"min": [f(lo[0] - m[0]), f(lo[2] - m[2]), 0], "max": [f(hi[0] - m[0]), f(hi[2] - m[2]), f(hi[1] - lo[1])]}, **({"collision": c} if c else {}), **({"cable": CABLE[n]} if n in CABLE else {})}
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
