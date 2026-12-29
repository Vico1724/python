"""Boucle photo / rendu : la photo 360° et notre décor, vus par la même caméra, côte à côte (27/12/2026).

    python scripts/comparaison_photos.py <dossier> <pk>[:regards] ... [--ech 24] [--taille 960x600] [--fov 85] [--lots 2]
    python scripts/comparaison_photos.py <dossier> tour [--ech ...]      # le tour complet (tous les 100 m + points clés)
    python scripts/comparaison_photos.py <dossier> batiments             # les bâtiments visibles (outils/visibilite_batiments.py)

PK : échelle finale (celle du jeu). regards : a (avant), g (gauche), d (droite), r (arrière) ; « ag » = les deux ; p = panorama de 270°
(gauche, avant et droite sur une seule image) ; le tour complet n'utilise que p.
Écrit dans <dossier> (hors du dépôt) : cameras_N.json, rendus/, et une planche JPEG par vue (photo en haut, rendu en bas).
Le rendu vient de scripts/scene_blender.py (Blender en module Python, environnement /home/user/outils/venv_bpy).
Photos : Région Sud, Panoramax, Etalab 2.0. Soleil des photos : 12/09/2025 vers 14 h 45 UTC (azimut 243°, hauteur 31°),
mesuré sur l'ombre du véhicule ; l'heure écrite dans les photos est en retard de deux heures.
"""
from __future__ import annotations

import argparse
import functools
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve as pr  # noqa: E402
import vues_photos as v  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BPY = Path("/home/user/outils/venv_bpy/bin/python")
REGARD = {"a": "avant", "g": "gauche", "d": "droite", "r": "arriere"}
SOLEIL = (243.0, 31.0)
# Points clés (PK final) : départ, ponts, poste 1, épingles, virages serrés, arrivée, ralentisseur, stop
CLES = {"ponts": [112, 122, 132, 1905, 1915, 3140, 3148], "epingles": [805, 818, 832, 845, 5215, 5228, 5240, 5700, 5735, 5752, 5768],
        "depart": [-25, -5, 5], "arrivee": [5790, 5840, 5856], "stop": [6020, 6140, 6155], "lieux": [990, 1003, 4740]}


PANO = {"az": (-135.0, 135.0), "el": (-35.0, 31.0), "taille": (1560, 382)}


def tour():
    pk = sorted(set(range(0, 6160, 100)) | {k for L in CLES.values() for k in L}); return [(float(k), "p") for k in pk]


def _pano(i):
    """Caméra du panorama : même place que la photo, axe horizontal dans le sens de la course."""
    c = v.camera(i, "avant", 90.0, *PANO["taille"], elevation=0.0); c.update({"regard": "tour", "az": PANO["az"], "el": PANO["el"]}); return c


def azimuts(c):
    """Direction de chaque pixel du panorama, dans la photo d'origine : azimut et élévation (degrés)."""
    import chaussee_photos as cp
    _, q, _, _ = cp.poses(); w, h = c["largeur"], c["hauteur"]; az = np.radians(c["cap_deg"] + c["az"][0] + (np.arange(w) + 0.5) / w * (c["az"][1] - c["az"][0])); el = np.radians(c["el"][1] - (np.arange(h) + 0.5) / h * (c["el"][1] - c["el"][0]))
    d = np.stack([np.sin(az)[None] * np.cos(el)[:, None], np.cos(az)[None] * np.cos(el)[:, None], np.repeat(np.sin(el)[:, None], w, 1)], -1).reshape(-1, 3) @ cp.ori.matrices(q[c["rang"]][None])[0].T
    return np.degrees(np.arctan2(d[:, 0], d[:, 1])).reshape(h, w), np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1))).reshape(h, w)


def photo_pano(c):
    import chaussee_photos as cp
    ids, q, _, _ = cp.poses(); i = c["rang"]; im = v._pano(ids[i], 4); hh, ww = im.shape[:2]; w, h = c["largeur"], c["hauteur"]
    az, el = azimuts(c); x, y = ((az / 360 + 0.5) * ww - 0.5).astype(np.float32), ((0.5 - el / 180) * hh - 0.5).astype(np.float32)
    return cv2.remap(im, x, y, cv2.INTER_AREA, borderMode=cv2.BORDER_WRAP)


def cameras(demandes, taille=(960, 600), fov=85.0):
    L, vus = [], set()
    for k, regards in demandes:
        i = v.pres(float(pr.convertir(np.array([k]), "final", "releve")[0]))
        for q in regards:
            if (i, q) in vus:
                continue
            vus.add((i, q)); c = _pano(i) if q == "p" else v.camera(i, REGARD[q], fov, *taille, elevation=-3.0 if q in "ar" else -2.0); c["pk_final"] = round(float(pr.reperer(np.array([c["position"][:2]]))[0][0]), 1)
            c["nom"] = f"{int(round(c['pk_final'])):05d}_{REGARD.get(q, 'tour')}"; c["soleil"] = SOLEIL; c["rang"] = i; L.append(c)
    return L


