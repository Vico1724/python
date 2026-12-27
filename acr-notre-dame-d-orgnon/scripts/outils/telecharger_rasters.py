"""Téléchargement rapide des rasters IGN du couloir : quatre dalles à la fois (nouveauté du cloud, 27/12/2026).

Remplace, pour la première collecte, les boucles « une dalle après l'autre » de 03_collecte_rasters.py (MNT, MNS, ortho)
et l'ortho infrarouge que 07_chaussee_precise.py télécharge lui-même. Les fichiers écrits ont les mêmes noms, la même
grille et le même format : la suite de la chaîne ne voit pas la différence. Les orthophotos sont demandées en JPEG (le
flux GeoTIFF de l'ortho reste souvent bloqué depuis le cloud) ; les altitudes restent en GeoTIFF 32 bits.

Usage : python scripts/outils/telecharger_rasters.py [mnt] [mns] [ortho] [irc]      (rien = tout ce qui manque)
"""
from __future__ import annotations

import importlib.util
import io
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
from acr_geo import LAYER_MNS, LAYER_MNT, LAYER_ORTHO, RAW, WMS  # noqa: E402

_s = importlib.util.spec_from_file_location("collecte", ICI / "03_collecte_rasters.py")
collecte = importlib.util.module_from_spec(_s)
_s.loader.exec_module(collecte)

LAYER_IRC = "ORTHOIMAGERY.ORTHOPHOTOS.IRC"
CONNEXIONS = 4
ELEV = dict(compress="deflate", predictor=3, zlevel=6)
JPG = dict(compress="jpeg", photometric="ycbcr", jpeg_quality=88)
QUOI = {
    "mnt": (LAYER_MNT, "mnt_lidarhd_50cm.tif", 0.5, "image/geotiff", 1, "float32", -9999.0, ELEV),
    "mns": (LAYER_MNS, "mns_lidarhd_50cm.tif", 0.5, "image/geotiff", 1, "float32", -9999.0, ELEV),
    "ortho": (LAYER_ORTHO, "ortho_20cm.tif", 0.2, "image/jpeg", 3, "uint8", None, JPG),
    "irc": (LAYER_IRC, "ortho_irc_20cm.tif", 0.2, "image/jpeg", 3, "uint8", None, JPG),
}


def dalle(layer, x, y, cote, res, fmt):
    import requests
    p = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": layer, "STYLES": "", "CRS": "EPSG:2154",
         "BBOX": f"{x},{y},{x + cote},{y + cote}", "WIDTH": round(cote / res), "HEIGHT": round(cote / res), "FORMAT": fmt}
    for essai in range(6):
        try:
            r = requests.get(WMS, params=p, timeout=45, headers={"User-Agent": "acr-stage-geodata/1.0"})
            if r.ok and r.headers.get("content-type", "").startswith("image/"):
                return r.content
            err = f"HTTP {r.status_code} {r.text[:80]}"
        except requests.RequestException as e:
            err = str(e)[:120]
        time.sleep(1.5 * (essai + 1))
    raise RuntimeError(f"dalle {layer} {x},{y} : {err}")


def mosaique(nom):
    layer, fichier, res, fmt, bandes, dtype, nodata, extra = QUOI[nom]
    t0 = time.time()
    (x0, y0, x1, y1), todo = collecte.tiles(collecte.axis_line(), collecte.BUFFER_RAW)
    cote = collecte.TILE
    n = round(cote / res)
    profil = dict(driver="GTiff", width=round((x1 - x0) / res), height=round((y1 - y0) / res), count=bandes, dtype=dtype,
                  crs="EPSG:2154", transform=from_origin(x0, y1, res, res), tiled=True, blockxsize=512, blockysize=512,
                  nodata=nodata, BIGTIFF="IF_SAFER", **extra)
    tmp = RAW / (fichier + ".partiel.tif")
    with ThreadPoolExecutor(CONNEXIONS) as ex, rasterio.open(tmp, "w", **profil) as dst:
        for (tx, ty), brut in zip(todo, ex.map(lambda p: dalle(layer, p[0], p[1], cote, res, fmt), todo)):
            with rasterio.open(io.BytesIO(brut)) as src:
                a = src.read()[:bandes]
            if nodata is not None:
                a = np.where(a < -1000, nodata, a)
            dst.write(a.astype(dtype), window=rasterio.windows.Window(round((tx - x0) / res), round((y1 - ty - cote) / res), n, n))
    tmp.replace(RAW / fichier)
    print(f"{fichier} : {len(todo)} dalles en {time.time() - t0:.0f} s, {(RAW / fichier).stat().st_size / 1e6:.0f} Mo", flush=True)


if __name__ == "__main__":
    voulu = sys.argv[1:] or [k for k, v in QUOI.items() if not (RAW / v[1]).exists()]
    for k in voulu:
        mosaique(k)
