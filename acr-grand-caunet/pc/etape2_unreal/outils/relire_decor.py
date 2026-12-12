"""Relit le conteneur du décor (zz_gc_gc_P.*) avec les archives du jeu, hors du jeu, et contrôle ce qui peut l'être.

À lancer après cuire_et_empaqueter.ps1, avant d'installer. Ne modifie rien dans le jeu : il construit une vue de
liens (archives d'origine + mod de l'étape 1 + notre conteneur) et la lit avec acr-ref (CUE4Parse).

Contrôles :
  1. le conteneur ne contient que notre dossier et la cellule du niveau hôte : aucun factice n'est livré ;
  2. le niveau : nombre de maillages posés, d'instances, maillages du jeu désignés ;
  3. sol « façon jeu » : chaque variante MI_Sol_* a pour parent la variante de terrain du jeu, ne porte aucune
     permutation propre, et désigne ses deux masques et la carte ; les masques sont des textures virtuelles au même
     format que ceux du jeu (DXT5, dalles de 128 + 4), et leur contenu relu est celui du fichier source ;
  4. les maillages de sol et d'enrobé ont une couleur de sommet nulle ;
  5. les herbes disparaissent avec la distance et ne portent pas d'ombre, comme celles du jeu ;
  6. les décalques du jeu sur la chaussée : un par ligne du paquet, variantes présentes dans le jeu, taille réglée, et
     végétation qui ne les reçoit pas ;
  7. les véhicules du jeu ont les feux éteints : chaque composant porte la variante « feux éteints » du paquet sur
     l'emplacement des feux, et aucun de ses emplacements (remplacement, sinon matériau du maillage du jeu) n'est rendu
     par une variante dont le static switch UseEmissives est vrai (hérité du parent s'il n'est pas réglé) ;
  8. les parois rocheuses sculptées du jeu (GC_RocheJeu_*) : nombre par maillage et par variante, maillages présents
     dans le jeu, notre variante sur l'emplacement 0, échelles non nulles, tangage, roulis et échelles gardés.
Ce script ne prouve pas l'affichage en jeu.

Usage : python pc/etape2_unreal/outils/relire_decor.py [--conteneur Z:/acrxs/unreal/dist] [--paquet paquet_unreal]
Sortie : pc/etape2_unreal/releves/relecture_decor.json ; code 1 si un contrôle échoue.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

KIT = Path(__file__).resolve().parents[1]
RACINE = KIT.parents[1]
CELLULE = "1LS8FPM8JIMX697U3QIPKC01K"
MASQUE_DU_JEU = "acr/Content/Environments/MonteCarloS1Bollene/TerrainMasks/T_Bollene1001_M1.uasset"
PREFIXE_ROCHE_JEU = "GC_RocheJeu_"            # parois rocheuses sculptées du jeu (construire_niveau.py, 12/12/2026)


def dxt5(data, w, h):
    b = np.frombuffer(data, dtype=np.uint8).reshape(h // 4, w // 4, 16)
    out = np.zeros((h // 4, w // 4, 4, 4, 4), dtype=np.uint8)
    a0, a1 = b[..., 0].astype(np.int32), b[..., 1].astype(np.int32)
    bits = np.zeros(b.shape[:2], dtype=np.uint64)
    for i in range(6):
        bits |= b[..., 2 + i].astype(np.uint64) << np.uint64(8 * i)
    pal = np.zeros(b.shape[:2] + (8,), dtype=np.int32)
    pal[..., 0], pal[..., 1] = a0, a1
    gt = a0 > a1
    for i in range(1, 7):
        pal[..., 1 + i] = np.where(gt, ((7 - i) * a0 + i * a1) // 7, 0)
    for i in range(1, 5):
        pal[..., 1 + i] = np.where(gt, pal[..., 1 + i], ((5 - i) * a0 + i * a1) // 5)
    pal[..., 6] = np.where(gt, pal[..., 6], 0)
    pal[..., 7] = np.where(gt, pal[..., 7], 255)
    c0 = b[..., 8].astype(np.int32) | (b[..., 9].astype(np.int32) << 8)
    c1 = b[..., 10].astype(np.int32) | (b[..., 11].astype(np.int32) << 8)

    def rgb(c):
        return np.stack([((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31], -1)

    p0, p1 = rgb(c0), rgb(c1)
    cp = np.stack([p0, p1, (2 * p0 + p1) // 3, (p0 + 2 * p1) // 3], -2)
    ci = (b[..., 12].astype(np.uint32) | (b[..., 13].astype(np.uint32) << 8) | (b[..., 14].astype(np.uint32) << 16)
          | (b[..., 15].astype(np.uint32) << 24))
    for k in range(16):
        y, x = divmod(k, 4)
        ia = ((bits >> np.uint64(3 * k)) & np.uint64(7)).astype(np.int64)
        ic = ((ci >> np.uint32(2 * k)) & np.uint32(3)).astype(np.int64)
        out[:, :, y, x, 3] = np.take_along_axis(pal, ia[..., None], -1)[..., 0]
        out[:, :, y, x, :3] = np.take_along_axis(cp, ic[..., None, None].repeat(3, -1), -2)[..., 0, :]
    return out.transpose(0, 2, 1, 3, 4).reshape(h, w, 4)


def morton(x, y):
    r = 0
    for i in range(12):
        r |= ((x >> i) & 1) << (2 * i) | ((y >> i) & 1) << (2 * i + 1)
    return r


def lire_masque_vt(ubulk, vt):
    """Niveau le plus fin d'une texture virtuelle DXT5 à une couche, d'après sa description (VTData de CUE4Parse)."""
    d = Path(ubulk).read_bytes()
    dalle, bord, taille = vt["TileSize"], vt["TileBorderSize"], vt["Width"]
    n, t = taille // dalle, dalle + 2 * bord
    octets = (t // 4) ** 2 * 16
    debut = int(vt["Chunks"][vt["ChunkIndexPerMip"][0]]["BulkData"]["OffsetInFile"], 16) + vt["BaseOffsetPerMip"][0]
    img = np.zeros((taille, taille, 4), dtype=np.uint8)
    for y in range(n):
        for x in range(n):
            o = debut + morton(x, y) * octets
            img[y * dalle:(y + 1) * dalle, x * dalle:(x + 1) * dalle] = dxt5(d[o:o + octets], t, t)[bord:-bord, bord:-bord]
    return img


def resume_vt(j):
    t = j[0]
    vt = t.get("VTData") or {}
    def court(v):                    # « TextureAddress::TA_Clamp » (jeu) et « TA_Clamp » (cuisson avec versions)
        return v.split("::")[-1] if isinstance(v, str) else v

    return {"format": t.get("PixelFormat"), "virtuelle": bool(t["Properties"].get("VirtualTextureStreaming")),
            "compression": court(t["Properties"].get("CompressionSettings")), "srgb": t["Properties"].get("SRGB", True),
            "adressage": court(t["Properties"].get("AddressX")), "couches": vt.get("NumLayers"), "dalle": vt.get("TileSize"),
            "bordure": vt.get("TileBorderSize"), "types_de_couche": vt.get("LayerTypes"),
            "codecs": sorted({c for ch in vt.get("Chunks", []) for c in ch.get("CodecType", [])}),
            "octets_par_dalle": vt.get("TileDataOffsetPerLayer")}


def chemin_ue(ref_objet):
    """« /Game/.../MI_X.0 » -> « /Game/.../MI_X » ; None ou vide -> None."""
    c = ((ref_objet or {}).get("ObjectPath") or "").split(".")[0]
    return c or None


def paquet_du_jeu(chemin):
    return "acr/Content/" + chemin[len("/Game/"):] + ".uasset"


def feux_allumes(chemin, exporter, memo):
    """Vrai si la matière du jeu rend des feux : static switch UseEmissives de la variante (bOverride), sinon celui de
    son parent, jusqu'au maître (valeur par défaut, CachedExpressionData). Maîtres des véhicules relus le 15/11/2026 :
    M_NonDriveableVehicleGlass l'a faux par défaut, M_NonDriveableVehicleMain ne l'a pas."""
    if chemin in memo:
        return memo[chemin]
    ex = next((o for o in exporter(paquet_du_jeu(chemin)) if o.get("Type") in ("Material", "MaterialInstanceConstant")), None)
    r = False
    if ex is None:
        r = None                                          # illisible : signalé par l'appelant
    elif ex["Type"] == "Material":
        c = ex.get("CachedExpressionData") or {}
        valeurs = c.get("StaticSwitchValues") or []
        for k, v in c.items():                            # « RuntimeEntries[n] » : la liste des static switch
            noms = [p["Name"] for p in v.get("ParameterInfoSet", [])] if k.startswith("RuntimeEntries") and isinstance(v, dict) else []
            if len(noms) == len(valeurs) and "UseEmissives" in noms:
                r = bool(valeurs[noms.index("UseEmissives")])
                break
    else:
        p = ex.get("Properties") or {}
        sw = {s["ParameterInfo"]["Name"]: s["Value"] for s in (p.get("StaticParametersRuntime") or {}).get("StaticSwitchParameters", [])
              if s.get("bOverride", True)}
        r = bool(sw["UseEmissives"]) if "UseEmissives" in sw else feux_allumes(chemin_ue(p.get("Parent")), exporter, memo)
    memo[chemin] = r
    return r


def controler_feux(j, man, exporter):
    """Contrôle 7 sur le niveau cuit relu (j) : (bilan, erreurs). exporter(chemin du paquet) -> exports du jeu."""
    # véhicules seulement : les parois rocheuses du jeu (GC_RocheJeu_*) ont leur propre contrôle (controler_roches)
    groupes = {e["maillage_jeu"]: e for e in man["elements"] if e["type"] == "InstanceGroup" and e.get("composant") == "acteurs"
               and not e["nom"].startswith(PREFIXE_ROCHE_JEU)}
    if not groupes:
        return {}, []
    vehicules = [o for o in j if o["Type"] == "StaticMeshComponent" and chemin_ue((o.get("Properties") or {}).get("StaticMesh")) in groupes]
    defauts, memo, sans, allumes, erreurs = {}, {}, [], [], []
    for o in vehicules:
        p = o["Properties"]
        sm = chemin_ue(p["StaticMesh"])
        if sm not in defauts:
            ex = next((x for x in exporter(paquet_du_jeu(sm)) if x.get("Type") == "StaticMesh"), None)
            defauts[sm] = [chemin_ue(m.get("MaterialInterface")) for m in ex["Properties"]["StaticMaterials"]] if ex else None
            if ex is None:
                erreurs.append(f"{sm} : maillage du jeu illisible, matériaux par défaut inconnus")
        if defauts[sm] is None:
            continue
        om = [chemin_ue(m) for m in (p.get("OverrideMaterials") or [])]
        effectifs = [om[i] if i < len(om) and om[i] else d for i, d in enumerate(defauts[sm])]
        acteur = (o.get("Outer") or {}).get("ObjectName", "?").rstrip("'").rsplit(".", 1)[-1]
        for m in groupes[sm].get("materiaux_de_remplacement", []):
            if not m.get("materiau_jeu"):
                continue
            if m["emplacement"] >= len(effectifs) or effectifs[m["emplacement"]] != m["materiau_jeu"]:
                sans.append(f"{acteur} ({sm.rsplit('/', 1)[1]}, emplacement {m['emplacement']})")
        lum = [c for c in effectifs if c and feux_allumes(c, exporter, memo) is not False]
        if lum:
            allumes.append(f"{acteur} ({sm.rsplit('/', 1)[1]}) : {lum[0].rsplit('/', 1)[1]}")
    attendus = sum(e["nombre"] for e in groupes.values())
    bilan = {"poses": len(vehicules), "attendus": attendus,
             "par_maillage": {k.rsplit("/", 1)[1]: sum(1 for o in vehicules if chemin_ue(o["Properties"]["StaticMesh"]) == k) for k in groupes},
             "sans_la_variante_feux_eteints": sans[:10], "aux_feux_allumes": allumes[:10],
             "matieres_relues": {c.rsplit("/", 1)[1]: ("illisible" if v is None else "feux allumés" if v else "éteinte") for c, v in sorted(memo.items())}}
    if len(vehicules) != attendus:
        erreurs.append(f"{len(vehicules)} véhicules du jeu posés pour {attendus} attendus")
    if sans:
        erreurs.append(f"{len(sans)} véhicules sans la variante « feux éteints » sur l'emplacement des feux, par exemple {sans[:2]}")
    if allumes:
        erreurs.append(f"{len(allumes)} véhicules aux feux allumés (UseEmissives) ou illisibles, par exemple {allumes[:2]}")
    return bilan, erreurs


def controler_roches(j, man, paquet, tout):
    """Contrôle 8 sur le niveau cuit relu (j) : (bilan, erreurs). Parois rocheuses sculptées du jeu (groupes « acteurs »
    GC_RocheJeu_*) : nombre d'acteurs par (maillage du jeu, variante sur l'emplacement 0) d'après le manifeste, maillages
    présents dans les archives du jeu, variantes présentes, échelles non nulles et uniformes, et tangage, roulis et
    échelles de la table bien gardés (comptes ; la cuisson n'écrit pas une valeur par défaut : rotation nulle, échelle 1).
    Rien à contrôler si le manifeste n'a aucun groupe GC_RocheJeu_."""
    groupes = [e for e in man["elements"] if e["type"] == "InstanceGroup" and e.get("composant") == "acteurs"
               and e["nom"].startswith(PREFIXE_ROCHE_JEU)]
    if not groupes:
        return {}, []
    par_nom = {e["nom"]: e for e in man["elements"]}
    voulus, inclines, mis_a_l_echelle, erreurs = {}, 0, 0, []
    for e in groupes:
        m0 = next((m for m in e.get("materiaux_de_remplacement", []) if int(m["emplacement"]) == 0), None)
        if m0 is None:
            mi = None
        elif m0.get("materiau"):
            mi = (par_nom.get(m0["materiau"]) or {}).get("chemin_ue")
            if mi is None:
                erreurs.append(f"{e['nom']} : variante {m0['materiau']} absente du manifeste")
        else:
            mi = m0.get("materiau_jeu")
        voulus[(e["maillage_jeu"], mi)] = voulus.get((e["maillage_jeu"], mi), 0) + e["nombre"]
        with open(Path(paquet) / e["fichier"], encoding="utf-8") as f:
            for r in csv.DictReader(f):
                inclines += abs(float(r.get("tangage_deg") or 0.0)) > 0.01 or abs(float(r.get("roulis_deg") or 0.0)) > 0.01
                mis_a_l_echelle += abs(float(r.get("echelle") or 1.0) - 1.0) > 1e-3
    maillages = {k[0] for k in voulus}
    roches = [o for o in j if o["Type"] == "StaticMeshComponent" and chemin_ue((o.get("Properties") or {}).get("StaticMesh")) in maillages]
    poses, nulles, non_uniformes, inclines_cuits, echelles_cuites = {}, [], [], 0, 0
    for o in roches:
        p = o["Properties"]
        om = [chemin_ue(m) for m in (p.get("OverrideMaterials") or [])]
        k = (chemin_ue(p["StaticMesh"]), om[0] if om else None)
        poses[k] = poses.get(k, 0) + 1
        acteur = (o.get("Outer") or {}).get("ObjectName", "?").rstrip("'").rsplit(".", 1)[-1]
        s = p.get("RelativeScale3D") or {}
        sx, sy, sz = (float(s.get(c, 1.0)) for c in "XYZ")
        if min(abs(sx), abs(sy), abs(sz)) < 1e-4:
            nulles.append(acteur)
        elif max(sx, sy, sz) - min(sx, sy, sz) > 1e-3 * max(abs(sx), 1.0):
            non_uniformes.append(acteur)
        echelles_cuites += abs(sx - 1.0) > 1e-3
        rot = p.get("RelativeRotation") or {}
        inclines_cuits += abs(float(rot.get("Pitch", 0.0))) > 0.01 or abs(float(rot.get("Roll", 0.0))) > 0.01

    def court(k):
        return f"{k[0].rsplit('/', 1)[1]} + {k[1].rsplit('/', 1)[1] if k[1] else 'sans variante'}"

    attendus = sum(voulus.values())
    bilan = {"poses": len(roches), "attendus": attendus,
             "par_maillage_et_variante": {court(k): [poses.get(k, 0), v] for k, v in sorted(voulus.items(), key=lambda kv: str(kv[0]))},
             "inclines": [inclines_cuits, inclines], "mis_a_l_echelle": [echelles_cuites, mis_a_l_echelle],
             "echelle_nulle": nulles[:10], "echelle_non_uniforme": non_uniformes[:10]}
    if poses != voulus:
        autres = {court(k): v for k, v in poses.items() if k not in voulus}
        manques = {court(k): [poses.get(k, 0), v] for k, v in voulus.items() if poses.get(k, 0) != v}
        erreurs.append(f"{len(roches)} parois du jeu posées pour {attendus} attendues ; écarts (posées, attendues) : "
                       f"{dict(list(manques.items())[:3])}" + (f" ; variantes inattendues : {dict(list(autres.items())[:3])}" if autres else ""))
    absents = sorted(c for c in maillages if paquet_du_jeu(c) not in tout)
    if absents:
        erreurs.append(f"maillages de paroi absents du jeu : {absents[:3]}")
    sans = sorted({k[1] for k in voulus if k[1] and paquet_du_jeu(k[1]) not in tout})
    if sans:
        erreurs.append(f"variantes des parois du jeu absentes du conteneur et du jeu : {sans[:3]}")
    if any(k[1] is None for k in voulus):
        erreurs.append("groupe de parois du jeu sans matériau de remplacement sur l'emplacement 0 dans le manifeste")
    if nulles:
        erreurs.append(f"{len(nulles)} parois du jeu à l'échelle nulle, par exemple {nulles[:2]}")
    if non_uniformes:
        erreurs.append(f"{len(non_uniformes)} parois du jeu à l'échelle non uniforme, par exemple {non_uniformes[:2]}")
    if inclines_cuits != inclines:
        erreurs.append(f"{inclines_cuits} parois du jeu inclinées (tangage ou roulis) dans le niveau pour {inclines} dans les tables")
    if echelles_cuites != mis_a_l_echelle:
        erreurs.append(f"{echelles_cuites} parois du jeu à une échelle autre que 1 dans le niveau pour {mis_a_l_echelle} dans les tables")
    return bilan, erreurs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--conteneur", default=r"Z:\acrxs\unreal\dist")
    ap.add_argument("--nom", default="zz_gc_gc_P")
    ap.add_argument("--paquet", default=str(RACINE / "paquet_unreal"))
    ap.add_argument("--vue-du-jeu", default=r"Z:\acrxs\construction\controle\full", help="archives d'origine + mod de l'étape 1 (liens)")
    ap.add_argument("--travail", default=r"Z:\acrxs\unreal\relecture")
    ap.add_argument("--acr-ref", default=r"Z:\acrxs\bin\acr-ref\acr-ref.exe")
    ap.add_argument("--usmap", default=r"Z:\acrxs\mappings\acr_26756580.usmap")
    # mode ajout (docs/20_plusieurs_speciales.md) : niveau cuit au chemin de la cellule dans la copie de Hafren South
    ap.add_argument("--niveau", default=f"/Game/Levels/WalesS4HafrenSouth/_Generated_/{CELLULE}", help="chemin Unreal du niveau du décor")
    ap.add_argument("--autres", nargs="*", default=[], help="autres conteneurs (chemin sans extension) ajoutés à la vue, "
                    "p. ex. le décor du Grand Caunet dont le niveau d'une spéciale d'essai reprend les éléments")
    a = ap.parse_args()
    trav = Path(a.travail)
    shutil.rmtree(trav, ignore_errors=True)
    vue, seul = trav / "vue" / "acr" / "Content" / "Paks", trav / "seul" / "acr" / "Content" / "Paks"
    vue.mkdir(parents=True)
    seul.mkdir(parents=True)
    for f in (Path(a.vue_du_jeu) / "acr" / "Content" / "Paks").iterdir():
        os.link(f, vue / f.name)
    for f in Path(a.conteneur).glob(a.nom + ".*"):
        os.link(f, vue / f.name)
        os.link(f, seul / f.name)
    for autre in a.autres:
        for f in Path(autre).parent.glob(Path(autre).name + ".*"):
            os.link(f, vue / f.name)
    env = {**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}

    def ref(*args, jeu=vue):
        r = subprocess.run([a.acr_ref, *args, "--game", str(jeu.parents[2]), "--usmap", a.usmap], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
        return r.stdout

    def exporter(chemin):
        return json.loads(ref("export", chemin))

    erreurs, bilan = [], {}
    liste = [l.strip() for l in ref("list", jeu=seul).splitlines() if l.strip().startswith("acr/")]
    hors = [l for l in liste if "/Environments/GrandCaunet/" not in l and CELLULE not in l]
    bilan["conteneur"] = {"fichiers": len(liste), "hors_de_notre_dossier": len(hors)}
    if hors:
        erreurs.append(f"fichiers livrés hors de notre dossier : {hors[:3]}")

    # niveau
    ref("export-many", "--filter", "^acr/Content/" + re.escape(a.niveau[len("/Game/"):]) + "\\.umap$", "--out", str(trav / "niveau"))
    niv = max(trav.joinpath("niveau").rglob("*.umap.json"), key=lambda f: f.stat().st_size)
    j = json.loads(niv.read_text(encoding="utf-8-sig"))
    smc = [o for o in j if o["Type"] == "StaticMeshComponent" and (o.get("Properties") or {}).get("StaticMesh")]
    hism = [o for o in j if "InstancedStaticMeshComponent" in o["Type"] and (o.get("Properties") or {}).get("StaticMesh")]
    par = {}
    for o in hism:
        k = o["Properties"]["StaticMesh"]["ObjectPath"].split(".")[0]    # un même maillage peut avoir deux composants
        par[k] = par.get(k, 0) + len(o.get("PerInstanceSMData", []))    # (pin de la forêt et pin de bord de route)
    man = json.loads((Path(a.paquet) / "manifeste.json").read_text(encoding="utf-8"))
    # groupes « acteurs » (véhicules du jeu) : un acteur de maillage par ligne, pas d'instances
    attendu_m = (sum(1 for e in man["elements"] if e["type"] == "StaticMesh" and e.get("acteur"))
                 + sum(e["nombre"] for e in man["elements"] if e["type"] == "InstanceGroup" and e.get("composant") == "acteurs"))
    attendu_i = sum(e["nombre"] for e in man["elements"] if e["type"] == "InstanceGroup" and e.get("composant") != "acteurs")
    bilan["niveau"] = {"maillages_poses": len(smc), "attendus": attendu_m, "instances": sum(par.values()), "attendues": attendu_i,
                       "composants_d_instances": len(hism),
                       "instances_hors_vegetation": {k.rsplit("/", 1)[1]: v for k, v in par.items() if "/Foliage/" not in k}}
    if len(smc) != attendu_m:
        erreurs.append(f"{len(smc)} maillages posés pour {attendu_m} attendus")
    if sum(par.values()) != attendu_i:
        erreurs.append(f"{sum(par.values())} instances pour {attendu_i} attendues")
    # herbes : distances de disparition et ombre, comme dans le jeu
    # (par dossier : pour les buissons, l'import choisit le maillage dans le dossier d'après la taille de l'arbuste)
    # Un même dossier du jeu peut servir à deux groupes réglés différemment (pins du bord de route, avec ombre et sans
    # limite ; pins des versants, sans ombre et masqués au loin) : chaque composant doit porter l'un des réglages
    # prévus pour son dossier, et chaque réglage prévu doit être porté par un composant au moins.
    voulu = {}
    for e in man["elements"]:
        if e["type"] == "InstanceGroup":
            voulu.setdefault(e["maillage_jeu"].rsplit("/", 1)[0], set()).add(tuple(e.get("distances_de_disparition_cm") or ()))
    voulu = {k: v for k, v in voulu.items() if any(v)}
    mal, vus = [], {k: set() for k in voulu}
    bilan["niveau"]["composants_a_disparition_reglee"] = 0
    for o in hism:
        chemin = o["Properties"]["StaticMesh"]["ObjectPath"].split(".")[0]
        dossier = chemin.rsplit("/", 1)[0]
        if dossier in voulu:
            p = o["Properties"]
            d = tuple(x for x in (p.get("InstanceStartCullDistance"), p.get("InstanceEndCullDistance")) if x)
            if d:
                bilan["niveau"]["composants_a_disparition_reglee"] += 1
            if d not in voulu[dossier] or (d and p.get("bCastDynamicShadow", True)):
                mal.append(chemin.rsplit("/", 1)[1])
            vus[dossier].add(d)
    mal += [f"{k.rsplit('/', 1)[1]} : aucun composant avec {list(d)}" for k, v in voulu.items() for d in v if d and d not in vus[k]]
    bilan["niveau"]["herbes_mal_reglees"] = mal
    if mal:
        erreurs.append(f"herbes sans distance de disparition ou avec ombre : {mal}")
    tout = {l.strip() for l in ref("list").splitlines()}
    absents = [k for k in par if "acr/Content/" + k[len("/Game/"):] + ".uasset" not in tout]
    if absents:
        erreurs.append(f"maillages d'instances absents du jeu : {absents[:3]}")
    # décalques du jeu sur la chaussée (groupes « DecalGroup », depuis le 15/11/2026) : un DecalActor par ligne, qui désigne
    # la variante de décalque du jeu (présente dans les archives du jeu, jamais dans notre conteneur) ; et, comme chez le
    # studio, la végétation à disparition réglée (herbes, buissons, feuilles) ne reçoit pas les décalques
    groupes_d = [e for e in man["elements"] if e["type"] == "DecalGroup"]
    if groupes_d:
        dec = [o for o in j if o["Type"] == "DecalComponent" and (o.get("Properties") or {}).get("DecalMaterial")]
        par_d = {}
        for o in dec:
            k = o["Properties"]["DecalMaterial"]["ObjectPath"].split(".")[0]
            par_d[k] = par_d.get(k, 0) + 1
        voulu_d = {}
        for e in groupes_d:
            voulu_d[e["materiau_jeu"]] = voulu_d.get(e["materiau_jeu"], 0) + e["nombre"]
        sans_taille = sum(1 for o in dec if not o["Properties"].get("DecalSize"))
        recoivent = [o["Properties"]["StaticMesh"]["ObjectPath"].split(".")[0].rsplit("/", 1)[1] for o in hism
                     if o["Properties"].get("InstanceEndCullDistance") and o["Properties"].get("bReceivesDecals", True)]
        bilan["niveau"]["decalques"] = {"poses": len(dec), "attendus": sum(voulu_d.values()), "par_materiau": par_d,
                                        "sans_taille_propre": sans_taille, "vegetation_qui_recoit_les_decalques": sorted(set(recoivent))}
        if par_d != voulu_d:
            erreurs.append(f"décalques posés {par_d} au lieu de {voulu_d}")
        absents_d = [k for k in par_d if "acr/Content/" + k[len("/Game/"):] + ".uasset" not in tout]
        if absents_d:
            erreurs.append(f"variantes de décalque absentes du jeu : {absents_d}")
        if sans_taille:
            erreurs.append(f"{sans_taille} décalques à la taille par défaut du moteur (DecalSize non réglé)")
        if recoivent:
            erreurs.append(f"végétation qui reçoit les décalques : {sorted(set(recoivent))[:3]}")
    # véhicules du jeu aux feux éteints (15/11/2026, essai de la seizième version : « sur certains véhicules statiques,
    # les clignotants sont allumés ») : comme ceux du studio, chacun porte la variante « …MiscAllLightsOff » du jeu sur
    # l'emplacement des feux (OverrideMaterials), présente dans les archives du jeu et jamais dans notre conteneur
    feux, err_feux = controler_feux(j, man, exporter)
    if feux:
        bilan["niveau"]["vehicules"] = feux
        erreurs += err_feux
        voulues = {m["materiau_jeu"] for e in man["elements"] for m in e.get("materiaux_de_remplacement", []) if m.get("materiau_jeu")}
        absentes = sorted(c for c in voulues if paquet_du_jeu(c) not in tout)
        if absentes:
            erreurs.append(f"variantes « feux éteints » absentes du jeu : {absentes}")
    # parois rocheuses sculptées du jeu (12/12/2026) : acteurs de maillage du jeu, rotation complète, notre variante
    roches, err_roches = controler_roches(j, man, a.paquet, tout)
    if roches:
        bilan["niveau"]["parois_du_jeu"] = roches
        erreurs += err_roches

    # sol « façon jeu »
    sol = man.get("sol", {})
    bilan["sol"] = {"mode": sol.get("mode")}
    if sol.get("mode") == "jeu":
        mis = [e for e in man["elements"] if e["type"] == "MaterialInstance" and e.get("parent_du_jeu")]
        mauvais = []
        for e in mis:
            p = exporter("acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset")[0]["Properties"]
            tex = {t["ParameterInfo"]["Name"]: (t["ParameterValue"] or {}).get("ObjectPath", "").split(".")[0].rsplit("/", 1)[-1]
                   for t in p.get("TextureParameterValues", [])}
            sc = {t["ParameterInfo"]["Name"]: t["ParameterValue"] for t in p.get("ScalarParameterValues", [])}
            ok = (p["Parent"]["ObjectPath"].split(".")[0] == e["parent_du_jeu"] and not p.get("bHasStaticPermutationResource")
                  and all(tex.get(k) == v for k, v in e["parametres_texture"].items())
                  and all(abs(sc.get(k, 1e30) - v) <= 1e-3 * max(1.0, abs(v)) for k, v in e["parametres_scalaires"].items()))
            if not ok:
                mauvais.append(e["nom"])
        bilan["sol"]["variantes"] = len(mis)
        bilan["sol"]["variantes_non_conformes"] = mauvais[:5]
        if mauvais:
            erreurs.append(f"{len(mauvais)} variantes de sol non conformes : {mauvais[:3]}")
        # masques : même format que ceux du jeu, et contenu relu = fichier source
        jeu = resume_vt(exporter(MASQUE_DU_JEU))
        masques = [e for e in man["elements"] if e["type"] == "Texture2D" and e["import"].get("virtual_texture_streaming")]
        differents, ecarts = [], []
        for k, e in enumerate(masques):
            chemin = "acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset"
            jt = exporter(chemin)
            r = resume_vt(jt)
            if r != jeu:
                differents.append((e["nom"], r))
            if k % 10 == 0:                              # contenu : un masque sur dix
                ref("raw", chemin, "--out", str(trav / "brut"))
                img = lire_masque_vt(trav / "brut" / (chemin[:-len(".uasset")] + ".ubulk"), jt[0]["VTData"])
                src = np.asarray(Image.open(Path(a.paquet) / e["fichier"]).convert("RGBA"))
                ecarts.append(float(np.abs(img.astype(np.int32) - src.astype(np.int32)).mean()))
        bilan["sol"]["masques"] = len(masques)
        bilan["sol"]["format_des_masques_du_jeu"] = jeu
        bilan["sol"]["masques_de_format_different"] = [d[0] for d in differents[:5]]
        bilan["sol"]["ecart_moyen_au_fichier_source_sur_255"] = round(max(ecarts), 2) if ecarts else None
        if differents:
            erreurs.append(f"{len(differents)} masques d'un autre format que ceux du jeu, par exemple {differents[0]}")
        if ecarts and max(ecarts) > 6.0:
            erreurs.append(f"masque relu différent de sa source (écart moyen {max(ecarts):.1f} sur 255)")
        # couleurs de sommet des maillages de sol
        sols = [e for e in man["elements"] if e["type"] == "StaticMesh" and e.get("couleur_de_sommet")]
        sans = []
        for e in sols[::5]:
            s = ref("mesh-uv", "acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset", "--limit", "40")
            m = re.search(r"(\d+) vertices.*colours (\d+)", s)
            couleurs = set(re.findall(r"rgba (\d+),(\d+),(\d+),(\d+)", s))
            # une couleur blanche partout n'est pas gardée à la cuisson : c'est la valeur par défaut du moteur
            blanc_omis = bool(m) and m.group(2) == "0" and list(e["couleur_de_sommet"]) == [255, 255, 255, 255]
            if not blanc_omis and (not m or m.group(1) != m.group(2) or couleurs != {tuple(str(v) for v in e["couleur_de_sommet"])}):
                sans.append(e["nom"])
        bilan["sol"]["maillages"] = len(sols)
        bilan["sol"]["maillages_a_mauvaise_couleur_de_sommet"] = sans[:5]
        if sans:
            erreurs.append(f"maillages dont la couleur de sommet n'est pas celle prévue : {sans[:3]}")

    # variantes qui héritent tout d'une variante du jeu (factices.json, role parent_du_jeu) : asphalte, murs
    herite = {}
    for x in json.loads((KIT / "factices.json").read_text(encoding="utf-8"))["factices"]:
        if x.get("role") == "parent_du_jeu":
            for nom in x.get("pour", []):
                herite[nom] = x["objet"]
    mal_herite, vus = [], 0
    utilises = {e.get("materiau") for e in man["elements"] if e["type"] == "StaticMesh" and e.get("acteur")}
    for e in man["elements"]:
        if e["type"] == "MaterialInstance" and e["nom"] in herite and e["nom"] in utilises:
            vus += 1
            p = exporter("acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset")[0]["Properties"]
            if (p["Parent"]["ObjectPath"].split(".")[0] != herite[e["nom"]] or p.get("bHasStaticPermutationResource")
                    or p.get("TextureParameterValues")):
                mal_herite.append(e["nom"])
    bilan["variantes_heritees_du_jeu"] = {"controlees": vus, "non_conformes": mal_herite}
    if mal_herite:
        erreurs.append(f"variantes qui devraient hériter d'un matériau du jeu sans rien régler : {mal_herite}")
    bilan["erreurs"] = erreurs
    # réglages posés sur les matériaux du jeu (data/reference/matieres_du_jeu.json) : la variante cuite doit porter chaque
    # texture du jeu désignée, chaque teinte et chaque nombre ; sinon le factice du parent ne connaissait pas le paramètre
    regles = [e for e in man["elements"] if e["type"] == "MaterialInstance" and e.get("reglages_du_jeu")]
    sols = [e for e in regles if e["nom"].startswith("MI_Sol_")]
    a_voir = [e for e in regles if not e["nom"].startswith("MI_Sol_")] + sols[:3]
    manques = []
    for e in a_voir:
        p = exporter("acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset")[0]["Properties"]
        tex = {t["ParameterInfo"]["Name"]: (t["ParameterValue"] or {}).get("ObjectPath", "").split(".")[0] for t in p.get("TextureParameterValues", [])}
        sc = {t["ParameterInfo"]["Name"]: t["ParameterValue"] for t in p.get("ScalarParameterValues", [])}
        vec = {t["ParameterInfo"]["Name"]: [t["ParameterValue"][c] for c in "RGBA"] for t in p.get("VectorParameterValues", [])}
        r = e["reglages_du_jeu"]
        manques += [f"{e['nom']} : texture {k}" for k, v in r.get("textures", {}).items() if tex.get(k) != v]
        manques += [f"{e['nom']} : nombre {k}" for k, v in r.get("scalaires", {}).items() if abs(sc.get(k, 1e30) - v) > 1e-3 * max(1.0, abs(v))]
        manques += [f"{e['nom']} : teinte {k}" for k, v in r.get("vecteurs", {}).items()
                    if k not in vec or max(abs(x - y) for x, y in zip(vec[k], list(v) + [1.0] * (4 - len(v)))) > 2e-3]
    bilan["reglages_du_jeu"] = {"variantes": len(regles), "controlees": len(a_voir), "manques": manques[:10],
                                "parents": sorted({exporter("acr/Content/" + e["chemin_ue"][len("/Game/"):] + ".uasset")[0]["Properties"]["Parent"]["ObjectPath"].split(".")[0].rsplit("/", 1)[-1] for e in a_voir})}
    if manques:
        erreurs.append(f"{len(manques)} réglages du jeu absents des variantes cuites, par exemple {manques[:3]}")

    (KIT / "releves" / "relecture_decor.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(bilan, ensure_ascii=False, indent=1))
    print("RELECTURE CONFORME" if not erreurs else f"RELECTURE : {len(erreurs)} ERREUR(S)")
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
