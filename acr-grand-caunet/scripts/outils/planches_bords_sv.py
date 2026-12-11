"""Planches Street View des bords de route, tous les 50 m (relevé des bords du 11/12/2026).

Pourquoi : l'essai en jeu du 11/12/2026 montre des talus de terre grise uniforme semés de blocs, ou des bancs de roche
isolés, là où Street View montre des affleurements de calcaire fracturé continus de 1 à 3 m avec de la garrigue
dessus ; un sol trop uniforme ; une chaussée au ras du sol sans accotement. Ces planches servent au relevé
data/reference/releve_bords_sv.json (nature du bord, roche, sol, bord de chaussée, des deux côtés).

Pour chaque PK (0 à la fin de chaussee_precise.csv, pas de 50 m) : panorama Google le plus proche (30 m au plus,
métadonnées gratuites), puis trois vues de 90° : à gauche, devant, à droite, par rapport au sens de la course. Le cap
est celui de l'axe du projet au PK du panorama (position de prise de vue projetée sur l'axe, comme
acr-sainte-baume/scripts/outils/planches_triples.py), calculé en coordonnées géographiques (cap vrai).

Images brutes : HORS du dépôt, <dossier du directeur>/grand_caunet_streetview_bords/ (index.json, une image par vue) ;
avant de télécharger, le script cherche la même vue (même panorama, cap à 5° près) dans les autres dossiers
*_streetview*/ du directeur. Planches (1500 px de large) : figures/bords_sv/pk_00350.jpg, fichiers de travail,
avec figures/bords_sv/index.json (PK visé, PK et date du panorama, distance).
Clé Google : celle de skill-speciale-rallye/scripts/releve_streetview.py (~/.cle_google_streetview.txt ou
GOOGLE_MAPS_API_KEY) ; sans clé, le script s'arrête. Chaque vue compte dans le quota (500 images par jour) ;
le script reprend là où il s'est arrêté.

Usage : python scripts/outils/planches_bords_sv.py [--pas 50] [--debut 0] [--fin 7377] [--max-images 460]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer

RACINE = Path(__file__).resolve().parents[2]
DIRECTEUR = RACINE.parents[2]                       # dossier Projet_grand_caunet, hors du dépôt
BRUT = DIRECTEUR / "grand_caunet_streetview_bords"
SORTIE = RACINE / "figures" / "bords_sv"
FICHIER_CLE = Path.home() / ".cle_google_streetview.txt"
META = "https://maps.googleapis.com/maps/api/streetview/metadata"
IMG = "https://maps.googleapis.com/maps/api/streetview"
AGENT = "releve-speciale/1.0"
RAYON_M = 30
TAILLE = 640
VUE = 500                                           # côté d'une vue dans la planche (3 x 500 = 1500 px)
REGARDS = {"gauche": -90, "avant": 0, "droite": 90}


# --- axe du projet ---------------------------------------------------------------------------------------------------
class Axe:
    def __init__(self):
        with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
            r = list(csv.DictReader(f))
        self.pk = np.array([float(z["pk_m"]) for z in r])
        self.xy = np.array([[float(z["x_axe"]), float(z["y_axe"])] for z in r])
        self.vers_geo = Transformer.from_crs(2154, 4326, always_xy=True)
        self.vers_l93 = Transformer.from_crs(4326, 2154, always_xy=True)

    def point(self, k: float) -> tuple[float, float]:
        k = float(np.clip(k, self.pk[0], self.pk[-1]))
        return float(np.interp(k, self.pk, self.xy[:, 0])), float(np.interp(k, self.pk, self.xy[:, 1]))

    def geo(self, k: float) -> tuple[float, float]:
        return self.vers_geo.transform(*self.point(k))

    def pk_de(self, lon: float, lat: float) -> tuple[float, float]:
        """PK du projet d'une position (projection sur l'axe) et distance à l'axe."""
        x, y = self.vers_l93.transform(lon, lat)
        d = np.hypot(self.xy[:, 0] - x, self.xy[:, 1] - y)
        i = int(np.argmin(d))
        return float(self.pk[i]), float(d[i])

    def cap(self, k: float) -> float:
        """Cap vrai de la route au PK k, dans le sens de la course (degrés depuis le nord)."""
        (lo1, la1), (lo2, la2) = self.geo(k - 8), self.geo(k + 8)
        p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
        y = math.sin(dl) * math.cos(p2)
        x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
        return math.degrees(math.atan2(y, x)) % 360


