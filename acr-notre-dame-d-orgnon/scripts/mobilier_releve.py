"""Remplit data/reference/mobilier_bord_de_route.json depuis les relevés (27/12/2026).

    python scripts/mobilier_releve.py

Entrées, toutes dans data/reference/ : releve_objets.csv (objets recalés, photos 360° et nuage laser), releve_permanent.json
(panneaux, barrières, bornes, ligne aérienne, cordons de pierres), releve_course.json (objets et personnes du rallye, vidéos de
course). Les types viennent du jeu et de scripts/objets_du_projet.py. Ne remplace que les listes qu'il écrit ; tout le reste du
fichier est gardé. À relancer après toute correction d'un relevé.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blocs_naturels  # noqa: E402
import mobilier  # noqa: E402
import objets_du_projet  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "data" / "reference"
COTE = {"g": "gauche", "d": "droite", "gauche": "gauche", "droite": "droite"}
VEHICULES = "/Game/Props/NonDrivableVehicles/"
TYPES = {   # types du jeu ajoutés à ceux du Grand Caunet
    "voiture_garee_fourgon": {"maillage_jeu": VEHICULES + "VanA/SM_VanCrew", "description": "fourgon du jeu, garé dans n'importe quel sens (collision en cylindre, indépendante de l'orientation)", "lacet_relatif_deg": 0, "enfoncement_m": 0.02,
                              "bornes_cm": {"min": [-305, -130, 0], "max": [305, 130, 270]}, "collision": {"forme": "cylinder", "paroi": "PM_WallMetalBigObject", "diametre_m": 2.8, "hauteur_m": 2.5, "enfoui_m": 0.3}},
    "voiture_garee_organisation": {"maillage_jeu": VEHICULES + "SecurityCarA/SM_SecurityCarA", "description": "voiture d'organisation du jeu, garée dans n'importe quel sens (collision en cylindre)", "lacet_relatif_deg": 0, "enfoncement_m": 0.02,
                                   "bornes_cm": {"min": [-255, -110, 0], "max": [255, 110, 180]}, "collision": {"forme": "cylinder", "paroi": "PM_WallMetalBigObject", "diametre_m": 2.4, "hauteur_m": 1.6, "enfoui_m": 0.3}},
    "panneau_stop": {"maillage_jeu": "/Game/Props/RallyProps/Signs/SM_RaceStopControl", "description": "panneau rouge STOP du point stop", "lacet_relatif_deg": 90, "enfoncement_m": 0.0, "bornes_cm": {"min": [-38, -15, 0], "max": [38, 15, 73]}},
}
BLOCS = {f"rocher_{a}": d[2] for a, (d, _) in zip("abcdefgh", blocs_naturels.BLOCS.values())}      # hauteur pour 1 m de long (scripts/blocs_naturels.py)
DANS_PAROI_M = 0.45                                                # un rocher déjà rendu par la paroi laser n'est pas posé deux fois


def json_ref(nom):
    return json.loads((REF / nom).read_text(encoding="utf-8"))


def lire_objets():
    return list(csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")))


def au_pk_final(o):
    """PK de l'axe final (les objets de l'arrivée sont donnés sur l'axe de relevé, celui des photos)."""
    if o.get("echelle_pk") != "releve":
        return float(o["pk_m"])
    import pk_releve
    return round(float(pk_releve.convertir(float(o["pk_m"]), "releve", "final")[0]), 1)


def decalage_du_pied(objets, ident, epaisseur=0.10):
    """Place d'un panneau de course appuyé contre le mât d'un panneau permanent : 10 cm devant, vu des concurrents."""
    o = next(x for x in objets if x["id"] == ident); return float(o["pk_m"]) - epaisseur, float(o["bord_m"])


def permanents(objets, P):
    out, vus = [], {o["id"]: o for o in objets}
    for p in P["panneaux"]:
        o = vus[p["id"]]; out.append({"type": f"projet_{p['modele']}", "pk_m": float(o["pk_m"]), "cote": COTE[o["cote"]], "decalage_m": max(0.15, float(o["bord_m"])), "lacet_en_plus_deg": p["lacet_en_plus_deg"], "nature": "permanent", "source": f"{p['id']} : {o['desc'][:110]}"})
    for p in P["objets"]:
        dec = p["decalage_m"]
        if "objet" in p:                                           # borne : place relevée dans le tableau des objets, par son nom
            o = vus[p["objet"]]; p = {**p, "pk_m": float(o["pk_m"])}; dec = max(0.15, float(o["bord_m"]))
        out.append({"type": f"projet_{p['modele']}", "pk_m": p["pk_m"], "cote": COTE[p["cote"]], "decalage_m": dec, "lacet_en_plus_deg": p["lacet_en_plus_deg"], **({"echelle": p["echelle"]} if "echelle" in p else {}), "nature": "permanent", "source": p["source"]})
    return out


