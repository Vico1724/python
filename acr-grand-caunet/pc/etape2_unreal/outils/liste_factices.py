"""Écrit pc/etape2_unreal/factices.json : la liste des éléments FACTICES à créer dans le projet Unreal « acr », au
chemin exact d'un élément du jeu. Un factice sert seulement à ce que nos éléments cuits désignent le bon chemin ; il
n'est JAMAIS livré (cuire_et_empaqueter.ps1 l'écarte avant l'empaquetage), et le jeu charge à sa place son propre
élément. Tous les chemins sont vérifiés présents dans le catalogue du jeu.

Depuis le 11/11/2026, la liste est complétée par les relevés faits sur le PC (outils/relever_jeu.py, dossier
releves/) quand ils existent : paramètres réels des matériaux maîtres, variante modèle de M_Simple, classe native de
chaque Blueprint, et tous les maillages des dossiers de végétation utilisés (scripts_editeur/attribution.py choisit
parmi eux, à l'import, un maillage à la taille de chaque plante).

Usage : python pc/etape2_unreal/outils/liste_factices.py   (quelques secondes)
"""
import csv
import gzip
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
KIT = Path(__file__).resolve().parents[1]
CATALOGUE = RACINE / "data" / "reference" / "catalogue_jeu_26756580.txt.gz"
SORTIE = KIT / "factices.json"
RELEVES = KIT / "releves"

