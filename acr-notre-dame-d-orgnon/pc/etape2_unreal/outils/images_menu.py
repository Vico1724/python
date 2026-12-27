"""Images et chiffres du menu : photo aérienne de toute la spéciale, écran de chargement, profil, temps officiels (27/12/2026).

    python pc/etape2_unreal/outils/images_menu.py          # logo, fond, plaques, chiffres (tourne partout) ; photo aérienne si elle manque (Internet)
    python pc/etape2_unreal/outils/images_menu.py tout     # refait aussi la photo aérienne et l'écran de chargement (cloud : il faut les photos 360°)

Écrit dans pc/etape2_unreal/ui/ :
  T_NotreDameDOrgnon{Logo,Fond,PlaqueRonde,PlaqueLarge}.png   comme pour les autres spéciales (images_rallye.py, plaques_voiture.py)
  T_NotreDameDOrgnonCarte.jpg       toute la spéciale vue d'avion, nord en haut, SANS TRACÉ : c'est le jeu qui le dessine
  T_NotreDameDOrgnonChargement.jpg  écran de chargement 1920 x 1080, sans texte ; à remplacer sur le PC par une capture du jeu au même endroit
et complète data/reference/menu.json (« calcule » : cadrage de la carte, tracé en pixels, profil, altitudes, largeur, virages).
Photo aérienne : IGN, BD ORTHO, licence Etalab 2.0. Écran de chargement : extrait « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[3]
UI, REF = ROOT / "pc" / "etape2_unreal" / "ui", ROOT / "data" / "reference"
COTE_PX, MARGE = 2048, 0.10                       # côté de la carte ; marge autour de la route
PK_CHARGEMENT, FOV = 2755.0, 75.0                 # PK de relevé de l'écran de chargement : dalle blanche à gauche, chêne tordu à droite


def module(nom):
    s = importlib.util.spec_from_file_location(nom, Path(__file__).with_name(nom + ".py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def route():
    r = list(csv.DictReader(open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8")))
    return {k: np.array([float(q[k]) for q in r]) for k in ("pk_m", "x_axe", "y_axe", "z_axe", "largeur_m")}


def calcule():
    from pyproj import Transformer
    S = json.loads((ROOT / "speciale.json").read_text(encoding="utf-8")); R = route(); arrivee = 5859.0; k = (R["pk_m"] >= 0) & (R["pk_m"] <= arrivee); pk, x, y, z = (R[c][k] for c in ("pk_m", "x_axe", "y_axe", "z_axe"))
    cx, cy = (x.min() + x.max()) / 2, (y.min() + y.max()) / 2; cote = float(np.ceil(max(np.ptp(x), np.ptp(y)) * (1 + 2 * MARGE) / 100) * 100); x0, y1 = round(cx - cote / 2), round(cy + cote / 2); m = cote / COTE_PX
    ll = Transformer.from_crs(2154, 4326, always_xy=True); s = np.arange(0, arrivee + 1, 50.0); X, Y, Z = (np.interp(s, pk, v) for v in (x, y, z)); lon, lat = ll.transform(X, Y); zl = np.convolve(z, np.ones(21) / 21, "same"); zl[:10], zl[-10:] = z[:10], z[-10:]; dz = np.diff(zl)
    c = np.unwrap(np.arctan2(np.gradient(y), np.gradient(x))); d = np.interp(np.arange(0, arrivee, 1.0), pk, c); virages = []; i = 0; t = np.convolve(np.gradient(d), np.ones(11) / 11, "same")
    while i < len(t):
        j = i
        while j < len(t) and abs(t[j]) > 1 / 110 and np.sign(t[j]) == np.sign(t[i]):
            j += 1
        if j > i + 4:
            a = float(np.degrees(d[j - 1] - d[i])); virages.append(a) if abs(a) >= 30 else None
        i = max(j, i + 1)
    a, b = np.array(ll.transform([x0, x0 + cote], [y1 - cote, y1])); L = S["longueur_menu_km"]
    return {
        "_note": "calculé par images_menu.py ; PK finaux ; pixels de la carte : (0, 0) en haut à gauche, nord en haut", "longueur_km": L, "altitude_depart_m": round(float(z[0])), "altitude_arrivee_m": round(float(z[-1])), "altitude_min_m": round(float(z.min())), "altitude_max_m": round(float(z.max())),
        "montee_cumulee_m": round(float(dz[dz > 0].sum())), "descente_cumulee_m": round(float(-dz[dz < 0].sum())), "pente_moyenne_pct": round(float((z[-1] - z[0]) / (L * 10)), 1), "largeur_moyenne_m": round(float(R["largeur_m"][k].mean()), 1), "largeur_5_95_pct_m": [round(float(v), 1) for v in np.percentile(R["largeur_m"][k], (5, 95))],
        "virages_de_plus_de_30_degres": len(virages), "virages_de_plus_de_60_degres": int(sum(abs(v) >= 60 for v in virages)), "depart_lat_lon": [round(float(lat[0]), 6), round(float(lon[0]), 6)], "arrivee_lat_lon": [round(float(v), 6) for v in ll.transform(x[-1], y[-1])[::-1]],
        "carte": {"fichier": "T_NotreDameDOrgnonCarte.jpg", "cote_px": COTE_PX, "m_par_px": round(m, 5), "cote_m": cote, "ouest_est_l93": [x0, x0 + cote], "sud_nord_l93": [y1 - cote, y1], "coins_lon": [round(float(v), 6) for v in a], "coins_lat": [round(float(v), 6) for v in b], "tous_les_m": 50,
                  "trace_px": [[round(float((u - x0) / m), 1), round(float((y1 - v) / m), 1)] for u, v in zip(X, Y)]},
        "profil": {"tous_les_m": 50, "altitude_m": [round(float(v), 1) for v in Z]}}


def carte(c):
    """Photo aérienne IGN (BD ORTHO) sur l'emprise de la carte, en une image."""
    w, e = c["ouest_est_l93"]; s, n = c["sud_nord_l93"]
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": "ORTHOIMAGERY.ORTHOPHOTOS", "STYLES": "", "CRS": "EPSG:2154", "BBOX": f"{w},{s},{e},{n}", "WIDTH": 2 * COTE_PX, "HEIGHT": 2 * COTE_PX, "FORMAT": "image/jpeg"}
    b = urllib.request.urlopen("https://data.geopf.fr/wms-r/wms?" + urllib.parse.urlencode(q), timeout=120).read(); im = Image.open(io.BytesIO(b)).convert("RGB").resize((COTE_PX, COTE_PX), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.12)).enhance(1.08); im.save(UI / c["fichier"], quality=90, optimize=True); return im


def chargement():
    sys.path.insert(0, str(ROOT / "scripts"))
    import chaussee_photos as cp
    import vues_photos as vp
    i = int(np.abs(cp.poses()[3] - PK_CHARGEMENT).argmin()); im = Image.fromarray(np.asarray(vp.image(vp.camera(i, "avant", FOV, 1920, 1080, 3.0), i))[..., 2::-1].copy())
    ImageEnhance.Color(ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.10)).enhance(1.05)).enhance(1.08).save(UI / "T_NotreDameDOrgnonChargement.jpg", quality=90, optimize=True)


def main():
    UI.mkdir(parents=True, exist_ok=True); f = REF / "menu.json"; J = json.loads(f.read_text(encoding="utf-8")); J["calcule"] = C = calcule(); f.write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    module("images_rallye").main(); module("plaques_voiture").main(); tout = "tout" in sys.argv[1:]
    if tout or not (UI / C["carte"]["fichier"]).exists():
        carte(C["carte"])
    if tout:
        chargement()
    print({k: v for k, v in C.items() if k not in ("carte", "profil", "_note")})


if __name__ == "__main__":
    main()
