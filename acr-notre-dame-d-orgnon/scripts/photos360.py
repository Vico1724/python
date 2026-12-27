"""Photos 360° Panoramax de la D480 (Région Sud, 12/09/2025, licence Etalab 2.0) : géométrie commune.

Une image équirectangulaire de 12 288 x 6 144 pixels, une tous les 5 m, prises en DESCENDANT. Le centre de l'image regarde
l'azimut publié ; le sens de la course (montée) est à l'opposé. Azimut Panoramax = nord géographique : on le ramène au
quadrillage Lambert-93 (convergence des méridiens, environ 1,9° ici) avant de le comparer aux caps du modèle.

Les images entières ne vont JAMAIS dans le dépôt (public) : elles sont dans PHOTOS (hors du dépôt). Seules la liste
(data/reference/photos_rue_panoramax.csv) et de petits extraits avec leur mention sont versionnés.
Mention obligatoire de tout extrait : « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import csv
import functools
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import OUT, REF, TO_WGS  # noqa: E402

COLLECTION = "1f695b19-d3b9-4a3b-89ef-726f016c76cd"
MENTION = "Région Sud, Panoramax, Etalab 2.0"
PHOTOS = Path(os.environ.get("PHOTOS360", "/home/user/donnees/panoramax"))
LISTE = REF / "photos_rue_panoramax.csv"
HAUTEUR_CAMERA_M = 1.965                          # mesurée au laser sur 1 239 photos (orientation_photos360.py) ; 2,5 m supposés au début


# --- axe ---------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def axe():
    """PK, x, y, cap Lambert (°, 0 = nord) du meilleur axe disponible, au mètre."""
    f = OUT / "chaussee_precise.csv"
    if f.exists():
        with open(f, encoding="utf-8") as h:
            L = list(csv.DictReader(h))
        pk = np.array([float(r["pk_m"]) for r in L]); x = np.array([float(r["x_axe"]) for r in L])
        y = np.array([float(r["y_axe"]) for r in L])
    else:
        with open(OUT / "axe_bdtopo_l93.csv", encoding="utf-8") as h:
            L = list(csv.DictReader(h))
        p = np.array([float(r["pk_m"]) for r in L]); xs = np.array([float(r["x_l93"]) for r in L])
        ys = np.array([float(r["y_l93"]) for r in L])
        pk = np.arange(math.ceil(p[0]), math.floor(p[-1]) + 1.0)
        x, y = np.interp(pk, p, xs), np.interp(pk, p, ys)
    dx = np.gradient(x); dy = np.gradient(y)
    return pk, x, y, np.degrees(np.arctan2(dx, dy)) % 360


def projeter(px, py):
    """(PK, écart latéral > 0 à DROITE dans le sens de la course, cap de la route) du point le plus proche de l'axe."""
    pk, x, y, cap = axe()
    i = int(np.argmin((x - px) ** 2 + (y - py) ** 2))
    j, k = min(i + 1, len(x) - 1), max(i - 1, 0)
    tx, ty = x[j] - x[k], y[j] - y[k]
    n = math.hypot(tx, ty) or 1.0
    tx, ty = tx / n, ty / n
    dx, dy = px - x[i], py - y[i]
    return float(pk[i] + dx * tx + dy * ty), float(dx * ty - dy * tx), float(cap[i])


def convergence(lon, lat):
    """Angle (°) à AJOUTER à un azimut géographique pour obtenir le cap dans le quadrillage Lambert-93."""
    # n = sinus de la latitude du cône sécant du Lambert-93 (0,7256077650), méridien central 3° E
    return -0.7256077650 * (lon - 3.0)