def grillages(P):
    """Clôtures en travées de 2,5 m, parallèles au bord de la route."""
    out = []
    for g in P["grillages"]:
        n = max(int(round((g["pk_fin_m"] - g["pk_debut_m"]) / 2.5)), 1); pk = g["pk_debut_m"] + (np.arange(n) + 0.5) * (g["pk_fin_m"] - g["pk_debut_m"]) / n; d = np.interp(pk, [g["pk_debut_m"], g["pk_fin_m"]], np.broadcast_to(g["decalage_m"], 2))
        out += [{"type": f"projet_{g['modele']}", "pk_m": round(float(a), 2), "cote": COTE[g["cote"]], "decalage_m": round(float(b), 2), "lacet_en_plus_deg": -90 if g["cote"] == "g" else 90, "nature": "permanent", "source": g["source"]} for a, b in zip(pk, d)]
    return out


def poteaux(objets, P):
    """Ligne aérienne (poteaux relevés, câbles), poteaux isolés et jambes de force."""
    L = [o for o in objets if o["type"].startswith("poteau")]

    par_id = {o["id"]: o for o in L}

    def releve(p, cle="objet"):                                    # par son identifiant : un PK change dès que l'axe est corrigé
        if p[cle] not in par_id:
            raise SystemExit(f"poteau {p[cle]} absent de releve_objets.csv")
        return par_id[p[cle]]
    ligne = [{"pk_m": float(releve(p)["pk_m"]), "cote": COTE[p["cote"]], "decalage_m": max(0.2, float(releve(p)["bord_m"])), "type": f"projet_{p['modele']}", "statut": "relevé (photos 360°, laser)"} for p in P["ligne_aerienne"]]
    seuls = [{"type": f"projet_{p['modele']}", "pk_m": float(releve(p)["pk_m"]), "cote": COTE[p["cote"]], "decalage_m": max(0.2, float(releve(p)["bord_m"])), "lacet_en_plus_deg": 0, "nature": "permanent", "source": "poteau isolé"} for p in P["poteaux_isoles"]]
    rt = mobilier.Route()
    for j in P["jambes_de_force"]:                                 # du haut du poteau vers le pied : axe X du modèle dans cette direction
        a, b = releve(j, "poteau"), releve(j, "pied"); A, B = (np.array([float(o["x_l93"]), float(o["y_l93"])]) for o in (a, b)); c = COTE[j["cote"]]
        _, _, _, d = rt.point(float(a["pk_m"]), c, 0.0); v = B - A; lacet = np.degrees(np.arctan2(-v[1], v[0]) - np.arctan2(-d[1], d[0]))
        portee = 2.25 if "Longue" in j["modele"] else 1.25; m = A + v / np.linalg.norm(v) * portee / 2; x, y, _, d = rt.point(float(a["pk_m"]), c, 0.0); n = np.array([-d[1], d[0]]) * (1 if c == "gauche" else -1); w = m - (x, y)
        seuls.append({"type": f"projet_{j['modele']}", "pk_m": round(float(a["pk_m"]) + float(w @ d), 2), "cote": c, "decalage_m": round(float(w @ n), 2), "lacet_en_plus_deg": round(float((lacet - 90 + 180) % 360 - 180), 1), "nature": "permanent", "source": "jambe de force relevée"})
    return [{"nom": "téléphone D480", "cote": "gauche", "cables": True, "releve": True, "source": "photos 360° et nuage laser", "poteaux": ligne}], seuls


def _largeur(desc, h):
    """Longueur du bloc lue dans la description (« environ 1,5 m de large »), sinon 1,6 fois sa hauteur."""
    m = re.search(r"([\d]+(?:,\d+)?)(?:\s*(?:à|sur)\s*([\d]+(?:,\d+)?))?\s*m\b(?!\s*de haut)", desc); f = lambda s: float(s.replace(",", "."))  # noqa: E731
    if m and "de haut" not in desc[m.end():m.end() + 9]:
        return float(np.clip(f(m[1]) if not m[2] else 0.5 * (f(m[1]) + f(m[2])), 0.4, 4.0))
    m = re.search(r"(\d+)\s*cm", desc); return float(np.clip(f(m[1]) / 100, 0.3, 4.0)) if m else float(np.clip(1.6 * h, 0.4, 2.6))


