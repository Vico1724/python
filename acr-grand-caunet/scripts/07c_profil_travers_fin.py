"""Étape 7c : forme fine du profil en travers de la chaussée, mesurée dans le relevé laser.

Le ruban de route (08_modele_3d.route) n'a que trois points en travers : bord, axe, bord. La chaussée est donc faite de
deux pans plans, avec une arête sur l'axe. Munster a environ 14 points sur 4,4 m, et son profil s'écarte des deux pans :
sommet arrondi, creux, bords qui s'affaissent (acr-grand-caunet docs/24 § 24.17). Cette étape mesure la même chose
sur notre route, dans le MNT LiDAR HD 0,5 m, pour que la chaussée physique ait 21 points en travers (un tous les
0,3 m environ) qui ne sont plus sur les deux pans.

Méthode, pour chaque ligne de chaussee_precise.csv (un mètre) :
- profil du MNT de bord à bord, en 41 points (interpolation bilinéaire) ; le MNT d'origine (.original.tif) s'il existe ;
- écart au meilleur toit à deux pans de ce même profil (ajustement robuste : points à plus de 30 mm écartés et
  laissés vides) ; le dévers et le bombement restent donc ceux de chaussee_precise.csv, seule la forme s'ajoute ;
- lissage le long de la route (gaussienne de 4 m, trous ignorés) : bruit de la mesure sous 1 mm, forme gardée ;
  la forme mesurée a un écart type de 6 à 7 mm, comme Munster (docs/24 § 24.17) ;
- pans plans retirés une seconde fois, forme ramenée à 0 sur les 0,3 m de chaque bord (les sommets de bord restent
  ceux du ruban, cousus au terrain), forme nulle sur les tabliers (le MNT y passe sous le pont), raccord sur 5 m ;
- écart borné en douceur à 20 mm (tanh).
Sortie : data/processed/profil_travers_fin.csv (une ligne par ligne de chaussee_precise.csv : PK, demi-largeurs,
dénivelés axe-bords pour le contrôle, puis l'écart en mm aux 21 positions u = -1, -0,9 ... +1, de bord gauche à bord
droit) et profil_travers_fin.json (réglages et mesures). Appliqué à la chaussée physique par
pc/scripts/rugosite_chaussee.py --profil, que lance 4_construire.ps1 ; le décor ne change pas.
"""
import csv
import importlib
import json
import sys
from datetime import datetime

import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter1d, map_coordinates

from acr_geo import OUT, RAW

M08 = importlib.import_module("08_modele_3d")

NU_MES = 41                 # points de mesure en travers
NU = 21                     # points du ruban physique en travers (u = -1 ... +1 par pas de 0,1)
ECART_MAX_M = 0.030         # au-delà, point de MNT écarté (voiture, bordure, végétation, bande de vol)
LISSAGE_M = 4.0             # écart type de la gaussienne le long de la route
BORD_M = 0.3                # forme ramenée à 0 sur cette largeur au bord
RACCORD_M = 5.0             # raccord aux tabliers
BORNE_MM = 20.0             # borne douce de l'écart


