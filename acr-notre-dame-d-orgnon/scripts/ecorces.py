"""Textures d'écorce des troncs du projet (27/12/2026) : Poly Haven, CC0, ramenées à 512 px et à la teinte des vrais troncs.

    python scripts/ecorces.py        # -> data/reference/textures_projet/ecorce_{pin,chene}_{couleur.jpg,relief.png}

Déjà faites et livrées dans le dépôt : à relancer seulement pour changer de teinte. Provenance ajoutée à ressources_cc0.json.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import ROOT, get  # noqa: E402

SORTIE = ROOT / "data" / "reference" / "textures_projet"
# nom : (ressource Poly Haven, teinte moyenne visée sRVB, part de l'image gardée (carré de 1 m), contraste)
ECORCES = {"pin": ("pine_bark", (98, 80, 67), 0.5, 0.95), "chene": ("jolcham_oak_bark_01", (82, 75, 65), 1.0, 0.85)}


def main():
    SORTIE.mkdir(parents=True, exist_ok=True); fp = ROOT / "data" / "reference" / "ressources_cc0.json"; prov = json.loads(fp.read_text(encoding="utf-8")); prov.setdefault("textures_projet", {})
    for nom, (ident, teinte, part, contraste) in ECORCES.items():
        f = get(f"https://api.polyhaven.com/files/{ident}", {}).json(); info = get(f"https://api.polyhaven.com/info/{ident}", {}).json(); urls = {}
        for cle, sortie in (("Diffuse", "couleur.jpg"), ("nor_gl", "relief.png")):
            u = f[cle]["1k"]["jpg"]["url"]; urls[cle] = u; im = Image.open(io.BytesIO(get(u, {}).content)).convert("RGB"); w, h = im.size; k = int(w * part); im = im.crop((0, 0, k, k)).resize((512, 512), Image.LANCZOS); a = np.asarray(im, float)
            if cle == "Diffuse":
                m = a.mean((0, 1)); a = np.clip((a - m) * contraste * (np.mean(teinte) / m.mean()) + np.array(teinte), 0, 255); Image.fromarray(a.astype(np.uint8)).save(SORTIE / f"ecorce_{nom}_{sortie}", quality=88)
            else:
                n = a / 127.5 - 1; n[:, :, 2] = np.maximum(n[:, :, 2], 0.05); n /= np.linalg.norm(n, axis=2, keepdims=True); n[:, :, 1] *= -1                       # normales remises à 1 ; convention DirectX
                Image.fromarray(np.clip((n * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)).save(SORTIE / f"ecorce_{nom}_{sortie}", optimize=True)
        prov["textures_projet"][ident] = {"role": f"écorce des troncs ({nom})", "nom": info["name"], "auteurs": list(info["authors"]), "licence": "CC0 1.0 (domaine public), Poly Haven", "page": f"https://polyhaven.com/a/{ident}", "fichiers": urls}
    fp.write_text(json.dumps(prov, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); print({p.name: p.stat().st_size // 1024 for p in sorted(SORTIE.iterdir())})


if __name__ == "__main__":
    main()
