"""Vraies plantes du couloir et troncs du projet dans le paquet Unreal (27/12/2026), appelé par 16_paquet_unreal.py.

Une ligne de arbres.csv ou arbustes.csv.gz qui porte un `maillage` (10b_vegetation_reelle.py) est posée telle quelle : modèle, échelle
uniforme, lacet, penchant et rehausse sont déjà choisis. Sous un arbre rehaussé, un tronc à nous monte du sol au feuillage.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
from PIL import Image

import genets
import plantes_du_bord as pb
from acr_geo import ROOT

TEXTURES = ROOT / "data" / "reference" / "textures_projet"
SANS_OMBRE = ("Willow", "WillowFlower")
TAPIS, TAPIS_CM = {"SM_Boxthorn04", "SM_Willow_03b"}, [9000, 13000]      # tapis de sous-bois, moins de 60 cm de haut : dessiné comme l'herbe, sans ombre portée (fluidité)
DISPARITION = {"arbustes": [16000, 22000], "troncs": [24000, 32000]}          # cm ; les arbres n'en ont pas


def _axe_haut(tangage, lacet):
    """Direction « vers le haut » d'une plante penchée, en repère Unreal (même calcul que _axes_ue de 16, roulis nul)."""
    p, y = np.radians(tangage), np.radians(lacet); return np.column_stack([-np.sin(p) * np.cos(y), -np.sin(p) * np.sin(y), np.cos(p)])


# Couleur moyenne des écorces (linéaire R, V, B), lue le 29/12/2026 sur 281 troncs vus à moins de 6,5 m, sous la lumière commune des photos (lumiere_photos.py) : à l'ombre, un
# tronc de chêne rend 0,53 / 0,51 / 0,31 fois l'enrobé, un pin 0,76 / 0,66 / 0,46 ; un tronc droit y voit 0,65 du ciel que voit la route. Les images libres étaient deux fois trop sombres.
TEINTE_ECORCE = {"chene": (0.168, 0.157, 0.103), "pin": (0.243, 0.207, 0.143)}          # un peu moins jaunes que lu : la lumière passe par les feuilles
# Contraste du dessin (puissance appliquée à la clarté) : écart type / moyenne lu à 1 cm près sur 144 chênes (0,25) et 36 pins (0,53) du bord ; les images libres donnaient 0,73 (un chêne
# aux taches blanches de bouleau, vu sur les images du 29/12) et 0,29.
CONTRASTE_ECORCE = {"chene": 0.50, "pin": 1.5}


def image_ecorce(genre):
    """Écorce libre (Poly Haven), ramenée à la couleur et au contraste mesurés ; son dessin ne change pas."""
    x = np.asarray(Image.open(TEXTURES / f"ecorce_{genre}_couleur.jpg").convert("RGB"), np.float32) / 255; x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4); l = np.maximum(x @ np.array([0.2126, 0.7152, 0.0722], np.float32), 1e-3)[..., None]; x = x * (l / l.mean()) ** (CONTRASTE_ECORCE[genre] - 1.0); x = x * (np.array(TEINTE_ECORCE[genre]) / x.mean((0, 1)))
    x = np.clip(x, 0, 1); return Image.fromarray((np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8))


def _ecorce(P, m16, genre):
    nom = f"MI_GC_Ecorce{genre.capitalize()}"
    if nom in P.vus:
        return nom
    T = f"{m16.UE}/Shared/Textures"; P.texture(f"T_GC_Ecorce{genre.capitalize()}", "commun", T, image_ecorce(genre), ["complet"])
    P.texture(f"T_GC_Ecorce{genre.capitalize()}_N", "commun", T, Image.open(TEXTURES / f"ecorce_{genre}_relief.png").convert("RGB"), ["complet"], relief=True)
    if "T_GC_ORM_R230M000" not in P.vus:
        P.texture("T_GC_ORM_R230M000", "commun", T, m16.image_unie((255, 230, 0)), ["complet"])
    P.materiau(nom, f"{m16.UE}/Shared/Materials", {"couleur": f"T_GC_Ecorce{genre.capitalize()}", "orm": "T_GC_ORM_R230M000", "relief": f"T_GC_Ecorce{genre.capitalize()}_N"}, ["complet"], note="écorce des troncs du projet (Poly Haven, CC0)")
    return nom


def troncs_du_projet(P, m16, noms):
    """Déclare les modèles de tronc utilisés ; renvoie {modèle : (chemin Unreal, origine du modèle dans le maillage recentré, cm)}."""
    out = {}
    for m in sorted(noms):
        V, N, U, T = pb.forme_de_tronc(m); mat = _ecorce(P, m16, "pin" if "Pin" in m else "chene"); ue = m16.Axes.ue(V); lo, hi = ue.min(0), ue.max(0)
        e = P.maillage(pb.nom_de_tronc(m), "troncs", f"{m16.UE}/Props/Trunks", V, N, U, T, mat, ["complet"], extra={"modele_d_instances": True}); e["acteur"] = None
        out[m] = (e["chemin_ue"], np.round(np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])))
    return out


