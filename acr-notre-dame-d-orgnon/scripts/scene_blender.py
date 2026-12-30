"""Rendu de contrôle du décor, avec Blender (Cycles sur processeur), depuis le paquet destiné à Unreal (27/12/2026).

    /home/user/outils/venv_bpy/bin/python scripts/scene_blender.py cameras.json <dossier de sortie> [--ech 24] [--fils 4]

Lit paquet_unreal/ (manifeste.json, maillages, masques de sol, instances, décalques) : ce qui est rendu est donc
exactement ce que le PC construira, à trois réserves près, à garder en tête quand on compare à une photo :
  - les modèles du jeu (arbres, buissons, herbes, objets) ne sont pas ici : ils sont remplacés par des formes à leurs
    vraies dimensions (profil du feuillage par dixième de hauteur, pc/etape2_unreal/releves/profils_arbres.json) ;
  - les matières du jeu (sol, enrobé, murs) sont remplacées par des matières de même teinte supposée ;
  - la lumière est un ciel physique réglé sur l'heure de la photo.
On juge la place, la taille, la densité et la teinte ; pas le détail du feuillage.

Caméras : liste d'objets {nom, position (Lambert 93, altitude), cap_deg, elevation_deg, fov_deg, largeur, hauteur, soleil}
écrite par scripts/comparaison_photos.py. Repère Blender : x = Est - x0, y = Nord - y0, z = altitude - z0.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PAQUET = Path(os.environ.get("NDO_PAQUET") or ROOT / "paquet_unreal")            # NDO_PAQUET : rendre une copie du paquet pendant que la chaîne en refait un autre
KIT = ROOT / "pc" / "etape2_unreal"
sys.path.insert(0, str(KIT / "scripts_editeur"))
import attribution  # noqa: E402

import bpy  # noqa: E402

# Portée de chargement autour des caméras, en mètres
PORTEE = {"terrain_jeu": 700.0, "lointain": 1e9, "falaises": 2500.0, "route": 500.0, "ouvrages": 400.0, "autre": 400.0,
          "arbres": 450.0, "reelles": 450.0, "broussailles": 240.0, "troncs": 220.0, "versants": 2200.0, "garrigue": 260.0, "arbustes": 260.0, "herbes": 70.0, "litiere": 60.0}
# Couleurs (sRVB, 0 à 1) des six couches du sol : teintes mesurées sur les photos par rapport à l'enrobé (carte_du_sol.COUCHES, enrobé 0,50/0,49/0,47).
# Celles que le jeu montrera dépendent de ses propres textures, dont la couleur moyenne est inconnue ici : à comparer en jeu.
SOL = {"paillis": (0.470, 0.430, 0.372), "aiguilles": (0.446, 0.376, 0.291), "herbe_verte": (0.36, 0.40, 0.22),
       "herbe_seche": (0.50, 0.44, 0.31), "terre": (0.443, 0.377, 0.306), "roche": (0.470, 0.411, 0.337)}
# Grain des couches : textures libres (Poly Haven, CC0) qui tiennent lieu de celles du jeu, absentes du cloud ; ramenées aux couleurs ci-dessus.
# Hors dépôt : sans elles, l'aperçu se contente d'un bruit. (couche : fichier, côté du motif en m, clarté gardée du grain)
GRAINS = Path("/home/user/donnees/cc0/sols")
GRAIN = {"paillis": ("gravel_ground_01", 3.0), "aiguilles": ("forest_leaves_04", 2.0), "herbe_verte": ("leafy_grass", 3.0), "herbe_seche": ("withered_grass", 4.0), "terre": ("forest_ground_04", 3.0),
         "roche": ("rocks_ground_05", 4.0)}
# Contraste des couches (puissance appliquée au grain, moyenne gardée) : le sol de l'aperçu était trop lisse (écart type / moyenne 0,23 à 0,30, contre 0,30 à 0,43 sur les photos)
RELEVE = {"aiguilles": 1.55, "terre": 1.55, "paillis": 1.30}
MATIERES = {"MI_GC_Enrobe": (0.50, 0.49, 0.47), "MI_GC_Beton": (0.66, 0.64, 0.59), "MI_GC_Dalle": (0.45, 0.45, 0.45),
            "MI_GC_Pont_enduit": (0.47, 0.43, 0.37), "MI_GC_Pont_dessus": (0.55, 0.50, 0.43), "MI_GC_Pont_pierre": (0.44, 0.41, 0.36),
            "MI_GC_Pont_dessus_clair": (0.70, 0.66, 0.59), "MI_GC_Pont_beton": (0.64, 0.61, 0.56), "MI_GC_Pont_lisse": (0.55, 0.64, 0.56),
            "MI_GC_Pont_trou": (0.03, 0.03, 0.03)}
FEUILLAGE = {  # essence du jeu -> (feuille sRVB, écorce sRVB, taille de feuille m, feuilles, genre) ; teintes réglées le 29/12 sur huit panoramas, photo et rendu ramenés à la même lumière (outils/teintes_des_vues.py)
    "AleppoPine": ((0.60, 0.60, 0.44), (0.46, 0.38, 0.32), 0.105, 15000, "pin"), "BlackpineMonteCarlo": ((0.55, 0.56, 0.36), (0.40, 0.33, 0.28), 0.105, 15000, "pin"),
    "Boxthorn": ((0.49, 0.505, 0.375), (0.38, 0.32, 0.26), 0.055, 16000, "buisson"), "Blackmaple": ((0.50, 0.53, 0.31), (0.45, 0.41, 0.35), 0.10, 16000, "feuillu"),          # version ordinaire du même érable : teinte supposée (vert d'arrière-saison), à voir en jeu
    "BlackmapleMonteCarlo": ((0.57, 0.54, 0.30), (0.45, 0.41, 0.35), 0.10, 16000, "feuillu"), "Cypress": ((0.38, 0.44, 0.28), (0.38, 0.31, 0.25), 0.06, 9000, "buisson"),
    "CypressWildMonteCarlo": ((0.38, 0.44, 0.28), (0.38, 0.31, 0.25), 0.08, 9000, "buisson"), "CypressHedge": ((0.24, 0.31, 0.17), (0.38, 0.31, 0.25), 0.05, 5000, "buisson"),
    "Olivetree": ((0.48, 0.52, 0.40), (0.46, 0.42, 0.37), 0.06, 14000, "feuillu"), "Willow": ((0.59, 0.60, 0.42), (0.38, 0.32, 0.26), 0.035, 3500, "buisson"),
    "WillowFlower": ((0.62, 0.61, 0.42), (0.36, 0.30, 0.24), 0.03, 2500, "buisson"), "Fig": ((0.38, 0.46, 0.23), (0.45, 0.42, 0.38), 0.12, 9000, "feuillu"),
    "Smoketree": ((0.42, 0.32, 0.28), (0.40, 0.35, 0.30), 0.08, 9000, "feuillu")}
AIGUILLES = 1.6                                                    # bouquets d'aiguilles des pins pour une feuille d'avant (surface un peu plus faible : houppiers plus légers)
HERBE = {"Greengrass03": ((0.42, 0.49, 0.23), 2100), "GreengrassLong02": ((0.44, 0.50, 0.25), 1300), "Drygrass05": ((0.64, 0.57, 0.38), 1700), "Drygrass06": ((0.62, 0.55, 0.36), 1500),
         "WildGrass": ((0.52, 0.52, 0.32), 900)}                      # couleur, nombre de brins


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# --- lecture ------------------------------------------------------------------------------------------------
def lire_glb(path):
    b = Path(path).read_bytes(); n = int(np.frombuffer(b, "<u4", 1, 12)[0]); g = json.loads(b[20:20 + n]); o0 = 28 + n
    p = g["meshes"][0]["primitives"][0]

    def acc(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(b, {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]], a["count"] * k, o0 + v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
    A = p["attributes"]
    return acc(A["POSITION"]), acc(A["NORMAL"]), acc(A["TEXCOORD_0"]) if "TEXCOORD_0" in A else None, acc(p["indices"]).reshape(-1, 3).astype(np.int32)


def table(fichier):
    """CSV d'instances -> dictionnaire de colonnes ; copie binaire gardée à côté tant que le CSV n'a pas changé."""
    f = PAQUET / fichier; c = f.with_suffix(".npz"); s = f.stat()
    if c.exists():
        try:
            d = dict(np.load(c, allow_pickle=False))
            if tuple(d.pop("_cle")) == (s.st_size, int(s.st_mtime)):
                return d
        except (OSError, ValueError, EOFError, KeyError):      # copie en cours d'écriture par un autre Blender
            pass
    with open(f, encoding="utf-8") as h:
        L = list(csv.reader(h))
    noms, L = L[0], L[1:]; d = {}
    for k, n in enumerate(noms):
        v = [r[k] for r in L]
        try:
            d[n] = np.array([float(x) if x else np.nan for x in v])
        except ValueError:
            d[n] = np.array(v)
    t = c.with_name(f"{c.stem}.{os.getpid()}.npz"); np.savez(t, _cle=np.array([s.st_size, int(s.st_mtime)]), **d); os.replace(t, c)
    return d


# --- objets Blender ------------------------------------------------------------------------------------------
def maillage(nom, pos, tri, uv=None, mat=None, nrm=None, attributs=None):
    if len(tri) < 20000:                                         # feuilles à deux faces (nappes.py) : le jeu en cache une, Cycles les noircirait
        tri = np.asarray(tri).reshape(-1, 3); tri = tri[np.sort(np.unique(np.sort(tri, 1), axis=0, return_index=True)[1])]
    me = bpy.data.meshes.new(nom); n, t = len(pos), len(tri)
    me.vertices.add(n); me.vertices.foreach_set("co", np.asarray(pos, np.float32).ravel())
    me.loops.add(3 * t); me.loops.foreach_set("vertex_index", np.asarray(tri, np.int32).ravel())
    me.polygons.add(t); me.polygons.foreach_set("loop_start", np.arange(0, 3 * t, 3, dtype=np.int32))
    if uv is not None:
        me.uv_layers.new(name="UV").uv.foreach_set("vector", np.asarray(uv, np.float32)[np.asarray(tri).ravel()].ravel())
    for k, (v, genre) in (attributs or {}).items():
        a = me.attributes.new(k, genre, "POINT"); a.data.foreach_set("vector" if genre == "FLOAT_VECTOR" else "color" if genre == "FLOAT_COLOR" else "value", np.asarray(v, np.float32).ravel())
    me.update(calc_edges=True)
    if nrm is not None:
        me.shade_smooth(); me.normals_split_custom_set_from_vertices(np.asarray(nrm, np.float32))
    if mat is not None:
        me.materials.append(mat)
    return me


def poser(me, scene, place=(0, 0, 0)):
    o = bpy.data.objects.new(me.name, me); o.location = place; scene.collection.objects.link(o)
    return o


def _semer():
    """Groupe de nœuds : pose l'objet donné sur chaque sommet, avec les attributs « rot » (Euler) et « ech »."""
    g = bpy.data.node_groups.get("semer")
    if g:
        return g
    g = bpy.data.node_groups.new("semer", "GeometryNodeTree"); I = g.interface
    I.new_socket("Points", in_out="INPUT", socket_type="NodeSocketGeometry"); ob = I.new_socket("Objet", in_out="INPUT", socket_type="NodeSocketObject")
    I.new_socket("Sortie", in_out="OUTPUT", socket_type="NodeSocketGeometry"); N, L = g.nodes, g.links
    e, s = N.new("NodeGroupInput"), N.new("NodeGroupOutput"); m, p, info = N.new("GeometryNodeMeshToPoints"), N.new("GeometryNodeInstanceOnPoints"), N.new("GeometryNodeObjectInfo")
    r, k = N.new("GeometryNodeInputNamedAttribute"), N.new("GeometryNodeInputNamedAttribute"); r.data_type = k.data_type = "FLOAT_VECTOR"; r.inputs["Name"].default_value = "rot"; k.inputs["Name"].default_value = "ech"
    info.inputs["As Instance"].default_value = True
    L.new(e.outputs["Points"], m.inputs["Mesh"]); L.new(e.outputs["Objet"], info.inputs["Object"]); L.new(m.outputs["Points"], p.inputs["Points"])
    L.new(info.outputs["Geometry"], p.inputs["Instance"]); L.new(r.outputs["Attribute"], p.inputs["Rotation"]); L.new(k.outputs["Attribute"], p.inputs["Scale"]); L.new(p.outputs["Instances"], s.inputs["Sortie"])
    g["objet"] = ob.identifier
    return g


