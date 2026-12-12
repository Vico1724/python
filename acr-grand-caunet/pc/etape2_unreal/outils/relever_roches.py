r"""Relève la forme des parois rocheuses sculptées du jeu (Bollène, Sisteron), sans rien modifier dans le jeu.

Pourquoi (12/12/2026). Jugement du directeur sur nos parois fabriquées : « la qualité est médiocre [...] N'existe-t-il
pas des roches modélisées dans le jeu ? [...] même si ces dernières ont des strates en vrai, elles ne sont pas en
escalier et ce ne sont pas des excroissances ». Le jeu a 119 parois de bord de route sculptées par le studio pour
Bollène (calcaire du sud-est, comme le nôtre), et 33 pour Sisteron : des nappes de roche fracturée de 5 à 200 m de long
et de 4 à 12 m de haut, à 15-45 triangles par m², avec leurs couleurs de sommets (mélange roche nue / roche à lichen /
usure) et les matériaux MI_BolleneRockfaceTrack… (parent MI_BolleneRockfacesParent). On les pose telles quelles le long
de nos parois (scripts/roches_du_jeu.py), désignées par leur chemin, jamais copiées dans le mod.

Ce script lit chaque maillage (acr-ref mesh-uv --out, retouche 0017), mesure sa forme et écrit :
  - <travail>\unreal\lu\roches\obj\*.obj, gabarits\*.npz : sommets et triangles, HORS du dépôt (géométrie du jeu) ;
  - pc/etape2_unreal/releves/roches_du_jeu.json : mesures seulement (longueur, hauteur, courbure, pente du pied,
    inclinaison de la face, densité, échelle des UV, emplacements de matériau) et retenue ou non de chaque pièce.

Usage : python pc/etape2_unreal/outils/relever_roches.py [--exporter]
"""
import argparse
import gzip
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

KIT = Path(__file__).resolve().parents[1]
RACINE = KIT.parents[1]
CATALOGUE = RACINE / "data" / "reference" / "catalogue_jeu_26756580.txt.gz"
SORTIE = KIT / "releves" / "roches_du_jeu.json"
MOTIF = re.compile(r"acr/Content/(Environments/MonteCarloS1Bollene/GeneratedSplits|Props/MonteCarloProps/MonBolRockfaces)/"
                   r"SM_[A-Za-z]*RockfaceTrack[0-9A-Za-z_]*\.uasset$")
# pièces retenues : nappe tournée d'un seul côté, pied régulier, taille et densité de bord de route, UV du carrelage du jeu
RETENUE = {"front_min": 0.80, "res_pied_max_m": 2.6, "longueur_m": (9.0, 135.0), "hauteur_m": (3.0, 12.5), "densite_min": 8.0,
           "uv_m": (2.0, 7.0)}


def lire_obj(p):
    V, F = [], []
    with open(p, encoding="ascii", errors="replace") as f:
        for l in f:
            if l.startswith("v "):
                a = l.split()
                V.append((float(a[1]), float(a[2]), float(a[3])))
            elif l.startswith("f "):
                F.append([int(x.split("/")[0]) - 1 for x in l.split()[1:4]])
    return np.array(V, np.float64) / 100.0, np.array(F, np.int32)