# --- réseau ----------------------------------------------------------------------------------------------------------
def lire(url: str, essais: int = 3) -> bytes:
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError):
            if i == essais - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError("inaccessible")


def lire_cle() -> str:
    cle = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    if not cle and FICHIER_CLE.exists():
        cle = FICHIER_CLE.read_text(encoding="utf-8-sig").strip()
    return cle


def ecart_angle(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def caches_voisins() -> list[tuple[Path, dict]]:
    """Vues déjà téléchargées dans les autres dossiers Street View du directeur (même panorama et même cap)."""
    out = []
    for d in DIRECTEUR.glob("*streetview*"):
        f = d / "index.json"
        if d == BRUT or not f.exists():
            continue
        try:
            for c in json.loads(f.read_text(encoding="utf-8")).get("captures", []):
                if c.get("fichier") and c.get("id_image") and (d / c["fichier"]).exists():
                    out.append((d, c))
        except (OSError, ValueError):
            pass
    return out


# --- planche ---------------------------------------------------------------------------------------------------------
def police(t: int):
    for nom in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nom, t)
        except OSError:
            pass
    return ImageFont.load_default()


def planche(pos: dict, fichier: Path) -> None:
    h_titre = 34
    pl = Image.new("RGB", (3 * VUE, VUE + h_titre), (20, 20, 20))
    dr = ImageDraw.Draw(pl)
    f1, f2 = police(22), police(18)
    for col, regard in enumerate(REGARDS):
        x = col * VUE
        v = pos["vues"].get(regard)
        if v and (BRUT / v).exists():
            im = Image.open(BRUT / v).convert("RGB").resize((VUE, VUE), Image.LANCZOS)
            pl.paste(im, (x, h_titre))
        else:
            dr.text((x + 20, h_titre + VUE // 2), "aucune image", fill="white", font=f1)
        dr.text((x + 8, h_titre + 6), regard.upper(), fill="yellow", font=f1, stroke_width=2, stroke_fill="black")
        dr.line([(x, 0), (x, VUE + h_titre)], fill="white", width=2)
    t = f"PK {pos['pk_m']}"
    if pos.get("pano_pk_m") is not None:
        t += (f"   panorama au PK {pos['pano_pk_m']:.0f} ({pos['pano_ecart_axe_m']:.0f} m de l'axe), "
              f"pris en {pos.get('date_prise') or '?'}, cap route {pos['cap_route_deg']:.0f}°")
    else:
        t += "   pas de panorama à moins de 30 m"
    dr.text((8, 6), t, fill="white", font=f2)
    pl.save(fichier, quality=86)


# --- principal -------------------------------------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pas", type=float, default=50.0)
    ap.add_argument("--debut", type=float, default=0.0)
    ap.add_argument("--fin", type=float)
    ap.add_argument("--max-images", type=int, default=460, help="plafond de nouvelles images pour ce lancement")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    axe = Axe()
    fin = a.fin if a.fin is not None else float(axe.pk[-1])
    cle = lire_cle()
    if not cle:
        sys.exit("aucune clé Google Street View (~/.cle_google_streetview.txt ou GOOGLE_MAPS_API_KEY) : "
                 "voir skill-speciale-rallye/references/cle_google_streetview.md")
    BRUT.mkdir(parents=True, exist_ok=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    idx_f = BRUT / "index.json"
    index = json.loads(idx_f.read_text(encoding="utf-8")) if idx_f.exists() else {}
    positions = {p["pk_m"]: p for p in index.get("positions", [])}
    voisins = caches_voisins()
    nouvelles = reprises = 0

    def enregistrer():
        idx_f.write_text(json.dumps({
            "note": "vues de côté et avant de Google Street View tous les 50 m, pour releve_bords_sv.json ; "
                    "hors dépôt, jamais dans le mod (scripts/outils/planches_bords_sv.py)",
            "rayon_m": RAYON_M, "positions": [positions[k] for k in sorted(positions)]},
            ensure_ascii=False, indent=1), encoding="utf-8")

    k = a.debut
    while k <= fin + 1e-6:
        pk = int(round(k))
        k += a.pas
        pos = positions.get(pk) or {"pk_m": pk, "vues": {}}
        positions[pk] = pos
        if "pano_id" not in pos and "sans_panorama" not in pos:
            lon, lat = axe.geo(pk)
            q = {"location": f"{lat:.7f},{lon:.7f}", "radius": RAYON_M, "source": "outdoor", "key": cle}
            try:
                meta = json.loads(lire(META + "?" + urllib.parse.urlencode(q)))
            except Exception as e:      # réseau : on passe, la relance reprendra
                print(f"  PK {pk} : métadonnées en échec ({e})")
                continue
            if meta.get("status") != "OK":
                pos["sans_panorama"] = meta.get("status")
            else:
                lo, la = meta["location"]["lng"], meta["location"]["lat"]
                ppk, dax = axe.pk_de(lo, la)
                pos.update(pano_id=meta["pano_id"], date_prise=meta.get("date"), lat_prise=la, lon_prise=lo,
                           pano_pk_m=round(ppk, 1), pano_ecart_axe_m=round(dax, 1),
                           cap_route_deg=round(axe.cap(ppk), 1), attribution=meta.get("copyright", "© Google"))
        if "pano_id" in pos:
            for regard, dc in REGARDS.items():
                nom = f"PK{pk:05d}_{regard}.jpg"
                if pos["vues"].get(regard) and (BRUT / nom).exists():
                    continue
                cap = (pos["cap_route_deg"] + dc) % 360
                trouve = next((d / c["fichier"] for d, c in voisins if c["id_image"] == pos["pano_id"]
                               and c.get("cap_regard_deg") is not None and ecart_angle(c["cap_regard_deg"], cap) <= 5), None)
                if trouve:
                    (BRUT / nom).write_bytes(trouve.read_bytes())
                    reprises += 1
                else:
                    if nouvelles >= a.max_images:
                        continue
                    q = {"size": f"{TAILLE}x{TAILLE}", "pano": pos["pano_id"], "heading": round(cap, 1), "fov": 90,
                         "pitch": 0, "key": cle}
                    try:
                        (BRUT / nom).write_bytes(lire(IMG + "?" + urllib.parse.urlencode(q)))
                    except Exception as e:
                        print(f"  PK {pk} {regard} : image en échec ({e})")
                        continue
                    nouvelles += 1
                    time.sleep(0.15)
                pos["vues"][regard] = nom
        planche(pos, SORTIE / f"pk_{pk:05d}.jpg")
        if pk % 500 == 0:
            enregistrer()
            print(f"  PK {pk} ; {nouvelles} images téléchargées, {reprises} reprises des autres dossiers")
    enregistrer()
    lst = [positions[p] for p in sorted(positions)]
    (SORTIE / "index.json").write_text(json.dumps(
        [{"pk_m": p["pk_m"], "fichier": f"pk_{p['pk_m']:05d}.jpg", "pano_pk_m": p.get("pano_pk_m"),
          "pano_ecart_axe_m": p.get("pano_ecart_axe_m"), "date_prise": p.get("date_prise"),
          "vues": sorted(p["vues"]), "sans_panorama": p.get("sans_panorama")} for p in lst],
        ensure_ascii=False, indent=1), encoding="utf-8")
    dates = sorted({p.get("date_prise") for p in lst if p.get("date_prise")})
    manque = [p["pk_m"] for p in lst if len(p["vues"]) < 3]
    print(f"{len(lst)} positions ; {nouvelles} images téléchargées, {reprises} reprises ; dates de prise : {', '.join(dates)}")
    if manque:
        print("positions incomplètes : " + ", ".join(map(str, manque)))
    print(f"planches : {SORTIE}")


if __name__ == "__main__":
    main()