def semer(nom, scene, modele, P, rot, ech):
    me = bpy.data.meshes.new(nom); me.vertices.add(len(P)); me.vertices.foreach_set("co", np.asarray(P, np.float32).ravel())
    for k, v in (("rot", rot), ("ech", ech)):
        me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(v, np.float32).ravel())
    o = poser(me, scene); g = _semer(); m = o.modifiers.new("semer", "NODES"); m.node_group = g; getattr(m.properties.inputs, g["objet"]).value = modele
    return o


# --- matières -------------------------------------------------------------------------------------------------
class Noeuds:
    def __init__(self, nom, rugosite=0.9):
        self.m = bpy.data.materials.new(nom); self.m.use_nodes = True; self.t = self.m.node_tree; self.b = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.b.inputs["Roughness"].default_value = rugosite; self.b.inputs["Specular IOR Level"].default_value = 0.25

    def n(self, genre, entrees=None, **props):
        x = self.t.nodes.new(genre)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (entrees or {}).items():
            self.lie(v, x.inputs[k])
        return x

    def lie(self, v, entree):
        if hasattr(v, "is_output"):
            self.t.links.new(v, entree)
        else:
            entree.default_value = v

    def melange(self, f, a, b, mode="MIX"):
        x = self.n("ShaderNodeMix", data_type="RGBA", blend_type=mode); E = [i for i in x.inputs if i.enabled]
        for v, e in zip((f, a, b), E):
            self.lie(v, e)
        return next(o for o in x.outputs if o.enabled)

    def bruit(self, v, echelle, detail=5.0, bas=0.0, haut=1.0):
        x = self.n("ShaderNodeTexNoise", {"Vector": v, "Scale": echelle, "Detail": detail, "Roughness": 0.6})
        return self.n("ShaderNodeMapRange", {"Value": x.outputs[0], "From Min": 0.3, "From Max": 0.7, "To Min": bas, "To Max": haut}).outputs[0]

    def grain(self, coul, v, couches):
        """Couleur variée par plusieurs bruits : [(échelle, bas, haut), ...]."""
        for e, a, b in couches:
            g = self.bruit(v, e, 4.0, a, b); coul = self.melange(1.0, coul, self.n("ShaderNodeCombineColor", {0: g, 1: g, 2: g}).outputs[0], "MULTIPLY")
        return coul

    def relief(self, v, echelle, force, distance=0.02):
        h = self.n("ShaderNodeTexNoise", {"Vector": v, "Scale": echelle, "Detail": 6.0}).outputs[0]
        self.t.links.new(self.n("ShaderNodeBump", {"Height": h, "Strength": force, "Distance": distance}).outputs[0], self.b.inputs["Normal"])

    def fini(self, coul):
        self.lie(coul, self.b.inputs["Base Color"])
        return self.m