M_SIMPLE = "/Game/Materials/General/Masters/M_Simple"
# Sans relevés : noms lus dans la configuration d'ACR Extra Stages (config/visuals.toml, [dr2_textures]).
M_SIMPLE_SANS_RELEVE = {"parametres_texture": ["Simple_BaseColor_Texture", "Simple_OcclRoughMet_Texture", "Simple_Normal_Texture"]}
# Variante du jeu qui sert de PARENT à nos variantes de M_Simple. M_Simple n'échantillonne ses textures que si les
# static switch « Simple_Use_*_Texture » sont actifs, et ils ne le sont pas par défaut ; une variante qui les active
# elle-même exigerait des programmes d'affichage absents du jeu. MI_SisteronConcrete01 les a déjà actifs (couleur,
# normale, occlusion, rugosité, métal), comme 311 autres variantes du jeu : nos variantes en héritent sans rien
# recompiler. C'est aussi le modèle retenu par ACR Extra Stages (config/visuals.toml, mic_template).
MODELE_M_SIMPLE = "/Game/Environments/MonteCarloS2Sisteron/TileableMaterials/MI_SisteronConcrete01"
# Variantes du jeu prises comme parent de certaines de nos variantes, à la place de la variante modèle de M_Simple
# (essais « matériaux du jeu », PROTOCOLE.md § 0 quinquies). "pour" : noms de nos variantes dans le manifeste.
# Notre variante n'y règle RIEN : elle hérite des textures et des static switch de la variante du jeu.
PARENTS_DU_JEU = [
    {"objet": "/Game/Environments/MonteCarloS1Bollene/AsphaltMaterial/MI_BolleneAsphalt1",
     "parent": "/Game/Environments/RallyShared/Materials/M_AsphaltMaster_Adv", "pour": ["MI_GC_Enrobe"],
     "pourquoi": "asphalte de Bollène : plaqué d'après la position dans le monde (static switch UseWSPlanarUV), donc "
                 "indépendant du dépliage de nos maillages ; fissures, traces de pneus, taches d'huile"},
    {"objet": "/Game/Props/MonteCarloProps/MonBolStoneWallsA/MI_MonBolStoneWallsA2",
     "parent": "/Game/Environments/AlsaceShared/TileableMaterial/M_TwoTileableMaterialsBlend2",
     "pour": ["MI_GC_Pierre", "MI_GC_Pierre_sombre"],
     "pourquoi": "mur de pierres sèches de Bollène (pierre brute et mousse, répétable) : matière de nos parapets et murs "
                 "de pierre, qui étaient unis en jeu"},
    {"objet": "/Game/Props/MonteCarloProps/MonBolConcreteWalls/MI_MonBolConcreteWallsA",
     "parent": "/Game/Environments/AlsaceShared/TileableMaterial/M_TwoTileableMaterialsBlend2",
     "pour": ["MI_GC_Beton", "MI_GC_Dalle", "MI_GC_Chaperon"],
     "pourquoi": "mur de béton de Bollène (deux bétons mêlés, répétable) : matière de nos parapets de béton, des tabliers "
                 "et des chaperons"},
    {"objet": "/Game/Environments/MonteCarloS1Bollene/TerrainMaterial/MI_MonteCarloS1BolleneTerrainFirstChild",
     "parent": "/Game/Environments/RallyShared/Materials/M_TerrainMaster_light", "pour": [],
     "pourquoi": "terrain de Bollène : paillis, aiguilles de pin, herbe haute, herbe sèche, terre et cailloux déjà "
                 "actifs. Parent des variantes MI_Sol_* du paquet (scripts/16_paquet_unreal.py --sol jeu), qui le "
                 "désignent elles-mêmes (\"parent_du_jeu\") et n'y règlent que leurs deux masques, la carte de couleur "
                 "et son cadrage"},
    # après MI_BolleneAsphalt1, son parent dans le jeu (creer_factices.py crée les variantes dans l'ordre de la liste)
    {"objet": "/Game/Environments/MonteCarloS1Bollene/AsphaltMaterial/MI_BolleneAsphalt1SideFirstChildInner",
     "parent": "/Game/Environments/MonteCarloS1Bollene/AsphaltMaterial/MI_BolleneAsphalt1", "pour": [],
     "pourquoi": "bande de bord intérieure de Bollène (IsTrim : asphalte rongé en dents irrégulières par le masque "
                 "T_AlsaceAsphalt1FlatGravel1_TRIM, puis terre) : parent de MI_GC_BordEnrobe, liseré et tranche du bord "
                 "de l'enrobé en relief (scripts/16_paquet_unreal.py, BORD_RELIEF, 11/12/2026), qui le désigne lui-même "
                 "(\"parent_du_jeu\") et n'y règle que la teinte et le contraste de MI_GC_Enrobe"},
]
# Parents connus de variantes du jeu (12/12/2026, parois rocheuses du jeu) : une variante du jeu prise comme parent d'une
# des nôtres peut elle-même être fille d'une autre variante du jeu. Son factice doit alors être une VARIANTE (pas un
# matériau) fille du factice de celle-ci, jusqu'au maître : le paquet cuit désigne le parent par son chemin et sa classe.
# Complété par releves/variantes.json (champ "parent") et par "maitre" dans data/reference/matieres_du_jeu.json.
LIGNEE_DU_JEU = {
    "/Game/Props/MonteCarloProps/MonBolRockfaces/MI_BolleneRockfacesParent":
        "/Game/Environments/AlsaceShared/TileableMaterial/M_TwoTileableMaterialsBlend2",
    "/Game/Environments/MonteCarloS2Sisteron/TerrainMaterial/MI_SisteronRockfacesParent":
        "/Game/Environments/AlsaceShared/TileableMaterial/M_TwoTileableMaterialsBlend2",
    # donné par le directeur le 12/12/2026 (non relu par relever_jeu.py)
    "/Game/Props/MonteCarloProps/MonBolRockfaces/MI_BolleneRockfaceTrack0814c":
        "/Game/Props/MonteCarloProps/MonBolRockfaces/MI_BolleneRockfacesParent",
}
MAITRE_PAR_DEFAUT = "/Game/Environments/AlsaceShared/TileableMaterial/M_TwoTileableMaterialsBlend2"
# Maillages du jeu posés tels quels par le paquet (scripts/16_paquet_unreal.py, glissières). "bornes_cm" : bornes
# réelles lues dans le jeu, données au cube factice pour que les instances ne soient pas éliminées trop tôt.
MAILLAGES_POSES = {
    "/Game/Props/Guardrails/MetalGuardrailA/SM_MetalGuardrailASimpleBegin": {"min": [-60, -40, 0], "max": [420, 0, 80]},
    "/Game/Props/Guardrails/MetalGuardrailA/SM_MetalGuardrailASimpleCenter": {"min": [-20, -30, 0], "max": [420, 0, 70]},
    "/Game/Props/Guardrails/MetalGuardrailA/SM_MetalGuardrailASimpleEnd": {"min": [-20, -40, 0], "max": [460, 0, 80]},
    # herbes des bas-côtés : leurs dimensions sont dans releves/maillages_vegetation.json
    "/Game/Foliage/GroundCover/DryGrass04/SM_Drygrass04": None, "/Game/Foliage/GroundCover/DryGrass05/SM_Drygrass05": None,
    "/Game/Foliage/GroundCover/DryGrass06/SM_Drygrass06": None, "/Game/Foliage/GroundCover/WildGrass/SM_WildGrass05": None,
    "/Game/Foliage/GroundCover/WildGrass/SM_WildGrass03": None,
    # herbes vertes et rases, feuilles mortes (13/11/2026) : bornes lues dans le jeu
    "/Game/Foliage/GroundCover/GreenGrass03/SM_Greengrass03": {"min": [-75, -75, -2], "max": [75, 75, 18]},
    "/Game/Foliage/GroundCover/GreenGrassLong02/SM_GreengrassLong02": {"min": [-47, -47, -2], "max": [47, 47, 29]},
    "/Game/Foliage/GroundCover/Ribwort/SM_Ribwort_01": {"min": [-49, -49, -2], "max": [49, 49, 16]},
    "/Game/Foliage/GroundCover/WildGrass/SM_WildGrass01": {"min": [-50, -50, -2], "max": [50, 50, 29]},
    "/Game/Foliage/GroundCover/DeadLeaves/SM_Dead_Leaves_01": {"min": [-21, -21, -1], "max": [21, 21, 3]},
    # pierraille calcaire des accotements
    "/Game/Props/GreeceProps/GreElaSmallStones/SM_GreElaSmallLimestoneD": {"min": [-35, -20, -16], "max": [33, 17, 20]},
    "/Game/Props/GreeceProps/GreElaSmallStones/SM_GreElaSmallLimestoneB": {"min": [-17, -14, -9], "max": [16, 14, 11]},
    "/Game/Props/GreeceProps/GreElaSmallStones/SM_GreElaSmallLimestoneA": {"min": [-14, -6, -8], "max": [10, 6, 10]},
    # buissons : attribution.py choisit parmi les quatre d'après la taille de chaque arbuste
    "/Game/Foliage/GroundCover/Willow/SM_Willow_01": None, "/Game/Foliage/GroundCover/Willow/SM_Willow_03a": None,
    "/Game/Foliage/GroundCover/Willow/SM_Willow_03b": None, "/Game/Foliage/GroundCover/Willow/SM_Willow_04a": None,
    # feuilles mortes posées sur l'enrobé (15/11/2026, scripts/16_paquet_unreal.py, FEUILLES) : bornes lues dans le jeu
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_01": {"min": [-13, -12, -1], "max": [9, 9, 2]},
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_02": {"min": [-15, -14, -1], "max": [13, 10, 3]},
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_03": {"min": [-16, -26, 0], "max": [25, 23, 1]},
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_04": {"min": [-33, -39, -1], "max": [42, 38, 2]},
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_05": {"min": [-69, -48, -1], "max": [64, 50, 2]},
    "/Game/Foliage/GroundCover/FallenLeaf/FallenLeaf_06": {"min": [-50, -68, 0], "max": [100, 60, 2]},
}
# Décalques du jeu posés tels quels sur la chaussée (15/11/2026, scripts/16_paquet_unreal.py, DETAILS) : chaque
# DecalActor désigne une variante de décalque du jeu ; son factice est une variante sans réglage, fille d'un factice du
# maître (ou de la variante intermédiaire du jeu). Le jeu charge les vraies, avec leurs programmes d'affichage de
# décalque. Ordre : parent avant enfant (creer_factices.py crée les variantes dans l'ordre de la liste).
# Les factices de maîtres sont des matériaux ordinaires (domaine « surface ») : dans l'éditeur, un décalque qui les
# désigne s'affiche avec le décalque par défaut du moteur ; sans effet sur le jeu, qui charge les vrais maîtres.
MAITRES_DECALQUES = ["/Game/Environments/RallyShared/Materials/M_MasterDecals_WorldSpace",
                     "/Game/Environments/AlsaceShared/DecalMaterial/M_MasterDecals"]