def poser(P, m16, ref, sol, pkf, arbres, buissons):
    """Groupes d'instances des vraies plantes et de leurs troncs ; renvoie {nom du groupe : nombre}."""
    cat = m16.catalogue_du_jeu(); bilan = {}

    def lieux(rows, enfonce):
        x, y, z = (np.array([float(r[k]) for r in rows]) for k in ("x_l93", "y_l93", "z_sol_m")); g = m16.m08.to_gltf(np.column_stack([x, y, z]), ref).astype(float); zs = sol(g[:, 0], g[:, 2]); g[:, 1] = np.where(np.isfinite(zs), zs, g[:, 1])
        ue = m16.Axes.ue(g); ue[:, 2] -= 100 * enfonce; lac, tan = (np.array([float(r[k]) for r in rows]) for k in ("lacet_deg", "tangage_deg")); return ue, pkf(g), lac, tan, _axe_haut(tan, lac)

    def groupe(famille, chemin, L, reglages):
        nom = chemin.rsplit("/", 1)[1]; f = Path("instances") / famille / f"{nom}.csv"; (P.sortie / f).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "essence", "diametre_houppier_m", "echelle", "tangage_deg"] + ["roulis_deg"] * (famille == "troncs")); w.writerows(L)
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_{famille.capitalize()}_{nom}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat, "fichier": f.as_posix(), "nombre": len(L), "composant": "HierarchicalInstancedStaticMeshComponent",
                      "collision": "NoCollision", "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel (10b_vegetation_reelle.py)", "retirees_sur_chaussee": 0, "essais": ["complet"]} | reglages); bilan[e["nom"]] = len(L)

    for famille, rows in (("reelles", arbres), ("broussailles", buissons)):
        if not rows:
            continue
        ue, pk, lac, tan, haut = lieux(rows, 0.05); s, re, H = (np.array([float(r[k]) for r in rows]) for k in ("echelle", "rehausse_m", "hauteur_m")); p = ue + haut * (100 * re)[:, None]; p[:, :2] += 100 * np.array([[float(r.get("decale_x_m") or 0), -float(r.get("decale_y_m") or 0)] for r in rows]); p[:, 2] -= 100 * (0.05 * H if famille == "broussailles" else 0); G = {}
        for i, r in enumerate(rows):
            if r["maillage"] == "aucun":                                      # arbre mort : un tronc, pas de feuillage
                continue
            G.setdefault(r["maillage"], []).append([i, f"{p[i, 0]:.1f}", f"{p[i, 1]:.1f}", f"{p[i, 2]:.1f}", r["lacet_deg"], r["hauteur_m"], f"{pk[i]:.0f}", r.get("essence", ""), r.get("diametre_houppier_m") or r.get("diametre_m"), f"{s[i]:.3f}", r["tangage_deg"]])
        if any(genets.DOSSIER in c for c in G):                               # gerbes de genêt du projet (30/12/2026)
            genets.declarer(P, m16, G)
        for chemin, L in sorted(G.items()):
            groupe(famille, chemin, L, {"distances_de_disparition_cm": TAPIS_CM if chemin.rsplit("/", 1)[1] in TAPIS else genets.disparition(chemin) if genets.DOSSIER in chemin else DISPARITION["arbustes"], "ombre_dynamique": chemin.split("/")[-2] not in SANS_OMBRE and chemin.rsplit("/", 1)[1] not in TAPIS} if famille == "broussailles" else {})
        if famille == "reelles":
            sous = [i for i, r in enumerate(rows) if r["tronc"]]; M = troncs_du_projet(P, m16, {rows[i]["tronc"] for i in sous}); G = {}
            for i in sous:
                r = rows[i]; chemin, piv = M[r["tronc"]]; e = float(r["tronc_echelle"]); la, t, ro = float(r.get("tronc_lacet_deg") or lac[i]), float(r.get("tronc_tangage_deg") or tan[i]), float(r.get("tronc_roulis_deg") or 0); X, Y, Z = m16._axes_ue(t, la, ro); q = ue[i] + np.asarray(Z) * 100 * float(r["tronc_base_m"]) + e * (piv[0] * X + piv[1] * Y + piv[2] * Z)
                G.setdefault(chemin, []).append([i, f"{q[0]:.1f}", f"{q[1]:.1f}", f"{q[2]:.1f}", f"{la:.1f}", "1.00", f"{pk[i]:.0f}", r["essence"], "", f"{e:.3f}", f"{t:.1f}", f"{ro:.1f}"])
            for chemin, L in sorted(G.items()):
                groupe("troncs", chemin, L, {"distances_de_disparition_cm": DISPARITION["troncs"], "ombre_dynamique": True})
            import lierre
            lierre.sur_les_troncs(P, m16, rows, ue, lac, tan, pk)                 # gaines de lierre lues sur les photos (29/12/2026)
    print(f"  vraies plantes du couloir : {len(arbres)} arbres, {len(buissons)} buissons, {sum(v for k, v in bilan.items() if k.startswith('GC_Troncs'))} troncs du projet")
    return bilan