def batiments(taille):
    """Une vue braquée sur chaque bâtiment que le pilote peut voir, depuis la photo d'où on le voit le mieux."""
    L = []
    for e in json.loads((ROOT / "data" / "processed" / "visibilite_batiments.json").read_text(encoding="utf-8")):
        if e["vu_sur_m"]:
            i = v.pres(float(pr.convertir(np.array([e["meilleur_pk"]]), "final", "releve")[0])); c = v.camera(i, "avant", 45.0, *taille); d = np.array([*e["centre_l93"], e["sol_m"] + 0.6 * e["hauteur_m"]]) - np.array(c["position"]); h = np.hypot(d[0], d[1])
            c.update({"cap_deg": round(float(np.degrees(np.arctan2(d[0], d[1]))) % 360, 3), "elevation_deg": round(float(np.degrees(np.arctan2(d[2], h))), 3), "fov_deg": round(float(np.clip(2 * np.degrees(np.arctan(16.0 / h)), 24, 75)), 1), "regard": "bati", "pk_final": float(e["meilleur_pk"]), "nom": f"bati_{e['nom'].split()[1].rstrip(',')}", "soleil": SOLEIL, "rang": i}); L.append(c)
    return L


def rendre(cams, D, ech, lots, fils, extra=(), ensemble=2):
    """Un Blender par lot de caméras voisines ; `ensemble` à la fois (4 Go de mémoire chacun)."""
    import mobilier
    D.mkdir(parents=True, exist_ok=True); (D / "personnages.json").write_text(json.dumps([{"actor": p["actor"], "role": p["role"], "x": p["x"], "y": p["y"], "z": p["z_sol"], "cap_deg": p["cap_deg"]} for p in mobilier.personnages()], ensure_ascii=False), encoding="utf-8")
    cams = sorted(cams, key=lambda c: c["pk_final"]); parts = [p for p in np.array_split(np.arange(len(cams)), lots) if len(p)]; P = []
    for n, p in enumerate(parts):
        f = D / f"cameras_{n}.json"; f.write_text(json.dumps([cams[i] for i in p], ensure_ascii=False, indent=1), encoding="utf-8")
        while sum(p.poll() is None for p in P) >= ensemble:
            time.sleep(1.0)
        P.append(subprocess.Popen([str(BPY), str(ROOT / "scripts" / "scene_blender.py"), str(f), str(D / "rendus"), "--ech", str(ech), "--fils", str(fils), *extra], stdout=open(D / f"blender_{n}.log", "w"), stderr=subprocess.STDOUT))
    return [p.wait() for p in P]


BALANCE = {}                                                       # rang de la photo -> gains bleu, vert, rouge


def balance(hdr, photo, c):
    """L'appareil corrige la dominante du ciel ; notre rendu, non. Réglage sur la route, grise dans les deux : mêmes proportions de couleur au bas
    de la vue avant ; les vues de côté du même endroit reprennent ce réglage."""
    if c["regard"] in ("avant", "arriere"):
        h, w = photo.shape[:2]; z = (slice(int(0.80 * h), int(0.97 * h)), slice(int(0.38 * w), int(0.62 * w))); lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)     # noqa: E731
        p, q = np.median(lin(photo[z] / 255.0), (0, 1)) + 1e-4, np.median(hdr[z], (0, 1)) + 1e-5; g = (p / p.mean()) / (q / q.mean()); BALANCE[c["rang"]] = np.clip(g / g[1], 0.5, 2.0) ** 0.5     # à moitié : la route n'est pas partout du même gris
    if c["rang"] in BALANCE:
        return BALANCE[c["rang"]]
    return BALANCE[min(BALANCE, key=lambda k: abs(k - c["rang"]))] if BALANCE else np.ones(3)


def courbe(x):
    """Hautes lumières adoucies comme par l'appareil photo ; la teinte est en grande partie gardée (canal par canal, la terre au soleil virait au jaune)."""
    f = lambda v: np.minimum(v * (1 + v / 6.0) / (1 + v * 0.75), 1.0); m = x.max(-1, keepdims=True); return np.clip(0.65 * x * f(m) / np.maximum(m, 1e-6) + 0.35 * f(x), 0, 1)  # noqa: E731


def developper(hdr, photo):
    """Rendu linéaire -> image : même clarté moyenne que la photo (l'appareil, comme le jeu, règle son exposition), hautes
    lumières adoucies. On compare donc les teintes et les contrastes, pas la clarté d'ensemble."""
    lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)                     # noqa: E731
    h = photo.shape[0]; zone = slice(int(0.30 * h), int(0.80 * h)); L = np.array([0.0722, 0.7152, 0.2126]); hdr = np.nan_to_num(np.maximum(hdr, 0))
    but = float(np.exp(np.log(lin(photo[zone] / 255.0) @ L + 0.01).mean())); k = but / float(np.exp(np.log(hdr[zone] @ L + 1e-3).mean()))
    for _ in range(4):                                             # l'adoucissement assombrit : quelques tours pour retomber juste
        x = hdr * k; y = x * (1 + x / 6.0) / (1 + x * 0.75); k *= but / float(np.exp(np.log(y[zone] @ L + 0.01).mean()))
    y = courbe(hdr * k); s = np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


