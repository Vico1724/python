#!/usr/bin/env python3
"""Relevé automatique d'images de rue le long d'une spéciale (comme les téléchargements IGN).

Lit le tracé calculé par l'étape 2 du projet (data/processed/axe_bdtopo_l93.csv, calage_es.json,
points_officiels_recales.csv, carrefours_es.csv), choisit les positions à photographier, puis télécharge
pour chacune l'image de rue la plus proche dans TROIS directions (vues de 90° : gauche, avant, droite ;
règle du directeur du 27/11/2026) :

  - départ : PK -200 à +20 tous les 15 m ;
  - arrivée : ± 100 m tous les 20 m ;
  - point stop : ± 50 m tous les 25 m ;
  - chaque carrefour : au carrefour, et 15 m avant pour une route revêtue qui débouche ;
  - en option, toute la spéciale tous les --pas mètres, et des PK donnés à la main (--pk) ;
  - les lignes de départ, d'arrivée et le point stop, ainsi que les PK de --pk, ont en plus la vue arrière.

Plafond : --max-images (500 par défaut) images au total pour la spéciale, déjà présentes comprises, ce qui tient
aussi dans le quota Google de 500 requêtes par jour. Les vues sont prises par ordre d'utilité : départ, arrivée,
stop, carrefours, PK demandés, puis le parcours (vues avant d'abord, vues de côté ensuite). Ce qui dépasse le
plafond n'est pas pris ; le script le dit.

Sources :
  - google    : Street View Static API. Clé enregistrée par configurer_cle_google.ps1 dans
                ~/.cle_google_streetview.txt (ou variable d'environnement GOOGLE_MAPS_API_KEY) ; le directeur la crée
                lui-même (references/cle_google_streetview.md). Les métadonnées sont gratuites ; chaque image
                compte dans le quota de l'API.
  - panoramax : photos de rue libres (instance fédérée api.panoramax.xyz, dont celle de l'IGN). Sans clé.
                Couverture plus faible en campagne.
  - auto      : google si la clé existe, sinon panoramax ; un point sans image google est cherché sur panoramax.

Les images vont HORS du dépôt (par défaut <dossier du directeur>/<id>_streetview/) et ne vont jamais dans le mod :
ce sont des références de forme et de teinte pour les agents de relevé (references/releves_video.md, § 4).
Le script reprend là où il s'est arrêté (les images déjà présentes ne sont pas retéléchargées).

Sorties : une image par capture (PK+0068_avant.jpg), index.json (une entrée par capture, au schéma des
« captures » de zone_depart.json) et des planches par zone (planche_depart_1.jpg…), à donner aux agents à la
place des images une à une : 4 positions par planche, une ligne par position, colonnes gauche, avant, droite,
arrière.

Usage :
  python releve_streetview.py <dossier du projet acr-<id>> [--sortie DOSSIER] [--source auto|google|panoramax]
                              [--pas 100] [--pk 1250 3600] [--max-images 500] [--plan]
  --plan : liste les vues prévues sans rien télécharger (celles au-delà du plafond sont signalées).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AGENT = "releve-speciale/1.0"
GOOGLE_META = "https://maps.googleapis.com/maps/api/streetview/metadata"
GOOGLE_IMG = "https://maps.googleapis.com/maps/api/streetview"
PANORAMAX = "https://api.panoramax.xyz/api/search"
RAYON_M = 30            # distance maximale entre le point voulu et la prise de vue
TAILLE = 640            # côté des images google, et largeur des vues découpées dans les panoramas
REGARDS = {"avant": 0, "droite": 90, "arriere": 180, "gauche": -90}
VUES = ("gauche", "avant", "droite")      # trois vues par position (directeur, 27/11/2026)
COLONNES = ["gauche", "avant", "droite", "arriere"]     # ordre des vues d'une position (planches, index)
ZONES = ["depart", "arrivee", "stop", "carrefours", "demandes", "parcours"]    # ordre d'utilité, pour le plafond
MAX_IMAGES = 500                          # plafond par défaut : images au total pour la spéciale


# --- tracé -----------------------------------------------------------------------------------------------------------
class Axe:
    def __init__(self, projet: Path):
        p = projet / "data" / "processed"
        f = p / "axe_bdtopo_l93.csv"
        if not f.exists():
            sys.exit(f"{f} introuvable : lancer d'abord l'étape 2 (scripts/02_trace_es.py) du projet")
        with open(f, encoding="utf-8") as h:
            rows = [r for r in csv.DictReader(h)]
        self.pk = [float(r["pk_m"]) for r in rows]
        self.lon = [float(r["lon"]) for r in rows]
        self.lat = [float(r["lat"]) for r in rows]
        cal = json.loads((p / "calage_es.json").read_text(encoding="utf-8"))
        self.arrivee = float(cal["arrivee_calee"]["pk_m"])
        self.stop = None
        po = p / "points_officiels_recales.csv"
        if po.exists():
            with open(po, encoding="utf-8") as h:
                for r in csv.DictReader(h):
                    if r["role"] == "point_stop":
                        self.stop = float(r["pk_mesure_m"])
        self.carrefours = []
        ca = p / "carrefours_es.csv"
        if ca.exists():
            with open(ca, encoding="utf-8") as h:
                for r in csv.DictReader(h):
                    self.carrefours.append((float(r["pk_m"]), r["cote"], (r.get("nature") or "").strip()))

    def point(self, k: float) -> tuple[float, float]:
        k = min(max(k, self.pk[0]), self.pk[-1])
        lo, hi = 0, len(self.pk) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            if self.pk[m] <= k:
                lo = m
            else:
                hi = m
        t = 0.0 if self.pk[hi] == self.pk[lo] else (k - self.pk[lo]) / (self.pk[hi] - self.pk[lo])
        return (self.lon[lo] + t * (self.lon[hi] - self.lon[lo]), self.lat[lo] + t * (self.lat[hi] - self.lat[lo]))

    def cap(self, k: float) -> float:
        """Cap vrai (degrés depuis le nord, sens horaire) de la route au PK k, dans le sens de la course."""
        (lo1, la1), (lo2, la2) = self.point(k - 8), self.point(k + 8)
        return azimut(lo1, la1, lo2, la2)


def azimut(lo1, la1, lo2, la2) -> float:
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360


def distance_m(lo1, la1, lo2, la2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(la1), math.radians(la2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def ecart_angle(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


# --- points à photographier ------------------------------------------------------------------------------------------
def plan(axe: Axe, pas: float, pk_main: list[float]) -> list[dict]:
    pts: dict[tuple, dict] = {}

    def ajouter(k, regard, zone):
        if not (axe.pk[0] <= k <= axe.pk[-1]):
            return
        cle = (round(k / 5) * 5, regard)
        pts.setdefault(cle, {"pk": round(k), "regard": regard, "zone": zone})

    def position(k, zone, arriere=False):
        for r in VUES + (("arriere",) if arriere else ()):
            ajouter(k, r, zone)

    for k in range(-200, 21, 15):
        position(k, "depart")
    position(0, "depart", arriere=True)
    A = axe.arrivee
    for d in range(-100, 101, 20):
        position(A + d, "arrivee")
    position(A, "arrivee", arriere=True)
    if axe.stop is not None:
        for d in range(-50, 51, 25):
            position(axe.stop + d, "stop")
        position(axe.stop, "stop", arriere=True)
    for k, cote, nature in axe.carrefours:
        if nature.lower().startswith("route") and "empierr" not in nature.lower():   # route revêtue : vue d'approche
            position(k - 15, "carrefours")
        position(k, "carrefours")
    if pas > 0:
        k = 0.0
        while k <= A:
            position(k, "parcours")
            k += pas
    for k in pk_main:
        position(k, "demandes", arriere=True)
    out = sorted(pts.values(), key=lambda p: (p["pk"], COLONNES.index(p["regard"])))
    for p in out:
        p["lon"], p["lat"] = axe.point(p["pk"])
        p["cap_route_deg"] = round(axe.cap(p["pk"]), 1)
        p["cap_regard_deg"] = round((p["cap_route_deg"] + REGARDS[p["regard"]]) % 360, 1)
    return out


def utilite(p: dict) -> tuple:
    """Ordre de prise sous le plafond : zones par utilité ; sur le parcours, toutes les vues avant avant les vues de
    côté (si le plafond coupe, il reste au moins une vue avant tous les --pas mètres)."""
    z = ZONES.index(p["zone"]) if p["zone"] in ZONES else len(ZONES)
    cote = p["zone"] == "parcours" and p["regard"] != "avant"
    return (z, cote, p["pk"], COLONNES.index(p["regard"]))


# --- réseau ----------------------------------------------------------------------------------------------------------
def lire(url: str, essais: int = 3) -> bytes:
    for i in range(essais):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if i == essais - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError("inaccessible")


def google(p: dict, cle: str) -> tuple[bytes, dict] | None:
    q = {"location": f"{p['lat']:.7f},{p['lon']:.7f}", "radius": RAYON_M, "source": "outdoor", "key": cle}
    meta = json.loads(lire(GOOGLE_META + "?" + urllib.parse.urlencode(q)))
    if meta.get("status") != "OK":
        return None
    lo, la = meta["location"]["lng"], meta["location"]["lat"]
    q2 = {"size": f"{TAILLE}x{TAILLE}", "pano": meta["pano_id"], "heading": p["cap_regard_deg"], "fov": 90, "pitch": 0,
          "key": cle}
    img = lire(GOOGLE_IMG + "?" + urllib.parse.urlencode(q2))
    return img, {"source": "google", "id_image": meta["pano_id"], "date_prise": meta.get("date"),
                 "lat_prise": la, "lon_prise": lo, "distance_m": round(distance_m(p["lon"], p["lat"], lo, la), 1),
                 "attribution": meta.get("copyright", "© Google")}


def panoramax(p: dict) -> tuple[bytes, dict] | None:
    d_lat = RAYON_M / 111320.0
    d_lon = d_lat / max(math.cos(math.radians(p["lat"])), 0.1)
    bbox = f"{p['lon'] - d_lon:.7f},{p['lat'] - d_lat:.7f},{p['lon'] + d_lon:.7f},{p['lat'] + d_lat:.7f}"
    res = json.loads(lire(PANORAMAX + "?" + urllib.parse.urlencode({"bbox": bbox, "limit": 100})))
    meilleur = None
    for f in res.get("features", []):
        lo, la = f["geometry"]["coordinates"][:2]
        pr = f.get("properties", {})
        fov = (pr.get("pers:interior_orientation") or {}).get("field_of_view")
        sphere = fov is not None and fov >= 300
        az = pr.get("view:azimuth")
        d = distance_m(p["lon"], p["lat"], lo, la)
        if d > RAYON_M:
            continue
        if not sphere:
            if az is None or ecart_angle(az, p["cap_regard_deg"]) > 50:
                continue
            score = d + 0.3 * ecart_angle(az, p["cap_regard_deg"])
        else:
            score = d
        if meilleur is None or score < meilleur[0]:
            meilleur = (score, f, sphere, d)
    if meilleur is None:
        return None
    _, f, sphere, d = meilleur
    pr, assets = f["properties"], f.get("assets", {})
    href = (assets.get("hd") or assets.get("sd") or {}).get("href")
    if not href:
        return None
    img = lire(href)
    if sphere:
        img = vue_dans_panorama(img, (p["cap_regard_deg"] - (pr.get("view:azimuth") or 0)) % 360)
    lo, la = f["geometry"]["coordinates"][:2]
    return img, {"source": "panoramax", "id_image": f.get("id"), "date_prise": pr.get("datetime"),
                 "lat_prise": la, "lon_prise": lo, "distance_m": round(d, 1),
                 "attribution": f"{pr.get('license') or 'licence de la photo'} — {', '.join(a.get('name', '') for a in f.get('providers', [])) or 'Panoramax'}",
                 "panorama_360": sphere}


def vue_dans_panorama(data: bytes, lacet_deg: float) -> bytes:
    """Découpe dans un panorama équirectangulaire une vue de 90° centrée sur le lacet voulu (0 = centre de l'image)."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = im.size
    cx = int((0.5 + lacet_deg / 360.0) * w) % w
    demi = w // 8                                   # 45° de part et d'autre
    y0, y1 = int(h * 0.25), int(h * 0.75)           # ± 45° autour de l'horizon
    large = Image.new("RGB", (2 * w, h))
    large.paste(im, (0, 0))
    large.paste(im, (w, 0))
    x0 = cx - demi + (w if cx - demi < 0 else 0)
    vue = large.crop((x0, y0, x0 + 2 * demi, y1)).resize((TAILLE, int(TAILLE * (y1 - y0) / (2 * demi))))
    out = io.BytesIO()
    vue.save(out, "JPEG", quality=88)
    return out.getvalue()


# --- planches --------------------------------------------------------------------------------------------------------
def planches(dossier: Path, captures: list[dict]) -> list[str]:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return []
    faites = []
    # une ligne par position (zone, PK), colonnes gauche, avant, droite, arrière ; 4 positions par planche
    par_zone: dict[str, dict[int, dict[str, dict]]] = {}
    for c in captures:
        if c.get("fichier"):
            par_zone.setdefault(c["zone"], {}).setdefault(c["position_pk_m"], {})[c["regard"]] = c
    for f in dossier.glob("planche_*.jpg"):            # anciennes planches (l'ancienne mise en page en faisait plus)
        f.unlink()
    v, h_titre = 320, 24
    for zone, positions in par_zone.items():
        pks = sorted(positions)
        for n in range(0, len(pks), 4):
            lot = pks[n:n + 4]
            pl = Image.new("RGB", (len(COLONNES) * v, len(lot) * (v + h_titre)), "white")
            dr = ImageDraw.Draw(pl)
            for ligne, pk in enumerate(lot):
                for col, regard in enumerate(COLONNES):
                    c = positions[pk].get(regard)
                    if not c:
                        continue
                    im = Image.open(dossier / c["fichier"]).convert("RGB")
                    im.thumbnail((v, v))
                    x, y = col * v, ligne * (v + h_titre)
                    pl.paste(im, (x, y + h_titre))
                    dr.text((x + 4, y + 4), f"PK {pk} {regard} ({c['source']}, {str(c.get('date_prise') or '')[:7]})",
                            fill="black")
            nom = f"planche_{zone}_{n // 4 + 1}.jpg"
            pl.save(dossier / nom, quality=85)
            faites.append(nom)
    return faites


# --- principal -------------------------------------------------------------------------------------------------------
def identifiant(projet: Path) -> str:
    for nom in ("CREATION.json", "speciale.json"):
        f = projet / nom
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("id"):
                return d["id"]
    return projet.name.removeprefix("acr-").replace("-", "_")


FICHIER_CLE = Path.home() / ".cle_google_streetview.txt"     # écrit par configurer_cle_google.ps1, hors de tout dépôt


def lire_cle() -> str:
    """Clé Google : variable d'environnement GOOGLE_MAPS_API_KEY, sinon le fichier ~/.cle_google_streetview.txt."""
    cle = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    if not cle and FICHIER_CLE.exists():
        cle = FICHIER_CLE.read_text(encoding="utf-8-sig").strip()
    return cle


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projet", type=Path)
    ap.add_argument("--sortie", type=Path)
    ap.add_argument("--source", choices=["auto", "google", "panoramax"], default="auto")
    ap.add_argument("--pas", type=float, default=0, help="en plus, toute la spéciale tous les N m (0 = non)")
    ap.add_argument("--pk", type=float, nargs="*", default=[], help="PK à photographier dans les 4 directions")
    ap.add_argument("--max-images", type=int, default=MAX_IMAGES,
                    help=f"plafond d'images pour la spéciale, déjà présentes comprises (défaut {MAX_IMAGES} ; 0 = sans plafond)")
    ap.add_argument("--plan", action="store_true", help="lister les vues prévues sans rien télécharger")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    projet = a.projet.resolve()
    axe = Axe(projet)
    pts = plan(axe, a.pas, a.pk)
    zones, positions = {}, set()
    for p in pts:
        zones[p["zone"]] = zones.get(p["zone"], 0) + 1
        positions.add((p["zone"], p["pk"]))
    print(f"{len(pts)} vues prévues sur {len(positions)} positions : " + ", ".join(f"{z} {n}" for z, n in zones.items()))
    if a.max_images and len(pts) > a.max_images:
        print(f"plafond de {a.max_images} images : {len(pts) - a.max_images} vues au plus ne seront pas prises "
              f"(les dernières par ordre d'utilité : parcours, vues de côté d'abord)")
    if a.plan:
        hors = {id(p) for p in sorted(pts, key=utilite)[a.max_images:]} if a.max_images else set()
        for p in pts:
            print(f"  PK {p['pk']:>6} {p['regard']:<7} cap {p['cap_regard_deg']:>5}°  {p['lat']:.6f}, {p['lon']:.6f}  ({p['zone']})"
                  + ("  au-delà du plafond" if id(p) in hors else ""))
        return

    cle = lire_cle()
    if a.source == "google" and not cle:
        sys.exit("source google demandée, mais aucune clé : lancer configurer_cle_google.ps1 (references/cle_google_streetview.md)")
    sources = ["google", "panoramax"] if (a.source == "auto" and cle) else [a.source if a.source != "auto" else "panoramax"]

    dossier = (a.sortie or projet.parents[2] / f"{identifiant(projet)}_streetview").resolve()
    if dossier.is_relative_to(projet):
        sys.exit("le dossier de sortie doit être hors du projet (les images ne vont jamais dans le dépôt)")
    dossier.mkdir(parents=True, exist_ok=True)
    index_f = dossier / "index.json"
    anciens = {}
    if index_f.exists():
        for c in json.loads(index_f.read_text(encoding="utf-8")).get("captures", []):
            anciens[(c["position_pk_m"], c["regard"])] = c
    print(f"sources : {', '.join(sources)} ; sortie : {dossier}")

    def deja_prise(p: dict) -> dict | None:
        c = anciens.get((p["pk"], p["regard"]))
        return c if c and c.get("fichier") and (dossier / c["fichier"]).exists() else None

    # plafond : images déjà présentes comprises ; les vues manquantes sont prises par ordre d'utilité
    budget = (a.max_images - sum(1 for p in pts if deja_prise(p))) if a.max_images else len(pts)
    captures, sans, reportees, nouvelles = [], [], [], 0
    for i, p in enumerate(sorted(pts, key=utilite), 1):
        nom = f"PK{p['pk']:+05d}_{p['regard']}.jpg"
        if deja_prise(p):
            captures.append(deja_prise(p))
            continue
        if nouvelles >= budget:
            reportees.append(p)
            continue
        trouve = None
        for s in sources:
            try:
                trouve = google(p, cle) if s == "google" else panoramax(p)
            except Exception as e:  # réseau, quota, réponse inattendue : on passe à la source suivante
                print(f"  PK {p['pk']} {p['regard']} : {s} en échec ({e})")
            if trouve:
                break
            time.sleep(0.2)
        c = {"position_pk_m": p["pk"], "regard": p["regard"], "zone": p["zone"], "cap_regard_deg": p["cap_regard_deg"],
             "lat": round(p["lat"], 7), "lon": round(p["lon"], 7), "montre": "", "fichier": None}
        if trouve:
            img, info = trouve
            (dossier / nom).write_bytes(img)
            c.update(info, fichier=nom)
            nouvelles += 1
        else:
            sans.append(p)
        captures.append(c)
        if i % 10 == 0:
            print(f"  {i}/{len(pts)}")
        time.sleep(0.2)

    captures.sort(key=lambda c: (c["position_pk_m"], COLONNES.index(c["regard"])))
    faites = planches(dossier, captures)
    index_f.write_text(json.dumps({
        "projet": str(projet), "sources": sources, "rayon_m": RAYON_M,
        "note": "images de référence pour les relevés : hors dépôt, jamais dans le mod ; « montre » est à remplir par l'agent de relevé",
        "planches": faites, "captures": captures,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    n_ok = sum(1 for c in captures if c.get("fichier"))
    print(f"{n_ok}/{len(pts)} vues ({nouvelles} nouvelles) ; {len(faites)} planches ; index : {index_f}")
    if reportees:
        zr = {}
        for p in reportees:
            zr[p["zone"]] = zr.get(p["zone"], 0) + 1
        print(f"plafond de {a.max_images} images atteint : {len(reportees)} vues non prises ("
              + ", ".join(f"{z} {n}" for z, n in zr.items()) + ") ; --max-images pour aller plus loin, un autre jour "
              "(quota Google de 500 requêtes par jour)")
    if sans:
        print(f"sans image à moins de {RAYON_M} m : " + ", ".join(f"PK {p['pk']} {p['regard']}" for p in sans[:30])
              + (" …" if len(sans) > 30 else ""))
        print("  → demander au directeur ses propres captures pour ces points, ou relancer avec --source google")


if __name__ == "__main__":
    main()
