"""Masque de roche nue à 50 cm (cycle 2 de La Sainte Baume, 20/11/2026).

Essai en jeu du 20/11/2026 : les grands talus du bord de route sont des plans lisses ; la roche relevée ne montait qu'à
la hauteur notée sur la vidéo (1 à 5 m) alors que le LiDAR y voit des fronts de 6 à 30 m. Pour faire monter la roche
sur toute la hauteur du front, SANS la poser sur la garrigue qui couvre une partie de ces pentes, chaque point du couloir
reçoit une « part de roche nue » entre 0 et 1 :
  - pente du MNT LiDAR (base 1 m) : 0 sous PENTE[0], 1 au-delà de PENTE[1] ;
  - arbres : hauteur MNS - MNT ; 1 sous MNH[0], 0 au-delà de MNH[1] (seuil haut : sur un front raide, MNS et MNT se
    décalent et la « hauteur de végétation » y vaut souvent 1 à 3 m sans aucune plante ; vu au PK 1 700) ;
  - vigueur (NDVI de l'ortho IRC, moyenne à 50 cm) : 1 sous NDVI[0], 0 au-delà de NDVI[1].
Produit des trois, adouci (filtre médian 3 x 3 puis moyenne 3 x 3 : les touffes isolées ne trouent pas la roche).

Sortie : data/processed/roche_nue_50cm.tif (float32, 0 à 1, même grille que le MNT LiDAR à 50 cm).
Usage : python scripts/outils/roche_nue.py
"""
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from scipy import ndimage as ndi

RACINE = Path(__file__).resolve().parents[2]
RAW = RACINE / "data" / "raw"
PENTE = (32.0, 42.0)      # degrés
MNH = (2.5, 4.0)          # m : seuls les vrais arbres écartent la roche (sur un front raide, MNS - MNT est faussé)
NDVI = (0.06, 0.16)


def rampe(x, a, b, inverse=False):
    r = np.clip((x - a) / (b - a), 0.0, 1.0)
    r = r * r * (3 - 2 * r)
    return 1.0 - r if inverse else r


def main():
    with rasterio.open(RAW / "mnt_lidarhd_50cm.tif") as d:
        mnt = d.read(1).astype(np.float32)
        prof = d.profile
        nd = d.nodata
        shp = mnt.shape
        res = d.transform.a
    valide = np.isfinite(mnt) & ((mnt != nd) if nd is not None else True)
    with rasterio.open(RAW / "mns_lidarhd_50cm.tif") as d:
        mns = d.read(1, out_shape=shp, resampling=Resampling.bilinear).astype(np.float32)
    with rasterio.open(RAW / "ortho_irc_20cm.tif") as d:
        irc = d.read((1, 2), out_shape=(2, *shp), resampling=Resampling.average).astype(np.float32)
    m = np.where(valide, mnt, np.nan)
    gy, gx = np.gradient(np.nan_to_num(m, nan=0.0), res)
    pente = np.degrees(np.arctan(np.hypot(gx, gy)))
    pente = ndi.uniform_filter(pente, 2)                                    # base 1 m
    mnh = np.clip(mns - mnt, 0.0, 40.0)
    ndvi = (irc[0] - irc[1]) / (irc[0] + irc[1] + 1e-6)
    a_irc = irc.sum(0) > 0
    part = rampe(pente, *PENTE) * rampe(mnh, *MNH, inverse=True) * np.where(a_irc, rampe(ndvi, *NDVI, inverse=True), 0.5)
    part = ndi.uniform_filter(ndi.median_filter(part, 3), 3)
    part = np.where(valide, part, 0.0).astype(np.float32)
    prof.update(dtype="float32", count=1, nodata=None, compress="deflate")
    out = RACINE / "data" / "processed" / "roche_nue_50cm.tif"
    with rasterio.open(out, "w", **prof) as d:
        d.write(part, 1)
    raide = pente > PENTE[1]
    print(f"écrit : {out} ; pentes > {PENTE[1]}° : {raide.mean() * 100:.1f} % du couloir, dont roche nue (part > 0,5) : "
          f"{(part[raide] > 0.5).mean() * 100:.0f} %")


if __name__ == "__main__":
    main()