_DEC = "/Game/Environments/AlsaceShared/DecalMaterialInstances"
DECALQUES_DU_JEU = [  # (variante du jeu, parent dans le jeu)
    (f"{_DEC}/MI_AsphaltDirtDecalDirtDebree", MAITRES_DECALQUES[0]),
    ("/Game/Environments/RallyShared/DecalMaterialInstances/MI_PineNeedles", MAITRES_DECALQUES[0]),
    (f"{_DEC}/MI_AsphaltDirtDecalGravel", MAITRES_DECALQUES[0]),
    (f"{_DEC}/MI_DirtDecal_MontecarloDirtOnAsphalt", MAITRES_DECALQUES[0]),
    (f"{_DEC}/MI_DirtDecal_DirtTracks", MAITRES_DECALQUES[0]),
    (f"{_DEC}/MI_DirtDecal_MontecarloDirtTracks01", f"{_DEC}/MI_DirtDecal_DirtTracks"),
    (f"{_DEC}/MI_AsphaltDecal_LightRubber", MAITRES_DECALQUES[0]),
    (f"{_DEC}/MI_AsphaltTiresMarksDecal", MAITRES_DECALQUES[1]),
    # cailloutis du bord (11/12/2026, DETAILS["bords"]) : parent dans le jeu non relu, supposé celui de sa sœur
    # MI_AsphaltDirtDecalGravel ; sans effet en jeu, qui charge la vraie variante et son vrai parent
    (f"{_DEC}/MI_AsphaltDirtDecalPebbles", MAITRES_DECALQUES[0]),
]
AUTRES_MATERIAUX = ["/Game/Environments/RallyShared/Materials/M_TerrainMaster_light",
                    "/Game/Environments/RallyShared/Materials/M_RoadSurface_Layered",
                    "/Game/Environments/RallyShared/Materials/M_AsphaltMaster_Adv"]