def rvba(c):
    return tuple(float(v) for v in lin(c)) + (1.0,)


def image(f, lineaire=False):
    im = bpy.data.images.load(str(f), check_existing=True)
    if lineaire:
        im.colorspace_settings.name = "Non-Color"
    return im


def couche(N, P, cle, coul, repli):
    """Couleur d'une couche du sol : grain d'une texture libre, à la couleur moyenne voulue (projection sur trois plans)."""
    f = GRAINS / f"{GRAIN[cle][0]}_diff.jpg"
    if not f.exists():
        return N.grain(rvba(coul), P, repli)
    im = image(f); q = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(q); e = RELEVE.get(cle, 1.0); m = (lin(q.reshape(-1, 4)[::7, :3]) ** e).mean(0); k = tuple(float(a / b) for a, b in zip(rvba(coul)[:3], m)) + (1.0,); s = 1.0 / GRAIN[cle][1]
    v = N.n("ShaderNodeVectorMath", {0: P, 1: (s, s, s)}, operation="MULTIPLY").outputs[0]; x = N.n("ShaderNodeTexImage", {"Vector": v}, image=image(f), projection="BOX", projection_blend=0.3).outputs["Color"]
    if e != 1.0:
        x = N.n("ShaderNodeGamma", {0: x, 1: e}).outputs[0]
    return N.melange(1.0, N.melange(1.0, x, k, "MULTIPLY"), N.n("ShaderNodeCombineColor", {i: N.bruit(P, 0.35, 3.0, 0.86, 1.14) for i in range(3)}).outputs[0], "MULTIPLY")


def matiere_simple(nom, coul):
    N = Noeuds(nom); P = N.n("ShaderNodeNewGeometry").outputs["Position"]
    if nom == "MI_GC_Enrobe":                                       # enduit gravillonné : grain fin et serré, plages claires (une texture de gravier y semait des points blancs, vus sur 41 images du premier tour)
        N.relief(P, 90.0, 0.35, 0.006); return N.fini(N.grain(rvba(coul), P, [(160.0, 0.55, 1.45), (1.3, 0.90, 1.10), (0.12, 0.93, 1.07)]))
    if "Lisse" in nom or "Trou" in nom:
        return N.fini(rvba(coul))
    N.relief(P, 14.0 if "Roche" in nom else 25.0, 0.6, 0.05 if "Roche" in nom else 0.015)
    return N.fini(N.grain(rvba(coul), P, [(30.0, 0.75, 1.25), (2.5, 0.78, 1.18), (0.5, 0.88, 1.12)]))


OMBRE_DEBOUT = (0.84, 0.77, 0.68)                                  # écorces : photo / aperçu, à l'ombre, mesuré sur les pins et les chênes du bord (pins 0,81 / 0,72 / 0,67 ; chênes 0,87 / 0,82 / 0,70)


def matiere_image(nom, f, relief=None, repete=True):
    N = Noeuds(nom, 1.0); N.b.inputs["Specular IOR Level"].default_value = 0.0; uv = N.n("ShaderNodeUVMap", uv_map="UV").outputs[0]
    if relief is not None:                                          # carte de relief du paquet : convention DirectX (vert retourné)
        s = N.n("ShaderNodeSeparateColor", {0: N.n("ShaderNodeTexImage", {"Vector": uv}, image=image(relief, True)).outputs["Color"]})
        c = N.n("ShaderNodeCombineColor", {0: s.outputs[0], 1: N.n("ShaderNodeMath", {0: 1.0, 1: s.outputs[1]}, operation="SUBTRACT").outputs[0], 2: s.outputs[2]})
        N.t.links.new(N.n("ShaderNodeNormalMap", {"Color": c.outputs[0], "Strength": 1.0}, uv_map="UV").outputs[0], N.b.inputs["Normal"])
    c = N.n("ShaderNodeTexImage", {"Vector": uv}, image=image(f), extension="REPEAT" if repete else "EXTEND").outputs["Color"]
    if "Ecorce" in nom:                                             # l'aperçu éclaire autant un tronc que la route : or une face verticale à l'ombre ne voit que la moitié du ciel
        c = N.melange(1.0, c, (*OMBRE_DEBOUT, 1.0), "MULTIPLY")
    return N.fini(c)


def matiere_sol(nom, m1, m2, carte, clarte):
    """Les six couches du sol, dosées par les masques du paquet, teintées par la carte de couleur."""
    N = Noeuds(nom, 0.95); P = N.n("ShaderNodeNewGeometry").outputs["Position"]; uv = N.n("ShaderNodeUVMap", uv_map="UV").outputs[0]
    A = N.n("ShaderNodeTexImage", {"Vector": uv}, image=image(m1, True), extension="EXTEND"); B = N.n("ShaderNodeTexImage", {"Vector": uv}, image=image(m2, True), extension="EXTEND")
    a, b = N.n("ShaderNodeSeparateColor", {0: A.outputs["Color"]}), N.n("ShaderNodeSeparateColor", {0: B.outputs["Color"]})
    c = couche(N, P, "paillis", SOL["paillis"], [(55.0, 0.55, 1.45), (9.0, 0.78, 1.22)])
    for cle, masque, g in (("aiguilles", a.outputs[0], [(70.0, 0.55, 1.45), (7.0, 0.75, 1.25)]), ("herbe_verte", a.outputs[1], [(80.0, 0.5, 1.5), (4.0, 0.8, 1.2)]),
                           ("herbe_seche", a.outputs[2], [(80.0, 0.55, 1.45), (4.0, 0.8, 1.2)]), ("terre", A.outputs["Alpha"], [(35.0, 0.7, 1.3), (3.0, 0.85, 1.15)]),
                           ("roche", b.outputs[0], [(25.0, 0.6, 1.4), (4.0, 0.75, 1.25)])):
        c = N.melange(masque, c, couche(N, P, cle, SOL[cle], g))
    if carte is not None:                                          # carte de couleur : teinte relative à sa clarté moyenne, à moitié force
        t = N.n("ShaderNodeTexImage", {"Vector": N.n("ShaderNodeUVMap", uv_map="CARTE").outputs[0]}, image=image(carte)); k = [1.0 / float(lin(v / 255.0)) for v in (125.0, 118.0, 105.0)]          # carte neutre (carte_du_sol.REFERENCE) : couleurs de SOL telles quelles
        c = N.melange(0.5, c, N.melange(1.0, c, N.melange(1.0, t.outputs["Color"], (*k, 1.0), "MULTIPLY"), "MULTIPLY"))
    N.t.links.new(N.n("ShaderNodeBump", {"Height": N.n("ShaderNodeRGBToBW", {0: c}).outputs[0], "Strength": 0.6, "Distance": 0.03}).outputs[0], N.b.inputs["Normal"])
    return N.fini(c)


# Lumière renvoyée de feuille en feuille, que l'aperçu ne calcule pas : part de la couleur ajoutée partout, réglée sur l'ombre des photos (teintes_des_vues.py)
AMBIANCE = (1.35, 0.12); TEINTE_OMBRE = (1.0, 0.845, 0.711)                # lumière du ciel à l'ombre : force, et distance (m) à laquelle les objets voisins la cachent ; réglées pour que la route à l'ombre soit 6,2 / 5,3 / 4 fois moins claire qu'au soleil (R, V, B), comme sur les 1 241 photos
LUEUR = {"pin": 1.2, "Boxthorn": 0.4, "Olivetree": 0.6, "Cypress": 0.6, "Blackmaple": 2.2, "Willow": 0.3, "Fig": 0.6, "grass": 0.8}


