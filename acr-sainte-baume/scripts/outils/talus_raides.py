"""Talus raides du bord de route d'après le MNT LiDAR, comparés aux parois rocheuses relevées.

Cycle 2 de La Sainte Baume (20/11/2026) : en jeu, plusieurs grands talus du bord de route sont des plans lisses
texturés (terrain du couloir, pas de 1 m) au lieu de roche. Pour chaque côté, tous les 2 m de PK, le profil en travers
du MNT à 50 cm est lu de 0 à 30 m au-delà du bord de chaussée : on garde la hauteur gagnée et la pente moyenne là où
le terrain monte. Un « talus raide » : au moins 3 m de montée à plus de 40° de pente moyenne dans les 30 m.
Les tronçons consécutifs (trous de moins de 8 m comblés, au moins 10 m de long) sont comparés à parois_rocheuses.json.

Sortie : data/processed/talus_raides.json (tronçons, hauteur, pente, couverture par une paroi relevée et son genre).
Usage : python scripts/outils/talus_raides.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import rasterio

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
import mobilier  # noqa: E402

PAS = 2.0
PORTEE = 30.0
DO = 0.5
H_MIN, PENTE_MIN = 2.5, 38.0


def main():
    route = mobilier.Route()
    with rasterio.open(RACINE / "data" / "raw" / "mnt_lidarhd_50cm.tif") as d:
        Z, tr = d.read(1).astype(np.float64), d.transform
        nd = d.nodata

    def z_at(x, y):
        c, l = (x - tr.c) / tr.a - 0.5, (y - tr.f) / tr.e - 0.5
        c0, l0 = np.floor(c).astype(int), np.floor(l).astype(int)
        ok = (c0 >= 0) & (l0 >= 0) & (c0 + 1 < Z.shape[1]) & (l0 + 1 < Z.shape[0])
        c0, l0 = np.clip(c0, 0, Z.shape[1] - 2), np.clip(l0, 0, Z.shape[0] - 2)
        fc, fl = c - c0, l - l0
        v = (Z[l0, c0] * (1 - fc) * (1 - fl) + Z[l0, c0 + 1] * fc * (1 - fl) + Z[l0 + 1, c0] * (1 - fc) * fl + Z[l0 + 1, c0 + 1] * fc * fl)
        bad = ~ok | (Z[l0, c0] == nd) if nd is not None else ~ok
        return np.where(bad, np.nan, v)

    parois = json.loads((RACINE / "data" / "reference" / "parois_rocheuses.json").read_text(encoding="utf-8"))["parois"]
    OO = np.arange(0.0, PORTEE + 1e-6, DO)
    sortie = {"regle": f"montée >= {H_MIN} m à pente moyenne >= {PENTE_MIN}° dans les {PORTEE} m au-delà du bord ; pas {PAS} m", "troncons": []}
    pks = np.arange(0.0, float(route.pk[-1]), PAS)
    for cote in ("gauche", "droite"):
        H, P = np.zeros(len(pks)), np.zeros(len(pks))
        for i, s in enumerate(pks):
            x, y, zb, _ = route.point(s, cote, 0.0)
            x1, y1, _, _ = route.point(s, cote, 1.0)
            n = np.array([x1 - x, y1 - y])
            n /= max(np.linalg.norm(n), 1e-9)
            z = z_at(x + n[0] * OO, y + n[1] * OO)
            if not np.isfinite(z).any():
                continue
            z = z - zb
            ok = np.isfinite(z)
            if ok.sum() < 4:
                continue
            z = np.interp(OO, OO[ok], z[ok])
            # front raide continu : pente locale (sur 1 m) > PENTE_MIN, commencé à moins de 4 m du bord,
            # interrompu par plus de 2 m moins raides
            pl = np.degrees(np.arctan2(np.diff(z), DO))
            raide_c = pl > PENTE_MIN
            h, debut, mou, L = 0.0, None, 0.0, 0.0
            for j in range(len(pl)):
                if raide_c[j]:
                    if debut is None:
                        if OO[j] > 4.0:
                            break
                        debut = j
                    h += z[j + 1] - z[j]
                    L += DO
                    mou = 0.0
                elif debut is not None:
                    mou += DO
                    if mou > 2.0:
                        break
                    h += max(z[j + 1] - z[j], 0.0)
                    L += DO
            H[i] = h
            P[i] = float(np.degrees(np.arctan2(h, max(L, 1e-6)))) if L > 0 else 0.0
        raide = (H >= H_MIN) & (P >= PENTE_MIN)
        # combler les trous courts, ôter les tronçons courts
        idx = np.flatnonzero(raide)
        if not len(idx):
            continue
        groupes, deb, prec = [], idx[0], idx[0]
        for k in idx[1:]:
            if (k - prec) * PAS > 8.0:
                groupes.append((deb, prec))
                deb = k
            prec = k
        groupes.append((deb, prec))
        for a, b in groupes:
            p0, p1 = float(pks[a]), float(pks[b])
            if p1 - p0 < 10.0:
                continue
            couvert = []
            for e in parois:
                if e["cote"] != cote:
                    continue
                q0, q1 = (float(x) for x in (e.get("pk_corrige_m") or (e["pk_debut_m"], e["pk_fin_m"])))
                inter = min(p1, q1) - max(p0, q0)
                if inter > 0:
                    couvert.append({"pk": [q0, q1], "genre": e["genre"], "hauteur_m": e.get("hauteur_corrigee_m") or e["hauteur_m"], "part": round(inter / (p1 - p0), 2)})
            part = min(1.0, sum(c["part"] for c in couvert if c["genre"] != "eboulis"))
            sl = slice(a, b + 1)
            sortie["troncons"].append({"cote": cote, "pk_debut_m": p0, "pk_fin_m": p1, "longueur_m": p1 - p0,
                                       "hauteur_mediane_m": round(float(np.median(H[sl])), 1), "hauteur_max_m": round(float(H[sl].max()), 1),
                                       "pente_mediane_deg": round(float(np.median(P[sl])), 0),
                                       "part_couverte_par_paroi": round(part, 2), "parois": couvert})
    T = sortie["troncons"]
    T.sort(key=lambda t: t["pk_debut_m"])
    lg = sum(t["longueur_m"] for t in T)
    lg_nc = sum(t["longueur_m"] * (1 - t["part_couverte_par_paroi"]) for t in T)
    sortie["bilan"] = {"troncons": len(T), "longueur_m": round(lg), "longueur_sans_paroi_m": round(lg_nc),
                       "hauteur_relevee_vs_lidar": "voir parois[].hauteur_m contre hauteur_mediane_m"}
    (RACINE / "data" / "processed" / "talus_raides.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sortie["bilan"], ensure_ascii=False))
    for t in T:
        hp = ",".join(f"{c['genre']}:{c['hauteur_m']}" for c in t["parois"])
        print(f"{t['cote']:6s} {t['pk_debut_m']:7.0f}-{t['pk_fin_m']:7.0f} L{t['longueur_m']:5.0f} h{t['hauteur_mediane_m']:5.1f}/{t['hauteur_max_m']:5.1f} {t['pente_mediane_deg']:3.0f}° couvert {t['part_couverte_par_paroi']:.2f} {hp}")


if __name__ == "__main__":
    main()