# Classes Blueprint des acteurs indispensables (docs/acr-stage-anatomy.md d'ACR Extra Stages, § 4) : un factice de
# Blueprint exige une classe parente native du jeu, qui manque à notre projet (PROTOCOLE.md, E2, « classes du jeu »).
BLUEPRINTS = ["/Game/Data/Environments/Common/BC_TrackAvatar", "/Game/Data/Gameplay/SceneManagement/BC_PhysicsAvatar",
              "/Game/Data/Gameplay/SceneManagement/BC_PlayerStartsManager", "/Game/Data/Gameplay/General/BC_GameMode",
              "/Game/Data/Gameplay/Triggers/BC_StartSequenceTrigger", "/Game/Data/Gameplay/Triggers/BC_EndSequenceTrigger",
              "/Game/Data/Gameplay/Triggers/BC_CompleStartTargetPoint", "/Game/Data/Cameras/Common/BC_PostRaceCamera",
              "/Game/Data/Gameplay/SceneManagement/BC_WeatherActor", "/Game/Data/Gameplay/SceneManagement/BC_DynamicSurfaceManager",
              "/Game/Data/Environments/Common/BC_DMSky_Montecarlo_Bollene"]


def fichier(objet):
    return "acr/Content/" + objet[len("/Game/"):] + ".uasset"


