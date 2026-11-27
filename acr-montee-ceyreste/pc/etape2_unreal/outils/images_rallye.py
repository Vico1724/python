"""Images neutres d'un rallye propre à la montée (PROPOSITION du 27/11/2026, non branchée sur la chaîne) : plaque du menu
(logo du lieu) et fond du lieu, au format des images de lieux du jeu (acr-grand-caunet docs/19_rallye_propre.md).

Aucun logo officiel : la montée historique de Ceyreste n'a pas de logo publié sous licence libre. La plaque est
écrite (nom proposé, silhouette du profil en long de la montée, mention « Provence ») ; le fond est la photographie
aérienne de l'IGN (BD ORTHO, Licence Ouverte Etalab 2.0) autour de l'épingle du PK 893. Les deux images sont faites ici,
à partir des données du projet ; elles n'ont aucune autre source.

Elles ne servent que si le directeur choisit un rallye à part (pc/scripts/rallye_ceyreste.json, docs/ETAT.md,
« Décisions ») : par défaut, la montée rejoint le rallye commun « Sainte Baume Rallye » (PC qui a le Grand Caunet) ou le
lieu Alsace du jeu (table autonome, paquet du testeur), et ces images ne sont pas cuites.

Usage : python pc/etape2_unreal/outils/images_rallye.py   (écrit pc/etape2_unreal/ui/T_MonteeCeyresteLogo.png et
        T_MonteeCeyresteFond.png)
"""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "pc" / "etape2_unreal" / "ui"
EP = json.loads((ROOT / "epreuve.json").read_text(encoding="utf-8"))
NOM_NIVEAU = EP.get("nom_niveau", "MonteeCeyreste")
LOGO, FOND = f"T_{NOM_NIVEAU}Logo.png", f"T_{NOM_NIVEAU}Fond.png"
W, H = 485, 218                       # plaques du jeu (T_RallyWales)
FW, FH = 406, 737                     # fonds des lieux du jeu
TITRE = "MONTÉE HISTORIQUE"
SOUS_TITRE = "CEYRESTE"
BANDE = "PROVENCE  ·  D 3  ·  3 KM"
PK_FOND_M = 893.0
BLEU, CREME = (28, 62, 112, 255), (244, 240, 230, 255)
POLICES = [Path(r"C:\Windows\Fonts\bahnschrift.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf"),
           Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
           Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")]


def police(taille):
    for p in POLICES:
        if p.exists():
            f = ImageFont.truetype(str(p), taille)
            try:
                f.set_variation_by_name("Bold")
            except (OSError, ValueError, AttributeError):
                pass
            return f
    return ImageFont.load_default()


def texte_centre(d, y, txt, taille_max, largeur, s, couleur):
    t = taille_max
    while t > 12 and d.textlength(txt, font=police(t * s)) > largeur * s:
        t -= 1
    f = police(t * s)
    b = d.textbbox((0, 0), txt, font=f)
    d.text(((W * s - (b[2] - b[0])) / 2 - b[0], y * s - (b[3] - b[1]) / 2 - b[1]), txt, font=f, fill=couleur)


def profil():
    """Profil en long de la montée (data/processed/profil_es.csv), normé sur 0..1 : la silhouette de la plaque."""
    with open(ROOT / "data" / "processed" / "profil_es.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    cle_pk = next(k for k in r[0] if k.startswith("pk"))
    cle_z = next(k for k in r[0] if k.startswith("z") or k.startswith("alt"))
    pk = np.array([float(x[cle_pk]) for x in r])
    z = np.array([float(x[cle_z]) for x in r])
    sel = (pk >= 0) & (pk <= float(EP.get("pk_arrivee_controle", 3000) or 3000))
    pk, z = pk[sel], z[sel]
    return (pk - pk.min()) / max(np.ptp(pk), 1), (z - z.min()) / max(np.ptp(z), 1)


def plaque():
    s = 4
    im = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6 * s, 6 * s, (W - 6) * s, (H - 6) * s), radius=24 * s, fill=CREME, outline=BLEU, width=6 * s)
    x, y = profil()
    pts = [((40 + 405 * a) * s, (150 - 52 * b) * s) for a, b in zip(x[::4], y[::4])]
    d.polygon(pts + [(445 * s, 150 * s), (40 * s, 150 * s)], fill=(196, 178, 140, 255))   # silhouette de la montée
    d.line(pts, fill=(150, 40, 36, 255), width=4 * s)
    texte_centre(d, 42, TITRE, 34, W - 70, s, BLEU)
    texte_centre(d, 88, SOUS_TITRE, 50, W - 90, s, BLEU)
    d.rounded_rectangle((6 * s, 158 * s, (W - 6) * s, (H - 6) * s), radius=18 * s, fill=BLEU)
    d.rectangle((6 * s, 158 * s, (W - 6) * s, 175 * s), fill=BLEU)
    texte_centre(d, 185, BANDE, 22, W - 60, s, (255, 255, 255, 255))
    return im.resize((W, H), Image.LANCZOS)


def fond_aerien():
    import rasterio
    from rasterio.windows import from_bounds
    with open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    pk = np.array([float(x["pk_m"]) for x in r])
    A = np.array([[float(x["x_axe"]), float(x["y_axe"])] for x in r])
    cx, cy = A[np.argmin(abs(pk - PK_FOND_M))]
    w, h = FW * 0.5, FH * 0.5
    with rasterio.open(ROOT / "data" / "raw" / "ortho_20cm.tif") as src:
        win = from_bounds(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, src.transform)
        a = src.read([1, 2, 3], window=win, out_shape=(3, FH, FW), boundless=True,
                     resampling=rasterio.enums.Resampling.average)
    im = Image.fromarray(np.moveaxis(a, 0, -1).astype("uint8"))
    im = ImageEnhance.Brightness(im).enhance(1.3)
    im = ImageEnhance.Contrast(im).enhance(1.1)
    d = ImageDraw.Draw(im)
    d.text((8, FH - 22), "Photographie aérienne IGN (BD ORTHO), Etalab 2.0", font=police(13), fill=(255, 255, 255))
    return im.convert("RGBA")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plaque().save(OUT / LOGO)
    fond_aerien().save(OUT / FOND)
    for n in (LOGO, FOND):
        print(f"écrit : {OUT / n} ({Image.open(OUT / n).size[0]} x {Image.open(OUT / n).size[1]})")


if __name__ == "__main__":
    main()