ROUTE_AU_SOLEIL = np.array([7.0, 5.45, 4.05])          # clarté de l'enrobé éclairé dans nos rendus (R, V, B) : le même soleil dans toutes les vues


def appareil(hdr, c):
    """Rendu -> l'image qu'aurait prise l'appareil du relevé, à cet endroit : pose de chacun de ses cinq objectifs, balance des blancs et courbe de contraste de cette photo
    (lumiere_photos.py). Sans cela, une paroi vue par un objectif très ouvert semblait deux fois plus claire sur la photo que sur le rendu, à couleur pourtant égale."""
    import chaussee_photos as cp
    import lumiere_photos as lp
    G, S0, _ = _lumieres()[cp.poses()[0][c["rang"]]]; v = np.log(np.maximum(np.nan_to_num(hdr[..., ::-1]), 1e-5) / ROUTE_AU_SOLEIL) + S0 + lp.gain(G, azimuts(c)[0]); H, X = lp._H, lp._X; K = 0.375 * H + 0.625 * X; y = np.interp(v @ lp.LUM, H, X)
    for _ in range(16):                                            # la courbe agit sur chaque couleur et sur la clarté d'ensemble : on cherche la clarté qui accorde les deux
        x = np.interp(v - 0.625 * (np.interp(y, X, H) - y)[..., None], K, X); y = 0.5 * (y + np.log(np.exp(x) @ lp.LUM))
    y = np.exp(x[..., ::-1]); return (np.clip(np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055), 0, 1) * 255 + 0.5).astype(np.uint8)


@functools.lru_cache(maxsize=1)
def _lumieres():
    import lumiere_photos as lp
    return lp.lire_table()


def planche(c, D):
    f = D / "rendus" / f"{c['nom']}.hdr"
    if not f.exists():
        return None
    pano = c["regard"] == "tour"; ph = photo_pano(c) if pano else v.image(c, c["rang"]); hdr = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)[..., :3].astype(np.float64); rd = appareil(hdr, c) if pano else developper(hdr * balance(hdr, ph, c), ph); t = f"PK {c['pk_final']:.0f} {c['regard']}"
    if pano:
        for im in (ph, rd):                                                 # repères : gauche, avant, droite
            for a, s in ((-90, "GAUCHE"), (0, "AVANT"), (90, "DROITE")):
                x = int((a - c["az"][0]) / (c["az"][1] - c["az"][0]) * c["largeur"]); cv2.putText(im, s, (x - 32, c["hauteur"] - 8), 0, 0.5, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(im, s, (x - 32, c["hauteur"] - 8), 0, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
    for im, s in ((ph, t + " - PHOTO 09/2025"), (rd, t + " - RENDU")):
        cv2.rectangle(im, (0, 0), (12 + 13 * len(s), 30), (0, 0, 0), -1); cv2.putText(im, s, (8, 22), 0, 0.65, (0, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(ph, "Region Sud, Panoramax, Etalab 2.0", (ph.shape[1] - 300, ph.shape[0] - 8), 0, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
    p = D / f"{c['nom']}.jpg"; cv2.imwrite(str(p), np.vstack([ph, np.full((6, ph.shape[1], 3), 255, np.uint8), rd]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    return p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dossier"); ap.add_argument("quoi", nargs="+"); ap.add_argument("--ech", type=int, default=24); ap.add_argument("--taille", default="960x600")
    ap.add_argument("--fov", type=float, default=85.0); ap.add_argument("--lots", type=int, default=2); ap.add_argument("--fils", type=int, default=2); ap.add_argument("--exclure", default=""); ap.add_argument("--ensemble", type=int, default=2)
    a = ap.parse_args(); D = Path(a.dossier); t = time.time()
    dem = [] if a.quoi == ["batiments"] else tour() if a.quoi == ["tour"] else [(float(q.split(":")[0]), q.split(":")[1] if ":" in q else "agd") for q in a.quoi]
    T = tuple(int(x) for x in a.taille.split("x")); cams = batiments(T) if a.quoi == ["batiments"] else cameras(dem, T, a.fov); extra = ["--passes"] + (["--exclure", a.exclure] if a.exclure else [])
    if a.quoi == ["tour"] and a.lots == 2:
        a.lots = max(2, round(len(cams) / 7))                             # 700 m de décor par Blender
    r = rendre(cams, D, a.ech, a.lots, a.fils, extra, a.ensemble); n = sum(planche(c, D) is not None for c in sorted(cams, key=lambda c: c["regard"] != "avant"))
    print(f"{n} planches sur {len(cams)} dans {D} en {time.time() - t:.0f} s ; codes Blender {r}")


if __name__ == "__main__":
    main()