def releve(nom):
    f = RELEVES / nom
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def maillages_utilises():
    """Chemins /Game/... des maillages du jeu que nos instances peuvent désigner : arbres, arbustes, piquets.

    Avec le relevé releves/maillages_vegetation.json : TOUS les maillages des dossiers utilisés, parce que
    scripts_editeur/attribution.py choisit à l'import, dans le dossier, un maillage à la taille de chaque plante.
    Sans relevé : seulement les maillages nommés dans arbres.csv et arbustes.csv.gz."""
    donnees = RACINE / "data" / "processed"
    paires = {(r["famille_jeu"], r["element_jeu_propose"]) for r in csv.DictReader(open(donnees / "arbres.csv", encoding="utf-8"))}
    if (donnees / "arbustes.csv.gz").exists():
        paires |= {(r["famille_jeu"], r["element_jeu_propose"]) for r in csv.DictReader(gzip.open(donnees / "arbustes.csv.gz", "rt", encoding="utf-8"))}
    veg = (releve("maillages_vegetation.json") or {}).get("dossiers")
    chemins = {f"/Game/{f}/{e}" for f, e in paires}
    if veg:
        for f in {f for f, _ in paires}:
            chemins |= {f"/Game/{f}/{n}" for n in veg.get(f"/Game/{f}", {})}
    if (donnees / "balisage.csv").exists():                       # piquets de rubalise (scripts/16_paquet_unreal.py)
        chemins |= {"/Game/" + r["maillage_jeu_propose"][len("acr/Content/"):] for r in csv.DictReader(open(donnees / "balisage.csv", encoding="utf-8"))
                    if r.get("type") == "piquet de rubalise" and r.get("maillage_jeu_propose", "").startswith("acr/Content/")}
    return sorted(c[:-len(".uasset")] if c.endswith(".uasset") else c for c in chemins), bool(veg)


def materiau(objet, maitres, essai):
    x = {"objet": objet, "type": "Material", "essai": essai}
    m = (maitres or {}).get(objet)
    if m:
        x["parametres_texture"] = sorted(m["textures"])
        x["parametres_scalaires"] = sorted(m["scalaires"])
        x["parametres_vecteur"] = sorted(m["vecteurs"])
        x["static_switch"] = dict(sorted(m["static_switch"].items()))      # nom -> valeur par défaut dans le jeu
        x["releve"] = "releves/materiaux_maitres.json (valeurs par défaut, textures par défaut)"
    elif objet == M_SIMPLE:
        x.update(M_SIMPLE_SANS_RELEVE, parametres_scalaires=[])
    else:
        x.update(parametres_texture=[], parametres_scalaires=[], a_completer="paramètres à lire sur le PC : outils/relever_jeu.py")
    return x


def matieres_du_jeu():
    """data/reference/matieres_du_jeu.json : (parents du jeu à ajouter ou à réattribuer, paramètres connus des maîtres sans
    relevé, textures du jeu désignées par nos variantes)."""
    f = RACINE / "data" / "reference" / "matieres_du_jeu.json"
    if not f.exists():
        return [], {}, []
    m = json.loads(f.read_text(encoding="utf-8"))
    # "maitre" : parent de la variante du jeu ; à défaut, sa lignée connue (LIGNEE_DU_JEU), sinon le maître des murs
    parents = [{"objet": v["parent"], "parent": v.get("maitre") or LIGNEE_DU_JEU.get(v["parent"], MAITRE_PAR_DEFAUT),
                "pour": [nom], "pourquoi": v.get("pourquoi", "")} for nom, v in m.get("materiaux", {}).items() if v.get("parent")]
    textures = set()
    for bloc in list(m.get("sol", {}).get("couches", {}).values()) + list(m.get("materiaux", {}).values()):
        textures |= {t for t in bloc.get("textures", {}).values() if t.startswith("/Game/") and "/GrandCaunet/" not in t}
    return parents, m.get("parametres_des_maitres", {}), sorted(textures)