# --- liste ---------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def liste():
    with open(LISTE, encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    for r in L:
        for k in ("pk_m", "ecart_m", "x_l93", "y_l93", "z_gps", "cap_l93_deg"):
            r[k] = float(r[k])
    return L


def par_id(court):
    """Fiche d'une photo d'après le début de son identifiant (8 caractères suffisent)."""
    c = [r for r in liste() if r["id"].startswith(court)]
    if len(c) != 1:
        raise KeyError(f"photo « {court} » : {len(c)} réponse(s)")
    return c[0]


def proche(pk):
    return min(liste(), key=lambda r: abs(r["pk_m"] - pk))


def chemin(r):
    return PHOTOS / "hd" / f"{r['id']}.jpg"


@functools.lru_cache(maxsize=2)
def _ouvrir(nom):
    import cv2
    im = cv2.imread(nom, cv2.IMREAD_COLOR)
    if im is None:
        raise FileNotFoundError(nom)
    return im[:, :, ::-1]


def image(r):
    return _ouvrir(str(chemin(r)))


# --- projections -----------------------------------------------------------------------------------------------------
def pose(r):
    """Position (x, y, hauteur au-dessus de la chaussée) et cap Lambert du CENTRE de l'image (vers la descente)."""
    return r["x_l93"], r["y_l93"], r["cap_l93_deg"]


def vue(r, cap_l93, fov=80.0, largeur=1280, hauteur=720, tangage=0.0):
    """Vue plane : cap Lambert absolu (°), champ horizontal, tangage (+ vers le haut)."""
    import cv2
    im = image(r)
    H, W = im.shape[:2]
    f = (largeur / 2) / math.tan(math.radians(fov) / 2)
    u, v = np.meshgrid(np.arange(largeur) - largeur / 2 + 0.5, np.arange(hauteur) - hauteur / 2 + 0.5)
    X, Y, Z = u / f, np.ones_like(u), -v / f
    t = math.radians(tangage)
    Y, Z = Y * math.cos(t) - Z * math.sin(t), Y * math.sin(t) + Z * math.cos(t)
    lon = np.arctan2(X, Y) + math.radians((cap_l93 - r["cap_l93_deg"] + 540) % 360 - 180)
    lat = np.arctan2(Z, np.hypot(X, Y))
    mx = ((lon / (2 * math.pi) + 0.5) * W) % W
    my = np.clip((0.5 - lat / math.pi) * H, 0, H - 1)
    return cv2.remap(im, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_AREA if fov > 60 else cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_WRAP)


def cap_course(r):
    """Cap Lambert du sens de la course (montée) au droit de la photo."""
    return projeter(r["x_l93"], r["y_l93"])[2]


# --- inventaire et téléchargement -----------------------------------------------------------------------------------
CHAMPS = ["id", "pk_m", "ecart_m", "x_l93", "y_l93", "z_gps", "cap_l93_deg", "date", "licence", "url_hd"]


def inventaire(marge=25.0):
    import requests
    pk, x, y, _ = axe()
    s = requests.Session()
    vus = {}
    for i in range(0, len(pk), 250):
        sx, sy = x[i:i + 251], y[i:i + 251]
        lo0, la0 = TO_WGS.transform(sx.min() - 40, sy.min() - 40)
        lo1, la1 = TO_WGS.transform(sx.max() + 40, sy.max() + 40)
        r = s.get("https://api.panoramax.xyz/api/search", timeout=60, params={
            "bbox": f"{lo0:.6f},{la0:.6f},{lo1:.6f},{la1:.6f}", "limit": 1000, "collections": COLLECTION})
        r.raise_for_status()
        fs = r.json()["features"]
        if len(fs) >= 1000:
            raise SystemExit("zone trop grande : réponse tronquée à 1 000 images")
        for f in fs:
            vus[f["id"]] = f
    from acr_geo import TO_L93
    L = []
    for fid, f in vus.items():
        lon, lat = f["geometry"]["coordinates"][:2]
        px, py = TO_L93.transform(lon, lat)
        p, e, _ = projeter(px, py)
        if abs(e) > marge or p < pk[0] - 5 or p > pk[-1] + 5:
            continue
        ex = f["properties"].get("exif", {})
        n, d = (ex.get("Exif.GPSInfo.GPSAltitude", "0/1").split("/") + ["1"])[:2]
        az = float(f["properties"].get("view:azimuth") if f["properties"].get("view:azimuth") is not None
                   else eval(ex["Exif.GPSInfo.GPSImgDirection"]))
        n2, d2 = (ex.get("Exif.GPSInfo.GPSImgDirection", f"{az}/1").split("/") + ["1"])[:2]
        az = float(n2) / float(d2)                                   # plus fin que l'azimut arrondi de l'API
        L.append({"id": fid, "pk_m": round(p, 2), "ecart_m": round(e, 2), "x_l93": round(px, 2), "y_l93": round(py, 2),
                  "z_gps": round(float(n) / float(d), 2), "cap_l93_deg": round((az + convergence(lon, lat)) % 360, 2),
                  "date": f["properties"].get("datetime", "")[:19], "licence": f["properties"].get("license", ""),
                  "url_hd": f["assets"]["hd"]["href"]})
    L.sort(key=lambda r: r["pk_m"])
    with open(LISTE, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=CHAMPS); w.writeheader(); w.writerows(L)
    trous = [(a["pk_m"], b["pk_m"]) for a, b in zip(L, L[1:]) if b["pk_m"] - a["pk_m"] > 12]
    print(f"{len(L)} photos, PK {L[0]['pk_m']} à {L[-1]['pk_m']} ; dates {sorted({r['date'][:10] for r in L})} ; "
          f"licences {sorted({r['licence'] for r in L})} ; trous > 12 m : {trous}")


def telecharger(connexions=8, un_sur=1):
    import requests
    from concurrent.futures import ThreadPoolExecutor
    import time
    (PHOTOS / "hd").mkdir(parents=True, exist_ok=True)
    todo = [r for r in liste()[::un_sur] if not chemin(r).exists()]
    t0 = time.time(); fait = [0, 0]

    def un(r):
        for k in range(5):
            try:
                q = requests.get(r["url_hd"], timeout=60); q.raise_for_status()
                if q.content[:2] != b"\xff\xd8" or q.content[-2:] != b"\xff\xd9":
                    raise ValueError("JPEG incomplet")
                tmp = chemin(r).with_suffix(".part"); tmp.write_bytes(q.content); tmp.replace(chemin(r))
                fait[0] += 1; fait[1] += len(q.content)
                if fait[0] % 100 == 0:
                    print(f"{fait[0]}/{len(todo)} photos, {fait[1] / 1e9:.2f} Go, {time.time() - t0:.0f} s", flush=True)
                return True
            except Exception as e:                                     # noqa: BLE001 - réseau : on réessaie
                err = e; time.sleep(2 * (k + 1))
        print("ÉCHEC", r["id"], err, flush=True)
        return False
    with ThreadPoolExecutor(connexions) as ex:
        ok = sum(ex.map(un, todo))
    print(f"FIN : {ok}/{len(todo)} photos téléchargées, {fait[1] / 1e9:.2f} Go en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    a = sys.argv[1:] or ["inventaire"]
    if a[0] == "inventaire":
        inventaire()
    elif a[0] == "telecharger":
        telecharger(un_sur=int(a[1]) if len(a) > 1 else 1)
    elif a[0] == "vue":        # vue <id|PK> <cap relatif à la course> [champ] [tangage] [sortie]
        import cv2
        r = par_id(a[1]) if not a[1].lstrip("-").isdigit() or len(a[1]) >= 8 else proche(float(a[1]))
        v = vue(r, cap_course(r) + float(a[2]), float(a[3]) if len(a) > 3 else 80, tangage=float(a[4]) if len(a) > 4 else 0)
        out = a[5] if len(a) > 5 else str(PHOTOS / f"vue_{r['id'][:8]}_{a[2]}.jpg")
        cv2.imwrite(out, v[:, :, ::-1]); print(out, json.dumps({k: r[k] for k in ("id", "pk_m", "ecart_m")}))