def rochers(objets, corriges=()):
    """Rochers relevés un par un : bloc du projet de même proportion, enfoncé dans le sol, sauf s'il est déjà dans une paroi laser.
    corriges : places relues sur plusieurs photos ([PK final, distance au bord, largeur, hauteur], …), qui remplacent celle du tableau."""
    import roche_lidar
    from scipy.spatial import cKDTree
    D, _ = roche_lidar.charger(); arbre = cKDTree(np.vstack([P[M][:, :2] for P, M, _ in D.values()])); out, dans = [], 0; places = {c["id"]: c["places"] for c in corriges}
    for o in (x for x in objets if x["type"] == "rocher"):
        relu = places.get(o["id"])
        if relu is None and arbre.query([float(o["x_l93"]), float(o["y_l93"])])[0] < DANS_PAROI_M:
            dans += 1; continue
        h = float(np.clip(float(o["hauteur_m"] or 0.4), 0.2, 2.6)); L = max(_largeur(o["desc"], h), 0.8 * h); pk0, pk1 = float(o["pk_m"]), float(o["pk_fin_m"] or o["pk_m"]); n = len(relu) if relu else max(1, int(round(abs(pk1 - pk0) / (1.15 * L))))
        for k in range(n):
            pk = pk0 + (pk1 - pk0) * ((k + 0.5) / n if n > 1 else 0.0); a = [mobilier.alea(pk, q) for q in range(11, 15)]; hk = h * (0.65 + 0.45 * a[0]) if n > 1 else h; lk = L * (0.75 + 0.5 * a[1]) if n > 1 else L; bord = float(o["bord_m"])
            if relu:
                pk, bord, lk, hk = relu[k]
            typ = sorted(BLOCS, key=lambda t: abs(np.log(1.25 * hk / lk / BLOCS[t])))[int(a[2] * 2) % 2]; ech = float(np.clip(np.sqrt(lk * 1.25 * hk / BLOCS[typ]), 0.35, 3.4)); enf = float(np.clip(ech * BLOCS[typ] - hk, 0.12 * ech * BLOCS[typ], 0.5 * ech * BLOCS[typ])); vis = ech * BLOCS[typ] - enf
            bord += 0.30 * lk; dec = max(bord, 0.5 * ech + 0.10); e = {"type": typ, "pk_m": round(pk, 1), "cote": COTE[o["cote"]], "decalage_m": round(dec, 2), "echelle": round(ech, 2), "enfoncement_m": round(enf, 2), "nature": "permanent", "source": f"{o['id']} : {o['desc'][:80]}"}
            e["collision"] = {"forme": "cylinder", "paroi": "PM_WallRock", "diametre_m": round(0.68 * ech, 2), "hauteur_m": round(vis + 0.3, 2), "enfoui_m": 0.3} if vis >= 0.35 and dec < 9 else None; out.append(e)
    return out, dans


def murs_de_blocs(P):
    """Soutènements en gros blocs (enrochements) : des blocs du projet serrés sur la marche du relief, un tous les `ecart_m`, enfoncés d'un tiers."""
    import plantes_du_bord as pb
    import shapely
    out = []
    for w in P.get("murs_de_blocs", []):
        g = shapely.Polygon(w["contour_l93"]).buffer(0.15); x0, y0, x1, y1 = g.bounds; rng = np.random.default_rng(int(abs(x0 * 7 + y0)) % 100003); e = w["ecart_m"]; X = np.array([(x + (k % 2) * e / 2, y) for k, y in enumerate(np.arange(y0, y1, 0.87 * e)) for x in np.arange(x0, x1, e)]) + rng.uniform(-0.12, 0.12, (len(np.arange(y0, y1, 0.87 * e)) * len(np.arange(x0, x1, e)), 2))
        X = X[shapely.contains_xy(g, X[:, 0], X[:, 1])]; pk, t, b, _ = pb.au_bord(X, pb.bords()); L = rng.uniform(*w["bloc_m"], len(X)); n = list(BLOCS)
        for i in range(len(X)):
            typ = n[int(rng.integers(len(n)))]; h = L[i] * BLOCS[typ]
            out.append({"type": typ, "pk_m": round(float(pk[i]), 2), "cote": "gauche" if t[i] < 0 else "droite", "decalage_m": round(float(b[i]), 2), "echelle": round(float(L[i]), 2), "enfoncement_m": round(0.33 * h, 2), "nature": "permanent", "source": w["source"], "collision": None})
    return out