def mesurer(V, F):
    """Axe de la paroi, direction de la face, pied et crête par tranche de 1 m (repère du maillage, mètres)."""
    T = V[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    A = np.linalg.norm(n, axis=1) / 2
    ok = A > 1e-9
    n, A = n[ok] / (2 * A[ok, None]), A[ok]
    nh = n[:, :2] * A[:, None]
    m = nh.sum(0)
    front = float(np.linalg.norm(m) / max(np.linalg.norm(nh, axis=1).sum(), 1e-9))
    # Unreal : repère indirect, triangles vus de face dans le sens horaire -> le produit vectoriel pointe DANS la roche
    f = -m / max(np.linalg.norm(m), 1e-9)                # vers où regarde la face (horizontale)
    a = np.array([-f[1], f[0]])                          # le long de la paroi
    c = V[:, :2].mean(0)
    t, q, z = (V[:, :2] - c) @ a, (V[:, :2] - c) @ f, V[:, 2]
    t0 = float(t.min())
    L = float(t.max() - t0)
    nb = max(3, int(L))
    b = np.minimum(((t - t0) / L * nb).astype(int), nb - 1)
    zp, zc, qp, qc = (np.full(nb, np.nan) for _ in range(4))
    for i in range(nb):
        s = b == i
        if s.sum() < 4:
            continue
        zi = z[s]
        lo, hi = np.quantile(zi, 0.06), np.quantile(zi, 0.94)
        zp[i], zc[i] = lo, hi
        qp[i] = np.median(q[s][zi <= lo + 0.05 * (hi - lo) + 1e-6])
        qc[i] = np.median(q[s][zi >= hi - 0.05 * (hi - lo) - 1e-6])
    okb = np.isfinite(zp)
    tb = (np.arange(nb) + 0.5) * L / nb
    h = zc - zp
    pq = np.polyfit(tb[okb], qp[okb], 2)
    pz = np.polyfit(tb[okb], zp[okb], 1)
    pc = np.polyfit(tb[okb], zc[okb], 1)
    recul = float(np.nanmedian(qp - qc))                 # la crête est en retrait du pied de `recul` mètres
    h_med = float(np.nanmedian(h))
    return {"longueur_m": round(L, 1), "hauteur_mediane_m": round(h_med, 2), "hauteur_max_m": round(float(np.nanmax(h)), 2),
            "front": round(front, 2), "courbure_1_m": round(float(2 * pq[0]), 5),
            "res_pied_m": round(float(np.sqrt(np.mean((np.polyval(pq, tb[okb]) - qp[okb]) ** 2))), 2),
            "pente_pied": round(float(pz[0]), 4), "pente_crete": round(float(pc[0]), 4), "recul_m": round(recul, 2),
            "inclinaison_deg": round(float(np.degrees(np.arctan2(h_med, max(recul, 0.05)))), 1),
            "densite_tri_m2": round(len(A) / float(A.sum()), 1), "triangles": int(len(F)),
            "axe": [round(float(x), 5) for x in a], "face": [round(float(x), 5) for x in f],
            "centre_m": [round(float(c[0]), 3), round(float(c[1]), 3)], "t0_m": round(t0, 3),
            "z_crete_mediane_m": round(float(np.nanmedian(zc)), 3), "z_pied_median_m": round(float(np.nanmedian(zp)), 3)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--acr-ref", default=r"Z:\acrxs\bin\acr-ref\acr-ref.exe")
    ap.add_argument("--jeu", default=r"Z:\acrxs\construction\vanilla")
    ap.add_argument("--usmap", default=r"Z:\acrxs\mappings\acr_26756580.usmap")
    ap.add_argument("--travail", default=r"Z:\acrxs\unreal\lu\roches")
    ap.add_argument("--exporter", action="store_true", help="refait les exports (après une mise à jour du jeu)")
    a = ap.parse_args()
    travail = Path(a.travail)
    (travail / "obj").mkdir(parents=True, exist_ok=True)
    (travail / "gabarits").mkdir(parents=True, exist_ok=True)
    with gzip.open(CATALOGUE, "rt", encoding="utf-8") as f:
        chemins = sorted(l.strip() for l in f if MOTIF.search(l.strip()))
    env = {**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}
    pieces = {}
    for ch in chemins:
        nom = ch.rsplit("/", 1)[1][:-len(".uasset")]
        obj = travail / "obj" / f"{nom}.obj"
        args = [a.acr_ref, "mesh-uv", ch, "--limit", "0", "--game", a.jeu, "--usmap", a.usmap]
        if a.exporter or not obj.exists():
            args += ["--out", str(obj)]
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        uv = re.search(r"UV0: .*median metres per unit U ([\d.]+), V ([\d.]+)", r.stdout)
        mats = re.findall(r"^\s+material (\d+) (\S+): (\S*)", r.stdout, re.M)
        if not obj.exists() or not uv:
            print(f"  {nom} : illisible")
            continue
        V, F = lire_obj(obj)
        m = mesurer(V, F)
        m["chemin"] = "/Game/" + ch[len("acr/Content/"):-len(".uasset")]
        m["uv_m"] = [float(uv.group(1)), float(uv.group(2))]
        m["emplacements_de_materiau"] = max(1, len(mats))
        m["materiaux"] = [x[2].split(".")[0] for x in mats]
        R = RETENUE
        m["retenue"] = bool(m["front"] >= R["front_min"] and m["res_pied_m"] <= R["res_pied_max_m"]
                            and R["longueur_m"][0] <= m["longueur_m"] <= R["longueur_m"][1]
                            and R["hauteur_m"][0] <= m["hauteur_mediane_m"] <= R["hauteur_m"][1]
                            and m["densite_tri_m2"] >= R["densite_min"] and R["uv_m"][0] <= m["uv_m"][0] <= R["uv_m"][1]
                            and m["emplacements_de_materiau"] == 1)
        pieces[nom] = m
        np.savez_compressed(travail / "gabarits" / f"{nom}.npz", V=V.astype(np.float32), F=F)
    SORTIE.write_text(json.dumps({
        "source": "maillages du jeu lus par acr-ref mesh-uv (archives d'origine, build 26756580) ; mesures seulement",
        "unite": "mètres, repère du maillage (axes Unreal)", "retenue": RETENUE,
        "lecture": {"axe": "direction horizontale le long de la paroi", "face": "direction horizontale vers laquelle la face regarde",
                    "recul_m": "retrait horizontal de la crête par rapport au pied", "front": "1 = toute la nappe regarde du même côté"},
        "gabarits": str(travail / "gabarits"), "pieces": pieces}, ensure_ascii=False, indent=1), encoding="utf-8")
    ret = [m for m in pieces.values() if m["retenue"]]
    print(f"{len(pieces)} parois du jeu relevées, {len(ret)} retenues ({sum(m['longueur_m'] for m in ret):.0f} m, "
          f"{sum(m['triangles'] for m in ret)} triangles) -> {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
