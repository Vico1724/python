"""Images du rallye propre de la spéciale : logo (plaque du menu) et fond du lieu (docs/19_rallye_propre.md du Grand Caunet).

Version générique, posée par skill-speciale-rallye/scripts/creer_speciale.py à la place de celle du Grand Caunet. Elle lit
speciale.json à la racine du projet :
  - logo_rallye  : chemin d'une image du logo du rallye (fournie par le directeur, ou tirée du roadbook par un agent) ;
                   ajustée sans déformation dans 485 x 218 (format des plaques du jeu, T_RallyWales), fond transparent ;
  - sinon, si le rallye est le Sainte-Baume Rallye et que logo_sainte_baume.py est là : la plaque officielle 2026 ;
  - sinon : une plaque écrite (nom du rallye, bande « ES <nom> »).
  - pk_fond_rallye_m : PK de la photo aérienne du fond (406 x 737, à 0,5 m par pixel ; défaut : milieu de la spéciale).

Usage : python pc/etape2_unreal/outils/images_rallye.py   (écrit dans pc/etape2_unreal/ui/)
"""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "pc" / "etape2_unreal" / "ui"
S = json.loads((ROOT / "speciale.json").read_text(encoding="utf-8"))
NOM_UNREAL = S.get("nom_unreal") or "".join(w[:1].upper() + w[1:] for w in S["id"].split("_"))
LOGO, FOND = f"T_{NOM_UNREAL}Logo.png", f"T_{NOM_UNREAL}Fond.png"
W, H = 485, 218
POLICES = [Path(r"C:\Windows\Fonts\bahnschrift.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")]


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


def ajuster(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    bb = im.getchannel("A").getbbox()
    if bb:
        im = im.crop(bb)
    im.thumbnail((W, H), Image.LANCZOS)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(im, ((W - im.width) // 2, (H - im.height) // 2), im)
    return out


def plaque_ecrite() -> Image.Image:
    s = 4
    im = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6 * s, 6 * s, (W - 6) * s, (H - 6) * s), radius=24 * s, fill=(244, 244, 240, 255),
                        outline=(28, 74, 140, 255), width=6 * s)
    titre = S["rallye"].upper()
    taille = 58
    while taille > 20 and d.textlength(titre, font=police(taille * s)) > (W - 50) * s:
        taille -= 2
    b = d.textbbox((0, 0), titre, font=police(taille * s))
    d.text(((W * s - (b[2] - b[0])) / 2 - b[0], 70 * s - (b[3] - b[1]) / 2 - b[1]), titre, font=police(taille * s),
           fill=(28, 74, 140, 255))
    d.rectangle((6 * s, 160 * s, (W - 6) * s, 200 * s), fill=(28, 74, 140, 255))
    es = f"ES  {S['nom'].upper()}"
    b = d.textbbox((0, 0), es, font=police(25 * s))
    d.text(((W * s - (b[2] - b[0])) / 2 - b[0], 180 * s - (b[3] - b[1]) / 2 - b[1]), es, font=police(25 * s),
           fill=(255, 255, 255, 255))
    return im.resize((W, H), Image.LANCZOS)


def logo():
    src = S.get("logo_rallye")
    if src and Path(src).exists():
        ajuster(Image.open(src)).save(OUT / LOGO)
        return f"image fournie ({src})"
    sb = Path(__file__).with_name("logo_sainte_baume.py")
    if "sainte" in S["rallye"].lower() and "baume" in S["rallye"].lower() and sb.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("logo_sainte_baume", sb)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.main()
        if (OUT / LOGO).exists():
            return "plaque officielle du Sainte-Baume Rallye"
    plaque_ecrite().save(OUT / LOGO)
    return "plaque écrite (aucune image de logo fournie)"


def fond_aerien(decalage_nord_m=0.0):
    import rasterio
    from rasterio.windows import from_bounds
    with open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    pk = np.array([float(x["pk_m"]) for x in r])
    A = np.array([[float(x["x_axe"]), float(x["y_axe"])] for x in r])
    pk_m = S.get("pk_fond_rallye_m") or float(pk.max()) / 2
    cx, cy = A[np.argmin(abs(pk - pk_m))]
    cy += decalage_nord_m
    w, h = 406 * 0.5, 737 * 0.5
    with rasterio.open(ROOT / "data" / "raw" / "ortho_20cm.tif") as src:
        win = from_bounds(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, src.transform)
        a = src.read([1, 2, 3], window=win, out_shape=(3, 737, 406), boundless=True,
                     resampling=rasterio.enums.Resampling.average)
    im = Image.fromarray(np.moveaxis(a, 0, -1).astype("uint8"))
    im = ImageEnhance.Brightness(im).enhance(1.35)
    im = ImageEnhance.Contrast(im).enhance(1.1)
    return im.convert("RGBA"), pk_m


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    quoi = logo()
    im, pk_m = fond_aerien()
    im.save(OUT / FOND)
    print(f"logo : {quoi} ; fond : photo aérienne au PK {pk_m:.0f}")
    for n in (LOGO, FOND):
        print(f"écrit : {OUT / n} ({Image.open(OUT / n).size[0]} x {Image.open(OUT / n).size[1]})")


if __name__ == "__main__":
    main()
