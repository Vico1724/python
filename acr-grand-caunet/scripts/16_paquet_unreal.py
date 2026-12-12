"""Étape 16 - Paquet prêt à importer dans Unreal Engine 5.6 (projet factice « acr », niveau GrandCaunet).

Tout ce qui peut être décidé, converti, découpé, nommé et vérifié hors de l'éditeur l'est ici : il ne reste
dans l'éditeur qu'à lancer pc/etape2_unreal/scripts_editeur/construire_niveau.py, piloté par le manifeste.

Entrées : modele/terrain_sol.glb + textures_sol/ (14), modele/lointain.glb (13), route_habillee.glb,
          ouvrages.glb (11), annexes.glb, balisage.glb (12), data/processed/arbres.csv, arbustes.csv.gz (10),
          balisage.csv (12), chaussee_precise.csv (07), modele/repere.json, data/reference/catalogue_jeu_*.txt.gz,
          pc/etape2_unreal/factices.json ; détails de la chaussée : data/reference/aires_et_pistes.json,
          data/processed/virages_es.csv (04), couloir/troncon_de_route.geojson (05)
Sortie de contrôle : figures/apercu_lointain/details_chaussee.jpg (décalques et feuilles mortes, PK 2100 à 2400)
Sorties : paquet_unreal/ (complet, non versionné) ou, avec --echantillon, pc/etape2_unreal/echantillon/
          (essais E3 et E4 seulement, images allégées, versionné) :
  manifeste.json          un élément par maillage, texture, variante de matériau, groupe d'instances
  maillages/<famille>/SM_*.glb   un maillage par fichier (glTF binaire), une section de matériau nommée
  textures/<famille>/T_*.jpg|png puissances de 2 ; couleur JPEG (sRGB), relief PNG (linéaire, convention DirectX)
  instances/<famille>/SM_*.csv   une ligne par objet à poser, en unités Unreal (cm, degrés)
  controle.json           contrôles relus sur disque

DÉCISIONS (détail dans pc/etape2_unreal/LISEZMOI_PAQUET.md)
- Repère Unreal : X = est, Y = sud, Z = haut, en cm ; origine = axe de la chaussée au PK 0. C'est la convention
  déjà retenue par le kit (repere_unreal.py) et par ACR Extra Stages : UE = 100 * (gX, gZ, gY), g = glTF du projet.
- Chaque maillage est RECENTRÉ sur son pivot (centre de son emprise en plan, altitude minimale, arrondi au cm) ;
  la position de l'acteur est dans le manifeste. Les sommets restent ainsi petits (précision float32 des tampons
  de sommets, bornes et pivots utilisables dans l'éditeur) et l'acteur porte la grande coordonnée (double en UE5).
- Format : glTF binaire (.glb), lu par l'importeur Interchange d'Unreal 5.6 sans greffon. FBX n'est pas retenu :
  son écriture fiable exige le SDK FBX d'Autodesk (non libre, absent ici) ; OBJ ne porte ni plusieurs UV ni
  normales fiables ni noms de section. Les glb ne portent ni image ni matériau texturé : seulement un nom de
  section, pour que l'import ne crée aucun matériau parasite.
- Axes de l'importeur : supposés UE = 100 * (gX, gZ, gY) pour un glb (« X,Z,Y »). Si la mire (E3) montre une
  autre correspondance, relancer avec --axes <valeur lue par construire_niveau.py> : seuls les sommets des glb
  changent, pas le manifeste.
- Sol (--sol jeu, par défaut pour le paquet complet) : le terrain est redécoupé par cellule de 350 m du monde du jeu
  et prend pour parent le matériau de terrain de Bollène ; ses masques (TGA, textures virtuelles) et sa carte de
  couleur viennent de scripts/15b_sols_du_jeu.py. Le découpage dépend du placement de l'étape 1 : relancer ce script
  après pc/etape2_unreal/outils/relever_placement.py si le placement a changé. --sol photo : l'ancien terrain.
Usage : python 16_paquet_unreal.py [--echantillon] [--pk-min A --pk-max B] [--axes X,Z,Y] [--sortie DOSSIER]
                                   [--sol jeu|photo]
"""
import argparse
import csv
import gzip
import io
import json
import math
import shutil
import time
import zlib
from pathlib import Path

import importlib.util
import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree

import regles_arbres
import roches_du_jeu
from acr_geo import FIG, OUT, REF, ROOT

_spec = importlib.util.spec_from_file_location("modele_3d", Path(__file__).with_name("08_modele_3d.py"))
m08 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m08)

MOD = ROOT / "modele"
_f = ROOT / "data" / "reference" / "matieres_du_jeu.json"
MATIERES = json.loads(_f.read_text(encoding="utf-8")) if _f.exists() else {}       # matières du jeu choisies le 13/11/2026


def reglages_du_sol():
    """Textures, nombres et teintes des six couches du sol (matieres_du_jeu.json), pour chaque variante MI_Sol_*."""
    r = {"textures": {}, "scalaires": {}, "vecteurs": {}}
    for c in MATIERES.get("sol", {}).get("couches", {}).values():
        for k in r:
            r[k].update(c.get(k, {}))
    return r if any(r.values()) else None
KIT = ROOT / "pc" / "etape2_unreal"
NOM = "GrandCaunet"
UE = f"/Game/Environments/{NOM}"
NIVEAU = f"/Game/Levels/{NOM}"
GRILLE0 = (913500.0, 6240500.0)     # coin sud-ouest commun des grilles de dalles (Lambert-93)
LOIN_GAMMA, LOIN_GAIN = 0.72, 1.08            # courbe d'éclaircissement des images lointaines (--lointain-clarte)
LOIN_APLAT_DE, LOIN_APLAT_A = 150.0, 800.0   # m de la route : début et fin de l'adoucissement des normales lointaines
LOIN0 = (880000, 6210000)             # coin sud-ouest de la grille kilométrique de l'anneau lointain
# Barres rocheuses du massif lointain (--falaises) : la photo aérienne voit les falaises d'en haut, donc à peine ;
# vues de la route ce sont de longues barres de calcaire clair. Là où le relief est très raide, l'image prend une
# teinte de calcaire. Pentes en degrés : début et fin de la transition, pour le relief à 5 m puis pour celui à 25 m
# (qui écrase les falaises, d'où des seuils plus bas).
# Vu en jeu le 13/11/2026 au soir (captures du directeur et relevé du sixième essai) : les falaises lointaines sortaient en
# taches pâles et floues, ou restaient sombres (PK 3920 à 3960, 4320, 5400), là où la reconnaissance montre des barres
# calcaires blanches, nettes, rayées de strates. Depuis le 14/11/2026 : teinte plus blanche et plus couvrante, élargie de
# 2 m au lieu de 4 (moins de flou), et rayée de strates horizontales tirées de l'altitude (une tous les strates_m).
# Depuis le 14/11/2026 (falaises lointaines encore « floues, trop petites ») : la pente vient d'abord du MNT LiDAR HD à
# 2 m (data/raw/lointain/mnt_lidarhd_2m.tif, jusqu'à 2,2 km de l'axe, voir 13_paysage_lointain.py), où une paroi dépasse
# 60 degrés ; seuils choisis pour couvrir la même part du massif que ceux du RGE ALTI (0,4 % puis 0,15 % de la surface
# au-delà du début et de la fin), mais aux bords nets du relevé. Le RGE ALTI à 5 m prend le relais au-delà, par un fondu
# de 150 m avant le bord du relevé (fondu_m).
FALAISE = {"pente_2m_deg": (55.0, 68.0), "pente_5m_deg": (46.0, 58.0), "fondu_m": 150.0,
           "couleur": (218, 212, 198), "taux": 0.86, "elargir_m": 2.0, "strates_m": 3.4, "strates": 0.20}
# faces du relief lointain rendues par la roche du jeu (--falaises-roche) ; 1 100 m jusqu'au 14/11/2026, 2 000 m depuis
# que le relief lointain suit le relevé laser jusqu'à 2 km
# Captures du directeur du 14/11/2026 (onzième version) : falaises lointaines en « dômes lisses blanc rosé » (texture de
# roche dépliée à 2,5 m, illisible de loin) et au pied « en dents de scie ». Depuis : dépliage à uv_m (motif de 17,5 m,
# 7 fois celui du bord de route) et roche étendue de proche en proche (anneaux) aux triangles de plus de pente_bord_deg.
# Le relief lointain étant désormais maillé à 2,5-10 m (au lieu de 10-20 m) jusqu'à 2 km, chaque face raide n'est plus
# recoupée en 16 mais selon sa taille : morceaux de coupe_m (+ 1 m tous les coupe_par_m de distance à la route, le grain
# fin ne se voit plus au loin), de 1 à ROMPRE["coupes"] par côté.
FALAISE_ROCHE = {"pente_deg": 48.0, "a_m": 2000.0, "uv_m": 17.5, "pente_bord_deg": 40.0, "anneaux": 1,
                 "coupe_m": 2.5, "coupe_par_m": 400.0}
# Vu en jeu le 13/11/2026 : massifs lointains blancs, d'aspect enneigé, et rayés de bandes horizontales. Les bancs
# (strates) sont retirés, la teinte est moins claire et moins couvrante, et elle n'est plus posée au-delà du relief à
# 5 m (6 km environ) : le relief à 25 m ne montre pas les falaises, les seuils abaissés teintaient des versants entiers.
TRONCON = 200.0                       # m de PK par tronçon de route et d'ouvrages
PK_E3 = 1653.0                        # pont à parapets de pierre : la dalle qui le contient
PK_E4 = (1600.0, 1800.0)              # 200 m autour de ce pont
SEED = 16
M_SIMPLE = "/Game/Materials/General/Masters/M_Simple"
EDITEUR = "/Game/GC_EditeurSeulement"          # jamais livré : matériau de secours, mires
SECOURS = f"{EDITEUR}/M_GC_Secours"
PARAM_SIMPLE = {"couleur": "Simple_BaseColor_Texture", "orm": "Simple_OcclRoughMet_Texture", "relief": "Simple_Normal_Texture"}
PARAM_SECOURS = {"couleur": "Couleur", "orm": "ORM", "relief": "Relief"}
# Relevé dans le jeu le 11/11/2026 (pc/etape2_unreal/PROTOCOLE.md § 0 bis) : les trois noms de paramètres sont exacts,
# mais M_Simple n'échantillonne ses textures que si ses static switch « Simple_Use_*_Texture » sont actifs, et ils ne
# le sont pas par défaut. construire_niveau.py prend donc pour parent, à la place de M_Simple, la variante du jeu
# MI_SisteronConcrete01 (factices.json, "role": "modele_m_simple"), et donne un relief plat aux variantes sans relief.
# Le manifeste continue de nommer M_Simple : c'est l'import qui substitue.
A_CONFIRMER = ("noms de paramètres confirmés dans le jeu ; M_Simple nommé ici est remplacé à l'import par la variante "
               "modèle du jeu (factices.json, role modele_m_simple), dont les static switch de texture sont actifs ; "
               "sans --parent jeu, le script d'import utilise le parent de secours M_GC_Secours")
# Sol « façon jeu » (--sol jeu) : variante de terrain de Bollène prise pour parent (paillis, aiguilles de pin, herbe
# haute, herbe sèche, terre, cailloux déjà actifs), cellules de 350 m comme dans le jeu, carte de couleur 4096.
# Herbes des bas-côtés (--herbes jeu). Échelles : du 5e au 95e centile de celles de Bollène (du 5e au 50e pour
# WildGrass05, dont les plus grandes touffes font 7 m). Disparition entre 100 et 150 m, sans ombre, comme dans le jeu.
# Vu en jeu le 13/11/2026 : herbes sèches jaune paille de 0,6 à 1,5 m jusqu'au ras de l'asphalte, alors que la réalité
# (vidéo de reconnaissances, novembre) montre une herbe rase verte de 5 à 30 cm, des feuilles mortes et de la pierraille.
# Deux mélanges : « vert » sur la bande d'herbe des accotements, « sec » ailleurs (garrigue, sous-bois clair), où les
# touffes sèches restent, mais basses. Tailles natives lues dans le jeu (largeur, hauteur) ; l'échelle donne la hauteur.
# 11/12/2026 (talus et bas-côtés nus, captures k3, k5, k6 ; Street View : herbe sèche et garrigue jusque sur les talus) :
# bande de 14 à 18 m, portée de 4,5 à 6 m, 44 à 66 candidats par mètre ; pentes : raréfiées de 32 à 52 degrés (28 à 48
# avant), une sur deux gardée au-delà (une sur trois avant) ; talus « éboulis » végétalisés selon Street View : bonus_talus.
HERBES = {"dossier": "/Game/Foliage/GroundCover", "bande_m": 18.0, "debut_m": 0.35, "portee_m": 6.0, "bonus_talus": 0.35,
          "candidats_par_metre": 66, "disparition_cm": [9000, 14000], "petit": "GreenGrassLong02/SM_GreengrassLong02",
          # pente : au-dessus de pente_min_deg la touffe est couchée sur le terrain (jusqu'à pente_max_deg) ; entre les deux
          # premières valeurs de pente_rare_deg, la part gardée tombe de 1 à la troisième
          "pente_min_deg": 6.0, "pente_max_deg": 55.0, "pente_rare_deg": (32.0, 52.0, 0.5),
          "maillages": {"GreenGrass03/SM_Greengrass03": {"vert": 0.62, "sec": 0.12, "echelle": [0.8, 1.5], "largeur_m": 1.49},       # 14 à 27 cm
                        "GreenGrassLong02/SM_GreengrassLong02": {"vert": 0.36, "sec": 0.08, "echelle": [0.6, 1.1], "largeur_m": 0.93},  # 17 à 32 cm
                        # Plantain (SM_Ribwort_01) et herbe sauvage (SM_WildGrass01) retirés le 14/11/2026. Vus en jeu le
                        # 13/11 au soir : 24 000 touffes d'un noir pur. Leur matériau (MI_Ribwort, MI_WildGrass01) a
                        # l'interrupteur UseRVTBaseColor : il prend sa couleur dans la texture virtuelle du sol du niveau
                        # d'origine, que notre sol n'alimente pas. Avant d'ajouter une herbe du jeu ici, vérifier que
                        # son matériau n'a pas cet interrupteur (acr-ref export du MI).
                        # feuilles mortes (SM_Dead_Leaves_01) retirées le 13/11/2026 : rendues en taches d'un noir pur en jeu
                        "DryGrass05/SM_Drygrass05": {"vert": 0.0, "sec": 0.44, "echelle": [0.55, 0.95], "largeur_m": 1.47},          # 18 à 31 cm
                        "DryGrass06/SM_Drygrass06": {"vert": 0.0, "sec": 0.18, "echelle": [0.42, 0.72], "largeur_m": 1.53},           # 34 à 59 cm
                        "WildGrass/SM_WildGrass03": {"vert": 0.0, "sec": 0.14, "echelle": [1.5, 2.6], "largeur_m": 0.62},             # 21 à 36 cm
                        # Pierraille calcaire claire, omniprésente sur les accotements et les talus de la reconnaissance.
                        # Jusqu'au 13/11/2026 : trois pierres du jeu (Grèce) de 15 à 100 cm. Vues en jeu : blocs ronds
                        # gris-rosé, bien trop gros (« accotements d'herbe et de petite pierraille blanche, sans blocs »).
                        # Depuis : pierres du projet (scripts/pierres_calcaires.py), anguleuses, dans notre roche claire,
                        # de 10 à 38 cm ; l'échelle est la longueur de la pierre en mètres.
                        f"{UE}/Props/Stones/SM_GrandCaunetStoneA": {"vert": 0.012, "sec": 0.07, "echelle": [0.10, 0.30], "largeur_m": 1.0},
                        f"{UE}/Props/Stones/SM_GrandCaunetStoneB": {"vert": 0.014, "sec": 0.08, "echelle": [0.12, 0.38], "largeur_m": 1.0},
                        f"{UE}/Props/Stones/SM_GrandCaunetStoneC": {"vert": 0.014, "sec": 0.06, "echelle": [0.10, 0.32], "largeur_m": 1.0}}}
# Buissons (--buissons jeu) : à l'import, attribution.py choisit dans ce dossier le maillage à la taille de chaque
# arbuste (Willow_01, 03a, 03b, 04a : 0,5 à 1,4 m de haut). À Bollène ils disparaissent entre 100 et 150 m et ne
# portent pas d'ombre ; ici entre 150 et 220 m, parce qu'ils tiennent lieu de garrigue.
BUISSONS = {"maillage": "/Game/Foliage/GroundCover/Willow/SM_Willow_03a", "hauteur_min_m": 0.55,
            "boxthorn_a_partir_de_m": 1.3, "disparition_cm": [15000, 22000]}
# Parapets, murs et tabliers : leur matière est héritée de deux matériaux de mur de Bollène (factices.json, role
# parent_du_jeu). Lu dans le jeu le 12/11/2026 : les murs de pierre de Bollène sont dépliés à 5 m par unité et
# peints de gris aux sommets (médiane 135, alpha 255) ; ses murs de béton à 3,14 m par unité, sans couleur. Nos
# parapets sont dépliés à 2 m par unité (scripts/11_route_ouvrages.py, S_PAROI).
# Relevé du test de la septième version : avec le presque blanc ci-dessous, les parapets sont sortis ENCORE PLUS moussus
# (« face brun-vert bruitée, comme de la haie »). C'est donc l'inverse : blanc = mousse, noir = pierre. Couleur noire.
# (Écrit le 14/11/2026 au matin, et faux :) presque blanc. Le gris médian (135) donnait moitié pierre, moitié mousse brun sombre (la couleur
# de sommet dose le mélange des deux matières du mur) : murets « brun moussu ou noirs » au relevé du sixième essai.
MURS_DU_JEU = {"pierre": {"uv": 2.0 / 5.0, "couleur": (0, 0, 0, 255)},
               "pierre_sombre": {"uv": 2.0 / 5.0, "couleur": (0, 0, 0, 255)},
               "beton": {"uv": 2.0 / 3.144, "couleur": None}, "dalle": {"uv": 2.0 / 3.144, "couleur": None},
               "chaperon": {"uv": 2.0 / 3.144, "couleur": None},
               # Depuis le test de la treizième version (14/11/2026) : enduits de la zone de départ et du long mur (11, 12) sur
               # le béton du jeu, monolithe sur la roche du jeu (matieres_du_jeu.json, clé herite_de ; voir materiaux_modele).
               # Couleur de sommet de la roche : celle du poteau de béton de pierres_calcaires.py (usure 90/255).
               "enduit_clair": {"uv": 2.0 / 3.144, "couleur": None}, "enduit_ocre": {"uv": 2.0 / 3.144, "couleur": None},
               "enduit_maison": {"uv": 2.0 / 3.144, "couleur": None}, "enduit_blanc": {"uv": 2.0 / 3.144, "couleur": None},
               "pierre_ocre": {"uv": 2.0 / 2.5, "couleur": (90, 0, 255, 255)}}
# Câbles électriques entre les poteaux (maillage à nous) : trois par portée, accrochés à la traverse du poteau du jeu
# (bouts à ±1 m, milieu), à 8,6 m du sol ; flèche de 0,8 m pour 60 m de portée.
# Rayon : 2 cm jusqu'au 13/11/2026 ; relevés des quatrième et sixième essais (PK 3000) : « faisceau de gros câbles noirs très
# visibles », alors que les fils réels sont fins et à peine visibles.
CABLES = {"portee_max_m": 115.0, "fleche_par_m2": 0.8 / 60.0 ** 2, "segments": 12, "rayon_m": 0.008, "couleur": (46, 46, 48)}
# Rubalise du rallye : ruban de 7,5 cm à rayures rouges et blanches, tendu à 0,9 m entre des piquets du jeu.
RUBALISE = {"hauteur_m": 0.90, "largeur_m": 0.075, "periode_m": 0.30, "fleche_par_m": 0.012,
            "rouge": (196, 32, 30), "blanc": (232, 232, 228)}
# Lisses en bois (aires, clôtures) et barrières de piste forestière (rouges) : couleur unie.
LISSES = {"couleurs": {"lisse_bois": (146, 134, 114), "barriere_de_piste": (170, 42, 36)}}
GLISSIERE = {"dossier": "/Game/Props/Guardrails/MetalGuardrailA", "debut": "SM_MetalGuardrailASimpleBegin",
             "milieu": "SM_MetalGuardrailASimpleCenter", "fin": "SM_MetalGuardrailASimpleEnd", "module_m": 4.0,
             "enfoncement_m": 0.05}
SOL_PARENT = "/Game/Environments/MonteCarloS1Bollene/TerrainMaterial/MI_MonteCarloS1BolleneTerrainFirstChild"
SOL_CELLULE_M = 350.0
SOL_MASQUE_PX = 1024
SOL_LISERE_M = (0.10, 0.60)           # liseré de pierraille : plein jusqu'à 10 cm du bord de l'enrobé, effacé à 60 cm
# (0,02 ; 0,40) jusqu'au 11/12/2026 ; depuis, le liseré d'enrobé en relief (BORD_RELIEF) couvre les 7 à 19 premiers cm :
# la bande de gravier et de terre visible au pied de la tranche, avant l'herbe, est élargie d'autant
SOL_CARTE_PX = 4096
SOL_CARTE_UNITE_M = 70.0              # côté de la carte = UVDivideWP x 70 m (relevé sur Hafren South et Bollène)
SOL_CARTE_CIBLE = {"moyenne": 118.0}   # clarté moyenne visée sur le terrain, sur 255 (celle de Bollène est de 86,5)
IMPORT_MAILLAGE = {"collision": "aucune", "nanite": False, "generer_lightmap_uv": False, "importer_materiaux": False,
                   "importer_textures": False, "recalculer_normales": False, "recalculer_tangentes": True,
                   "combiner_maillages": True, "echelle_import": 1.0}


# --- repère --------------------------------------------------------------------------------------------
class Axes:
    """Correspondance supposée de l'importeur glb : UE (cm) = 100 * M . g_fichier (m). Valeur « X,Z,Y » :
    UE.X = g.X, UE.Y = g.Z, UE.Z = g.Y. Le paquet écrit g_fichier = M^-1 . (UE_local / 100)."""

    D = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float)          # glTF du projet -> UE voulu

    def __init__(self, texte="X,Z,Y"):
        self.texte = texte
        M = np.zeros((3, 3))
        for i, c in enumerate(texte.replace(" ", "").split(",")):
            s = -1.0 if c.startswith("-") else 1.0
            M[i, "XYZ".index(c.lstrip("+-").upper())] = s
        if abs(abs(np.linalg.det(M)) - 1) > 1e-9:
            raise SystemExit(f"--axes {texte} : ce n'est pas une permutation signée des axes")
        self.M, self.Minv = M, np.linalg.inv(M)
        self.retourner = np.linalg.det(self.Minv @ self.D) < 0      # orientation des triangles à inverser

    @staticmethod
    def ue(g):
        """glTF du projet (m) -> Unreal (cm)."""
        g = np.asarray(g, float)
        return 100.0 * g[..., [0, 2, 1]]

    def fichier(self, ue_local_cm):
        return (np.asarray(ue_local_cm, float) / 100.0) @ self.Minv.T

    def depuis_fichier(self, g_fichier):
        return 100.0 * (np.asarray(g_fichier, float) @ self.M.T)


def points_de_controle(ch, ref):
    out = []
    for nom, pk in (("départ (PK 0)", 0.0), ("arrivée (PK 6736)", 6736.0)):
        i = int(np.argmin(np.abs(ch["pk"] - pk)))
        x, y, z = (float(v) for v in ch["A"][i])
        g = m08.to_gltf(np.array([[x, y, z]]), ref)[0].astype(float)
        out.append({"nom": nom, "pk_m": pk, "lambert93_m": [round(x, 2), round(y, 2), round(z, 2)],
                    "gltf_m": [round(float(v), 2) + 0.0 for v in g],
                    "unreal_cm": [round(float(v), 1) + 0.0 for v in Axes.ue(g)]})
    return out


# --- lecture des glb du modèle --------------------------------------------------------------------------
def lire_glb(path):
    """Maillages (nom, pos, nrm, uv, idx) et matériau (nom, couleur RVBA, rugosité, image de base en octets ou
    chemin, normal map) d'un glb du projet."""
    path = Path(path)
    b = path.read_bytes()
    n = int(np.frombuffer(b, "<u4", 1, 12)[0])
    gl = json.loads(b[20:20 + n])
    binoff = 20 + n + 8

    def vue(i):
        v = gl["bufferViews"][i]
        o = binoff + v.get("byteOffset", 0)
        return b[o:o + v["byteLength"]]

    def arr(i):
        a = gl["accessors"][i]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        v = gl["bufferViews"][a["bufferView"]]
        return np.frombuffer(b, dt, a["count"] * k, binoff + v.get("byteOffset", 0)).reshape(-1, k)

    def image(tex):
        im = gl["images"][gl["textures"][tex["index"]]["source"]]
        return path.parent / im["uri"] if "uri" in im else vue(im["bufferView"])

    out = []
    for m in gl["meshes"]:
        p = m["primitives"][0]
        mat = gl["materials"][p["material"]]
        pbr = mat.get("pbrMetallicRoughness", {})
        out.append({"nom": m["name"], "pos": arr(p["attributes"]["POSITION"]).astype(np.float64),
                    "nrm": arr(p["attributes"]["NORMAL"]).astype(np.float64),
                    "uv": arr(p["attributes"]["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in p["attributes"] else None,
                    "idx": arr(p["indices"]).reshape(-1, 3).astype(np.int64),
                    "mat": {"nom": mat.get("name", "?"), "couleur": pbr.get("baseColorFactor", [1, 1, 1, 1]),
                            "rugosite": pbr.get("roughnessFactor", 0.9), "metal": pbr.get("metallicFactor", 0.0),
                            "image": image(pbr["baseColorTexture"]) if "baseColorTexture" in pbr else None,
                            "relief": image(mat["normalTexture"]) if "normalTexture" in mat else None}})
    return out


# --- écriture d'un glb « géométrie seule » ----------------------------------------------------------------
def ecrire_glb(path, nom, section, pos, nrm, uv, tri, couleur=None):
    """Un maillage, un nœud, une section de matériau (nom seulement, sans texture) : l'import ne crée aucun
    matériau ni texture, et la section porte le nom de la variante à lui affecter. couleur : RVBA par sommet
    (octets), ou None."""
    gl = {"asset": {"version": "2.0", "generator": "acr-grand-caunet 16_paquet_unreal.py"}, "scene": 0,
          "scenes": [{"nodes": [0]}], "nodes": [{"name": nom, "mesh": 0}],
          "meshes": [{"name": nom, "primitives": [{"attributes": {}, "material": 0, "mode": 4}]}],
          "materials": [{"name": section, "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1.0],
                                                                    "metallicFactor": 0.0, "roughnessFactor": 0.9}}],
          "accessors": [], "bufferViews": [], "buffers": []}
    blob = bytearray()

    def acc(a, kind, target, minmax=False):
        while len(blob) % 4:
            blob.append(0)
        gl["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        d = {"bufferView": len(gl["bufferViews"]) - 1,
             "componentType": {np.float32: 5126, np.uint32: 5125, np.uint16: 5123, np.uint8: 5121}[a.dtype.type],
             "count": int(len(a) if a.ndim > 1 else a.size), "type": kind}
        if a.dtype.type is np.uint8:
            d["normalized"] = True
        if minmax:
            d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        gl["accessors"].append(d)
        return len(gl["accessors"]) - 1

    pr = gl["meshes"][0]["primitives"][0]
    pr["attributes"]["POSITION"] = acc(pos.astype(np.float32), "VEC3", 34962, True)
    pr["attributes"]["NORMAL"] = acc(nrm.astype(np.float32), "VEC3", 34962)
    if uv is not None:
        pr["attributes"]["TEXCOORD_0"] = acc(uv.astype(np.float32), "VEC2", 34962)
    if couleur is not None:
        pr["attributes"]["COLOR_0"] = acc(np.ascontiguousarray(couleur, dtype=np.uint8), "VEC4", 34962)
    pr["indices"] = acc(tri.ravel().astype(np.uint16 if len(pos) < 65536 else np.uint32), "SCALAR", 34963)
    while len(blob) % 4:
        blob.append(0)
    gl["buffers"].append({"byteLength": len(blob)})
    js = json.dumps(gl, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"glTF" + np.array([2, 12 + 8 + len(js) + 8 + len(blob)], "<u4").tobytes())
        f.write(np.array([len(js), 0x4E4F534A], "<u4").tobytes() + js)
        f.write(np.array([len(blob), 0x004E4942], "<u4").tobytes() + bytes(blob))


def sous_maillage(pos, nrm, uv, tri, sel):
    used, inv = np.unique(tri[sel], return_inverse=True)
    return pos[used], nrm[used], (uv[used] if uv is not None else None), inv.reshape(-1, 3)


def dedoublonne(pos, nrm, uv, tri):
    """Fusionne les sommets strictement identiques (position, normale, UV au 1/10 de mm près)."""
    cle = np.round(np.hstack([pos * 1e4, nrm * 1e4] + ([uv * 1e6] if uv is not None else []))).astype(np.int64)
    _, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    t = inv[tri]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return pos[premier], nrm[premier], (uv[premier] if uv is not None else None), t


class Paquet:
    def __init__(self, sortie, axes, echantillon, pk_min, pk_max):
        self.sortie, self.axes, self.echantillon = Path(sortie), axes, echantillon
        self.pk_min, self.pk_max = pk_min, pk_max
        self.elements, self.vus = [], set()

    def ajoute(self, e):
        if e["nom"] in self.vus:
            raise SystemExit(f"nom en double : {e['nom']}")
        self.vus.add(e["nom"])
        self.elements.append(e)
        return e

    def garde(self, essais):
        """En échantillon, seuls les éléments des essais E3 et E4 sont écrits."""
        return not self.echantillon or bool({"E3", "E4"} & set(essais))

    def maillage(self, nom, famille, dest, pos_g, nrm_g, uv, tri, section, essais, pk=None, extra=None,
                 couleur_nulle=False, couleur=None, couleurs=None):
        """pos_g, nrm_g : glTF du projet (m) ; écrit le glb recentré et renvoie l'élément du manifeste.
        couleur_nulle : couleur de sommet (0, 0, 0, 0) partout, comme les sommets ordinaires des sols du jeu ; sans
        elle Unreal donne du blanc opaque, que le matériau de terrain du jeu pourrait lire comme un masque plein."""
        ue = Axes.ue(pos_g)
        lo, hi = ue.min(0), ue.max(0)
        pivot = np.round(np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]))
        loc = ue - pivot
        f = self.axes.fichier(loc)
        n_ue = np.asarray(nrm_g, float)[:, [0, 2, 1]]
        n_f = n_ue @ self.axes.Minv.T
        n_f /= np.maximum(np.linalg.norm(n_f, axis=1, keepdims=True), 1e-12)
        t = tri[:, [0, 2, 1]] if self.axes.retourner else tri
        if uv is not None and not famille.startswith("terrain") and not famille.startswith("lointain"):
            uv = uv - np.floor(uv.min(0))      # UV répétées : petites valeurs (précision), même aspect
            # garde-fou : Unreal range les UV en demi-flottants (65 504 au plus, pas de 1 au-delà de 1 024) ; un maillage
            # dont les UV s'étalent sur des milliers d'unités sort noir ou flou (prolongement du Lion d'Or, 14/11/2026)
            if len(uv) and float(np.ptp(uv, axis=0).max()) > 1024.0:
                raise SystemExit(f"{nom} : UV étalées sur {float(np.ptp(uv, axis=0).max()):.0f} unités (demi-flottants du moteur)")
        if couleurs is None:                                 # couleurs : une par sommet (n, 4), sommets gardés tels quels
            f, n_f, uv, t = dedoublonne(f, n_f, uv, t)
        fichier = Path("maillages") / famille / f"{nom}.glb"
        if couleur_nulle:
            couleur = (0, 0, 0, 0)
        ecrire_glb(self.sortie / fichier, nom, section, f, n_f, uv, t,
                   couleur=np.asarray(couleurs, np.uint8) if couleurs is not None
                   else np.tile(np.array(couleur, np.uint8), (len(f), 1)) if couleur is not None else None)
        e = {"type": "StaticMesh", "nom": nom, "fichier": fichier.as_posix(), "destination": dest,
             "chemin_ue": f"{dest}/{nom}", "section_materiau": section, "materiau": section,
             "import": IMPORT_MAILLAGE,
             "acteur": {"label": nom, "position_cm": pivot.tolist(), "rotation_deg": [0.0, 0.0, 0.0],
                        "echelle": [1.0, 1.0, 1.0], "collision": "NoCollision", "mobilite": "Static",
                        "ombre_portee": not famille.startswith("lointain")},
             "bornes_locales_cm": {"min": np.round(loc.min(0), 1).tolist(), "max": np.round(loc.max(0), 1).tolist()},
             "sommets": int(len(f)), "triangles": int(len(t)), "essais": essais}
        if couleur is not None:
            e["couleur_de_sommet"] = [int(v) for v in couleur]
        if pk is not None:
            e["pk_m"] = [round(float(pk[0]), 1), round(float(pk[1]), 1)]
        if extra:
            e.update(extra)
        return self.ajoute(e)

    def texture(self, nom, famille, dest, image, essais, relief=False, adressage="Wrap", px_max=None, qualite=95,
                copie_si_possible=None):
        """image : PIL.Image (couleur RVB, ou relief déjà en convention DirectX) ; écrit JPEG (couleur) ou PNG
        (relief). copie_si_possible : fichier JPEG source à recopier tel quel (évite une recompression)."""
        w, h = image.size
        if px_max and w > px_max:
            image = image.resize((px_max, px_max), Image.LANCZOS)
            copie_si_possible = None
        w, h = image.size
        if (w & (w - 1)) or (h & (h - 1)):
            raise SystemExit(f"{nom} : {w} x {h} n'est pas une puissance de 2")
        ext = ".png" if relief else ".jpg"
        fichier = Path("textures") / famille / f"{nom}{ext}"
        out = self.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        if copie_si_possible is not None and not relief:
            shutil.copyfile(copie_si_possible, out)
        elif relief:
            image.save(out, "PNG", optimize=True)
        else:
            image.convert("RGB").save(out, "JPEG", quality=qualite, optimize=True, subsampling=0 if qualite >= 90 else 2)
        return self.ajoute({"type": "Texture2D", "nom": nom, "fichier": fichier.as_posix(), "destination": dest,
                            "chemin_ue": f"{dest}/{nom}", "dimensions": [w, h],
                            "import": {"srgb": not relief,
                                       "compression": "TC_Normalmap" if relief else "TC_Default",
                                       "groupe_lod": "TEXTUREGROUP_WorldNormalMap" if relief else "TEXTUREGROUP_World",
                                       "adressage": adressage, "mipmaps": "FromTextureGroup",
                                       "virtual_texture_streaming": False,
                                       "convention_relief": "DirectX (vert inversé) : ne PAS cocher Flip Green Channel"
                                       if relief else None},
                            "essais": essais})

    def masque(self, nom, famille, dest, rvba, essais):
        """Masque de matières (RVBA, linéaire) pour le matériau de terrain du jeu : TGA sans compression, parce
        qu'Unreal retouche les couleurs des PNG là où l'alpha est nul ; texture virtuelle, comme les masques du jeu."""
        h, w = rvba.shape[:2]
        fichier = Path("textures") / famille / f"{nom}.tga"
        out = self.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(rvba, "RGBA").save(out, "TGA")
        return self.ajoute({"type": "Texture2D", "nom": nom, "fichier": fichier.as_posix(), "destination": dest,
                            "chemin_ue": f"{dest}/{nom}", "dimensions": [w, h],
                            "import": {"srgb": False, "compression": "TC_Masks", "groupe_lod": "TEXTUREGROUP_World",
                                       "adressage": "Clamp", "mipmaps": "FromTextureGroup",
                                       "virtual_texture_streaming": True, "convention_relief": None},
                            "essais": essais})

    def materiau_du_jeu(self, nom, dest, parent, textures, scalaires, essais, note=None, reglages=None):
        """Variante dont le parent est une variante du jeu (factices.json, role parent_du_jeu) : elle n'y règle que
        les textures et les nombres donnés ici, et hérite du reste, static switch compris.
        reglages : {"textures": {paramètre: chemin /Game/...}, "scalaires": {...}, "vecteurs": {...}} posés en plus
        (data/reference/matieres_du_jeu.json)."""
        e = {"type": "MaterialInstance", "nom": nom, "destination": dest, "chemin_ue": f"{dest}/{nom}",
             "parent_jeu_pressenti": parent, "parent_du_jeu": parent, "parametres_texture": dict(textures),
             "parametres_scalaires": {k: float(v) for k, v in scalaires.items()},
             "parent_secours": SECOURS, "parametres_secours": {},
             "static_switch": "aucun ne doit être modifié", "essais": essais}
        if note:
            e["note"] = note
        if reglages:
            e["reglages_du_jeu"] = reglages
        return self.ajoute(e)

    def materiau(self, nom, dest, textures, essais, parent_jeu=M_SIMPLE, alternatif=None, note=None):
        """textures : {"couleur": nom de texture, "orm": ..., "relief": ...}"""
        e = {"type": "MaterialInstance", "nom": nom, "destination": dest, "chemin_ue": f"{dest}/{nom}",
             "parent_jeu_pressenti": parent_jeu, "parametres_texture": {PARAM_SIMPLE[k]: v for k, v in textures.items()},
             "parent_secours": SECOURS, "parametres_secours": {PARAM_SECOURS[k]: v for k, v in textures.items()},
             "static_switch": "aucun ne doit être modifié", "a_confirmer": A_CONFIRMER, "essais": essais}
        if alternatif:
            e["parent_jeu_alternatif_e3b"] = alternatif
        if note:
            e["note"] = note
        r = MATIERES.get("materiaux", {}).get(nom)
        if r and not self.echantillon:                       # teintes et nombres posés sur le parent du jeu de ce matériau
            e["reglages_du_jeu"] = {k: r[k] for k in ("textures", "scalaires", "vecteurs") if r.get(k)}
        return self.ajoute(e)


# --- utilitaires de données ------------------------------------------------------------------------------
def releve_vert(rgb_u8):
    """Normal map OpenGL (vert = nord, Y+) -> DirectX (Y-) : canal vert inversé."""
    a = np.array(rgb_u8, dtype=np.uint8, copy=True)
    a[..., 1] = 255 - a[..., 1]
    return a


def reechantillonne_relief(im, px):
    """Réduit une normal map en moyennant les vecteurs puis en les renormalisant."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 127.5 - 1.0
    if a.shape[0] != px:
        a = np.stack([np.asarray(Image.fromarray(a[..., k]).resize((px, px), Image.BILINEAR)) for k in range(3)], 2)
    a[..., 2] = np.maximum(a[..., 2], 0.05)
    a /= np.linalg.norm(a, axis=2, keepdims=True)
    return np.clip((a * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)


def image_unie(rgb, px=8):
    return Image.new("RGB", (px, px), tuple(int(round(v)) for v in rgb))


def lin_vers_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055) * 255


class PK:
    """PK de points quelconques : axe de chaussee_precise.csv le plus proche (glTF du projet)."""

    def __init__(self, ch, ref):
        self.pk = ch["pk"]
        self.A = m08.to_gltf(ch["A"], ref).astype(float)
        self.t = cKDTree(self.A[:, [0, 2]])

    def __call__(self, g):
        _, k = self.t.query(np.asarray(g)[:, [0, 2]])
        return self.pk[k]


def recouvre(pk, a, b):
    return pk is not None and pk[1] > a and pk[0] < b


def essais_par_pk(pkr, e3=False):
    s = []
    if e3:
        s.append("E3")
    if recouvre(pkr, *PK_E4):
        s.append("E4")
    return s + ["complet"]


# --- familles ----------------------------------------------------------------------------------------------
def terrain(P, ref, pkf, args):
    """Dalles de 500 m (hors bande route) et sous-dalles de 100 m (bande route, 5 cm) de terrain_sol.glb."""
    man = json.loads((OUT / "textures_sol.json").read_text(encoding="utf-8"))
    ms = {m["nom"]: m for m in lire_glb(MOD / "terrain_sol.glb")}
    tex_dest, mesh_dest, mat_dest = f"{UE}/Terrain/Textures", f"{UE}/Terrain/Meshes", f"{UE}/Terrain/Materials"
    # point du pont E3
    ch = pkf
    gE3 = ch.A[int(np.argmin(np.abs(ch.pk - PK_E3)))]
    orm = None
    n = {"dalles": 0, "sous_dalles": 0}
    for d in man["dalles"]:
        bx, by = d["dalle_l93"][:2]
        i, j = int(round((bx - GRILLE0[0]) / 500)), int(round((by - GRILLE0[1]) / 500))
        listes = [("dalle", d, f"{i}_{j}", f"{i}y{j}")]
        for s in d["sous_dalles"]:
            sx, sy = s["cellule_l93"][:2]
            si, sj = int(round((sx - GRILLE0[0]) / 100)), int(round((sy - GRILLE0[1]) / 100))
            listes.append(("sous", s, f"{si}_{sj}", f"{si}y{sj}"))
        for genre, e, suf, suf_t in listes:
            m = ms[e["nom"]]
            pkr = pkf(m["pos"][m["idx"].ravel()])
            pkr = (float(pkr.min()), float(pkr.max())) if genre == "sous" else None
            if genre == "dalle":
                em = e["emprise_l93"]
                x, y = gE3[0] + ref["x0"], ref["y0"] - gE3[2]
                e3 = em[0] <= x <= em[2] and em[1] <= y <= em[3] and bx <= x < bx + 500 and by <= y < by + 500
                pk_dalle = pkf(m["pos"])
                dans = (pk_dalle >= PK_E4[0]) & (pk_dalle <= PK_E4[1])
                essais = (["E3"] if e3 else []) + (["E4"] if e3 or dans.mean() > 0.2 else []) + ["complet"]
                nom_sm, nom_mi = f"SM_{NOM}Terrain_{suf}", f"MI_Terrain_{suf_t}"
                nom_t, nom_n = f"T_Terrain_{suf_t}", f"T_TerrainN_{suf_t}"
                px_c, px_n = args.px_dalle, 1024
                famille = "terrain"
            else:
                essais = essais_par_pk(pkr)
                nom_sm, nom_mi = f"SM_{NOM}TerrainFin_{suf}", f"MI_TerrainFin_{suf_t}"
                nom_t, nom_n = f"T_TerrainFin_{suf_t}", f"T_TerrainFinN_{suf_t}"
                px_c, px_n = 2048, 1024
                famille = "terrain_fin"
            if not P.garde(essais):
                continue
            if P.echantillon:      # images allégées pour tenir dans le dépôt
                px_c = 1024 if genre == "dalle" else 2048
                px_n = 512
            if args.pk_min is not None and pkr is not None and not recouvre(pkr, args.pk_min, args.pk_max):
                continue
            if orm is None:
                orm = P.texture("T_GC_ORM_Sol", "commun", f"{UE}/Shared/Textures", image_unie((255, 242, 0)), ["E3", "E4", "complet"])
            src_c = MOD / e["couleur"]
            im = Image.open(src_c)
            copie = src_c if (im.size[0] == px_c and src_c.suffix == ".jpg" and not P.echantillon) else None
            P.texture(nom_t, famille, tex_dest, im.convert("RGB"), essais, adressage="Clamp", px_max=px_c,
                      qualite=95 if not P.echantillon else 88, copie_si_possible=copie)
            if im.size[0] != px_c and im.size[0] < px_c:
                raise SystemExit(f"{nom_t} : image source plus petite que {px_c}")
            rel = reechantillonne_relief(Image.open(MOD / e["relief"]), px_n)
            P.texture(nom_n, famille, tex_dest, Image.fromarray(releve_vert(rel)), essais, relief=True, adressage="Clamp")
            P.materiau(nom_mi, mat_dest, {"couleur": nom_t, "orm": "T_GC_ORM_Sol", "relief": nom_n}, essais,
                       alternatif="/Game/Environments/RallyShared/Materials/M_TerrainMaster_light")
            uv = m["uv"]
            P.maillage(nom_sm, famille, mesh_dest, m["pos"], m["nrm"], uv, m["idx"], nom_mi, essais, pk=pkr,
                       extra={"emprise_texture_l93": e["emprise_l93"], "source": f"modele/terrain_sol.glb#{e['nom']}"})
            n["dalles" if genre == "dalle" else "sous_dalles"] += 1
    return n


# --- sol « façon jeu » : matériau de terrain de Bollène, masques par cellule de 350 m, carte de couleur ------
class Placement:
    """Passage entre le glTF du projet et le monde du jeu (mètres, X et Y d'Unreal), par le placement de l'étape 1
    (pc/etape2_unreal/releves/placement_etape1.json, tenu à jour par outils/relever_placement.py)."""

    def __init__(self, ref):
        d = json.loads((KIT / "releves" / "placement_etape1.json").read_text(encoding="utf-8"))
        self.p = d["placement"]
        o = json.loads((ROOT / "export" / "stage_ir" / "grand_caunet" / "stage.json").read_text(encoding="utf-8"))["coordinates"]["origin"]
        self.ox, self.oy = o["lambert93_x_m"], o["lambert93_y_m"]
        self.x0, self.y0 = ref["x0"], ref["y0"]
        t = math.radians(self.p["theta_deg"])
        self.c, self.s = math.cos(t), math.sin(t)

    def monde(self, g):
        g = np.asarray(g, float)
        ix, iz = g[:, 0] + self.x0 - self.ox, g[:, 2] - (self.y0 - self.oy)
        dx, dz = ix - self.p["cx"], iz - self.p["cz"]
        return np.column_stack([self.c * dx + self.s * dz + self.p["tx"], -self.s * dx + self.c * dz + self.p["tz"]])

    def l93(self, X, Y):
        ax, az = X - self.p["tx"], Y - self.p["tz"]
        ix = self.c * ax - self.s * az + self.p["cx"]
        iz = self.s * ax + self.c * az + self.p["cz"]
        return ix + self.ox, self.oy - iz


def _couper(poly, axe, borne, sens):
    """Garde la partie du polygone convexe (lignes : X, Y monde, puis attributs) où sens * (coord - borne) >= 0."""
    out = []
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        da, db = sens * (a[axe] - borne), sens * (b[axe] - borne)
        if da >= 0:
            out.append(a)
        if (da > 0 and db < 0) or (da < 0 and db > 0):
            p, q = (a, b) if (a[0], a[1]) <= (b[0], b[1]) else (b, a)      # même calcul pour les deux triangles voisins
            t = (borne - p[axe]) / (q[axe] - p[axe])
            m = p + t * (q - p)
            m[axe] = borne
            out.append(m)
    return out


def decouper_par_cellule(pos, nrm, tri, xy, pas):
    """Répartit les triangles par cellule de `pas` mètres du monde du jeu ; ceux qui chevauchent une limite sont
    coupés sur cette limite. Rend {(i, j): (pos, nrm, xy, tri)}."""
    ci = np.floor(xy / pas).astype(np.int64)
    tc = ci[tri]
    lo, hi = tc.min(1), tc.max(1)
    simple = (lo == hi).all(1)
    par = {}
    for t in np.flatnonzero(simple):
        par.setdefault((int(lo[t, 0]), int(lo[t, 1])), []).append(t)
    A = np.hstack([xy, pos, nrm])
    coupes = {}
    for t in np.flatnonzero(~simple):
        poly = [A[k].copy() for k in tri[t]]
        for i in range(int(lo[t, 0]), int(hi[t, 0]) + 1):
            pi = _couper(_couper(poly, 0, i * pas, 1.0), 0, (i + 1) * pas, -1.0)
            if len(pi) < 3:
                continue
            for j in range(int(lo[t, 1]), int(hi[t, 1]) + 1):
                pj = _couper(_couper(pi, 1, j * pas, 1.0), 1, (j + 1) * pas, -1.0)
                if len(pj) < 3:
                    continue
                q = np.array(pj)
                aire = 0.5 * abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
                if aire > 1e-6:
                    coupes.setdefault((i, j), []).append(q)
    out = {}
    for cle in sorted(set(par) | set(coupes)):
        P_, N_, X_, T_ = [], [], [], []
        n0 = 0
        if cle in par:
            used, inv = np.unique(tri[par[cle]], return_inverse=True)
            P_.append(pos[used]); N_.append(nrm[used]); X_.append(xy[used]); T_.append(inv.reshape(-1, 3))
            n0 = len(used)
        for q in coupes.get(cle, []):
            k = len(q)
            P_.append(q[:, 2:5]); N_.append(q[:, 5:8]); X_.append(q[:, 0:2])
            T_.append(np.array([[n0, n0 + a, n0 + a + 1] for a in range(1, k - 1)], np.int64))
            n0 += k
        n = np.vstack(N_)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        out[cle] = (np.vstack(P_), n, np.vstack(X_), np.vstack(T_))
    return out, int((~simple).sum())


# Bord d'asphalte irrégulier (--bord-enrobe) : vu en jeu le 13/11/2026, le bord de la chaussée est une ligne nette, alors
# que sur la route réelle la pierraille, la terre et l'herbe mordent inégalement sur l'enrobé. Une mince bande de sol
# suit donc chaque bord : elle recouvre l'enrobé sur BORD["mord_m"] (variable d'un pas à l'autre), 2 cm au-dessus de
# lui, et descend dans l'accotement. Elle fait partie du terrain : même matériau, mêmes masques, même découpage.
BORD = {"pas_m": 0.25, "mord_m": (0.03, 0.42), "dehors_m": 0.6, "au_dessus_m": 0.02, "enfoui_m": 0.12}


def bande_de_bord(ch, ref):
    """(pos glTF, normales, triangles) de la bande de sol qui mord sur chaque bord de l'enrobé."""
    f = REF / "ouvrages_parapets.json"
    murs = {"gauche": [], "droite": []}
    if f.exists():                      # contre un parapet ou un mur au ras du bord, la bande s'arrête au pied du mur
        cfg = json.loads(f.read_text(encoding="utf-8"))
        for e in cfg.get("ouvrages", []) + cfg.get("parapets_hors_tablier", []):
            for cote in murs:
                p = e.get(cote) or {}
                if p.get("type", "aucun") != "aucun" and float(p.get("decalage_m", 0.0)) <= 0.3:
                    a_, b_ = p.get("pk_debut_m", e.get("pk_debut_m")), p.get("pk_fin_m", e.get("pk_fin_m"))
                    if a_ is not None and b_ is not None:
                        murs[cote].append((float(a_) - 1.0, float(b_) + 1.0))
    # pas de bande de sol là où le bord de la chaussée touche une surface revêtue annexe (carrefours, dégagements)
    revetu = None
    f_ann = OUT / "annexes_revetues.geojson"
    if f_ann.exists():
        from pyproj import Transformer
        vers_l93 = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True).transform
        polys = []
        for ft in json.loads(f_ann.read_text(encoding="utf-8"))["features"]:
            g_ = shapely.geometry.shape(ft["geometry"])
            if g_.geom_type == "Polygon" and "revêtue" in str(ft["properties"].get("type", "")):
                polys.append(shapely.transform(g_, lambda c: np.column_stack(vers_l93(c[:, 0], c[:, 1]))).buffer(0.6))
        if polys:
            revetu = shapely.union_all(polys)
            shapely.prepare(revetu)
    pk = ch["pk"]
    S = np.arange(pk[0] + 1.0, pk[-1] - 1.0, BORD["pas_m"])
    A = np.column_stack([np.interp(S, pk, ch["A"][:, k]) for k in range(3)])
    P_, N_, T_ = [], [], []
    k0 = 0
    for cote, cle, graine in (("gauche", "G", 3), ("droite", "D", 8)):
        E = np.column_stack([np.interp(S, pk, ch[cle][:, k]) for k in range(3)])
        n = E[:, :2] - A[:, :2]
        demi = np.maximum(np.linalg.norm(n, axis=1), 0.5)
        n /= demi[:, None]
        # largeur mordue : deux bruits (1,3 m et 6 m), avec des passages où le bord reste net
        w = _bruit(S / 1.3, 0.0, graine) * 0.6 + _bruit(S / 6.0, 0.0, graine + 1) * 0.4
        w = BORD["mord_m"][0] + (BORD["mord_m"][1] - BORD["mord_m"][0]) * np.clip((w - 0.25) / 0.55, 0.0, 1.0) ** 1.4
        mur = np.zeros(len(S), bool)
        for a_, b_ in murs[cote]:
            mur |= (S >= a_) & (S <= b_)
        dehors = np.where(mur, 0.04, BORD["dehors_m"])
        dedans = np.column_stack([E[:, :2] - n * w[:, None], E[:, 2] + (A[:, 2] - E[:, 2]) * (w / demi) + BORD["au_dessus_m"]])
        bord = np.column_stack([E[:, :2], E[:, 2] + BORD["au_dessus_m"]])
        ext = np.column_stack([E[:, :2] + n * dehors[:, None], E[:, 2] + np.where(mur, BORD["au_dessus_m"], -BORD["enfoui_m"])])
        L = np.stack([dedans, bord, ext], 1).reshape(-1, 3)
        g = m08.to_gltf(L, ref).astype(np.float64)
        i = np.arange(len(S) - 1)
        if revetu is not None:
            sur = shapely.contains_xy(revetu, E[:, 0] + 0.4 * n[:, 0], E[:, 1] + 0.4 * n[:, 1])
            i = i[~(sur[:-1] | sur[1:])]
        for c in (0, 1):
            a0, a1, b0, b1 = 3 * i + c, 3 * i + c + 1, 3 * (i + 1) + c, 3 * (i + 1) + c + 1
            t = np.concatenate([np.column_stack([a0, b0, a1]), np.column_stack([a1, b0, b1])]) + k0
            T_.append(t)
        P_.append(g)
        N_.append(np.tile([0.0, 1.0, 0.0], (len(g), 1)))
        k0 += len(g)
    pos, nrm, tri = np.vstack(P_), np.vstack(N_), np.vstack(T_)
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    bas = fn[:, 1] < 0
    tri[bas] = tri[bas][:, [0, 2, 1]]
    return pos.astype(np.float32), nrm.astype(np.float32), tri


# --- Bord de l'enrobé en relief, méthode de Munster (11/12/2026, docs/14 § 23) ----------------------------------------
# Essai du 11/12/2026, le directeur : la chaussée est au ras des accotements, « une photo collée sur le sol ». Il veut un
# bord d'asphalte net avec une petite marche, l'épaisseur de l'enrobé visible sur la tranche, un bord qui s'effrite par
# endroits et une transition crédible vers l'herbe ou la terre, « comme Munster ». Relevé le 11/12/2026 dans les
# maillages de route du jeu (acr-ref, SM_AlsaceS2MunsterTrack0402_Road_0 et 0604_Road_0, SM_BolleneTrack0115_Road_0) :
# au-delà de la section « Asphalt », une bande de 0,32 à 0,40 m (« Asphalt_side_override » / « AsphaltRoadsideInner »,
# matière ...Asphalt1SideFirstChildInner : l'asphalte du maître, dont le masque T_AlsaceAsphalt1FlatGravel1_TRIM ronge
# le bord en dents irrégulières et le fond dans un gravier) prolonge le dévers, puis descend de 2,5 à 4 cm sur 3 à 5 cm
# (la tranche) ; une bande extérieure de 1,5 m (...SideFirstChildOuter, fondue dans les couches du terrain par les
# masques de la cellule) rejoint le terrain et finit en jupe 25 cm plus bas. UV0 de ces bandes : U = distance au bord de
# l'asphalte / 2,0 m (0 au bord, 0,17 en haut de la tranche, 0,20 à son pied), V = PK / 3,9 m ; couleur de sommet nulle
# à Bollène. Repris ici, sans toucher à la route physique ni au terrain physique (08, 09, 11, export/stage_ir) :
#  - liseré d'enrobé (lisere_d_enrobe) : maillage à nous, matière MI_GC_BordEnrobe (parent du jeu ci-dessous, teinte et
#    contraste de MI_GC_Enrobe : même asphalte plaqué d'après le monde, sans raccord de couleur), collé au bord exact de
#    l'enrobé visible (mêmes sommets), au niveau de la chaussée sur "plateau_m", puis la tranche, qui descend en jupe sous
#    le terrain abaissé ; UV0 et couleur de sommet comme à Bollène ("uv" : U décalé de u0 pour que les dents du masque
#    tombent à 5-15 cm du bord physique, et non à 28 cm comme à Munster, dont l'asphalte dessiné déborde de sa chaussée) ;
#  - terrain visible abaissé (BordRelief.abaissement, appliqué par terrain_jeu et par Sol, donc aussi aux objets posés
#    sur le sol) : de la marche au bord, en ne creusant que ce qui dépasse le prolongement du dévers, puis ramené à 0 entre
#    fondu_m[0] et fondu_m[1] ; jamais plus de abaissement_max_m (la voiture sur l'accotement flotte d'autant au-dessus
#    du sol visible) ;
#  - la bande extérieure de Munster n'est pas refaite : notre terrain porte déjà, dans ses masques, le liseré de
#    pierraille puis l'herbe (SOL_LISERE_M) ; une bande à part, posée sur lui, y ferait des scintillements ;
#  - marche, largeur et brèches suivent le relevé Street View des bords (data/reference/releve_bords_sv.json, « bord » :
#    net, effrite, gravier, herbe_qui_mord), à défaut l'herbe verte de 15b ; touffes penchées sur la tranche là où
#    l'herbe mord (herbes_penchees) ;
#  - pas de liseré ni de marche au pied d'un mur ou d'un parapet au ras du bord (ouvrages_parapets.json, décalage de
#    mur_au_ras_m au plus), ni sur les surfaces revêtues annexes, la zone de départ et le parc ; abaissement arrêté avant
#    le pied des murs plus éloignés ; glissières descendues avec le sol.
# Retour arrière : --bord-relief 0 (ni liseré, ni abaissement, ni touffes penchées).
# Pourquoi pas l'ancienne bande (--bord-enrobe, BORD ci-dessus) : elle mordait SUR l'enrobé, de 3 à 42 cm, avec une
# largeur qui changeait tous les 25 cm : un bord en zigzag (essai du 13/11/2026). Ici le bord physique reste une ligne
# exacte ; seules varient, lentement (ondes de 9 à 55 m), la largeur du plateau et la hauteur de la marche ; les dents du
# bord viennent du masque du jeu, comme à Munster.
BORD_RELIEF = {"actif": False, "materiau": "MI_GC_BordEnrobe",
               "parent": "/Game/Environments/MonteCarloS1Bollene/AsphaltMaterial/MI_BolleneAsphalt1SideFirstChildInner",
               "pas_m": 0.25,
               "uv": {"u0": 0.09, "travers_m": 2.0, "long_m": 3.9, "tranche": 0.03},
               "plateau_m": (0.07, 0.16), "plateau_ondes_m": (9.0, 31.0),
               "marche_m": (0.045, 0.070), "marche_ondes_m": (18.0, 55.0),
               "retrait_m": 0.025, "jupe_m": 0.06, "coupe_m": 0.24, "affaisse_m": 0.003, "devers": (-0.06, 0.02),
               "fondu_m": (0.45, 2.0), "abaissement_max_m": 0.08,
               "zones_fondu_m": 1.5, "mur_au_ras_m": 0.6, "mur_rampe_m": 1.5, "mur_garde_m": 0.15,
               # relevé Street View des bords : (marche, plateau, brèche tous les ... m, part d'herbe penchée)
               "classes": {"net": (1.0, 1.0, 150.0, 0.0), "effrite": (0.9, 0.8, 30.0, 0.1),
                           "gravier": (0.85, 0.7, 60.0, 0.0), "herbe_qui_mord": (0.7, 0.6, 80.0, 1.0)},
               "breche_m": (1.5, 4.0), "breche_marche": 0.45, "breche_plateau": 0.35}
# Touffes penchées sur la tranche, là où l'herbe mord sur l'enrobé (relevé Street View) : petites herbes vertes du jeu
# posées juste au pied de la tranche, couchées vers la chaussée (lacet vers l'extérieur, tangage), qui débordent de
# quelques centimètres sur l'asphalte. (poids, échelles, largeur native en m)
# GreenGrassLong02 seule : de 0,42 à 0,74 m de large, elle déborde de 5 à 15 cm sur l'asphalte (GreenGrass03, 1,49 m
# de large, aurait mangé 25 cm de chaussée).
HERBES_PENCHEES = {"maillages": {"GreenGrassLong02/SM_GreengrassLong02": (1.0, (0.45, 0.8), 0.93)},
                   "par_m": 1.2, "ecart_m": (0.06, 0.20), "tangage_deg": (14.0, 30.0), "lacet_jeu_deg": 25.0,
                   "disparition_cm": [6000, 9000]}
_BORD_RELIEF = {}


def bord_relief(ch=None, ref=None):
    """Le BordRelief de la spéciale (construit au premier appel avec ch et ref), ou None si --bord-relief 0."""
    if not BORD_RELIEF["actif"]:
        return None
    if "objet" not in _BORD_RELIEF:
        if ch is None:
            ch, ref = m08.chaussee(), json.loads((MOD / "repere.json").read_text(encoding="utf-8"))
        _BORD_RELIEF["objet"] = BordRelief(ch, ref)
    return _BORD_RELIEF["objet"]


def _monte(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


class BordRelief:
    """Échantillons des deux bords de l'enrobé tous les "pas_m" de PK : point du bord (exactement sur le bord de
    l'enrobé visible, segments de chaussee_precise.csv), normale vers l'extérieur, dévers prolongé, marche, plateau,
    fin de l'abaissement ; et l'abaissement du terrain visible en tout point."""

    def __init__(self, ch, ref):
        B = BORD_RELIEF
        self.ref = ref
        pk = ch["pk"]
        k = max(int(round(1.0 / B["pas_m"])), 1)
        f = np.arange(k) / k
        i = np.repeat(np.arange(len(pk) - 1), k)
        t = np.tile(f, len(pk) - 1)
        i, t = np.append(i, len(pk) - 2), np.append(t, 1.0)
        self.s = pk[i] + (pk[i + 1] - pk[i]) * t
        A = ch["A"][i] + (ch["A"][i + 1] - ch["A"][i]) * t[:, None]
        zones = self._zones()
        self.cotes = {}
        for cote, cle, graine in (("gauche", "G", 31), ("droite", "D", 47)):
            E = ch[cle][i] + (ch[cle][i + 1] - ch[cle][i]) * t[:, None]
            n = E[:, :2] - A[:, :2]
            demi = np.maximum(np.linalg.norm(n, axis=1), 0.3)
            n /= demi[:, None]
            p = np.clip((E[:, 2] - A[:, 2]) / demi, *B["devers"])
            cl = self._classes(cote, E, n)
            mf, pf, espace, herbe = (sum(cl[c] * B["classes"][c][j] for c in cl) for j in range(4))
            s = self.s
            o1, o2 = B["marche_ondes_m"]
            u = _monte(0.6 * _bruit(s / o1, 0.0, graine) + 0.4 * _bruit(s / o2, 0.0, graine + 1))
            h = (B["marche_m"][0] + (B["marche_m"][1] - B["marche_m"][0]) * u) * mf
            o1, o2 = B["plateau_ondes_m"]
            u = _monte(0.6 * _bruit(s / o1, 0.0, graine + 2) + 0.4 * _bruit(s / o2, 0.0, graine + 3))
            dt = (B["plateau_m"][0] + (B["plateau_m"][1] - B["plateau_m"][0]) * u) * pf
            b = self._breches(s, espace, graine + 4)
            h *= 1.0 - (1.0 - B["breche_marche"]) * b
            dt *= 1.0 - (1.0 - B["breche_plateau"]) * b
            fm, dfin = self._murs(cote, s)
            fz = 1.0 - _monte(1.0 - np.clip(shapely.distance(zones, shapely.points(E[:, :2] + 0.3 * n)) / B["zones_fondu_m"],
                                            0.0, 1.0)) if zones is not None else np.ones(len(s))
            fe = fm * fz
            self.cotes[cote] = {"E": E, "n": n, "p": p, "h": h * fe, "dt": dt * fe, "f": fe, "dfin": dfin,
                                "herbe": herbe * fe, "breche": b}
        self.zones = zones
        self.sommets_du_bord = cKDTree(np.vstack([ch["G"][:, :2], ch["D"][:, :2]]))
        tout = np.vstack([self.cotes[c]["E"][:, :2] for c in ("gauche", "droite")])
        self.arbre = cKDTree(tout)
        self.cat = {k_: np.concatenate([self.cotes[c][k_] for c in ("gauche", "droite")]) for k_ in ("p", "h", "dfin")}
        self.cat["E"] = np.vstack([self.cotes[c]["E"] for c in ("gauche", "droite")])
        self.cat["n"] = np.vstack([self.cotes[c]["n"] for c in ("gauche", "droite")])
        self.bilan = {c: {"marche_cm_mediane": round(100 * float(np.median(v["h"][v["f"] > 0.99])), 1),
                          "plateau_cm_median": round(100 * float(np.median(v["dt"][v["f"] > 0.99])), 1),
                          "sans_marche_m": round(float((v["f"] < 0.01).sum()) * B["pas_m"], 1),
                          "breches_m": round(float((v["breche"] > 0.5).sum()) * B["pas_m"], 1)} for c, v in self.cotes.items()}

    @staticmethod
    def _zones():
        """Surfaces sans marche : routes et surfaces revêtues annexes, constructions de la zone de départ, parc."""
        z = annexes_l93() + regles_arbres.constructions_zone_depart(ROOT) + regles_arbres.parc_assistance(ROOT)
        if not z:
            return None
        u = shapely.union_all(z)
        shapely.prepare(u)
        return u

    def _classes(self, cote, E, n):
        """Parts des genres de bord (BORD_RELIEF["classes"]) le long du bord : relevé Street View tous les 50 m, interpolé
        d'un point au suivant ; hors relevé, herbe verte de 15b à 0,6 m du bord (herbe_qui_mord) ou bord effrité."""
        noms = list(BORD_RELIEF["classes"])
        out = {c: np.zeros(len(self.s)) for c in noms}
        f = REF / "releve_bords_sv.json"
        pts = []
        if f.exists():
            try:
                pts = [(float(q["pk_m"]), q[cote]["bord"]) for q in json.loads(f.read_text(encoding="utf-8"))["points"]
                       if q.get(cote, {}).get("bord") in noms]
            except (ValueError, KeyError, TypeError):
                pts = []
        couvert = np.zeros(len(self.s), bool)
        if len(pts) >= 2:
            pts.sort()
            x = np.array([a for a, _ in pts])
            for c in noms:
                out[c] = np.interp(self.s, x, np.array([1.0 if b == c else 0.0 for _, b in pts]))
            couvert = (self.s >= x[0] - 25.0) & (self.s <= x[-1] + 25.0)
        if not couvert.all():
            src = MOD / "sols_jeu"
            g = np.zeros(len(self.s))
            if (src / "sols_jeu.json").exists():
                from scipy import ndimage as ndi
                meta = json.loads((src / "sols_jeu.json").read_text(encoding="utf-8"))
                e, pas = meta["emprise_l93"], meta["pas_m"]
                q = E[:, :2] + 0.6 * n
                hh = ndi.map_coordinates(np.load(src / "proportions_l93.npz")["herbe_haute"],
                                         [(e[3] - q[:, 1]) / pas - 0.5, (q[:, 0] - e[0]) / pas - 0.5], order=1,
                                         mode="nearest").astype(np.float32) / 255.0
                from scipy.ndimage import uniform_filter1d
                g = uniform_filter1d(np.clip((hh - 0.2) / 0.4, 0.0, 1.0), size=21)
            for c in noms:
                out[c][~couvert] = 0.0
            out["herbe_qui_mord"][~couvert] = g[~couvert]
            out["effrite"][~couvert] = 1.0 - g[~couvert]
        return out

    def _breches(self, s, espace, graine):
        """Brèches du bord (0 à 1) : un endroit tous les "espace" m en moyenne, long de breche_m, en cloche."""
        rng = np.random.default_rng(SEED + graine)
        pas = BORD_RELIEF["pas_m"]
        c = np.flatnonzero(rng.random(len(s)) < pas / np.maximum(espace, 1.0))
        b = np.zeros(len(s))
        for j in c:
            L = rng.uniform(*BORD_RELIEF["breche_m"])
            x = np.clip(1.0 - np.abs(s - s[j]) / (L / 2.0), 0.0, 1.0)
            b = np.maximum(b, np.sin(0.5 * np.pi * x) ** 2)
        return b

    def _murs(self, cote, s):
        """(part de marche gardée, fin de l'abaissement en m du bord) le long du bord, d'après les murs et parapets
        (ouvrages_parapets.json) : pas de marche au pied d'un mur au ras du bord, abaissement arrêté avant un mur plus loin."""
        B = BORD_RELIEF
        fm, dfin = np.ones(len(s)), np.full(len(s), B["fondu_m"][1])
        f = REF / "ouvrages_parapets.json"
        if not f.exists():
            return fm, dfin
        cfg = json.loads(f.read_text(encoding="utf-8"))
        for e in cfg.get("ouvrages", []) + cfg.get("parapets_hors_tablier", []):
            q = e.get(cote) or {}
            a, b = q.get("pk_debut_m", e.get("pk_debut_m")), q.get("pk_fin_m", e.get("pk_fin_m"))
            if q.get("type", "aucun") == "aucun" or a is None or b is None:
                continue
            dec = float(q.get("decalage_m", 0.0))
            if dec <= B["mur_au_ras_m"]:
                ecart = np.maximum(np.maximum(float(a) - s, s - float(b)), 0.0)
                fm = np.minimum(fm, _monte(ecart / B["mur_rampe_m"]))
            elif dec < B["fondu_m"][1] + B["mur_garde_m"]:
                dans = (s >= float(a) - 1.0) & (s <= float(b) + 1.0)
                dfin[dans] = np.minimum(dfin[dans], dec - B["mur_garde_m"])
        return fm, dfin

    def abaissement(self, x, y, z):
        """Abaissement (m, >= 0) du terrain visible aux points Lambert-93 (x, y), d'altitude z avant abaissement : la
        surface visée est le prolongement du dévers moins la marche, ramenée au sol d'origine entre fondu_m[0] et la fin ;
        seul ce qui dépasse est creusé, jamais plus de abaissement_max_m ni de marche + 1,5 cm."""
        B = BORD_RELIEF
        x, y, z = (np.asarray(a, float).ravel() for a in (x, y, z))
        L = np.zeros(len(x))
        _, k = self.arbre.query(np.column_stack([x, y]), distance_upper_bound=B["fondu_m"][1] + 0.5)
        ok = np.flatnonzero(k < len(self.cat["E"]))
        if not len(ok):
            return L
        k = k[ok]
        E, n = self.cat["E"][k], self.cat["n"][k]
        d = (x[ok] - E[:, 0]) * n[:, 0] + (y[ok] - E[:, 1]) * n[:, 1]
        h, d1 = self.cat["h"][k], np.maximum(self.cat["dfin"][k], 0.05)
        d0 = np.minimum(B["fondu_m"][0], 0.5 * d1)
        w = np.where(d <= d0, 1.0, 1.0 - _monte((d - d0) / np.maximum(d1 - d0, 1e-3)))
        w = np.where((d < -0.03) | (d >= d1), 0.0, w)
        plan = E[:, 2] + self.cat["p"][k] * np.maximum(d, 0.0)
        plafond = np.minimum(h + 0.015, B["abaissement_max_m"]) * w
        l_ = np.clip(z[ok] - plan + h * w, 0.0, plafond)
        if self.zones is not None and (l_ > 0).any():
            j = np.flatnonzero(l_ > 0)
            dz = shapely.distance(self.zones, shapely.points(x[ok][j], y[ok][j]))
            l_[j] *= 1.0 - _monte(1.0 - np.clip(dz / B["zones_fondu_m"], 0.0, 1.0))
        L[ok] = l_
        return L

    def affiner(self, pos, tri, nrm=None):
        """Terrain glTF (pos, tri[, nrm]) : chaque arête qui joint un sommet du bord de l'enrobé (ceux de 08, exactement
        sur les bords de chaussee_precise.csv) à un sommet du terrain est coupée à coupe_m du bord, au même point pour les
        deux triangles qui la partagent, sans changer la surface. Le terrain de 08 n'a pas de sommet entre le bord et
        0,5 à 1,5 m : sans ce rang, le pied de la marche ne s'abaisserait que par interpolation, et la marche fondrait sur
        les talus qui montent. Rend (pos, tri, nrm) ; la collision (08, 09) n'en sait rien."""
        c_m = BORD_RELIEF["coupe_m"]
        xy = np.column_stack([pos[:, 0] + self.ref["x0"], self.ref["y0"] - pos[:, 2]])
        est = self.sommets_du_bord.query(xy, distance_upper_bound=1e-3)[0] < 1e-3
        eb = est[tri]
        cand = np.flatnonzero(eb.any(1) & ~eb.all(1))
        if not len(cand):
            return pos, tri, nrm
        P_, N_, coupe = [pos], [nrm] if nrm is not None else None, {}
        nv = len(pos)
        nouveaux, garde = [], np.ones(len(tri), bool)
        for t in cand:
            v = [int(x) for x in tri[t]]
            m = []
            for a, b in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])):
                if est[a] == est[b]:
                    m.append(None)
                    continue
                cle = (min(a, b), max(a, b))
                if cle not in coupe:
                    e_, n_ = (a, b) if est[a] else (b, a)
                    L = float(np.hypot(*(xy[n_] - xy[e_])))
                    if L < c_m + 0.15:
                        coupe[cle] = None
                    else:
                        f = c_m / L
                        P_.append((pos[e_] + f * (pos[n_] - pos[e_]))[None])
                        if N_ is not None:
                            q = nrm[e_] + f * (nrm[n_] - nrm[e_])
                            N_.append((q / max(np.linalg.norm(q), 1e-9))[None])
                        coupe[cle] = nv
                        nv += 1
                m.append(coupe[cle])
            ici = [k for k in range(3) if m[k] is not None]
            if not ici:
                continue
            garde[t] = False
            if len(ici) == 1:                       # une arête coupée (k -> k+1) : le point vers le sommet opposé
                k = ici[0]
                a, b, o, p = v[k], v[(k + 1) % 3], v[(k + 2) % 3], m[k]
                nouveaux += [(a, p, o), (p, b, o)]
            else:                                   # deux arêtes coupées : le coin de leur sommet commun, puis le reste
                k = ({0, 1, 2} - set(ici)).pop()     # arête non coupée (k -> k+1) ; sommet commun : k+2
                a, b, c = v[k], v[(k + 1) % 3], v[(k + 2) % 3]
                pb, pa = m[(k + 1) % 3], m[(k + 2) % 3]          # sur b-c et sur c-a
                nouveaux += [(pb, c, pa), (a, b, pb), (a, pb, pa)]
        pos = np.vstack(P_)
        nrm = np.vstack(N_) if N_ is not None else None
        tri = np.vstack([tri[garde], np.array(nouveaux, tri.dtype).reshape(-1, 3)])
        return pos, tri, nrm

    def abaissement_gltf(self, g):
        """Même chose pour des points glTF du projet (n, 3)."""
        g = np.asarray(g, float)
        return self.abaissement(g[:, 0] + self.ref["x0"], self.ref["y0"] - g[:, 2], g[:, 1] + self.ref["z0"])


# 12/12/2026 : « es-tu sûr qu'au PK 2 135 la roche ne va pas jusqu'au sol ? ». Les images de la reconnaissance (PK 2 154)
# et de la course (PK 2 129) montrent la roche qui sort du sol à l'aplomb, à 0,2-0,6 m de l'enrobé, derrière un liseré
# plat de gravier et de terre. Notre terrain, lui, monte en talus dès le bord de l'enrobé (08 n'a pas de sommet entre le
# bord et 0,5 à 1,5 m) : un coin de talus cachait le pied de la roche. Le terrain VISIBLE est donc dégagé devant et sous
# les parois habillées de roche du jeu : à plat (dévers prolongé) du bord jusqu'à `recul_m` derrière le pied relevé,
# puis sous un plafond qui monte presque à la pente de la roche. Le terrain physique (08, 09) n'en sait rien.
PIED_ROCHE = {"actif": True, "pas_m": 0.25, "recul_m": 0.35, "rang_m": 0.45, "pente_en_moins_deg": 10.0, "fondu_bout_m": 4.0,
              "portee_m": 10.0, "devers": (-0.06, 0.02), "o_min_m": 0.38,
              "profondeur_max_m": 2.0,
              # 12/12/2026 nuit (captures en jeu de 1 h 50) : le plafond à la pente de la roche creusait derrière elle des
              # pans de terrain presque verticaux, texture étirée, visibles au-dessus des crêtes et entre les pièces ; et les
              # crêtes plus hautes que le talus laissaient voir la pièce comme une feuille décollée. Désormais : sous la
              # roche, le terrain suit la droite du pied à la crête (caché derrière la face) ; derrière la crête, un replat
              # juste sous elle (remblai visuel) qui redescend vers le talus, ou, si le talus est plus haut, une pente de
              # `pente_dessus_deg` au plus qui part de la crête (talus de garrigue au-dessus de la roche).
              "sous_crete_m": 0.12, "replat_m": 0.6, "pente_replat": 0.6, "pente_dessus_deg": 52.0, "creux_max_m": 2.5,
              # essai en jeu de la v30 (12/12/2026, PK 400) : là où la roche est creuse à mi-hauteur, le terrain sous la
              # droite pied-crête ressortait devant la face (pan raide, texture étirée). Le terrain sous la roche et le
              # replat derrière elle ne montent plus qu'à `part_hauteur` de la crête (un creux plus profond derrière la
              # crête se voyait par-dessus les roches basses, essai hors jeu) ; replat `derriere_crete_m` derrière la crête.
              "part_hauteur": 0.55, "part_replat": 0.85, "derriere_crete_m": 0.25, "monte_m": 0.6,
              # essai en jeu de la v31 (PK 300) : le replat passait encore au-dessus du bord avant de pièces basses (terre
              # et traînées étirées sur le dessus de la roche). Le terrain reste sous la silhouette de la roche vue de la
              # route : à chaque décalage, sous le point de roche le plus haut posé devant lui (± 0,75 m), moins
              # `sous_silhouette_m`, jusqu'à `silhouette_derriere_m` derrière la crête.
              "silhouette_pas_m": 0.25, "silhouette_max_m": 8.0, "sous_silhouette_m": 0.12, "silhouette_derriere_m": 1.0}
_PIED_ROCHE = {}


def pied_de_roche(ch=None, ref=None):
    """Le PiedDeRoche de la spéciale (construit au premier appel), ou None s'il n'y a pas de paroi en roche du jeu."""
    if not (PIED_ROCHE["actif"] and ROCHE_DU_JEU["actif"]):
        return None
    if "objet" not in _PIED_ROCHE:
        if ch is None:
            ch, ref = m08.chaussee(), json.loads((MOD / "repere.json").read_text(encoding="utf-8"))
        o = PiedDeRoche(ch, ref)
        _PIED_ROCHE["objet"] = o if o.n_parois else None
    return _PIED_ROCHE["objet"]


class _PaquetMuet:
    """Faux paquet : ne garde rien (passe de calage de caler_pied_des_roches)."""

    def __init__(self):
        self.vus = set()

    def texture(self, nom, *a, **k):
        self.vus.add(nom)

    def materiau(self, nom, *a, **k):
        self.vus.add(nom)

    def maillage(self, *a, **k):
        pass


_RJ = {"poses": {}, "fronts": {}}


def caler_pied_des_roches(ref):
    """Deux passes (12/12/2026) : les pièces de roche du jeu sont réglées sur le terrain dégagé le long du pied RELEVÉ ;
    puis le dégagement est calé sur la roche posée (PiedDeRoche.caler), pour qu'aucun coin de talus ne reste devant
    une pièce en retrait. La passe réelle de parois_rocheuses reprend les mêmes poses et les relit sur le terrain final."""
    pr = pied_de_roche()
    if pr is None or pr.cale:
        return
    print("roche du jeu : passe de calage (poses des pièces sur le pied relevé)…", flush=True)
    _RJ["poses"].clear()
    _RJ["fronts"].clear()
    parois_rocheuses(_PaquetMuet(), ref, Sol())
    EMPRISES_ROCHE.clear()
    pr.caler(_RJ["fronts"])
    pr.sauver(OUT / "pied_de_roche.npz")
    print("roche du jeu : terrain visible calé sur la roche posée (data/processed/pied_de_roche.npz, repris par 09 pour "
          "la physique)", flush=True)


class PiedDeRoche:
    """Dégage le terrain visible au pied des parois habillées de roche du jeu (PIED_ROCHE)."""

    def __init__(self, ch, ref):
        Q = PIED_ROCHE
        self.ref = ref
        f = REF / "parois_rocheuses.json"
        parois = [e for e in json.loads(f.read_text(encoding="utf-8"))["parois"] if e.get("roche_du_jeu")] if f.exists() else []
        seul = ROCHE_DU_JEU.get("seulement")
        if seul:
            parois = [e for e in parois if int(e["pk_debut_m"]) in seul]
        self.n_parois = len(parois)
        pk = ch["pk"]
        E, N, T, P, D1, K, F, PKs, HC0 = [], [], [], [], [], [], [], [], []
        self.tranches, self.cale, n_ = {}, False, 0
        for e in parois:
            a, b = float(e["pk_debut_m"]), float(e["pk_fin_m"])
            s = np.arange(a, b + 1e-6, Q["pas_m"])
            cle = "G" if e["cote"] == "gauche" else "D"
            pe = np.column_stack([np.interp(s, pk, ch[cle][:, j]) for j in range(3)])
            pa = np.column_stack([np.interp(s, pk, ch["A"][:, j]) for j in range(3)])
            n = pe[:, :2] - pa[:, :2]
            demi = np.maximum(np.linalg.norm(n, axis=1), 0.3)
            n /= demi[:, None]
            incl = e.get("inclinaison_deg")
            incl = min(float(np.mean(incl)), 84.0) if incl else 75.0
            E.append(pe)
            N.append(n)
            T.append(np.column_stack([-n[:, 1], n[:, 0]]))
            P.append(np.clip((pe[:, 2] - pa[:, 2]) / demi, *Q["devers"]))
            D1.append(np.full(len(s), max(float(e.get("decalage_m", 0.5)), Q["o_min_m"]) + Q["recul_m"]))
            K.append(np.full(len(s), math.tan(math.radians(max(incl - Q["pente_en_moins_deg"], 35.0)))))
            F.append(_monte(np.minimum(s - a, b - s) / Q["fondu_bout_m"]))
            PKs.append(s)
            hh = e.get("hauteur_corrigee_m") or e.get("hauteur_m") or [1.5, 1.5]
            HC0.append(np.full(len(s), float(np.mean(hh))))
            self.tranches[(round(a, 1), e["cote"])] = slice(n_, n_ + len(s))
            n_ += len(s)
        if parois:
            self.E, self.N, self.T = np.vstack(E), np.vstack(N), np.vstack(T)
            self.P, self.D1, self.K, self.F, self.PK = (np.concatenate(x) for x in (P, D1, K, F, PKs))
            self.D0, self.F0 = self.D1.copy(), self.F.copy()                 # tracé théorique (pied relevé), avant calage
            # avant calage : crête supposée à la hauteur relevée, au-dessus du pied à l'inclinaison relevée
            self.HC = np.concatenate(HC0)
            self.C = self.D1 + self.HC / np.maximum(self.K, 0.5)
            self.G = np.full((len(self.D1), int(round(Q["silhouette_max_m"] / Q["silhouette_pas_m"])) + 1), np.inf, np.float32)
            self.arbre = cKDTree(self.E[:, :2])

    def caler(self, fronts):
        """Cale le dégagement sur la roche réellement posée. fronts : {(pk de début, côté): (PK des tranches, distance au
        bord de l'enrobé du premier point de roche au-dessus du sol, nan sans roche)}. Le sol est plat jusqu'à recul_m
        derrière ce front (jamais plus de profondeur_max_m au-delà du pied relevé) ; sans roche (trou entre deux pièces),
        le talus reste comme il est."""
        Q = PIED_ROCHE
        n = max(3, int(round(1.5 / Q["pas_m"])) | 1)
        lisse = lambda a: np.convolve(np.pad(a, n, mode="edge"), np.ones(n) / n, mode="same")[n:-n]      # noqa: E731
        for cle, sl in self.tranches.items():
            s_ = self.PK[sl]
            # la paroi posée peut être rognée ou recalée par rapport au fichier : on prend les fronts du même côté
            # dont les PK recoupent cette tranche
            lot = [v for c, v in fronts.items() if c[1] == cle[1] and len(v[0]) and v[0][0] <= s_[-1] and v[0][-1] >= s_[0]]
            if not lot:
                self.F[sl] = 0.0
                continue
            pk, fr, co, ch_ = (np.concatenate([np.asarray(v[j], float) for v in lot]) for j in range(4))
            sil = np.vstack([np.asarray(v[4], float) for v in lot])
            o_ = np.argsort(pk, kind="stable")
            pk, fr, co, ch_, sil = pk[o_], fr[o_], co[o_], ch_[o_], sil[o_]
            ok = np.isfinite(fr)
            if not ok.any():
                self.F[sl] = 0.0
                continue
            # un trou de moins de 5 m entre deux pièces est dégagé comme elles (sinon : une dent de talus entre deux roches)
            po = pk[ok]
            ja = np.searchsorted(po, pk)
            pont = (ja > 0) & (ja < len(po))
            pont[pont] = (po[np.minimum(ja[pont], len(po) - 1)] - po[ja[pont] - 1]) < 5.0
            ok = ok | pont
            f2 = np.interp(s_, po, fr[np.isfinite(fr)])
            f2 = np.array([f2[max(0, j - n // 2):j + n // 2 + 1].max() for j in range(len(f2))])      # le plus reculé à ±0,75 m
            self.D1[sl] = np.clip(lisse(f2), 0.15, self.D0[sl] - Q["recul_m"] + Q["profondeur_max_m"]) + Q["recul_m"]
            pres = np.interp(s_, pk, ok.astype(float), left=0.0, right=0.0)
            self.F[sl] = self.F0[sl] * _monte(np.clip(2.0 * lisse(pres) - 0.5, 0.0, 1.0))
            # crête : la plus reculée et la plus basse à ±0,75 m (le replat reste sous la roche partout)
            okc = np.isfinite(co) & np.isfinite(ch_)
            if okc.any():
                c2 = np.interp(s_, pk[okc], co[okc])
                h2 = np.interp(s_, pk[okc], ch_[okc])
                c2 = np.array([c2[max(0, j - n // 2):j + n // 2 + 1].max() for j in range(len(c2))])
                h2 = np.array([h2[max(0, j - n // 2):j + n // 2 + 1].min() for j in range(len(h2))])
                self.C[sl] = np.maximum(lisse(c2), self.D1[sl] + 0.2)
                self.HC[sl] = np.maximum(lisse(h2), 0.0)
            # silhouette : tranches de roche à ± 0,75 m du point, la plus basse à chaque décalage
            js = np.searchsorted(pk, s_)
            G_ = np.full((len(s_), sil.shape[1]), np.inf)
            for a_ in range(len(s_)):
                pres_ = (pk >= s_[a_] - 0.75) & (pk <= s_[a_] + 0.75)
                if pres_.any():
                    G_[a_] = np.min(sil[pres_], axis=0)
                else:
                    j_ = int(np.clip(js[a_], 0, len(pk) - 1))
                    if abs(pk[j_] - s_[a_]) < 1.5:
                        G_[a_] = sil[j_]
            self.G[sl] = np.where(np.isfinite(G_), G_, np.inf)
        self.cale = True

    CHAMPS = ("E", "N", "T", "P", "D1", "K", "F", "PK", "C", "HC", "G")

    def sauver(self, f):
        """État calé (pour 09_export_stage_ir.py : même terrain dans la physique)."""
        np.savez_compressed(f, **{k: getattr(self, k) for k in self.CHAMPS})

    @classmethod
    def charger(cls, f, ref):
        o = cls.__new__(cls)
        o.ref, o.cale = ref, True
        d = np.load(f)
        for k in cls.CHAMPS:
            setattr(o, k, d[k])
        o.n_parois = 1
        o.arbre = cKDTree(o.E[:, :2])
        return o

    def _zone(self, pos):
        """Pour des sommets glTF : (dans la zone d'une paroi, échantillon du bord, décalage au bord)."""
        xy = np.column_stack([pos[:, 0] + self.ref["x0"], self.ref["y0"] - pos[:, 2]])
        dist, k = self.arbre.query(xy, distance_upper_bound=PIED_ROCHE["portee_m"])
        ok = k < len(self.E)
        k = np.where(ok, k, 0)
        v = xy - self.E[k, :2]
        d = np.einsum("ij,ij->i", v, self.N[k])
        t = np.einsum("ij,ij->i", v, self.T[k])
        ok &= (d > -0.03) & (np.abs(t) < 0.75 * PIED_ROCHE["pas_m"] + 0.02 * np.abs(d))      # sommets du bord compris
        return ok, k, d

    @staticmethod
    def _couper(pos, tri, nrm, u, niveau):
        """Coupe les arêtes qui traversent u = niveau (u : nombre par sommet, nan hors zone) ; même point de coupe pour
        les deux triangles d'une arête, surface inchangée. Rend (pos, tri, nrm, u)."""
        w = u - niveau
        franc = np.isfinite(w) & (np.abs(w) > 0.03)
        a, b = tri, tri[:, [1, 2, 0]]
        coupee = franc[a] & franc[b] & (w[a] * w[b] < 0)
        cand = np.flatnonzero(coupee.any(1))
        if not len(cand):
            return pos, tri, nrm, u
        P_, N_, coupe = [pos], [nrm] if nrm is not None else None, {}
        nv = len(pos)
        nouveaux, garde = [], np.ones(len(tri), bool)
        for t in cand:
            v = [int(x) for x in tri[t]]
            m = []
            for j in range(3):
                if not coupee[t, j]:
                    m.append(None)
                    continue
                x, y = v[j], v[(j + 1) % 3]
                cle = (min(x, y), max(x, y))
                if cle not in coupe:
                    r = w[x] / (w[x] - w[y])
                    P_.append((pos[x] + r * (pos[y] - pos[x]))[None])
                    if N_ is not None:
                        q = nrm[x] + r * (nrm[y] - nrm[x])
                        N_.append((q / max(np.linalg.norm(q), 1e-9))[None])
                    coupe[cle] = nv
                    nv += 1
                m.append(coupe[cle])
            ici = [j for j in range(3) if m[j] is not None]
            garde[t] = False
            if len(ici) == 1:
                j = ici[0]
                x, y, o, q = v[j], v[(j + 1) % 3], v[(j + 2) % 3], m[j]
                nouveaux += [(x, q, o), (q, y, o)]
            elif len(ici) == 2:
                j = ({0, 1, 2} - set(ici)).pop()
                x, y, c = v[j], v[(j + 1) % 3], v[(j + 2) % 3]
                pb, pa = m[(j + 1) % 3], m[(j + 2) % 3]
                nouveaux += [(pb, c, pa), (x, y, pb), (x, pb, pa)]
            else:
                garde[t] = True                     # trois arêtes : impossible pour une ligne de niveau ; laissé tel quel
        pos = np.vstack(P_)
        nrm = np.vstack(N_) if N_ is not None else None
        u = np.concatenate([u, np.full(len(pos) - len(u), niveau)])
        tri = np.vstack([tri[garde], np.array(nouveaux, tri.dtype).reshape(-1, 3)])
        return pos, tri, nrm, u

    def appliquer(self, pos, tri, nrm=None):
        """Terrain glTF (pos, tri[, nrm]) au pied et au-dessus des parois de roche du jeu (PIED_ROCHE) : rangs de sommets
        derrière le pied et autour de la crête, puis, par point : à plat jusqu'à D1 (pied + recul), sous la droite pied-
        crête jusqu'à la crête C, et derrière elle replat juste sous la crête (remblai) ou pente bornée (déblai).
        Rend (pos, tri, nrm, bilan)."""
        Q = PIED_ROCHE
        pos = np.array(pos, np.float64)
        n0 = len(pos)
        dc = Q["derriere_crete_m"]
        for cle_u, niveaux in (("D1", (0.0, -Q["recul_m"] - 0.02)), ("C", (dc, dc + Q["replat_m"], dc + Q["replat_m"] + 1.0, 3.0))):
            for niveau in niveaux:
                ok, k, d = self._zone(pos)
                u = np.where(ok, d - (self.D1 if cle_u == "D1" else self.C)[k], np.nan)
                pos, tri, nrm, _ = self._couper(pos, tri, nrm, u, niveau)
        ok, k, d = self._zone(pos)
        j = np.flatnonzero(ok)
        k, d = k[j], d[j]
        z = pos[j, 1] + self.ref["z0"]
        plan = self.E[k, 2] + self.P[k] * d - 0.02 * np.clip(d / 0.2, 0.0, 1.0)       # le bord de l'enrobé ne bouge pas
        D1, HC = self.D1[k], self.HC[k]
        C = self.C[k] + Q["derriere_crete_m"]
        # avant calage (choix des pièces, passe de caler_pied_des_roches) : terrain de la v30, monté jusqu'à la crête,
        # pour que le choix des pièces ne dépende pas des réglages part_* (sinon des trous, essai hors jeu au PK 300)
        ph, pr_, mt = (Q["part_hauteur"], Q["part_replat"], Q["monte_m"]) if getattr(self, "cale", False) else (1.0, 1.0, 1e-3)
        haut = np.maximum(ph * HC - Q["sous_crete_m"], 0.0)
        z_c = self.E[k, 2] + self.P[k] * C + np.maximum(pr_ * HC - Q["sous_crete_m"], haut)   # sous la crête
        rampe = plan + np.clip((d - D1) / np.maximum(C - D1, 0.2), 0.0, 1.0) * haut
        cible = z.copy()
        devant = d <= C
        cible[devant] = np.minimum(z[devant], rampe[devant])                            # face dégagée, terrain caché derrière
        der = ~devant
        e_ = d[der] - C[der]
        # du haut du terrain sous la roche (part_hauteur) au replat (part_replat) en `monte_m` : pas de marche verticale
        z_r = self.E[k[der], 2] + self.P[k[der]] * C[der] + haut[der]
        z_e = z_r + (z_c[der] - z_r) * np.clip(e_ / mt, 0.0, 1.0)
        remblai = z_e - Q["pente_replat"] * np.maximum(e_ - Q["replat_m"], 0.0)
        plafond = z_e + math.tan(math.radians(Q["pente_dessus_deg"])) * np.maximum(e_ - mt, 0.0)
        # au-delà de la crête : ni trou sous le replat, ni pan raide au-dessus ; le creux s'efface vers le bout de la zone
        w_ = 1.0 - _monte(np.clip((e_ - (Q["portee_m"] - C[der] - 4.0)) / 3.0, 0.0, 1.0))
        haut_ = np.maximum(z[der], remblai)                                            # remblai sous la crête
        borne = np.maximum(plafond, z[der] - Q["creux_max_m"])                          # déblai au-dessus d'elle
        c_der = w_ * np.minimum(haut_, borne) + (1.0 - w_) * haut_
        cible[der] = c_der
        if getattr(self, "cale", False):
            # sous la silhouette de la roche vue de la route (jamais sous le plan du bord)
            ib = np.clip((d / Q["silhouette_pas_m"]).astype(int), 0, self.G.shape[1] - 1)
            g_ = self.G[k, ib]
            m_ = np.isfinite(g_) & (d >= D1) & (d <= C + Q["silhouette_derriere_m"])
            cap = np.maximum(self.E[k, 2] + g_ - Q["sous_silhouette_m"], plan)
            cible[m_] = np.minimum(cible[m_], cap[m_])
        F = self.F[k]
        dz = F * (cible - z)
        pos[j, 1] += dz
        return pos, tri, nrm, {"sommets_ajoutes": len(pos) - n0, "sommets_abaisses": int((dz < -0.005).sum()),
                               "sommets_rehausses": int((dz > 0.005).sum()),
                               "abaissement_max_m": round(float(-dz.min()), 2) if len(dz) else 0.0,
                               "rehaussement_max_m": round(float(dz.max()), 2) if len(dz) else 0.0}

def lisere_d_enrobe(P, ref, ch, pkf, args):
    """Liseré d'enrobé et tranche des deux bords (BORD_RELIEF), en maillages par tronçon de 200 m, matière
    MI_GC_BordEnrobe. Rend la liste des noms de maillages."""
    br = bord_relief(ch, ref)
    if br is None:
        return []
    B, U = BORD_RELIEF, BORD_RELIEF["uv"]
    r = dict(MATIERES.get("materiaux", {}).get("MI_GC_Enrobe", {}))
    reglages = {k: r[k] for k in ("textures", "scalaires", "vecteurs") if r.get(k)}
    propre = MATIERES.get("materiaux", {}).get(B["materiau"], {})
    for k in ("scalaires", "vecteurs"):
        if propre.get(k):
            reglages[k] = {**reglages.get(k, {}), **propre[k]}
    P.materiau_du_jeu(B["materiau"], f"{UE}/Shared/Materials", propre.get("herite_de", B["parent"]), {}, {}, ["E4", "complet"],
                      note="liseré et tranche du bord de l'enrobé (BORD_RELIEF) : bande de bord de Bollène, teinte de "
                           "MI_GC_Enrobe", reglages=reglages or None)
    sol = Sol()                                           # terrain visible, déjà abaissé
    morceaux = []                                         # (pos glTF, nrm, uv, tri, pk par triangle)
    for cote, c in br.cotes.items():
        E, n, p, h, dt, f = c["E"], c["n"], c["p"], c["h"], c["dt"], c["f"]
        z1 = E[:, 2] + p * dt - B["affaisse_m"] * f
        R1 = np.column_stack([E[:, :2] + n * dt[:, None], z1])
        R2 = np.column_stack([E[:, :2] + n * (dt + B["retrait_m"])[:, None], z1])
        g2 = m08.to_gltf(R2, ref).astype(float)
        zt = sol(g2[:, 0], g2[:, 2]) + ref["z0"]
        z2 = np.minimum(z1 - h - B["jupe_m"], np.where(np.isfinite(zt), zt - 0.03, np.inf))
        R2[:, 2] = np.maximum(z2, z1 - 0.35)
        u0 = U["u0"] + np.zeros(len(E))
        u1 = U["u0"] + dt / U["travers_m"]
        v = br.s / U["long_m"]
        # ni sur un pont ni au-dessus d'un vide (terrain à plus de 0,5 m sous le liseré, ou absent) : rien à border
        actif = (f > 0.01) & (dt > 0.005) & np.isfinite(zt) & (zt > z1 - 0.5)
        i = np.flatnonzero(actif[:-1] & actif[1:])
        nb = len(E)
        for rangs, uvs, genre in (((E, R1), (u0, u1), "plateau"), ((R1, R2), (u1, u1 + U["tranche"]), "tranche")):
            pos = m08.to_gltf(np.vstack(rangs), ref).astype(np.float64)
            uv = np.column_stack([np.concatenate(uvs), np.tile(v, 2)])
            a0, a1, b0, b1 = i, i + 1, i + nb, i + 1 + nb
            tri = np.concatenate([np.column_stack([a0, a1, b0]), np.column_stack([b0, a1, b1])])
            fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
            if genre == "plateau":
                envers = fn[:, 1] < 0
            else:                                              # la tranche regarde vers l'extérieur de la chaussée
                ng = m08.to_gltf(np.column_stack([n[np.concatenate([i, i])], np.zeros(len(tri))]), {"x0": 0, "y0": 0, "z0": 0})
                envers = (fn * ng).sum(1) < 0
            tri[envers] = tri[envers][:, [0, 2, 1]]
            morceaux.append((pos, m08.normales(pos, tri), uv, tri, np.concatenate([br.s[i], br.s[i]])))
    noms = []
    groupes = {}
    for pos, nrm, uv, tri, s_t in morceaux:
        kk = np.array([troncon(x) for x in s_t])
        for q in np.unique(kk):
            groupes.setdefault(int(q), []).append(sous_maillage(pos, nrm, uv, tri, kk == q))
    for kk, parts in sorted(groupes.items()):
        pk0 = kk * TRONCON - 200.0
        pkr = (pk0, pk0 + TRONCON)
        essais = essais_par_pk(pkr)
        if not P.garde(essais) or (args.pk_min is not None and not recouvre(pkr, args.pk_min, args.pk_max)):
            continue
        off = np.cumsum([0] + [len(q[0]) for q in parts])
        nom = f"SM_{NOM}RoadEdge_{kk:02d}"
        P.maillage(nom, "route", f"{UE}/Road/Meshes", np.vstack([q[0] for q in parts]), np.vstack([q[1] for q in parts]),
                   np.vstack([q[2] for q in parts]), np.vstack([q[3] + off[j] for j, q in enumerate(parts)]),
                   B["materiau"], essais, pk=pkr, extra={"troncon": kk}, couleur=(0, 0, 0, 0))
        noms.append(nom)
    P.bilan_bord = {"maillages": len(noms), **br.bilan}
    print(f"  bord de l'enrobé en relief : {len(noms)} maillages ; {json.dumps(br.bilan, ensure_ascii=False)}")
    return noms


def herbes_penchees(P, ref, ch, pkf, sol):
    """Touffes d'herbe du jeu couchées sur la tranche du bord, là où l'herbe mord sur l'enrobé (HERBES_PENCHEES)."""
    br = bord_relief(ch, ref)
    if br is None:
        return {}
    H, B = HERBES_PENCHEES, BORD_RELIEF
    rng = np.random.default_rng(SEED + 131)
    xy, dehors = [], []
    for cote, c in br.cotes.items():
        n_ = int(H["par_m"] * (br.s[-1] - br.s[0]))
        j = rng.integers(0, len(br.s), n_)
        j = j[rng.random(n_) < c["herbe"][j]]
        d = c["dt"][j] + B["retrait_m"] + rng.uniform(*H["ecart_m"], len(j))
        xy.append(np.column_stack([c["E"][j, :2] + c["n"][j] * d[:, None], c["E"][j, 2]]))
        dehors.append(c["n"][j])
    xy, dehors = np.vstack(xy), np.vstack(dehors)
    if br.zones is not None:
        garde = ~shapely.intersects_xy(br.zones, xy[:, 0], xy[:, 1])
        xy, dehors = xy[garde], dehors[garde]
    g = m08.to_gltf(np.column_stack([xy[:, :2], np.zeros(len(xy))]), ref).astype(float)
    zs = sol(g[:, 0], g[:, 2])
    ok = np.isfinite(zs) & (zs + ref["z0"] > xy[:, 2] - 0.5)          # pas sous un pont ni au bas d'un à-pic
    ok &= (zs + ref["z0"] < xy[:, 2] + 0.25)                            # ni en haut d'un talus qui monte
    g, dehors = g[ok], dehors[ok]
    g[:, 1] = zs[ok] - 0.02
    ue = Axes.ue(g)
    vers = Axes.ue(g + m08.to_gltf(np.column_stack([dehors, np.zeros(len(g))]), {"x0": 0, "y0": 0, "z0": 0})) - ue
    lacet = np.degrees(np.arctan2(vers[:, 1], vers[:, 0])) + rng.uniform(-H["lacet_jeu_deg"], H["lacet_jeu_deg"], len(g))
    tangage = rng.uniform(*H["tangage_deg"], len(g))
    noms = list(H["maillages"])
    choix = rng.choice(len(noms), len(g), p=np.array([H["maillages"][m][0] for m in noms]) / sum(H["maillages"][m][0] for m in noms))
    pk = pkf(g)
    cat = catalogue_du_jeu()
    bilan = {}
    for i, n in enumerate(noms):
        sel = np.flatnonzero(choix == i)
        if not len(sel):
            continue
        e0, e1 = H["maillages"][n][1]
        ech = rng.uniform(e0, e1, len(sel))
        chemin = f"{HERBES['dossier']}/{n}"
        nom = n.rsplit("/", 1)[1]
        fichier = Path("instances") / "herbes_penchees" / f"{nom}.csv"
        (P.sortie / fichier).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / fichier, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg"])
            for j, s_ in zip(sel, ech):
                wr.writerow([j, f"{ue[j, 0]:.1f}", f"{ue[j, 1]:.1f}", f"{ue[j, 2]:.1f}", f"{lacet[j]:.1f}", "1.00",
                             f"{pk[j]:.0f}", f"{s_:.3f}", f"{tangage[j]:.1f}"])
        el = P.ajoute({"type": "InstanceGroup", "nom": f"GC_HerbesPenchees_{nom}", "maillage_jeu": chemin,
                       "present_au_catalogue": chemin in cat, "fichier": fichier.as_posix(), "nombre": int(len(sel)),
                       "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                       "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel",
                       "distances_de_disparition_cm": H["disparition_cm"], "ombre_dynamique": False,
                       "retirees_sur_chaussee": 0, "essais": ["complet"]})
        bilan[el["nom"]] = el["nombre"]
    print(f"  herbes penchées sur la tranche : {sum(bilan.values())} touffes")
    return bilan


# --- Roche des talus (La Sainte Baume, cycles 3, 4, 5 et 9d, DECISIONS 41, 46, 52, 82 ; repris de Mazaugues - Rougiers
# le 11/12/2026) -------------------------------------------------------------------------------------------------------
# Les grands talus du couloir (au-delà des parois du bord de route) sont le terrain lui-même : facettes de 1 à 4 m,
# habillées par la matière de sol du jeu projetée d'en haut, donc étirée en traînées sur une pente. Les faces du terrain
# plus raides que "pente_deg" là où le masque de roche nue (scripts/outils/roche_nue.py) la voit, à plus de "route_m" de
# l'axe, quittent le terrain et deviennent une roche fine : chaque triangle redécoupé en "decoupe"² triangles, altitude
# relue sur le MNT LiDAR à 50 cm, bancs horizontaux et blocs en relief (vers l'aval de la pente), texture projetée face
# par face (uv_par_face). Les sommets du bord de la sélection ne bougent pas : ni fente ni marche avec le terrain voisin.
# Valeurs générales de La Sainte Baume gardées, comme à Mazaugues - Rougiers (son journal/portage_parois_20261128.md).
# Au Grand Caunet, le masque (scripts/outils/roche_nue.py, 11/12/2026) voit 0,7 % du couloir à plus de 42°, dont 4 % nus.
TALUS_ROCHE = {"pente_deg": 40.0, "masque": 0.35, "route_m": 6.0, "decoupe": 6, "uv_m": 3.0,   # cycle 4 : 6 au lieu de 4
               "plaque_min_m2": 30.0,   # cycle 5 : plaques d'un seul tenant d'au moins 30 m² (grandes_plaques)
               "banc_m": (0.5, 1.4), "saillie_m": 0.32, "bloc_m": 1.6, "grain_m": 0.06, "cellule_m": 350.0,
               "plafond_corrige": 1.2}  # cycle 9d : pas de roche au-dessus de 1,2 fois une hauteur corrigée (même côté)


def hauteur_corrigee(e):
    """Hauteur d'une paroi corrigée d'après Street View ou l'essai en jeu, qui fait foi au-dessus du relevé (ou None).

    Au Grand Caunet comme à La Sainte Baume (cycle 9), c'est le champ "hauteur_corrigee_m" de parois_rocheuses.json : une
    seule paroi le porte, celle de l'épingle du km 4,08 (PK 4 080-4 107 gauche, 1,2 à 2,5 m, test de la douzième version).
    Mazaugues - Rougiers lit aussi sa trace "essai_20261128", qui n'existe pas ici."""
    if e.get("hauteur_corrigee_m"):
        return [float(v) for v in e["hauteur_corrigee_m"]]
    # 11/12/2026 : les faces reprises du relevé Street View (profil_hauteur_m) ont une hauteur qui fait foi elle aussi
    if e.get("profil_hauteur_m"):
        return [float(min(h for _, h in e["profil_hauteur_m"])), float(max(h for _, h in e["profil_hauteur_m"]))]
    return None


def grandes_plaques(tri, pos, sel, aire_min_m2, voisins_min=2):
    """Masque `sel` (booléen par face de `tri`) débarrassé des faces isolées (cycle 5 de La Sainte Baume).

    Essai de sa v4 (23/11/2026) : « bugs graphiques », triangles gris clair semés sur les versants verts. La roche était
    choisie face par face (pente, masque de roche nue) : une face raide isolée au milieu de la garrigue devenait une
    plaque de roche triangulaire de 2 à 15 m, de couleur et de matière tranchées sur le sol. Une vraie barre rocheuse est
    une plaque d'un seul tenant. On retire d'abord, plusieurs fois, les faces qui ont moins de `voisins_min` voisines
    retenues (par une arête), puis les plaques d'un seul tenant de moins de `aire_min_m2`."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    sel = np.asarray(sel, bool).copy()
    idx = np.flatnonzero(sel)
    if len(idx) == 0:
        return sel
    t = tri[idx]
    ar = np.vstack([np.sort(t[:, [0, 1]], 1), np.sort(t[:, [1, 2]], 1), np.sort(t[:, [2, 0]], 1)])
    face = np.tile(np.arange(len(idx)), 3)
    cle = ar[:, 0].astype(np.int64) * (int(tri.max()) + 1) + ar[:, 1]
    ordre = np.argsort(cle, kind="stable")
    cle_s, face_s = cle[ordre], face[ordre]
    meme = cle_s[1:] == cle_s[:-1]
    a, b = face_s[:-1][meme], face_s[1:][meme]                 # paires de faces qui partagent une arête
    vivant = np.ones(len(idx), bool)
    for _ in range(3):
        nv = np.zeros(len(idx), int)
        ok = vivant[a] & vivant[b]
        np.add.at(nv, a[ok], 1)
        np.add.at(nv, b[ok], 1)
        vivant &= nv >= voisins_min
    ok = vivant[a] & vivant[b]
    g = coo_matrix((np.ones(int(ok.sum())), (a[ok], b[ok])), shape=(len(idx), len(idx)))
    _, lab = connected_components(g, directed=False)
    p3 = pos[t]
    aire = 0.5 * np.linalg.norm(np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0]), axis=1)
    aire_lab = np.bincount(lab, weights=aire * vivant)
    vivant &= aire_lab[lab] >= aire_min_m2
    sel[idx[~vivant]] = False
    return sel


def uv_par_face(pos3, uv_m, origine):
    """Coordonnées de texture d'une roche, face par face (cycle 4 de La Sainte Baume).

    Essai de sa v3 (22/11/2026) : traînées et stries sur les parois. Les parois du bord de route dépliaient la texture le
    long de la route : les côtés des blocs, qui regardent le pilote, recevaient 12 cm de texture étirés sur 40 à 80 cm.
    Depuis : projection par face, sur le plan vertical le plus proche parmi huit directions (tous les 22,5 degrés,
    étirement en largeur au plus 2 %), u horizontal et v selon l'altitude ; une face peu pentue (normale à plus de 0,75
    vers le haut) est projetée vue de dessus. Les faces voisines de même direction partagent le même repère, donc la
    texture est continue sur la face d'un banc ; les raccords ne tombent qu'aux changements de direction, comme sur une
    vraie roche fracturée. `pos3` : (faces, 3, 3) ; renvoie (faces * 3, 2)."""
    p = pos3 - np.asarray(origine, float)[None, None, :]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    ang = np.round(np.arctan2(n[:, 2], n[:, 0]) / (np.pi / 8.0)) * (np.pi / 8.0)
    tx, tz = -np.sin(ang), np.cos(ang)                         # tangente horizontale de la direction retenue
    u = (p[:, :, 0] * tx[:, None] + p[:, :, 2] * tz[:, None])
    v = -p[:, :, 1]
    dessus = np.abs(n[:, 1]) > 0.75
    u = np.where(dessus[:, None], p[:, :, 0], u)
    v = np.where(dessus[:, None], p[:, :, 2], v)
    return (np.stack([u, v], axis=2) / uv_m).reshape(-1, 2)


def roche_des_talus(P, ref, pos, tri, ch):
    """Masque des triangles du terrain à garder ; les autres sont rendus en roche fine (TALUS_ROCHE)."""
    import rasterio
    garde = np.ones(len(tri), bool)
    f_m, f_t = ROOT / "data" / "processed" / "roche_nue_50cm.tif", ROOT / "data" / "raw" / "mnt_lidarhd_50cm.tif"
    if not (f_m.exists() and f_t.exists()):
        print("  roche des talus : masque de roche nue absent (scripts/outils/roche_nue.py), rien de fait")
        return garde
    T = TALUS_ROCHE
    p3 = pos[tri]
    fn = np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    raide = np.abs(fn[:, 1]) < math.cos(math.radians(T["pente_deg"]))
    cen = p3.mean(1)
    x93, y93 = cen[:, 0] + ref["x0"], ref["y0"] - cen[:, 2]
    with rasterio.open(f_m) as d:
        M, tm = d.read(1), d.transform
    c = ((x93 - tm.c) / tm.a).astype(int); l = ((y93 - tm.f) / tm.e).astype(int)
    ok = (c >= 0) & (l >= 0) & (c < M.shape[1]) & (l < M.shape[0])
    nu = np.zeros(len(tri), np.float32)
    nu[ok] = M[l[ok], c[ok]]
    loin = cKDTree(ch["A"][:, :2]).query(np.column_stack([x93, y93]))[0] > T["route_m"]
    choix = raide & (nu >= T["masque"]) & loin
    print(f"  roche des talus : {int(raide.sum())} faces de plus de {T['pente_deg']:.0f}°, dont {int(choix.sum())} nues "
          f"(masque >= {T['masque']}) à plus de {T['route_m']:.0f} m de l'axe")
    # cycle 9d de La Sainte Baume : là où une paroi a une hauteur corrigée (garrigue ou terre au-dessus d'une bande de roche
    # de 0,5 à 2 m), pas de talus rocheux plus haut que 1,2 fois cette hauteur au-dessus de la route, du même côté
    f_par = ROOT / "data" / "reference" / "parois_rocheuses.json"
    if f_par.exists() and "pk" in ch and ch["A"].shape[1] >= 3:
        corr = [(float(e["pk_debut_m"]), float(e["pk_fin_m"]), e["cote"], T["plafond_corrige"] * max(hauteur_corrigee(e)))
                for e in json.loads(f_par.read_text(encoding="utf-8"))["parois"] if hauteur_corrigee(e)]
        if corr:
            _, ia = cKDTree(ch["A"][:, :2]).query(np.column_stack([x93, y93]))
            ib = np.minimum(ia + 1, len(ch["A"]) - 1)
            tg = ch["A"][ib, :2] - ch["A"][np.maximum(ib - 1, 0), :2]
            vx, vy = x93 - ch["A"][ia, 0], y93 - ch["A"][ia, 1]
            gauche = (tg[:, 0] * vy - tg[:, 1] * vx) > 0
            h_route = cen[:, 1] - (ch["A"][ia, 2] - ref["z0"])
            pk_f = ch["pk"][ia]
            trop_haut = np.zeros(len(tri), bool)
            for a, b, cote, hmax in corr:
                trop_haut |= (pk_f >= a) & (pk_f <= b) & (gauche == (cote == "gauche")) & (h_route > hmax)
            print(f"  roche des talus : {int((choix & trop_haut).sum())} faces au-dessus des hauteurs corrigées "
                  f"({len(corr)} parois) laissées au terrain")
            choix &= ~trop_haut
    n_avant_plaques = int(choix.sum())
    choix = grandes_plaques(tri, pos, choix, T["plaque_min_m2"])                 # cycle 5 : pas de face isolée
    print(f"  roche des talus : {n_avant_plaques - int(choix.sum())} faces isolées laissées au terrain "
          f"(plaques de moins de {T['plaque_min_m2']:.0f} m²), {int(choix.sum())} gardées")
    sel = np.flatnonzero(choix)
    if len(sel) < 4:
        return garde
    garde[sel] = False
    with rasterio.open(f_t) as d:
        Z, tz, ndz = d.read(1).astype(np.float32), d.transform, d.nodata

    def z_mnt(x, y, defaut):
        cc, ll = (x - tz.c) / tz.a - 0.5, (y - tz.f) / tz.e - 0.5
        c0, l0 = np.floor(cc).astype(int), np.floor(ll).astype(int)
        okk = (c0 >= 0) & (l0 >= 0) & (c0 + 1 < Z.shape[1]) & (l0 + 1 < Z.shape[0])
        c0, l0 = np.clip(c0, 0, Z.shape[1] - 2), np.clip(l0, 0, Z.shape[0] - 2)
        fc, fl = cc - c0, ll - l0
        v = Z[l0, c0] * (1 - fc) * (1 - fl) + Z[l0, c0 + 1] * fc * (1 - fl) + Z[l0 + 1, c0] * (1 - fc) * fl + Z[l0 + 1, c0 + 1] * fc * fl
        bad = ~okk | ~np.isfinite(v) | ((v < -1000) if ndz is None else (Z[l0, c0] == ndz))
        return np.where(bad, defaut, v)

    ts = tri[sel].copy()
    # Cycle 4 (« trous blancs ») : chaque triangle d'origine est orienté une fois (normale vers le haut, comme le
    # terrain) et ses petits triangles héritent de ce sens : une facette en surplomb garde sa face visible vers l'extérieur.
    n0 = np.cross(pos[ts[:, 1]] - pos[ts[:, 0]], pos[ts[:, 2]] - pos[ts[:, 0]])
    a_retourner = n0[:, 1] < 0
    ts[a_retourner] = ts[a_retourner][:, [0, 2, 1]]
    # arêtes du bord de la sélection (une seule face sélectionnée) : leurs points restent sur l'arête d'origine
    aretes = np.sort(np.vstack([ts[:, [0, 1]], ts[:, [1, 2]], ts[:, [2, 0]]]), axis=1)
    u_, cnt = np.unique(aretes, axis=0, return_counts=True)
    bord = {(int(a), int(b)) for (a, b), k in zip(u_, cnt) if k == 1}
    sommets_bord = {s for e in bord for s in e}
    n = T["decoupe"]
    # points barycentriques (i, j) d'un triangle redécoupé, et ses petits triangles
    bary, idx = [], {}
    for i in range(n + 1):
        for j in range(n + 1 - i):
            idx[(i, j)] = len(bary)
            bary.append((i / n, j / n))
    bary = np.array(bary)
    petits = []
    for i in range(n):
        for j in range(n - i):
            petits.append((idx[(i, j)], idx[(i + 1, j)], idx[(i, j + 1)]))
            if i + j < n - 1:
                petits.append((idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]))
    petits = np.array(petits)
    # sommets : clé = (sommets d'origine, poids entiers) pour fusionner les points communs à deux faces
    cles, P_, fixe = {}, [], []
    tri_out = []
    for (a, b, cidx) in ts:
        ids = []
        for (wb, wc) in bary:
            wa = 1.0 - wb - wc
            k = tuple(sorted(((int(a), round(wa * n)), (int(b), round(wb * n)), (int(cidx), round(wc * n))), key=lambda q: q[0]))
            k = tuple(q for q in k if q[1] > 0)
            if k not in cles:
                cles[k] = len(P_)
                P_.append(wa * pos[a] + wb * pos[b] + wc * pos[cidx])
                sommets = [q[0] for q in k]
                if len(sommets) == 1:
                    fixe.append(sommets[0] in sommets_bord)               # sommet d'origine : fixe s'il est au bord
                elif len(sommets) == 2:
                    fixe.append((min(sommets), max(sommets)) in bord)      # point d'une arête de bord : fixe
                else:
                    fixe.append(False)
            ids.append(cles[k])
        ids = np.array(ids)
        tri_out.append(ids[petits])
    V = np.array(P_, np.float64)
    F = np.vstack(tri_out)
    fixe = np.array(fixe, bool)
    vx, vy = V[:, 0] + ref["x0"], ref["y0"] - V[:, 2]
    libre = ~fixe
    # altitude relue sur le MNT à 50 cm (points intérieurs)
    V[libre, 1] = z_mnt(vx[libre], vy[libre], V[libre, 1] + ref["z0"]) - ref["z0"]
    # direction de saillie : vers l'aval, horizontale (gradient du MNT)
    e_ = 0.6
    gx = (z_mnt(vx + e_, vy, 0.0) - z_mnt(vx - e_, vy, 0.0)) / (2 * e_)
    gy = (z_mnt(vx, vy + e_, 0.0) - z_mnt(vx, vy - e_, 0.0)) / (2 * e_)
    gn = np.maximum(np.hypot(gx, gy), 1e-6)
    aval_x, aval_y = -gx / gn, -gy / gn                                   # Lambert-93
    alt = V[:, 1] + ref["z0"]
    k_ = 7
    # bancs : épaisseur variable, joints en creux, nez de banc en saillie, blocs qui avancent ou reculent
    phase = alt / (T["banc_m"][0] + (T["banc_m"][1] - T["banc_m"][0]) * (0.5 + 0.5 * _fbm(vx / 23.0, vy / 23.0, k_ + 1, 2)))
    phase += 0.35 * _fbm(vx / 6.0, vy / 6.0, k_ + 2, 3)
    dans_banc = phase % 1.0
    profil = np.clip(1.0 - np.abs(dans_banc - 0.35) / 0.65, 0.0, 1.0) ** 0.6     # saillant au tiers bas du banc
    joint = np.clip(1.0 - np.minimum(dans_banc, 1.0 - dans_banc) / 0.08, 0.0, 1.0)  # creux du joint
    banc_n = np.floor(phase)
    bloc = _alea(np.floor((vx * aval_y - vy * aval_x) / T["bloc_m"] + 0.5 * banc_n), banc_n, k_ + 3) - 0.5
    d = T["saillie_m"] * (0.55 * profil - 0.45 * joint + 0.6 * bloc) + T["grain_m"] * _fbm(vx / 0.35, alt / 0.35, k_ + 4, 2)
    d = np.where(libre, d, 0.0)                     # les points du bord de la sélection ne bougent pas
    # fondu vers le bord : la saillie s'éteint sur ~1 m autour des points fixes
    if fixe.any():
        dist_bord = cKDTree(V[fixe][:, [0, 2]]).query(V[:, [0, 2]])[0]
        d *= np.clip(dist_bord / 1.0, 0.0, 1.0)
    V[:, 0] += d * aval_x
    V[:, 2] -= d * aval_y
    # cycle 4 : la normale suit le sens des triangles (hérité du triangle d'origine), sans retournement face par face
    fnn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    bon = np.linalg.norm(fnn, axis=1) > 1e-7
    F, fnn = F[bon], fnn[bon]
    vn = np.zeros_like(V)
    for q in range(3):
        np.add.at(vn, F[:, q], fnn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    P._controle_talus = {"faces": int(len(F)), "surplomb": int((fnn[:, 1] < 0).sum())}
    usure = np.clip(0.28 + 0.45 * _fbm(vx / 3.0, alt / 1.5, k_ + 23, 3), 0.0, 0.62)
    coul = np.column_stack([(255 * usure).astype(np.uint8), np.zeros(len(V), np.uint8), np.full(len(V), 255, np.uint8),
                            np.full(len(V), 255, np.uint8)])
    materiau_roche(P)
    # un maillage par cellule de 350 m (centre des triangles)
    cf = V[F].mean(1)
    cle_c = np.floor(np.column_stack([cf[:, 0], cf[:, 2]]) / T["cellule_m"]).astype(int)
    n_m, n_t = 0, 0
    for kc in np.unique(cle_c, axis=0):
        s_ = np.all(cle_c == kc, axis=1)
        Fi = F[s_]
        fnf = np.cross(V[Fi[:, 1]] - V[Fi[:, 0]], V[Fi[:, 2]] - V[Fi[:, 0]])
        fnf /= np.maximum(np.linalg.norm(fnf, axis=1, keepdims=True), 1e-9)
        # facettes franches : normale de face adoucie vers celle du sommet (roche fracturée)
        pos_r = V[Fi].reshape(-1, 3)
        uv_loc = uv_par_face(V[Fi], T["uv_m"], V[Fi].reshape(-1, 3).min(0))     # origine locale à la maille
        nrm_r = 0.6 * np.repeat(fnf, 3, axis=0) + 0.4 * vn[Fi].reshape(-1, 3)
        nrm_r /= np.maximum(np.linalg.norm(nrm_r, axis=1, keepdims=True), 1e-9)
        P.maillage(f"SM_{NOM}TalusRoche_{int(kc[0])}_{int(kc[1])}".replace("-", "m"), "parois", f"{UE}/Bridges/Meshes",
                   pos_r, nrm_r, uv_loc, np.arange(len(pos_r)).reshape(-1, 3), "MI_GC_Roche", ["complet"],
                   couleurs=coul[Fi].reshape(-1, 4), extra={"genre": "talus_roche", "triangles_terrain": int(s_.sum())})
        n_m += 1
        n_t += len(Fi)
    print(f"  roche des talus : {len(sel)} faces raides et nues du terrain refaites en {n_t} triangles de roche, {n_m} maillages")
    return garde


def terrain_jeu(P, ref, args, ch, ruban):
    """Terrain habillé par le matériau de terrain du jeu (variante de Bollène) au lieu de la photo aérienne.

    Lu dans le jeu le 12/11/2026 (PROTOCOLE.md § 0 sexies) : le matériau lit ses deux masques d'après la position
    dans le monde, par cellule de 350 m alignée sur l'origine, u = 1 - frac(X / 350 m), v = 1 - frac(Y / 350 m) ;
    un maillage ne porte qu'un jeu de masques, donc ne doit pas dépasser de sa cellule. La carte de couleur est lue
    à (tu, tv) = (v0, 1 - u0), u0 = (X + U_Add) / S, v0 = (Y + V_Add) / S, S = UVDivideWP x 70 m."""
    from scipy import ndimage as ndi
    src = MOD / "sols_jeu"
    meta = json.loads((src / "sols_jeu.json").read_text(encoding="utf-8"))
    pl = Placement(ref)
    ms = lire_glb(MOD / "terrain_sol.glb")
    pos = np.vstack([m["pos"] for m in ms])
    nrm = np.vstack([m["nrm"] for m in ms])
    dec = np.cumsum([0] + [len(m["pos"]) for m in ms[:-1]])
    tri = np.vstack([m["idx"] + d for m, d in zip(ms, dec)])
    # Sous la chaussée, le terrain portait jusqu'ici la photo de la route ; il porte maintenant des cailloux. Les rares
    # sommets de terrain situés sous la chaussée (culées de ponts) et qui l'affleurent sont abaissés de 15 cm sous elle.
    x93, y93 = pos[:, 0] + ref["x0"], ref["y0"] - pos[:, 2]
    pres = np.flatnonzero(cKDTree(ch["A"][:, :2]).query(np.column_stack([x93, y93]))[0] < 8.0)
    sous = pres[shapely.contains_xy(ruban.buffer(-0.05), x93[pres], y93[pres])]
    n_abaisses = 0
    if len(sous):
        bords = np.vstack([ch["A"], ch["G"], ch["D"]])
        _, k = cKDTree(bords[:, :2]).query(np.column_stack([x93[sous], y93[sous]]), k=3)
        z_route = bords[k, 2].min(1) - ref["z0"]
        haut = pos[sous, 1] > z_route - 0.08
        pos[sous[haut], 1] = z_route[haut] - 0.15
        n_abaisses = int(haut.sum())
    # bord de l'enrobé en relief (BORD_RELIEF, 11/12/2026) : terrain visible abaissé au bord, sous le liseré et sa tranche
    br = bord_relief(ch, ref)
    if br is not None:
        n0 = len(pos)
        pos, tri, nrm = br.affiner(pos, tri, nrm)           # un rang de sommets à coupe_m du bord, surface inchangée
        x93, y93 = pos[:, 0] + ref["x0"], ref["y0"] - pos[:, 2]
        print(f"  bord en relief : {len(pos) - n0} sommets ajoutés à {100 * BORD_RELIEF['coupe_m']:.0f} cm du bord")
        l_ = br.abaissement(x93, y93, pos[:, 1] + ref["z0"])
        pos[:, 1] -= l_
        print(f"  bord en relief : {int((l_ > 0.001).sum())} sommets du terrain abaissés (au plus {100 * l_.max():.1f} cm)")
    pr = pied_de_roche(ch, ref)
    if pr is not None:
        pos, tri, nrm, b_ = pr.appliquer(pos, tri, nrm)
        x93, y93 = pos[:, 0] + ref["x0"], ref["y0"] - pos[:, 2]
        print(f"  pied des parois de roche : {b_['sommets_ajoutes']} sommets ajoutés, {b_['sommets_abaisses']} abaissés "
              f"(au plus {b_['abaissement_max_m']} m) sur {pr.n_parois} parois ; terrain physique inchangé")
    # portage de La Sainte Baume par Mazaugues - Rougiers (11/12/2026) : faces raides et nues du couloir sorties du
    # terrain, refaites en roche fine (roche_des_talus)
    garde_t = roche_des_talus(P, ref, pos, tri, ch)
    tri = tri[garde_t]
    n_bord = 0
    if args.bord_enrobe:
        bp, bn, bt = bande_de_bord(ch, ref)
        tri = np.vstack([tri, bt + len(pos)])
        pos, nrm = np.vstack([pos, bp]), np.vstack([nrm, bn])
        n_bord = len(bt)
        print(f"  bord d'enrobé irrégulier : {n_bord} triangles ajoutés au terrain")
    xy = pl.monde(pos)
    cellules, n_coupes = decouper_par_cellule(pos, nrm, tri, xy, SOL_CELLULE_M)
    i0, j0 = min(c[0] for c in cellules), min(c[1] for c in cellules)
    tex_dest, mesh_dest, mat_dest = f"{UE}/Terrain/Textures", f"{UE}/Terrain/Meshes", f"{UE}/Terrain/Materials"
    essais = ["complet"]

    # carte de couleur : un carré centré sur le terrain, côté multiple de 70 m
    lo, hi = xy.min(0), xy.max(0)
    centre = np.round((lo + hi) / 2)
    diviseur = math.ceil(float((hi - lo).max()) * 1.04 / SOL_CARTE_UNITE_M)
    S = diviseur * SOL_CARTE_UNITE_M
    n = SOL_CARTE_PX
    tv, tu = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
    X = centre[0] + ((1.0 - tv) - 0.5) * S
    Y = centre[1] + (tu - 0.5) * S
    x93, y93 = pl.l93(X, Y)
    e = meta["emprise_l93"]
    pas1 = meta["couleur_1m"]["pas_m"]
    coul = np.load(src / "couleur_1m.npy")
    lig, col = (e[3] - y93) / pas1 - 0.5, (x93 - e[0]) / pas1 - 0.5
    dedans = (lig >= 0) & (lig <= coul.shape[0] - 1) & (col >= 0) & (col <= coul.shape[1] - 1)
    f_sol14 = src / "couleur_1m_sol14.npy"
    if f_sol14.exists():                       # clarté mesurée là où la couleur vient des dalles de sol de l'étape 14
        sol14 = ndi.map_coordinates(np.load(f_sol14).astype(np.float32), [lig, col], order=0, mode="constant") > 0.5
        if (dedans & sol14).sum() > 1000:
            dedans &= sol14
    carte = np.stack([ndi.map_coordinates(ndi.gaussian_filter(coul[..., k].astype(np.float32), 0.7), [lig, col], order=1,
                                          mode="nearest") for k in range(3)], -1)
    del coul
    # mise à la clarté et au contraste de la carte de Bollène (lue dans le jeu), en gardant nos teintes
    lum = carte @ np.array([0.299, 0.587, 0.114], np.float32)
    m_lum, s_lum = float(lum[dedans].mean()), float(lum[dedans].std())
    # Vu en jeu le 12/11/2026 : calée sur la clarté de la carte de Bollène (86 sur 255), la carte donnait un sol
    # anthracite sous les arbres ; les talus de terre claire, eux, étaient justes. La clarté moyenne est donc remontée,
    # sans toucher au contraste ni aux teintes.
    gain = 1.0
    moy = carte[dedans].mean(0)
    carte = carte * (SOL_CARTE_CIBLE["moyenne"] / m_lum)
    carte = np.clip(carte, 0, 255).astype(np.uint8)
    P.texture("T_Sol_Carte", "terrain_jeu", tex_dest, Image.fromarray(carte, "RGB"), essais, adressage="Wrap", qualite=92)
    scal = {"UVDivideWP": float(diviseur), "U_Add": S * 50.0 - centre[0] * 100.0, "V_Add": S * 50.0 - centre[1] * 100.0}

    # masques et maillages, cellule par cellule
    prop = np.load(src / "proportions_l93.npz")
    couches = [prop[k] for k in meta["couches"]]                     # aiguilles, herbe haute, herbe sèche, terre, cailloux
    pas = meta["pas_m"]
    n = SOL_MASQUE_PX
    f = (np.arange(n) + 0.5) / n
    v, u = np.meshgrid(f, f, indexing="ij")
    parts = np.zeros(6)
    # Liseré de pierraille au ras de l'enrobé, recalculé ici pour chaque pixel de masque (34 cm) d'après sa distance
    # EXACTE au bord de la chaussée. Vu en jeu le 13/11/2026 (troisième version) : bords d'asphalte en zigzag. La
    # répartition de 15b_sols_du_jeu.py est sur une grille de 50 cm, rééchantillonnée ici sur une grille tournée :
    # la limite entre pierraille et herbe, à quelques décimètres du bord, y dessinait des marches d'escalier.
    lis0, lis1 = SOL_LISERE_M
    bords = []
    for cle in ("G", "D"):
        b = ch[cle][:, :2]
        nb = np.maximum(np.ceil(np.linalg.norm(np.diff(b, axis=0), axis=1) / 0.04).astype(int), 1)
        bords.append(np.vstack([b[k] + (b[k + 1] - b[k]) * (np.arange(nb[k]) / nb[k])[:, None] for k in range(len(b) - 1)]))
    bords = np.vstack(bords)
    arbre_bords = cKDTree(bords)
    n_lisere = 0
    for (i, j), (p_c, n_c, xy_c, t_c) in cellules.items():
        suf = f"{i - i0:02d}{j - j0:02d}"
        X, Y = (i + 1.0 - u) * SOL_CELLULE_M, (j + 1.0 - v) * SOL_CELLULE_M
        x93, y93 = pl.l93(X, Y)
        coord = [(e[3] - y93) / pas - 0.5, (x93 - e[0]) / pas - 0.5]
        pr = [ndi.map_coordinates(c, coord, order=1, mode="nearest").astype(np.float32) / 255.0 for c in couches]
        q = np.column_stack([x93.ravel(), y93.ravel()])
        dd, ii = arbre_bords.query(q, distance_upper_bound=lis1 + 0.3)
        pres = np.flatnonzero(np.isfinite(dd))
        if len(pres):
            q, d = q[pres], dd[pres]
            dedans = shapely.contains_xy(ruban, q[:, 0], q[:, 1])
            dehors = (q - bords[ii[pres]]) / np.maximum(d, 1e-3)[:, None]
            cible = q + dehors * np.maximum(lis1 + 0.15 - d, 0.0)[:, None]          # un point juste au-delà du liseré
            cc = [(e[3] - cible[:, 1]) / pas - 0.5, (cible[:, 0] - e[0]) / pas - 0.5]
            r_ = np.clip((d - lis0) / (lis1 - lis0), 0.0, 1.0)
            poids = np.where(dedans, 0.0, r_ * r_ * (3.0 - 2.0 * r_))
            for k_, c in enumerate(couches):
                pr[k_].reshape(-1)[pres] = ndi.map_coordinates(c, cc, order=1, mode="nearest").astype(np.float32) / 255.0 * poids
            n_lisere += len(pres)
        # le jeu superpose ses matières dans l'ordre 2 à 6 : la part voulue de chacune devient une opacité
        reste = np.ones_like(pr[0])
        m = [None] * 5
        for k in (4, 3, 2, 1, 0):
            m[k] = np.clip(pr[k] / np.maximum(reste, 1e-3), 0.0, 1.0)
            reste = np.clip(reste - pr[k], 0.0, 1.0)
        parts += np.array([reste.mean()] + [x.mean() for x in pr])
        a = np.clip(np.stack(m[:4], -1) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        b = np.zeros_like(a)
        b[..., 0] = np.clip(m[4] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        P.masque(f"T_Sol_{suf}_M1", "terrain_jeu", tex_dest, a, essais)
        P.masque(f"T_Sol_{suf}_M2", "terrain_jeu", tex_dest, b, essais)
        P.materiau_du_jeu(f"MI_Sol_{suf}", mat_dest, SOL_PARENT,
                          {"MasksA (T2d)": f"T_Sol_{suf}_M1", "MasksB (T2d)": f"T_Sol_{suf}_M2", "Texture": "T_Sol_Carte"},
                          scal, essais, reglages=reglages_du_sol())
        uv = np.clip(np.column_stack([i + 1.0 - xy_c[:, 0] / SOL_CELLULE_M, j + 1.0 - xy_c[:, 1] / SOL_CELLULE_M]), 0.0, 1.0)
        P.maillage(f"SM_{NOM}Sol_{suf}", "terrain_jeu", mesh_dest, p_c, n_c, uv, t_c, f"MI_Sol_{suf}", essais,
                   extra={"cellule_du_jeu": [i, j], "emprise_monde_m": [i * SOL_CELLULE_M, j * SOL_CELLULE_M,
                                                                        (i + 1) * SOL_CELLULE_M, (j + 1) * SOL_CELLULE_M]},
                   couleur_nulle=True)
    parts /= len(cellules)
    print(f"  liseré d'accotement : {n_lisere} pixels de masque recalculés d'après la distance exacte au bord")
    P.sol = {"mode": "jeu", "parent": SOL_PARENT, "cellule_m": SOL_CELLULE_M, "masque_px": SOL_MASQUE_PX,
             "placement": {k: pl.p[k] for k in ("theta_deg", "cx", "cz", "tx", "dy", "tz")},
             "carte": {"px": SOL_CARTE_PX, "cote_m": S, "centre_monde_m": centre.tolist(), **scal,
                       "clarte_avant": round(m_lum, 1), "contraste_avant": round(s_lum, 1), "gain": round(gain, 3)},
             "parts_moyennes": dict(zip(["paillis"] + meta["couches"], [round(float(x), 3) for x in parts]))}
    return {"cellules": len(cellules), "triangles_coupes": n_coupes, "triangles_source": int(len(tri)),
            "sommets_sous_la_chaussee": int(len(sous)), "sommets_abaisses_sous_la_chaussee": n_abaisses,
            "triangles": int(sum(len(c[3]) for c in cellules.values()))}


def troncon(pk):
    return int(math.floor((pk + 200.0) / TRONCON))


def par_troncon(P, pkf, meshes, prefixe, famille, dest_mesh, nom_mat, args, groupe_par_materiau=True):
    """Fusionne les maillages par (tronçon de 200 m, matériau) puis écrit un glb par groupe."""
    groupes = {}
    for m in meshes:
        c = m["pos"][m["idx"]].mean(1)
        k = np.array([troncon(p) for p in pkf(c)])
        for kk in np.unique(k):
            sel = k == kk
            cle = (int(kk), m["mat"]["nom"])
            groupes.setdefault(cle, []).append(sous_maillage(m["pos"], m["nrm"], m["uv"], m["idx"], sel))
    out = []
    for (kk, mat), parts in sorted(groupes.items()):
        pk0 = kk * TRONCON - 200.0
        pkr = (pk0, pk0 + TRONCON)
        essais = essais_par_pk(pkr)
        if not P.garde(essais) or (args.pk_min is not None and not recouvre(pkr, args.pk_min, args.pk_max)):
            continue
        pos = np.vstack([p[0] for p in parts])
        nrm = np.vstack([p[1] for p in parts])
        uv = np.vstack([p[2] if p[2] is not None else np.zeros((len(p[0]), 2)) for p in parts])
        off = np.cumsum([0] + [len(p[0]) for p in parts])
        tri = np.vstack([p[3] + off[i] for i, p in enumerate(parts)])
        suffixe = f"_{mat.capitalize()}" if groupe_par_materiau else ""
        nom = f"SM_{NOM}{prefixe}{suffixe}_{kk:02d}"
        # enrobé : son parent est l'asphalte de Bollène, dont les routes ont des sommets presque noirs (rouge 0 à 10,
        # vert et bleu toujours nuls) ; sans couleur, Unreal donnerait du blanc opaque
        couleur = None
        if not P.echantillon:
            if mat == "enrobe":
                couleur = (0, 0, 0, 0)
            elif mat == "marquage" and "MI_GC_Marquage" in MATIERES.get("materiaux", {}):
                # décalque de marquage du jeu : sa peinture est dépliée à 1,5 m par unité dans les deux sens (nos lignes
                # l'étaient à leur largeur en travers, au mètre en long) ; couleur de sommet blanche = peinture pleine
                uv = uv * np.array([0.12 / 1.5, 1.0 / 1.5])
                couleur = (255, 255, 255, 255)
            elif mat in MURS_DU_JEU:
                # dépliage ramené à celui des murs du jeu dont la matière est héritée, et leur couleur de sommet
                uv = uv * MURS_DU_JEU[mat]["uv"]
                couleur = MURS_DU_JEU[mat]["couleur"]
        P.maillage(nom, famille, dest_mesh, pos, nrm, uv, tri, nom_mat(mat), essais, pk=pkr,
                   extra={"troncon": kk}, couleur=couleur)
        out.append(nom)
    return out


def materiaux_modele(P, glbs, dest_tex, dest_mat, prefixe_mat):
    """Une texture et une variante par matériau des glb 11 / 12 (image intégrée, ou couleur unie 8 x 8)."""
    vus = {}
    for meshes in glbs:
        for m in meshes:
            mat = m["mat"]
            if mat["nom"] in vus:
                continue
            nom_mi = f"MI_GC_{prefixe_mat}{mat['nom'].capitalize()}"
            # matière héritée telle quelle d'un mur du jeu (matieres_du_jeu.json, clé herite_de) : ni image ni ORM à nous.
            # Essai de la treizième version (14/11/2026) : nos images de crépi, presque unies et sans relief, sortaient en
            # aplats « maquette » sur la variante modèle de M_Simple.
            r = MATIERES.get("materiaux", {}).get(nom_mi, {})
            if r.get("herite_de") and not P.echantillon:
                P.materiau_du_jeu(nom_mi, dest_mat, r["herite_de"], {}, {}, ["E3", "E4", "complet"],
                                  note="matière d'un mur du jeu, teintée (matieres_du_jeu.json)",
                                  reglages={k: r[k] for k in ("textures", "scalaires", "vecteurs") if r.get(k)})
                vus[mat["nom"]] = nom_mi
                continue
            nom_t = f"T_GC_{prefixe_mat}{mat['nom'].capitalize()}"
            if mat["image"] is not None:
                src = mat["image"]
                im = Image.open(src if isinstance(src, Path) else io.BytesIO(src)).convert("RGB")
            else:
                im = image_unie(lin_vers_srgb(mat["couleur"][:3]))
            P.texture(nom_t, "modele", dest_tex, im, ["E3", "E4", "complet"])
            r = int(round(255 * float(mat["rugosite"])))
            mt = int(round(255 * float(mat["metal"])))
            nom_orm = f"T_GC_ORM_R{r:03d}M{mt:03d}"
            if nom_orm not in P.vus:
                P.texture(nom_orm, "commun", f"{UE}/Shared/Textures", image_unie((255, r, mt)), ["E3", "E4", "complet"])
            P.materiau(nom_mi, dest_mat, {"couleur": nom_t, "orm": nom_orm}, ["E3", "E4", "complet"],
                       alternatif="/Game/Environments/RallyShared/Materials/M_AsphaltMaster_Adv"
                       if mat["nom"] == "enrobe" else None)
            vus[mat["nom"]] = nom_mi
    return vus


class Pentes:
    """Pente du relief (MNT LiDAR HD à 2 m jusqu'à 2,2 km de l'axe, puis RGE ALTI à 5 m) en un point Lambert-93, pour
    teinter les falaises."""

    def __init__(self):
        import rasterio
        from scipy import ndimage
        self.couches = []
        for nom, cle in (("mnt_lidarhd_2m.tif", "pente_2m_deg"), ("rgealti_5m.tif", "pente_5m_deg")):
            p = ROOT / "data" / "raw" / "lointain" / nom
            if not p.exists():
                continue
            with rasterio.open(p) as d:
                z, t, nd = d.read(1).astype(np.float32), d.transform, d.nodata
            ok = np.isfinite(z) & (z > -1000) & (z < 5000)
            if nd is not None:
                ok &= z != nd
            z = np.where(ok, z, 0.0).astype(np.float32)
            gl, gc = np.gradient(z, abs(t.e), t.a)
            pente = np.degrees(np.arctan(np.hypot(gl, gc))).astype(np.float32)
            ok = ndimage.binary_erosion(ok, iterations=2)
            pente[~ok] = 0.0                                                  # pas de fausse falaise au bord des données
            # part de cette couche : 1 loin de son bord (et de ses trous), 0 au bord, sur FALAISE["fondu_m"] ; la couche
            # suivante (plus grossière) complète, sans limite nette là où le relevé s'arrête
            if cle == "pente_5m_deg":
                part = ok.astype(np.float32)
            else:
                part = np.clip(ndimage.distance_transform_edt(np.pad(ok, 1))[1:-1, 1:-1] * abs(t.a) / FALAISE["fondu_m"],
                               0.0, 1.0).astype(np.float32)
            self.couches.append((pente, z, part, t, FALAISE[cle]))

    def roche(self, x, y):
        """Part de roche (0 à 1) et altitude en chaque point (tableaux Lambert-93 de même forme)."""
        from scipy import ndimage
        w, alt, reste = np.zeros(x.shape, np.float32), np.zeros(x.shape, np.float32), np.ones(x.shape, np.float32)
        for pente, z, part, t, (a, b) in self.couches:
            c, l = (x - t.c) / t.a - 0.5, (y - t.f) / t.e - 0.5
            ici = (reste > 0) & (c >= 0) & (l >= 0) & (c <= z.shape[1] - 1) & (l <= z.shape[0] - 1)
            if not ici.any():
                continue
            cl = np.vstack([l[ici], c[ici]])
            k = ndimage.map_coordinates(part, cl, order=1) * reste[ici]
            s = np.clip((ndimage.map_coordinates(pente, cl, order=1) - a) / (b - a), 0.0, 1.0)
            w[ici] += k * s * s * (3.0 - 2.0 * s)
            alt[ici] += k * ndimage.map_coordinates(z, cl, order=1)
            reste[ici] -= k
        alt = np.where(reste < 1.0, alt / np.maximum(1.0 - reste, 1e-6), 0.0).astype(np.float32)   # moyenne des couches lues
        return w, alt

    def degres(self, x, y):
        """Pente en degrés (relevé à 2 m là où il existe, RGE ALTI à 5 m ailleurs ; 0 hors données)."""
        from scipy import ndimage
        p, reste = np.zeros(x.shape, np.float32), np.ones(x.shape, np.float32)
        for pente, z, part, t, _ in self.couches:
            c, l = (x - t.c) / t.a - 0.5, (y - t.f) / t.e - 0.5
            ici = (reste > 0) & (c >= 0) & (l >= 0) & (c <= z.shape[1] - 1) & (l <= z.shape[0] - 1)
            if not ici.any():
                continue
            cl = np.vstack([l[ici], c[ici]])
            k = ndimage.map_coordinates(part, cl, order=1) * reste[ici]
            p[ici] += k * ndimage.map_coordinates(pente, cl, order=1)
            reste[ici] -= k
        return np.where(reste < 1.0, p / np.maximum(1.0 - reste, 1e-6), 0.0)


def teinte_falaises(im, m, ref, pentes, origine=None):
    """Image de la dalle lointaine `m` avec ses versants très raides teintés de calcaire ; part de l'image teintée.

    La position Lambert-93 de chaque pixel vient des sommets de la dalle (u vers l'est, v vers le sud, origine en
    haut à gauche de l'image : convention de 13_paysage_lointain.py)."""
    uv, g = m["uv"].astype(np.float64), m["pos"]
    X, Y = g[:, 0] + ref["x0"], ref["y0"] - g[:, 2]
    if np.ptp(uv[:, 0]) < 1e-6 or np.ptp(uv[:, 1]) < 1e-6:
        return im, 0.0
    ax, bx = np.polyfit(uv[:, 0], X, 1)
    ay, by = np.polyfit(uv[:, 1], Y, 1)
    W, H = im.size
    u, v = (np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H
    xx, yy = np.meshgrid(ax * u + bx, ay * v + by)
    w, alt = pentes.roche(xx, yy)
    if w.max() <= 0:
        return im, 0.0
    from scipy import ndimage
    r = FALAISE["elargir_m"] / max(abs(ax) / W, 1e-6)                     # en pixels de cette image
    if r >= 0.75:
        w = ndimage.gaussian_filter(ndimage.maximum_filter(w, size=2 * int(round(r)) + 1), max(r / 2.0, 0.6))
    if origine is not None:
        # Un versant raide mais boisé sur la photo n'est pas une falaise nue (relevé du test de la septième version,
        # PK 2280 : « bande claire horizontale à mi-pente » d'une colline qui n'est que forêt). La teinte de calcaire
        # ne vaut pleinement que là où la photo d'origine est claire.
        o = np.asarray(origine, np.float32) / 255.0
        clair = np.clip(((o @ np.array([0.30, 0.59, 0.11], np.float32)) - 0.34) / 0.22, 0.0, 1.0)
        w = w * (0.2 + 0.8 * ndimage.gaussian_filter(clair, max(r / 2.0, 0.8)))
    a = np.asarray(im, np.float32)
    # la roche n'est pas unie : grain tiré de l'image elle-même
    grain = 0.85 + 0.30 * (a.mean(2) / max(float(a.mean()), 1.0)).clip(0.5, 1.5) / 1.5
    # strates : bandes horizontales selon l'altitude, ondulées par le grain de l'image (une falaise calcaire est litée)
    grain = grain * (1.0 - FALAISE["strates"] * (0.5 + 0.5 * np.cos(2.0 * np.pi * alt / FALAISE["strates_m"] + 5.0 * grain)) ** 2)
    roche = np.array(FALAISE["couleur"], np.float32)[None, None, :] * grain[:, :, None]
    k = (FALAISE["taux"] * w)[:, :, None]
    return Image.fromarray(np.clip((1.0 - k) * a + k * roche + 0.5, 0, 255).astype(np.uint8), "RGB"), float((w > 0.5).mean())


# Relief lointain « vu de la route » (--lointain-rasant). La photo aérienne montre le sol entre les arbres, les pistes,
# les clairières ; ses forêts sont gris-bleu (43, 54, 56 à 72, 79, 72 en moyenne sur les 290 dalles). Depuis la route,
# à l'horizontale, on ne voit d'un versant boisé que les houppiers : vert sombre, sans pistes ni trouées. Constat du
# 13/11/2026 sur l'aperçu hors jeu (scripts/23_apercu_lointain.py, PK 3080) : massifs pâles et gris, rayés de pistes
# blanches, là où la reconnaissance montre des versants vert sombre. Traitement, le même pour toutes les dalles :
#   - végétation = pixels sombres ; couvert = part de végétation dans un rayon de 14 m ;
#   - là où le couvert domine, l'image prend la teinte des houppiers (vert de pinède), modulée par la clarté locale
#     de la végétation voisine : pistes et trouées disparaissent sous les arbres, les grandes ombres du relief restent ;
#   - champs, villages, rocher nu et mer gardent la photo.
RASANT = {"sombre": (0.50, 0.36), "couvert": (0.12, 0.42), "rayon_couvert_m": 14.0, "rayon_teinte_m": 7.0,
          "foret": (62, 82, 52), "clarte_de_reference": 0.30, "contraste": 0.6, "part_de_la_photo": 0.3, "detail": 0.7,
          "nu_clair": (0.48, 0.72), "nu_taux": 0.75, "garrigue": (112, 122, 96),
          # Relevé du test de la septième version : versants « beiges et nus », collines « lisses, comme tondues ». Le couvert
          # gagne donc dès qu'un huitième du sol est boisé (un bois clair vu de côté est une masse d'arbres), la garrigue est
          # plus sombre, et la forêt reçoit un moucheté de houppiers (amplitude, taille en mètres) au lieu d'un aplat.
          # Depuis le 14/11/2026 : amplitude 0,12 au lieu de 0,22, bruit à plusieurs échelles (facteur de taille, poids).
          "houppiers": (0.12, 3.2), "houppiers_echelles": ((1.0, 0.5), (2.5, 0.35), (8.0, 0.25))}


def vue_rasante(im, m_par_px):
    from scipy import ndimage
    a = np.asarray(im, np.float32) / 255.0
    poids = np.array([0.30, 0.59, 0.11], np.float32)
    lum = a @ poids
    s0, s1 = RASANT["sombre"]
    veg = np.clip((s0 - lum) / (s0 - s1), 0.0, 1.0)
    veg *= np.clip(1.0 - (a[:, :, 2] - a[:, :, 1] - 0.03) / 0.05, 0.0, 1.0)          # l'eau (bleu franc) n'est pas de la forêt
    sig_c, sig_t = RASANT["rayon_couvert_m"] / m_par_px / 2.0, RASANT["rayon_teinte_m"] / m_par_px / 2.0
    couvert = ndimage.gaussian_filter(veg, sig_c, mode="nearest") if sig_c >= 0.5 else veg
    if sig_t >= 0.5:
        lum_veg = ndimage.gaussian_filter(lum * veg, sig_t, mode="nearest") / np.maximum(ndimage.gaussian_filter(veg, sig_t, mode="nearest"), 1e-3)
        teinte_veg = np.stack([ndimage.gaussian_filter(a[:, :, c] * veg, sig_t, mode="nearest") for c in range(3)], 2) \
            / np.maximum(ndimage.gaussian_filter(veg, sig_t, mode="nearest"), 1e-3)[:, :, None]
        detail = lum - ndimage.gaussian_filter(lum, sig_t, mode="nearest")
    else:
        lum_veg, teinte_veg, detail = np.minimum(lum, s0), a, np.zeros_like(lum)
    c0, c1 = RASANT["couvert"]
    w = np.clip((couvert - c0) / (c1 - c0), 0.0, 1.0)
    w = (w * w * (3 - 2 * w))[:, :, None]
    foret = np.array(RASANT["foret"], np.float32) / 255.0
    rel = np.clip(lum_veg / RASANT["clarte_de_reference"], 0.25, 2.2) ** RASANT["contraste"]
    photo = teinte_veg / np.maximum(teinte_veg @ poids, 1e-3)[:, :, None] * float(foret @ poids)     # teinte de la photo, clarté de la pinède
    canopee = ((1.0 - RASANT["part_de_la_photo"]) * foret[None, None, :] + RASANT["part_de_la_photo"] * photo) * rel[:, :, None]
    canopee *= (1.0 + RASANT["detail"] * np.clip(detail, -0.12, 0.12) / np.maximum(lum_veg, 0.08))[:, :, None]
    # Moucheté de houppiers. Captures du directeur du 14/11/2026 (onzième version) : colline « en camouflage », taches
    # régulières. Un bruit d'une seule taille, posé à au moins 0,6 pixel sur des dalles de 4 à 12 m par pixel, faisait des
    # taches de 5 à 15 m toutes pareilles. Depuis : plusieurs échelles (de la taille d'un houppier à huit fois plus),
    # chacune seulement si elle couvre au moins un pixel et demi (sinon elle est omise, pas grossie), et une amplitude
    # réduite quand la dalle a moins d'un pixel pour 2 m (proportionnelle à 2 m / taille du pixel).
    amp_h, taille_h = RASANT["houppiers"]
    tirage = np.random.default_rng(SEED + a.shape[0] * 31 + int(m_par_px * 1000))
    moucheté = np.zeros(lum.shape, np.float32)
    for facteur, poids_o in RASANT["houppiers_echelles"]:
        sigma = taille_h * facteur / m_par_px / 2.0
        if sigma < 0.75:
            continue
        o = ndimage.gaussian_filter(tirage.normal(0.0, 1.0, lum.shape).astype(np.float32), sigma, mode="wrap")
        moucheté += poids_o * o / max(float(o.std()), 1e-6)
    amp_h = amp_h * min(1.0, 2.0 / max(m_par_px, 1e-3))
    canopee = canopee * (1.0 + amp_h * np.clip(moucheté, -1.5, 1.5))[:, :, None]
    out = a * (1.0 - w) + canopee * w
    # Rocher nu et pierraille vus du ciel : presque blancs sur la photo. Depuis la route, ces plateaux et ces crêtes sont
    # une garrigue gris-vert piquée de blanc ; rendus tels quels ils faisaient des sommets « enneigés » et des taches pâles
    # (relevé du sixième essai, PK 1040, 1600, 2080, 2800). Les pixels très clairs et peu colorés sont ramenés vers la
    # teinte de la garrigue ; les vraies falaises sont reteintées ensuite, d'après la pente (teinte_falaises).
    sat = (a.max(2) - a.min(2)) / np.maximum(a.max(2), 1e-3)
    nu = np.clip((lum - RASANT["nu_clair"][0]) / (RASANT["nu_clair"][1] - RASANT["nu_clair"][0]), 0.0, 1.0) * np.clip(1.0 - sat / 0.22, 0.0, 1.0)
    k = (RASANT["nu_taux"] * nu * (1.0 - w[:, :, 0]))[:, :, None]
    garrigue = np.array(RASANT["garrigue"], np.float32) / 255.0
    out = out * (1.0 - k) + (garrigue[None, None, :] * (0.85 + 0.5 * np.clip(detail, -0.15, 0.3))[:, :, None]) * k
    return Image.fromarray(np.clip(255.0 * out + 0.5, 0, 255).astype(np.uint8), "RGB")


# Falaises rompues (--falaises-rompues). Essai en jeu du 14/11/2026 (septième version) : « les reliefs lointains restent à
# retravailler pour avoir une impression moins géométrique ». Les faces raides habillées de roche étaient les grands
# triangles plans du relief lointain (10 à 20 m de côté), à facettes franches : des pans de verre. Chaque triangle est
# maintenant recoupé en 16, ses sommets intérieurs poussés le long de la normale par un bruit à deux échelles (ressauts
# de quelques mètres, grain d'un mètre), et les normales sont lissées. Le bord de la zone raide ne bouge pas : il reste
# cousu au reste du relief.
ROMPRE = {"coupes": 4, "bord_m": 1.5, "ressaut_m": (2.2, 9.0), "grain_m": (0.6, 2.2), "part_de_face": 0.35}


def rompre_falaise(tri3, nf, coupes=None):
    """tri3 : (n, 3, 3) sommets des triangles raides (glTF du projet, m) ; nf : (n, 3) normales de face ; coupes : par côté
    (ROMPRE["coupes"] par défaut). Renvoie (sommets (m, 3) par triplets, normales (m, 3))."""
    n = int(coupes or ROMPRE["coupes"])
    cle = lambda p: np.round(p * 100.0).astype(np.int64)                       # noqa: E731 : sommets confondus au centimètre
    # normales lissées aux sommets d'origine, et arêtes du bord de la zone raide (portées par un seul triangle)
    k3 = cle(tri3.reshape(-1, 3))
    _, inv = np.unique(k3, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    somme = np.zeros((inv.max() + 1, 3))
    np.add.at(somme, inv, np.repeat(nf, 3, axis=0))
    nv = (somme / np.maximum(np.linalg.norm(somme, axis=1, keepdims=True), 1e-9))[inv].reshape(-1, 3, 3)
    iv = inv.reshape(-1, 3)
    aretes = np.sort(np.concatenate([iv[:, [0, 1]], iv[:, [1, 2]], iv[:, [2, 0]]]), axis=1)
    a_u, a_inv, a_nb = np.unique(aretes, axis=0, return_inverse=True, return_counts=True)
    seule = (a_nb[a_inv.reshape(-1)] == 1).reshape(3, -1).T                    # (triangle, arête 01 / 12 / 20)
    bouts = np.concatenate([tri3[:, [0, 1]], tri3[:, [1, 2]], tri3[:, [2, 0]]])[seule.T.reshape(-1)]
    if len(bouts):
        t = np.linspace(0.0, 1.0, 9)[None, :, None]
        bord = cKDTree((bouts[:, 0][:, None, :] * (1 - t) + bouts[:, 1][:, None, :] * t).reshape(-1, 3))
    # recoupe régulière en coordonnées barycentriques
    ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
    rang = {q: r for r, q in enumerate(ij)}
    b = np.array([[i, j, n - i - j] for i, j in ij], float) / n               # (points, 3)
    faces = []
    for i in range(n):
        for j in range(n - i):
            faces.append((rang[(i, j)], rang[(i + 1, j)], rang[(i, j + 1)]))
            if i + j < n - 1:
                faces.append((rang[(i + 1, j)], rang[(i + 1, j + 1)], rang[(i, j + 1)]))
    faces = np.array(faces)
    pts = np.einsum("pk,tkc->tpc", b, tri3)                                   # (triangles, points, 3)
    nrm = np.einsum("pk,tkc->tpc", b, nv)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-9)
    q = pts.reshape(-1, 3)
    d_bord = bord.query(q)[0] if len(bouts) else np.full(len(q), 1e3)
    w = np.clip(d_bord / ROMPRE["bord_m"], 0.0, 1.0)
    w = w * w * (3 - 2 * w)
    (a1, l1), (a2, l2) = ROMPRE["ressaut_m"], ROMPRE["grain_m"]
    # bruit fonction de la seule position : deux triangles voisins donnent le même déplacement à leurs sommets communs
    dep = a1 * _fbm((q[:, 0] + 0.6 * q[:, 1]) / l1, (q[:, 2] - 0.4 * q[:, 1]) / l1, 61, 3) \
        + a2 * _fbm((q[:, 0] - 0.3 * q[:, 1]) / l2, (q[:, 2] + 0.7 * q[:, 1]) / l2, 67, 2)
    q = q + nrm.reshape(-1, 3) * (dep * w)[:, None]
    pts = q.reshape(pts.shape)
    # triangles et normales : lissées par sommet (moyenne des faces autour), avec une part de la normale de face
    tri_p = pts[:, faces]                                                     # (triangles, faces, 3, 3)
    sortie = tri_p.reshape(-1, 3, 3)
    fnn = np.cross(sortie[:, 1] - sortie[:, 0], sortie[:, 2] - sortie[:, 0])
    ref_n = np.repeat(nf, len(faces), axis=0)
    envers = np.einsum("ij,ij->i", fnn, ref_n) < 0
    sortie[envers] = sortie[envers][:, [0, 2, 1]]
    fnn[envers] *= -1.0
    fnn /= np.maximum(np.linalg.norm(fnn, axis=1, keepdims=True), 1e-12)
    ks = cle(sortie.reshape(-1, 3))
    _, inv_s = np.unique(ks, axis=0, return_inverse=True)
    inv_s = inv_s.reshape(-1)
    som = np.zeros((inv_s.max() + 1, 3))
    np.add.at(som, inv_s, np.repeat(fnn, 3, axis=0))
    nvs = som[inv_s]
    nvs /= np.maximum(np.linalg.norm(nvs, axis=1, keepdims=True), 1e-9)
    out_n = (1.0 - ROMPRE["part_de_face"]) * nvs + ROMPRE["part_de_face"] * np.repeat(fnn, 3, axis=0)
    out_n /= np.maximum(np.linalg.norm(out_n, axis=1, keepdims=True), 1e-9)
    return sortie.reshape(-1, 3), out_n


def lointain(P, ref, args, pkf):
    """Anneau lointain : un maillage par dalle de 13 (1 km près, 5 km loin), ses images JPEG telles quelles.

    Normales adoucies (--lointain-aplat) : la photo aérienne porte déjà l'ombre du relief ; éclairé en plus par le
    soleil du jeu, un versant à l'ombre devenait très sombre (vu en jeu le 12/11/2026, massif du km 3,9). Les normales
    sont donc ramenées vers la verticale, de 0 % à moins de LOIN_APLAT_DE m de la route (continuité avec notre
    terrain) jusqu'au taux demandé au-delà de LOIN_APLAT_A m. La forme du relief ne change pas."""
    src = MOD / "apercu" / "lointain.glb" if P.echantillon else MOD / "lointain.glb"   # échantillon : version légère
    ms = lire_glb(src)
    centre_e4 = None
    n = 0
    pentes = Pentes() if not P.echantillon and args.falaises else None
    teintees = []
    n_falaises = [0, 0, 0]
    for m in ms:
        _, taille, kx, ky = m["nom"].split("_")
        kx, ky = int(kx), int(ky)
        L = "" if taille == "1km" else "L"
        i, j = (kx - LOIN0[0]) // 1000, (ky - LOIN0[1]) // 1000      # km depuis le coin sud-ouest de l'anneau
        suf = f"{i}_{j}"
        g = m["pos"]
        if centre_e4 is None:
            centre_e4 = P._centre_e4
        dmin = float(np.min(np.hypot(g[:, 0] - centre_e4[0], g[:, 2] - centre_e4[2])))
        essais = (["E4"] if taille == "1km" and dmin < 1500 else []) + ["complet"]
        if not P.garde(essais):
            continue
        nom_t, nom_mi, nom_sm = f"T_FarRing{L}_{suf}", f"MI_FarRing{L}_{suf}", f"SM_{NOM}FarRing{L}_{suf}"
        im = Image.open(io.BytesIO(m["mat"]["image"])).convert("RGB")
        im0 = im
        if not P.echantillon and args.lointain_rasant:
            im = vue_rasante(im, float(np.ptp(g[:, 0])) / im.width)
        elif not P.echantillon and args.lointain_clarte:
            # même courbe pour toutes les dalles, pour ne pas créer de marche entre voisines : les forêts vues du ciel
            # sont très sombres sur la photo (66 sur 255 pour le massif au sud), et bleu ardoise une fois dans le jeu
            a = np.asarray(im, np.float32) / 255.0
            im = Image.fromarray(np.clip(255.0 * LOIN_GAIN * a ** LOIN_GAMMA + 0.5, 0, 255).astype(np.uint8), "RGB")
        if pentes is not None:
            im, part = teinte_falaises(im, m, ref, pentes, origine=im0)
            if part > 0:
                teintees.append((part, nom_t))
        P.texture(nom_t, "lointain", f"{UE}/FarRing/Textures", im, essais, adressage="Clamp",
                  px_max=256 if P.echantillon else None, qualite=90)
        if "T_GC_ORM_Lointain" not in P.vus:
            P.texture("T_GC_ORM_Lointain", "commun", f"{UE}/Shared/Textures", image_unie((255, 255, 0)), ["E4", "complet"])
        P.materiau(nom_mi, f"{UE}/FarRing/Materials", {"couleur": nom_t, "orm": "T_GC_ORM_Lointain"}, essais,
                   note="anneau lointain : sans ombre portée ; pas de relief")
        nrm = m["nrm"]
        aplat = 0.0 if P.echantillon else float(args.lointain_aplat)
        if aplat > 0:
            d = pkf.t.query(g[:, [0, 2]])[0]
            t = np.clip((d - LOIN_APLAT_DE) / (LOIN_APLAT_A - LOIN_APLAT_DE), 0.0, 1.0)
            k = (aplat * t * t * (3.0 - 2.0 * t))[:, None]
            nrm = (1.0 - k) * nrm + k * np.array([0.0, 1.0, 0.0])
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        tri_dalle = m["idx"]
        if not P.echantillon and args.falaises_roche:
            # Falaises des versants (demande du directeur, 13/11/2026 : « affiner les parois rocheuses, surtout lointaines »).
            # Sur une face très raide, la photo aérienne n'apporte que quelques pixels étirés. À moins de
            # FALAISE_ROCHE["a_m"] de la route, ces faces quittent la dalle et forment un maillage à part, habillé de la
            # roche du jeu (texture répétée et relief), dépliée selon l'horizontale et la hauteur.
            p3 = g[tri_dalle]
            fn = np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0])
            fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
            fn[fn[:, 1] < 0] *= -1.0
            cen = p3.mean(1)
            d_tri = pkf.t.query(cen[:, [0, 2]])[0]
            raide = (fn[:, 1] < math.cos(math.radians(FALAISE_ROCHE["pente_deg"]))) & (d_tri < FALAISE_ROCHE["a_m"])
            # Bas des falaises en dents de scie (captures du directeur, 14/11/2026) : la limite suivait les marches de la
            # grille des triangles raides. La roche gagne les triangles voisins moyennement raides (éboulis au pied et
            # rebord au sommet), FALAISE_ROCHE["anneaux"] fois de proche en proche : le contour suit alors la pente
            # réelle du pied de la paroi. Ces triangles quittent la dalle comme les autres : ni trou ni recouvrement.
            if raide.any():
                moyen = (fn[:, 1] < math.cos(math.radians(FALAISE_ROCHE["pente_bord_deg"]))) & (d_tri < FALAISE_ROCHE["a_m"])
                for _ in range(FALAISE_ROCHE["anneaux"]):
                    touche = np.zeros(len(g), bool)
                    touche[tri_dalle[raide].ravel()] = True
                    raide |= moyen & touche[tri_dalle].any(1)
            if raide.sum() >= 4:
                materiau_roche(P)
                pr = p3[raide].reshape(-1, 3)
                nf = fn[raide]
                if args.falaises_rompues:
                    # recoupe selon la taille de chaque face et sa distance : un appel par nombre de coupes ; entre deux
                    # groupes, l'arête commune est un bord pour chacun, donc fixe et droite : pas de fente
                    t3, dr = p3[raide], d_tri[raide]
                    cote = np.max([np.linalg.norm(t3[:, i] - t3[:, (i + 1) % 3], axis=1) for i in range(3)], axis=0)
                    morceau = FALAISE_ROCHE["coupe_m"] + dr / FALAISE_ROCHE["coupe_par_m"]
                    nc = np.clip(np.ceil(cote / morceau), 1, ROMPRE["coupes"]).astype(int)
                    parts = [rompre_falaise(t3[nc == c], nf[nc == c], coupes=c) for c in np.unique(nc)]
                    pr, nrm_r = np.vstack([q[0] for q in parts]), np.vstack([q[1] for q in parts])
                    nf = None
                if nf is None:                                                    # falaise rompue : normales par sommet
                    nrm_f = nrm_r.reshape(-1, 3, 3).mean(1)
                    selon_x = np.abs(nrm_f[:, 0]) >= np.abs(nrm_f[:, 2])
                else:
                    nrm_r = np.repeat(nf, 3, axis=0)
                    selon_x = np.abs(nf[:, 0]) >= np.abs(nf[:, 2])                # face tournée vers l'est ou l'ouest : dépliée le long du nord-sud
                # dépliage large (FALAISE_ROCHE["uv_m"], pas celui des parois du bord de route) : à 1 ou 2 km, un motif
                # de 2,5 m se fond en un aplat lisse ; à 17 m, bancs et fissures de la texture se lisent de loin
                u = np.where(np.repeat(selon_x, 3), pr[:, 2], pr[:, 0]) / FALAISE_ROCHE["uv_m"]
                uvr = np.column_stack([u, -pr[:, 1] / FALAISE_ROCHE["uv_m"]])
                usure = np.clip(0.30 + 0.40 * _fbm(pr[:, 0] / 6.0 + pr[:, 2] / 9.0, pr[:, 1] / 3.0, 41, 3), 0.0, 0.62)
                coul = np.column_stack([(255 * usure).astype(np.uint8), np.zeros(len(pr), np.uint8), np.full(len(pr), 255, np.uint8),
                                        np.full(len(pr), 255, np.uint8)])
                P.maillage(f"SM_{NOM}Cliff{L}_{suf}", "falaises", f"{UE}/FarRing/Meshes", pr, nrm_r, uvr,
                           np.arange(len(pr)).reshape(-1, 3), "MI_GC_Roche", essais, couleurs=coul,
                           extra={"triangles_raides": int(raide.sum()), "pente_min_deg": FALAISE_ROCHE["pente_deg"],
                                  "rompue": bool(args.falaises_rompues), "triangles_rendus": int(len(pr) // 3)})
                tri_dalle = tri_dalle[~raide]
                n_falaises[0] += 1
                n_falaises[1] += int(raide.sum())
                n_falaises[2] += int(len(pr) // 3)
        P.maillage(nom_sm, "lointain", f"{UE}/FarRing/Meshes", m["pos"], nrm, m["uv"], tri_dalle, nom_mi, essais,
                   extra={"distance_min_e4_m": round(dmin), "source": f"{src.relative_to(ROOT).as_posix()}#{m['nom']}",
                          **({"normales_adoucies": aplat} if aplat > 0 else {})})
        n += 1
    if n_falaises[0]:
        print(f"  falaises des versants : {n_falaises[1]} faces raides habillées de roche, en {n_falaises[0]} maillages, "
              f"{n_falaises[2]} triangles rendus")
    if teintees:
        print(f"  falaises : {len(teintees)} images lointaines teintées ; les plus rocheuses : "
              + ", ".join(f"{t} {100 * p:.0f} %" for p, t in sorted(teintees, reverse=True)[:4]))
    return n


def mire_relief(P):
    """Normal map d'un dôme (256 px), dans la convention du paquet (DirectX) : la moitié HAUTE de l'image est
    violacée (vert faible), la moitié BASSE verdâtre ; la moitié droite plus rouge que la gauche. Posée sur un
    plan éclairé, elle doit paraître BOMBÉE ; si elle paraît creusée de haut en bas, le canal vert est inversé."""
    n = 256
    y, x = np.mgrid[0:n, 0:n] + 0.5
    u, v = (x - n / 2) / (n * 0.4), (n / 2 - y) / (n * 0.4)              # v > 0 : haut de l'image (nord)
    r2 = u * u + v * v
    dome = r2 < 1
    nx, ny = np.where(dome, u, 0.0), np.where(dome, v, 0.0)
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.05, 1))
    a = np.clip((np.dstack([nx, ny, nz]) * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)   # OpenGL (Y+)
    P.texture("T_GC_MireRelief", "mire", f"{EDITEUR}/Mire", Image.fromarray(releve_vert(a)), ["E3", "E4", "complet"],
              relief=True)


def mire(P):
    """Trois barres le long des axes du FICHIER glb (4 m en X, 2 m en Y, 1 m en Z), à importer d'abord :
    leurs bornes après import donnent la correspondance d'axes de l'importeur (construire_niveau.py --mire)."""
    for axe, L in (("X", 4.0), ("Y", 2.0), ("Z", 1.0)):
        k = "XYZ".index(axe)
        lo = np.full(3, -0.05)
        hi = np.full(3, 0.05)
        lo[k], hi[k] = 0.0, L
        c = np.array([[lo[0], lo[1], lo[2]], [hi[0], lo[1], lo[2]], [hi[0], hi[1], lo[2]], [lo[0], hi[1], lo[2]],
                      [lo[0], lo[1], hi[2]], [hi[0], lo[1], hi[2]], [hi[0], hi[1], hi[2]], [lo[0], hi[1], hi[2]]])
        tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                        [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
        nrm = c - c.mean(0)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        nom = f"SM_GC_MireAxe{axe}"
        fichier = Path("maillages") / "mire" / f"{nom}.glb"
        ecrire_glb(P.sortie / fichier, nom, "MI_GC_Mire", c, nrm, None, tri)
        P.ajoute({"type": "StaticMesh", "nom": nom, "fichier": fichier.as_posix(), "destination": f"{EDITEUR}/Mire",
                  "chemin_ue": f"{EDITEUR}/Mire/{nom}", "section_materiau": "MI_GC_Mire", "materiau": None,
                  "import": IMPORT_MAILLAGE, "acteur": None, "mire": {"axe_fichier": axe, "longueur_m": L},
                  "essais": ["E3", "E4", "complet"]})


# --- instances --------------------------------------------------------------------------------------------
class Sol:
    """Altitude du terrain de terrain_sol.glb en un point (interpolation dans ses triangles) : les arbres
    sont posés sur le maillage importé, pas sur le MNT brut."""

    def __init__(self, fichier="terrain_sol.glb", garder=None):
        """`garder(centres xz des triangles)` : masque des triangles à retenir (relief lointain : ceux proches de la route)."""
        ms = lire_glb(MOD / fichier)
        self.T = np.vstack([m["pos"][m["idx"]] for m in ms])           # (n, 3 sommets, xyz glTF)
        br = bord_relief() if fichier == "terrain_sol.glb" else None
        if br is not None:              # terrain visible abaissé au bord de l'enrobé, comme dans terrain_jeu (BORD_RELIEF)
            pos = np.vstack([m["pos"] for m in ms]).astype(np.float64)
            dec = np.cumsum([0] + [len(m["pos"]) for m in ms[:-1]])
            pos, tri, _ = br.affiner(pos, np.vstack([m["idx"] + d for m, d in zip(ms, dec)]))
            pos[:, 1] -= br.abaissement_gltf(pos)
            self.T = pos[tri]
        pr = pied_de_roche() if fichier == "terrain_sol.glb" else None
        if pr is not None:              # terrain visible dégagé au pied des parois de roche du jeu (PIED_ROCHE)
            if br is None:
                pos = np.vstack([m["pos"] for m in ms]).astype(np.float64)
                dec = np.cumsum([0] + [len(m["pos"]) for m in ms[:-1]])
                tri = np.vstack([m["idx"].reshape(-1, 3) + d for m, d in zip(ms, dec)])
            pos, tri, _, _ = pr.appliquer(pos, tri)
            self.T = pos[tri]
        if garder is not None:
            self.T = self.T[garder(self.T[:, :, [0, 2]].mean(1))]
        self.arbre = cKDTree(self.T[:, :, [0, 2]].mean(1))

    @classmethod
    def de_maillages(cls, ms):
        """Même interpolation sur des maillages déjà lus (lire_glb) : enrobé, marquage."""
        s = cls.__new__(cls)
        s.T = np.vstack([m["pos"][m["idx"]] for m in ms])
        s.arbre = cKDTree(s.T[:, :, [0, 2]].mean(1))
        return s

    def __call__(self, gx, gz, k=16):
        """Altitude interpolée dans le triangle qui contient (gx, gz) ; NaN hors terrain."""
        q = np.column_stack([gx, gz])
        _, cand = self.arbre.query(q, k=k)
        z = np.full(len(q), np.nan)
        reste = np.ones(len(q), bool)
        for j in range(k):
            t = self.T[cand[:, j]]
            a, b, c = t[:, 0, [0, 2]], t[:, 1, [0, 2]], t[:, 2, [0, 2]]
            v0, v1, v2 = b - a, c - a, q - a
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
            ok = np.abs(den) > 1e-12
            den = np.where(ok, den, 1)
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
            v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            dedans = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & reste
            zz = t[:, 0, 1] + u * (t[:, 1, 1] - t[:, 0, 1]) + v * (t[:, 2, 1] - t[:, 0, 1])
            z[dedans] = zz[dedans]
            reste &= ~dedans
        return z


# Arbres des versants proches (--arbres-lointains) : le semis relevé s'arrête à 135 m de l'axe ; au-delà le relief
# lointain n'est qu'une surface peinte, jugée plate et floue en jeu le 13/11/2026. Des arbres du jeu y sont plantés
# jusqu'à ARBRES_LOIN["a_m"], là où le relevé de hauteur de végétation de l'IGN montre de la forêt. Ils sont posés au
# sol : la surface lointaine passe à hauteur de houppier, seules leurs cimes en sortent, ce qui donne aux crêtes une
# silhouette d'arbres. Positions tirées au sort (graine fixe) : un habillage, pas un relevé. Aucune collision.
# Depuis l'essai du 13/11/2026 (quatrième version, « tas de sable avec une photo de dessus ») : la surface lointaine
# reste au niveau du sol jusqu'à 450 m (13_paysage_lointain.py), et les arbres y sont plantés ENTIERS, à la densité du
# relevé laser près de la route (un peu plus de 200 par hectare), puis moins serrés jusqu'à 650 m, où la surface monte
# à hauteur de cime. Des buissons couvrent la garrigue (végétation de 0,5 à 3 m), que rien ne rendait.
# Relevé du test de la septième version (14/11/2026, PK 1480, 2280, 920) : « versant nu semé de petites boules sombres
# identiques et espacées pareil », « rangée de petits arbres identiques sur la crête », bande verte qui s'arrête en ligne
# droite. Depuis : semis plus serré, hauteurs et largeurs de houppier variées (l'import choisit le maillage du jeu
# d'après elles : quinze pins différents au lieu d'un seul), et une frange au-delà de a_m où les arbres se raréfient
# par plaques au lieu de s'arrêter net (distance de fin, pas).
ARBRES_LOIN = {"de_m": 135.0, "a_m": 650.0, "bandes": [(300.0, 4.4), (450.0, 5.5), (650.0, 7.0)], "frange": (880.0, 9.0),
               "mnh_min_m": 3.0, "part_pin": 0.65, "pente_max_deg": 40.0,
               "hauteur_m": (4.0, 20.0), "disparition_cm": [95000, 130000],
               "pin": ("Foliage/Trees/AleppoPine", "SM_AleppoPine04", "pin d'Alep"),
               "feuillu": ("Foliage/Trees/Boxthorn", "SM_Boxthorn02", "chêne vert"),
               "buissons": {"a_m": 380.0, "pas_m": 3.6, "mnh_m": (0.5, 3.0), "hauteur_m": (0.6, 2.4), "disparition_cm": [36000, 46000]}}


def arbres_lointains(ref):
    """Lignes au format de data/processed/arbres.csv pour les versants entre le semis relevé et ARBRES_LOIN["a_m"]."""
    import rasterio
    f_mnh, f_alt = ROOT / "data" / "raw" / "lointain" / "mnh_5m.tif", ROOT / "data" / "raw" / "lointain" / "rgealti_5m.tif"
    if not (f_mnh.exists() and f_alt.exists()):
        return []
    with open(OUT / "chaussee_precise.csv", encoding="utf-8") as h:
        axe = np.array([[float(r["x_axe"]), float(r["y_axe"])] for r in csv.DictReader(h)])
    rng = np.random.default_rng(SEED + 31)
    arbre_axe = cKDTree(axe[::3])
    pentes = Pentes()
    pentes = pentes if pentes.couches else None
    ecartes = [0]

    def semis(de, a, pas):
        """Points d'une grille tirée au sort, entre `de` et `a` mètres de l'axe : x, y, distance, hauteur de végétation, sol."""
        xs = np.arange(axe[:, 0].min() - a, axe[:, 0].max() + a, pas)
        ys = np.arange(axe[:, 1].min() - a, axe[:, 1].max() + a, pas)
        X, Y = np.meshgrid(xs, ys)
        X = (X + rng.uniform(-0.45, 0.45, X.shape) * pas).ravel()
        Y = (Y + rng.uniform(-0.45, 0.45, Y.shape) * pas).ravel()
        d, _ = arbre_axe.query(np.column_stack([X, Y]))
        sel = (d >= de) & (d < a)
        X, Y, d = X[sel], Y[sel], d[sel]
        out = []
        for fichier in (f_mnh, f_alt):
            with rasterio.open(fichier) as src:
                v = np.array([q[0] for q in src.sample(np.column_stack([X, Y]))], float)
                out.append(np.where((v == src.nodata) | (v < -1000), np.nan, v))
        ok = np.isfinite(out[0]) & np.isfinite(out[1])
        # pas d'arbre ni de buisson sur une paroi (captures du directeur du 14/11/2026 : arbres plantés sur les faces de
        # roche) : le MNH à 5 m déborde des bois voisins sur la falaise ; la pente du relevé à 2 m l'écarte
        if pentes is not None:
            raide = pentes.degres(X, Y) > ARBRES_LOIN["pente_max_deg"]
            ecartes[0] += int((ok & raide).sum())
            ok &= ~raide
        return X[ok], Y[ok], d[ok], out[0][ok], out[1][ok]

    rows, n_pins = [], 0
    de = ARBRES_LOIN["de_m"]
    fr_a, fr_pas = ARBRES_LOIN["frange"]
    for a, pas in list(ARBRES_LOIN["bandes"]) + [(fr_a, fr_pas)]:
        X, Y, d, mnh, alt = semis(de, a, pas)
        ok = mnh >= ARBRES_LOIN["mnh_min_m"]
        if a == fr_a:                                   # frange : de moins en moins d'arbres, par plaques
            t_ = (d - ARBRES_LOIN["a_m"]) / (fr_a - ARBRES_LOIN["a_m"])
            plaque = 0.5 + 0.5 * _fbm(X / 70.0, Y / 70.0, 83, 3)
            ok &= rng.random(len(X)) < np.clip((1.0 - t_) * (0.35 + 1.1 * plaque), 0.0, 1.0)
        X, Y, d, mnh, alt = X[ok], Y[ok], d[ok], mnh[ok], alt[ok]
        haut = np.clip(mnh * rng.uniform(0.7, 1.2, len(X)), *ARBRES_LOIN["hauteur_m"])
        larg = rng.uniform(0.45, 1.0, len(X))            # largeur du houppier rapportée à la hauteur
        pin = rng.random(len(X)) < ARBRES_LOIN["part_pin"]
        n_pins += int(pin.sum())
        for i in range(len(X)):
            fam, elt, ess = ARBRES_LOIN["pin" if pin[i] else "feuillu"]
            rows.append({"x_l93": f"{X[i]:.2f}", "y_l93": f"{Y[i]:.2f}", "z_sol_m": f"{alt[i]:.2f}", "hauteur_m": f"{haut[i]:.1f}",
                         "diametre_houppier_m": f"{larg[i] * haut[i]:.1f}", "essence": ess, "famille_jeu": fam, "element_jeu_propose": elt,
                         "regle_essence": "versant lointain", "dist_axe_m": f"{d[i]:.1f}", "pk_m": "", "cote": "", "detection": "tirage"})
        de = a
    b = ARBRES_LOIN["buissons"]
    X, Y, d, mnh, alt = semis(ARBRES_LOIN["de_m"], b["a_m"], b["pas_m"])
    ok = (mnh >= b["mnh_m"][0]) & (mnh < b["mnh_m"][1])
    X, Y, d, mnh, alt = X[ok], Y[ok], d[ok], mnh[ok], alt[ok]
    haut = np.clip(mnh * rng.uniform(0.8, 1.2, len(X)), *b["hauteur_m"])
    buissons = [{"x_l93": f"{X[i]:.2f}", "y_l93": f"{Y[i]:.2f}", "z_sol_m": f"{alt[i]:.2f}", "hauteur_m": f"{haut[i]:.2f}",
                 "diametre_m": f"{1.1 * haut[i]:.2f}", "famille_jeu": "", "element_jeu_propose": "", "dist_axe_m": f"{d[i]:.1f}", "pk_m": ""}
                for i in range(len(X))]
    print(f"  versants : {len(rows)} arbres entre {ARBRES_LOIN['de_m']:.0f} et {ARBRES_LOIN['a_m']:.0f} m de l'axe ({n_pins} pins), "
          f"{len(buissons)} buissons de garrigue jusqu'à {b['a_m']:.0f} m ; {ecartes[0]} places écartées sur les pentes de plus de "
          f"{ARBRES_LOIN['pente_max_deg']:.0f} degrés")
    return rows, buissons


# Sous-bois de bord de route (--sous-bois) : vu sur les paires jeu / reconnaissance du 13/11/2026, la route réelle court
# entre deux murs de végétation de 2 à 5 m (chênes verts, arbustes), alors que le semis relevé ne compte que les grands
# arbres (1 800 à moins de 10 m de l'axe) et des buissons de moins de 2 m. De petits arbres sont donc ajoutés dans une
# bande le long de chaque bord, là où le relevé laser (hauteur au-dessus du sol) montre de la végétation. La règle de
# dégagement (scripts/regles_arbres.py) les tient hors de la chaussée. Positions tirées au sort ; aucune collision.
SOUS_BOIS = {"de_m": 1.7, "a_m": 9.0, "pas_m": 1.1, "par_pas": 3, "mnh_min_m": 1.3, "garde": 0.7, "voisin_min_m": 1.3,
             # Depuis le 14/11/2026 (relevé du sixième essai, data/reference/bords_vegetation.json) :
             #   - règle générale : une bande d'herbe de herbe_m avant le fourré (le jeu collait des buissons à la route) ;
             #   - zones « haie_au_ras » : trois rangs serrés et irréguliers, du bord vers l'extérieur. Par rang : distance au
             #     bord, pas le long de la route, hauteur des sujets, hauteur de végétation laser exigée ;
             #   - sous un couvert haut, des buissons bas (sous_couvert_m) : « sol brun nu sous les pins » au même relevé.
             "herbe_m": 2.6, "sous_couvert_m": (1.2, 2.8), "part_en_pinede_claire": 0.25,
             "haie_rangs": [((0.9, 1.3), 1.0, (1.2, 1.9), 1.5), ((1.9, 2.7), 1.3, (2.4, 4.6), 2.2), ((3.4, 4.8), 1.8, (3.0, 6.5), 3.0)],
             "hauteur_m": (1.6, 4.8), "famille": ("Foliage/Trees/Boxthorn", "SM_Boxthorn01", "chêne vert"),
             # sous un couvert haut (pinède), le relevé laser mesure les cimes, pas le sous-bois : on n'en garde qu'une part
             "couvert_haut_m": 7.0, "part_sous_couvert": 0.7,
             # pins de bord : là où le couvert dépasse pin_mnh_m au ras de la route et que le semis n'y a pas d'arbre
             "pin_m": (2.2, 4.2), "pin_pas_m": 6.0, "pin_mnh_m": 8.0, "pin_voisin_m": 4.5, "pin_hauteur_m": (8.0, 18.0)}


# Règles du build 18 (demande du directeur, 17/11/2026) : hors de la zone de départ, la végétation du build 18. Elle est
# tirée deux fois (vegetation_de_bord), avec les règles du build 18 puis avec les règles actuelles ; le décor prend la
# première au-delà du PK regles_arbres.ZONE_DEPART_ARBRES_PK_MAX_M et la seconde en deçà. Les tirages au sort du sous-bois,
# du fourré et des lacets suivent le nombre de places retenues : une place de plus écartée au départ décalait tout le
# tirage qui suit, sur toute la spéciale (builds 19 et 20).
_REGLES_BUILD_18 = False


def hors_du_bati(x, y, ok, quoi, murs, bavard=True):
    """Retire de `ok` les points (Lambert-93) tombés dans un bâtiment BD TOPO (marge de 10_semis_arbres.py), dans une
    construction de la zone de départ (+ 1 m) et, avec `murs`, à moins de 1 m d'un mur ou parapet le long de la route
    (regles_arbres.dans_le_bati). Le relevé laser voit un toit ou un mur de 2 m comme un taillis : sans ce filtre, des
    arbustes étaient semés dans les maisons et sur les murs de la zone de départ. Affiche le compte par source."""
    if _REGLES_BUILD_18 and murs == "depart":
        murs = False
    masques = regles_arbres.dans_le_bati(ROOT, x, y, murs=murs, build_18=_REGLES_BUILD_18)
    retire = np.zeros(len(ok), bool)
    detail = []
    for nom, m in masques.items():
        n = int((m & ok & ~retire).sum())
        retire |= m & ok
        detail.append(f"{n} {nom}")
    if bavard:
        print(f"  {quoi} : {int(retire.sum())} points écartés du bâti et des murs ({', '.join(detail) or 'aucune emprise'})")
    return ok & ~retire


def vegetation_de_bord(ref, semis, sous_bois, regles_build_18):
    """Semis (data/processed/arbres.csv), plus le sous-bois de bord et le fourré des versants si `sous_bois`, avec les
    règles du build 18 ou les règles actuelles (voir _REGLES_BUILD_18)."""
    global _REGLES_BUILD_18
    _REGLES_BUILD_18 = regles_build_18
    try:
        arbres = list(semis)
        if arbres and not regles_build_18:
            # Essai de la dix-septième version (16/11/2026, captures de la zone de départ) : un tronc de pin dans le portail
            # et le pilier de l'entrée de propriété. Le semis principal n'écartait que les bâtiments BD TOPO ; ses troncs
            # s'écartent désormais aussi des constructions de la zone de départ et de ses murs (+ 1 m), comme le sous-bois.
            k_ = hors_du_bati(np.array([float(r["x_l93"]) for r in arbres]), np.array([float(r["y_l93"]) for r in arbres]),
                              np.ones(len(arbres), bool), "arbres du semis", murs="depart")
            arbres = [r for r, k in zip(arbres, k_) if k]
        if sous_bois:
            arbres += sous_bois_de_bord(ref, arbres)
            arbres += fourre_des_versants(arbres)
        return arbres
    finally:
        _REGLES_BUILD_18 = False


def sous_bois_de_bord(ref, arbres):
    import rasterio
    f_mns, f_mnt = ROOT / "data" / "raw" / "mns_lidarhd_50cm.tif", ROOT / "data" / "raw" / "mnt_lidarhd_50cm.tif"
    if not (f_mns.exists() and f_mnt.exists()):
        return []
    with open(OUT / "chaussee_precise.csv", encoding="utf-8") as h_:
        r_ = list(csv.DictReader(h_))
    ch = {"pk": np.array([float(x["pk_m"]) for x in r_]),
          "A": np.array([[float(x["x_axe"]), float(x["y_axe"])] for x in r_]),
          "G": np.array([[float(x["x_gauche"]), float(x["y_gauche"])] for x in r_]),
          "D": np.array([[float(x["x_droite"]), float(x["y_droite"])] for x in r_])}
    rng = np.random.default_rng(SEED + 53)
    pk = ch["pk"]
    S = np.arange(pk[0] + 2.0, pk[-1] - 2.0, SOUS_BOIS["pas_m"])
    A = np.column_stack([np.interp(S, pk, ch["A"][:, k]) for k in (0, 1)])
    # colonnes : x, y, PK, rang (0 : sous-bois ; 1 à 3 : rangs de haie), x et y du point où la végétation laser est lue
    pts = []
    for cle, cote in (("G", "gauche"), ("D", "droite")):
        E = np.column_stack([np.interp(S, pk, ch[cle][:, k]) for k in (0, 1)])
        n = E - A
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        t = np.gradient(E, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        genres = np.array([regles_arbres.genre_du_bord(ROOT, float(s), cote) or "" for s in S])
        d0 = np.where(genres == "haie_au_ras", SOUS_BOIS["de_m"], SOUS_BOIS["herbe_m"])
        for _ in range(SOUS_BOIS["par_pas"]):
            d = d0 + (SOUS_BOIS["a_m"] - d0) * rng.random(len(S)) ** 1.5                                    # plus dense près du bord
            q = E + n * d[:, None] + t * rng.uniform(-0.5, 0.5, (len(S), 1))
            garde = ~np.isin(genres, ("ouvert", "clair")) & (rng.random(len(S)) < SOUS_BOIS["garde"])
            pts.append(np.column_stack([q, S, np.zeros(len(S)), q])[garde])
    # Haies au ras de la chaussée (zones relevées) : vu sur les vidéos des quatrième et sixième essais (PK 5080 à 5440), la
    # route réelle passe entre deux murs de végétation à moins d'un mètre de l'enrobé. Trois rangs : petits sujets au
    # pied, plus hauts derrière ; le premier rang lit la végétation laser un mètre plus loin (au bord même, le laser voit
    # souvent l'accotement entre deux houppiers).
    for k_rang, ((hd0, hd1), pas_h, _, _) in enumerate(SOUS_BOIS["haie_rangs"], 1):
        S_h = np.arange(pk[0] + 2.0, pk[-1] - 2.0, pas_h)
        A_h = np.column_stack([np.interp(S_h, pk, ch["A"][:, k]) for k in (0, 1)])
        for cle, cote in (("G", "gauche"), ("D", "droite")):
            ici = np.array([regles_arbres.genre_du_bord(ROOT, float(s), cote) == "haie_au_ras" for s in S_h])
            if ici.sum() < 2:
                continue
            E = np.column_stack([np.interp(S_h, pk, ch[cle][:, k]) for k in (0, 1)])[ici]
            n = E - A_h[ici]
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            t = np.gradient(E, axis=0)
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
            d = rng.uniform(hd0, hd1, len(E))
            q = E + n * d[:, None] + t * rng.uniform(-0.35, 0.35, (len(E), 1)) * pas_h
            pts.append(np.column_stack([q, S_h[ici], np.full(len(E), k_rang), q + n * (1.0 if k_rang == 1 else 0.0)]))
    Q = np.vstack(pts)
    rang_h = Q[:, 3].astype(int)
    with rasterio.open(f_mns) as a_, rasterio.open(f_mnt) as b_:
        zs = np.array([v[0] for v in a_.sample(Q[:, 4:6])], float)
        zt_l = np.array([v[0] for v in b_.sample(Q[:, 4:6])], float)
        zt = np.array([v[0] for v in b_.sample(Q[:, :2])], float)
    mnh = zs - zt_l
    seuil = np.array([SOUS_BOIS["mnh_min_m"]] + [r_[3] for r_ in SOUS_BOIS["haie_rangs"]])[rang_h]
    ok = np.isfinite(mnh) & (zt > -1000) & (zt_l > -1000) & (zs > -1000) & (mnh >= seuil)
    # Sous un couvert haut, le relevé laser mesure les cimes, pas le sous-bois. Relevé du quatrième essai (PK 4480 à 4920) :
    # « feuillus touffus » dans une pinède à hauts troncs nus ; relevé du sixième : « sol brun nu sous les pins » partout
    # ailleurs, où la reconnaissance montre un fourré de chênes et de garrigue. D'où : peu de sous-bois dans les pinèdes
    # claires relevées (bords_vegetation.json), des buissons bas sous les autres couverts hauts.
    haut_couvert = (mnh >= SOUS_BOIS["couvert_haut_m"]) & (rang_h == 0)
    axe_q = np.column_stack([np.interp(Q[:, 2], pk, ch["A"][:, k]) for k in (0, 1)])
    vers_g = np.column_stack([np.interp(Q[:, 2], pk, (ch["G"] - ch["A"])[:, k]) for k in (0, 1)])
    cote_q = np.where(np.einsum("ij,ij->i", Q[:, :2] - axe_q, vers_g) > 0, "gauche", "droite")
    pinede = np.array([regles_arbres.genre_du_bord(ROOT, float(Q[i, 2]), cote_q[i]) == "pinede_claire" for i in range(len(Q))])
    part = np.where(pinede, SOUS_BOIS["part_en_pinede_claire"], SOUS_BOIS["part_sous_couvert"])
    ok &= ~haut_couvert | (rng.random(len(Q)) < part)
    if arbres:                                                   # pas dans le pied d'un arbre du semis
        tr = cKDTree(np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in arbres]))
        ok &= tr.query(Q[:, :2])[0] >= np.where(rang_h > 0, 0.8, SOUS_BOIS["voisin_min_m"])
    ok = hors_du_bati(Q[:, 0], Q[:, 1], ok, "bord de route", murs=True)
    Q, mnh, zt, rang_h, haut_couvert = Q[ok], mnh[ok], zt[ok], rang_h[ok], haut_couvert[ok]
    h0, h1 = SOUS_BOIS["hauteur_m"]
    haut = np.clip(np.minimum(mnh, h1 * 1.2) * rng.uniform(0.6, 1.0, len(Q)), h0, h1)
    haut = np.where(haut_couvert, rng.uniform(*SOUS_BOIS["sous_couvert_m"], len(Q)), haut)
    for k_rang, (_, _, (hh0, hh1), _) in enumerate(SOUS_BOIS["haie_rangs"], 1):
        haut = np.where(rang_h == k_rang, np.clip(mnh * rng.uniform(0.55, 1.25, len(Q)), hh0, hh1), haut)
    fam, elt, ess = SOUS_BOIS["famille"]
    rows = [{"x_l93": f"{Q[i, 0]:.2f}", "y_l93": f"{Q[i, 1]:.2f}", "z_sol_m": f"{zt[i]:.2f}", "hauteur_m": f"{haut[i]:.1f}",
             "diametre_houppier_m": f"{0.9 * haut[i]:.1f}", "essence": ess, "famille_jeu": fam, "element_jeu_propose": elt,
             "regle_essence": "haie au ras de la chaussée" if rang_h[i] else "sous-bois de bord de route", "dist_axe_m": "",
             "pk_m": f"{Q[i, 2]:.0f}", "cote": "", "detection": "tirage"}
            for i in range(len(Q))]
    print(f"  bord de route : {int((rang_h == 0).sum())} buissons de sous-bois, {int((rang_h > 0).sum())} sujets de haie au ras de la chaussée")
    # pins de bord : de grands pins à tronc dégagé au ras de la route, là où le relevé laser montre un couvert haut et
    # où le semis (une cime par arbre, il en manque sous un couvert fermé) n'a rien à moins de pin_voisin_m
    pins = []
    if arbres:
        ess = np.array(["pin" in r["essence"] for r in arbres])
        S_p = np.arange(pk[0] + 3.0, pk[-1] - 3.0, SOUS_BOIS["pin_pas_m"])
        A_p = np.column_stack([np.interp(S_p, pk, ch["A"][:, k]) for k in (0, 1)])
        for cle in ("G", "D"):
            E = np.column_stack([np.interp(S_p, pk, ch[cle][:, k]) for k in (0, 1)])
            n = E - A_p
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            t_ = np.gradient(E, axis=0)
            t_ /= np.maximum(np.linalg.norm(t_, axis=1, keepdims=True), 1e-9)
            d = rng.uniform(*SOUS_BOIS["pin_m"], len(S_p))
            pins.append(np.column_stack([E + n * d[:, None] + t_ * rng.uniform(-2.0, 2.0, (len(S_p), 1)), S_p]))
        Pp = np.vstack(pins)
        with rasterio.open(f_mns) as a_, rasterio.open(f_mnt) as b_:
            zs_p = np.array([v[0] for v in a_.sample(Pp[:, :2])], float)
            zt_p = np.array([v[0] for v in b_.sample(Pp[:, :2])], float)
        h_p = zs_p - zt_p
        dv, iv = tr.query(Pp[:, :2])
        _, i8 = tr.query(Pp[:, :2], k=8)
        ok_p = (zt_p > -1000) & (zs_p > -1000) & (h_p >= SOUS_BOIS["pin_mnh_m"]) & (dv >= SOUS_BOIS["pin_voisin_m"]) & (ess[i8].mean(1) >= 0.6)
        ok_p = hors_du_bati(Pp[:, 0], Pp[:, 1], ok_p, "pins de bord de route", murs=True)
        Pp, h_p, zt_p = Pp[ok_p], h_p[ok_p], zt_p[ok_p]
        hp = np.clip(h_p * rng.uniform(0.85, 1.0, len(Pp)), *SOUS_BOIS["pin_hauteur_m"])
        rows += [{"x_l93": f"{Pp[i, 0]:.2f}", "y_l93": f"{Pp[i, 1]:.2f}", "z_sol_m": f"{zt_p[i]:.2f}", "hauteur_m": f"{hp[i]:.1f}",
                  "diametre_houppier_m": f"{0.4 * hp[i]:.1f}", "essence": "pin d'Alep", "famille_jeu": "Foliage/Trees/AleppoPine",
                  "element_jeu_propose": "SM_AleppoPine11", "regle_essence": "pin de bord de route (couvert laser)", "dist_axe_m": "",
                  "pk_m": f"{Pp[i, 2]:.0f}", "cote": "", "detection": "tirage"} for i in range(len(Pp))]
        print(f"  pins de bord de route : {len(Pp)} grands pins à tronc dégagé, entre {SOUS_BOIS['pin_m'][0]} et {SOUS_BOIS['pin_m'][1]} m du bord")
    print(f"  sous-bois de bord de route : {len(rows)} arbres ajoutés en tout")
    return rows


# Fourré des versants proches. Relevé du sixième essai (13/11/2026 au soir) : « pentes lisses nues, versants ocre à buissons
# épars » là où la reconnaissance montre un bois vert sombre (PK 200, 640, 880 à 1080, 1480 à 1560, 2000, 3080). Mesuré : entre
# 12,5 et 135 m de l'axe, 30 % du terrain porte une végétation de 2 à 7 m (taillis de chênes verts, garrigue haute), et
# 39 % de cette surface n'a aucun arbre du semis à moins de 2,5 m : le semis place un arbre par cime, et un taillis n'a
# pas de cimes. Ces vides ne portaient que des buissons de 0,6 à 1,8 m. Ils reçoivent un arbuste à la hauteur relevée.
FOURRE = {"de_m": 12.5, "a_m": 135.0, "pas_m": 3.2, "mnh_m": (2.0, 7.0), "voisin_min_m": 2.5, "hauteur_m": (1.8, 6.5),
          "famille": ("Foliage/Trees/Boxthorn", "SM_Boxthorn02", "chêne vert")}


def fourre_des_versants(arbres):
    import rasterio
    f_mns, f_mnt = ROOT / "data" / "raw" / "mns_lidarhd_50cm.tif", ROOT / "data" / "raw" / "mnt_lidarhd_50cm.tif"
    if not (f_mns.exists() and f_mnt.exists()) or not arbres:
        return []
    with open(OUT / "chaussee_precise.csv", encoding="utf-8") as h_:
        r_ = list(csv.DictReader(h_))
    A = np.array([[float(x["x_axe"]), float(x["y_axe"])] for x in r_])
    pk_a = np.array([float(x["pk_m"]) for x in r_])
    axe = shapely.LineString(A[::3])
    bande = axe.buffer(FOURRE["a_m"])
    shapely.prepare(bande)
    x0, y0, x1, y1 = bande.bounds
    rng = np.random.default_rng(SEED + 67)
    pas = FOURRE["pas_m"]
    gx, gy = np.meshgrid(np.arange(x0, x1, pas), np.arange(y0, y1, pas))
    q = np.column_stack([gx.ravel(), gy.ravel()]) + rng.uniform(-0.4, 0.4, (gx.size, 2)) * pas
    q = q[shapely.contains_xy(bande, q[:, 0], q[:, 1])]
    q = q[shapely.distance(axe, shapely.points(q[:, 0], q[:, 1])) > FOURRE["de_m"]]
    with rasterio.open(f_mns) as a_, rasterio.open(f_mnt) as b_:
        zs = np.array([v[0] for v in a_.sample(q)], float)
        zt = np.array([v[0] for v in b_.sample(q)], float)
    mnh = zs - zt
    ok = (zs > -1000) & (zt > -1000) & np.isfinite(mnh) & (mnh >= FOURRE["mnh_m"][0]) & (mnh < FOURRE["mnh_m"][1])
    tr = cKDTree(np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in arbres]))
    ok &= tr.query(q)[0] > FOURRE["voisin_min_m"]
    ok = hors_du_bati(q[:, 0], q[:, 1], ok, "fourré des versants", murs=False)
    q, mnh, zt = q[ok], mnh[ok], zt[ok]
    haut = np.clip(mnh * rng.uniform(0.85, 1.05, len(q)), *FOURRE["hauteur_m"])
    pk_q = pk_a[cKDTree(A).query(q)[1]]
    fam, elt, ess = FOURRE["famille"]
    print(f"  fourré des versants : {len(q)} arbustes de {FOURRE['hauteur_m'][0]} à {FOURRE['hauteur_m'][1]} m là où le relevé laser voit un taillis sans arbre semé")
    return [{"x_l93": f"{q[i, 0]:.2f}", "y_l93": f"{q[i, 1]:.2f}", "z_sol_m": f"{zt[i]:.2f}", "hauteur_m": f"{haut[i]:.1f}",
             "diametre_houppier_m": f"{0.9 * haut[i]:.1f}", "essence": ess, "famille_jeu": fam, "element_jeu_propose": elt,
             "regle_essence": "fourré des versants (couvert laser sans arbre semé)", "dist_axe_m": "", "pk_m": f"{pk_q[i]:.0f}", "cote": "",
             "detection": "tirage"} for i in range(len(q))]


def annexes_l93():
    """Polygones Lambert-93 des surfaces revêtues annexes (data/processed/annexes_revetues.geojson, en WGS84), élargis
    de 0,5 m (2,5 m pour un tracé linéaire)."""
    f_ann = OUT / "annexes_revetues.geojson"
    if not f_ann.exists():
        return []
    from pyproj import Transformer
    from shapely.ops import transform
    vers_l93 = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True).transform
    out = []
    for ft in json.loads(f_ann.read_text(encoding="utf-8"))["features"]:
        g_ = transform(vers_l93, shapely.geometry.shape(ft["geometry"]))
        out.append(g_.buffer(0.5) if g_.geom_type in ("Polygon", "MultiPolygon") else g_.buffer(2.5))
    return out


def instances(P, ref, sol, ruban, pkf, args):
    """Tables d'instances (cm, degrés, repère Unreal du projet), une par maillage du jeu."""
    cat = set()
    with gzip.open(sorted(REF.glob("catalogue_jeu_*.txt.gz"))[-1], "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.endswith(".uasset"):
                cat.add("/Game/" + line[len("acr/Content/"):-len(".uasset")])
    bilan = {}
    rng = np.random.default_rng(SEED)
    emprises = regles_arbres.emprises_degagees(ROOT)
    # aires, débouchés de pistes, et routes annexes revêtues (test de la douzième version : la branche fermée du Lion d'Or
    # était couverte d'arbres ; le fichier est en WGS84, on le passait sans conversion, en degrés contre des mètres)
    degagee = shapely.union_all([g_ for g_, _ in emprises] + annexes_l93())
    ouvertes = regles_arbres.bandes_ouvertes(ROOT)
    if degagee is not None:
        shapely.prepare(degagee)

    def table(famille, rows, chemin_de, hauteur, extra_cols, sur_terrain=True, degagement=None, reglages=None, ajuster=None, sol_loin=None, lacets=None):
        x = np.array([float(r["x_l93"]) for r in rows])
        y = np.array([float(r["y_l93"]) for r in rows])
        zc = np.array([float(r.get("z_sol_m") or r.get("z_m")) for r in rows])
        g = m08.to_gltf(np.column_stack([x, y, zc]), ref).astype(float)
        if sur_terrain:
            zs = sol(g[:, 0], g[:, 2])
            if sol_loin is not None:                         # au-delà du terrain proche : posé sur le maillage du relief lointain
                hors = np.flatnonzero(~np.isfinite(zs))
                zs[hors] = sol_loin(g[hors, 0], g[hors, 2])
            g[:, 1] = np.where(np.isfinite(zs), zs, g[:, 1])
        ue = Axes.ue(g)
        lacet = rng.uniform(-180.0, 180.0, len(rows)) if lacets is None else np.asarray(lacets, float)
        pk = pkf(g)
        sur_chaussee = shapely.contains_xy(ruban, x, y)
        if degagee is not None:                              # aires et débouchés de pistes : ni arbre ni buisson
            sur_chaussee |= shapely.contains_xy(degagee, x, y)
        if famille == "arbres" and ouvertes is not None:     # bords relevés comme ouverts : un arbre sur quatre reste
            dans = shapely.contains_xy(ouvertes, x, y)
            if dans.any():
                retire = dans & ~np.array([regles_arbres.garde_en_zone_ouverte(f"{r['x_l93']}:{r['y_l93']}") for r in rows])
                sur_chaussee |= retire
                print(f"  bords ouverts : {int(retire.sum())} arbres retirés sur {int(dans.sum())} (data/reference/bords_vegetation.json)")
        if degagement is not None:
            # Dégagement : une plante trop près du bord de chaussée est retirée, pas seulement celle qui est dessus.
            # Vu en jeu le 12/11/2026 (km 0,1) : des branches basses barraient la route jusqu'au pare-brise.
            marge = np.array([degagement(r) for r in rows])
            sur_chaussee |= shapely.distance(ruban, shapely.points(x, y)) < marge
        h_voulue = np.array([hauteur(r) for r in rows])
        chemins = [chemin_de(r) for r in rows]
        reduits = choisis = 0
        echelles = {}
        if ajuster is not None:
            # arbres : houppier du maillage du jeu tenu hors de la chaussée (scripts/regles_arbres.py) ; trop grand
            # pour sa place, l'arbre est réduit, et prend au besoin un maillage d'une famille à petits sujets
            # Près de la route, le maillage est choisi ici d'après sa forme mesurée (regles_arbres.choisir) et posé à
            # l'échelle écrite dans la table : l'import ne le rechoisit pas.
            # houppier tenu aussi hors des murs et constructions de la zone de départ (essai de la dix-neuvième version :
            # branches à travers le mur du départ) : la place d'un arbre y est sa distance au bord de chaussée OU au mur
            dist = np.minimum(shapely.distance(ruban, shapely.points(x, y)), regles_arbres.distance_au_bati(ROOT, x, y))
            for i in np.flatnonzero(dist < regles_arbres.BANDE_M):
                garde, h_i, fam, elt, ech = ajuster(rows[i], float(dist[i]), chemins[i])
                if not garde:
                    sur_chaussee[i] = True
                    continue
                if h_i < h_voulue[i] - 1e-6:
                    h_voulue[i] = h_i
                    reduits += 1
                if elt:
                    chemins[i] = f"/Game/{fam}/{elt}"
                if ech:
                    echelles[i] = ech
                    choisis += 1
        groupes = {}
        for i, r in enumerate(rows):
            groupes.setdefault(chemins[i], []).append(i)
        for chemin, ids in sorted(groupes.items()):
            nom = chemin.rsplit("/", 1)[1]
            ids = np.array(ids)
            ids = ids[~sur_chaussee[ids]]
            pk_sel = pk[ids]
            essais = (["E4"] if ((pk_sel >= PK_E4[0]) & (pk_sel <= PK_E4[1])).any() else []) + ["complet"]
            if P.echantillon:
                ids = ids[(pk_sel >= PK_E4[0]) & (pk_sel <= PK_E4[1])]
                essais = ["E4"]
            if args.pk_min is not None:
                ids = ids[(pk[ids] >= args.pk_min) & (pk[ids] <= args.pk_max)]
            if not len(ids):
                continue
            fichier = Path("instances") / famille / f"{nom}.csv"
            out = P.sortie / fichier
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                avec_echelle = any(i in echelles for i in ids)
                w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m"] + extra_cols
                           + (["echelle"] if avec_echelle else []))
                for i in ids:
                    r = rows[i]
                    w.writerow([i, f"{ue[i, 0]:.1f}", f"{ue[i, 1]:.1f}", f"{ue[i, 2]:.1f}", f"{lacet[i]:.1f}",
                                f"{h_voulue[i]:.2f}", f"{pk[i]:.0f}"] + [r.get(c, "") for c in extra_cols]
                               + ([f"{echelles[i]:.3f}" if i in echelles else ""] if avec_echelle else []))
            e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_{famille.capitalize()}_{nom}", "maillage_jeu": chemin,
                          "present_au_catalogue": chemin in cat, "fichier": fichier.as_posix(), "nombre": int(len(ids)),
                          "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                          "hauteur_native_cm": None,
                          "echelle": "à l'import, scripts_editeur/attribution.py rechoisit le maillage dans ce dossier "
                                     "d'après la taille de chaque plante (releves/maillages_vegetation.json) et en "
                                     "déduit l'échelle ; le maillage nommé ici est tiré sans connaître les tailles",
                          "retirees_sur_chaussee": int(sur_chaussee[np.array(groupes[chemin])].sum()),
                          "essais": essais})
            if reglages and reglages(chemin):
                e.update(reglages(chemin))
            bilan[e["nom"]] = e["nombre"]
        if ajuster is not None:
            print(f"  {famille} : {int(sur_chaussee.sum())} retirés (sur la chaussée ou trop près), {reduits} réduits pour ne pas déborder, "
                  f"{choisis} posés avec un maillage choisi d'après sa forme")

    with open(OUT / "arbres.csv", encoding="utf-8") as f:
        semis = list(csv.DictReader(f))
    sous_bois = bool(args.sous_bois and not P.echantillon and args.pk_min is None)
    zone = regles_arbres.ZONE_DEPART_ARBRES_PK_MAX_M
    print(f"  végétation de bord, règles du build 18 (gardée au-delà du PK {zone:+.0f}) :")
    arbres_18 = vegetation_de_bord(ref, semis, sous_bois, regles_build_18=True)
    print("  végétation de bord, règles actuelles (gardée en deçà) :")
    arbres_ici = vegetation_de_bord(ref, semis, sous_bois, regles_build_18=False)
    lacets_18 = rng.uniform(-180.0, 180.0, len(arbres_18))        # comme le build 18 : la suite du tirage est inchangée

    def depart(r):
        return float(r["pk_m"]) < zone
    garde_18 = [i for i, r in enumerate(arbres_18) if not depart(r)]
    arbres = [arbres_18[i] for i in garde_18] + [r for r in arbres_ici if depart(r)]
    lacets_arbres = np.concatenate([lacets_18[garde_18], np.random.default_rng(SEED + 101).uniform(
        -180.0, 180.0, len(arbres) - len(garde_18))])
    print(f"  végétation de bord : {len(garde_18)} sujets du build 18, {len(arbres) - len(garde_18)} de la zone de départ "
          f"(règles actuelles ; {sum(map(depart, arbres_18))} avec celles du build 18)")
    loin, loin_buissons = arbres_lointains(ref) if args.arbres_lointains and not P.echantillon and args.pk_min is None else ([], [])
    def chemin_arbre(r):
        """Chênes verts : Boxthorn du jeu (arbuste dense, vert sombre), et feuillu d'automne pour une part des grands
        (regles_arbres.famille_rendue). Avant : érable (12/11), puis Smoketree (13/11), dont le feuillage est mauve."""
        fam = regles_arbres.famille_rendue(r["essence"], r["famille_jeu"], float(r["hauteur_m"]), f"{r['x_l93']}:{r['y_l93']}")
        if fam != r["famille_jeu"]:
            return f"/Game/{fam}/" + ("SM_BlackmapleMonteCarlo02" if fam == regles_arbres.FAMILLE_D_AUTOMNE else "SM_Boxthorn02")
        return f"/Game/{r['famille_jeu']}/{r['element_jeu_propose']}"

    table("arbres", arbres, chemin_arbre,
          lambda r: float(r["hauteur_m"]), ["essence", "diametre_houppier_m"],
          ajuster=lambda r, d, chemin: regles_arbres.choisir(
              float(r["hauteur_m"]), d, chemin[len("/Game/"):].rsplit("/", 1)[0], f"{r['x_l93']}:{r['y_l93']}",
              tronc_min_m=regles_arbres.TRONC_MIN_HAIE_M if r.get("regle_essence") == "haie au ras de la chaussée" else None),
          lacets=lacets_arbres)
    if loin:
        # Arbres des versants : un groupe à part, sans ombre portée et masqué au-delà d'un kilomètre environ. Ils sont
        # 29 000 de plus ; avec les ombres et sans limite de distance, ils pèseraient sur la fluidité pour rien.
        # posés sur le maillage du relief lointain lui-même (pas de 5 m), pour ne ni flotter ni s'enfoncer
        axe_g = pkf.A[:, [0, 2]] if pkf.A.shape[1] == 3 else pkf.A
        arbre_axe_g = cKDTree(axe_g[::3])
        sol_loin = Sol("lointain.glb", garder=lambda c: arbre_axe_g.query(c)[0] < ARBRES_LOIN["frange"][0] + 60.0)
        table("versants", loin, chemin_arbre, lambda r: float(r["hauteur_m"]), ["essence", "diametre_houppier_m"], sol_loin=sol_loin,
              reglages=lambda chemin: {"distances_de_disparition_cm": ARBRES_LOIN["disparition_cm"], "ombre_dynamique": False})
        if loin_buissons:
            table("garrigue", loin_buissons, lambda r: BUISSONS["maillage"], lambda r: float(r["hauteur_m"]), ["diametre_m"], sol_loin=sol_loin,
                  reglages=lambda chemin: {"distances_de_disparition_cm": ARBRES_LOIN["buissons"]["disparition_cm"], "ombre_dynamique": False})
    with gzip.open(OUT / "arbustes.csv.gz", "rt", encoding="utf-8") as f:
        arbustes = list(csv.DictReader(f))
    buissons_jeu = args.buissons == "jeu" and not P.echantillon
    if buissons_jeu:
        # arbustes de moins de 0,55 m : le script 10 leur donne une plante rampante (BroomCreeper), rendue en touffes
        # noires en jeu (relevé du quatrième essai, 13/11/2026) ; l'herbe et les buissons suffisent à ce niveau
        arbustes = [r for r in arbustes if float(r["hauteur_m"]) >= BUISSONS["hauteur_min_m"]]

    def chemin_arbuste(r):
        """Le script 10 propose une plante rampante plate (BroomCreeper) pour les arbustes de 0,4 à 1 m et un arbre
        (Boxthorn, 3,5 à 12 m) pour ceux de 1 à 2 m, que l'import réduisait au tiers. Le jeu a de vrais buissons
        vert olive de 0,5 à 1,4 m (GroundCover/Willow, ceux de Bollène) : ils prennent les arbustes de 0,55 m et
        plus, sauf un quart de ceux de 1,3 m et plus, laissés en Boxthorn pour varier et rester visibles de loin."""
        h = float(r["hauteur_m"])
        if buissons_jeu and h >= BUISSONS["hauteur_min_m"] and (
                h < BUISSONS["boxthorn_a_partir_de_m"] or zlib.crc32(f"{r['x_l93']}:{r['y_l93']}".encode()) % 4):
            return BUISSONS["maillage"]
        return f"/Game/{r['famille_jeu']}/{r['element_jeu_propose']}"

    table("arbustes", arbustes, chemin_arbuste,
          lambda r: float(r["hauteur_m"]), ["diametre_m"],
          # buissons et couvre-sols : leur demi-diamètre plus 0,5 m
          degagement=lambda r: 0.5 + 0.5 * float(r.get("diametre_m") or 0),
          reglages=lambda chemin: {"distances_de_disparition_cm": BUISSONS["disparition_cm"], "ombre_dynamique": False}
          if chemin == BUISSONS["maillage"] else None)
    with open(OUT / "balisage.csv", encoding="utf-8") as f:
        bal = [r for r in csv.DictReader(f) if r["type"] == "piquet de rubalise"]
    table("balisage", bal, lambda r: "/Game/" + r["maillage_jeu_propose"][len("acr/Content/"):],
          lambda r: 1.0, ["carrefour", "type", "cap_deg"], sur_terrain=False)
    return bilan


def glissieres_du_jeu(P, ref, ch, pkf, args):
    """Glissières métalliques du jeu (Props/Guardrails/MetalGuardrailA) posées bout à bout le long de nos tronçons de
    glissière (data/reference/glissieres.json), à la place de nos lisses unies. Lu dans le jeu le 12/11/2026 : module
    de 4 m le long de +X, lisse côté +Y (à droite du sens de pose), poteaux derrière, tous les 2 m ; un maillage de
    début, un de milieu, un de fin. La physique ne change pas : elle vient des boîtes de l'étape 1, sur la même ligne."""
    cfg = json.loads((REF / "glissieres.json").read_text(encoding="utf-8"))
    dec = cfg["geometrie"]["decalage_depuis_bord_m"]["valeur"]
    M = GLISSIERE["module_m"]
    rangs = {"debut": [], "milieu": [], "fin": []}
    for t in cfg["troncons"]:
        s0, s1 = max(t["pk_debut_m"], ch["pk"][0]), min(t["pk_fin_m"], ch["pk"][-1])
        sel = (ch["pk"] >= s0) & (ch["pk"] <= s1)
        if sel.sum() < 2 * M:
            continue
        E, A = ch["G" if t["cote"] == "gauche" else "D"][sel], ch["A"][sel]
        n = E[:, :2] - A[:, :2]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        L = np.column_stack([E[:, :2] + n * dec, E[:, 2]])
        if t["cote"] != "gauche":
            L = L[::-1]                                   # la chaussée doit rester à droite du sens de pose
        # ligne dense (2 cm), puis points espacés d'un module en corde
        d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(L[:, :2], axis=0), axis=1))]
        sd = np.arange(0.0, d[-1], 0.02)
        Ld = np.column_stack([np.interp(sd, d, L[:, k]) for k in range(3)])
        pts, k = [Ld[0]], 0
        while True:
            reste = Ld[k:]
            loin = np.flatnonzero(np.linalg.norm(reste[:, :2] - pts[-1][:2], axis=1) >= M)
            if not len(loin):
                break
            k += int(loin[0])
            pts.append(Ld[k])
        nb = len(pts) - 1
        for i in range(nb):
            a, b = pts[i], pts[i + 1]
            piece = "milieu" if nb == 1 else "debut" if i == 0 else "fin" if i == nb - 1 else "milieu"
            dx, dy, dz = b - a
            rangs[piece].append((a[0], a[1], a[2] - GLISSIERE["enfoncement_m"], math.degrees(math.atan2(-dy, dx)),
                                 math.degrees(math.atan2(dz, math.hypot(dx, dy)))))
    br = bord_relief(ch, ref)
    if br is not None:                  # descendues avec le terrain visible abaissé au bord de l'enrobé (BORD_RELIEF)
        for piece, rows in rangs.items():
            if rows:
                r_ = np.array(rows)
                l_ = br.abaissement(r_[:, 0], r_[:, 1], r_[:, 2] + GLISSIERE["enfoncement_m"])
                rangs[piece] = [(a, b, c - l, d, e) for (a, b, c, d, e), l in zip(rows, l_)]
    cat = catalogue_du_jeu()
    bilan = {}
    for piece, rows in rangs.items():
        if not rows:
            continue
        r = np.array(rows)
        g = m08.to_gltf(r[:, :3], ref).astype(float)
        ue = Axes.ue(g)
        pk = pkf(g)
        nom = GLISSIERE[piece]
        chemin = f"{GLISSIERE['dossier']}/{nom}"
        fichier = Path("instances") / "glissieres" / f"{nom}.csv"
        out = P.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "tangage_deg"])
            for i in range(len(r)):
                w.writerow([i, f"{ue[i, 0]:.1f}", f"{ue[i, 1]:.1f}", f"{ue[i, 2]:.1f}", f"{r[i, 3]:.2f}", "1.00", f"{pk[i]:.0f}",
                            f"{r[i, 4]:.2f}"])
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Glissieres_{nom}", "maillage_jeu": chemin,
                      "present_au_catalogue": chemin in cat, "fichier": fichier.as_posix(), "nombre": int(len(r)),
                      "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                      "hauteur_native_cm": None, "echelle": "1 : maillage du jeu posé tel quel, orienté par lacet_deg et tangage_deg",
                      "retirees_sur_chaussee": 0, "essais": ["complet"]})
        bilan[e["nom"]] = e["nombre"]
    return bilan


def herbes_du_bord(P, ref, ch, pkf, sol, ruban, args):
    """Touffes d'herbe du jeu sur les bas-côtés, là où notre répartition des sols (scripts/15b_sols_du_jeu.py) dit
    qu'il y a de l'herbe, de la garrigue ou du sol nu. Recette lue dans le niveau de Bollène le 12/11/2026 : mêmes
    maillages (DryGrass04, 05, 06, WildGrass05, 03), mêmes échelles, une vingtaine de touffes par mètre de route
    chez eux ; ici une dizaine, sur HERBES["bande_m"] de part et d'autre. Les positions sont tirées au sort (graine
    fixe) : c'est un habillage, pas un relevé."""
    from scipy import ndimage as ndi
    pierres_du_projet(P)                                 # la pierraille des accotements est faite de pierres du projet
    src = MOD / "sols_jeu"
    meta = json.loads((src / "sols_jeu.json").read_text(encoding="utf-8"))
    prop = np.load(src / "proportions_l93.npz")
    e, pas = meta["emprise_l93"], meta["pas_m"]
    rng = np.random.default_rng(SEED + 7)
    A, G, D = ch["A"], ch["G"], ch["D"]
    es = ch["zone"] == "es" if "zone" in ch else np.ones(len(A), bool)
    n_par_m = HERBES["candidats_par_metre"]
    pts = []
    for bord in (G, D):
        nrm = bord[:, :2] - A[:, :2]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        tan = np.gradient(bord[:, :2], axis=0)
        k = rng.integers(0, len(bord), int(len(bord) * n_par_m / 2))
        d = HERBES["debut_m"] + rng.exponential(HERBES["portee_m"], len(k))
        d = d[d < HERBES["bande_m"]]
        k = k[:len(d)]
        pts.append(bord[k, :2] + nrm[k] * d[:, None] + tan[k] * rng.uniform(-0.5, 0.5, (len(k), 1)))
    xy = np.vstack(pts)
    coord = [(e[3] - xy[:, 1]) / pas - 0.5, (xy[:, 0] - e[0]) / pas - 0.5]
    c = {k: ndi.map_coordinates(prop[k], coord, order=1, mode="nearest").astype(np.float32) / 255.0 for k in meta["couches"]}
    paillis = np.clip(1.0 - sum(c.values()), 0.0, 1.0)
    # 11/12/2026 : plus de touffes sur la terre et le fond pierreux (0,45 et 0,40 au lieu de 0,25 et 0,30) : Street View y
    # montre « terre rousse et herbe sèche », pas de la terre nue
    w = (0.75 * c["herbe_seche"] + c["herbe_haute"] + 0.10 * c["cailloux"] + 0.45 * c["terre"] + 0.20 * c["aiguilles_de_pin"]
         + 0.40 * paillis)
    w = w + HERBES.get("bonus_talus", 0.0) * _talus_vegetalises_xy(xy[:, 0], xy[:, 1])     # 11/12/2026
    garde = rng.random(len(xy)) < w
    # hors chaussée et hors routes annexes revêtues
    interdit = [ruban]
    f_ann = OUT / "annexes_revetues.geojson"
    if f_ann.exists():
        interdit += annexes_l93()
    interdit += [g_ for g_, _ in regles_arbres.emprises_degagees(ROOT)]         # aires de terre : pas de touffes
    # essai de la 17 (16/11/2026) : des touffes sur la rampe béton de la zone de départ ; ni sur les constructions de la
    # zone de départ (rampe, murs, portail, bâtiments), ni dans le parc d'assistance
    interdit += regles_arbres.constructions_zone_depart(ROOT) + regles_arbres.parc_assistance(ROOT)
    zone = shapely.union_all(interdit)
    shapely.prepare(zone)
    dist = shapely.distance(zone, shapely.points(xy[:, 0], xy[:, 1]))
    # maillage et échelle : tirage pondéré, puis dégagement (une touffe ne doit pas déborder sur la chaussée)
    noms = list(HERBES["maillages"])
    vert = c["herbe_haute"] > 0.3                       # sur la bande d'herbe verte : le mélange vert ; ailleurs : le sec
    choix = np.zeros(len(xy), np.int64)
    for cle, sel in (("vert", vert), ("sec", ~vert)):
        poids = np.array([HERBES["maillages"][n][cle] for n in noms], float)
        choix[sel] = rng.choice(len(noms), int(sel.sum()), p=poids / poids.sum())
    ech = np.zeros(len(xy))
    rayon = np.zeros(len(xy))
    for i, n in enumerate(noms):
        m = HERBES["maillages"][n]
        sel = choix == i
        ech[sel] = rng.uniform(m["echelle"][0], m["echelle"][1], sel.sum())
        rayon[sel] = 0.4 * m["largeur_m"] * ech[sel]
    petit = noms.index(HERBES["petit"])
    trop_pres = garde & (dist < 0.3 + rayon)
    choix[trop_pres] = petit                         # près du bord : la plus petite touffe, à petite échelle
    mp = HERBES["maillages"][HERBES["petit"]]
    ech[trop_pres] = rng.uniform(mp["echelle"][0], (mp["echelle"][0] + mp["echelle"][1]) / 2, trop_pres.sum())
    rayon[trop_pres] = 0.4 * mp["largeur_m"] * ech[trop_pres]
    garde &= dist >= 0.3 + rayon
    # 11/12/2026 : pas de touffe ni de pierre dans les faces de roche continues (emprises des parois)
    garde &= hors_des_parois(xy, marge_m=0.2)
    xy, choix, ech = xy[garde], choix[garde], ech[garde]
    g = m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float)
    zs = sol(g[:, 0], g[:, 2])
    ok = np.isfinite(zs)
    g, choix, ech = g[ok], choix[ok], ech[ok]
    g[:, 1] = zs[ok] - 0.03
    # Pente du terrain sous chaque touffe. Essai en jeu du 14/11/2026 (septième version) : sur les talus du bord de route,
    # des touffes d'herbe « à l'horizontale alors que le sol est en pente à 45 degrés ». Les touffes étaient posées
    # droites. Elles sont maintenant couchées sur la pente (tournées vers l'amont, puis basculées de l'angle de la
    # pente), et raréfiées sur les pentes raides, où l'herbe réelle est clairsemée.
    pas_p = 0.35
    zxp, zxm = sol(g[:, 0] + pas_p, g[:, 2]), sol(g[:, 0] - pas_p, g[:, 2])
    zzp, zzm = sol(g[:, 0], g[:, 2] + pas_p), sol(g[:, 0], g[:, 2] - pas_p)
    gx = np.where(np.isfinite(zxp) & np.isfinite(zxm), (zxp - zxm) / (2 * pas_p), 0.0)
    gz = np.where(np.isfinite(zzp) & np.isfinite(zzm), (zzp - zzm) / (2 * pas_p), 0.0)
    pente = np.degrees(np.arctan(np.hypot(gx, gz)))
    p0_, p1_, reste_ = HERBES["pente_rare_deg"]
    garde_p = rng.random(len(g)) < np.clip(1.0 - (1.0 - reste_) * (pente - p0_) / (p1_ - p0_), reste_, 1.0)
    g, choix, ech, gx, gz, pente = g[garde_p], choix[garde_p], ech[garde_p], gx[garde_p], gz[garde_p], pente[garde_p]
    ue = Axes.ue(g)
    pk = pkf(g)
    lacet = rng.uniform(-180.0, 180.0, len(g))
    norme = np.maximum(np.hypot(gx, gz), 1e-6)
    vers_amont = Axes.ue(g + np.column_stack([gx / norme, np.zeros(len(g)), gz / norme])) - ue      # un mètre vers l'amont
    en_pente = pente > HERBES["pente_min_deg"]
    lacet = np.where(en_pente, np.degrees(np.arctan2(vers_amont[:, 1], vers_amont[:, 0])), lacet)
    tangage = np.where(en_pente, np.minimum(pente, HERBES["pente_max_deg"]), 0.0)
    print(f"  herbes : {int(en_pente.sum())} touffes couchées sur une pente de plus de {HERBES['pente_min_deg']} degrés, "
          f"{int((~garde_p).sum())} retirées des pentes raides")
    cat = catalogue_du_jeu()
    bilan = {}
    for i, n in enumerate(noms):
        sel = np.flatnonzero(choix == i)
        if not len(sel):
            continue
        chemin = n if n.startswith("/Game/") else f"{HERBES['dossier']}/{n}"
        nom = n.rsplit("/", 1)[1]
        fichier = Path("instances") / "herbes" / f"{nom}.csv"
        out = P.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg"])
            for j in sel:
                wr.writerow([j, f"{ue[j, 0]:.1f}", f"{ue[j, 1]:.1f}", f"{ue[j, 2]:.1f}", f"{lacet[j]:.1f}", "1.00", f"{pk[j]:.0f}",
                             f"{ech[j]:.3f}", f"{tangage[j]:.1f}"])
        el = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Herbes_{nom}", "maillage_jeu": chemin,
                       "present_au_catalogue": chemin in cat, "fichier": fichier.as_posix(), "nombre": int(len(sel)),
                       "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                       "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel",
                       "distances_de_disparition_cm": HERBES["disparition_cm"], "ombre_dynamique": False,
                       "retirees_sur_chaussee": 0, "essais": ["complet"]})
        bilan[el["nom"]] = el["nombre"]
    return bilan


# Tapis de garrigue des abords (11/12/2026 ; portage du tapis végétal de La Sainte Baume, `TAPIS`, `tapis_vegetal`, ramené
# aux abords de la route). Essai du 11/12/2026, captures k3, k5 et k6 : talus et bas-côtés nus, en terre grise, alors que
# Street View (k7 à k9 et data/reference/releve_bords_sv.json) montre du chêne kermès, du romarin, des cistes et de
# l'herbe sèche jusque sur les talus. Entre 9 et 135 m de la route, le décor n'avait que les arbustes relevés par le
# script 10 et le fourré des taillis de plus de 2 m ; la garrigue Willow ne commence qu'à 135 m.
# Comme à La Sainte Baume : arbustes Boxthorn du jeu (feuillage éclairé, vert sombre : le chêne kermès et le chêne vert
# de la garrigue), à échelle UNIFORME (leur imposteur de loin suppose une échelle uniforme, DECISIONS 70 de La Sainte
# Baume) : Boxthorn03, large et bas, pour les touffes basses ; Boxthorn01 et 02, ronds, pour les plus hautes. Touffes
# assez larges pour se toucher (couvre x pas). Sources : hauteur de végétation LiDAR à 50 cm (MNS - MNT, la plus haute
# dans 1,5 m), infrarouge (NDVI, la photo d'été voit la garrigue verte), masque de roche nue (rien dessus), pente, relevé
# Street View des bords (facteur par nature de bord sur les 12 premiers mètres, et talus « éboulis » qui sont en réalité
# végétalisés, regles_arbres.talus_vegetalises).
# Jamais sur la chaussée : le centre d'une touffe est à de_m du bord au moins, et son bord à garde_m (les feuillages
# Boxthorn s'effacent entre 6 et 2 m de la caméra : plus près de la voiture, ils clignoteraient). La bande de 0,5 à 2 m
# reste à l'herbe (HERBES). Sans collision ni ombre portée, effacées à 260-340 m (près) et 420-520 m (loin) ; un groupe
# par maillage et par kilomètre de PK, pour que le moteur puisse écarter les composants hors du champ.
TAPIS_BORD = {"bandes": [(25.0, 1.7), (130.0, 2.8)], "de_m": 2.2, "garde_m": 0.8, "couvre": (1.15, 1.5),
              "mnh_m": (0.2, 0.8), "couvert_m": (3.0, 6.0), "ndvi_vert": (0.06, 0.20), "pente_max_deg": 52.0,
              # part des places gardées : garrigue relevée, sous un couvert d'arbres, sol vert sur la photo, sol nu
              "part": {"garrigue": 0.92, "sous_couvert": 0.32, "vert": 0.45, "nu": 0.16},
              "hauteur_m": (0.45, 1.9), "plancher_m": (0.45, 0.8), "nu_hauteur_m": (0.35, 0.6), "nu_couvre": (0.7, 1.0),
              # facteur Street View par nature de bord, sur les 12 premiers mètres (fondu jusqu'à 18 m) ; talus rocheux et
              # parois : la couverture de végétation relevée sur la roche
              "sv": {"talus_terre_vegetalise": 1.5, "accotement_plat": 1.0, "ouvert": 0.8, "contrebas": 1.1, "glissiere": 0.8,
                     "mur_ou_parapet": 0.4, "talus_rocheux": None, "paroi_rocheuse": None},
              "sv_bande_m": (12.0, 18.0), "talus_vegetalises": 1.6,
              "maillages": {"SM_Boxthorn01": (3.857, 3.481), "SM_Boxthorn02": (5.309, 5.411), "SM_Boxthorn03": (8.227, 4.228)},
              "dossier": "/Game/Foliage/Trees/Boxthorn", "rapport_bas_max": 0.72, "tuile_pk_m": 1000.0,
              "disparition_cm": {"pres": [26000, 34000], "loin": [42000, 52000]}, "loin_m": 25.0}


def _talus_vegetalises_xy(x, y):
    """Masque des points (Lambert-93) dans les talus « éboulis » que Street View voit végétalisés (11/12/2026)."""
    polys = regles_arbres.talus_vegetalises(ROOT)
    if not polys:
        return np.zeros(len(x), bool)
    zone = shapely.union_all([g_ for g_, _ in polys])
    shapely.prepare(zone)
    return shapely.contains_xy(zone, x, y)


def hors_talus_vegetalises(xy, rng, garde=0.12):
    """Masque des pierres de rocaille à garder : sur les talus « éboulis » que Street View voit couverts d'herbe et de
    garrigue (regles_arbres.talus_vegetalises, 1 000 m de bord), une sur huit seulement (« quelques pierres au pied »)."""
    dans = _talus_vegetalises_xy(xy[:, 0], xy[:, 1])
    garder = ~dans | (rng.random(len(xy)) < garde)
    print(f"  rocaille : {int((~garder).sum())} pierres retirées des talus végétalisés selon Street View")
    return garder


def _facteur_street_view(x, y, d, ch):
    """Facteur de densité du tapis tiré du relevé Street View des bords (TAPIS_BORD["sv"]), 1 hors relevé."""
    f = ROOT / "data" / "reference" / "releve_bords_sv.json"
    fac = np.ones(len(x))
    if not f.exists():
        return fac
    try:
        pts = json.loads(f.read_text(encoding="utf-8")).get("points", [])
    except ValueError:
        return fac
    A = ch["A"][:, :2]
    ia = cKDTree(A).query(np.column_stack([x, y]))[1]
    i2 = np.minimum(ia + 1, len(A) - 1)
    i1 = np.maximum(i2 - 1, 0)
    gauche = ((A[i2, 0] - A[i1, 0]) * (y - A[ia, 1]) - (A[i2, 1] - A[i1, 1]) * (x - A[ia, 0])) > 0
    pk = ch["pk"][ia]
    b0, b1 = TAPIS_BORD["sv_bande_m"]
    poids = np.clip((b1 - d) / (b1 - b0), 0.0, 1.0)
    for pt in pts:
        for cote in ("gauche", "droite"):
            c = pt.get(cote) or {}
            nature = c.get("nature")
            if nature not in TAPIS_BORD["sv"]:
                continue
            v = TAPIS_BORD["sv"][nature]
            if v is None:
                v = 0.25 + 1.0 * float(c.get("vegetation_sur_roche") or 0.0)
            m = (pk >= float(pt["pk_m"])) & (pk < float(pt["pk_m"]) + 50.0) & (gauche == (cote == "gauche"))
            fac[m] = 1.0 + (v - 1.0) * poids[m]
    return fac


def tapis_du_bord(P, ref, ch, pkf, sol, ruban):
    """Tapis de garrigue des abords (TAPIS_BORD) : groupes d'instances d'arbustes Boxthorn, par maillage et par kilomètre.
    Positions tirées au sort à graine fixe : c'est un habillage, pas un relevé."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import rasterize
    from scipy import ndimage as ndi
    T = TAPIS_BORD
    raw = ROOT / "data" / "raw"
    with rasterio.open(raw / "mnt_lidarhd_50cm.tif") as src:
        mnt = src.read(1).astype(np.float32)
        tr, forme = src.transform, src.shape
    with rasterio.open(raw / "mns_lidarhd_50cm.tif") as src:
        mnh = np.nan_to_num(np.clip(src.read(1).astype(np.float32) - mnt, 0.0, 40.0))
    gy, gx = np.gradient(np.where(np.isfinite(mnt), mnt, 0.0), tr.a)
    pente = np.degrees(np.arctan(np.hypot(gx, gy))).astype(np.float32)
    del mnt, gx, gy
    mnh = ndi.maximum_filter(mnh, 3)                                   # la plus haute végétation dans 1,5 m
    with rasterio.open(raw / "ortho_irc_20cm.tif") as src:
        irc = src.read([1, 2], out_shape=(2, forme[0] // 2, forme[1] // 2), resampling=Resampling.average).astype(np.float32)
    ndvi = ndi.gaussian_filter((irc[0] - irc[1]) / np.maximum(irc[0] + irc[1], 1.0), 1.0)
    valide_irc = (irc.sum(0) > 6.0)
    del irc
    f_nu = ROOT / ROCHE_MASQUE["fichier"]
    nu_r = None
    if f_nu.exists():
        with rasterio.open(f_nu) as src:
            nu_r = src.read(1)
    sur = rasterize([(ruban, 1)], out_shape=forme, transform=tr, fill=0, all_touched=True, dtype="uint8").astype(bool)
    dist = (ndi.distance_transform_edt(~sur) * tr.a).astype(np.float32)
    del sur
    interdit = [ruban] + annexes_l93() + [g_ for g_, _ in regles_arbres.emprises_degagees(ROOT)]
    interdit += regles_arbres.constructions_zone_depart(ROOT) + regles_arbres.parc_assistance(ROOT)
    zone = shapely.union_all(interdit)
    shapely.prepare(zone)
    rng = np.random.default_rng(SEED + 131)
    morceaux = []
    stats = {"garrigue": 0, "sous_couvert": 0, "vert": 0, "nu": 0, "roche_nue": 0, "raides": 0, "trop_pres": 0}
    de = 0.0
    x0, y0 = tr.c, tr.f
    for a, pas in T["bandes"]:
        lig = np.arange(0.0, forme[0] * tr.a, pas)
        col = np.arange(0.0, forme[1] * tr.a, pas)
        for l0 in range(0, len(lig), 800):                             # par blocs de lignes, pour la mémoire
            C, L = np.meshgrid(col, lig[l0:l0 + 800])
            X = (x0 + C + rng.uniform(-0.45, 0.45, C.shape) * pas).ravel()
            Y = (y0 - L - rng.uniform(-0.45, 0.45, L.shape) * pas).ravel()
            cc = np.clip(((X - x0) / tr.a).astype(np.int64), 0, forme[1] - 1)
            ll = np.clip(((y0 - Y) / tr.a).astype(np.int64), 0, forme[0] - 1)
            d = dist[ll, cc]
            k = (d >= max(de, T["de_m"] - 0.6)) & (d < a)
            if not k.any():
                continue
            X, Y, cc, ll = X[k], Y[k], cc[k], ll[k]
            h = mnh[ll, cc]
            nv = ndvi[np.minimum(ll // 2, ndvi.shape[0] - 1), np.minimum(cc // 2, ndvi.shape[1] - 1)]
            ok = valide_irc[np.minimum(ll // 2, ndvi.shape[0] - 1), np.minimum(cc // 2, ndvi.shape[1] - 1)]
            raide = pente[ll, cc] > T["pente_max_deg"]
            stats["raides"] += int((ok & raide).sum())
            ok &= ~raide
            if nu_r is not None:
                nu_ = nu_r[ll, cc] >= ROCHE_MASQUE["seuil"]
                stats["roche_nue"] += int((ok & nu_).sum())
                ok &= ~nu_
            bas = np.clip((h - T["mnh_m"][0]) / (T["mnh_m"][1] - T["mnh_m"][0]), 0.0, 1.0)
            haut = np.clip((h - T["couvert_m"][0]) / (T["couvert_m"][1] - T["couvert_m"][0]), 0.0, 1.0)
            vert = np.clip((nv - T["ndvi_vert"][0]) / (T["ndvi_vert"][1] - T["ndvi_vert"][0]), 0.0, 1.0)
            gar = bas * (1.0 - haut)                                   # garrigue relevée : 0,2 à 3 m
            pr = T["part"]
            prob = (pr["garrigue"] * gar + pr["sous_couvert"] * haut
                    + (1.0 - gar - haut).clip(0.0, 1.0) * (pr["vert"] * vert + pr["nu"] * (1.0 - vert)))
            tirage = rng.random(len(X))
            # facteur Street View (12 premiers mètres) et talus « éboulis » végétalisés, appliqués plus bas aux places près
            morceaux.append((X[ok], Y[ok], h[ok], gar[ok], haut[ok], vert[ok], prob[ok], tirage[ok], np.full(int(ok.sum()), pas)))
        de = a
    del dist, mnh, ndvi, pente, nu_r, valide_irc
    X, Y, H_, GAR, HAUT, VERT, PROB, TIR, PAS = (np.concatenate([m[i] for m in morceaux]) for i in range(9))
    D = np.asarray(shapely.distance(ruban, shapely.points(X, Y)))
    fac = _facteur_street_view(X, Y, D, ch)
    fac = np.where(_talus_vegetalises_xy(X, Y), np.maximum(fac, T["talus_vegetalises"]), fac)
    garde = TIR < np.clip(PROB * fac, 0.0, 1.0)
    X, Y, H_, GAR, HAUT, VERT, PAS, D = X[garde], Y[garde], H_[garde], GAR[garde], HAUT[garde], VERT[garde], PAS[garde], D[garde]
    # hauteur et largeur : garrigue d'après le relevé laser, sous couvert ou sur le nu : touffes basses
    n = len(X)
    hauteur = np.where(GAR > 0.3, np.maximum(np.clip(H_ * rng.uniform(0.8, 1.15, n), *T["hauteur_m"]), rng.uniform(*T["plancher_m"], n)),
                       rng.uniform(*T["nu_hauteur_m"], n) * (1.0 + 0.8 * HAUT))
    largeur = PAS * np.where(GAR > 0.3, rng.uniform(*T["couvre"], n), rng.uniform(*T["nu_couvre"], n))
    for nom_s, m_ in (("garrigue", GAR > 0.3), ("sous_couvert", (GAR <= 0.3) & (HAUT > 0.5)),
                      ("vert", (GAR <= 0.3) & (HAUT <= 0.5) & (VERT > 0.5)), ("nu", (GAR <= 0.3) & (HAUT <= 0.5) & (VERT <= 0.5))):
        stats[nom_s] = int(m_.sum())
    # dégagement : ni sur la chaussée, les aires, les annexes revêtues ni le bâti ; bord de la touffe à garde_m du bord
    ok = (D >= np.maximum(T["de_m"], T["garde_m"] + 0.5 * largeur)) & ~shapely.contains_xy(zone, X, Y)
    stats["trop_pres"] = int((~ok).sum())
    ok = hors_du_bati(X, Y, ok, "tapis des abords", True)
    # 11/12/2026 : pas d'arbuste du tapis dans les faces de roche continues (leur végétation propre : GC_VegRoche_*)
    hors_roche = hors_des_parois(np.column_stack([X, Y]), marge_m=0.2)
    stats["dans_la_roche"] = int((ok & ~hors_roche).sum())
    ok &= hors_roche
    X, Y, D, hauteur, largeur = X[ok], Y[ok], D[ok], hauteur[ok], largeur[ok]
    # maillage d'après la forme voulue, échelle uniforme qui couvre la largeur et la hauteur voulues
    noms = sorted(T["maillages"])
    t = rng.random(len(X))
    choix = np.where(hauteur / np.maximum(largeur, 1e-3) < T["rapport_bas_max"], noms.index("SM_Boxthorn03"),
                     np.where(t < 0.6, noms.index("SM_Boxthorn01"), noms.index("SM_Boxthorn02")))
    dims = np.array([T["maillages"][k] for k in noms])
    ech = np.maximum(largeur / dims[choix, 0], hauteur / dims[choix, 1])
    g = m08.to_gltf(np.column_stack([X, Y, np.zeros(len(X))]), ref).astype(float)
    zs = sol(g[:, 0], g[:, 2])
    ok = np.isfinite(zs)
    g, choix, ech, D, hauteur = g[ok], choix[ok], ech[ok], D[ok], hauteur[ok]
    g[:, 1] = zs[ok] - 0.06 * hauteur                                   # pied un peu enfoncé (talus)
    ue, pk, lacet = Axes.ue(g), pkf(g), rng.uniform(-180.0, 180.0, len(g))
    cat = catalogue_du_jeu()
    bilan = {}
    tuile = np.floor(pk / T["tuile_pk_m"]).astype(int)
    loin = D >= T["loin_m"]
    for i, nom in enumerate(noms):
        chemin = f"{T['dossier']}/{nom}"
        for tu in np.unique(tuile):
            for est_loin in (False, True):
                sel = np.flatnonzero((choix == i) & (tuile == tu) & (loin == est_loin))
                if not len(sel):
                    continue
                etiquette = f"GC_TapisK{max(tu + 1, 0)}{'Loin' if est_loin else 'Pres'}"
                fichier = Path("instances") / "tapis" / f"{etiquette}_{nom}.csv"
                (P.sortie / fichier).parent.mkdir(parents=True, exist_ok=True)
                with open(P.sortie / fichier, "w", newline="", encoding="utf-8") as fh:
                    wr = csv.writer(fh, lineterminator="\n")
                    wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle"])
                    for j in sel:
                        wr.writerow([j, f"{ue[j, 0]:.1f}", f"{ue[j, 1]:.1f}", f"{ue[j, 2]:.1f}", f"{lacet[j]:.1f}", f"{hauteur[j]:.2f}",
                                     f"{pk[j]:.0f}", f"{ech[j]:.4f}"])
                el = P.ajoute({"type": "InstanceGroup", "nom": f"{etiquette}_{nom}", "maillage_jeu": chemin,
                               "present_au_catalogue": chemin in cat, "fichier": fichier.as_posix(), "nombre": int(len(sel)),
                               "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision",
                               "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table (uniforme), maillage posé tel quel",
                               "distances_de_disparition_cm": T["disparition_cm"]["loin" if est_loin else "pres"],
                               "ombre_dynamique": False, "retirees_sur_chaussee": 0, "essais": ["complet"]})
                bilan[el["nom"]] = el["nombre"]
    print(f"  tapis des abords : {sum(bilan.values())} touffes ({json.dumps(stats, ensure_ascii=False)}), "
          f"{int((~loin).sum())} à moins de {T['loin_m']:.0f} m du bord")
    return bilan


# Cailloutis des accotements (11/12/2026, bas-côtés « en photo à plat », comparés au gravier et aux galets semés au bord
# des routes de Munster) : petites pierres calcaires du projet (scripts/pierres_calcaires.py, déjà posées sur les talus de
# rocaille et dans les herbes) sur la bande de debut_m à bande_m au-delà du bord de l'enrobé, plus serrées près du bord
# (décroissance exponentielle, portee_m), là où le sol est nu (15b_sols_du_jeu.py : fond pierreux, cailloux, terre) et à
# l'intérieur des virages. Échelle = longueur de la pierre (m), surtout de petits cailloux (finesse). Sans collision ni
# ombre, effacées à 40-60 m ; à demi enfoncées et basculées au hasard. Pas sur les pentes de plus de pente_max_deg.
CAILLOUTIS = {"debut_m": 0.22, "bande_m": 3.0,   # 0,12 m jusqu'au 11/12/2026 : le liseré d'enrobé (BORD_RELIEF) va à 0,19 m
              "portee_m": 1.1, "par_m2": (0.25, 2.6), "bonus_interieur": 0.5,
              "rayons_m": (25.0, 90.0), "pente_max_deg": 38.0, "disparition_cm": [4000, 6000], "finesse": 2.2,
              "enfoncement": 0.30, "pierres": {"StoneA": (0.35, (0.04, 0.20)), "StoneB": (0.25, (0.05, 0.24)),
                                               "StoneC": (0.25, (0.04, 0.18)), "StoneD": (0.15, (0.04, 0.16))}}


def cailloutis_du_bord(P, ref, ch, pkf, sol, ruban):
    """Cailloutis des accotements (CAILLOUTIS) : pierres du projet en groupes d'instances. Positions tirées au sort à
    graine fixe : c'est un habillage, pas un relevé."""
    import pierres_calcaires
    C = CAILLOUTIS
    rng = np.random.default_rng(SEED + 97)
    nu = sol_nu_du_bord()
    A, G, D, pk = ch["A"], ch["G"], ch["D"], ch["pk"]
    t2 = np.gradient(A[:, :2], axis=0)
    t2 /= np.linalg.norm(t2, axis=1, keepdims=True)
    cap = np.unwrap(np.arctan2(t2[:, 1], t2[:, 0]))
    k_ = np.gradient(cap) / np.maximum(np.gradient(pk), 1e-6)
    from scipy.ndimage import uniform_filter1d
    k_ = uniform_filter1d(k_, size=15)
    force = np.clip((C["rayons_m"][1] - 1.0 / np.maximum(np.abs(k_), 1e-6)) / (C["rayons_m"][1] - C["rayons_m"][0]), 0.0, 1.0)
    longueur = float(pk[-1] - pk[0])
    pts, garde_p = [], []
    for cote, B in (("gauche", G), ("droite", D)):
        interieur = (k_ > 0) if cote == "gauche" else (k_ < 0)
        n = int(C["par_m2"][1] * C["bande_m"] * longueur)
        i = rng.integers(0, len(B) - 1, n)
        f = rng.random(n)
        b = B[i, :2] + (B[i + 1, :2] - B[i, :2]) * f[:, None]
        nrm = b - (A[i, :2] + (A[i + 1, :2] - A[i, :2]) * f[:, None])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        d = C["debut_m"] + rng.exponential(C["portee_m"], n)
        ok = d < C["bande_m"]
        xy = b[ok] + nrm[ok] * d[ok, None]
        # densité voulue (par m²) / densité tirée : décroissance exponentielle depuis le bord
        part_nu = nu(xy) if nu is not None else np.full(len(xy), 0.5)
        voulu = C["par_m2"][0] + (C["par_m2"][1] - C["par_m2"][0]) * part_nu
        voulu = voulu * (1.0 + C["bonus_interieur"] * (force[i[ok]] * interieur[i[ok]]))
        pts.append(xy)
        garde_p.append(rng.random(len(xy)) < np.clip(voulu / (C["par_m2"][1] * (1.0 + C["bonus_interieur"])), 0.0, 1.0))
    xy = np.vstack(pts)[np.concatenate(garde_p)]
    interdit = [ruban.buffer(0.20 if bord_relief() is not None else 0.08)]      # pas sous le liseré d'enrobé (BORD_RELIEF)
    if (OUT / "annexes_revetues.geojson").exists():
        interdit += annexes_l93()
    interdit += regles_arbres.constructions_zone_depart(ROOT) + regles_arbres.parc_assistance(ROOT)
    zone = shapely.union_all(interdit)
    shapely.prepare(zone)
    xy = xy[~shapely.intersects_xy(zone, xy[:, 0], xy[:, 1])]
    g = m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float)
    e_ = 0.3
    zs = sol(g[:, 0], g[:, 2])
    zx, zz = sol(g[:, 0] + e_, g[:, 2]), sol(g[:, 0], g[:, 2] + e_)
    pente = np.degrees(np.arctan(np.hypot((zx - zs) / e_, (zz - zs) / e_)))
    ok = np.isfinite(zs) & np.isfinite(pente) & (pente <= C["pente_max_deg"])
    g, zs = g[ok], zs[ok]
    g[:, 1] = zs
    pierres_du_projet(P)
    noms = list(C["pierres"])
    choix = rng.choice(len(noms), len(g), p=np.array([C["pierres"][n_][0] for n_ in noms]) / sum(C["pierres"][n_][0] for n_ in noms))
    ue, pkg, lacet = Axes.ue(g), pkf(g), rng.uniform(-180.0, 180.0, len(g))
    cat = catalogue_du_jeu()
    bilan = {}
    for i, pierre in enumerate(noms):
        sel = np.flatnonzero(choix == i)
        if not len(sel):
            continue
        chemin = pierres_calcaires.chemin_ue(pierre)
        e0, e1 = C["pierres"][pierre][1]
        ech = e0 + (e1 - e0) * rng.uniform(0.0, 1.0, len(sel)) ** C["finesse"]
        creux_cm = 100.0 * C["enfoncement"] * pierres_calcaires.FORMES[pierre]["dim"][2]      # par mètre de longueur
        nom = chemin.rsplit("/", 1)[1]
        fichier = Path("instances") / "cailloutis" / f"{nom}.csv"
        (P.sortie / fichier).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / fichier, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"])
            for j, s_ in zip(sel, ech):
                wr.writerow([j, f"{ue[j, 0]:.1f}", f"{ue[j, 1]:.1f}", f"{ue[j, 2] - creux_cm * s_:.1f}", f"{lacet[j]:.1f}", "1.00",
                             f"{pkg[j]:.0f}", f"{s_:.3f}", f"{rng.uniform(-25.0, 25.0):.1f}", f"{rng.uniform(-15.0, 15.0):.1f}"])
        el = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Cailloutis_{nom}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat,
                       "fichier": fichier.as_posix(), "nombre": int(len(sel)), "composant": "HierarchicalInstancedStaticMeshComponent",
                       "collision": "NoCollision", "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel",
                       "distances_de_disparition_cm": C["disparition_cm"], "ombre_dynamique": False, "retirees_sur_chaussee": 0,
                       "essais": ["complet"]})
        bilan[el["nom"]] = el["nombre"]
    print(f"  cailloutis des accotements : {sum(bilan.values())} pierres sur {C['bande_m']:.1f} m de part et d'autre")
    return bilan


# --- détails de la chaussée : terre, débris, aiguilles, gravillons, gomme, traces de pneus, feuilles mortes -----------
# Demande du directeur (15/11/2026, « amélioration globale des détails ») : des feuilles ou autres sur l'asphalte, sans
# toucher à la physique, avec les éléments du jeu. Relevé le 15/11/2026 dans les niveaux du jeu sur asphalte (Bollène :
# 541 cellules, 18 km ; Sisteron : 597 cellules) : le studio ne pose AUCUN maillage de feuilles sur ses routes de
# spéciale (FallenLeaf_* et SM_Dead_Leaves_* n'y sont que dans le parc d'assistance, acteurs marqués ServicePark). Il
# habille la chaussée de DecalActor (décalques projetés) portant ses variantes de AlsaceShared/DecalMaterialInstances,
# toutes filles de M_MasterDecals_WorldSpace (domaine « décalque différé », aucune texture virtuelle du sol, aucun
# interrupteur RVT) :
#   - MI_AsphaltDirtDecalDirtDebree (terre fine et débris) : 386 à Bollène (21 par km), par paquets de 4 environ (un
#     paquet tous les 180 m), boîtes de 10 à 18 m sur 3 à 5 m couchées le long du bord (8 degrés d'écart médian), centre
#     à 0,3 - 3,8 m de l'axe ; 61 % dans les virages de moins de 50 m de rayon (20 % de la route), 79 % à l'intérieur ;
#   - MI_AsphaltDirtDecalGravel (gravillons) : 23, au bord, à l'intérieur des virages ;
#   - MI_DirtDecal_MontecarloDirtOnAsphalt (terre et cailloux) : 61 à Bollène, 205 à Sisteron, aux débouchés de chemins,
#     par 3 ou 4 superposés (ordre de tri 1 à 4), de biais (37 degrés médians) ;
#   - MI_DirtDecal_MontecarloDirtTracks01 (ornières de terre) : hors de l'enrobé, sur les chemins et les aires ;
#   - MI_AsphaltDecal_LightRubber (gomme) : 129 et 82, par groupes de 8 à 13, surtout à l'extérieur des virages ;
#   - MI_AsphaltTiresMarksDecal (traces de pneus noires, maître M_MasterDecals) : 2, dans une épingle.
# Tous regardent vers le bas, inclinés comme la chaussée (tangage de -78 à -89 degrés), boîte de 26 à 51 cm de
# profondeur, avec une couleur de décalque (DecalColor) que le maître lit ; gabarits et couleurs ci-dessous repris tels
# quels du jeu (les plus fréquents), longueurs réduites pour notre route plus étroite et ses épingles plus serrées.
# Ajouts : MI_PineNeedles (aiguilles de pin, RallyShared : même maître, mêmes interrupteurs et mêmes réglages que
# DirtDebree) sous les pins d'Alep ; feuilles mortes du jeu (FallenLeaf_01 à 06 : plaques de 4 à 27 triangles,
# MI_FallenLeaf, dont le maître M_GrassNew a UseRVTBaseColor faux par défaut et que la variante ne règle pas) semées
# sur l'enrobé, surtout au bord et sous les chênes. Rien de tout cela n'a de collision ; la physique de la route
# (09_export_stage_ir.py) n'en sait rien.
DECALQUES = "/Game/Environments/AlsaceShared/DecalMaterialInstances"
# Essai de la seizième version (15/11/2026) : « trop de débris, et parfois non pertinents sur la piste ». Densités réduites
# à environ un tiers (litière 26 -> 8 paquets par km, aires, débouchés des seuls chemins empierrés de l'IGN, gomme dans
# les épingles, traces de pneus dans les seules épingles de plus de 150 degrés).
# Essai de la dix-septième version (16/11/2026) : « encore trop de débris (feuilles mortes, effet tache au sol), pas assez
# de traces de pneus ; retirer la plupart des débris ». Les 5 837 feuilles mortes de la 17 (non réduites la veille) sont
# retirées (FEUILLES["actif"]) ; litière ramenée à 2,5 paquets par km, une boîte par aire, une seule par débouché ;
# traces de pneus étendues à tous les virages serrés (pneus_rayon_max_m, pneus_angle_min_deg), au freinage de toutes les
# épingles et par paire à la sortie.
DETAILS = {
    "graine": SEED + 31,
    # rôle -> variante de décalque du jeu ; gabarits (longueur, largeur, profondeur de la boîte, cm) et couleurs de décalque
    # (R, V, B, A) relevés à Bollène et Sisteron
    "decalques": {
        "debris": {"materiau": f"{DECALQUES}/MI_AsphaltDirtDecalDirtDebree",
                   "gabarits": [(1163, 312, 51), (1200, 442, 51), (1275, 432, 51), (1418, 417, 51), (1131, 493, 51), (1013, 493, 51)],
                   "couleurs": [(-5.92, 1.0, 2.82, 1.0), (-2.23, 1.0, 2.82, 1.0), (-7.43, 1.0, 2.82, 1.0), (-2.86, 1.38, 2.82, 1.0),
                                (-4.2, 1.38, 3.17, 1.0), (-0.21, 1.0, 2.82, 1.0), (-4.54, 1.0, 3.17, 1.0), (8.04, 1.38, 3.17, 1.0)]},
        "aiguilles": {"materiau": "/Game/Environments/RallyShared/DecalMaterialInstances/MI_PineNeedles", "comme": "debris"},
        "gravillons": {"materiau": f"{DECALQUES}/MI_AsphaltDirtDecalGravel",
                       "gabarits": [(1262, 286, 51), (1200, 442, 51), (1013, 493, 51), (1024, 358, 51)],
                       "couleurs": [(-5.92, 1.0, 2.82, 1.0), (-4.54, 1.0, 3.17, 1.0), (2.34, 1.0, 1.0, 1.0), (-3.36, 1.0, 1.96, 1.0),
                                    (4.02, 1.0, 1.0, 1.0)]},
        "terre": {"materiau": f"{DECALQUES}/MI_DirtDecal_MontecarloDirtOnAsphalt",
                  "gabarits": [(684, 193, 32), (633, 317, 32), (715, 256, 51), (799, 307, 51), (778, 389, 39), (651, 342, 39)],
                  "couleurs": [(-4.43, 1.19, 1.0, 1.0), (1.0, 1.0, 1.0, 1.0), (-2.23, 1.52, 1.0, 1.0), (1.0, 1.66, 1.0, 1.0),
                               (3.13, 1.88, 1.0, 1.0), (-3.54, 1.73, 1.0, 1.0), (6.77, 1.74, 1.0, 1.0), (9.87, 1.31, 1.0, 1.0)]},
        "ornieres": {"materiau": f"{DECALQUES}/MI_DirtDecal_MontecarloDirtTracks01",
                     "gabarits": [(684, 193, 32), (633, 317, 32), (778, 389, 39), (1027, 303, 47), (937, 393, 47)],
                     "couleurs": [(1.0, 1.0, 1.0, 1.0), (1.0, 1.62, 1.0, 1.0), (1.0, 1.73, 1.0, 1.0), (1.0, 1.74, 1.0, 1.0),
                                  (1.0, 1.9, 1.0, 1.0), (1.0, 1.54, 1.0, 1.0)]},
        "gomme": {"materiau": f"{DECALQUES}/MI_AsphaltDecal_LightRubber",
                  "gabarits": [(1024, 512, 38), (1024, 417, 38), (861, 301, 26), (1024, 325, 51)],
                  "couleurs": [(1.0, 1.0, 1.0, 1.0), (21.0, 1.0, 1.0, 1.0), (1.47, 1.0, 1.0, 1.0), (2.14, 0.97, 1.0, 1.0),
                               (-19.0, 1.0, 1.0, 1.0), (-6.16, 1.0, 1.0, 1.0), (-2.74, 1.0, 1.0, 1.0)]},
        "pneus": {"materiau": f"{DECALQUES}/MI_AsphaltTiresMarksDecal", "gabarits": [(1458, 512, 26)],
                  "couleurs": [(5.14, 1.0, 1.0, 1.0)]},
        # cailloutis du bord (11/12/2026, « bords ») : variante sœur de MI_AsphaltDirtDecalGravel dans le jeu (même dossier
        # AlsaceShared), jamais relevée en place : gabarits et couleurs des gravillons
        "cailloutis": {"materiau": f"{DECALQUES}/MI_AsphaltDirtDecalPebbles", "comme": "gravillons"},
    },
    # litière du bord : terre et débris, ou aiguilles sous les pins. Paquets de 2 à 4 boîtes qui se chevauchent le long
    # du bord, tirés au sort d'après le couvert des arbres du semis et la courbure (bonus dans les virages serrés, et
    # surtout à leur intérieur, comme chez le studio). Décalage du centre au bord : positif vers l'extérieur ; dans un
    # virage serré, à l'intérieur, la bande mord plus sur l'enrobé (vers_l_interieur_m). Longueur bornée pour que la
    # boîte droite ne s'écarte pas de plus de fleche_max_m du bord courbe.
    "litiere": {"par_km": 2.5, "par_groupe": (1, 2), "ecart_min_m": 30.0, "echelle": (0.55, 0.8), "longueur_m": (4.5, 11.0),
                "largeur_min_m": 1.6, "fleche_max_m": 0.35, "recouvrement": 0.7, "biais_deg": 7.0, "fond": 0.25,
                "bonus_virage": 1.0, "bonus_interieur": 3.0, "rayons_m": (25.0, 90.0), "decalage_m": (0.0, 0.6),
                "vers_l_interieur_m": (0.3, 0.9), "part_aiguilles": 0.85, "couvert_min": 0.15},
    # couvert : part de chaque groupe d'essences au-dessus d'un point (1 sous le houppier, 0 à portee_m au-delà)
    "couvert": {"portee_m": 3.0, "recherche_m": 14.0,
                "essences": {"pin d'Alep": "pin", "autre pin (pignon ou maritime)": "pin", "chêne vert": "chene_vert",
                             "chêne pubescent": "chene_pubescent", "olivier": "feuillu"}},
    # aires de data/reference/aires_et_pistes.json : gravillons (aire de pierre) ou terre (aire de terre) répandus sur le
    # bord de l'enrobé devant l'aire, débordant de deborde_m de chaque côté
    "aires": {"garder": 0.4, "par_m": 1 / 40.0, "max": 1, "deborde_m": 2.0, "decalage_m": (-0.7, 0.1), "echelle": (0.55, 0.75), "biais_deg": 6.0,
              "longueur_m": (4.0, 9.5)},
    # débouchés de chemins (pistes de aires_et_pistes.json et chemins de la BD TOPO qui touchent la route) : terre et
    # cailloux de biais sur l'enrobé, ornières sur le chemin (pas sur un talus de plus de pente_max_deg)
    "debouches": {"garder": 0.4, "par_debouche": (1, 1), "biais_deg": (20.0, 55.0), "le_long_m": 3.0, "decalage_m": (-1.6, 0.2),
                  "echelle": (0.75, 1.0), "ornieres": (1, 2), "ornieres_a_m": (3.5, 6.5), "ornieres_echelle": (0.7, 0.9),
                  "pente_max_deg": 14.0, "ign": ("Route empierrée",), "ign_distance_m": 6.0, "doublon_m": 20.0},
    # épingles (data/processed/virages_es.csv, sommet recalé sur la courbure de chaussee_precise.csv) : gomme le long de la
    # trajectoire (extérieur à l'entrée, corde, extérieur à la sortie : part de la demi-largeur, négatif = extérieur) et
    # traces de pneus noires à la sortie (et au freinage dans les plus fermées). Sommet recalé dans les bornes du virage
    # et dans son sens (deux épingles s'enchaînent aux PK 2179-2258 et 2260-2346)
    "epingles": {"rayon_max_m": 22.0, "angle_min_deg": 70.0, "gomme": (1, 2), "deborde_m": 6.0, "ligne": (-0.45, 0.55),
                 "echelle": (0.6, 0.8), "fleche_max_m": 0.5, "longueur_m": (4.0, 8.5), "pneus_echelle": (0.55, 0.7),
                 # traces de pneus : aussi dans les virages serrés qui ne sont pas des épingles (sortie seulement) ;
                 # dans les épingles, une paire à la sortie et une au freinage
                 "pneus_rayon_max_m": 40.0, "pneus_angle_min_deg": 60.0, "pneus_sortie": (1, 2),
                 # 11/12/2026 : remplacées par « trajectoire » (toutes les courbes, ligne idéale exportée)
                 "actif": False},
    # Trajectoire (11/12/2026, demande du directeur : « des traces de pneus qui suivent la trajectoire sur toute la courbe,
    # comme à Munster »). Jusque-là, 53 traces dans 17 virages serrés seulement, sur une trajectoire synthétique. Désormais,
    # dans chaque virage de virages_es.csv d'au moins angle_min_deg, de l'entrée du freinage à la sortie : une chaîne de
    # gommes courtes (MI_AsphaltDecal_LightRubber), chacune orientée sur la corde de la ligne idéale entre ses deux bouts
    # (la chaîne suit donc la courbe), et des traces noires (MI_AsphaltTiresMarksDecal) au freinage, à la corde et à la
    # sortie, plus nombreuses dans les virages serrés. La ligne idéale est celle de la physique, LUE sans être modifiée
    # (export/stage_ir/<spéciale>/stage.json, ideal_line : centre de la voiture, à 1,2 m des bords au moins). Force f du
    # virage : 1 à rayons_m[0] et en dessous, 0 à rayons_m[1] (mêlée à l'angle). Les boîtes restent sur l'enrobé (centre
    # ramené à marge_bord_m + une demi-largeur des bords). Aucune physique : DecalActor sans collision.
    "trajectoire": {"angle_min_deg": 20.0, "rayons_m": (15.0, 110.0), "angles_deg": (20.0, 120.0), "part_angle": 0.35,
                    "freinage_m": (6.0, 22.0), "sortie_m": (4.0, 16.0),
                    # gommes : longueur bornée par la flèche (écart de la boîte droite à la courbe), pas entre deux centres
                    # (en longueurs de boîte : < 1 chevauchement), part gardée selon f, biais et écart latéral au hasard
                    "echelle": (0.4, 0.65), "longueur_m": (3.5, 6.5), "largeur_m": (1.3, 2.4), "fleche_max_m": 0.22,
                    "pas": (1.0, 1.4), "garder": (0.12, 0.55), "biais_deg": 3.0, "ecart_m": 0.25, "marge_bord_m": 0.15,
                    # traces noires : (freinage, corde, sortie) = a + b x f, arrondi au hasard
                    "pneus_echelle": (0.42, 0.62), "pneus_longueur_m": (4.0, 8.0), "pneus_fleche_max_m": 0.45,
                    "pneus": {"freinage": (0.0, 1.2), "corde": (0.3, 1.0), "sortie": (0.5, 1.6)}},
    # Bords (11/12/2026, bas-côtés « en photo à plat ») : gravillons, cailloutis et terre du jeu à cheval sur le bord de
    # l'enrobé, comme le gravier semé au bord des routes de Munster. Boîte couchée le long du bord, centre à decalage_m
    # au-delà du bord (elle mord de quelques décimètres sur l'enrobé), longueur bornée par la flèche. Tirage par pas_m le
    # long de chaque bord : part gardée fond + nu x (sol nu de 15b_sols_du_jeu.py : fond pierreux, cailloux, terre), plus
    # à l'intérieur des virages ; pas sur un talus de plus de pente_max_deg (le décalque s'y étirerait).
    "bords": {"pas_m": 8.0, "fond": 0.06, "nu": 0.70, "bonus_interieur": 0.35, "rayons_m": (25.0, 90.0),
              "roles": {"gravillons": 0.45, "cailloutis": 0.40, "debris": 0.15}, "echelle": (0.45, 0.7),
              "longueur_m": (3.5, 8.0), "largeur_m": (1.4, 2.2), "fleche_max_m": 0.3, "decalage_m": (0.35, 0.8),
              "biais_deg": 5.0, "pente_max_deg": 22.0, "ecart_min_m": 6.0, "profondeur_m": 0.8},
    "lissage_courbure_m": 15.0,
    "figure": {"pk": (2100.0, 2400.0), "fichier": FIG / "apercu_lointain" / "details_chaussee.jpg"},
}
# Feuilles mortes du jeu, en instances sur l'enrobé : nom -> (poids, rayon du maillage en cm, dessous du maillage sous son
# pivot en cm, au bord seulement). Bornes lues dans le jeu le 15/11/2026 ; FallenLeaf_05 et 06 (plaques de 1,3 et 1,5 m)
# restent à moins de bord_m du bord. Tirage : candidats à distance exponentielle du bord vers l'axe (portee_m), gardés
# d'après le couvert (poids par essence : les chênes pubescents perdent leurs feuilles en novembre, les chênes verts un
# peu, les pins presque pas), un peu plus à l'intérieur des virages. Posées à plat sur l'enrobé (tangage et roulis de la
# chaussée), au_dessus_m au-dessus, ou au-dessus du marquage quand elles le touchent. Sans ombre, effacées à 25-40 m.
FEUILLES = {"actif": False,      # retirées après l'essai de la 17 (16/11/2026) : taches au sol
            "dossier": "/Game/Foliage/GroundCover/FallenLeaf",
            "maillages": {"FallenLeaf_01": (0.27, 13.0, 0.7, False), "FallenLeaf_02": (0.27, 15.0, 0.8, False),
                          "FallenLeaf_03": (0.20, 26.0, 0.0, False), "FallenLeaf_04": (0.14, 42.0, 0.4, False),
                          "FallenLeaf_05": (0.07, 69.0, 0.6, True), "FallenLeaf_06": (0.05, 100.0, 0.0, True)},
            "echelle": (0.8, 1.35), "candidats_par_m": 2.6, "portee_m": 0.55, "bord_m": 0.5, "au_dessus_m": 0.004,
            "part_du_dessous": 0.5,      # part de la pointe sous le pivot relevée (le reste, 3 à 5 mm de bout de feuille, entre dans l'enrobé)
            "poids": {"chene_pubescent": 1.0, "chene_vert": 0.5, "feuillu": 0.35, "pin": 0.12}, "fond": 0.03,
            "bonus_interieur": 0.6, "disparition_cm": [2500, 4000]}


def _rotateur_ue(X, Y, Z):
    """Rotateur Unreal (tangage, lacet, roulis, degrés) d'un repère orthonormé donné en coordonnées Unreal ; même calcul
    que FMatrix::Rotator() du moteur."""
    tangage = math.atan2(X[2], math.hypot(X[0], X[1]))
    lacet = math.atan2(X[1], X[0])
    sy = np.array([-math.sin(lacet), math.cos(lacet), 0.0])           # axe Y du rotateur (tangage, lacet, 0)
    roulis = math.atan2(float(np.dot(Z, sy)), float(np.dot(Y, sy)))
    return math.degrees(tangage), math.degrees(lacet), math.degrees(roulis)


def _axes_ue(tangage, lacet, roulis):
    """Axes X, Y, Z d'un rotateur Unreal (FRotationMatrix) : contrôle de _rotateur_ue."""
    p, y, r = (math.radians(v) for v in (tangage, lacet, roulis))
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return (np.array([cp * cy, cp * sy, sp]), np.array([sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp]),
            np.array([-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]))


def _couvert_des_arbres():
    """Fonction xy (L93, n x 2) -> {groupe d'essences: couvert 0..1} d'après data/processed/arbres.csv."""
    C = DETAILS["couvert"]
    groupes = {}
    with open(OUT / "arbres.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g = C["essences"].get(r["essence"])
            if g:
                groupes.setdefault(g, []).append((float(r["x_l93"]), float(r["y_l93"]), float(r["diametre_houppier_m"]) / 2.0))
    arbres = {g: (cKDTree(np.array(v)[:, :2]), np.array(v)[:, 2]) for g, v in groupes.items()}

    def couvert(xy):
        out = {}
        for g, (t, r) in arbres.items():
            d, i = t.query(xy, k=8, distance_upper_bound=C["recherche_m"])
            ok = np.isfinite(d)
            i = np.minimum(i, len(r) - 1)
            v = np.where(ok, np.clip(1.0 - np.maximum(d - r[i], 0.0) / C["portee_m"], 0.0, 1.0), 0.0)
            out[g] = v.max(1)
        for g in set(C["essences"].values()) - set(out):
            out[g] = np.zeros(len(xy))
        return out
    return couvert


class _Bande:
    """Chaussée de chaussee_precise.csv interpolée au PK : point à une distance de l'axe dans le plan de la demi-chaussée
    (prolongé au-delà du bord), normale à ce plan, tangente, demi-largeurs."""

    def __init__(self, ch):
        self.pk, self.A, self.G, self.D = ch["pk"], ch["A"], ch["G"], ch["D"]

    def _i(self, P, s):
        return np.column_stack([np.interp(s, self.pk, P[:, k]) for k in range(3)])

    def demi(self, s, cote):
        s = np.atleast_1d(np.asarray(s, float))
        B = self._i(self.D if cote == "droite" else self.G, s)
        return np.linalg.norm((B - self._i(self.A, s))[:, :2], axis=1)

    def point(self, s, oa):
        """s : PK ; oa : distance à l'axe (m), positive à droite (bord D). Renvoie point, normale, tangente (L93, 3D)."""
        s = np.atleast_1d(np.asarray(s, float))
        oa = np.broadcast_to(np.asarray(oa, float), s.shape)
        A = self._i(self.A, s)
        B = np.where((oa >= 0)[:, None], self._i(self.D, s), self._i(self.G, s))
        h = np.maximum(np.linalg.norm((B - A)[:, :2], axis=1), 0.5)
        P = A + (np.abs(oa) / h)[:, None] * (B - A)
        T = self._i(self.A, s + 1.0) - self._i(self.A, s - 1.0)
        n = np.cross(T, B - A)
        n *= np.where(n[:, 2] < 0, -1.0, 1.0)[:, None]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return P, n, T / np.linalg.norm(T, axis=1, keepdims=True)


def ligne_ideale_au_pk(ch):
    """Ligne idéale de la physique (export/stage_ir/<spéciale>/stage.json, ideal_line), LUE sans être modifiée, ramenée
    à la chaussée de chaussee_precise.csv : PK croissants et distance à l'axe (m, positive à droite, côté bord D)."""
    f = sorted((ROOT / "export" / "stage_ir").glob("*/stage.json"))
    if not f:
        raise SystemExit("trajectoire : export/stage_ir/*/stage.json absent (étape 09)")
    st = json.loads(f[0].read_text(encoding="utf-8"))
    o = st["coordinates"]["origin"]
    p = np.array(st["ideal_line"]["points"], float)                 # X = x - x0, Y = altitude, Z = -(y - y0)
    xy = np.column_stack([o["lambert93_x_m"] + p[:, 0], o["lambert93_y_m"] - p[:, 2]])
    A, pk = ch["A"][:, :2], ch["pk"]
    t = np.gradient(A, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    _, i = cKDTree(A).query(xy)
    v = xy - A[i]
    s = pk[i] + (v * t[i]).sum(1)
    oa = -(t[i, 0] * v[:, 1] - t[i, 1] * v[:, 0])                  # à gauche du sens des PK : négatif
    o_ = np.argsort(s, kind="stable")
    s, oa = s[o_], oa[o_]
    garde = np.r_[True, np.diff(s) > 0.2]
    return s[garde], oa[garde]


def traces_de_trajectoire(ch, bande, poser, gabarit, couleur, rayon_au_pk):
    """Section « trajectoire » de details_de_chaussee (DETAILS["trajectoire"]) : gommes en chaîne et traces noires le long
    de la ligne idéale dans chaque courbe de virages_es.csv. Renvoie le nombre de courbes habillées."""
    Tr = DETAILS["trajectoire"]
    rng = np.random.default_rng(DETAILS["graine"] + 1)
    s_l, oa_l = ligne_ideale_au_pk(ch)
    s_min, s_max = float(ch["pk"][0]) + 2.0, float(ch["pk"][-1]) - 2.0

    def sur_l_enrobe(s, oa, W):
        """Centre ramené pour que la boîte (largeur W) reste sur l'enrobé ; None si la chaussée est trop étroite."""
        hg, hd = float(bande.demi(s, "gauche")[0]), float(bande.demi(s, "droite")[0])
        m = Tr["marge_bord_m"] + W / 2.0
        if hg + hd < 2.0 * m:
            return None
        return float(np.clip(oa, -(hg - m), hd - m))

    def corde(s, L, oa):
        """Direction (L93, horizontale) de la ligne idéale entre les deux bouts de la boîte."""
        a = bande.point(s - L / 2.0, float(np.interp(s - L / 2.0, s_l, oa_l)))[0][0]
        b = bande.point(s + L / 2.0, float(np.interp(s + L / 2.0, s_l, oa_l)))[0][0]
        d = (b - a)[:2]
        return d if np.linalg.norm(d) > 1e-3 else None

    def poser_sur_la_ligne(role, s, L, W, prof, ordre, sens=1.0, biais=0.0, ecart=0.0):
        if not (s_min + L / 2.0 < s < s_max - L / 2.0):
            return False
        oa = sur_l_enrobe(s, float(np.interp(s, s_l, oa_l)) + ecart, W)
        d = corde(s, L, oa if oa is not None else 0.0)
        if oa is None or d is None:
            return False
        return poser(role, s, oa, L, W, prof, couleur(role), biais, sens=sens, ordre=ordre, direction=d)

    def borne(x, ab):
        return float(np.clip((x - ab[0]) / (ab[1] - ab[0]), 0.0, 1.0))

    with open(OUT / "virages_es.csv", encoding="utf-8") as fh:
        virages = [v for v in csv.DictReader(fh) if float(v["angle_deg"]) >= Tr["angle_min_deg"]
                   and v.get("dans_es", "True") == "True"]
    n = 0
    for v in virages:
        a, c, b = float(v["pk_debut_m"]), float(v["pk_corde_m"]), float(v["pk_fin_m"])
        R, ang = float(v["rayon_mini_m"]), float(v["angle_deg"])
        gauche = v["sens"] == "gauche"
        f = (1.0 - Tr["part_angle"]) * (1.0 - borne(R, Tr["rayons_m"])) + Tr["part_angle"] * borne(ang, Tr["angles_deg"])
        s0 = a - (Tr["freinage_m"][0] + f * (Tr["freinage_m"][1] - Tr["freinage_m"][0]))
        s1 = b + (Tr["sortie_m"][0] + f * (Tr["sortie_m"][1] - Tr["sortie_m"][0]))
        if s1 < s_min or s0 > s_max:
            continue
        n += 1
        # gommes en chaîne, de l'entrée du freinage à la sortie
        garder = Tr["garder"][0] + f * (Tr["garder"][1] - Tr["garder"][0])
        s = s0 + rng.uniform(0.0, 2.0)
        while s < s1:
            L, W, prof = gabarit("gomme", Tr["echelle"], Tr["longueur_m"], Tr["fleche_max_m"], s)
            W = float(np.clip(W, *Tr["largeur_m"]))
            if rng.random() < garder:
                poser_sur_la_ligne("gomme", s + L / 2.0, L, W, prof, int(rng.integers(1, 3)),
                                   biais=rng.uniform(-Tr["biais_deg"], Tr["biais_deg"]), ecart=rng.uniform(-Tr["ecart_m"], Tr["ecart_m"]))
            s += L * rng.uniform(*Tr["pas"])
        # traces noires : freinage (avant l'entrée), corde, sortie ; l'arc de la trace a le ventre vers l'extérieur
        zones = {"freinage": (s0, a + 0.15 * (c - a)), "corde": (a + 0.6 * (c - a), c + 0.4 * (b - c)), "sortie": (c + 0.3 * (b - c), s1)}
        for z, (za, zb) in zones.items():
            k0, k1 = Tr["pneus"][z]
            nb = k0 + k1 * f
            nb = int(nb) + int(rng.random() < nb - int(nb))
            for _ in range(nb):
                s = rng.uniform(za, max(zb, za + 1.0))
                L, W, prof = gabarit("pneus", Tr["pneus_echelle"], Tr["pneus_longueur_m"], Tr["pneus_fleche_max_m"], s)
                sens = (rng.choice([-1.0, 1.0]) if z == "freinage" else (1.0 if gauche else -1.0))
                poser_sur_la_ligne("pneus", s, L, min(W, 3.2), prof, 3, sens=sens, biais=rng.uniform(-3.0, 3.0),
                                   ecart=rng.uniform(-0.3, 0.3))
    return n


def sol_nu_du_bord():
    """Fonction xy (L93, n x 2) -> part de sol nu (fond pierreux, cailloux, terre) d'après la répartition des sols de
    15b_sols_du_jeu.py (modele/sols_jeu) ; None si elle manque."""
    from scipy import ndimage as ndi
    src = MOD / "sols_jeu"
    if not (src / "sols_jeu.json").exists():
        return None
    meta = json.loads((src / "sols_jeu.json").read_text(encoding="utf-8"))
    prop = np.load(src / "proportions_l93.npz")
    e, pas = meta["emprise_l93"], meta["pas_m"]
    cartes = {k: prop[k] for k in meta["couches"]}

    def nu(xy):
        coord = [(e[3] - xy[:, 1]) / pas - 0.5, (xy[:, 0] - e[0]) / pas - 0.5]
        c = {k: ndi.map_coordinates(v, coord, order=1, mode="nearest").astype(np.float32) / 255.0 for k, v in cartes.items()}
        paillis = np.clip(1.0 - sum(c.values()), 0.0, 1.0)
        return np.clip(paillis + c["cailloux"] + 0.7 * c["terre"], 0.0, 1.0)
    return nu


def gravier_des_bords(ref, ch, sol, bande, poser, gabarit, couleur, rayon_au_pk, dedans):
    """Section « bords » de details_de_chaussee (DETAILS["bords"]) : boîtes de gravillons, de cailloutis et de terre du
    jeu couchées le long du bord, à cheval sur l'enrobé et l'accotement. Renvoie le nombre de boîtes posées."""
    Bo = DETAILS["bords"]
    rng = np.random.default_rng(DETAILS["graine"] + 2)
    nu = sol_nu_du_bord()
    roles = list(Bo["roles"])
    poids = np.array([Bo["roles"][r] for r in roles])
    s_min, s_max = float(ch["pk"][0]) + 3.0, float(ch["pk"][-1]) - 3.0
    n = 0
    for cote in ("gauche", "droite"):
        signe = 1.0 if cote == "droite" else -1.0
        s = np.arange(s_min, s_max, Bo["pas_m"]) + rng.uniform(0.0, Bo["pas_m"], int(np.ceil((s_max - s_min) / Bo["pas_m"])))
        s = s[s < s_max]
        h = bande.demi(s, cote)
        # sol nu sur l'accotement, à 1 m du bord
        pb = bande.point(s, signe * (h + 1.0))[0]
        part_nu = nu(pb[:, :2]) if nu is not None else np.full(len(s), 0.5)
        r = np.array([rayon_au_pk(x) for x in s])
        force = np.clip((Bo["rayons_m"][1] - r) / (Bo["rayons_m"][1] - Bo["rayons_m"][0]), 0.0, 1.0)
        p = Bo["fond"] + Bo["nu"] * part_nu + Bo["bonus_interieur"] * force * dedans(s, cote)
        # pente de l'accotement, mesurée sur le terrain du décor entre 0,5 et 2 m du bord
        p0 = m08.to_gltf(bande.point(s, signe * (h + 0.5))[0], ref).astype(float)
        p1 = m08.to_gltf(bande.point(s, signe * (h + 2.0))[0], ref).astype(float)
        z0, z1 = sol(p0[:, 0], p0[:, 2]), sol(p1[:, 0], p1[:, 2])
        pente = np.degrees(np.arctan(np.abs(z1 - z0) / 1.5))
        # et l'accotement doit rester dans la boîte de projection, prolongée du plan de la chaussée (± profondeur / 2)
        ecart = np.fmax(np.abs(z0 - p0[:, 1]), np.abs(z1 - p1[:, 1]))
        ok = (np.isfinite(pente) & (pente <= Bo["pente_max_deg"]) & (ecart < Bo["profondeur_m"] / 2.0 - 0.05)
              & (rng.random(len(s)) < p))
        dernier = -1e9
        for j in np.flatnonzero(ok):
            if s[j] - dernier < Bo["ecart_min_m"]:
                continue
            role = roles[rng.choice(len(roles), p=poids / poids.sum())]
            L, W, prof = gabarit(role, Bo["echelle"], Bo["longueur_m"], Bo["fleche_max_m"], s[j])
            W = float(np.clip(W, *Bo["largeur_m"]))
            o = float(bande.demi(s[j], cote)[0]) + rng.uniform(*Bo["decalage_m"])
            if poser(role, float(s[j]), signe * o, L, W, Bo["profondeur_m"], couleur(role),
                     rng.uniform(-Bo["biais_deg"], Bo["biais_deg"]), ordre=0):
                n += 1
                dernier = s[j]
    return n


def details_de_chaussee(P, ref, ch, sol, chaussee, marquage, ruban):
    """Habillage de la chaussée par des éléments du jeu, à la manière du studio (voir DETAILS) : décalques (un DecalActor
    par ligne, composant « decalques » de construire_niveau.py) et feuilles mortes (instances). Positions tirées au sort
    à graine fixe : c'est un habillage, pas un relevé. Renvoie ({groupe de feuilles: nombre}, {groupe de décalques: nombre})."""
    from scipy.ndimage import uniform_filter1d
    rng = np.random.default_rng(DETAILS["graine"])
    bande = _Bande(ch)
    couvert = _couvert_des_arbres()
    pk, A, G, D = ch["pk"], ch["A"], ch["G"], ch["D"]
    t2 = np.gradient(A[:, :2], axis=0)
    t2 /= np.linalg.norm(t2, axis=1, keepdims=True)
    if ((t2[:, 0] * (G[:, 1] - A[:, 1]) - t2[:, 1] * (G[:, 0] - A[:, 0])) > 0).mean() < 0.95:
        raise SystemExit("détails de la chaussée : le bord G n'est pas à gauche du sens des PK")
    # courbure signée (positive : virage à gauche), lissée ; rayon
    cap = np.unwrap(np.arctan2(t2[:, 1], t2[:, 0]))
    pas = float(np.median(np.diff(pk)))
    courbure = uniform_filter1d(np.gradient(cap) / np.maximum(np.gradient(pk), 1e-6),
                                size=max(3, int(round(DETAILS["lissage_courbure_m"] / pas))))
    rayon = 1.0 / np.maximum(np.abs(courbure), 1e-6)

    def au_pk(v, s):
        return np.interp(s, pk, v)

    def dedans(s, cote):
        k = au_pk(courbure, s)
        return (k > 0) if cote == "gauche" else (k < 0)

    def force(s, rayons):
        return np.clip((rayons[1] - au_pk(rayon, s)) / (rayons[1] - rayons[0]), 0.0, 1.0)

    def ue(p):
        return 100.0 * np.array([p[0] - ref["x0"], ref["y0"] - p[1], p[2] - ref["z0"]])

    def vers_ue(v):
        return np.array([v[0], -v[1], v[2]])

    gab = {r: DETAILS["decalques"][d.get("comme", r)] for r, d in DETAILS["decalques"].items()}
    decalques = {r: [] for r in DETAILS["decalques"]}

    def poser(role, s, oa, longueur, largeur, profondeur, couleur, angle_deg=0.0, sens=1.0, ordre=0, direction=None,
              sur_terrain=None):
        """Un décalque : boîte centrée au PK s à oa m de l'axe (ou au point sur_terrain, L93 xy, posé sur le terrain),
        axe long le long de la route (ou de direction, horizontale L93) tourné de angle_deg, regardant le sol."""
        if sur_terrain is None:
            p, n, t = (a[0] for a in bande.point(s, oa))
        else:
            g = m08.to_gltf(np.array([[sur_terrain[0], sur_terrain[1], 0.0]]), ref).astype(float)[0]
            e_ = 0.75
            z = sol(np.array([g[0], g[0] + e_, g[0] - e_, g[0], g[0]]), np.array([g[2], g[2], g[2], g[2] - e_, g[2] + e_]))
            if not np.isfinite(z).all():
                return False
            p = np.array([sur_terrain[0], sur_terrain[1], z[0] + ref["z0"]])
            n = np.array([-(z[1] - z[2]) / (2 * e_), -(z[3] - z[4]) / (2 * e_), 1.0])      # z[3] = z(y + e) : gz - e
            n /= np.linalg.norm(n)
            if math.degrees(math.acos(n[2])) > DETAILS["debouches"]["pente_max_deg"]:      # talus : pas d'ornières
                return False
            t = np.array([0.0, 0.0, 0.0])
        d = np.array(direction if direction is not None else t[:2], float)
        d /= np.linalg.norm(d)
        a = math.radians(angle_deg)
        d = np.array([d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a), 0.0]) * sens
        Y = d - np.dot(d, n) * n
        Y /= np.linalg.norm(Y)
        Xu, Yu = vers_ue(-n), vers_ue(Y)
        Zu = np.cross(Xu, Yu)
        rot = _rotateur_ue(Xu, Yu, Zu)
        if max(float(np.abs(u - v).max()) for u, v in zip(_axes_ue(*rot), (Xu, Yu, Zu))) > 1e-6:
            raise SystemExit(f"détails de la chaussée : rotateur faux au PK {s:.0f}")
        decalques[role].append({"p": p, "ue": ue(p), "rot": rot, "s": float(s), "long": longueur, "larg": largeur,
                                "prof": profondeur, "couleur": couleur, "ordre": int(ordre), "y": Y[:2] / np.linalg.norm(Y[:2])})
        return True

    def gabarit(role, echelle, longueur_m, fleche=None, s=None, largeur_min=1.2):
        g = gab[role]["gabarits"][rng.integers(len(gab[role]["gabarits"]))]
        L = g[0] / 100.0 * rng.uniform(*echelle)
        if fleche is not None:
            L = min(L, math.sqrt(8.0 * float(au_pk(rayon, s)) * fleche))
        L = float(np.clip(L, *longueur_m))
        return L, max(largeur_min, L * g[1] / g[0]), g[2] / 100.0

    def couleur(role):
        c = gab[role]["couleurs"]
        return c[rng.integers(len(c))]

    s_min, s_max = float(pk[0]), float(pk[-1])
    # 1. litière du bord : paquets tirés au sort d'après le couvert et la courbure
    Lt = DETAILS["litiere"]
    cand = []
    for cote, B in (("gauche", G), ("droite", D)):
        c = couvert(B[:, :2])
        feuillus = c["chene_vert"] + c["chene_pubescent"] + c["feuillu"]
        cv = np.clip(feuillus + c["pin"], 0.0, 1.0)
        f = force(pk, Lt["rayons_m"])
        score = (Lt["fond"] + cv) * (1.0 + Lt["bonus_virage"] * f + Lt["bonus_interieur"] * f * dedans(pk, cote))
        cand += [(cote, float(pk[i]), float(score[i]), float(c["pin"][i]), float(feuillus[i])) for i in range(len(pk))]
    n_groupes = int(round(Lt["par_km"] * (s_max - s_min) / 1000.0 / np.mean(Lt["par_groupe"])))
    p_ = np.array([x[2] for x in cand])
    ordre_tirage = rng.choice(len(cand), size=min(len(cand), 40 * n_groupes), replace=False, p=p_ / p_.sum())
    pris = {"gauche": [], "droite": []}
    groupes = []
    for i in ordre_tirage:
        cote, s0, _, cpin, cfeu = cand[i]
        if all(abs(s0 - s) >= Lt["ecart_min_m"] for s in pris[cote]):
            pris[cote].append(s0)
            groupes.append((cote, s0, cpin, cfeu))
            if len(groupes) >= n_groupes:
                break
    for cote, s0, cpin, cfeu in sorted(groupes, key=lambda g: g[1]):
        tot = cpin + cfeu
        role = "aiguilles" if tot > Lt["couvert_min"] and rng.random() < Lt["part_aiguilles"] * cpin / tot else "debris"
        col = couleur(role)
        signe = 1.0 if cote == "droite" else -1.0
        s = s0
        for _ in range(int(rng.integers(Lt["par_groupe"][0], Lt["par_groupe"][1] + 1))):
            L, W, prof = gabarit(role, Lt["echelle"], Lt["longueur_m"], Lt["fleche_max_m"], s, Lt["largeur_min_m"])
            sc = s + L / 2.0
            if sc > s_max - 2.0:
                break
            o = rng.uniform(*Lt["decalage_m"]) - float(force(sc, Lt["rayons_m"]) * dedans(sc, cote)) * rng.uniform(*Lt["vers_l_interieur_m"])
            poser(role, sc, signe * (float(bande.demi(sc, cote)[0]) + o), L, W, prof, col, rng.uniform(-Lt["biais_deg"], Lt["biais_deg"]))
            s += Lt["recouvrement"] * L
    # 2. aires (gravillons ou terre sur le bord de l'enrobé) et débouchés de chemins
    Ai, Db = DETAILS["aires"], DETAILS["debouches"]
    emprises = json.loads((REF / "aires_et_pistes.json").read_text(encoding="utf-8"))["emprises"]
    aires = {}
    # (seulement les aires qui touchent l'enrobé : pas les places dégagées à quelques mètres du bord)
    for e in sorted((e for e in emprises if e["genre"] == "aire" and e["decalage_m"] <= 1.5), key=lambda e: e["pk_debut_m"]):
        lst = aires.setdefault((e["cote"], e["matiere"]), [])
        if lst and e["pk_debut_m"] <= lst[-1][1] + 3.0:
            lst[-1] = [lst[-1][0], max(lst[-1][1], e["pk_fin_m"]), max(lst[-1][2], e["decalage_m"] + e["profondeur_m"])]
        else:
            lst.append([e["pk_debut_m"], e["pk_fin_m"], e["decalage_m"] + e["profondeur_m"]])
    debouches = []                                       # (PK, côté, direction du chemin vers l'extérieur (L93 xy) ou None)
    for (cote, matiere), lst in sorted(aires.items()):
        role = "gravillons" if matiere == "pierre" else "terre"
        signe = 1.0 if cote == "droite" else -1.0
        for a, b, fond in lst:
            col = couleur(role)
            n = int(np.clip(round((b - a + 2 * Ai["deborde_m"]) * Ai["par_m"]), 1, Ai["max"]))
            for s in np.linspace(a - Ai["deborde_m"], b + Ai["deborde_m"], n + 2)[1:-1] + rng.uniform(-1.0, 1.0, n):
                if rng.random() >= Ai["garder"]:
                    continue
                s = float(np.clip(s, s_min + 2, s_max - 2))
                L, W, prof = gabarit(role, Ai["echelle"], Ai["longueur_m"], Lt["fleche_max_m"], s)
                poser(role, s, signe * (float(bande.demi(s, cote)[0]) + rng.uniform(*Ai["decalage_m"])), L, W, prof, col,
                      rng.uniform(-Ai["biais_deg"], Ai["biais_deg"]), ordre=1 if role == "terre" else 0)
            if matiere == "terre":                       # ornières dans l'aire de terre, en long
                s = (a + b) / 2.0
                pc, _, t_ = (x[0] for x in bande.point(s, signe * (float(bande.demi(s, cote)[0]) + min(fond, 8.0) / 2.0)))
                L, W, prof = gabarit("ornieres", Db["ornieres_echelle"], (3.0, 9.0))
                poser("ornieres", s, 0.0, L, W, max(prof, 0.6), couleur("ornieres"), rng.uniform(-25.0, 25.0),
                      direction=t_[:2], sur_terrain=pc[:2])
    for e in emprises:
        if e["genre"] == "piste":
            debouches.append(((e["pk_debut_m"] + e["pk_fin_m"]) / 2.0, e["cote"], None))
    # chemins de la BD TOPO dont un bout touche la route (bouche) : direction du premier tronçon, vers l'extérieur
    f_ign = OUT / "couloir" / "troncon_de_route.geojson"
    if f_ign.exists():
        from pyproj import Transformer
        vers_l93 = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True).transform
        axe = cKDTree(A[:, :2])
        for ft in json.loads(f_ign.read_text(encoding="utf-8"))["features"]:
            if ft["properties"].get("nature") not in Db["ign"] or ft["geometry"]["type"] != "LineString":
                continue
            xy = np.array([vers_l93(lon, lat) for lon, lat, *_ in ft["geometry"]["coordinates"]])
            if len(xy) < 2:
                continue
            for p0, p1 in ((xy[0], xy[1]), (xy[-1], xy[-2])):
                if shapely.distance(ruban, shapely.Point(*p0)) > Db["ign_distance_m"]:
                    continue
                _, i = axe.query(p0)
                if not (s_min + 5 < pk[i] < s_max - 5):
                    continue
                cote = "gauche" if t2[i, 0] * (p0[1] - A[i, 1]) - t2[i, 1] * (p0[0] - A[i, 0]) > 0 else "droite"
                dirn = (p1 - p0) / max(np.linalg.norm(p1 - p0), 1e-6)
                sortant = np.array([-t2[i, 1], t2[i, 0]]) * (1.0 if cote == "gauche" else -1.0)
                if np.dot(dirn, sortant) < 0.3:          # chemin qui longe la route ou repart de l'autre côté
                    continue
                if any(c == cote and abs(s - pk[i]) < Db["doublon_m"] for s, c, _ in debouches):
                    continue
                debouches.append((float(pk[i]), cote, dirn))
    for s_m, cote, dirn in debouches:
        if not (s_min + 5 < s_m < s_max - 5):
            continue
        signe = 1.0 if cote == "droite" else -1.0
        _, _, t_ = (x[0] for x in bande.point(s_m, 0.0))
        sortant = np.array([-t_[1], t_[0]]) * (1.0 if cote == "gauche" else -1.0)
        sortant /= np.linalg.norm(sortant)
        if dirn is None:
            a = math.radians(rng.uniform(-15.0, 15.0))
            dirn = np.array([sortant[0] * math.cos(a) - sortant[1] * math.sin(a), sortant[0] * math.sin(a) + sortant[1] * math.cos(a)])
        for j in range(int(rng.integers(Db["par_debouche"][0], Db["par_debouche"][1] + 1)) * (rng.random() < Db["garder"])):
            s = s_m + rng.uniform(-Db["le_long_m"], Db["le_long_m"])
            L, W, prof = gabarit("terre", Db["echelle"], (3.0, 8.5), Lt["fleche_max_m"], s)
            poser("terre", s, signe * (float(bande.demi(s, cote)[0]) + rng.uniform(*Db["decalage_m"])), L, W, prof, couleur("terre"),
                  rng.choice([-1.0, 1.0]) * rng.uniform(*Db["biais_deg"]), ordre=j + 1)
        bord = bande.point(s_m, signe * float(bande.demi(s_m, cote)[0]))[0][0][:2]
        for _ in range(int(rng.integers(Db["ornieres"][0], Db["ornieres"][1] + 1))):
            L, W, prof = gabarit("ornieres", Db["ornieres_echelle"], (3.0, 9.0))
            poser("ornieres", s_m, 0.0, L, W, max(prof, 0.6), couleur("ornieres"), rng.uniform(-10.0, 10.0), direction=dirn,
                  sur_terrain=bord + dirn * rng.uniform(*Db["ornieres_a_m"]))
    # 3. épingles : gomme sur la trajectoire, traces de pneus à la sortie (et au freinage des plus fermées)
    Ep = DETAILS["epingles"]
    n_epingles = 0
    with open(OUT / "virages_es.csv", encoding="utf-8") as f:
        virages = [v for v in csv.DictReader(f) if float(v["rayon_mini_m"]) <= max(Ep["rayon_max_m"], Ep["pneus_rayon_max_m"])
                   and float(v["angle_deg"]) >= min(Ep["angle_min_deg"], Ep["pneus_angle_min_deg"]) and Ep.get("actif", True)]
    for v in virages:
        epingle = float(v["rayon_mini_m"]) <= Ep["rayon_max_m"] and float(v["angle_deg"]) >= Ep["angle_min_deg"]
        if not epingle and not (float(v["rayon_mini_m"]) <= Ep["pneus_rayon_max_m"] and float(v["angle_deg"]) >= Ep["pneus_angle_min_deg"]):
            continue
        a, b = float(v["pk_debut_m"]), float(v["pk_fin_m"])
        gauche = v["sens"] == "gauche"
        fen = (pk >= a) & (pk <= b)                      # sommet : courbure la plus forte dans le sens du virage
        if not fen.any():
            continue
        i = np.flatnonzero(fen)[int(np.argmax(courbure[fen] * (1.0 if gauche else -1.0)))]
        sc = float(pk[i])
        a, b = min(a, sc - 8.0), max(b, sc + 8.0)
        d = Ep["deborde_m"]
        cote_in = "gauche" if gauche else "droite"
        s_in = -1.0 if gauche else 1.0                   # signe de oa du côté intérieur

        def trajectoire(s):
            fr = float(np.interp(s, [a - d, sc, b + d], [Ep["ligne"][0], Ep["ligne"][1], Ep["ligne"][0]]))
            cote = cote_in if fr > 0 else ("droite" if gauche else "gauche")
            return s_in * fr * float(bande.demi(s, cote)[0])
        n_epingles += epingle
        if epingle:
            for s in np.linspace(a - d, b + d, int(rng.integers(Ep["gomme"][0], Ep["gomme"][1] + 1))):
                L, W, prof = gabarit("gomme", Ep["echelle"], Ep["longueur_m"], Ep["fleche_max_m"], s)
                poser("gomme", float(s), trajectoire(s), L, W, prof, couleur("gomme"), rng.uniform(-5.0, 5.0), ordre=int(rng.integers(1, 3)))
        n_sortie = 2 if epingle else int(rng.integers(Ep["pneus_sortie"][0], Ep["pneus_sortie"][1] + 1))
        sorties = [sc + rng.uniform(0.3, 0.75) * (b + d - sc) for _ in range(n_sortie)]
        if epingle:                                      # freinage
            sorties.append(a - d + rng.uniform(0.2, 0.5) * (sc - a + d))
        for s in sorties:
            L, W, prof = gabarit("pneus", Ep["pneus_echelle"], (5.0, 11.0), Ep["fleche_max_m"] * 2, s)
            # la trace du jeu est un arc : son ventre doit être tourné vers l'extérieur du virage
            poser("pneus", s, trajectoire(s), L, W, prof, couleur("pneus"), rng.uniform(-4.0, 4.0), sens=1.0 if gauche else -1.0, ordre=3)
    # 3 bis. trajectoire : gomme et traces de pneus le long de la ligne idéale, dans toutes les courbes (DETAILS["trajectoire"])
    n_courbes = traces_de_trajectoire(ch, bande, poser, gabarit, couleur, lambda s: float(au_pk(rayon, s)))
    # 3 ter. bords : gravillons, cailloutis et terre à cheval sur le bord de l'enrobé (DETAILS["bords"])
    n_bords = gravier_des_bords(ref, ch, sol, bande, poser, gabarit, couleur, lambda s: float(au_pk(rayon, s)), dedans)
    # 4. feuilles mortes du jeu sur l'enrobé
    F = FEUILLES
    noms = list(F["maillages"])
    poids = np.array([F["maillages"][n][0] for n in noms])
    petits = np.array([not F["maillages"][n][3] for n in noms])
    enrobe, trait = Sol.de_maillages(chaussee), Sol.de_maillages(marquage)
    feuilles = []
    for cote in ("gauche", "droite"):
        signe = 1.0 if cote == "droite" else -1.0
        n = int(F["candidats_par_m"] * (s_max - s_min))
        s = rng.uniform(s_min + 1, s_max - 1, n)
        h = bande.demi(s, cote)
        dist = rng.exponential(F["portee_m"], n)
        ok = dist < h - 0.1
        s, h, dist = s[ok], h[ok], dist[ok]
        c = couvert(bande.point(s, signe * (h - dist))[0][:, :2])
        w = F["fond"] + sum(F["poids"][g] * c[g] for g in F["poids"])
        w *= 1.0 + F["bonus_interieur"] * force(s, Lt["rayons_m"]) * dedans(s, cote)
        k = (rng.random(len(s)) < np.clip(w, 0.0, 1.0)) & bool(F["actif"])
        s, h, dist = s[k], h[k], dist[k]
        choix = rng.choice(len(noms), len(s), p=poids / poids.sum())
        loin = ~petits[choix] & (dist > F["bord_m"])       # grandes plaques : seulement près du bord
        choix[loin] = rng.choice(np.flatnonzero(petits), int(loin.sum()), p=poids[petits] / poids[petits].sum())
        ech = rng.uniform(*F["echelle"], len(s))
        # la feuille reste entière sur l'enrobé : son centre à au moins 55 % de son rayon du bord
        dist = np.maximum(dist, 0.0055 * np.array([F["maillages"][noms[i]][1] for i in choix]) * ech)
        k = dist < h - 0.1
        p, nrm, _ = bande.point(s[k], signe * (h[k] - dist[k]))
        feuilles.append((s[k], p, nrm, choix[k], ech[k]))
    s = np.concatenate([x[0] for x in feuilles])
    p = np.concatenate([x[1] for x in feuilles])
    nrm = np.concatenate([x[2] for x in feuilles])
    choix = np.concatenate([x[3] for x in feuilles])
    ech = np.concatenate([x[4] for x in feuilles])
    lacet = rng.uniform(-180.0, 180.0, len(s))
    g = m08.to_gltf(p, ref).astype(float)
    z = enrobe(g[:, 0], g[:, 2])
    rayon_cm = np.array([F["maillages"][noms[i]][1] for i in choix]) * ech
    bas_cm = np.array([F["maillages"][noms[i]][2] for i in choix]) * ech
    # marquage sous la feuille (centre et quatre points à 60 % de son rayon) : posée au-dessus du trait (épaisseur du
    # trait mesurée au-dessus de l'enrobé en chaque point, pour ne pas compter deux fois le dévers)
    ep = np.zeros(len(s))
    for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        x_, z_ = g[:, 0] + dx * 0.006 * rayon_cm, g[:, 2] + dz * 0.006 * rayon_cm
        e_ = trait(x_, z_) - enrobe(x_, z_)
        ep = np.fmax(ep, np.where(np.isfinite(e_), e_, 0.0))
    ok = np.isfinite(z)
    z = z + ep + F["au_dessus_m"] + F["part_du_dessous"] * bas_cm / 100.0
    s, p, nrm, choix, ech, lacet, z = s[ok], p[ok], nrm[ok], choix[ok], ech[ok], lacet[ok], z[ok]
    g = g[ok]
    g[:, 1] = z
    u = Axes.ue(g)
    nu = np.column_stack([nrm[:, 0], -nrm[:, 1], nrm[:, 2]])          # normale de la chaussée, en Unreal
    cy, sy = np.cos(np.radians(lacet)), np.sin(np.radians(lacet))
    nl = np.column_stack([cy * nu[:, 0] + sy * nu[:, 1], -sy * nu[:, 0] + cy * nu[:, 1], nu[:, 2]])   # dans le repère du lacet
    roulis = np.degrees(np.arcsin(np.clip(nl[:, 1], -1, 1)))
    tangage = np.degrees(np.arctan2(-nl[:, 0], nl[:, 2]))
    for j in range(0, len(s), max(1, len(s) // 50)):                # contrôle : l'axe Z de la feuille = normale
        if np.abs(_axes_ue(tangage[j], lacet[j], roulis[j])[2] - nu[j]).max() > 1e-6:
            raise SystemExit("détails de la chaussée : feuilles mal couchées sur la chaussée")
    cat = catalogue_du_jeu()
    bilan_f, bilan_d = {}, {}
    for i, nom in enumerate(noms):
        sel = np.flatnonzero(choix == i)
        if not len(sel):
            continue
        chemin = f"{F['dossier']}/{nom}"
        fichier = Path("instances") / "feuilles" / f"{nom}.csv"
        out = P.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"])
            for j in sel:
                wr.writerow([j, f"{u[j, 0]:.1f}", f"{u[j, 1]:.1f}", f"{u[j, 2]:.1f}", f"{lacet[j]:.1f}", "1.00", f"{s[j]:.0f}",
                             f"{ech[j]:.3f}", f"{tangage[j]:.2f}", f"{roulis[j]:.2f}"])
        el = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Feuilles_{nom}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat,
                       "fichier": fichier.as_posix(), "nombre": int(len(sel)), "composant": "HierarchicalInstancedStaticMeshComponent",
                       "collision": "NoCollision", "hauteur_native_cm": None,
                       "echelle": "colonne « echelle » de la table, maillage posé tel quel ; couché sur la chaussée (tangage, roulis)",
                       "distances_de_disparition_cm": F["disparition_cm"], "ombre_dynamique": False, "retirees_sur_chaussee": 0,
                       "essais": ["complet"]})
        bilan_f[el["nom"]] = el["nombre"]
    for role, lst in decalques.items():
        if not lst:
            continue
        chemin = DETAILS["decalques"][role]["materiau"]
        fichier = Path("instances") / "decalques" / f"{role}.csv"
        out = P.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "tangage_deg", "roulis_deg", "pk_m", "longueur_cm", "largeur_cm",
                         "profondeur_cm", "couleur_r", "couleur_v", "couleur_b", "couleur_a", "ordre"])
            for j, x in enumerate(sorted(lst, key=lambda x: x["s"])):
                wr.writerow([j, *(f"{v:.1f}" for v in x["ue"]), *(f"{v:.3f}" for v in (x["rot"][1], x["rot"][0], x["rot"][2])),
                             f"{x['s']:.0f}", *(f"{100 * v:.0f}" for v in (x["long"], x["larg"], x["prof"])),
                             *(f"{v:.3f}" for v in x["couleur"]), x["ordre"]])
        el = P.ajoute({"type": "DecalGroup", "nom": f"GC_Decalques_{role}", "materiau_jeu": chemin, "present_au_catalogue": chemin in cat,
                       "fichier": fichier.as_posix(), "nombre": len(lst), "composant": "DecalActor", "collision": "aucune",
                       "taille": "longueur = axe Y de la boîte, largeur = axe Z, profondeur = axe X (projection, vers le sol) ; "
                                 "DecalSize = moitiés, échelle 1", "essais": ["complet"]})
        bilan_d[el["nom"]] = el["nombre"]
    print(f"  détails de la chaussée : {sum(bilan_d.values())} décalques ({', '.join(f'{r} {len(v)}' for r, v in decalques.items())}), "
          f"{n_epingles} épingles, {n_courbes} courbes à trajectoire, {n_bords} boîtes de bord, {len(debouches)} débouchés "
          f"de chemins ; {sum(bilan_f.values())} feuilles mortes")
    figure_details(ch, decalques, p, choix, ech, s, couvert)
    return bilan_f, bilan_d


def figure_details(ch, decalques, feuilles_l93, choix, ech, pk_feuilles, couvert):
    """Vue de dessus de contrôle (DETAILS["figure"]) : chaussée, arbres proches, boîtes des décalques, feuilles."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon as Poly
    a, b = DETAILS["figure"]["pk"]
    sel = (ch["pk"] >= a) & (ch["pk"] <= b)
    G, D = ch["G"][sel, :2], ch["D"][sel, :2]
    o = np.vstack([G, D]).min(0)
    lo, hi = np.vstack([G, D]).min(0) - 12, np.vstack([G, D]).max(0) + 12
    l_, h_ = hi - lo
    fig, ax = plt.subplots(figsize=(16 * l_ / max(l_, h_) + 1.5, 16 * h_ / max(l_, h_) + 1.0))
    ax.add_patch(Poly(np.vstack([G, D[::-1]]) - o, closed=True, fc="#b9b9b6", ec="#555", lw=0.6, zorder=1))
    with open(OUT / "arbres.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            x, y = float(r["x_l93"]), float(r["y_l93"])
            if lo[0] < x < hi[0] and lo[1] < y < hi[1]:
                g = DETAILS["couvert"]["essences"].get(r["essence"])
                col = {"pin": "#2f5d3a", "chene_vert": "#6f8f3f", "chene_pubescent": "#c08a2a"}.get(g, "#8aa")
                ax.add_patch(Circle((x - o[0], y - o[1]), float(r["diametre_houppier_m"]) / 2, fc=col, alpha=0.13, ec="none", zorder=0))
    couleurs = {"debris": "#7a5a3a", "aiguilles": "#8c7a2a", "gravillons": "#c8b48a", "terre": "#a0522d", "ornieres": "#5a3d22",
                "gomme": "#333333", "pneus": "#000000", "cailloutis": "#9a8f80"}
    vus = {}
    try:                                                 # ligne idéale de la physique, lue (trajectoire des gommes)
        s_l, oa_l = ligne_ideale_au_pk(ch)
        k_ = (s_l >= a - 15) & (s_l <= b + 15)
        if k_.any():
            q_ = _Bande(ch).point(s_l[k_], oa_l[k_])[0][:, :2] - o
            ax.plot(q_[:, 0], q_[:, 1], color="#d62728", lw=0.9, ls="--", zorder=4, label="ligne idéale")
    except SystemExit:
        pass
    for role, lst in decalques.items():
        for x in lst:
            if not (a - 15 <= x["s"] <= b + 15):
                continue
            c, y = x["p"][:2] - o, x["y"]
            z = np.array([-y[1], y[0]])
            q = np.array([c + y * x["long"] / 2 + z * x["larg"] / 2, c - y * x["long"] / 2 + z * x["larg"] / 2,
                          c - y * x["long"] / 2 - z * x["larg"] / 2, c + y * x["long"] / 2 - z * x["larg"] / 2])
            ax.add_patch(Poly(q, closed=True, fc=couleurs[role], ec=couleurs[role], alpha=0.35, lw=0.8, zorder=2 + x["ordre"] * 0.1))
            vus[role] = vus.get(role, 0) + 1
    k = (pk_feuilles >= a) & (pk_feuilles <= b)
    noms = list(FEUILLES["maillages"])
    r = np.array([FEUILLES["maillages"][noms[i]][1] for i in choix[k]]) / 100.0 * ech[k]
    for (x, y), rr in zip(feuilles_l93[k, :2] - o, r):                 # feuilles à leur taille réelle
        ax.add_patch(Circle((x, y), rr, fc="#d4892a", ec="#8a4f10", lw=0.3, alpha=0.85, zorder=5))
    for s in np.arange(np.ceil(a / 50) * 50, b + 1, 50):
        i = int(np.argmin(np.abs(ch["pk"] - s)))
        ax.annotate(f"PK {s:.0f}", ch["A"][i, :2] - o, fontsize=8, color="#222", ha="center", zorder=6)
    from matplotlib.lines import Line2D
    leg = [Line2D([], [], marker="s", ls="", ms=10, mfc=couleurs[r_], mec=couleurs[r_], alpha=0.6, label=f"{r_} ({vus[r_]})")
           for r_ in couleurs if r_ in vus]
    leg += [Line2D([], [], marker="o", ls="", ms=6, mfc="#d4892a", mec="none", label=f"feuilles mortes ({int(k.sum())})"),
            Line2D([], [], marker="o", ls="", ms=10, mfc="#2f5d3a", alpha=0.3, mec="none", label="houppier de pin"),
            Line2D([], [], marker="o", ls="", ms=10, mfc="#6f8f3f", alpha=0.3, mec="none", label="houppier de chêne vert"),
            Line2D([], [], marker="o", ls="", ms=10, mfc="#c08a2a", alpha=0.3, mec="none", label="houppier de chêne pubescent")]
    ax.legend(handles=leg, loc="upper right", fontsize=9, framealpha=0.9)
    ax.set_aspect("equal")
    ax.set_xlim(lo[0] - o[0], hi[0] - o[0])
    ax.set_ylim(lo[1] - o[1], hi[1] - o[1])
    ax.set_xlabel("m (est)")
    ax.set_ylabel("m (nord)")
    ax.set_title(f"Détails de la chaussée, PK {a:.0f} à {b:.0f} : boîtes des décalques du jeu et feuilles mortes (vue de dessus)")
    ax.grid(alpha=0.2)
    out = DETAILS["figure"]["fichier"]
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110, bbox_inches="tight", pil_kwargs={"quality": 88})
    plt.close(fig)
    print(f"  vue de contrôle : {out}")


def mobilier_du_bord(P, ref, pkf, sol, args):
    """Poteaux électriques, panneaux du rallye, barrières et haie posés avec des maillages du jeu, et câbles entre
    les poteaux (data/reference/mobilier_bord_de_route.json, scripts/mobilier.py). Les mêmes objets reçoivent leur
    collision dans scripts/09_export_stage_ir.py."""
    import mobilier
    objets, lignes = mobilier.objets()
    if not objets:
        return {}
    vehicules = (mobilier.charger() or {}).get("vehicules_du_jeu", {}).get("maillages", {})
    pierres_du_projet(P)                                 # blocs calcaires du projet (types « rocher_* »)
    cat = catalogue_du_jeu()
    bilan, par_maillage = {}, {}
    for o in objets:
        g = m08.to_gltf(np.array([[o["x"], o["y"], o["z_sol"]]]), ref).astype(float)[0]
        zs = sol(np.array([g[0]]), np.array([g[2]]))[0]
        if np.isfinite(zs):
            g[1] = zs                                    # posé sur le terrain importé, pas sur le MNT brut
        o["_g"] = g
        cap = math.degrees(math.atan2(-o["dir"][1], o["dir"][0]))           # lacet Unreal du sens de la course
        par_maillage.setdefault(o["maillage_jeu"], []).append((g, cap + o["lacet_relatif_deg"], o))
    for chemin, lot in sorted(par_maillage.items()):
        nom = chemin.rsplit("/", 1)[1]
        ue = Axes.ue(np.array([x[0] for x in lot]))
        pk = pkf(np.array([x[0] for x in lot]))
        fichier = Path("instances") / "mobilier" / f"{nom}.csv"
        out = P.sortie / fichier
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "type"])
            for i, (g, lacet, o) in enumerate(lot):
                w.writerow([i, f"{ue[i, 0]:.1f}", f"{ue[i, 1]:.1f}", f"{ue[i, 2] - 100.0 * o.get('enfoncement_m', 0.03):.1f}",
                            f"{(lacet + 180) % 360 - 180:.2f}", "1.00", f"{pk[i]:.0f}", f"{o.get('echelle', 1.0):.3f}", o["type"]])
        # Véhicules du jeu (Props/NonDrivableVehicles) : un acteur par véhicule, jamais d'instances. Essai de la treizième
        # version (14/11/2026) : voitures et fourgons « noir mat, sans couleur ni détail ». Lu dans le jeu : leurs
        # matériaux (maîtres M_NonDriveableVehicleMain et M_NonDriveableVehicleGlass) n'ont pas l'usage « instanced static
        # meshes », le jeu cuit n'a donc pas leur shader pour un composant d'instances et rend le matériau par défaut du
        # moteur. Le studio les pose en acteurs (BC_* de Hafren South, composant de maillage ordinaire), avec la couleur de
        # leurs propres variantes (blanc, gris, rouge, livrée).
        composant = "acteurs" if "/NonDrivableVehicles/" in chemin else "HierarchicalInstancedStaticMeshComponent"
        # Feux éteints, comme chez le studio. Essai de la seizième version (15/11/2026) : « sur certains véhicules
        # statiques, les clignotants sont allumés ». SM_MpvA porte par défaut, sur son emplacement des feux, la variante
        # MI_MpvAMiscAllLightsOn (feux allumés, groupe 1003 clignotant) ; chaque véhicule du studio (Hafren South, Bollène,
        # Sisteron, Elatia, Loutraki) remplace cet emplacement par la variante « …MiscAllLightsOff » du jeu, quel que soit
        # le défaut du maillage. Relevé : mobilier_bord_de_route.json, vehicules_du_jeu.
        feux = {}
        if composant == "acteurs":
            v = vehicules.get(chemin)
            if not v or not v.get("feux_eteints"):
                raise SystemExit(f"{chemin} : véhicule du jeu sans variante « feux éteints » relevée (mobilier_bord_de_route.json, "
                                 f"vehicules_du_jeu) ; posé tel quel, il garderait les feux de son maillage")
            if v["feux_eteints"] not in cat:
                raise SystemExit(f"{v['feux_eteints']} : variante « feux éteints » absente du catalogue du jeu")
            feux = {"emplacements_de_materiau": len(v["emplacements"]),
                    "materiaux_de_remplacement": [{"emplacement": int(v["feux"]), "nom": v["emplacements"][v["feux"]],
                                                   "materiau_jeu": v["feux_eteints"], "au_lieu_de": v["feux_par_defaut"],
                                                   "role": "feux éteints (variante du jeu, comme les véhicules du studio)"}]}
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Mobilier_{nom}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat,
                      "fichier": fichier.as_posix(), "nombre": len(lot), "composant": composant,
                      "collision": "NoCollision", "hauteur_native_cm": None, **feux,
                      "echelle": "colonne « echelle » de la table, maillage posé tel quel", "retirees_sur_chaussee": 0, "essais": ["complet"]})
        bilan[e["nom"]] = e["nombre"]
    # câbles : trois par portée, en chaînette approchée, accrochés aux bouts et au milieu de la traverse
    pos, nrm, tri = [], [], []
    k0 = 0
    for l in lignes:
        if not l["cables"]:
            continue
        pts = l["poteaux"]
        for a, b in zip(pts[:-1], pts[1:]):
            if math.hypot(b["x"] - a["x"], b["y"] - a["y"]) > CABLES["portee_max_m"] or not a.get("cable") or not b.get("cable"):
                continue
            for k_fil in range(3):
                bouts = []
                for o in (a, b):
                    d = np.array(o["dir"])
                    travers = np.array([-d[1], d[0]])                       # en travers de la ligne (est, nord)
                    lat = o["cable"]["ecarts_m"][k_fil]
                    bouts.append(m08.to_gltf(np.array([[o["x"] + travers[0] * lat, o["y"] + travers[1] * lat, 0.0]]), ref).astype(float)[0]
                                 * np.array([1.0, 0.0, 1.0]) + np.array([0.0, o["_g"][1] + o["cable"]["hauteur_m"], 0.0]))
                A, B = bouts
                portee = float(np.linalg.norm(B - A))
                fleche = CABLES["fleche_par_m2"] * portee ** 2
                n = CABLES["segments"]
                t = np.linspace(0.0, 1.0, n + 1)
                axe = A[None, :] + (B - A)[None, :] * t[:, None]
                axe[:, 1] -= 4.0 * fleche * t * (1.0 - t)
                u = (B - A) / max(portee, 1e-9)
                w1 = np.cross(u, [0.0, 1.0, 0.0]); w1 /= max(np.linalg.norm(w1), 1e-9)
                w2 = np.cross(u, w1)
                for i in range(n + 1):
                    for s in range(3):
                        ang = 2.0 * math.pi * s / 3.0
                        r = math.cos(ang) * w1 + math.sin(ang) * w2
                        pos.append(axe[i] + CABLES["rayon_m"] * r); nrm.append(r)
                for i in range(n):
                    for s in range(3):
                        p0, p1, q0, q1 = k0 + 3 * i + s, k0 + 3 * i + (s + 1) % 3, k0 + 3 * (i + 1) + s, k0 + 3 * (i + 1) + (s + 1) % 3
                        tri += [[p0, q0, p1], [p1, q0, q1]]
                k0 += 3 * (n + 1)
    if pos:
        pos, nrm, tri = np.array(pos), np.array(nrm), np.array(tri, np.int64)
        # triangles orientés vers l'extérieur du câble
        fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        dehors = (fn * nrm[tri].sum(1)).sum(1) < 0
        tri[dehors] = tri[dehors][:, [0, 2, 1]]
        if "T_GC_Cable" not in P.vus:
            P.texture("T_GC_Cable", "commun", f"{UE}/Shared/Textures", image_unie(CABLES["couleur"]), ["complet"])
        if "T_GC_ORM_R140M000" not in P.vus:
            P.texture("T_GC_ORM_R140M000", "commun", f"{UE}/Shared/Textures", image_unie((255, 140, 0)), ["complet"])
        P.materiau("MI_GC_Cable", f"{UE}/Shared/Materials", {"couleur": "T_GC_Cable", "orm": "T_GC_ORM_R140M000"}, ["complet"])
        P.maillage(f"SM_{NOM}Cables", "mobilier", f"{UE}/Props/Meshes", pos, nrm, np.zeros((len(pos), 2)), tri, "MI_GC_Cable", ["complet"],
                   extra={"portees": int(k0 // (3 * 3 * (CABLES["segments"] + 1)))})
    objets_en_long(P, ref, sol, mobilier.en_long())
    return bilan


def _boite(a, b, largeur, hauteur):
    """Pavé d'axe a -> b (glTF, m), de section largeur x hauteur : 24 sommets à normales franches, 12 triangles."""
    u = b - a
    L = max(float(np.linalg.norm(u)), 1e-9)
    u = u / L
    haut = np.array([0.0, 1.0, 0.0])
    if abs(float(u @ haut)) > 0.95:                       # pavé vertical (poteau) : sa « hauteur » est horizontale
        haut = np.array([1.0, 0.0, 0.0])
    w = np.cross(u, haut); w /= max(np.linalg.norm(w), 1e-9)
    v = np.cross(w, u)
    c = [a + sx * w * largeur / 2 + sy * v * hauteur / 2 + t * u * L for t in (0, 1) for sy in (-1, 1) for sx in (-1, 1)]
    faces = [((0, 1, 3, 2), -u), ((4, 6, 7, 5), u), ((0, 4, 5, 1), -v), ((2, 3, 7, 6), v), ((0, 2, 6, 4), -w), ((1, 5, 7, 3), w)]
    pos, nrm, tri = [], [], []
    for q, n in faces:
        k = len(pos)
        pts = [c[i] for i in q]
        if float(np.cross(pts[1] - pts[0], pts[2] - pts[0]) @ n) < 0:
            pts = pts[::-1]
        pos += pts; nrm += [n] * 4; tri += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    return pos, nrm, tri


def objets_en_long(P, ref, sol, liste):
    """Rubalises, lisses en bois et barrières de piste : maillages à nous, d'après les tracés de scripts/mobilier.py.

    Rubalise : ruban vertical de RUBALISE["largeur_m"], vu des deux côtés, à rayures rouges et blanches (texture
    répétée), qui pend un peu entre deux appuis. Lisse : poteaux carrés et une ou deux lisses horizontales."""
    def au_sol(p):
        g = m08.to_gltf(np.array([[p["x"], p["y"], p["z_sol"]]]), ref).astype(float)[0]
        zs = sol(np.array([g[0]]), np.array([g[2]]))[0]
        if np.isfinite(zs):
            g[1] = zs
        return g

    lots = {}
    for e in liste:
        pts = [au_sol(p) for p in e["points"]]
        genre = e["genre"]
        pos, nrm, uv, tri = lots.setdefault(genre, ([], [], [], []))
        if genre == "rubalise":
            h, larg = float(e.get("hauteur_m", RUBALISE["hauteur_m"])), RUBALISE["largeur_m"]
            cumul = 0.0
            for A, B in zip(pts[:-1], pts[1:]):
                A, B = A + np.array([0.0, h, 0.0]), B + np.array([0.0, h, 0.0])
                L = float(np.linalg.norm(B - A))
                n = max(2, int(math.ceil(L / 1.5)))
                t = np.linspace(0.0, 1.0, n + 1)
                axe = A[None, :] + (B - A)[None, :] * t[:, None]
                axe[:, 1] -= 4.0 * RUBALISE["fleche_par_m"] * L * t * (1.0 - t)
                d = (B - A) * np.array([1.0, 0.0, 1.0])
                nz = np.cross(d / max(np.linalg.norm(d), 1e-9), [0.0, 1.0, 0.0])
                for face in (1.0, -1.0):                                      # deux faces : le ruban se voit des deux côtés
                    k = len(pos)
                    for i in range(n + 1):
                        for dv, v in ((larg / 2, 0.0), (-larg / 2, 1.0)):
                            pos.append(axe[i] + np.array([0.0, dv, 0.0])); nrm.append(face * nz)
                            uv.append([(cumul + L * t[i]) / RUBALISE["periode_m"], v])
                    for i in range(n):
                        q = [k + 2 * i, k + 2 * i + 1, k + 2 * i + 3, k + 2 * i + 2]
                        if face < 0:
                            q = q[::-1]
                        tri += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
                cumul += L
        else:
            h = float(e.get("hauteur_m", 1.0))
            sec = float(e.get("section_poteau_m", 0.10))
            niveaux = [] if e.get("sans_lisse") else e.get("lisses_a_m") or ([h - 0.08, 0.5 * h] if h >= 0.8 else [h - 0.06])
            for g in pts:
                p, n_, t_ = _boite(g - np.array([0.0, 0.25, 0.0]), g + np.array([0.0, h, 0.0]), sec, sec)
                k = len(pos); pos += p; nrm += n_; tri += [[k + a for a in x] for x in t_]; uv += [[0.5, 0.5]] * len(p)
            for A, B in zip(pts[:-1], pts[1:]):
                for z in niveaux:
                    p, n_, t_ = _boite(A + np.array([0.0, z, 0.0]), B + np.array([0.0, z, 0.0]), 0.04, float(e.get("hauteur_lisse_m", 0.10)))
                    k = len(pos); pos += p; nrm += n_; tri += [[k + a for a in x] for x in t_]; uv += [[0.5, 0.5]] * len(p)
    faits = {}
    for genre, (pos, nrm, uv, tri) in sorted(lots.items()):
        if not pos:
            continue
        pos, nrm, uv, tri = np.array(pos), np.array(nrm), np.array(uv), np.array(tri, np.int64)
        fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        envers = (fn * nrm[tri].sum(1)).sum(1) < 0
        tri[envers] = tri[envers][:, [0, 2, 1]]
        nom = {"rubalise": "RallyTape", "lisse_bois": "WoodRails", "barriere_de_piste": "TrackBarriers"}[genre]
        if genre == "rubalise":
            n = 64                                                            # rayures en biais, une période sur la largeur
            y, x = np.mgrid[0:16, 0:n]
            rouge = ((x + y) // (n // 2)) % 2 == 0
            img = np.where(rouge[:, :, None], np.array(RUBALISE["rouge"], np.uint8), np.array(RUBALISE["blanc"], np.uint8)).astype(np.uint8)
            P.texture("T_GC_RallyTape", "commun", f"{UE}/Shared/Textures", Image.fromarray(img, "RGB"), ["complet"])
        else:
            P.texture(f"T_GC_{nom}", "commun", f"{UE}/Shared/Textures", image_unie(LISSES["couleurs"][genre]), ["complet"])
        if "T_GC_ORM_R200M000" not in P.vus:
            P.texture("T_GC_ORM_R200M000", "commun", f"{UE}/Shared/Textures", image_unie((255, 200, 0)), ["complet"])
        P.materiau(f"MI_GC_{nom}", f"{UE}/Shared/Materials", {"couleur": f"T_GC_{nom}", "orm": "T_GC_ORM_R200M000"}, ["complet"])
        P.maillage(f"SM_{NOM}{nom}", "mobilier", f"{UE}/Props/Meshes", pos, nrm, uv, tri, f"MI_GC_{nom}", ["complet"],
                   extra={"troncons": sum(1 for e in liste if e["genre"] == genre),
                          "longueur_m": round(float(sum(np.linalg.norm(np.diff(np.array([[p["x"], p["y"]] for p in e["points"]]), axis=0), axis=1).sum()
                                                        for e in liste if e["genre"] == genre)), 1)})
        faits[genre] = len(tri)
    if faits:
        print("  objets en long :", {k: f"{v} triangles" for k, v in faits.items()})
    return faits


# --- parois rocheuses ------------------------------------------------------------------------------------
# Parois et talus rocheux du bord de route (data/reference/parois_rocheuses.json), habillés de la roche répétable de
# Bollène (MI_GC_Roche, matieres_du_jeu.json). La roche ÉPOUSE LE RELIEF du relevé laser : c'est le terrain, avancé
# de quelques décimètres vers la route et débité en bancs et en blocs. Le relevé vidéo dit où il y a de la roche, de
# quel genre et jusqu'à quelle hauteur ; le relief dit où le talus monte, et à quelle pente.
# Par genre : avancée devant le terrain, épaisseur des bancs (min, max), part de la largeur d'un banc occupée par son
# front (0,3 : front raide et replat ; 1 : pente continue), décrochement des blocs, longueur des blocs (min, max),
# lacunes (plus la valeur est basse, plus la terre reparaît par plaques entre les roches).
# Essai en jeu du 14/11/2026 (septième version) : teinte juste, mais parois « à retravailler, et leur intégration en bord de
# route » : longs gradins réguliers, trop propres, sommet tranché net, pied posé sur une bande de sol nu, là où la
# reconnaissance montre des bancs fins, fracturés, mangés de terre et de buissons. Pour le genre « lite » : bancs plus
# minces (18 à 42 cm au lieu de 28 à 60), blocs plus courts (0,5 à 1,5 m au lieu de 0,9 à 2,5), front moins en marche
# d'escalier, davantage de lacunes où la terre et la végétation reparaissent ; pas de 25 cm le long de la route pour
# rendre ces blocs ; hauteur du sommet plus irrégulière ; pierres semées au pied (regles_arbres.pieds_de_paroi).
# Test de la douzième version (14/11/2026) : « augmenter le nombre de polygones des parois pour les rendre plus réalistes ».
# Pas de 15 cm le long de la route (25 cm avant) et grain de surface à l'échelle de la main (dx, 0,45 m de longueur d'onde).
# Test de la treizième version (14/11/2026) : « encore assez géométriques, augmente le nombre de polygones » et « parois en
# suspension ». Cinq rangs par banc au lieu de deux (pied, mi-front, arête, replat en deux points), pas de 12,5 cm (10 cm
# dépassait 500 000 triangles), roche portée par le terrain (avancée réduite : 0,35 m au lieu de 0,8 pour « lite »).
# --- Portage de La Sainte Baume, par Mazaugues - Rougiers (11/12/2026 ; DECISIONS 34, 45-46, 52, 62, 68, 78, 80 et 82 de
# La Sainte Baume ; journal/portage_parois_20261128.md de Mazaugues) ------------------------------------------------
# Les parois du Grand Caunet avaient encore les défauts corrigés à La Sainte Baume aux cycles 2 à 9 (« plan gris lisse »
# au-dessus de la hauteur relevée, roche « creuse », traînées, fentes noires, roche « en feuilles », « gros pavés ») :
#   - cycle 2 : au-dessus de la hauteur relevée, la roche monte tant que le masque de roche nue la voit (scripts/outils/
#     roche_nue.py : pente LiDAR, NDVI de l'ortho IRC, pas d'arbre), jusqu'à "hauteur_max_m" ; portée en travers 30 m ;
#     au-dessus de "banc_haut"[0] m, les bancs s'épaississent jusqu'à "banc_haut"[1] fois. Une hauteur corrigée (Street
#     View ou essai : hauteur_corrigee) plafonne cette montée à "plafond_corrige" fois son maximum (cycle 9b) ;
#   - cycle 5 : décrochements, joints verticaux (14 -> 8 cm) et cassures obliques (22 -> 12 cm) réduits ; replat des
#     bancs gardé à hauteur d'arête, pied du banc suivant sans replonger (plus de roche « en feuilles », creuse) ;
#   - cycle 6 : lits plus fins, front penché en arrière de 58 à 80° (recul = épaisseur / tan(angle)), blocs plus courts ;
#   - cycle 9 : décrochement en marche adouci (lite 0,07 m, blocs 0,10 m) et plus de relief continu (ROCHE_RELIEF_CONTINU) ;
#   - cycle 4 : un seul sens pour toute la grille d'une paroi (plus de côtés de blocs invisibles) et texture projetée face
#     par face (uv_par_face : plus de traînées).
# Pas de 15 cm le long de la route, comme à La Sainte Baume (cycle 6) : les lits plus fins et la portée de 30 m multiplient
# déjà les triangles (12,5 cm avant le portage ; Mazaugues l'a gardé). Gardé propre au Grand Caunet : la matière
# (MI_GC_Roche, teinte de matieres_du_jeu.json), sans la roche grise par PK de La Sainte Baume (ROCHE_GRISE_PK, roche_du_pk).
# Les éboulis (61 des 86 parois) ne sont toujours pas maillés.
ROCHE_MASQUE = {"fichier": "data/processed/roche_nue_50cm.tif", "seuil": 0.3, "trou_m": 1.5, "depart_max_m": 3.0,
                "hauteur_max_m": 30.0, "banc_haut": (4.0, 2.2), "lissage": (9, 5), "plafond_corrige": 1.2}
ROCHE = {"pas_m": 0.125, "biseau_m": 7.0, "allonge_m": 6.0, "portee_m": 30.0, "pas_profil_m": 0.1, "enfoui_m": 0.45,
         "epaisseur_m": 0.16, "pente_deg": (9.0, 24.0), "plat_m": (2.0, 0.35), "uv_m": 2.5, "marge_chaussee_m": 0.3,
         "couleur_secours": (188, 182, 168),
         "genres": {"lite": {"avance_m": 0.35, "banc_m": (0.18, 0.42), "front": 0.5, "decroche_m": 0.24, "bloc_m": (0.5, 1.5), "lacunes": 0.30},
                    "blocs": {"avance_m": 0.5, "banc_m": (0.6, 1.1), "front": 0.25, "decroche_m": 0.30, "bloc_m": (1.2, 2.4), "lacunes": 0.2},
                    "eboulis": {"avance_m": 0.45, "banc_m": (0.3, 0.45), "front": 1.0, "decroche_m": 0.22, "bloc_m": (0.6, 1.3), "lacunes": 0.08}}}
ROCHE["genres"]["lite"].update({"banc_m": (0.12, 0.30), "decroche_m": 0.12, "bloc_m": (0.35, 1.1), "front_deg": (58.0, 80.0)})
ROCHE["genres"]["blocs"].update({"banc_m": (0.35, 0.70), "decroche_m": 0.18, "bloc_m": (0.8, 1.8), "front_deg": (62.0, 82.0)})
ROCHE["genres"]["lite"]["decroche_m"] = 0.07      # cycle 9 de La Sainte Baume (« gros pavés rectangulaires »)
ROCHE["genres"]["blocs"]["decroche_m"] = 0.10
ROCHE_RELIEF_CONTINU = {"bosses": 1.35, "grain": 1.5, "de_niveau": 0.7}
# Faces continues (11/12/2026, relevé Street View data/reference/releve_bords_sv.json et captures k1 à k9 de l'essai) : « on
# voit des morceaux de roche ou des petits cailloux çà et là [...] des blocs rocheux entiers, avec de la végétation dessus,
# mais qui restent des blocs. Les vraies parois sont des falaises et des talus rocheux continus ». Trois causes dans la
# nappe d'avant : (1) présence par plaques (« lacunes », bruit fbm) et nulle là où le terrain monte de moins de 24° : de
# l'herbe entre les bancs ; (2) la roche posée SUR le relief du terrain, avancée de 35 cm : son pied part là où le talus
# du MNT commence, souvent à 1-3 m du bord, d'où un gradin de bancs au-dessus d'une bande d'herbe ; (3) dessus des bancs
# drapés jusqu'au talus : gros blocs plats posés sur la pente. Désormais (ROCHE_CONTINUE, toutes les parois maillées) :
#   - un FRONT DE TAILLE part du pied du talus (avancé jusqu'à avance_pied_m vers la route, jamais à moins de o_min_m du
#     bord) et monte, à l'angle qui rejoint le talus à la hauteur voulue, avec au plus replat_max_m de dessus plat ; la roche
#     est le plus haut du front et du terrain (+ epaisseur_m) : une seule face, du fossé jusqu'au haut du talus ;
#   - aucune lacune dans la face ; seuls les bouts (biseau) et le haut s'effacent ; la hauteur ne dépasse pas ce que le talus
#     atteint dans portee_m (plus de plateau de roche au-dessus d'un terrain plus bas) ;
#   - ligne de crête irrégulière : hauteur modulée par blocs (marche_haut), dessus du dernier banc prolongé jusqu'au talus,
#     puis enfoui sous lui (plus d'arête de dalle droite) ;
#   - bancs d'épaisseur inégale (tirage puissance, un banc sur sept épais), front de chaque banc au moins aussi raide que la
#     face (sinon les bancs reculaient en escalier) ;
#   - « craie » (teinte relevée, PK 2 280-2 470, 2 660-3 025 et 3 036-3 186 droite) : calcaire blanc délité, bancs plus
#     épais et cassés, front moins raide, autre matière (MI_GC_Roche_craie, matieres_du_jeu.json).
ROCHE_CONTINUE = {"actif": True, "o_min_m": 0.42, "avance_pied_m": (0.2, 0.55), "replat_max_m": 0.45, "portee_m": 9.0,
                  "angle_deg": (24.0, 80.0), "epaisseur_m": 0.07, "marche_haut": (1.6, 0.42), "fondu_haut_m": 0.25,
                  "banc_epais": (0.14, 2.3), "puissance_banc": 1.7,
                  "craie": {"banc_m": (0.16, 0.42), "bloc_m": (0.3, 0.9), "decroche_m": 0.06, "front_deg": (52.0, 72.0)},
                  "materiau_craie": "MI_GC_Roche_craie"}
# Végétation de la roche (11/12/2026) : garrigue sur la crête, touffes sur les replats des bancs, à la densité relevée par
# Street View (vegetation_sur_roche, 0 à 1). Maillages déjà posés par le Grand Caunet : Willow (GroundCover, sans fondu à la
# caméra, BUISSONS), herbes sèches de HERBES ; Boxthorn (chêne kermès du tapis) seulement à plus de boxthorn_de_m du bord :
# son feuillage a CameraFadeEnable (La Sainte Baume, DECISIONS 67) et s'effacerait au passage de la voiture.
VEG_ROCHE = {"actif": True, "crete_par_m": (0.25, 1.15), "replat_par_m": (0.10, 1.5), "replat_min_m": 0.10, "boxthorn_de_m": 3.5,
             "crete_recul_m": (0.10, 0.55), "defaut_sv": 0.5, "disparition_cm": {"buisson": [15000, 22000], "herbe": [9000, 14000]},
             "buissons": {"/Game/Foliage/GroundCover/Willow/SM_Willow_01": (0.50, 0.30), "/Game/Foliage/GroundCover/Willow/SM_Willow_03a": (0.663, 0.30),
                          "/Game/Foliage/GroundCover/Willow/SM_Willow_03b": (0.49, 0.15), "/Game/Foliage/GroundCover/Willow/SM_Willow_04a": (1.437, 0.25)},
             "boxthorn": {"/Game/Foliage/Trees/Boxthorn/SM_Boxthorn01": 3.481, "/Game/Foliage/Trees/Boxthorn/SM_Boxthorn02": 5.411},
             "hauteur_buisson_m": (0.45, 1.25),
             # touffes : part, échelle (celles de HERBES, un peu plus grandes)
             "herbes": {"/Game/Foliage/GroundCover/DryGrass05/SM_Drygrass05": (0.34, (0.6, 1.1)),
                        "/Game/Foliage/GroundCover/DryGrass06/SM_Drygrass06": (0.26, (0.45, 0.85)),
                        "/Game/Foliage/GroundCover/WildGrass/SM_WildGrass03": (0.22, (1.6, 2.9)),
                        "/Game/Foliage/GroundCover/GreenGrassLong02/SM_GreengrassLong02": (0.18, (0.7, 1.2))}}
# 12/12/2026 : « la qualité est médiocre [...] N'existe-t-il pas des roches modélisées dans le jeu ? ». Les parois relevées
# en roche en place (parois_rocheuses.json, clé « roche_du_jeu », types A, B, C, E du recoupement vidéos / Street View) ne
# sont plus fabriquées : elles sont habillées des parois sculptées de Bollène, posées en acteurs (scripts/roches_du_jeu.py,
# pc/etape2_unreal/outils/relever_roches.py). Matériaux : variantes de MI_BolleneRockfaceTrack0814c (réglages du studio),
# une par teinte et par classe d'échelle (matieres_du_jeu.json : le carrelage de la texture suit l'échelle de la pièce).
ROCHE_DU_JEU = {"actif": True, "seulement": [int(x) for x in __import__("os").environ.get("GC_PAROIS", "").split(",") if x], "materiau": "MI_GC_RocheJeu_{teinte}_{classe:03d}", "dossier": "instances/roches_du_jeu",
                "crete_par_m": (0.30, 0.95), "recul_crete_m": 0.25}
EMPRISES_ROCHE = []          # emprises des faces de roche (Lambert 93), remplies par parois_rocheuses : hors_des_parois


def _alea(i, j, k):
    h = np.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453
    return h - np.floor(h)


def _bruit(u, v, k):
    """Bruit de valeur lissé, entre 0 et 1, reproductible."""
    i, j = np.floor(u), np.floor(v)
    fu, fv = u - i, v - j
    su, sv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    return ((_alea(i, j, k) * (1 - su) + _alea(i + 1, j, k) * su) * (1 - sv)
            + (_alea(i, j + 1, k) * (1 - su) + _alea(i + 1, j + 1, k) * su) * sv)


def _fbm(u, v, k, octaves=4):
    """Somme de bruits de plus en plus fins, centrée sur 0, entre -1 et 1 environ."""
    out, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * (_bruit(u * 2 ** o, v * 2 ** o, k + 17 * o) - 0.5) * 2.0
        tot += amp
        amp *= 0.5
    return out / tot


def materiau_roche(P):
    """Déclare une fois la roche du jeu (MI_GC_Roche), commune aux parois du bord de route et aux falaises des versants."""
    if getattr(P, "_roche_declaree", False):
        return
    P._roche_declaree = True
    if "T_GC_Roche" not in P.vus:
        P.texture("T_GC_Roche", "commun", f"{UE}/Shared/Textures", image_unie(ROCHE["couleur_secours"]), ["complet"])
    if "T_GC_ORM_R230M000" not in P.vus:
        P.texture("T_GC_ORM_R230M000", "commun", f"{UE}/Shared/Textures", image_unie((255, 230, 0)), ["complet"])
    P.materiau("MI_GC_Roche", f"{UE}/Shared/Materials", {"couleur": "T_GC_Roche", "orm": "T_GC_ORM_R230M000"}, ["complet"],
               note="parois rocheuses : parent du jeu MI_BolleneRockfacesParent (factices.json), réglages dans matieres_du_jeu.json")
    # 11/12/2026 : calcaire blanc crayeux des tranchées des PK 2 280-3 186 (relevé Street View), même parent, autre teinte
    P.materiau(ROCHE_CONTINUE["materiau_craie"], f"{UE}/Shared/Materials", {"couleur": "T_GC_Roche", "orm": "T_GC_ORM_R230M000"}, ["complet"],
               note="parois de craie : parent du jeu MI_BolleneRockfacesParent, teinte dans matieres_du_jeu.json (MI_GC_Roche_craie)")


def parois_rocheuses(P, ref, sol):
    """Une nappe de roche par paroi relevée, posée sur le terrain.

    Histoire de la forme (aperçus hors jeu du 13/11/2026, scripts/21_apercu_conducteur.py) : un front dressé à la pente
    et à la hauteur relevées se tenait comme une dalle isolée devant un terrain plus bas, ou sur un sol plat quand le
    relevé était décalé ; la vidéo de reconnaissance montre en fait des talus de roche brisée à la pente du terrain
    (PK 2800, PK 3080), rarement des fronts verticaux. D'où la règle : la roche suit le terrain.
      - profil lisse = terrain avancé de `avance_m` vers la route, plus une épaisseur ;
      - ce profil est débité en bancs horizontaux (front raide, replat), chaque banc en blocs qui avancent ou reculent ;
      - la roche est portée (depuis le 14/11/2026) : pied de chaque front sur le terrain, front à son aplomb, replat drapé
        sur le terrain, jupe à 40 cm sous terre ; aucun sommet visible au-dessus du vide ;
      - la roche s'efface là où le terrain est plat, s'arrête à la hauteur relevée ou là où le talus cesse de monter.
    """
    f = ROOT / "data" / "reference" / "parois_rocheuses.json"
    if not f.exists():
        return 0
    import mobilier
    cfg = json.loads(f.read_text(encoding="utf-8"))
    route = mobilier.Route()
    haut = np.array([0.0, 1.0, 0.0])
    materiau_roche(P)
    # parapets et murs du même côté : la roche, allongée de quelques mètres au-delà du relevé, ne doit pas mordre dessus
    murs = []
    ouvrages = json.loads((ROOT / "data" / "reference" / "ouvrages_parapets.json").read_text(encoding="utf-8"))
    for o in ouvrages["parapets_hors_tablier"] + ouvrages["ouvrages"]:
        for c in ("gauche", "droite"):
            m = o.get(c)
            if isinstance(m, dict) and m.get("type", "aucun") != "aucun" and m.get("rendu") != "roche":
                centre = o.get("pk_centre_m", 0.0)
                murs.append((float(m.get("pk_debut_m", o.get("pk_debut_m", centre - 10.0))), float(m.get("pk_fin_m", o.get("pk_fin_m", centre + 10.0))), c))
    parois_cfg = cfg["parois"]
    if ROCHE_CONTINUE["actif"]:
        # 11/12/2026 : une face continue qui enjambe un pont, une aire ou un débouché de piste est coupée en morceaux (avant,
        # seuls les murs touchant un bout la rognaient). Une aire ne coupe que si elle va plus loin que la roche en travers
        # (la paroi du PK 4 080 est en retrait d'une bande de gravier : gardée).
        aires = json.loads((ROOT / "data" / "reference" / "aires_et_pistes.json").read_text(encoding="utf-8")).get("emprises", [])
        parois_cfg = []
        for e in cfg["parois"]:
            if e["genre"] == "eboulis":
                parois_cfg.append(e)
                continue
            a0 = float(e["pk_debut_m"]) + float(e.get("recalage_pk_m", 0.0))
            a1 = float(e["pk_fin_m"]) + float(e.get("recalage_pk_m", 0.0)) + float(e.get("allonge_m", 0.0))
            if e.get("pk_corrige_m"):
                a0, a1 = (float(x) for x in e["pk_corrige_m"])
            obst = [(x0, x1) for x0, x1, c in murs if c == e["cote"]]
            obst += [(float(r["pk_debut_m"]), float(r["pk_fin_m"])) for r in aires if r["cote"] == e["cote"]
                     and float(r.get("decalage_m", 0.0)) <= float(e["decalage_m"]) + 1.0
                     and float(r.get("decalage_m", 0.0)) + float(r.get("profondeur_m", 0.0)) >= float(e["decalage_m"]) + 2.5]
            morceaux = [(a0, a1)]
            for x0, x1 in obst:
                suite = []
                for m0, m1 in morceaux:
                    if x1 <= m0 + 3.0 or x0 >= m1 - 3.0:       # touche un bout : rogné plus bas, comme avant
                        suite.append((m0, m1))
                        continue
                    suite += [(m0, x0 - 0.5), (x1 + 0.5, m1)]
                morceaux = [(m0, m1) for m0, m1 in suite if m1 - m0 >= 4.0]
            for m0, m1 in morceaux:
                parois_cfg.append(dict(e, pk_debut_m=m0, pk_fin_m=m1, recalage_pk_m=0.0, allonge_m=0.0, pk_corrige_m=None,
                                       morceau=len(morceaux) > 1))
    do = ROCHE["pas_profil_m"]
    n_o = int(round(ROCHE["portee_m"] / do)) + 1
    t0, t1 = (math.tan(math.radians(a)) for a in ROCHE["pente_deg"])
    n_faits, longueur, n_tri = 0, 0.0, 0
    RJ = ROCHE_DU_JEU
    rj_pieces = roches_du_jeu.bibliotheque(SEED) if RJ["actif"] and any(e_.get("roche_du_jeu") for e_ in cfg["parois"]) else []
    rj_usage, rj_poses, rj_bilan = {}, [], []
    # masque de roche nue (portage du cycle 2 de La Sainte Baume) : lu une fois, échantillonné en Lambert 93
    masque = None
    f_m = ROOT / ROCHE_MASQUE["fichier"]
    if f_m.exists():
        import rasterio
        with rasterio.open(f_m) as src:
            masque = (src.read(1).astype(np.float32), src.transform)
    else:
        print(f"  parois rocheuses : {ROCHE_MASQUE['fichier']} absent (scripts/outils/roche_nue.py) : la roche s'arrête à la hauteur relevée")

    def masque_en(x, y):
        if masque is None:
            return np.zeros_like(x)
        m, tr = masque
        c, l = (x - tr.c) / tr.a - 0.5, (y - tr.f) / tr.e - 0.5
        c0, l0 = np.clip(np.floor(c).astype(int), 0, m.shape[1] - 2), np.clip(np.floor(l).astype(int), 0, m.shape[0] - 2)
        fc, fl = np.clip(c - c0, 0, 1), np.clip(l - l0, 0, 1)
        return (m[l0, c0] * (1 - fc) * (1 - fl) + m[l0, c0 + 1] * fc * (1 - fl) + m[l0 + 1, c0] * (1 - fc) * fl
                + m[l0 + 1, c0 + 1] * fc * fl)
    h_monte, bilan_parois = [], []
    VC = ROCHE_CONTINUE
    vegetation, emprises, bilan_faces = [], [], []
    EMPRISES_ROCHE.clear()
    for k, e in enumerate(parois_cfg):
        if e["genre"] == "eboulis":            # rocaille : pas de maillage, sol peint et pierres semées (pierraille_des_talus)
            continue
        continu = VC["actif"]
        g = ROCHE["genres"][e["genre"]]
        if continu and e.get("teinte") == "craie":
            g = dict(g, **VC["craie"])
        if e.get("front_deg"):                 # angle du front propre à une paroi (clé facultative "front_deg")
            g = dict(g, front_deg=tuple(float(x) for x in e["front_deg"]))
        rec = float(e.get("recalage_pk_m", 0.0))
        pk0, pk1, cote = float(e["pk_debut_m"]) + rec, float(e["pk_fin_m"]) + rec + float(e.get("allonge_m", 0.0)), e["cote"]
        if e.get("pk_corrige_m"):                                 # emprise relue sur la reconnaissance : elle l'emporte
            pk0, pk1 = (float(x) for x in e["pk_corrige_m"])
        s_a, s_b = pk0 - ROCHE["allonge_m"], pk1 + ROCHE["allonge_m"]
        bornes = [(x0, x1, c) for x0, x1, c in murs]
        if continu:                            # aires et débouchés de piste : la face ne s'y allonge pas non plus
            bornes += [(float(r["pk_debut_m"]), float(r["pk_fin_m"]), r["cote"]) for r in aires
                       if float(r.get("decalage_m", 0.0)) <= float(e["decalage_m"]) + 1.0
                       and float(r.get("decalage_m", 0.0)) + float(r.get("profondeur_m", 0.0)) >= float(e["decalage_m"]) + 2.5]
        for x0, x1, c in bornes:
            if c == cote and x0 < s_b and x1 > s_a:
                if x1 <= pk0 + 3.0:
                    s_a = max(s_a, x1 + 0.5)
                elif x0 >= pk1 - 3.0:
                    s_b = min(s_b, x0 - 0.5)
        S = np.arange(s_a, s_b + 1e-6, ROCHE["pas_m"])
        ns = len(S)
        if ns < 3:
            continue
        h0, h1 = e.get("hauteur_corrigee_m") or e["hauteur_m"]
        # bord de chaussée, direction vers l'extérieur (horizontale), dans le repère glTF du projet
        B = np.array([m08.to_gltf(np.array([[*route.point(s, cote, 0.0)[:3]]]), ref).astype(float)[0] for s in S])
        B1 = np.array([m08.to_gltf(np.array([[*route.point(s, cote, 1.0)[:3]]]), ref).astype(float)[0] for s in S])
        dehors = (B1 - B) * np.array([1.0, 0.0, 1.0])
        dehors /= np.maximum(np.linalg.norm(dehors, axis=1, keepdims=True), 1e-9)
        fin = np.clip(np.minimum(S - S[0], S[-1] - S) / ROCHE["biseau_m"], 0.0, 1.0)
        fin = fin * fin * (3 - 2 * fin)                                             # la paroi meurt en sifflet à ses bouts
        if continu:
            # hauteur relevée le long du PK (profil_hauteur_m des faces Street View), modulée sans trou : la ligne de crête
            # irrégulière vient des marches par blocs (plus bas), pas d'un creux de 30 % comme avant
            if e.get("profil_hauteur_m"):
                pr_ = np.array(e["profil_hauteur_m"], float)
                H = np.interp(S, pr_[:, 0], pr_[:, 1])
            else:
                H = h0 + (h1 - h0) * _bruit(S / 9.0, 0.0, k)
            H = H * (0.86 + 0.26 * _bruit(S / 2.1, 7.0, k + 2)) * (0.1 + 0.9 * fin)
        else:
            H = (h0 + (h1 - h0) * _bruit(S / 9.0, 0.0, k)) * (0.70 + 0.42 * _bruit(S / 2.1, 7.0, k + 2)) * (0.1 + 0.9 * fin)
        avance = g["avance_m"] * (0.65 + 0.7 * _bruit(S / 7.0, 3.0, k + 4)) * (0.15 + 0.85 * fin)
        # profil du terrain en travers, tous les 10 cm, hauteurs comptées depuis le bord de chaussée
        o0 = ROCHE["marge_chaussee_m"] if continu else max(float(e["decalage_m"]) - 0.8, ROCHE["marge_chaussee_m"])
        OO = o0 + np.arange(n_o + int(round(3.4 / do))) * do
        pts = B[:, None, :] + dehors[:, None, :] * OO[None, :, None]
        T = sol(pts[:, :, 0].ravel(), pts[:, :, 2].ravel()).reshape(ns, len(OO)) - B[:, 1][:, None]
        for i in np.flatnonzero(~np.isfinite(T).all(1)):                            # trous du terrain : prolongés, ou supposés bas
            ok = np.isfinite(T[i])
            T[i] = np.interp(OO, OO[ok], T[i][ok]) if ok.sum() >= 2 else -1.0
        # masque de roche nue le long du même profil (Lambert 93), lissé ; hauteur où la roche nue cesse de monter
        EL = np.array([route.point(s, cote, 0.0)[:2] for s in S])
        EL1 = np.array([route.point(s, cote, 1.0)[:2] for s in S])
        nL = EL1 - EL
        nL /= np.maximum(np.linalg.norm(nL, axis=1, keepdims=True), 1e-9)
        from scipy import ndimage as ndi_m
        ML = masque_en(EL[:, 0:1] + nL[:, 0:1] * OO[None, :], EL[:, 1:2] + nL[:, 1:2] * OO[None, :])
        ML = ndi_m.uniform_filter(ML, size=ROCHE_MASQUE["lissage"], mode="nearest")
        nu = ML > ROCHE_MASQUE["seuil"]
        trou = int(round(ROCHE_MASQUE["trou_m"] / do))
        nu_ferme = ndi_m.binary_closing(nu, structure=np.ones((1, 2 * trou + 1), bool)) | nu
        dep = int(round(ROCHE_MASQUE["depart_max_m"] / do))
        H_masque = np.zeros(ns)
        for i in range(ns):
            if not nu_ferme[i, :dep + 1].any():
                continue
            j0 = int(np.argmax(nu_ferme[i]))
            fin_j = np.flatnonzero(~nu_ferme[i, j0:])
            j1 = j0 + (int(fin_j[0]) if len(fin_j) else nu_ferme.shape[1] - j0) - 1
            H_masque[i] = max(0.0, float(T[i, min(j1, T.shape[1] - 1)]))
        H_masque = ndi_m.uniform_filter1d(ndi_m.maximum_filter1d(H_masque, 9), 25)
        H_rel = H.copy()
        # cycle 9b de La Sainte Baume : une hauteur corrigée (Street View, essai en jeu) fait foi. Le masque de roche nue
        # ne monte alors pas plus haut que 1,2 fois son maximum : au-dessus, l'herbe sèche ou la garrigue passerait pour
        # de la roche nue (Mazaugues, PK 3 065-3 112 gauche : le masque y voyait 2,5 à 3,2 m, la réalité 0,6 à 1,5 m).
        h_corr = hauteur_corrigee(e)
        h_plafond = ROCHE_MASQUE["plafond_corrige"] * max(h_corr) if h_corr else ROCHE_MASQUE["hauteur_max_m"]
        H = np.maximum(H, np.minimum(H_masque, h_plafond) * (0.1 + 0.9 * fin))
        h_monte.append(float(np.median(H - H_rel)))
        if rj_pieces and e.get("roche_du_jeu") and RJ.get("seulement") and int(e["pk_debut_m"]) not in RJ["seulement"]:
            continue                                                        # essais : quelques parois seulement
        if rj_pieces and e.get("roche_du_jeu"):
            # roche du jeu : pièces sculptées de Bollène réglées sur la hauteur RELEVÉE (H_rel : le masque de roche nue ne
            # la remonte pas, les vidéos font foi), le pied à la distance relevée du bord de l'enrobé
            par_ = roches_du_jeu.Paroi(S, B, dehors, H_rel, T, OO, max(float(e["decalage_m"]), ROCHE["marge_chaussee_m"] + 0.08),
                                       e.get("type_releve"), e.get("inclinaison_deg"))
            cle_ = (round(float(e["pk_debut_m"]), 1), cote)
            calage_ = cle_ not in _RJ["poses"]
            if calage_:
                _RJ["poses"][cle_] = roches_du_jeu.poser(par_, rj_pieces, np.random.default_rng(SEED + 311 + k), rj_usage)
            poses_ = _RJ["poses"][cle_]
            front_ = np.full(par_.nb, np.nan)
            crete_h_, crete_o_ = np.full(par_.nb, np.nan), np.full(par_.nb, np.nan)
            nsil_ = int(round(PIED_ROCHE["silhouette_max_m"] / PIED_ROCHE["silhouette_pas_m"])) + 1
            sil_ = np.full((par_.nb, nsil_), -np.inf)
            teinte_ = e.get("teinte", "gris")
            v_sv_ = _vegetation_sur_roche(S, cote)
            rng_c = np.random.default_rng(SEED + 331 + k)
            q_c, s_c, o_c, d_c = [], [], [], []
            h_vues, o_mins, profil_ = [], [], {}
            for po in poses_:
                lec = roches_du_jeu.lecture(par_, po, degager=calage_)
                if calage_:                                                 # premier point de roche au-dessus du sol, par tranche
                    i_w, o_w, h_w, _ = par_.lire(lec["W"])
                    b_w = np.minimum(i_w // par_.par_m, par_.nb - 1)
                    m_w = (h_w > 0.03) & (h_w < 0.9)
                    f_w = np.full(par_.nb, np.inf)
                    np.minimum.at(f_w, b_w[m_w], o_w[m_w])
                    front_ = np.fmin(front_, np.where(np.isfinite(f_w), f_w, np.nan))
                    # crête : point le plus haut de la pièce dans chaque tranche (hauteur au-dessus du bord, décalage)
                    m_c = (o_w > -0.5) & (o_w < 8.0)
                    hm = np.full(par_.nb, -np.inf)
                    np.maximum.at(hm, b_w[m_c], h_w[m_c])
                    for bb in np.flatnonzero(np.isfinite(hm) & (hm > np.nan_to_num(crete_h_, nan=-1.0))):
                        sel = m_c & (b_w == bb) & (h_w >= hm[bb] - 0.15)
                        crete_h_[bb], crete_o_[bb] = hm[bb], float(o_w[sel].max())
                    ob_ = np.clip((o_w / PIED_ROCHE["silhouette_pas_m"]).astype(int), 0, nsil_ - 1)
                    np.maximum.at(sil_, (b_w[m_c], ob_[m_c]), h_w[m_c])
                pc_ = po["piece"]
                cl_ = roches_du_jeu.classe(po["s"])
                im_ = (po["i0"] + po["i1"]) // 2
                rj_poses.append({"maillage_jeu": pc_.m["chemin"], "nom": pc_.nom, "materiau": RJ["materiau"].format(teinte=teinte_, classe=int(round(100 * cl_))),
                                 "pos_cm": [round(100.0 * float(x), 1) for x in lec["pos_U"]], "lacet_deg": round(lec["lacet"], 3),
                                 "tangage_deg": round(lec["tangage"], 3), "roulis_deg": round(lec["roulis"], 3), "echelle": round(po["s"], 4),
                                 "pk_m": round(float(S[im_]), 1), "cote": cote, "paroi": f"{e['pk_debut_m']:.0f}-{e['pk_fin_m']:.0f}",
                                 "type": par_.type, "teinte": teinte_, "triangles": pc_.n_tri, "note": round(po["note"], 3),
                                 "ecart_pied_m": round(po["rms_pied"], 2), "ecart_hauteur_m": round(po["rms_hauteur"], 2),
                                 "bas_visible": round(po["flottant"], 3), "inclinaison_deg": round(po["incl"], 1),
                                 "recule_m": round(po["recule"], 2), "masque_par_le_terrain": round(lec["masque"], 2),
                                 "visible": round(lec["visible"], 2)})
                n_tri += pc_.n_tri
                tr_ = lec["tranches"]
                ks_ = sorted(tr_)
                if hasattr(P, "roche_du_jeu"):                              # aperçus hors jeu : la forme posée
                    P.roche_du_jeu(lec["W"][:, [0, 2, 1]], pc_.F)
                if len(ks_) >= 2:
                    ii_ = np.minimum(np.array(ks_) * par_.par_m + par_.par_m // 2, ns - 1)
                    lo_ = EL[ii_] + nL[ii_] * (np.array([tr_[k_]["pied_o"] for k_ in ks_]) - 0.15)[:, None]
                    hi_ = EL[ii_] + nL[ii_] * (np.array([max(tr_[k_]["crete_o"], tr_[k_]["o_max"]) for k_ in ks_]) + 0.5)[:, None]
                    poly = shapely.Polygon(np.vstack([lo_, hi_[::-1]])).buffer(0.4)
                    if not poly.is_empty:
                        EMPRISES_ROCHE.append(poly)
                        emprises.append({"type": "Feature", "geometry": shapely.geometry.mapping(poly),
                                         "properties": {"pk": [round(float(S[ii_[0]]), 1), round(float(S[ii_[-1]]), 1)], "cote": cote,
                                                        "hauteur_max_m": round(lec["h_max"], 2), "teinte": teinte_, "roche_du_jeu": pc_.nom}})
                for k_ in ks_:                                              # garrigue juste derrière la crête
                    i_ = min(k_ * par_.par_m + par_.par_m // 2, ns - 1)
                    p_ = RJ["crete_par_m"][0] + (RJ["crete_par_m"][1] - RJ["crete_par_m"][0]) * float(v_sv_[i_])
                    if tr_[k_]["crete_h"] > 0.35 and rng_c.random() < p_:
                        u_ = tr_[k_]["crete_U"]
                        q_c.append(np.array([u_[0], u_[2] - 0.05, u_[1]]) + dehors[i_] * RJ["recul_crete_m"])
                        s_c.append(float(S[i_]))
                        o_c.append(tr_[k_]["crete_o"] + RJ["recul_crete_m"])
                        d_c.append(min(tr_[k_]["crete_h"], 2.5))
                    h_vues.append(tr_[k_]["crete_h"])
                    c_ = profil_.setdefault(int(k_), [9.0, 0.0, 9.0])
                    c_[0], c_[1], c_[2] = min(c_[0], tr_[k_]["pied_o"]), max(c_[1], tr_[k_]["crete_h"]), min(c_[2], tr_[k_]["pied_h"])
                if lec["o_min"] is not None:
                    o_mins.append(lec["o_min"])
            if calage_:
                sil_ = np.maximum.accumulate(sil_, axis=1)                    # point le plus haut devant chaque décalage
                sil_[~np.isfinite(sil_)] = np.inf
                _RJ["fronts"][cle_] = (S[np.minimum(np.arange(par_.nb) * par_.par_m + par_.par_m // 2, ns - 1)], front_,
                                       crete_o_, crete_h_, sil_)
            if q_c:
                vegetation.append(("crete", np.array(q_c), np.array(s_c), np.array(o_c), np.array(d_c)))
            rj_bilan.append({"paroi": f"{e['pk_debut_m']:.0f}-{e['pk_fin_m']:.0f} {cote}", "type": par_.type, "pieces": len(poses_),
                             "hauteur_voulue_m": [round(float(np.quantile(H_rel, 0.2)), 2), round(float(H_rel.max()), 2)],
                             "hauteur_vue_mediane_m": round(float(np.median(h_vues)), 2) if h_vues else 0.0,
                             "hauteur_vue_max_m": round(float(np.max(h_vues)), 2) if h_vues else 0.0,
                             "pied_min_m": round(float(min(o_mins)), 2) if o_mins else None,
                             "ecart_pied_m": round(float(np.mean([p_["rms_pied"] for p_ in poses_])), 2) if poses_ else None,
                             "ecart_hauteur_m": round(float(np.mean([p_["rms_hauteur"] for p_ in poses_])), 2) if poses_ else None,
                             "bas_visible_max": round(float(max(p_["flottant"] for p_ in poses_)), 3) if poses_ else None,
                             # par tranche de 1 m : PK, pied visible (m du bord), crête visible, hauteur voulue, et hauteur du
                             # point de roche visible le plus bas au-dessus du bord de l'enrobé (m) : la roche doit sortir du sol
                             "profil": [[round(float(S[min(k_ * par_.par_m, ns - 1)]), 0), round(profil_[k_][0], 2) if k_ in profil_ else None,
                                         round(profil_[k_][1], 2) if k_ in profil_ else 0.0, round(float(par_.Hb[k_]), 2),
                                         round(profil_[k_][2], 2) if k_ in profil_ else None]
                                        for k_ in range(par_.nb)]})
            n_faits += 1
            longueur += pk1 - pk0
            continue
        bilan_parois.append((f"{e['pk_debut_m']}-{e['pk_fin_m']} {cote}", float(np.median(H_rel)), float(np.median(H)),
                             float(H.max()), bool(h_corr)))

        def masque_a(o):
            """Part de roche nue au décalage `o` (par station)."""
            x = np.clip((np.asarray(o, float) - o0) / do, 0, ML.shape[1] - 1.001)
            i = np.floor(x).astype(int)
            r = x - i
            return ML[np.arange(ns), i] * (1 - r) + ML[np.arange(ns), i + 1] * r
        cols = np.arange(n_o)[None, :]

        def terrain(dec):
            """Terrain à (décalage de la grille + dec), dec étant donné par station."""
            x = cols + (np.asarray(dec, float) / do)[:, None]
            i = np.clip(np.floor(x).astype(int), 0, T.shape[1] - 2)
            r = np.clip(x - i, 0.0, 1.0)
            return np.take_along_axis(T, i, 1) * (1 - r) + np.take_along_axis(T, i + 1, 1) * r

        un = np.ones(ns)
        zS = terrain(avance) + ROCHE["epaisseur_m"] * (0.2 + 0.8 * fin)[:, None]    # profil lisse de la roche
        zM = np.maximum.accumulate(zS, axis=1)
        pente = terrain(0.5 * un) - terrain(-0.5 * un)                              # montée du terrain sur 1 m, sous la roche
        W = np.clip((pente - t0) / (t1 - t0), 0.0, 1.0)
        W = W * W * (3 - 2 * W)                                                     # 0 sur le plat, 1 sur un vrai talus
        # la roche finit là où, le talus une fois commencé, le terrain ne monte plus (ROCHE["plat_m"])
        commence = np.maximum.accumulate(W > 0.5, axis=1)
        fini = commence & ((terrain(avance + ROCHE["plat_m"][0]) - terrain(avance)) < ROCHE["plat_m"][1])
        i_fin = np.where(fini.any(1), fini.argmax(1), n_o - 1)
        i_fin = np.where(commence.any(1), i_fin, 0)
        r_ns = np.arange(ns)
        z_top = np.minimum(H, zM[r_ns, i_fin])

        def ou(niveau):
            """Rang (fractionnaire) du premier point du profil qui atteint `niveau` (par station)."""
            atteint = zM >= niveau[:, None]
            j = np.where(atteint.any(1), atteint.argmax(1), n_o - 1)
            jm = np.maximum(j - 1, 0)
            za, zb_ = zM[r_ns, jm], zM[r_ns, j]
            r = np.where(zb_ - za > 1e-6, np.clip((niveau - za) / np.maximum(zb_ - za, 1e-6), 0.0, 1.0), 1.0)
            return np.where(j == 0, 0.0, jm + r)

        def en(x, champ):
            """Valeur de `champ` (stations x rangs) au rang fractionnaire x."""
            i = np.clip(np.floor(x).astype(int), 0, n_o - 2)
            r = np.clip(x - i, 0.0, 1.0)
            return champ[r_ns, i] * (1 - r) + champ[r_ns, i + 1] * r

        # bancs : épaisseurs inégales, léger pendage le long de la route, joints qui ondulent
        bords = [-ROCHE["enfoui_m"]]
        while bords[-1] < float(H.max()) + 0.2:
            n = len(bords)
            haut_f = 1.0 + (ROCHE_MASQUE["banc_haut"][1] - 1.0) * min(max((bords[-1] - ROCHE_MASQUE["banc_haut"][0]) / 4.0, 0.0), 1.0)
            bords.append(bords[-1] + haut_f * (g["banc_m"][0] + (g["banc_m"][1] - g["banc_m"][0]) * float(_alea(n, 0.0, k + 13))))
        pendage = (float(_alea(k, 5.0, 3.0)) - 0.5) * 0.04
        penche = pendage * (S - S.mean())
        x_top = ou(z_top)
        rangs, rentres, attente = [], [], []

        def sol_en(o):
            """Terrain (hauteur depuis le bord de chaussée) au décalage `o` (par station)."""
            x = (np.asarray(o, float) - o0) / do
            i = np.clip(np.floor(x).astype(int), 0, T.shape[1] - 2)
            r = np.clip(x - i, 0.0, 1.0)
            return T[r_ns, i] * (1 - r) + T[r_ns, i + 1] * r

        if continu:
            # Face continue (ROCHE_CONTINUE, 11/12/2026) : front de taille du pied du talus jusqu'à la hauteur voulue.
            Tg = T[:, :n_o]
            TM = np.maximum.accumulate(Tg, axis=1)              # talus sans ses creux (fossé) : il ne fait que monter
            OOg = OO[:n_o]
            monte_ = TM >= TM[:, :1] + 0.10                     # pied : là où le talus a monté de 10 cm, avancé vers la route
            j_p = np.where(monte_.any(1), monte_.argmax(1), n_o - 1)
            ap0, ap1 = VC["avance_pied_m"]
            o_pied = np.maximum(OOg[j_p] - (ap0 + (ap1 - ap0) * _bruit(S / 5.0, 11.0, k + 61)), VC["o_min_m"])
            j_o = np.clip(np.round((o_pied - o0) / do).astype(int), 0, n_o - 1)
            z_pied0 = TM[r_ns, j_o]
            # pas plus haut que le talus ne monte dans portee_m : jamais de plateau de roche au-dessus d'un terrain plus bas
            j_r = np.clip(np.round((o_pied + VC["portee_m"] - o0) / do).astype(int), 0, n_o - 1)
            H_e = np.minimum(H, TM[r_ns, j_r] + 0.15)
            # ligne de crête irrégulière : par blocs de longueur inégale, la crête descend d'une part de sa hauteur
            Lm, fr_m = VC["marche_haut"]
            u_m = S / Lm + 3.1 * float(_alea(k, 3.0, 9.0)) + 0.5 * (_bruit(S / 2.7, 5.0, k + 63) - 0.5) * 2.0
            H_e = H_e * (1.0 - fr_m * _alea(np.floor(u_m), 1.0, k + 65) ** 2.2 * np.clip((H_e - 0.3) / 0.6, 0.0, 1.0))
            H_e = np.maximum(H_e + 0.04 * _fbm(S / 0.45, 2.0, k + 67, 2), 0.0)
            atteint = TM >= (H_e - 0.02)[:, None]
            o_haut = OOg[np.where(atteint.any(1), atteint.argmax(1), n_o - 1)]
            run = np.maximum(o_haut - VC["replat_max_m"] - o_pied, 0.03)
            alpha = np.clip(np.arctan2(np.maximum(H_e - z_pied0, 0.0), run), *np.radians(VC["angle_deg"]))
            F = z_pied0[:, None] + (OOg[None, :] - o_pied[:, None]) * np.tan(alpha)[:, None]
            zS = np.maximum(Tg + VC["epaisseur_m"], np.minimum(F, H_e[:, None]))
            zS = np.where(OOg[None, :] >= o_pied[:, None] - 1e-6, zS, -ROCHE["enfoui_m"] - 1.0)
            zM = np.maximum.accumulate(zS, axis=1)
            W = np.ones_like(zM)
            z_top = np.minimum(H_e, zM[:, -1])
            x_top = ou(z_top)
            atteint = TM >= (z_top - 0.03)[:, None]
            o_crete = np.maximum(OOg[np.where(atteint.any(1), atteint.argmax(1), n_o - 1)], o0 + x_top * do + 0.05)
            # bancs d'épaisseur inégale : tirage en puissance (surtout fins), un sur sept épais
            bords = [-ROCHE["enfoui_m"]]
            while bords[-1] < float(z_top.max()) + 0.2:
                n = len(bords)
                ep_ = g["banc_m"][0] + (g["banc_m"][1] - g["banc_m"][0]) * float(_alea(n, 0.0, k + 13)) ** VC["puissance_banc"]
                if float(_alea(n, 4.0, k + 17)) < VC["banc_epais"][0]:
                    ep_ *= VC["banc_epais"][1]
                haut_f = 1.0 + (ROCHE_MASQUE["banc_haut"][1] - 1.0) * min(max((bords[-1] - ROCHE_MASQUE["banc_haut"][0]) / 4.0, 0.0), 1.0)
                bords.append(bords[-1] + haut_f * ep_)
            # pendage borné : la pente linéaire d'avant (±2 % sur toute la paroi) décalait les bancs de ±2 m sur une face
            # de 200 m (bancs sous terre d'un côté, au-dessus du talus de l'autre) ; ici une ondulation lente de ±25 cm
            penche = 0.25 * _fbm(S / 45.0, 0.3 * k, k + 69, 2) + pendage * np.clip(S - S.mean(), -8.0, 8.0)
            replats_ = []

        # Essai de la treizième version (14/11/2026) : « parois en suspension », « la roche est parfois trop à droite du
        # sol ». La nappe était le terrain AVANCÉ de 0,8 m vers la route, chaque bloc décroché encore de ±0,38 m : une
        # coque tenue en l'air devant le talus, dalles en surplomb au-dessus du vide (vidéo PK 1100, 3990 ; contrôle :
        # 85 % des sommets visibles sans rien dessous, vide médian 0,58 m). Depuis, la roche est PORTÉE : chaque front de
        # banc a son pied sur le terrain et monte à l'aplomb de ce pied, chaque replat est drapé sur le terrain à moins
        # de 5 cm ; les décrochements ne font qu'avancer un pied sur un terrain plus bas (le front est plus haut) ou le
        # reculer dans le talus, jamais en surplomb ; d'une colonne à l'autre les rangs ne reviennent jamais vers la route.
        # Le banc est rendu en cinq rangs : pied, front cassé à mi-hauteur, arête, replat en deux points.
        o_prec = [None]

        def rang(o, z_roche, niveau, rentre, plein=1.0, sous=0.12, monte=False):
            """Un rang de la nappe. `o` est poussé pour ne jamais revenir vers la route ; `plein` : présence propre au rang ;
            `sous` : profondeur sous le terrain où le rang s'enfouit là où la roche est absente ; `monte` : le rang ne
            descend pas sous le précédent (front d'un banc : une présence inégale ne doit pas le replier en surplomb)."""
            o = np.maximum(o, ROCHE["marge_chaussee_m"])
            if o_prec[0] is not None:
                o = np.maximum(o, o_prec[0] + 0.005)
            o_prec[0] = o
            x = (o - o0) / do
            # présence : nulle sur le plat, et par plaques ailleurs (la roche affleure entre la terre et les touffes)
            plaque = np.clip((_fbm(S / 4.5, niveau / 1.6 + 2.3 * k, k + 31, 3) + g["lacunes"]) / 0.2, 0.0, 1.0)
            if continu:                        # face continue : ni plaques ni plat, seuls les bouts s'effacent
                plaque = 1.0
            w = en(np.minimum(x, n_o - 1.0), W) * plaque * plaque * (3 - 2 * plaque) * plein * bout
            # cycle 2 de La Sainte Baume : au-dessus de la hauteur relevée, la roche n'est là que si le masque la voit nue
            mq = np.clip((masque_a(o) - 0.15) / 0.35, 0.0, 1.0)
            w = w * np.where(niveau > H_rel, mq * mq * (3 - 2 * mq), 1.0)
            t = sol_en(o)
            attente.append((o, np.where(rentre, t - 0.15, z_roche), t - sous, np.where(rentre, 0.0, w), rentre, monte))
            return o

        bout = np.clip((fin - 0.03) / 0.3, 0.0, 1.0)              # la roche s'enfouit aux deux bouts : pas de tranche en l'air
        rang(np.full(ns, o0), 0.0, bords[0], np.zeros(ns, bool), 0.0, sous=0.40)   # jupe : 40 cm sous le terrain, sous chaque colonne
        ampl = np.clip(avance / g["avance_m"], 0.15, 1.0)
        o_rentre = o0 + (x_top + 0.3 / do) * do
        if continu:                            # au-dessus de la crête, la nappe s'enfouit là où le talus la rejoint
            o_rentre = o_crete + 0.25
        z_replat = [None]
        for n in range(len(bords) - 1):
            ep = bords[n + 1] - bords[n]
            # joints de banc qui ondulent : grande ondulation, ondulation moyenne, et un fin tremblé de l'arête
            joint = lambda m: (0.14 * (_bruit(S / 8.0, 0.37 * m, k + 12) - 0.5) * 2.0 + 0.09 * (_bruit(S / 1.9, 0.61 * m, k + 29) - 0.5) * 2.0  # noqa: E731
                               + 0.035 * _fbm(S / 0.55, 0.83 * m + k, k + 47, 2))
            bas, hautb = bords[n] + penche + joint(n), bords[n + 1] + penche + joint(n + 1)
            long_bloc = g["bloc_m"][0] + (g["bloc_m"][1] - g["bloc_m"][0]) * float(_alea(n, 0.0, k + 14))
            u = S / long_bloc + 3.7 * float(_alea(n, 1.0, k + 15)) + 0.45 * (_bruit(S / 3.3, 1.7 * n, k + 28) - 0.5) * 2.0   # blocs de longueur inégale
            bloc = np.floor(u)
            dx = g["decroche_m"] * (_alea(bloc, float(n), k + 5) - 0.5) * 2.0                 # chaque bloc avance ou recule d'un coup
            dx += g["decroche_m"] * 0.8 * (_alea(bloc, float(n), k + 27) - 0.5) * 2.0 * (u % 1.0 - 0.5)   # et se présente de biais
            oblique = (S + 1.6 * bords[n] + 0.8 * n) / 6.1 + float(_alea(k, 9.0, 4.0))
            dx -= 0.12 * np.clip((np.abs(oblique % 1.0 - 0.5) * 2.0 - 0.9) / 0.1, 0.0, 1.0)   # grandes cassures obliques (0,22 avant le portage)
            de_niveau = 0.07 * ROCHE_RELIEF_CONTINU["de_niveau"] * (_alea(bloc, n + 0.5, k + 19) - 0.5) * 2.0   # dessus des blocs inégaux
            dx += 0.10 * (float(_alea(n, 2.0, k + 16)) - 0.5) * 2.0                          # un banc entier en saillie ou en retrait
            dx += 0.25 * ROCHE_RELIEF_CONTINU["bosses"] * _fbm(S / 2.6, 0.6 * n + 3.1 * k, k)   # grandes bosses
            dx += 0.07 * ROCHE_RELIEF_CONTINU["grain"] * _fbm(S / 0.45, 1.3 * n + 0.7 * k, k + 41, 2)   # grain : arêtes et éclats
            dx -= 0.08 * np.clip((np.abs(u % 1.0 - 0.5) * 2.0 - 0.86) / 0.14, 0.0, 1.0)      # joints verticaux en creux (0,14 avant : fentes noires)
            dx *= ampl
            if continu:                        # face continue : décrochements et bosses moindres (sinon les bancs reculent en escalier)
                # et seulement vers la route : un bloc en retrait s'enfonçait dans le talus (sur une face à 60°, 30 cm de
                # retrait enterrent le banc de 50 cm) ; un bloc en saillie garde son pied sur le terrain (z_pied)
                dx = np.maximum(0.6 * dx, -0.03) + 0.04
            rentre = bas > z_top
            niv = 0.5 * (bas + hautb)
            # pied : là où le profil de la roche atteint le bas du banc, avancé ou reculé du décrochement, posé SUR le
            # terrain à cet endroit (un bloc avancé descend plus bas, il ne flotte pas)
            o_f = o0 + ou(np.minimum(bas, z_top)) * do - dx
            if continu:
                # face continue : chaque banc est ACCROCHÉ à la face (son arête là où la face atteint le haut du banc), son
                # pied avancé du recul de son front. Avant, chaque rang partait du précédent (+ recul + replat minimal) :
                # sur une face raide de bancs fins, la dérive atteignait 0,7 m et la roche passait sous le talus.
                fd0_, fd1_ = g["front_deg"]
                ang_c = np.radians(fd0_ + (fd1_ - fd0_) * _bruit(S / 1.7, 1.3 * n + 0.2 * k, k + 71))
                ang_c = np.minimum(np.maximum(ang_c, alpha + 0.035), np.radians(86.0))
                o_ar_c = o0 + ou(np.minimum(hautb, z_top)) * do - dx
                o_f = np.minimum(o_f, o_ar_c - ep / np.tan(ang_c))
            o_f = np.where(rentre, np.maximum(o_rentre, o_f), o_f)
            o_f = np.maximum(np.maximum(o_f, o_prec[0] + 0.005), ROCHE["marge_chaussee_m"])
            z_pied = np.minimum(bas, sol_en(o_f)) - 0.03
            if z_replat[0] is not None:      # cycle 5 : le pied du banc suivant ne replonge pas sous le replat (pas de creux)
                z_pied = np.where(rentre, z_pied, np.maximum(z_pied, z_replat[0] - 0.06))
            rang(o_f, z_pied, niv, rentre)
            # arête : hauteur du banc, au plus la hauteur relevée ; un front ne dépasse pas 1,3 fois son banc au-dessus de son pied (sinon lame mince)
            z_ar = np.minimum(hautb + de_niveau, z_top + 0.04)
            z_ar = np.clip(z_ar, z_pied, z_pied + 1.3 * ep + 0.05)
            # front cassé : un point à mi-hauteur (hauteur et aplomb qui varient), chaque facette penchée de -2 à +4,5 cm
            fr = 0.5 + 0.22 * _fbm(S / 0.7, 1.9 * n + 0.4 * k, k + 51, 2)
            pen1 = 0.0125 + 0.0325 * _fbm(S / 0.5, 2.3 * n + k, k + 53, 2)
            pen2 = 0.0125 + 0.0325 * _fbm(S / 0.4, 2.9 * n + k, k + 57, 2)
            if "front_deg" in g:                 # cycle 6 : front penché, recul = épaisseur / tan(angle)
                fd0, fd1 = g["front_deg"]
                ang = np.radians(fd0 + (fd1 - fd0) * _bruit(S / 1.7, 1.3 * n + 0.2 * k, k + 71))
                if continu:                    # front du banc au moins aussi raide que la face
                    ang = np.minimum(np.maximum(ang, alpha + 0.035), np.radians(86.0))
                recul = ep / np.tan(ang)
                pen1 = recul * fr + 0.6 * pen1 - 0.0075
                pen2 = recul * (1.0 - fr) + 0.6 * pen2 - 0.0075
            z_mi = z_pied + (z_ar - z_pied) * fr + 0.02 * _fbm(S / 0.3, 3.1 * n + k, k + 59, 2)
            z_mi = np.clip(z_mi, z_pied, z_ar)
            if continu:                          # front du banc : du pied à l'arête accrochée à la face, cassé à mi-hauteur
                rec_c = np.clip(o_ar_c - o_f, 0.0, ep / np.tan(ang_c))       # l'arête ne passe pas derrière la face
                pen1 = np.maximum(rec_c * fr + 0.3 * (pen1 - 0.0125), 0.0)
                pen2 = np.maximum(rec_c * (1.0 - fr) + 0.3 * (pen2 - 0.0125), 0.0)
            o_m = rang(o_f + pen1, z_mi, niv + 0.07, rentre, monte=True)
            o_a = rang(o_m + pen2, z_ar, niv + 0.14, rentre, monte=True)
            # replat : drapé sur le terrain (de 2 cm dessous à 1 cm dessus) jusqu'au pied du banc suivant, en deux points inégaux
            o_fin = np.maximum(o0 + ou(np.minimum(z_ar, z_top)) * do, o_a + 0.04)
            if continu:                          # jusqu'au pied probable du banc suivant (face au-dessus, moins son recul)
                o_fin = np.maximum(o0 + ou(np.minimum(hautb + ep, z_top)) * do - ep / np.tan(ang_c), o_a + 0.015)
            o_fin = np.where(rentre, o_a + 0.04, o_fin)
            if continu:                        # dernier banc : son dessus va jusqu'au talus (crête fondue, pas d'arête de dalle)
                dernier = ~rentre & (hautb > z_top)
                o_fin = np.where(dernier, np.maximum(o_fin, o_crete), o_fin)
                replats_.append((o_a.copy(), z_ar.copy(), o_fin.copy(), rentre.copy(), dernier))
            for q, kk in ((0.38, 61), (0.74, 67)):
                qq = np.clip(q + 0.16 * _fbm(S / 0.6, 1.7 * n + 0.3 * kk, k + kk, 2), 0.1, 0.92)
                o_q = o_a + (o_fin - o_a) * qq
                z_q = np.minimum(sol_en(o_q) - 0.02 + 0.03 * _bruit(S / 0.35, 2.1 * n + kk, k + kk + 1), z_ar)
                # Cycle 5 (roche « en feuilles », « impression de vide ») : entre l'arête et le point où le talus la rejoint,
                # le terrain est plus bas que l'arête ; le replat drapé sur lui redescendait, et chaque arête devenait une
                # lame mince devant un creux noir. Le dessus du banc reste un replat, à quelques centimètres sous l'arête.
                z_q = np.maximum(z_q, z_ar - 0.03 - 0.05 * qq * _bruit(S / 0.5, 1.3 * n + kk, k + kk + 2))
                rang(o_q, z_q, niv + 0.2, rentre)
            z_replat[0] = z_q
        if continu:
            # végétation de la roche (VEG_ROCHE) : places sur la crête (juste derrière, sur le talus) et sur les replats
            # des bancs assez profonds ; densité d'après la couverture relevée par Street View (vegetation_sur_roche)
            vis = (bout > 0.6) & (z_top > 0.25)
            v_sv = _vegetation_sur_roche(S, cote)
            rng_v = np.random.default_rng(SEED + 171 + k)
            pas_s = ROCHE["pas_m"]
            c0_, c1_ = VEG_ROCHE["crete_par_m"]
            ic = np.flatnonzero(vis & (rng_v.random(ns) < (c0_ + (c1_ - c0_) * v_sv) * pas_s))
            if len(ic):
                r0_, r1_ = VEG_ROCHE["crete_recul_m"]
                o_v = o_crete + rng_v.uniform(r0_, r1_, ns)
                oc, zc = o_v[ic], sol_en(o_v)[ic]
                vegetation.append(("crete", B[ic] + dehors[ic] * oc[:, None] + haut[None, :] * (zc - 0.05)[:, None], S[ic], oc,
                                   np.minimum(z_top[ic], 2.5)))
            p0_, p1_ = VEG_ROCHE["replat_par_m"]
            for o_a_, z_ar_, o_fin_, rentre_, dernier_ in replats_:
                prof = o_fin_ - o_a_
                ok_ = vis & ~rentre_ & ~dernier_ & (prof >= VEG_ROCHE["replat_min_m"]) & (z_ar_ > 0.12)
                ip = np.flatnonzero(ok_ & (rng_v.random(ns) < (p0_ + (p1_ - p0_) * v_sv) * pas_s * np.clip(prof / 0.3, 0.0, 1.0)))
                if len(ip):
                    op = o_a_[ip] + prof[ip] * rng_v.uniform(0.3, 0.7, len(ip))
                    vegetation.append(("replat", B[ip] + dehors[ip] * op[:, None] + haut[None, :] * (z_ar_[ip] - 0.02)[:, None], S[ip], op,
                                       np.minimum(prof[ip], 0.6)))
            # emprise de la face (Lambert 93) : du pied au talus derrière la crête, là où elle se montre
            vu = (bout > 0.05) & (z_top > 0.15)
            if vu.sum() >= 3:
                lo = EL[vu] + nL[vu] * (o_pied[vu] - 0.15)[:, None]
                hi = EL[vu] + nL[vu] * (o_crete[vu] + 0.6)[:, None]
                poly = shapely.Polygon(np.vstack([lo, hi[::-1]])).buffer(0)
                if not poly.is_empty:
                    EMPRISES_ROCHE.append(poly)
                    emprises.append({"type": "Feature", "geometry": shapely.geometry.mapping(poly),
                                     "properties": {"pk": [round(float(S[vu][0]), 1), round(float(S[vu][-1]), 1)], "cote": cote,
                                                    "hauteur_max_m": round(float(z_top.max()), 2), "teinte": e.get("teinte", "gris")}})
            bilan_faces.append({"paroi": f"{e['pk_debut_m']:.0f}-{e['pk_fin_m']:.0f} {cote}", "pk": (float(pk0), float(pk1)),
                                "cote": cote, "teinte": e.get("teinte", "gris"),
                                "longueur_vue_m": float(vu.sum() * ROCHE["pas_m"]),
                                "hauteur_mediane_m": float(np.median(z_top[vu])) if vu.any() else 0.0,
                                "hauteur_max_m": float(z_top.max()), "pied_median_m": float(np.median(o_pied[vu])) if vu.any() else 0.0,
                                "angle_median_deg": float(np.degrees(np.median(alpha[vu]))) if vu.any() else 0.0,
                                "pied_min_m": float(o_pied.min())})
        # Présence adoucie d'un rang et d'une station à l'autre. Vu en jeu le 13/11/2026 (quatrième version, PK 2000) : une
        # pointe de roche isolée, dressée comme une tente. C'était un sommet visible seul au milieu de voisins enfouis ;
        # la présence d'un sommet ne peut plus dépasser nettement celle de son voisinage.
        from scipy import ndimage as ndi_r
        Wg = np.stack([x[3] for x in attente], 1)                 # (stations, rangs)
        Wg = np.minimum(Wg, np.clip(1.8 * ndi_r.uniform_filter(Wg, size=(11, 9), mode="nearest") - 0.25, 0.0, 1.0))
        z_prec = None
        for r_, (o_, zs_, st_, _, rentre_, monte_) in enumerate(attente):
            w_ = Wg[:, r_]
            z_ = np.where(rentre_, zs_, st_ + (zs_ - st_) * w_)
            if monte_:
                z_ = np.where(rentre_, z_, np.maximum(z_, z_prec))
            z_prec = z_
            rangs.append(B + dehors * o_[:, None] + haut[None, :] * z_[:, None])
            rentres.append(rentre_ | (w_ < 0.02))
        G = np.stack(rangs, 1)                                    # (stations, rangs, 3)
        nr = G.shape[1]
        pos = G.reshape(-1, 3)
        i, j = np.meshgrid(np.arange(ns - 1), np.arange(nr - 1), indexing="ij")
        a0 = (i * nr + j).ravel(); a1 = a0 + 1; b0 = a0 + nr; b1 = b0 + 1
        tri = np.concatenate([np.column_stack([a0, b0, a1]), np.column_stack([a1, b0, b1])])
        fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        enfoui = np.stack(rentres, 1)
        # jupe : sous chaque colonne où la roche se montre, la nappe descend sans trou jusqu'au premier rang (40 cm sous terre)
        premier = np.where((~enfoui).any(1), (~enfoui).argmax(1), -1)
        enfoui[np.arange(nr)[None, :] <= premier[:, None]] = False
        enfoui = enfoui.ravel()
        if continu:
            # face continue : les bancs du pied, sous le terrain du fossé et du bas du talus, ne se voient jamais (34 % des
            # sommets gardés) ; un triangle dont les trois sommets sont à plus de 10 cm sous le terrain est retiré
            t_v = sol(pos[:, 0], pos[:, 2])
            enfoui = enfoui | (np.isfinite(t_v) & (pos[:, 1] < t_v - 0.10))
        tri = tri[(np.linalg.norm(fn, axis=1) > 2e-5) & ~enfoui[tri].all(1)]       # ni triangles écrasés, ni triangles sous terre
        if not len(tri):
            continue
        if hasattr(P, "controle_parois"):                         # contrôle des suspensions (paquet factice d'un script de contrôle)
            garde = np.zeros(len(pos), bool)
            garde[tri.ravel()] = True
            P.controle_parois.append({"pk": (pk0, pk1), "cote": cote, "S": S.copy(), "G": G.copy(), "garde": garde.reshape(ns, nr),
                                      "enfoui": enfoui.reshape(ns, nr), "o": np.einsum("srk,sk->sr", G - B[:, None, :], dehors),
                                      "face": {"T": T, "o0": o0, "zM": zM, "z_top": z_top, "o_pied": o_pied, "alpha": alpha,
                                               "o_crete": o_crete, "bords": bords} if continu else None})
        # Cycle 4 de La Sainte Baume (roche « creuse », comme vide) : chaque triangle était retourné à part vers la route
        # et le haut. Les côtés des blocs, qui regardent le long de la route, tombaient au hasard d'un côté ou de l'autre :
        # la moitié devenaient invisibles. La nappe est une grille (stations x rangs) : son sens est le même partout ; on
        # le choisit une fois pour toute la paroi.
        attendu = np.repeat(-dehors + haut[None, :], nr, axis=0)
        fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        aire = np.linalg.norm(fn, axis=1)
        if float(np.sum(np.einsum("ij,ij->i", fn, attendu[tri[:, 0]]) * aire)) < 0:
            tri = tri[:, [0, 2, 1]]
            fn = -fn
        nrm = np.zeros_like(pos)
        for c in range(3):
            np.add.at(nrm, tri[:, c], fn)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        long_s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(B, axis=0), axis=1))]
        dev = np.concatenate([np.zeros((ns, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), axis=1)], axis=1)   # développé en travers
        uv = np.column_stack([np.repeat(long_s, nr) / ROCHE["uv_m"], -dev.ravel() / ROCHE["uv_m"]])
        usure = np.clip(0.28 + 0.45 * _fbm(np.repeat(S, nr) / 3.0, dev.ravel() / 1.5, k + 23, 3), 0.0, 0.62)
        coul = np.column_stack([(255 * usure).astype(np.uint8), np.zeros(len(pos), np.uint8), np.full(len(pos), 255, np.uint8),
                                np.full(len(pos), 255, np.uint8)])
        # facettes franches : chaque triangle porte sa propre normale, à peine adoucie vers celle de ses voisins ; une
        # roche fracturée a des arêtes vives, des normales moyennées la faisaient fondre
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
        nrm = 0.72 * np.repeat(fn, 3, axis=0) + 0.28 * nrm[tri].reshape(-1, 3)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        uv_f = uv_par_face(pos[tri], ROCHE["uv_m"], pos.min(0))                         # cycle 4 : projection par face
        pos, uv, coul = pos[tri].reshape(-1, 3), uv_f, coul[tri].reshape(-1, 4)
        tri = np.arange(len(pos)).reshape(-1, 3)
        # morceaux d'une face coupée par un pont ou une aire : un nom par morceau (PK de début du morceau, suffixe b)
        nom_m = f"SM_{NOM}Rock_{int(pk0):04d}{'L' if cote == 'gauche' else 'R'}" + ("b" if e.get("morceau") else "")
        mat_m = VC["materiau_craie"] if (continu and e.get("teinte") == "craie") else "MI_GC_Roche"
        P.maillage(nom_m, "parois", f"{UE}/Bridges/Meshes", pos, nrm, uv, tri, mat_m,
                   ["complet"], pk=(float(S[0]), float(S[-1])), couleurs=coul,
                   extra={"genre": e["genre"], "hauteur_m": [h0, h1], "decalage_m": float(e["decalage_m"]), "cote": cote,
                          "recalage_pk_m": rec, "teinte": e.get("teinte", "gris"), "face_continue": bool(continu)})
        n_faits += 1
        longueur += pk1 - pk0
        n_tri += len(tri)
    if rj_poses:
        # une table par (pièce du jeu, variante de teinte et d'échelle) : acteurs posés par construire_niveau.py
        cat = catalogue_du_jeu() if hasattr(P, "ajoute") else set()
        groupes = {}
        for po in rj_poses:
            groupes.setdefault((po["maillage_jeu"], po["materiau"]), []).append(po)
        for (chemin, mat), lot in sorted(groupes.items()):
            if not hasattr(P, "ajoute"):
                break
            if mat not in P.vus:
                P.materiau(mat, f"{UE}/Shared/Materials", {"couleur": "T_GC_Roche", "orm": "T_GC_ORM_R230M000"}, ["complet"],
                           note="roche du jeu à notre teinte : parent MI_BolleneRockfaceTrack0814c (réglages du studio), "
                                "teinte et carrelage dans matieres_du_jeu.json")
            nom = chemin.rsplit("/", 1)[1]
            suff = mat[len("MI_GC_RocheJeu_"):]
            fichier = Path(RJ["dossier"]) / f"{nom}_{suff}.csv"
            out = P.sortie / fichier
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh, lineterminator="\n")
                w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "tangage_deg", "roulis_deg", "echelle", "pk_m"])
                for i, po in enumerate(lot):
                    w.writerow([i, *(f"{x:.1f}" for x in po["pos_cm"]), f"{po['lacet_deg']:.3f}", f"{po['tangage_deg']:.3f}",
                                f"{po['roulis_deg']:.3f}", f"{po['echelle']:.4f}", f"{po['pk_m']:.0f}"])
            P.ajoute({"type": "InstanceGroup", "nom": f"GC_RocheJeu_{nom}_{suff}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat,
                      "fichier": fichier.as_posix(), "nombre": len(lot), "composant": "acteurs", "dossier_outliner": "GrandCaunet/Roche",
                      "collision": "NoCollision", "emplacements_de_materiau": 1,
                      "materiaux_de_remplacement": [{"emplacement": 0, "materiau": mat, "role": "roche du jeu à notre teinte"}],
                      "hauteur_native_cm": None, "retirees_sur_chaussee": 0, "essais": ["complet"]})
        print(f"  roche du jeu : {len(rj_poses)} pièces de Bollène ({len({po['nom'] for po in rj_poses})} formes différentes) sur "
              f"{len(rj_bilan)} parois, {sum(po['triangles'] for po in rj_poses)} triangles, échelles "
              f"{min(po['echelle'] for po in rj_poses):.2f} à {max(po['echelle'] for po in rj_poses):.2f}")
        for b_ in rj_bilan:
            print(f"    paroi {b_['paroi']:18s} {b_['type']} : {b_['pieces']:2d} pièces, hauteur voulue {b_['hauteur_voulue_m'][0]:.1f}-"
                  f"{b_['hauteur_voulue_m'][1]:.1f} m, vue médiane {b_['hauteur_vue_mediane_m']:.1f} (max {b_['hauteur_vue_max_m']:.1f}), "
                  f"pied au plus près à {b_['pied_min_m']} m, écarts pied {b_['ecart_pied_m']} m hauteur {b_['ecart_hauteur_m']} m, "
                  f"bas visible {b_['bas_visible_max']}")
        (OUT / "roches_du_jeu.json").write_text(json.dumps({"note": "poses des parois rocheuses du jeu (16_paquet_unreal.py, "
                                                            "scripts/roches_du_jeu.py) ; repère du paquet, cm",
                                                            "parois": rj_bilan, "poses": rj_poses}, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    print(f"  parois rocheuses : {n_faits} parois, {longueur:.0f} m, {n_tri} triangles"
          + (f" ; roche montée au-dessus du relevé (masque de roche nue) : médiane {np.median(h_monte):.1f} m, "
             f"maximum des médianes {max(h_monte):.1f} m" if h_monte else ""))
    for nom_p, h_r, h_m, h_x, corr_ in bilan_parois:
        print(f"    paroi {nom_p:20s} hauteur relevée médiane {h_r:4.1f} m -> {h_m:4.1f} m (max {h_x:4.1f} m)"
              + (" [hauteur corrigée : plafond 1,2 x]" if corr_ else ""))
    if bilan_faces:
        print("  faces continues (hauteur de roche bâtie, pied et angle de la face) :")
        for b_ in bilan_faces:
            print(f"    face {b_['paroi']:16s} {b_['teinte']:5s} vue sur {b_['longueur_vue_m']:5.0f} m, hauteur médiane {b_['hauteur_mediane_m']:3.1f} m"
                  f" (max {b_['hauteur_max_m']:3.1f}), pied à {b_['pied_median_m']:3.1f} m du bord (min {b_['pied_min_m']:4.2f}),"
                  f" face à {b_['angle_median_deg']:2.0f}°")
        (OUT / "parois_faces_continues.json").write_text(json.dumps(bilan_faces, ensure_ascii=False, indent=1), encoding="utf-8")
    if emprises:
        # emprises des faces (Lambert 93) : à respecter par le tapis végétal et les herbes des talus (hors_des_parois)
        f_e = ROOT / "data" / "processed" / "emprises_parois.geojson"
        f_e.write_text(json.dumps({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "EPSG:2154"}},
                                   "features": emprises}), encoding="utf-8")
        print(f"  emprises des faces de roche : {len(emprises)} polygones, {sum(p_.area for p_ in EMPRISES_ROCHE):.0f} m² -> {f_e.relative_to(ROOT)}")
    if vegetation and VEG_ROCHE["actif"] and hasattr(P, "ajoute"):   # pas dans les paquets factices des aperçus
        vegetation_des_parois(P, ref, vegetation)
    return n_faits


def _vegetation_sur_roche(S, cote):
    """Couverture végétale de la roche relevée par Street View (0 à 1), au point du même côté le plus proche (±25 m)."""
    if not hasattr(_vegetation_sur_roche, "pts"):
        f = REF / "releve_bords_sv.json"
        pts = {"gauche": [], "droite": []}
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            for r in d.get("points", d.get("releve", [])):
                for c in ("gauche", "droite"):
                    v = (r.get(c) or {}).get("vegetation_sur_roche")
                    if isinstance(v, (int, float)):
                        pts[c].append((float(r["pk_m"]), float(v)))
        _vegetation_sur_roche.pts = {c: np.array(v, float).reshape(-1, 2) for c, v in pts.items()}
    a = _vegetation_sur_roche.pts[cote]
    S = np.asarray(S, float)
    if not len(a):
        return np.full(S.shape, VEG_ROCHE["defaut_sv"])
    j = np.abs(S[:, None] - a[None, :, 0]).argmin(1)
    return np.where(np.abs(S - a[j, 0]) <= 25.0, a[j, 1], VEG_ROCHE["defaut_sv"])


def hors_des_parois(xy, marge_m=0.0):
    """Vrai pour les points (Lambert 93) hors des emprises des faces de roche (EMPRISES_ROCHE, après parois_rocheuses ;
    sinon data/processed/emprises_parois.geojson). Pour le tapis végétal et les herbes : pas de touffe dans la face."""
    xy = np.asarray(xy, float).reshape(-1, 2)
    polys = list(EMPRISES_ROCHE)
    if not polys:
        f = ROOT / "data" / "processed" / "emprises_parois.geojson"
        if f.exists():
            polys = [shapely.geometry.shape(ft["geometry"]) for ft in json.loads(f.read_text(encoding="utf-8"))["features"]]
    if not polys or not len(xy):
        return np.ones(len(xy), bool)
    u = shapely.union_all(polys)
    if marge_m:
        u = u.buffer(marge_m)
    return ~shapely.contains_xy(u, xy[:, 0], xy[:, 1])


def vegetation_des_parois(P, ref, places):
    """Garrigue de la roche : buissons (Willow ; Boxthorn loin du bord) sur la crête, touffes d'herbe sèche sur les
    replats des bancs. `places` : (genre, points glTF, PK, décalage au bord, hauteur ou profondeur disponible)."""
    rng = np.random.default_rng(SEED + 173)
    V = VEG_ROCHE
    lignes = {}
    noms_b, poids_b = list(V["buissons"]), np.array([w for _, w in V["buissons"].values()])
    noms_h, poids_h = list(V["herbes"]), np.array([w for w, _ in V["herbes"].values()])
    n_b = n_x = n_h = 0
    for genre, Q, S, o, dispo in places:
        for q, s_, o_, d_ in zip(Q, S, o, dispo):
            if genre == "crete" and o_ >= V["boxthorn_de_m"] and rng.random() < 0.3:
                m = list(V["boxthorn"])[rng.integers(len(V["boxthorn"]))]
                ech = rng.uniform(0.9, 1.6) / V["boxthorn"][m]
                n_x += 1
            elif genre == "crete" and rng.random() < 0.55:
                m = noms_b[rng.choice(len(noms_b), p=poids_b / poids_b.sum())]
                ech = rng.uniform(*V["hauteur_buisson_m"]) / V["buissons"][m][0]
                n_b += 1
            else:
                m = noms_h[rng.choice(len(noms_h), p=poids_h / poids_h.sum())]
                e0, e1 = V["herbes"][m][1]
                ech = rng.uniform(e0, e1) * (0.75 if genre == "replat" else 1.0)
                n_h += 1
            u = Axes.ue(np.asarray(q, float)[None, :])[0]
            lignes.setdefault(m, []).append((u, float(rng.uniform(-180, 180)), float(s_), float(ech)))
    cat = catalogue_du_jeu()
    for m, L in lignes.items():
        court = m.rsplit("/", 1)[1]
        herbe = "grass" in court.lower()
        fichier = Path("instances") / "vegetation_roche" / f"{court}.csv"
        (P.sortie / fichier).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / fichier, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle"])
            for j, (u, l, s_, ech) in enumerate(L):
                wr.writerow([j, f"{u[0]:.1f}", f"{u[1]:.1f}", f"{u[2]:.1f}", f"{l:.1f}", "1.00", f"{s_:.0f}", f"{ech:.4f}"])
        P.ajoute({"type": "InstanceGroup", "nom": f"GC_VegRoche_{court}", "maillage_jeu": m, "present_au_catalogue": m in cat,
                  "fichier": fichier.as_posix(), "nombre": len(L), "composant": "HierarchicalInstancedStaticMeshComponent",
                  "collision": "NoCollision", "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table (uniforme), maillage posé tel quel",
                  "distances_de_disparition_cm": V["disparition_cm"]["herbe" if herbe else "buisson"], "ombre_dynamique": False,
                  "retirees_sur_chaussee": 0, "essais": ["complet"]})
    print(f"  végétation de la roche : {n_b} buissons Willow, {n_x} Boxthorn (à plus de {V['boxthorn_de_m']} m du bord), {n_h} touffes d'herbe")


# Pierres des talus de rocaille : les trois pierres calcaires claires du jeu (Grèce), de 0,3 à 1,5 m une fois agrandies.
# Vu en jeu le 13/11/2026 au soir (sixième version, PK 1290 et 2400) : gros rochers ronds gris-rosé de 0,5 à 1,5 m sur un
# sol gris, là où la reconnaissance montre un talus de terre ocre et de cailloutis, ou un éboulis de petits blocs
# calcaires blancs. Les pierres du jeu (Grèce) ne peuvent pas être éclaircies. Depuis le 14/11/2026 : pierres du projet
# (scripts/pierres_calcaires.py), anguleuses, dans notre roche claire, plus nombreuses et bien plus petites. Par pierre :
# part du semis, puis longueur en mètres (la plupart près du minimum : tirage élevé à la puissance « finesse »).
ROCAILLE = {"par_m2": 1.8, "disparition_cm": [16000, 24000], "finesse": 2.6, "enfoncement": 0.22, "pied_garde": 0.2,
            "pierres": {"StoneA": (0.30, (0.14, 0.75)), "StoneB": (0.25, (0.18, 0.90)),
                        "StoneC": (0.25, (0.14, 0.70)), "StoneD": (0.20, (0.16, 0.85))}}


def pierres_du_projet(P):
    """Déclare une fois les pierres et les blocs calcaires du projet : maillages importés sans acteur, désignés ensuite
    par des groupes d'instances (accotements, talus de rocaille, blocs isolés du bord de route)."""
    if getattr(P, "_pierres_declarees", False):
        return
    P._pierres_declarees = True
    import pierres_calcaires
    materiau_roche(P)
    for nom, f in pierres_calcaires.FORMES.items():
        pos, nrm, uv, tri, coul = pierres_calcaires.forme(nom)
        chemin = pierres_calcaires.chemin_ue(nom)
        e = P.maillage(pierres_calcaires.nom_ue(nom), "pierres", chemin.rsplit("/", 1)[0], pos, nrm, uv, tri, "MI_GC_Roche", ["complet"],
                       couleurs=coul, extra={"modele_d_instances": True, "dimensions_m": list(f["dim"])})
        if e["chemin_ue"] != chemin:
            raise SystemExit(f"{nom} : chemin {e['chemin_ue']} au lieu de {chemin}")
        e["acteur"] = None                               # jamais posé seul : modèle d'instances


def pierraille_des_talus(P, ref, sol, pkf, ruban):
    """Pierres calcaires semées sur les talus de rocaille (regles_arbres.rocailles). Relus sur la reconnaissance le
    13/11/2026 : la plupart des talus pris pour des parois sont des pentes de pierres et de roche brisée ; rendus en
    maillage de roche, ils faisaient des dalles grises ou des murailles. Positions tirées au sort (graine fixe)."""
    eboulis_ = regles_arbres.rocailles(ROOT)
    polys = eboulis_ + regles_arbres.pieds_de_paroi(ROOT)      # talus de rocaille, et pied des parois
    if not polys:
        return {}
    rng = np.random.default_rng(SEED + 91)
    pts, du_pied = [], []
    for i_p, (poly, _) in enumerate(polys):
        x0, y0, x1, y1 = poly.bounds
        n = int(poly.area * ROCAILLE["par_m2"] * (x1 - x0) * (y1 - y0) / max(poly.area, 1e-6)) + 1
        q = np.column_stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)])
        q = q[shapely.contains_xy(poly, q[:, 0], q[:, 1])]
        pts.append(q)
        du_pied.append(np.full(len(q), i_p >= len(eboulis_)))
    xy = np.vstack(pts)
    du_pied = np.concatenate(du_pied)
    garde_r = shapely.distance(ruban, shapely.points(xy[:, 0], xy[:, 1])) > 0.45
    xy, du_pied = xy[garde_r], du_pied[garde_r]
    # 11/12/2026 (faces continues) : plus de pierres semées dans la face ni sur le talus juste au-dessus (elles faisaient
    # « des petits cailloux çà et là » devant la roche) ; au pied, quelques blocs tombés seulement (ROCAILLE["pied_garde"])
    if EMPRISES_ROCHE:
        hors = hors_des_parois(xy, marge_m=0.2)
        garde_p = hors & (~du_pied | (rng.random(len(xy)) < ROCAILLE["pied_garde"]))
        print(f"  rocaille : {int((~hors).sum())} pierres retirées des faces de roche, "
              f"{int((hors & du_pied & ~garde_p).sum())} du pied des faces (gardé {ROCAILLE['pied_garde']:.0%} : blocs tombés)")
        xy = xy[garde_p]
    xy = xy[hors_talus_vegetalises(xy, rng)]            # 11/12/2026 : talus que Street View voit végétalisés (tapis_du_bord)
    g = m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float)
    zs = sol(g[:, 0], g[:, 2])
    g = g[np.isfinite(zs)]
    g[:, 1] = zs[np.isfinite(zs)]
    import pierres_calcaires
    pierres_du_projet(P)
    noms = list(ROCAILLE["pierres"])
    choix = rng.choice(len(noms), len(g), p=[ROCAILLE["pierres"][n][0] for n in noms])
    ue, pk, lacet = Axes.ue(g), pkf(g), rng.uniform(-180.0, 180.0, len(g))
    cat = catalogue_du_jeu()
    bilan = {}
    for i, pierre in enumerate(noms):
        sel = np.flatnonzero(choix == i)
        if not len(sel):
            continue
        chemin = pierres_calcaires.chemin_ue(pierre)
        e0, e1 = ROCAILLE["pierres"][pierre][1]
        ech = e0 + (e1 - e0) * rng.uniform(0.0, 1.0, len(sel)) ** ROCAILLE["finesse"]
        creux_cm = 100.0 * ROCAILLE["enfoncement"] * pierres_calcaires.FORMES[pierre]["dim"][2]      # par mètre de longueur
        nom = chemin.rsplit("/", 1)[1]
        fichier = Path("instances") / "rocaille" / f"{nom}.csv"
        (P.sortie / fichier).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / fichier, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg"])
            for j, s_ in zip(sel, ech):
                wr.writerow([j, f"{ue[j, 0]:.1f}", f"{ue[j, 1]:.1f}", f"{ue[j, 2] - creux_cm * s_:.1f}", f"{lacet[j]:.1f}", "1.00", f"{pk[j]:.0f}", f"{s_:.3f}",
                             f"{rng.uniform(-28.0, 28.0):.1f}"])       # basculée au hasard : des pierres toutes posées pareil faisaient un cordon
        el = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Rocaille_{nom}", "maillage_jeu": chemin, "present_au_catalogue": chemin in cat,
                       "fichier": fichier.as_posix(), "nombre": int(len(sel)), "composant": "HierarchicalInstancedStaticMeshComponent",
                       "collision": "NoCollision", "hauteur_native_cm": None, "echelle": "colonne « echelle » de la table, maillage posé tel quel",
                       "distances_de_disparition_cm": ROCAILLE["disparition_cm"], "ombre_dynamique": False, "retirees_sur_chaussee": 0,
                       "essais": ["complet"]})
        bilan[el["nom"]] = el["nombre"]
    print(f"  rocaille : {sum(bilan.values())} pierres sur {len(polys)} talus")
    return bilan


def catalogue_du_jeu():
    cat = set()
    with gzip.open(sorted(REF.glob("catalogue_jeu_*.txt.gz"))[-1], "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.endswith(".uasset"):
                cat.add("/Game/" + line[len("acr/Content/"):-len(".uasset")])
    return cat


# --- contrôles relus sur disque --------------------------------------------------------------------------
def lire_glb_paquet(path):
    b = Path(path).read_bytes()
    n = int(np.frombuffer(b, "<u4", 1, 12)[0])
    gl = json.loads(b[20:20 + n])
    binoff = 20 + n + 8

    def arr(i):
        a = gl["accessors"][i]
        v = gl["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.frombuffer(b, dt, a["count"] * k, binoff + v["byteOffset"]).reshape(-1, k)

    p = gl["meshes"][0]["primitives"][0]
    return (gl, arr(p["attributes"]["POSITION"]), arr(p["attributes"]["NORMAL"]),
            arr(p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else None, arr(p["indices"]).reshape(-1, 3))


def controle(P, sources_sommets):
    r = {"maillages": 0, "erreurs": []}
    mondes = {}
    tailles = []
    for e in P.elements:
        f = P.sortie / e["fichier"] if "fichier" in e else None
        if f is not None and not f.exists():
            r["erreurs"].append(f"fichier absent : {e['fichier']}")
            continue
        if e["type"] == "StaticMesh":
            gl, pos, nrm, uv, tri = lire_glb_paquet(f)
            r["maillages"] += 1
            tailles.append(f.stat().st_size)
            if gl["meshes"][0]["name"] != e["nom"] or gl["materials"][0]["name"] != e["section_materiau"]:
                r["erreurs"].append(f"{e['nom']} : nom de maillage ou de section inattendu")
            if np.isnan(pos).any() or np.isnan(nrm).any() or (uv is not None and np.isnan(uv).any()):
                r["erreurs"].append(f"{e['nom']} : NaN")
            if tri.max() >= len(pos):
                r["erreurs"].append(f"{e['nom']} : indice hors tampon")
            if e.get("acteur") is None:
                continue
            loc = P.axes.depuis_fichier(pos)
            lo, hi = loc.min(0), loc.max(0)
            b = e["bornes_locales_cm"]
            if np.abs(lo - b["min"]).max() > 0.2 or np.abs(hi - b["max"]).max() > 0.2:
                r["erreurs"].append(f"{e['nom']} : bornes relues {lo.round(1)}..{hi.round(1)} != manifeste")
            if e["destination"].endswith("/Terrain/Meshes") or "TerrainFin" in e["nom"]:
                if uv.min() < -1e-4 or uv.max() > 1 + 1e-4:
                    r["erreurs"].append(f"{e['nom']} : UV hors de 0..1")
            if e["nom"].startswith(f"SM_{NOM}Terrain"):
                mondes[e["nom"]] = loc + np.array(e["acteur"]["position_cm"])
        elif e["type"] == "Texture2D":
            with Image.open(f) as im:
                if list(im.size) != e["dimensions"]:
                    r["erreurs"].append(f"{e['nom']} : dimensions {im.size} != {e['dimensions']}")
                w, h = im.size
                if (w & (w - 1)) or (h & (h - 1)):
                    r["erreurs"].append(f"{e['nom']} : pas une puissance de 2")
                if e["import"]["compression"] == "TC_Normalmap":
                    a = np.asarray(im.convert("RGB")).astype(float) / 127.5 - 1
                    a[..., 1] *= -1                      # retour en Y+ pour vérifier la norme et z > 0
                    if abs(np.linalg.norm(a, axis=2).mean() - 1) > 0.03 or a[..., 2].min() < 0:
                        r["erreurs"].append(f"{e['nom']} : relief anormal")
        elif e["type"] == "MaterialInstance":
            for t in e["parametres_texture"].values():
                if t not in P.vus:
                    r["erreurs"].append(f"{e['nom']} : texture {t} absente du manifeste")
    for e in P.elements:
        if e["type"] == "StaticMesh" and e.get("materiau") and e["materiau"] not in P.vus:
            r["erreurs"].append(f"{e['nom']} : variante {e['materiau']} absente")
    # raccord des dalles voisines : sommets partagés dans la source -> même point du monde après découpe
    if mondes:
        pts = np.vstack(list(mondes.values()))
        src = np.vstack([Axes.ue(v) for k, v in sources_sommets.items() if k in mondes])
        t = cKDTree(src)
        d, _ = t.query(pts)
        r["terrain_ecart_au_modele_cm"] = {"max": round(float(d.max()), 4), "moyen": round(float(d.mean()), 5)}
        cle = np.round(pts / 0.5).astype(np.int64)          # sommets confondus à 5 mm près
        _, inv, cnt = np.unique(cle, axis=0, return_inverse=True, return_counts=True)
        partages = cnt[inv.ravel()] > 1
        r["terrain_sommets_partages_entre_dalles"] = int(partages.sum())
        if partages.any():
            grp = {}
            for p, k in zip(pts[partages], inv.ravel()[partages]):
                grp.setdefault(int(k), []).append(p)
            ec = [np.ptp(np.array(v), axis=0).max() for v in grp.values()]
            r["terrain_ecart_max_sommets_partages_cm"] = round(float(max(ec)), 4)
    r["glb_taille_max_mo"] = round(max(tailles) / 1e6, 2) if tailles else 0
    tot = sum((P.sortie / e["fichier"]).stat().st_size for e in P.elements if "fichier" in e)
    r["taille_totale_mo"] = round(tot / 1e6, 1)
    r["fichier_le_plus_gros_mo"] = round(max((P.sortie / e["fichier"]).stat().st_size for e in P.elements
                                             if "fichier" in e) / 1e6, 2)
    par_type = {}
    for e in P.elements:
        par_type[e["type"]] = par_type.get(e["type"], 0) + 1
    r["elements_par_type"] = par_type
    r["instances_par_maillage"] = {e["maillage_jeu"].rsplit("/", 1)[1]: e["nombre"] for e in P.elements
                                   if e["type"] == "InstanceGroup"}
    r["instances_retirees_sur_chaussee"] = sum(e["retirees_sur_chaussee"] for e in P.elements if e["type"] == "InstanceGroup")
    r["instances_absentes_du_catalogue"] = [e["maillage_jeu"] for e in P.elements
                                            if e["type"] == "InstanceGroup" and not e["present_au_catalogue"]]
    return r


# --- programme principal --------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--echantillon", action="store_true", help="essais E3 et E4 seulement, dans pc/etape2_unreal/echantillon")
    ap.add_argument("--sortie", help="dossier de sortie (défaut : paquet_unreal/ ou l'échantillon)")
    ap.add_argument("--axes", default="X,Z,Y", help="correspondance d'axes de l'importeur glb (lue par la mire)")
    ap.add_argument("--pk-min", type=float)
    ap.add_argument("--pk-max", type=float)
    ap.add_argument("--px-dalle", type=int, default=2048, help="images des dalles de 500 m : 2048 (26 cm) ou 4096")
    ap.add_argument("--sol", choices=("jeu", "photo"), default="jeu",
                    help="jeu : matériau de terrain du jeu, masques et carte de couleur (scripts/15b_sols_du_jeu.py) ; "
                         "photo : photo aérienne plaquée, comme avant le 12/11/2026. L'échantillon reste en photo.")
    ap.add_argument("--falaises-roche", type=int, default=1,
                    help="1 : faces très raides du relief à moins de 700 m de la route habillées de la roche du jeu ; 0 : photo aérienne")
    ap.add_argument("--falaises-rompues", type=int, default=1,
                    help="1 : faces de roche du relief recoupées et bosselées (moins géométriques) ; 0 : grands triangles plans")
    ap.add_argument("--lointain-rasant", type=int, default=1,
                    help="1 : images du paysage lointain traitées pour être vues de la route (versants boisés vert sombre, pistes "
                         "et trouées effacées sous les arbres ; remplace --lointain-clarte) ; 0 : non")
    ap.add_argument("--lointain-clarte", type=int, default=1, help="1 : images du paysage lointain éclaircies ; 0 : telles quelles")
    ap.add_argument("--sous-bois", type=int, default=1,
                    help="1 : petits arbres le long des bords, là où le relevé laser montre de la végétation ; 0 : non")
    ap.add_argument("--bord-enrobe", type=int, default=0,   # 0 depuis l'essai du 13/11/2026 (cycle 3) : la bande donnait des bords en zigzag
                    
                    help="1 : bande de sol qui mord inégalement sur les bords de l'enrobé ; 0 : bord net")
    ap.add_argument("--bord-relief", type=int, default=1,
                    help="1 : bord de l'enrobé en relief, méthode de Munster (BORD_RELIEF : liseré d'enrobé, tranche, terrain "
                         "visible abaissé au bord, touffes penchées ; décor seul) ; 0 : chaussée au ras du terrain")
    ap.add_argument("--arbres-lointains", type=int, default=1,
                    help="1 : arbres du jeu sur les versants entre 135 et 430 m de l'axe (cimes au-dessus du relief lointain) ; 0 : non")
    ap.add_argument("--falaises", type=int, default=1,
                    help="1 : versants très raides du paysage lointain teintés de calcaire clair (barres rocheuses) ; 0 : non")
    ap.add_argument("--lointain-aplat", type=float, default=0.85,
                    help="part de verticale mêlée aux normales du paysage lointain, loin de la route (0 = normales du relief)")
    ap.add_argument("--buissons", choices=("jeu", "script10"), default="jeu",
                    help="jeu : buissons du jeu (GroundCover/Willow) pour les arbustes de 0,55 m et plus ; script10 : "
                         "les maillages proposés par le script 10 (plantes rampantes et arbres réduits)")
    ap.add_argument("--mobilier", choices=("jeu", "sans"), default="jeu",
                    help="jeu : poteaux électriques et câbles, panneaux du rallye, barrières, haie (mobilier_bord_de_route.json)")
    ap.add_argument("--herbes", choices=("jeu", "sans"), default="jeu",
                    help="jeu : touffes d'herbe du jeu sur les bas-côtés (paquet complet seulement) ; sans : aucune")
    ap.add_argument("--details", choices=("jeu", "sans"), default="jeu",
                    help="jeu : décalques du jeu sur la chaussée (terre, débris, aiguilles, gravillons, gomme, traces de pneus) "
                         "et feuilles mortes du jeu (paquet complet seulement) ; sans : aucun")
    ap.add_argument("--glissieres", choices=("jeu", "modele"), default="jeu",
                    help="jeu : glissières métalliques du jeu posées le long de nos tronçons ; modele : nos lisses "
                         "modélisées. L'échantillon garde les nôtres.")
    args = ap.parse_args()
    if (args.pk_min is None) != (args.pk_max is None):
        raise SystemExit("--pk-min et --pk-max vont ensemble")
    t0 = time.time()
    sortie = Path(args.sortie) if args.sortie else (KIT / "echantillon" if args.echantillon else ROOT / "paquet_unreal")
    if sortie.exists():
        for sous in ("maillages", "textures", "instances"):
            shutil.rmtree(sortie / sous, ignore_errors=True)
    sortie.mkdir(parents=True, exist_ok=True)
    ref = json.loads((MOD / "repere.json").read_text(encoding="utf-8"))
    ch = m08.chaussee()
    pkf = PK(ch, ref)
    BORD_RELIEF["actif"] = bool(args.bord_relief) and args.sol == "jeu" and not args.echantillon     # 11/12/2026
    _BORD_RELIEF.clear()
    bord_relief(ch, ref)
    _PIED_ROCHE.clear()
    if args.sol == "jeu" and not args.echantillon and not args.pk_min and not args.pk_max:
        caler_pied_des_roches(ref)                # avant le terrain : il est dégagé au pied de la roche posée
    else:
        PIED_ROCHE["actif"] = False
    P = Paquet(sortie, Axes(args.axes), args.echantillon, args.pk_min, args.pk_max)
    P._centre_e4 = pkf.A[int(np.argmin(np.abs(ch["pk"] - sum(PK_E4) / 2)))]
    mire(P)
    mire_relief(P)
    print("terrain…", flush=True)
    P.sol = {"mode": "photo"}
    G, D = ch["G"][:, :2], ch["D"][:, :2]
    ruban = shapely.union_all(shapely.make_valid(shapely.polygons(
        [np.array([G[i], G[i + 1], D[i + 1], D[i], G[i]]) for i in range(len(G) - 1)])))
    shapely.prepare(ruban)
    if args.sol == "jeu" and not args.echantillon:
        n_terrain = terrain_jeu(P, ref, args, ch, ruban)
    else:
        n_terrain = terrain(P, ref, pkf, args)
    sources = {}
    for m in lire_glb(MOD / "terrain_sol.glb"):
        sources[m["nom"]] = m["pos"]
    # correspondance nom source -> nom paquet pour le contrôle de raccord
    sources_paquet = {}
    for e in P.elements:
        if e["type"] == "StaticMesh" and "source" in e and e["source"].startswith("modele/terrain_sol.glb#"):
            sources_paquet[e["nom"]] = sources[e["source"].split("#")[1]]
    print("route, ouvrages, carrefours…", flush=True)
    route = lire_glb(MOD / "route_habillee.glb")
    ouvr = lire_glb(MOD / "ouvrages.glb")
    annx = lire_glb(MOD / "annexes.glb")
    # Terre-plein du carrefour du Lion d'Or : vu en jeu le 13/11/2026 (quatrième version), une nappe presque blanche,
    # nue, qui remonte depuis la chaussée. Le terrain existe dessous (à 3 cm près) et porte le sol, l'herbe et les
    # arbres du reste du décor : le terre-plein n'est plus livré comme maillage à part.
    annx = [m for m in annx if "terre_plein" not in m["nom"]]
    glissieres_jeu = args.glissieres == "jeu" and not args.echantillon and args.pk_min is None
    if glissieres_jeu:
        ouvr = [m for m in ouvr if not m["mat"]["nom"].startswith("glissiere")]
    bali = lire_glb(MOD / "balisage.glb")
    mats = materiaux_modele(P, [route, ouvr, annx, bali], f"{UE}/Shared/Textures", f"{UE}/Shared/Materials", "")
    mi = lambda mat: mats[mat]                                            # noqa: E731
    chaussee = [m for m in route if m["mat"]["nom"] == "enrobe"]
    marquage = [m for m in route if m["mat"]["nom"] == "marquage"]
    aspect = [m for m in route if m["mat"]["nom"] in ("reprise", "fissure")]          # pièces d'enrobé, fissures pontées
    noms = {"route": par_troncon(P, pkf, chaussee, "Road", "route", f"{UE}/Road/Meshes", mi, args, False),
            "marquage": par_troncon(P, pkf, marquage, "RoadMarking", "route", f"{UE}/Road/Meshes", mi, args, False),
            "aspect": par_troncon(P, pkf, aspect, "RoadWear", "route", f"{UE}/Road/Meshes", mi, args),
            "ouvrages": par_troncon(P, pkf, ouvr, "Bridge", "ouvrages", f"{UE}/Bridges/Meshes", mi, args),
            "annexes": par_troncon(P, pkf, annx, "Junction", "annexes", f"{UE}/Junctions/Meshes", mi, args),
            "balisage": par_troncon(P, pkf, bali, "Tape", "balisage", f"{UE}/Props/Meshes", mi, args)}
    noms["bord_enrobe"] = lisere_d_enrobe(P, ref, ch, pkf, args)          # 11/12/2026 : bord en relief (BORD_RELIEF)
    print("anneau lointain…", flush=True)
    n_loin = lointain(P, ref, args, pkf)
    print("instances…", flush=True)
    bilan_inst = instances(P, ref, Sol(), ruban, pkf, args)
    if glissieres_jeu:
        bilan_inst.update(glissieres_du_jeu(P, ref, ch, pkf, args))
    if args.mobilier == "jeu" and not args.echantillon and args.pk_min is None:
        bilan_inst.update(mobilier_du_bord(P, ref, pkf, Sol(), args))
        parois_rocheuses(P, ref, Sol())
        bilan_inst.update(pierraille_des_talus(P, ref, Sol(), pkf, ruban))
    if args.herbes == "jeu" and not args.echantillon and args.pk_min is None and (MOD / "sols_jeu" / "sols_jeu.json").exists():
        bilan_inst.update(herbes_du_bord(P, ref, ch, pkf, Sol(), ruban, args))
        bilan_inst.update(cailloutis_du_bord(P, ref, ch, pkf, Sol(), ruban))
        bilan_inst.update(herbes_penchees(P, ref, ch, pkf, Sol()))          # 11/12/2026 : herbe sur la tranche du bord
        bilan_inst.update(tapis_du_bord(P, ref, ch, pkf, Sol(), ruban))          # 11/12/2026 : garrigue des abords
    bilan_dec = {}
    if args.details == "jeu" and not args.echantillon and args.pk_min is None:
        bilan_f, bilan_dec = details_de_chaussee(P, ref, ch, Sol(), chaussee, marquage, ruban)
        bilan_inst.update(bilan_f)
    manifeste = {
        "description": f"Paquet d'import Unreal Engine 5.6 de la spéciale {NOM} (scripts/16_paquet_unreal.py)",
        "version": 1, "genere_le": time.strftime("%Y-%m-%d %H:%M"), "echantillon": args.echantillon,
        "chemins": {"racine": UE, "niveau": NIVEAU, "niveau_e3": f"{NIVEAU}_E3", "niveau_e4": f"{NIVEAU}_E4",
                    "materiau_secours": SECOURS, "editeur_seulement": EDITEUR},
        "repere": {
            "unreal": "X = est, Y = sud, Z = haut ; centimètres ; origine = axe de la chaussée au PK 0 (départ)",
            "depuis_gltf_du_projet": "UE_cm = 100 * (gX, gZ, gY)  (modele/*.glb : X est, Y haut, Z sud, mètres)",
            "depuis_lambert93": f"UE_cm = 100 * (x - {ref['x0']}, {ref['y0']} - y, z - {ref['z0']})",
            "maillages": "chaque maillage est recentré sur son pivot ; l'acteur se pose à acteur.position_cm, sans "
                         "rotation ni échelle",
            "axes_import_glb": {"valeur": P.axes.texte,
                                "sens": "UE_cm = 100 * M . g_fichier, M lue ligne par ligne (« X,Z,Y » : UE.X = g.X, "
                                        "UE.Y = g.Z, UE.Z = g.Y)",
                                "verification": "construire_niveau.py --mire : importe SM_GC_MireAxeX/Y/Z et en déduit la "
                                                "valeur réelle ; si elle diffère, relancer 16_paquet_unreal.py --axes <valeur>"},
            "points_de_controle": points_de_controle(ch, ref),
            "lacet": "degrés, autour de UE +Z, de +X (est) vers +Y (sud) ; arbres : tirage à graine fixe"},
        "essais": {"E3": {"description": "la dalle de 500 m qui contient le pont de pierre du PK 1653, avec sa photo et son "
                                         "relief, plus la mire d'axes", "niveau": f"{NIVEAU}_E3"},
                   "E4": {"description": f"PK {PK_E4[0]:.0f} à {PK_E4[1]:.0f} : route, marquage, pont et parapets, "
                                         "terrain fin et dalle, anneau proche, arbres, arbustes", "niveau": f"{NIVEAU}_E4",
                          "pk_m": list(PK_E4)},
                   "complet": {"description": "toute la spéciale", "niveau": NIVEAU}},
        "materiau_secours": {"chemin": SECOURS, "parametres": PARAM_SECOURS,
                             "role": "matériau simple créé par le script d'import pour voir le décor dans l'éditeur tant "
                                     "que le parent du jeu n'est pas confirmé ; à NE PAS livrer"},
        "sol": P.sol,
        "elements": P.elements,
    }
    manifeste["controle"] = controle(P, sources_paquet)
    manifeste["controle"].update({"terrain": n_terrain, "lointain": n_loin, "groupes": {k: len(v) for k, v in noms.items()},
                                  "instances": sum(bilan_inst.values()), "decalques": sum(bilan_dec.values()),
                                  "duree_s": round(time.time() - t0)})
    if getattr(P, "bilan_bord", None):
        manifeste["controle"]["bord_relief"] = P.bilan_bord
    (sortie / "manifeste.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=1), encoding="utf-8",
                                           newline="\n")
    print(json.dumps(manifeste["controle"], ensure_ascii=False, indent=1))
    if manifeste["controle"]["erreurs"]:
        raise SystemExit(f"{len(manifeste['controle']['erreurs'])} erreurs de contrôle")


if __name__ == "__main__":
    main()
