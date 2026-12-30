"""Textures de roche du projet : détail fin et relief, tirés de scans libres de Poly Haven (CC0) (27/12/2026).

    python scripts/textures_roche.py         # télécharge (une fois) et écrit data/reference/textures_projet/roche_*.{jpg,png}

La couleur et les grandes fissures des parois viennent des photos 360° (roche_lidar.py) ; ces textures n'apportent que ce que les
photos ne donnent pas : le grain, les fissures fines et le relief. Trois genres, vus sur la D480 : calcaire massif, calcaire cassé
à terre rouge, marne et pierraille. Plus une roche répétable, à la teinte moyenne mesurée, pour les blocs et les pierres isolés.
"""
from __future__ import annotations

import io
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[1]
SORTIE = ROOT / "data" / "reference" / "textures_projet"
CACHE = Path("/home/user/donnees/cc0/roche")
# genre -> (scan Poly Haven, côté réel m, pixels de la couleur, pixels du relief)
GENRES = {"massif": ("marble_cliff_05", 20.0, 2048, 1024), "casse": ("marble_cliff_06", 8.14, 1024, 512), "marne": ("rocks_ground_08", 3.0, 512, 256), "litiere": ("forest_leaves_04", 2.0, 1024, 512),
          "bloc": ("rock_boulder_dry", 1.8, 1024, 1024)}


GRIS, MOUSSE = np.array([0.210, 0.190, 0.140]), np.array([0.106, 0.099, 0.052])          # linéaire : calcaire patiné à l'ombre, mousse sèche


BLANC = (1.37, 1.28, 1.53)          # calcaire blanc / pierre claire : 30 blocs dits blancs au relevé et pris au soleil (scripts/teinte_blocs.py blancs), médiane (2,06 ; 1,64 ; 1,61) fois l'enrobé contre (1,49 ; 1,17 ; 1,06) pour les autres


def blanche():
    """Couleur des blocs de calcaire blanc, tirée de celle des blocs clairs (30/12/2026)."""
    a = np.asarray(Image.open(SORTIE / "roche_bloc_couleur.jpg").convert("RGB"), np.float32) / 255; c = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * np.array(BLANC, np.float32); c = np.where(c > 0.60, 0.60 + (c - 0.60) / (1 + 2.5 * (c - 0.60)), c)
    Image.fromarray((np.clip(np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055), 0, 1) * 255 + 0.5).astype(np.uint8)).save(SORTIE / "roche_bloc_blanc_couleur.jpg", quality=90)


def carte(nom, m, k="2k"):
    f = CACHE / f"{nom}_{m}_{k}.jpg"
    if not f.exists():
        h = {"User-Agent": "Mozilla/5.0"}; F = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{nom}", headers=h), timeout=60).read())
        CACHE.mkdir(parents=True, exist_ok=True); f.write_bytes(urllib.request.urlopen(urllib.request.Request(F[m][k]["jpg"]["url"], headers=h), timeout=120).read())
    return Image.open(f).convert("RGB")


def main():
    info = json.loads((SORTIE.parent / "ressources_cc0.json").read_text(encoding="utf-8")); T = info.setdefault("textures_projet", {})
    for g, (nom, cote, px, pn) in GENRES.items():
        if sys.argv[1:] and g not in sys.argv[1:]:
            continue
        im = np.asarray(carte(nom, "Diffuse").resize((px, px), Image.LANCZOS), np.float32) / 255; lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4); ao = np.asarray(carte(nom, "AO").resize((px, px), Image.LANCZOS).convert("L"), np.float32) / 255
        L = lin @ [0.2126, 0.7152, 0.0722] * (0.35 + 0.65 * ao); s = 0.30 / cote * px if g != "bloc" else 0.5 / cote * px; D = np.clip(L / np.maximum(gaussian_filter(L, s, mode="wrap"), 1e-4), 0.25, 2.0)
        if g == "bloc":                             # couleur complète : teinte moyenne des parois mesurée sur les photos
            j = json.loads((SORTIE.parent / "roche_lidar.json").read_text(encoding="utf-8")).get("couleur_mediane_srvb", {}).get("g", [150, 138, 121]); m = np.array(j) / 255; m = np.where(m <= 0.04045, m / 12.92, ((m + 0.055) / 1.055) ** 2.4) * 1.08; c = lin / lin.mean((0, 1)); c = m * (c.mean(2, keepdims=True) * 0.6 + 0.4 * c) * D[..., None] ** 0.35
            srvb = lambda c: Image.fromarray((np.clip(np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - 0.055), 0, 1) * 255 + 0.5).astype(np.uint8))  # noqa: E731
            srvb(c).save(SORTIE / "roche_bloc_couleur.jpg", quality=90); blanche()
            # NDO (29/12/2026) : pierre du sous-bois, grise et moussue par plaques. Mesuré sur 336 blocs du bord (teinte_blocs.py) : la pierre y rend 1,06 fois le sol voisin
            # (médiane), 1,45 fois et plus pour un bloc sur dix ; avec la pierre claire partout, nos blocs rendaient deux fois le sol
            d = c / c.mean((0, 1)); d = np.clip(d, 0.35, 1.9) ** 0.9; g_ = np.random.default_rng(29).normal(size=(px, px)); n_ = sum(a * (lambda q: q / q.std())(gaussian_filter(g_, px * f, mode="wrap")) for a, f in ((0.7, 0.045), (0.4, 0.018), (0.2, 0.006))); creux = 1 - np.clip(D, 0.5, 1.2) / 1.2
            mousse = np.clip((n_ + 1.2 * creux - 1.15) / 0.60, 0, 1)[..., None] * 0.85; srvb(d * ((1 - mousse) * GRIS + mousse * MOUSSE)).save(SORTIE / "roche_bloc_gris_couleur.jpg", quality=90)
        else:
            Image.fromarray((D / 2.0 * 255 + 0.5).astype(np.uint8), "L").save(SORTIE / f"roche_{g}_detail.jpg", quality=90)
        N = np.asarray(carte(nom, "nor_dx").resize((pn, pn), Image.BOX), np.float32) / 127.5 - 1; N[..., 2] = np.maximum(N[..., 2], 0.05); N /= np.linalg.norm(N, axis=2, keepdims=True); Image.fromarray(np.clip((N * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)).save(SORTIE / f"roche_{g}_relief.png", optimize=True)
        T[f"roche_{g}"] = {"source": f"https://polyhaven.com/a/{nom}", "licence": "CC0", "cote_m": cote, "traitement": "détail de clarté et relief (DirectX) ; la couleur vient des photos 360°" if g != "bloc" else "teinte moyenne des parois mesurée sur les photos 360°"}
        print(g, nom, "contraste du détail", round(float(D.std()), 2))
    (SORTIE.parent / "ressources_cc0.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