def principal():
    J, objets, P, C = json_ref("mobilier_bord_de_route.json"), lire_objets(), json_ref("releve_permanent.json"), json_ref("releve_course.json"); T = J["types"]
    for k in [k for k in T if k.startswith("projet_")]:
        del T[k]
    T |= objets_du_projet.types() | TYPES
    for t in T.values():                                           # véhicules : penchés comme le sol
        if t.get("maillage_jeu", "").startswith(VEHICULES):
            t["suit_le_sol"] = True
    course = []
    for famille in ("depart", "parcours", "arrivee", "stop"):
        for o in C[famille]:
            pk, dec = (decalage_du_pied(objets, o["au_pied_de"]) if o.get("au_pied_de") else (au_pk_final(o), o["decalage_m"])); course.append({"type": o["type"], "pk_m": round(pk, 2), "cote": COTE[o["cote"]], "decalage_m": round(dec, 2), "lacet_en_plus_deg": o["lacet_en_plus_deg"], "nature": "rallye", "vu": o.get("vu", True), "source": f"vidéo de course, {famille} : {o['source']}"})
    fixes = permanents(objets, P) + grillages(P); J["lignes_electriques"], seuls = poteaux(objets, P); R, dans = rochers(objets + [{"id": r["id"], "type": "rocher", "cote": r["cote"], "desc": r["desc"], "x_l93": 0, "y_l93": 0, "pk_m": r["places"][0][0], "pk_fin_m": "", "bord_m": 0, "hauteur_m": r["places"][0][3]} for r in P.get("rochers_ajoutes", ())], P.get("rochers_corriges", []) + P.get("rochers_ajoutes", [])); R += murs_de_blocs(P)
    # l'armature d'un petit rocher ne doit pas traverser un panneau ou un véhicule de course : rien à moins de 0,6 m
    J["objets"] = fixes + seuls + course + R
    J["rochers"] = [{**o, "cote": COTE[o["cote"]], "nature": "permanent", "source": "pierres basses vues sur les photos 360°"} for o in P["cordons_de_pierres"] + P["tas_de_pierres"]]
    J["rubalises"] = [{**{k: v for k, v in o.items() if k != "points"}, **({"cote": COTE[o["cote"]]} if "cote" in o else {}), **({"points": [[a, COTE[b], c] for a, b, c in o["points"]]} if "points" in o else {})} for o in C["rubalises"]]
    J["lisses"], J["rangees"] = [], []
    J["commissaires_et_public_non_poses"]["liste"] = [{**{k: v for k, v in o.items() if k != "echelle_pk"}, "pk_m": au_pk_final(o), "cote": COTE[o["cote"]]} for o in C["personnages"]]
    J["non_poses"] = [P["non_poses"]] + C["remarques"]
    J["note"] = ("Rempli par scripts/mobilier_releve.py depuis releve_objets.csv, releve_permanent.json et releve_course.json (Notre-Dame d'Orgnon, 27/12/2026) ; ne pas corriger à la main : corriger les relevés puis relancer. "
                 "Positions : PK de l'axe final, côté dans le sens de la course, décalage en mètres au-delà du bord de l'enrobé. Lu par scripts/mobilier.py, utilisé par 09_export_stage_ir.py (collisions) et 16_paquet_unreal.py (décor).")
    utiles = {o["type"] for o in J["objets"]} | {p["type"] for l in J["lignes_electriques"] for p in l["poteaux"]}
    for k in [k for k in T if k.startswith("projet_") and k not in utiles]:
        del T[k]                                                   # modèle dessiné mais pas employé : pas dans le paquet
    (REF / "mobilier_bord_de_route.json").write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(fixes)} panneaux, barrières et bornes, {len(J['lignes_electriques'][0]['poteaux'])} poteaux en ligne, {len(seuls)} poteaux isolés et jambes, {len(course)} objets de course, {len(R)} rochers posés ({dans} déjà dans les parois), {len(J['rochers'])} cordons et tas, {len(J['rubalises'])} rubalises, {sum(len(o['personnages']) for o in J['commissaires_et_public_non_poses']['liste'])} personnages")


if __name__ == "__main__":
    principal()
