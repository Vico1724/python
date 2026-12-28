"""Compare la couleur d'une matière dans une capture du jeu à sa vraie couleur mesurée sur les photos (28/12/2026).

    python scripts/outils/couleur_capture.py <capture.png> route=x0,y0,x1,y1 sol=x0,y0,x1,y1 [pins=... roche=...]

Chaque zone est un rectangle en pixels, pris au soleil. La zone « route » sert de référence : la couleur des autres est donnée par rapport à elle,
en lumière linéaire, puis comparée à data/reference/couleurs_de_reference.json (photos 360° du 12/09/2025, tirées par teintes_des_vues.py --fiche).
« multiplier par » dit de combien changer la teinte de la matière dans le jeu : pour le sol, `sol.couches` de data/reference/matieres_du_jeu.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REF = Path(__file__).resolve().parents[2] / "data" / "reference" / "couleurs_de_reference.json"


def lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def zone(I, texte):
    x0, y0, x1, y1 = (int(v) for v in texte.split(",")); P = I[y0:y1, x0:x1].reshape(-1, 3); return np.exp(np.log(P + 1e-4).mean(0))


def main():
    if len(sys.argv) < 4 or not all("=" in a for a in sys.argv[2:]):
        raise SystemExit(__doc__)
    I = lin(np.asarray(Image.open(sys.argv[1]).convert("RGB"), float) / 255.0); Z = dict(a.split("=", 1) for a in sys.argv[2:]); vrai = json.loads(REF.read_text(encoding="utf-8"))["au_soleil"]; route = zone(I, Z.pop("route"))
    for nom, r in Z.items():
        c = zone(I, r) / route; v = vrai.get(nom); f = lambda x: " ".join(f"{u:5.2f}" for u in x)  # noqa: E731
        print(f"{nom:16s} dans le jeu {f(c)}" + (f"   en vrai {f(v)}   multiplier par {f(np.array(v) / c)}" if v else f"   (pas de référence ; connues : {', '.join(vrai)})"))


if __name__ == "__main__":
    main()