def matiere_feuille(nom, coul, translucide=0.5, variation=0.22):
    N = Noeuds(nom, 0.7); r = N.n("ShaderNodeObjectInfo").outputs["Random"]; v = N.n("ShaderNodeAttribute", attribute_name="nuance").outputs["Fac"]
    g = N.n("ShaderNodeMath", {0: N.n("ShaderNodeMapRange", {"Value": r, "To Min": 1 - variation, "To Max": 1 + variation}).outputs[0], 1: v}, operation="MULTIPLY").outputs[0]
    c = N.melange(1.0, rvba(coul), N.n("ShaderNodeCombineColor", {0: g, 1: g, 2: g}).outputs[0], "MULTIPLY"); N.fini(c)
    T = N.n("ShaderNodeBsdfTranslucent", {"Color": c}); S = N.n("ShaderNodeMixShader", {0: translucide, 1: N.b.outputs[0], 2: T.outputs[0]})
    S = N.n("ShaderNodeAddShader", {0: S.outputs[0], 1: N.n("ShaderNodeEmission", {"Color": c, "Strength": next((v for k, v in LUEUR.items() if k.lower() in nom.lower()), 0.2)}).outputs[0]})
    N.t.links.new(S.outputs[0], next(n for n in N.t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return N.m


# --- plantes --------------------------------------------------------------------------------------------------
def _cartes(C, taille, rng, allonge=1.0, vers=None):
    """Petits quadrilatères orientés au hasard, centrés en C (n, 3)."""
    n = len(C); u = rng.normal(size=(n, 3)); u = u if vers is None else u * 0.5 + vers; u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(u, rng.normal(size=(n, 3))); w /= np.linalg.norm(w, axis=1)[:, None]; t = (np.asarray(taille) * rng.uniform(0.6, 1.4, n))[:, None] / 2
    P = np.stack([C - u * t * allonge - w * t, C + u * t * allonge - w * t, C + u * t * allonge + w * t, C - u * t * allonge + w * t], 1).reshape(-1, 3)
    k = 4 * np.arange(n)[:, None]
    return P, np.vstack([k + [0, 1, 2], k + [0, 2, 3]]).astype(np.int32)


def _aiguilles(C, taille, rng, brins=4):
    """Bouquets d'aiguilles : `brins` lames fines en éventail depuis un même point, tournées plutôt vers le haut (pins)."""
    n = len(C); u = rng.normal(size=(n, 3)) + [0, 0, 0.55]; u /= np.linalg.norm(u, axis=1)[:, None]; L = np.asarray(taille) * rng.uniform(0.75, 1.3, n)
    e = np.cross(u, rng.normal(size=(n, 3))); e /= np.linalg.norm(e, axis=1)[:, None]; f = np.cross(u, e); b = C - 0.45 * u * L[:, None]; P = np.zeros((n, brins, 3, 3))
    for k in range(brins):
        a, o = rng.uniform(0.10, 0.85, n)[:, None], (2 * math.pi * k / brins + rng.uniform(0, 1.2, n))[:, None]; d = np.cos(a) * u + np.sin(a) * (np.cos(o) * e + np.sin(o) * f); w = np.cross(d, rng.normal(size=(n, 3))); w *= (0.05 * L / np.linalg.norm(w, axis=1))[:, None]
        P[:, k, 0], P[:, k, 1], P[:, k, 2] = b - w, b + w, b + d * L[:, None]
    return P.reshape(-1, 3), np.arange(3 * n * brins, dtype=np.int32).reshape(-1, 3)


def _tubes(chemins, cotes=6):
    """Branches : liste de (points (n, 3), rayons (n))."""
    V, T, d = [], [], 0; a = np.arange(cotes) * 2 * math.pi / cotes
    for p, r in chemins:
        t = np.gradient(p, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; e = np.where(np.abs(t[:, 2:]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
        u = np.cross(t, e); u /= np.linalg.norm(u, axis=1)[:, None]; w = np.cross(t, u); n = len(p)
        V.append((p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * w[:, None])).reshape(-1, 3))
        i, j = np.meshgrid(np.arange(n - 1), np.arange(cotes), indexing="ij"); j2 = (j + 1) % cotes; q = lambda x, y: d + x * cotes + y  # noqa: E731
        T.append(np.stack([q(i, j), q(i, j2), q(i + 1, j2), q(i, j), q(i + 1, j2), q(i + 1, j)], -1).reshape(-1, 3)); d += n * cotes
    return np.vstack(V), np.vstack(T).astype(np.int32)


def plante(essence, nom, haut, large, profil, mats, fin=False):
    """Forme d'une plante du jeu à ses vraies dimensions : tronc, branches, et feuillage groupé en touffes dans l'enveloppe mesurée."""
    coul, ecorce, taille, n, genre = FEUILLAGE[essence]; rng = np.random.default_rng(zlib.crc32(nom.encode()))
    if nom == "SM_Boxthorn04":                                               # petit arbuste en plaques croisées (72 sommets, 30 cm) : feuilles claires, peu serrées
        n = 330; a = rng.uniform(0, 2 * math.pi, n); zc = haut * rng.uniform(0.08, 0.95, n); q = np.sqrt(rng.uniform(0, 1, n)) * large / 2 * 1.2 * np.sqrt(np.clip(1.05 - (zc / haut) ** 2, 0.05, 1)); P, F = _cartes(np.column_stack([q * np.cos(a), q * np.sin(a), zc]), 0.028, rng)
        me = maillage(nom, P, F, attributs={"nuance": (np.repeat(np.clip(0.85 + 0.5 * zc / haut + rng.normal(0, 0.12, n), 0.5, 1.6), len(P) // n), "FLOAT")}); me.materials.append(mats(essence, coul)); return me
    if fin:                                                                  # vue de près : feuilles deux fois plus petites, quatre fois plus nombreuses
        taille, n = (taille / 1.4, n * 2) if genre == "pin" else (taille / 2, n * 4)      # les aiguilles sont déjà fines
    if profil:
        r = np.array(profil["rayons_m"]) * haut / profil["haut_m"]
    else:
        r = np.interp((np.arange(10) + 0.5) / 10, [0, 0.15, 0.4, 0.8, 1], [0.55, 0.9, 1.0, 0.75, 0.3]) * large / 2
    z = (np.arange(10) + 0.5) / 10 * haut; nu = 0.0
    if genre != "buisson":                                                   # bas du feuillage : premier dixième au-dessus de 45 % du plus grand rayon
        k = int(np.argmax(r > 0.45 * r.max())); nu = 0.0 if k == 0 else z[k] - 0.05 * haut
    dens = np.where(z >= nu, np.maximum(r, 0.05) ** 2, 0.0); dens /= dens.sum(); nt = {"pin": 190, "feuillu": 210, "buisson": 150}[genre] if haut > 1.5 else 40
    dz = rng.choice(10, nt, p=dens); zt = z[dz] + rng.uniform(-0.05, 0.05, nt) * haut; rm = np.interp(zt, z, r)
    q = np.sqrt(rng.uniform(0.12, 1.0, nt)) if genre != "buisson" else np.sqrt(rng.uniform(0.2, 1.0, nt)); a = rng.uniform(0, 2 * math.pi, nt)
    rt = np.clip({"pin": 0.17, "feuillu": 0.19, "buisson": 0.24}[genre] * r.max() * rng.uniform(0.7, 1.35, nt), 0.05, 1.6); rr = np.maximum(rm - rt * 0.8, 0.0) * q
    T = np.column_stack([rr * np.cos(a), rr * np.sin(a), np.clip(zt, rt * 0.5, haut - rt * 0.45)])
    n = int(n * min(1.0, (haut / 4.0) ** 0.7 + 0.25)); taille *= min(1.0, 0.4 + haut / 8.0)
    # surface de feuilles : quatre fois la silhouette au moins (pins : presque trois, on voit le ciel et les branches au travers), sinon les grands modèles (posés à petite échelle près de la route) semblaient nus
    manque = (2.8 if genre == "pin" else 4.0) * float((2 * r[z >= nu]).sum() * haut / 10) / (n * 1.05 * taille ** 2 * (2.2 if genre == "pin" else 1.0)); n = int(n * min(max(manque, 1.0), 1.6)); taille *= math.sqrt(max(manque / 1.6, 1.0)); n = int(n * (AIGUILLES if genre == "pin" else 1.0)); i = rng.choice(nt, n, p=rt ** 2 / (rt ** 2).sum()); d = rng.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    ap = np.array([1.0, 1.0, 0.55 if genre == "pin" else 0.75]); C = T[i] + d * (rt[i] * rng.uniform(0.55, 1.0, n) ** 0.5)[:, None] * ap; C[:, 2] = np.clip(C[:, 2], 0.02, haut)
    P, F = _aiguilles(C, 2.2 * taille, rng) if genre == "pin" else _cartes(C, taille, rng); nu_ = np.repeat(np.clip(0.9 + 0.35 * (C[:, 2] - T[i][:, 2]) / rt[i] + rng.normal(0, 0.14, n), 0.35, 1.5), len(P) // n)
    ch = []; ep = {"pin": 0.018, "feuillu": 0.02, "buisson": 0.010}[genre] * haut
    if haut > 1.2:
        top = haut * (0.9 if genre == "pin" else 0.7); zz = np.linspace(-min(0.3, 1.7 * ep), top, 9); c = np.cumsum(rng.normal(0, 0.012 * haut, (9, 2)), 0) * (genre != "buisson"); axe = np.column_stack([c - c[0], zz])
        ch.append((axe, ep * np.linspace(1.15, 0.3, 9)))
        for j in range(0, nt, 3):
            b = max(min(T[j, 2] - 0.45 * np.hypot(*T[j, :2]), top * 0.97), 0.1); p0 = np.array([np.interp(b, zz, axe[:, 0]), np.interp(b, zz, axe[:, 1]), b]); m = (p0 + T[j]) / 2 + [0, 0, 0.08 * np.linalg.norm(T[j] - p0)]
            ch.append((np.array([p0, m, T[j]]), ep * np.array([0.30, 0.18, 0.06])))
    if ch:
        Pb, Fb = _tubes(ch); P2 = np.vstack([P, Pb]); F2 = np.vstack([F, Fb + len(P)]); nua = np.concatenate([nu_, np.ones(len(Pb))])
    else:
        P2, F2, nua = P, F, nu_
    me = maillage(nom, P2, F2, attributs={"nuance": (nua, "FLOAT")}); me.materials.append(mats(essence, coul)); me.materials.append(mats("ecorce_" + essence, ecorce))
    idx = np.zeros(len(F2), np.int32); idx[len(F):] = 1; me.polygons.foreach_set("material_index", idx)
    return me


def touffe(nom, haut, large, mats):
    coul, n = next(v for k, v in HERBE.items() if k.lower() in nom.lower()); rng = np.random.default_rng(zlib.crc32(nom.encode()))
    a, q = rng.uniform(0, 2 * math.pi, n), np.sqrt(rng.uniform(0, 1, n)) * large / 2; B = np.column_stack([q * np.cos(a), q * np.sin(a), np.full(n, -0.02)]); h = haut * rng.uniform(0.35, 1.0, n)
    d = rng.normal(0, 0.45, (n, 2)) * h[:, None]; S = B + np.column_stack([d, h]); w = np.column_stack([-np.sin(a), np.cos(a), np.zeros(n)]) * (0.0015 + 0.0025 * large)          # brins de 5 à 10 mm de large
    M = (B + S) / 2 + np.column_stack([-d * 0.15, 0.1 * h]); P = np.stack([B - w, B + w, M + w * 0.7, M - w * 0.7, S], 1).reshape(-1, 3); k = 5 * np.arange(n)[:, None]
    F = np.vstack([k + [0, 1, 2], k + [0, 2, 3], k + [3, 2, 4]]).astype(np.int32)
    me = maillage(nom, P, F, attributs={"nuance": (np.repeat(rng.uniform(0.7, 1.25, n), 5), "FLOAT")}); me.materials.append(mats(nom, coul))
    return me


# --- scène ----------------------------------------------------------------------------------------------------
# Teintes des objets du jeu absents d'ici (boîtes aux vraies dimensions ; véhicules en volumes simples)
COULEURS_JEU = {"panneau_arrivee": (0.75, 0.10, 0.09), "panneau_annonce_arrivee": (0.88, 0.72, 0.10), "panneau_radio": (0.86, 0.72, 0.12), "panneau_stop": (0.75, 0.08, 0.08), "panneau_fin_de_zone": (0.80, 0.74, 0.62), "panneau_depart": (0.75, 0.10, 0.09),
                "horloge_de_depart": (0.12, 0.12, 0.13), "table_pliante": (0.78, 0.78, 0.76), "chaise_pliante": (0.15, 0.22, 0.36), "extincteur": (0.74, 0.08, 0.07), "piquet_rubalise": (0.90, 0.90, 0.88),
                "voiture_garee_fourgon": (0.62, 0.68, 0.74), "voiture_garee_monospace": (0.42, 0.44, 0.46), "voiture_garee_citadine": (0.70, 0.71, 0.72), "voiture_garee_berline": (0.86, 0.86, 0.85), "voiture_garee_organisation": (0.45, 0.08, 0.08)}


def voiture(nom, lo, hi, coul, fourgon):
    """Voiture en volumes simples (caisse, vitres, roues) aux dimensions du modèle du jeu ; avant vers +x."""
    L, H = hi[0] - lo[0], hi[2] - lo[2]; prof = [(0, .22), (0, .62), (.04, .97), (.72, 1.0), (.86, .62), (.99, .55), (1, .22)] if fourgon else [(0, .22), (0, .62), (.12, .92), (.30, 1.0), (.55, .98), (.72, .64), (.97, .54), (1, .22)]
    vit = [(.06, .66), (.08, .92), (.70, .94), (.82, .66)] if fourgon else [(.07, .64), (.16, .90), (.31, .95), (.54, .93), (.68, .64)]; V, F, I = [], [], []

    def flanc(pts, y0, y1, m):
        n, k = len(pts), len(V); V.extend([(lo[0] + a * L, y, lo[2] + b * H) for y in (y0, y1) for a, b in pts]); F.extend([tuple(range(k, k + n)), tuple(range(k + 2 * n - 1, k + n - 1, -1))] + [(k + i, k + n + i, k + n + (i + 1) % n, k + (i + 1) % n) for i in range(n)]); I.extend([m] * (n + 2))
    flanc(prof, -hi[1], -lo[1], 0); flanc(vit, -hi[1] - 0.004, -lo[1] + 0.004, 1)
    for a in (.17, .82):
        flanc([(a + .33 / L * math.cos(q), (.33 + .33 * math.sin(q)) / H) for q in np.linspace(0, 2 * math.pi, 12, endpoint=False)], -hi[1] - 0.006, -lo[1] + 0.006, 1)
    me = bpy.data.meshes.new(nom); me.from_pydata(V, [], F); me.materials.append(matiere_simple("caisse_" + nom, coul)); me.materials.append(matiere_simple("vitres", (0.05, 0.055, 0.06))); me.polygons.foreach_set("material_index", I); me.update(); return me


def pieces(nom, L):
    """Objet simple fait de boîtes : [(coin bas, coin haut, couleur)], dans le repère de Blender."""
    F = np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [3, 2, 1, 0]]); me = bpy.data.meshes.new(nom); V, faces, rang, C = [], [], [], []
    for k, (a, b, c) in enumerate(L):
        V += [(x, y, z) for z in (a[2], b[2]) for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))]; faces += [tuple(int(q) for q in f + 8 * k) for f in F]; C += [c] if c not in C else []; rang += [C.index(c)] * 6
    me.from_pydata(V, [], faces); [me.materials.append(matiere_simple(f"piece_Lisse_{c}", c)) for c in C]; me.polygons.foreach_set("material_index", rang); me.update(); return me


def objet_du_jeu(k, lo, hi, coul):
    """Panneau sur pieds, table, chaise ou horloge du jeu en volumes simples (None : une boîte suffit)."""
    x0, x1, y0, y1, h = lo[0], hi[0], -hi[1], -lo[1], hi[2]; ym = (y0 + y1) / 2; gris, blanc = (0.45, 0.46, 0.47), (0.88, 0.88, 0.86)
    pied = lambda x, y, z, e=0.015, c=gris: ((x - e, y - e, 0.0), (x + e, y + e, z), c)  # noqa: E731
    if k.startswith("panneau_"):
        z = 0.22 * h; return [((x0, ym - 0.012, z), (x1, ym + 0.012, h), coul), ((x0 + 0.05, ym - 0.016, h - 0.22 * (h - z)), (x1 - 0.05, ym + 0.016, h - 0.08 * (h - z)), blanc), pied(x0 + 0.06, ym, z), pied(x1 - 0.06, ym, z), ((x0 + 0.03, y0, 0.0), (x0 + 0.09, y1, 0.025), gris), ((x1 - 0.09, y0, 0.0), (x1 - 0.03, y1, 0.025), gris)]
    if k == "table_pliante":
        return [((x0, y0, h - 0.03), (x1, y1, h), coul)] + [pied(x, y, h - 0.03) for x in (x0 + 0.05, x1 - 0.05) for y in (y0 + 0.05, y1 - 0.05)]
    if k == "chaise_pliante":
        d = min(x1 - x0, y1 - y0) / 2 - 0.05; return [((-d, -d, 0.43), (d, d, 0.47), coul), ((-d, d - 0.03, 0.55), (d, d, 0.95), coul)] + [pied(x, y, 0.43 if y < 0 else 0.95, 0.012) for x in (-d, d) for y in (-d, d)]
    if k == "horloge_de_depart":
        return [((x0 * 0.7, ym - 0.05, h - 0.32), (x1 * 0.7, ym + 0.05, h), coul)] + [pied(x, y, h - 0.32) for x, y in ((x0 + 0.03, y0 + 0.03), (x1 - 0.03, y0 + 0.03), (0.0, y1 - 0.03))]
    return None


def piquet(nom, haut):
    """Piquet de rubalise du jeu : fût mince sur un pied rond (l'emprise du modèle est celle du pied, pas du fût)."""
    P, T = _tubes([(np.array([[0, 0, 0.05], [0, 0, haut]]), np.array([0.02, 0.02])), (np.array([[0, 0, 0.0], [0, 0, 0.05], [0, 0, 0.055]]), np.array([0.2, 0.19, 0.02]))], 10)
    return maillage(nom, P, T, None, matiere_simple("piquet", (0.80, 0.80, 0.78)))


def personne(k, role):
    """Silhouette d'un personnage du jeu (les vrais ne sont pas dans le cloud) : place, taille et couleur seulement."""
    v = np.linspace; corps = [(np.array([[0, s * 0.10, 0.0], [0, s * 0.10, 0.45], [0, s * 0.09, 0.88]]), np.array([0.06, 0.065, 0.085])) for s in (-1, 1)]
    buste = [(np.array([[0, 0, z] for z in v(0.86, 1.48, 5)]), np.array([0.15, 0.17, 0.18, 0.19, 0.10]))] + [(np.array([[0, s * 0.21, 1.40], [0.03, s * 0.27, 1.12], [0.12, s * 0.24, 0.90]]), np.array([0.06, 0.05, 0.04])) for s in (-1, 1)]
    tete = [(np.array([[0, 0, z] for z in v(1.50, 1.76, 5)]), np.array([0.05, 0.09, 0.105, 0.095, 0.03]))]; V, T, I, d = [], [], [], 0
    for m, L in enumerate((corps, buste, tete)):
        P, t = _tubes(L, 9); V.append(P); T.append(t + d); I += [m] * len(t); d += len(P)
    haut = (0.85, 0.42, 0.10) if any(w in role.lower() for w in ("commissaire", "officiel", "marshal")) else [(0.16, 0.20, 0.30), (0.33, 0.35, 0.30), (0.45, 0.16, 0.14), (0.22, 0.22, 0.23)][k % 4]
    me = maillage(f"personne_{k}", np.vstack(V), np.vstack(T), None, matiere_simple("pantalon", (0.17, 0.18, 0.22))); me.materials.append(matiere_simple(f"veste_{haut}", haut)); me.materials.append(matiere_simple("peau", (0.72, 0.55, 0.45)))
    me.polygons.foreach_set("material_index", np.array(I, np.int32)); me.update(); return me


class Scene:
    def __init__(self, cams, exclure=()):
        self.m = json.loads((PAQUET / "manifeste.json").read_text(encoding="utf-8")); self.ref = json.loads((ROOT / "modele" / "repere.json").read_text(encoding="utf-8"))
        self.C = np.array([self.local(c["position"]) for c in cams]); self.exclure = set(exclure)
        bpy.ops.wm.read_factory_settings(use_empty=True); self.sc = bpy.context.scene; self.mats, self.modeles = {}, {}
        self.reserve = bpy.data.scenes.new("reserve")
        self.veg = attribution.charger(str(KIT)); self.profils = {k: v for f in json.loads((KIT / "releves" / "profils_arbres.json").read_text(encoding="utf-8"))["familles"].values() for k, v in f.items()}
        self.textures = {e["nom"]: PAQUET / e["fichier"] for e in self.m["elements"] if e["type"] == "Texture2D"}; self.mi = {e["nom"]: e for e in self.m["elements"] if e["type"] == "MaterialInstance"}
        self.props = self._props()

    def local(self, p):
        return np.array([p[0] - self.ref["x0"], p[1] - self.ref["y0"], p[2] - self.ref["z0"]])

    def dist(self, P):
        """Distance en plan à la caméra la plus proche."""
        P = np.atleast_2d(P)[:, :2]; d = np.full(len(P), np.inf)
        for c in self.C:
            d = np.minimum(d, np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]))
        return d

    def _props(self):
        f = ROOT / "data" / "reference" / "mobilier_bord_de_route.json"
        t = json.loads(f.read_text(encoding="utf-8")).get("types", {}) if f.exists() else {}
        return {v["maillage_jeu"].rsplit("/", 1)[-1]: {**v, "type": k} for k, v in t.items() if isinstance(v, dict) and "maillage_jeu" in v}

    def feuille(self, nom, coul):
        if nom not in self.mats:
            self.mats[nom] = matiere_simple(nom, coul) if nom.startswith("ecorce") else matiere_feuille(nom, coul)
        return self.mats[nom]

    def matiere(self, nom):
        if nom in self.mats:
            return self.mats[nom]
        p = self.mi.get(nom, {}).get("parametres_texture", {})
        if nom.startswith("MI_Sol_"):
            c = self.m["sol"]["carte"]; m = matiere_sol(nom, self.textures[p["MasksA (T2d)"]], self.textures[p["MasksB (T2d)"]], self.textures.get(p.get("Texture", "T_Sol_Carte")), 118.0 / 255); self.carte = c
        elif nom in MATIERES:
            m = matiere_simple(nom, MATIERES[nom])
        elif "Simple_BaseColor_Texture" in p:
            rel = self.textures.get(p.get("Simple_Normal_Texture")); m = matiere_image(nom, self.textures[p["Simple_BaseColor_Texture"]], rel, "ointain" not in nom)
        else:
            m = matiere_simple(nom, (0.6, 0.57, 0.5))
        self.mats[nom] = m
        return m

    def monde(self, x, y):
        """Repère Blender -> monde du jeu (m), par le placement du paquet : sert à lire la carte de couleur."""
        o = json.loads((ROOT / "export" / "stage_ir" / "notre_dame_d_orgnon" / "stage.json").read_text(encoding="utf-8"))["coordinates"]["origin"]; p = self.m["sol"]["placement"]
        ix, iz = x + self.ref["x0"] - o["lambert93_x_m"], -y - (self.ref["y0"] - o["lambert93_y_m"]); t = math.radians(p["theta_deg"]); c, s = math.cos(t), math.sin(t); dx, dz = ix - p["cx"], iz - p["cz"]
        return c * dx + s * dz + p["tx"], -s * dx + c * dz + p["tz"]

    def maillages(self):
        n = 0
        for e in self.m["elements"]:
            if e["type"] != "StaticMesh" or not e.get("acteur"):
                continue
            fam = e["fichier"].split("/")[1]; a = np.array(e["acteur"]["position_cm"]) / 100; lo, hi = (np.array(e["bornes_locales_cm"][k]) / 100 for k in ("min", "max"))
            if fam in self.exclure:
                continue
            boite = np.array([a[0] + lo[0], -(a[1] + hi[1]), a[0] + hi[0], -(a[1] + lo[1])]); q = np.maximum(np.maximum(boite[:2] - self.C[:, :2], self.C[:, :2] - boite[2:]), 0)
            if np.hypot(q[:, 0], q[:, 1]).min() > PORTEE.get(fam, PORTEE["autre"]):
                continue
            g, nr, uv, tri = lire_glb(PAQUET / e["fichier"]); P = np.column_stack([g[:, 0], -g[:, 2], g[:, 1]]); N = np.column_stack([nr[:, 0], -nr[:, 2], nr[:, 1]])
            v = P[tri[:4000]]; f = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); t = tri if (f * N[tri[:4000, 0]]).sum() > 0 else tri[:, [0, 2, 1]]
            if uv is not None:                                      # Blender : v vers le haut ; glTF : v vers le bas
                uv = np.column_stack([uv[:, 0], 1 - uv[:, 1]])
            me = maillage(e["nom"], P, t, uv, self.matiere(e["materiau"]), N)
            if fam == "terrain_jeu":
                X, Y = self.monde(P[:, 0] + a[0], P[:, 1] - a[1]); c = {**self.m["sol"]["carte"], **self.mi.get(e["materiau"], {}).get("parametres_scalaires", {})}; S = 70.0 * c["UVDivideWP"]; u0, v0 = (X + c["U_Add"] / 100) / S, (Y + c["V_Add"] / 100) / S
                me.uv_layers.new(name="CARTE").uv.foreach_set("vector", np.column_stack([v0, u0])[t.ravel()].astype(np.float32).ravel())
            o = poser(me, self.sc, (a[0], -a[1], a[2])); o.visible_shadow = bool(e["acteur"].get("ombre_portee", True)); n += len(t)
        return n

    def modele(self, cle):
        """Forme de remplacement d'un modèle du jeu (ou maillage à nous du paquet), hors de la scène rendue. « chemin#pres » : la version détaillée."""
        if cle in self.modeles:
            return self.modeles[cle]
        chemin, fin = cle.replace("#pres", ""), cle.endswith("#pres"); nom = chemin.rsplit("/", 1)[-1]; dossier = chemin.rsplit("/", 1)[0]; ess = dossier.rsplit("/", 1)[-1]; e = next((x for x in self.m["elements"] if x["nom"] == nom and x["type"] == "StaticMesh"), None)
        dim = {x["nom"]: x for x in (self.veg or {}).get(dossier, [])}.get(nom)
        if e is not None:
            g, nr, uv, tri = lire_glb(PAQUET / e["fichier"]); P = np.column_stack([g[:, 0], -g[:, 2], g[:, 1]]); me = maillage(nom, P, tri[:, [0, 2, 1]], np.column_stack([uv[:, 0], 1 - uv[:, 1]]) if uv is not None else None, self.matiere(e["materiau"]))
        elif ess in FEUILLAGE and dim:
            p = self.profils.get(nom); me = plante(ess, nom, p["haut_m"] if p else dim["haut_cm"] / 100, dim["largeur_cm"] / 100, p, self.feuille, fin)
        elif dim and any(k.lower() in nom.lower() for k in HERBE):
            me = touffe(nom, dim["haut_cm"] / 100, dim["largeur_cm"] / 100, self.feuille)
        else:
            t = self.props.get(nom, {}); b = t.get("bornes_cm") or {"min": [-20, -20, 0], "max": [20, 20, 100 * t.get("hauteur_native_m", 1.0)]}; lo, hi = np.array(b["min"]) / 100, np.array(b["max"]) / 100; k = t.get("type", "")
            if k == "piquet_rubalise":
                me = piquet(nom, hi[2])
            elif k.startswith("voiture"):
                me = voiture(nom, lo, hi, COULEURS_JEU.get(k, (0.55, 0.56, 0.58)), "fourgon" in k)
            elif objet_du_jeu(k, lo, hi, (0, 0, 0)):
                me = pieces(nom, objet_du_jeu(k, lo, hi, COULEURS_JEU.get(k, (0.6, 0.57, 0.5))))
            else:
                P = np.array([[x, -y, z] for z in (lo[2], hi[2]) for x, y in ((lo[0], hi[1]), (hi[0], hi[1]), (hi[0], lo[1]), (lo[0], lo[1]))]); F = np.array([[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7], [4, 5, 6], [4, 6, 7]])
                me = maillage(nom, P, F, None, matiere_simple("jeu_" + k, COULEURS_JEU.get(k, (0.6, 0.57, 0.5))))
        o = bpy.data.objects.new(nom, me); self.reserve.collection.objects.link(o); self.modeles[cle] = o
        return o

    def instances(self):
        n = 0; lots = {}
        for g in self.m["elements"]:
            if g["type"] != "InstanceGroup":
                continue
            fam = g["fichier"].split("/")[1]
            if fam in self.exclure:
                continue
            d = table(g["fichier"]); P = np.column_stack([d["x_cm"], -d["y_cm"], d["z_cm"]]) / 100; i = np.flatnonzero(self.dist(P) < PORTEE.get(fam, PORTEE["autre"]))
            if not len(i):
                continue
            pres = self.dist(P) < 16.0; ech = d.get("echelle"); dossier = g["maillage_jeu"].rsplit("/", 1)[0]; nom = g["maillage_jeu"].rsplit("/", 1)[1]; diam = d.get("diametre_houppier_m", d.get("diametre_m")); ty = d.get("tangage_deg"); ro = d.get("roulis_deg"); ids = d["id"].astype(int) if "id" in d else np.arange(len(P))
            for j in i:
                if ech is not None and np.isfinite(ech[j]):
                    c, s = nom, float(ech[j])
                elif self.veg and dossier in self.veg:
                    c, s = attribution.choisir(self.veg[dossier], float(d["hauteur_voulue_m"][j]), float(diam[j]) if diam is not None and np.isfinite(diam[j]) else None, f"{g['nom']}:{ids[j]}")
                else:
                    c, s = nom, 1.0
                lots.setdefault(f"{dossier}/{c}" + ("#pres" if pres[j] and dossier.rsplit("/", 1)[-1] in FEUILLAGE else ""), []).append((*P[j], math.radians(ro[j]) if ro is not None else 0.0, -math.radians(ty[j]) if ty is not None else 0.0, -math.radians(d["lacet_deg"][j]), s))
        for k, L in lots.items():
            A = np.array(L); semer("lot_" + k.rsplit("/", 1)[-1], self.sc, self.modele(k), A[:, :3], A[:, 3:6], np.repeat(A[:, 6:], 3, 1)); n += len(A)
        return n

    def personnages(self, f):
        """Silhouettes aux places des personnages (liste écrite par comparaison_photos.py, d'après mobilier.personnages())."""
        for k, p in enumerate(json.loads(f.read_text(encoding="utf-8")) if f.exists() else []):
            q = self.local((p["x"], p["y"], p["z"]))
            if self.dist(q)[0] < 200:
                o = bpy.data.objects.new(p["actor"], personne(k, p["role"])); o.location = q; o.rotation_euler = (0, 0, math.radians(90 - p["cap_deg"])); self.sc.collection.objects.link(o)

    def ciel(self, az, el):
        w = self.sc.world or bpy.data.worlds.new("ciel"); self.sc.world = w; w.use_nodes = True; T = w.node_tree; T.nodes.clear()
        s = T.nodes.new("ShaderNodeTexSky"); s.sky_type = "MULTIPLE_SCATTERING"; s.sun_disc = True; s.sun_elevation = math.radians(el); s.sun_rotation = math.radians(az); s.altitude = 400; s.air_density = 1.0; s.aerosol_density = 1.6; s.ozone_density = 1.0
        b, o = T.nodes.new("ShaderNodeBackground"), T.nodes.new("ShaderNodeOutputWorld"); b.inputs[1].default_value = 1.0; q = T.nodes.new("ShaderNodeMix"); q.data_type, q.blend_type = "RGBA", "MULTIPLY"; E = [i for i in q.inputs if i.enabled]; E[0].default_value = 1.0; E[2].default_value = (*TEINTE_OMBRE, 1.0)
        h = T.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = 0.55; T.links.new(s.outputs[0], h.inputs["Color"])          # écart de couleur soleil / ombre adouci, comme par l'appareil
        T.links.new(h.outputs[0], E[1]); T.links.new(next(x for x in q.outputs if x.enabled), b.inputs[0])
        # vu directement, le ciel est bleu et un peu plus clair, comme sur les photos ; il n'éclaire pas plus pour autant
        v = T.nodes.new("ShaderNodeBackground"); v.inputs[1].default_value = 1.5; h2 = T.nodes.new("ShaderNodeHueSaturation"); h2.inputs["Saturation"].default_value = 1.05; T.links.new(s.outputs[0], h2.inputs["Color"]); T.links.new(h2.outputs[0], v.inputs[0])
        m = T.nodes.new("ShaderNodeMixShader"); T.links.new(T.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], m.inputs[0]); T.links.new(b.outputs[0], m.inputs[1]); T.links.new(v.outputs[0], m.inputs[2]); T.links.new(m.outputs[0], o.inputs[0])

    def rendre(self, cam, sortie, ech, fils, passes=False):
        sc = self.sc; r = sc.render; r.engine = "CYCLES"; cy = sc.cycles; cy.device = "CPU"; cy.samples = ech; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.use_denoising = True
        cy.max_bounces, cy.diffuse_bounces, cy.transmission_bounces, cy.glossy_bounces, cy.transparent_max_bounces = 3, 2, 2, 1, 2; cy.use_fast_gi = True; cy.fast_gi_method = "REPLACE"; cy.ao_bounces_render = 1; sc.world.light_settings.ao_factor, sc.world.light_settings.distance = AMBIANCE; cy.sample_clamp_indirect = 6; r.use_persistent_data = True; r.threads_mode = "FIXED"; r.threads = fils
        if hasattr(cy, "texture_limit_render"):                    # images ramenées à 2 048 pixels : un pixel de panorama couvre 9 mm à 3 m, et la mémoire tombe de moitié
            r.use_simplify = True; cy.texture_limit_render = "2048"
        r.resolution_x, r.resolution_y, r.resolution_percentage = cam["largeur"], cam["hauteur"], 100; r.film_transparent = False
        r.image_settings.file_format = "HDR"; r.image_settings.color_mode = "RGB"
        o = sc.camera
        if o is None:
            o = bpy.data.objects.new("camera", bpy.data.cameras.new("camera")); sc.collection.objects.link(o); sc.camera = o
        c = o.data; c.sensor_fit = "HORIZONTAL"; c.clip_start, c.clip_end = 0.1, 60000
        if "az" in cam:                                            # panorama : azimut et élévation réguliers, comme la photo 360°
            c.type = "PANO"; q = c if hasattr(c, "latitude_min") else c.cycles; q.panorama_type = "EQUIRECTANGULAR"
            q.longitude_min, q.longitude_max = (math.radians(v) for v in cam["az"]); q.latitude_min, q.latitude_max = (math.radians(v) for v in cam["el"])
        else:
            c.type = "PERSP"; c.angle = math.radians(cam["fov_deg"])
        o.location = self.local(cam["position"]); o.rotation_euler = (math.radians(90 + cam["elevation_deg"]), 0, -math.radians(cam["cap_deg"]))
        if passes:                                                # matière et distance vues en chaque pixel : pour mesurer les écarts de teinte par matière (outils/teintes_des_vues.py)
            v = sc.view_layers[0]; v.use_pass_material_index = True; v.use_pass_z = True
            for i, m in enumerate(bpy.data.materials, 1):
                m.pass_index = i
        s = r.image_settings
        if passes:                                                # une image à plusieurs couches (couleur, matière, distance), puis la couleur seule en .hdr
            if hasattr(s, "media_type"):
                s.media_type = "MULTI_LAYER_IMAGE"
            s.file_format = "OPEN_EXR_MULTILAYER"; s.color_depth = "32"; r.filepath = str(Path(sortie).with_suffix(".exr")); bpy.ops.render.render(write_still=True)
            if hasattr(s, "media_type"):
                s.media_type = "IMAGE"
            s.file_format = "HDR"; bpy.data.images["Render Result"].save_render(str(sortie), scene=sc)
        else:
            r.filepath = str(sortie); bpy.ops.render.render(write_still=True)
        if passes:
            Path(sortie).with_suffix(".json").write_text(json.dumps({m.pass_index: m.name for m in bpy.data.materials}, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cameras"); ap.add_argument("sortie"); ap.add_argument("--ech", type=int, default=24); ap.add_argument("--fils", type=int, default=4)
    ap.add_argument("--exclure", default=""); ap.add_argument("--passes", action="store_true"); a = ap.parse_args(sys.argv[1:])
    cams = json.loads(Path(a.cameras).read_text(encoding="utf-8")); D = Path(a.sortie); D.mkdir(parents=True, exist_ok=True); t = time.time()
    S = Scene(cams, [x for x in a.exclure.split(",") if x]); nt = S.maillages(); t1 = time.time(); ni = S.instances(); S.personnages(Path(a.cameras).parent / "personnages.json"); print(f"scène : {nt} triangles en {t1 - t:.0f} s, {ni} plantes et objets en {time.time() - t1:.0f} s", flush=True); soleil = None
    for c in cams:
        s = tuple(c.get("soleil", (243.0, 31.0)))
        if s != soleil:
            S.ciel(*s); soleil = s
        t = time.time(); S.rendre(c, D / f"{c['nom']}.hdr", a.ech, a.fils, a.passes); print(f"{c['nom']} : {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