def maillages_du_manifeste():
    """{chemin /Game/... : élément InstanceGroup} des maillages du jeu que le manifeste du paquet désigne
    (paquet_unreal/manifeste.json, s'il existe). Depuis le 12/12/2026, les parois rocheuses sculptées du jeu
    (GeneratedSplits de Bollène et Sisteron, MonBolRockfaces...) n'arrivent que par là : aucune liste de data/ ne les nomme."""
    f = RACINE / "paquet_unreal" / "manifeste.json"
    if not f.exists():
        return {}
    man = json.loads(f.read_text(encoding="utf-8"))
    # les groupes peuvent aussi désigner NOS maillages (modèles d'instances du paquet : blocs, pierres, poteaux) : importés,
    # jamais factices
    nos = {e["chemin_ue"] for e in man["elements"] if e.get("chemin_ue")}
    racine = man.get("chemins", {}).get("racine", "/Game/Environments/GrandCaunet")
    return {e["maillage_jeu"]: e for e in man["elements"] if e["type"] == "InstanceGroup" and e.get("maillage_jeu")
            and e["maillage_jeu"] not in nos and not e["maillage_jeu"].startswith(racine + "/")}


def ordonner_variantes(liste):
    """Variantes factices dont le parent est une autre variante de la liste : parent d'abord (creer_factices.py les crée
    dans l'ordre de la liste). Tri stable par profondeur dans la lignée."""
    parent_de = {x["objet"]: x.get("parent") for x in liste}

    def profondeur(o, vus=()):
        p = parent_de.get(o)
        return 0 if p not in parent_de or p in vus else 1 + profondeur(p, vus + (o,))

    return sorted(liste, key=lambda x: profondeur(x["objet"]))


