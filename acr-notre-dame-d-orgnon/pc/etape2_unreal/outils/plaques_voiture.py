"""Plaques de rallye collées sur la voiture (demande du directeur, 18/11/2026 : « le logo devient aussi la plaque »).

Le jeu prend, pour le lieu (rallye) de la spéciale, la ligne du même nom de DT_StickersTrackLogos (Customization) :
deux textures, relevées le 18/11/2026 sur celles d'Alsace, de Monte-Carlo et du jeu (Default) :
  - « round » : la plaque à dôme, 800 x 351, fond transparent hors de la plaque (T_AlsaceRound_B : B8G8R8A8,
    TC_EditorIcon, groupe UI, jamais en streaming) ;
  - « Wide » : un bandeau rectangulaire 800 x 240, opaque, liseré clair de 6 px (T_AlsaceWide_B : DXT5, réglages par
    défaut, jamais en streaming).
Ronde : la plaque officielle sans le rond du numéro (ui/source/saintebaume26_4x.png, faite par logo_sainte_baume.py),
réduite à la hauteur de 351 px et centrée. Large : le corps rectangulaire de la même plaque (sous le dôme), recadré au
format 800 x 240 dans un liseré rouge sombre aux coins arrondis.
Écrit ui/T_NotreDameDOrgnonPlaqueRonde.png et ui/T_NotreDameDOrgnonPlaqueLarge.png (lus par importer_ui.py).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
UI = ROOT / "pc" / "etape2_unreal" / "ui"
SRC4 = UI / "source" / "saintebaume26_4x.png"
K = 4                      # saintebaume26_4x.png = image d'origine (500 x 225) x 4
LISERE = (150, 28, 38)     # rouge sombre du liseré de la plaque (logo_sainte_baume.py)


def nette(im):
    rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    return Image.merge("RGBA", (*rgb.split(), im.split()[3]))


def ronde(src):
    h = 351
    w = round(src.width * h / src.height)
    p = nette(src.resize((w, h), Image.LANCZOS))
    out = Image.new("RGBA", (800, 351), (0, 0, 0, 0))
    out.alpha_composite(p, ((800 - w) // 2, 0))
    return out


def large(src):
    W, H, b, r = 800, 240, 6, 18
    iw, ih = W - 2 * b, H - 2 * b
    # corps de la plaque, sous le dôme, sans son liseré : x de 9 à 491 (image d'origine), hauteur au même rapport,
    # jusqu'à y = 216 (sous le titre)
    x0, x1 = 9 * K, 491 * K
    y1 = 216 * K
    y0 = y1 - round((x1 - x0) * ih / iw)
    corps = nette(src.crop((x0, y0, x1, y1)).resize((iw, ih), Image.LANCZOS))
    fond = Image.new("RGBA", (W, H), LISERE + (255,))
    fond.alpha_composite(Image.merge("RGBA", (*corps.convert("RGB").split(), Image.new("L", corps.size, 255))), (b, b))
    s = 4
    m = Image.new("L", (W * s, H * s), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, W * s - 1, H * s - 1), radius=r * s, fill=255)
    fond.putalpha(m.resize((W, H), Image.LANCZOS))
    return fond


def main():
    src = Image.open(SRC4).convert("RGBA")
    for nom, im in (("T_NotreDameDOrgnonPlaqueRonde.png", ronde(src)), ("T_NotreDameDOrgnonPlaqueLarge.png", large(src))):
        im.save(UI / nom)
        print(f"écrit : {UI / nom} ({im.width} x {im.height})")


if __name__ == "__main__":
    main()