def lisse(X, s):
    W = np.isfinite(X).astype(float)
    Y = gaussian_filter1d(np.where(W > 0, X, 0.0), s, axis=0, mode="nearest")
    Ws = gaussian_filter1d(W, s, axis=0, mode="nearest")
    return np.where(Ws > 0.3, Y / np.maximum(Ws, 1e-9), np.nan), Ws


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ch = M08.chaussee()
    n = len(ch["pk"])
    src = RAW / "mnt_lidarhd_50cm.original.tif"
    if not src.exists():
        src = RAW / "mnt_lidarhd_50cm.tif"
    with rasterio.open(src) as s:
        Z, inv = s.read(1).astype(np.float64), ~s.transform
    A, G, D = ch["A"], ch["G"], ch["D"]
    lg = np.linalg.norm(A[:, :2] - G[:, :2], axis=1)
    ld = np.linalg.norm(D[:, :2] - A[:, :2], axis=1)

    def profil(nu):
        u = np.linspace(-1, 1, nu)
        P = np.where(u[None, :, None] < 0, A[:, None, :2] + (A[:, None, :2] - G[:, None, :2]) * u[None, :, None],
                     A[:, None, :2] + (D[:, None, :2] - A[:, None, :2]) * u[None, :, None])
        t = np.where(u[None, :] < 0, u[None, :] * lg[:, None], u[None, :] * ld[:, None])
        return u, P, t

    u, P, t = profil(NU_MES)
    c, r = inv * (P[..., 0].ravel(), P[..., 1].ravel())
    z = map_coordinates(Z, [np.asarray(r) - 0.5, np.asarray(c) - 0.5], order=1, mode="nearest").reshape(n, NU_MES)
    z[z < -1000] = np.nan

    # écart au meilleur toit, ajustement robuste
    e = np.full_like(z, np.nan)
    for i in range(n):
        ok = np.isfinite(z[i])
        if ok.sum() < NU_MES // 2:
            continue
        M = np.stack([np.ones(NU_MES), t[i], np.abs(t[i])], 1)
        w = ok.copy()
        for _ in range(3):
            if w.sum() < 6:
                break
            coef = np.linalg.lstsq(M[w], z[i][w], rcond=None)[0]
            res = z[i] - M @ coef
            w = ok & (np.abs(res) < ECART_MAX_M)
        e[i] = np.where(w, res, np.nan)
    ecartes = float(np.mean(~np.isfinite(e)))

    # tabliers : le MNT n'y est pas la chaussée
    deck = M08.tablier(ch, M08.MNT())
    e[deck] = np.nan

    es, poids = lisse(e, LISSAGE_M)
    # vers les 21 points du ruban (u multiples de 0,1 : un point de mesure sur deux)
    s = es[:, ::2]
    u2, _, t2 = profil(NU)
    # pans plans retirés une seconde fois, puis bords ramenés à 0
    for i in range(n):
        ok = np.isfinite(s[i])
        if ok.sum() < 6:
            s[i] = 0.0
            continue
        M = np.stack([np.ones(NU), t2[i], np.abs(t2[i])], 1)
        coef = np.linalg.lstsq(M[ok], s[i][ok], rcond=None)[0]
        s[i] = np.where(ok, s[i] - M @ coef, 0.0)
    dbord = np.minimum(t2 - t2[:, :1], t2[:, -1:] - t2)
    x = np.clip(dbord / BORD_M, 0, 1)
    s *= x * x * (3 - 2 * x)
    # forme nulle sur les tabliers et là où la mesure manque, raccord progressif
    valide = (~deck) & (poids[:, ::2].mean(1) > 0.5)
    f = gaussian_filter1d(valide.astype(float), RACCORD_M / 2, mode="nearest")
    f = np.clip((f - 0.5) * 2, 0, 1) * valide
    s *= f[:, None]
    s_mm = BORNE_MM * np.tanh(s * 1000 / BORNE_MM)

    # pente en travers ajoutée (sur 0,6 m) : pour comparer à Munster (écart type 2,5 % autour du dévers)
    dt = np.diff(t2, axis=1)
    pente = np.diff(s_mm, axis=1) / 1000 / np.maximum(dt, 1e-6) * 100
    actif = f > 0.99
    mes = {
        "fait_le": datetime.now().isoformat(timespec="seconds"),
        "mnt": src.name, "lignes": n, "points_en_travers": NU, "pas_en_travers_median_m": round(float(np.median((lg + ld) / (NU - 1))), 3),
        "reglages": {"ecart_max_m": ECART_MAX_M, "lissage_m": LISSAGE_M, "bord_m": BORD_M, "raccord_m": RACCORD_M, "borne_mm": BORNE_MM},
        "points_mnt_ecartes": round(ecartes, 4), "lignes_tablier": int(deck.sum()), "lignes_sans_forme": int((f < 0.01).sum()),
        "ecart_type_mm": round(float(s_mm[actif].std()), 2),
        "abs_p50_p90_p99_mm": [round(float(np.percentile(np.abs(s_mm[actif]), q)), 2) for q in (50, 90, 99)],
        "max_mm": round(float(np.abs(s_mm).max()), 2),
        "pente_ajoutee_ecart_type_pct": round(float(pente[actif].std()), 2),
        "forme_mediane_mm": [round(float(v), 2) for v in np.median(s_mm[actif], axis=0)],
    }
    with open(OUT / "profil_travers_fin.csv", "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["pk_m", "demi_largeur_gauche_m", "demi_largeur_droite_m", "dz_axe_gauche_m", "dz_axe_droite_m"]
                   + [f"ecart_mm_u{v:+.1f}" for v in u2])
        for i in range(n):
            w.writerow([f"{ch['pk'][i]:.1f}", f"{lg[i]:.3f}", f"{ld[i]:.3f}", f"{A[i, 2] - G[i, 2]:.3f}", f"{A[i, 2] - D[i, 2]:.3f}"]
                       + [f"{v:.1f}" for v in s_mm[i]])
    (OUT / "profil_travers_fin.json").write_text(json.dumps(mes, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"profil en travers fin : {n} lignes, {NU} points en travers (pas médian {mes['pas_en_travers_median_m']} m), MNT {src.name}")
    print(f"  écart aux deux pans : écart type {mes['ecart_type_mm']} mm, |écart| p50 / p90 / p99 "
          f"{' / '.join(str(v) for v in mes['abs_p50_p90_p99_mm'])} mm, max {mes['max_mm']} mm")
    print(f"  pente en travers ajoutée : écart type {mes['pente_ajoutee_ecart_type_pct']} % ; "
          f"tabliers {mes['lignes_tablier']} lignes, sans forme {mes['lignes_sans_forme']} lignes ; "
          f"points de MNT écartés {100 * ecartes:.1f} %")
    print("  forme médiane (mm) : " + " ".join(f"{v:+.1f}" for v in mes["forme_mediane_mm"]))


if __name__ == "__main__":
    main()