def main():
    cat = {l.strip() for l in gzip.open(CATALOGUE, "rt", encoding="utf-8")}
    maitres = (releve("materiaux_maitres.json") or {}).get("maitres")
    variantes = (releve("variantes.json") or {}).get("variantes")
    acteurs = (releve("acteurs.json") or {}).get("blueprints")
    maillages, par_dossier = maillages_utilises()

    liste = [materiau(M_SIMPLE, maitres, "E1b, E3")]
    if variantes and MODELE_M_SIMPLE in variantes:
        v = variantes[MODELE_M_SIMPLE]
        liste.append({"objet": MODELE_M_SIMPLE, "type": "MaterialInstanceConstant", "parent": v["parent"],
                      "role": "modele_m_simple", "static_switch": v["static_switch"],
                      "parametres_texture": sorted(v["textures"]), "essai": "E1b, E3",
                      "pourquoi": "parent de nos variantes : ses static switch de texture sont déjà actifs dans le jeu"})
    liste += [{"objet": c, "type": "StaticMesh", "essai": "E2, E4"} for c in maillages]
    deja = {x["objet"] for x in liste}
    liste += [{"objet": c, "type": "StaticMesh", "essai": "maillages du jeu posés tels quels", **({"bornes_cm": b} if b else {})}
              for c, b in MAILLAGES_POSES.items() if c not in deja]
    # mobilier de bord de route : poteaux, panneaux, barrières, haie (data/reference/mobilier_bord_de_route.json)
    f_mob = RACINE / "data" / "reference" / "mobilier_bord_de_route.json"
    vehicules = {}
    if f_mob.exists():
        deja = {x["objet"] for x in liste}
        mob = json.loads(f_mob.read_text(encoding="utf-8"))
        vehicules = mob.get("vehicules_du_jeu", {})
        for t in mob["types"].values():
            if t.get("maillage_du_projet"):          # bloc calcaire fabriqué par le paquet : importé, pas de factice
                continue
            if t["maillage_jeu"] not in deja:
                # véhicule du jeu : le factice reçoit autant d'emplacements de matériau que le vrai maillage, sinon le
                # composant ne garderait pas la variante « feux éteints » posée sur l'emplacement 1 ou 2
                v = vehicules.get("maillages", {}).get(t["maillage_jeu"])
                liste.append({"objet": t["maillage_jeu"], "type": "StaticMesh", "essai": "mobilier de bord de route",
                              **({"bornes_cm": t["bornes_cm"]} if t.get("bornes_cm") else {}),
                              **({"emplacements_de_materiau": v["emplacements"]} if v else {})})
                deja.add(t["maillage_jeu"])
    # maillages du jeu désignés par le manifeste et absents des listes ci-dessus (parois rocheuses du jeu, 12/12/2026),
    # avec le nombre d'emplacements de matériau du vrai maillage ("emplacements_de_materiau" du groupe, un entier) :
    # au-delà de l'unique emplacement du cube, le composant perdrait le remplacement posé sur l'emplacement voulu
    par_objet = {x["objet"]: x for x in liste if x["type"] == "StaticMesh"}
    for c, e in sorted(maillages_du_manifeste().items()):
        n = e.get("emplacements_de_materiau")
        n = len(n) if isinstance(n, list) else int(n or 1)
        x = par_objet.get(c)
        if x is None:
            x = {"objet": c, "type": "StaticMesh", "essai": f"maillage du jeu désigné par le manifeste ({e['nom']})",
                 **({"bornes_cm": e["bornes_cm"]} if e.get("bornes_cm") else {})}
            liste.append(x)
            par_objet[c] = x
        if n > 1 and len(x.get("emplacements_de_materiau") or []) < n:
            x["emplacements_de_materiau"] = list(x.get("emplacements_de_materiau") or []) + [
                f"emplacement_{i}" for i in range(len(x.get("emplacements_de_materiau") or []), n)]
    liste += [materiau(o, maitres, "E3") for o in AUTRES_MATERIAUX]
    # matières choisies le 13/11/2026 (data/reference/matieres_du_jeu.json) : un matériau réattribué quitte son ancien parent
    en_plus, params_maitres, textures_jeu = matieres_du_jeu()
    repris = {n for p in en_plus for n in p["pour"]}
    parents = [dict(p, pour=[n for n in p["pour"] if n not in repris]) for p in PARENTS_DU_JEU] + en_plus
    # lignée des variantes du jeu (12/12/2026) : le parent d'une variante du jeu qui est lui-même une variante du jeu
    # (MI_BolleneRockfaceTrack0814c -> MI_BolleneRockfacesParent -> M_TwoTileableMaterialsBlend2) reçoit un factice de
    # variante, fille du factice de son propre parent, et non un matériau
    lignee = dict(LIGNEE_DU_JEU)
    lignee.update({k: v["parent"] for k, v in (variantes or {}).items() if v.get("parent")})
    lignee.update({p["objet"]: p["parent"] for p in parents})
    objets = {p["objet"] for p in parents}
    for p in list(parents):
        c = p["parent"]
        while c in lignee and c not in objets:
            parents.append({"objet": c, "parent": lignee[c], "pour": [], "role": "intermediaire_du_jeu",
                            "pourquoi": f"variante du jeu entre {p['objet'].rsplit('/', 1)[1]} et son maître (lignée du jeu)"})
            objets.add(c)
            c = lignee[c]
    # parents sans relevé : matériau factice portant les paramètres que nos variantes y règlent (ou vide)
    connus = {x["objet"] for x in liste if not x.get("a_completer")}
    # (un parent qui est lui-même une variante du jeu de cette liste, comme MI_BolleneAsphalt1, a déjà son factice)
    for parent in sorted({p["parent"] for p in parents} - connus - objets):
        if parent.rsplit("/", 1)[1].startswith("MI_"):
            print(f"attention : {parent} semble une variante du jeu de lignée inconnue ; factice créé comme matériau "
                  f"(compléter LIGNEE_DU_JEU ou \"maitre\" dans matieres_du_jeu.json)")
        liste = [x for x in liste if x["objet"] != parent]
        pm = params_maitres.get(parent, {})
        liste.append({"objet": parent, "type": "Material", "parametres_texture": sorted(pm.get("textures", [])),
                      "parametres_scalaires": sorted(pm.get("scalaires", [])), "parametres_vecteur": sorted(pm.get("vecteurs", [])),
                      "essai": "parent d'une variante du jeu dont nos variantes héritent ; paramètres : matieres_du_jeu.json"})
    liste += ordonner_variantes([{"objet": p["objet"], "type": "MaterialInstanceConstant", "parent": p["parent"],
                                  "role": p.get("role", "parent_du_jeu"), "pour": p["pour"], "static_switch": {}, "essai": "E3b",
                                  "pourquoi": p["pourquoi"]} for p in parents])
    liste += [{"objet": t, "type": "Texture2D", "essai": "texture du jeu désignée par une de nos variantes (jamais livrée)"}
              for t in textures_jeu]
    # décalques du jeu sur la chaussée : maîtres (matériaux factices sans paramètre), puis variantes, parent avant enfant
    deja = {x["objet"] for x in liste}
    liste += [{"objet": m, "type": "Material", "parametres_texture": [], "parametres_scalaires": [], "parametres_vecteur": [],
               "domaine_dans_le_jeu": "décalque différé", "essai": "maître des décalques posés sur la chaussée (DecalActor)"}
              for m in MAITRES_DECALQUES if m not in deja]
    liste += [{"objet": o, "type": "MaterialInstanceConstant", "parent": p, "role": "decalque_du_jeu", "static_switch": {},
               "essai": "variante de décalque du jeu désignée telle quelle par nos DecalActor (scripts/16_paquet_unreal.py, DETAILS)"}
              for o, p in DECALQUES_DU_JEU]
    # feux éteints des véhicules du jeu (15/11/2026, mobilier_bord_de_route.json, vehicules_du_jeu) : maître des feux
    # (matériau factice sans paramètre), puis les variantes « …MiscAllLightsOff » que nos acteurs de véhicule posent sur
    # l'emplacement des feux, comme le studio. Le jeu charge les vraies, et leurs programmes d'affichage.
    eteints = sorted({v["feux_eteints"] for v in vehicules.get("maillages", {}).values()})
    if eteints:
        deja = {x["objet"] for x in liste}
        maitre = vehicules["maitre_des_feux"]
        if maitre not in deja:
            liste.append({"objet": maitre, "type": "Material", "parametres_texture": [], "parametres_scalaires": [],
                          "parametres_vecteur": [], "essai": "maître des feux et vitres des véhicules du jeu"})
        liste += [{"objet": o, "type": "MaterialInstanceConstant", "parent": maitre, "role": "feux_eteints_du_jeu",
                   "static_switch": {}, "essai": "variante « feux éteints » du jeu posée telle quelle sur nos véhicules "
                                                 "(scripts/16_paquet_unreal.py, materiaux_de_remplacement)"}
                  for o in eteints if o not in deja]
    for o in BLUEPRINTS:
        a = (acteurs or {}).get(o)
        x = {"objet": o, "type": "Blueprint", "parent": a["classe_native"] if a else None, "essai": "E2"}
        if a:
            x["lignee"] = a["lignee"]
        if not x["parent"]:
            x["a_completer"] = ("classe native non trouvée (parent dans une extension du moteur) : voir lignee"
                                if a else "classe parente native du jeu : outils/relever_jeu.py")
        liste.append(x)
    absents = [x["objet"] for x in liste if fichier(x["objet"]) not in cat]
    if absents:
        raise SystemExit(f"absents du catalogue : {absents}")
    SORTIE.write_text(json.dumps({"description": __doc__.strip().splitlines()[0],
                                  "releves_du_pc": bool(maitres), "tous_les_maillages_des_dossiers": par_dossier,
                                  "factices": liste}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(liste)} factices ({len(maillages)} maillages de végétation et de balisage ; relevés du PC : "
          f"{'oui' if maitres else 'non'}) -> {SORTIE}")


if __name__ == "__main__":
    main()
