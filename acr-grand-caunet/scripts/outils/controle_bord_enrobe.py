"""Contrôle hors jeu du bord de l'enrobé en relief (BORD_RELIEF de scripts/16_paquet_unreal.py, 11/12/2026).

Coupes en travers tous les 25 m de PK, des deux côtés, de -0,3 à 3 m du bord de l'enrobé (pas de 1 cm), sur :
  - la chaussée (bords de data/processed/chaussee_precise.csv, la route physique et visible, inchangée) ;
  - le liseré d'enrobé et sa tranche (maillages SM_GrandCaunetRoadEdge_* du paquet) ;
  - le terrain visible abaissé (maillages SM_GrandCaunetSol_* du paquet ; à défaut, terrain_sol.glb abaissé par le même
    code que 16, BordRelief) et le terrain d'origine (modele/terrain_sol.glb, le même que la collision de 08/09).
Mesures :
  - marche = bord de l'enrobé moins terrain visible, 5 cm au-delà du pied de la tranche (min, médiane, max) ;
  - terrain qui dépasse : terrain visible au-dessus du liseré (entre le bord et le pied de la tranche), ou au-dessus du
    bord de l'enrobé à moins de 0,5 m (talus montant) ;
  - jour sous la tranche : terrain plus bas que le pied de la jupe (trou visible) ;
  - écart au terrain physique : abaissement maximal, et abaissement restant à 2,5 m du bord (doit être nul).
Sorties : figures/bord_relief/controle.json et deux à trois coupes dessinées (coupe_PK*.png).

Usage : python scripts/outils/controle_bord_enrobe.py [paquet_unreal]
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
_spec = importlib.util.spec_from_file_location("paquet16", RACINE / "scripts" / "16_paquet_unreal.py")
p16 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p16)
SORTIE = RACINE / "figures" / "bord_relief"
PAS_PK, D = 25.0, np.round(np.arange(-0.30, 3.0001, 0.01), 3)


class Surface:
    """Altitudes dans des triangles (Lambert-93, z) : la plus haute (ou la plus basse) des faces qui contiennent le point."""

    def __init__(self, T):
        self.T = T
        c = T[:, :, :2].mean(1)
        self.r = np.max(np.linalg.norm(T[:, :, :2] - c[:, None], axis=2), axis=1)
        self.arbre, self.rmax = cKDTree(c), float(self.r.max()) if len(T) else 0.0

    def z(self, xy, plus_haut=True):
        out = np.full(len(xy), np.nan)
        for q, cand in enumerate(self.arbre.query_ball_point(xy, self.rmax + 1e-3)):
            if not cand:
                continue
            t = self.T[cand]
            a, b, c = t[:, 0, :2], t[:, 1, :2], t[:, 2, :2]
            v0, v1, v2 = b - a, c - a, xy[q] - a
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
            ok = np.abs(den) > 1e-12
            den = np.where(ok, den, 1.0)
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
            v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            dedans = ok & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7)
            if dedans.any():
                zz = (t[:, 0, 2] + u * (t[:, 1, 2] - t[:, 0, 2]) + v * (t[:, 2, 2] - t[:, 0, 2]))[dedans]
                out[q] = zz.max() if plus_haut else zz.min()
        return out


def triangles_du_paquet(paquet, prefixe, ref):
    """Triangles (n, 3, 3) en Lambert-93 des maillages du paquet dont le nom commence par prefixe."""
    man = json.loads((paquet / "manifeste.json").read_text(encoding="utf-8")) if (paquet / "manifeste.json").exists() else None
    elems = man["elements"] if man else json.loads((paquet / "elements.json").read_text(encoding="utf-8"))
    axes = p16.Axes(man["repere"]["axes_import_glb"]["valeur"] if man else "X,Z,Y")
    out = []
    for e in elems:
        if e.get("type") != "StaticMesh" or not e["nom"].startswith(prefixe):
            continue
        for m in p16.lire_glb(paquet / e["fichier"]):
            ue = axes.depuis_fichier(m["pos"]) + np.array(e["acteur"]["position_cm"])
            g = np.column_stack([ue[:, 0], ue[:, 2], ue[:, 1]]) / 100.0
            l93 = np.column_stack([g[:, 0] + ref["x0"], ref["y0"] - g[:, 2], g[:, 1] + ref["z0"]])
            tri = m["idx"][:, [0, 2, 1]] if axes.retourner else m["idx"]
            out.append(l93[tri])
    return np.vstack(out) if out else np.zeros((0, 3, 3))


def triangles_glb(chemin, ref, abaisser=None):
    T = np.vstack([m["pos"][m["idx"]] for m in p16.lire_glb(chemin)]).astype(float)
    if abaisser is not None:
        v = T.reshape(-1, 3)
        v[:, 1] -= abaisser(v)
    return np.stack([T[..., 0] + ref["x0"], ref["y0"] - T[..., 2], T[..., 1] + ref["z0"]], -1)


def main():
    paquet = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "paquet_unreal"
    ref = json.loads((p16.MOD / "repere.json").read_text(encoding="utf-8"))
    ch = p16.m08.chaussee()
    p16.BORD_RELIEF["actif"] = True
    br = p16.bord_relief(ch, ref)
    S = Surface(triangles_du_paquet(paquet, f"SM_{p16.NOM}RoadEdge_", ref))
    T_sol = triangles_du_paquet(paquet, f"SM_{p16.NOM}Sol_", ref)
    source_terrain = "paquet (SM_GrandCaunetSol_*)"
    if not len(T_sol):
        T_sol = p16.Sol().T.astype(float)                  # terrain_sol.glb affiné et abaissé comme dans 16
        T_sol = np.stack([T_sol[..., 0] + ref["x0"], ref["y0"] - T_sol[..., 2], T_sol[..., 1] + ref["z0"]], -1)
        source_terrain = "terrain_sol.glb affiné et abaissé par BordRelief, comme Sol (paquet sans terrain)"
    def pres(T):                       # triangles à moins de 4 m d'un bord de l'enrobé seulement
        d, _ = br.arbre.query(T[:, :, :2].mean(1))
        return T[d < 4.0]
    Ter, Ter0 = Surface(pres(T_sol)), Surface(pres(triangles_glb(p16.MOD / "terrain_sol.glb", ref)))
    print(f"liseré : {len(S.T)} triangles ; terrain : {len(T_sol)} triangles ({source_terrain})")
    # pieds de jupe : sommets les plus bas des faces de la tranche (normale presque horizontale)
    fn = np.cross(S.T[:, 1] - S.T[:, 0], S.T[:, 2] - S.T[:, 0])
    tranche = np.abs(fn[:, 2]) < 0.5 * np.linalg.norm(fn, axis=1)
    pieds = S.T[tranche].reshape(-1, 3)
    pieds = pieds[pieds[:, 2] <= np.repeat(S.T[tranche][:, :, 2].min(1), 3) + 1e-4]
    jour = Ter.z(pieds[:, :2], plus_haut=False) < pieds[:, 2] - 0.002 if len(pieds) else np.zeros(0, bool)
    coupes = []
    pk = ch["pk"]
    for s in np.arange(np.ceil(pk[0] / PAS_PK) * PAS_PK, pk[-1], PAS_PK):
        for cote in ("gauche", "droite"):
            c = br.cotes[cote]
            j = int(np.argmin(np.abs(br.s - s)))
            E, n = c["E"][j], c["n"][j]
            xy = E[:2] + D[:, None] * n
            zs, zt, zt0 = S.z(xy), Ter.z(xy), Ter0.z(xy)
            ls = np.flatnonzero(np.isfinite(zs) & (D >= 0))
            pied = float(D[ls[-1]]) if len(ls) else 0.0
            k5 = int(np.argmin(np.abs(D - (pied + 0.05))))
            plateau = pied - p16.BORD_RELIEF["retrait_m"] - 0.005           # le dessus du liseré, sans la tranche
            dessus = np.where((D >= 0.005) & (D <= plateau), zt - zs, np.nan)
            haut = np.where((D >= 0.0) & (D <= 0.5), zt - E[2], np.nan)
            k25 = int(np.argmin(np.abs(D - 2.5)))
            coupes.append({"pk": float(s), "cote": cote, "liseré": bool(len(ls)), "pied_m": round(pied, 3),
                           "marche_m": float(E[2] - zt[k5]) if np.isfinite(zt[k5]) else None,
                           "talus_d_origine_m": float(zt0[k5] - E[2]) if np.isfinite(zt0[k5]) else None,
                           "terrain_sur_lisere_m": float(np.nanmax(dessus)) if np.isfinite(dessus).any() else None,
                           "terrain_sur_bord_m": float(np.nanmax(haut)) if np.isfinite(haut).any() else None,
                           "abaissement_max_m": float(np.nanmax(zt0 - zt)) if np.isfinite(zt0 - zt).any() else None,
                           "abaissement_2_5m": float(zt0[k25] - zt[k25]) if np.isfinite(zt[k25] * zt0[k25]) else None,
                           "_profil": (xy, zs, zt, zt0, float(E[2]))})
    avec = [c for c in coupes if c["liseré"] and c["marche_m"] is not None]
    m = np.array([c["marche_m"] for c in avec])
    sur = [c for c in coupes if (c["terrain_sur_lisere_m"] or -1) > 0.005]
    bord = [c for c in coupes if (c["terrain_sur_bord_m"] or -1) > 0.0]
    ab = np.array([c["abaissement_max_m"] for c in coupes if c["abaissement_max_m"] is not None])
    ab25 = np.array([c["abaissement_2_5m"] for c in coupes if c["abaissement_2_5m"] is not None])
    bilan = {"source_terrain": source_terrain, "coupes": len(coupes), "coupes_avec_lisere": len(avec),
             "marche_cm": {"min": round(100 * m.min(), 1), "p10": round(100 * np.percentile(m, 10), 1),
                           "mediane": round(100 * np.median(m), 1), "p90": round(100 * np.percentile(m, 90), 1),
                           "max": round(100 * m.max(), 1)} if len(m) else None,
             "marche_negative": {"coupes": int((m < 0).sum()),
                                 "dont_talus_montant": int(sum(1 for c in avec if c["marche_m"] < 0
                                                               and (c["talus_d_origine_m"] or 0) > 0.02))},
             "marche_entre_4_et_7_cm": round(float(((m >= 0.04) & (m <= 0.07)).mean()), 3) if len(m) else None,
             "terrain_au_dessus_du_lisere": [{"pk": c["pk"], "cote": c["cote"], "cm": round(100 * c["terrain_sur_lisere_m"], 1)}
                                             for c in sur],
             "terrain_au_dessus_du_bord_a_moins_de_0_5m": len(bord),
             "jour_sous_la_tranche": {"pieds": int(len(pieds)), "trous": int(jour.sum())},
             "abaissement_cm": {"max": round(100 * ab.max(), 1), "p99": round(100 * np.percentile(ab, 99), 1),
                                "a_2_5m_max": round(100 * ab25.max(), 2)} if len(ab) else None}
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "controle.json").write_text(json.dumps({"bilan": bilan, "coupes": [{k: v for k, v in c.items() if k != "_profil"}
                                                                                 for c in coupes]}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(json.dumps(bilan, ensure_ascii=False, indent=1))
    # coupes dessinées : la médiane, la plus haute et la plus basse des marches
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for v in SORTIE.glob("coupe_PK*.png"):
        v.unlink()
    if len(avec):
        o = np.argsort(m)
        for c in {id(avec[o[len(o) // 2]]): avec[o[len(o) // 2]], id(avec[o[0]]): avec[o[0]], id(avec[o[-1]]): avec[o[-1]]}.values():
            xy, zs, zt, zt0, zE = c["_profil"]
            fig, axes_ = plt.subplots(1, 2, figsize=(12, 3.8), gridspec_kw={"width_ratios": [1.2, 1]})
            for ax, (x0, x1) in zip(axes_, ((-0.15, 0.6), (-0.3, 3.0))):
                f_ = (D >= x0) & (D <= x1)
                ax.plot(D[f_ & (D <= 0)], np.zeros((f_ & (D <= 0)).sum()), color="#333", lw=3,
                        label="chaussée (physique et visible)")
                ax.plot(D[f_], 100 * (zt0 - zE)[f_], color="#999", ls="--", lw=1, label="terrain d'origine (collision)")
                ax.plot(D[f_], 100 * (zt - zE)[f_], color="#6a8f3a", lw=1.6, label="terrain visible abaissé")
                ax.plot(D[f_], 100 * (zs - zE)[f_], color="#222", lw=2.2, label="liseré d'enrobé et tranche")
                ax.set_xlim(x0, x1)
                ax.set_xlabel("distance au bord de l'enrobé (m)")
                ax.grid(alpha=0.3)
                if x1 < 1.0:
                    v = np.concatenate([100 * (zt - zE)[f_], 100 * (zs - zE)[f_], [0.0]])
                    v = v[np.isfinite(v)]
                    ax.set_ylim(max(v.min() - 3, -40), min(v.max() + 3, 40))
                    ax.set_ylabel("altitude - bord (cm)")
                    ax.set_title(f"PK {c['pk']:.0f} {c['cote']} : marche {100 * c['marche_m']:.1f} cm, pied de la "
                                 f"tranche à {100 * c['pied_m']:.0f} cm", fontsize=10)
                else:
                    ax.set_title("même coupe, jusqu'à 3 m", fontsize=10)
                    ax.legend(fontsize=7, loc="best")
            fig.tight_layout()
            fig.savefig(SORTIE / f"coupe_PK{c['pk']:05.0f}_{c['cote']}.png", dpi=110)
            plt.close(fig)


if __name__ == "__main__":
    main()
