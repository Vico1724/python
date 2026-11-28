"""Relevé des maillages de végétation du jeu (cycle 7 de La Sainte Baume, 25/11/2026) : écrit releves/vegetation_du_jeu.json.

Pour chaque maillage des dossiers Foliage/Trees et Foliage/GroundCover :
  - "bornes_cm" : les vraies bornes locales (ExtendedBounds). Les arbres de SpeedTree ne sont pas centrés sur leur pied :
    le cube factice, centré, était trop court de 0,5 à 2 m d'un côté (AleppoPine10 : 1,5 m sous le pied ; Olivetree02 :
    1,9 m en largeur). Un composant d'instances calcule son arbre de tri et ses bornes avec le factice ;
  - "emplacements" : les noms des emplacements de matériau, dans l'ordre du jeu (Bark, Bark_Transition, Leaf, ...) ;
  - "materiaux" : le matériau du jeu de chaque emplacement ;
  - "fondu_camera" : les emplacements dont le matériau a le static switch CameraFadeEnable actif (lui-même ou par son
    parent). Ces feuillages s'effacent de 6 m à 2 m de la caméra (« Camera Fade Start » 200, « Camera Fade End » 600 dans
    M_SpeedTree) : « quand je me rapproche de certaines végétations, elles disparaissent » (essai de la v6).

Lecture seule du jeu par acr-ref (CUE4Parse). Usage : python pc/etape2_unreal/outils/relever_vegetation_jeu.py
"""
import glob
import json
import os
import subprocess
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SORTIE = KIT / "releves" / "vegetation_du_jeu.json"
ACR_REF = r"Z:\acrxs\bin\acr-ref\acr-ref.exe"
JEU = ["--game", r"Z:\acrxs\construction\vanilla", "--usmap", r"Z:\acrxs\mappings\acr_26756580.usmap"]
FILTRE_MAILLAGES = r"Foliage/(Trees|GroundCover)/[^/]+/SM_[^/.]+\.uasset$"
FILTRE_MATERIAUX = r"Foliage/(Trees|GroundCover)/[^/]+/M[IA]_[^/.]+\.uasset$"


def exporter(filtre, dossier):
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
    subprocess.run([ACR_REF, "export-many", "--filter", filtre, "--out", dossier, *JEU], check=True, env=env,
                   stdout=subprocess.DEVNULL)


def chemin_jeu(fichier, racine):
    rel = os.path.relpath(fichier, racine).replace(os.sep, "/")
    rel = rel.split(".uasset")[0]
    return "/Game/" + rel[len("acr/Content/"):]


def ref_objet(o):
    p = (o or {}).get("ObjectPath", "")
    return p.rsplit(".", 1)[0] if p else None


def main():
    with tempfile.TemporaryDirectory() as tmp:
        dm, dmat = os.path.join(tmp, "m"), os.path.join(tmp, "mat")
        exporter(FILTRE_MAILLAGES, dm)
        exporter(FILTRE_MATERIAUX, dmat)
        # matériaux : parent et static switch CameraFadeEnable (None : hérité)
        mats = {}
        for f in glob.glob(os.path.join(dmat, "**", "*.json"), recursive=True):
            for o in json.load(open(f, encoding="utf-8")):
                if o.get("Type") != "MaterialInstanceConstant":
                    continue
                p = o.get("Properties", {})
                sw = {s["ParameterInfo"]["Name"]: s["Value"]
                      for s in (p.get("StaticParametersRuntime") or {}).get("StaticSwitchParameters", [])}
                mats[chemin_jeu(f, dmat)] = {"parent": ref_objet(p.get("Parent")), "fondu": sw.get("CameraFadeEnable")}

        def fondu(chemin, n=0):
            m = mats.get(chemin)
            if m is None or n > 8:
                return False
            if m["fondu"] is not None:
                return bool(m["fondu"])
            return fondu(m["parent"], n + 1)

        def est_feuillage(chemin):
            nom = chemin.rsplit("/", 1)[1].lower()
            return ("leaf" in nom or "impostor" in nom) and chemin in mats

        maillages = {}
        for f in glob.glob(os.path.join(dm, "**", "*.json"), recursive=True):
            bornes, emplacements, materiaux = None, [], []
            for o in json.load(open(f, encoding="utf-8")):
                p = o.get("Properties", {})
                if p.get("ExtendedBounds"):
                    b = p["ExtendedBounds"]
                    bornes = {"min": [round(b["Origin"][k] - b["BoxExtent"][k], 1) for k in "XYZ"],
                              "max": [round(b["Origin"][k] + b["BoxExtent"][k], 1) for k in "XYZ"]}
                if p.get("StaticMaterials"):
                    emplacements = [m.get("MaterialSlotName") or m.get("ImportedMaterialSlotName") for m in p["StaticMaterials"]]
                    materiaux = [ref_objet(m.get("MaterialInterface")) for m in p["StaticMaterials"]]
            if bornes is None:
                continue
            maillages[chemin_jeu(f, dm)] = {
                "bornes_cm": bornes, "emplacements": emplacements, "materiaux": materiaux,
                "fondu_camera": [i for i, m in enumerate(materiaux) if m and fondu(m)],
                # cycle 9 : emplacements du feuillage à tous les niveaux de détail (feuilles, transitions, imposteurs),
                # pour en régler la clarté de la même façon de près et de loin
                "feuillage": [i for i, m in enumerate(materiaux) if m and est_feuillage(m)]}
    # chaîne des parents des matériaux à fondu (pour créer leurs factices, parent avant enfant)
    utiles = {x["materiaux"][i] for x in maillages.values() for i in set(x["fondu_camera"]) | set(x["feuillage"])}
    chaines = {}
    for m in sorted(utiles):
        c, x = [], m
        while x in mats and len(c) < 8:
            c.append(x)
            x = mats[x]["parent"]
        chaines[m] = {"parents": c[1:] + ([x] if x else []), "fondu_propre": mats.get(m, {}).get("fondu")}
    SORTIE.write_text(json.dumps({
        "source": "acr-ref export-many (CUE4Parse), lecture seule du jeu", "unite": "cm",
        "fondu_camera_du_maitre": {"maitre": "/Game/Materials/General/Masters/M_SpeedTree",
                                   "Camera Fade Start": 200.0, "Camera Fade End": 600.0},
        "maillages": dict(sorted(maillages.items())), "materiaux_a_fondu": chaines}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    n = sum(1 for x in maillages.values() if x["fondu_camera"])
    print(f"{len(maillages)} maillages relevés, {n} avec un feuillage à fondu près de la caméra, "
          f"{len(utiles)} matériaux à fondu -> {SORTIE}")


if __name__ == "__main__":
    main()
