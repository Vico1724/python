"""Compare deux versions d'Assetto Corsa Rally et dit ce qui touche nos spéciales (kit mise_a_jour_jeu, LISEZMOI.md).

Entrées, dans Z:\\acrxs\\versions_jeu\\<build>\\ pour chaque version (écrites par avant_ et apres_mise_a_jour.ps1) :
  liste_retoc.txt   tous les morceaux des paquets du jeu avec leur empreinte (retoc list --hash --path --size)
  releve.json       état Steam et fichiers (facultatif)
  tables\\*.json     tables du menu et surfaces exportées par acr-ref (facultatif : il faut le fichier de correspondance)
et, en option : --mods (retoc list des conteneurs de mods mis de côté), --etat (ce qu'a constaté apres_mise_a_jour.ps1 :
instantané, fichier de correspondance, conversion, caches).

Sorties : <sortie>\\comparaison.json (tout le détail) et --rapport (RAPPORT.md, en français, avec un verdict par sujet).
Ne lit que des fichiers ; n'écrit que dans --sortie et --rapport. Python 3.10+, sans dépendance.

  python comparer_versions.py --ancienne Z:\\acrxs\\versions_jeu\\25170642 --nouvelle Z:\\acrxs\\versions_jeu\\<nouveau> \\
         --depot <monodépôt> --mods <fichier> --etat <fichier> --sortie <dossier> --rapport <RAPPORT.md>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

# --- ce dont nos spéciales dépendent ------------------------------------------------------------------------------------
GROUPES = {
    "tables": ("Tables du menu", re.compile(
        r"^/Game/Data/Database/Main/(TrackSelection/DT_Tracks\w*|Common/DT_Levels|Customization/DT_StickersTrackLogos)$")),
    "hafren": ("Hafren South (hôte de nos copies)", re.compile(
        r"^/Game/(Levels/WalesS4HafrenSouth($|/)|Environments/WalesS4HafrenSouth/|Data/Pacenote/Tables/DT_PacenoteHafrenSouth)")),
    "munster": ("Munster (hôte de la greffe)", re.compile(r"^/Game/(Levels/AlsaceS2Munster($|/)|Environments/AlsaceS2Munster/)")),
    "surfaces": ("Matières physiques et surfaces", re.compile(r"/PhysicalMaterials/|/PM_\w+$|PhysMaterialsMapping")),
    "donnees": ("Données de jeu (Data/)", re.compile(r"^/Game/Data/")),
}
H = "/Game/Levels/WalesS4HafrenSouth"
M = "/Game/Levels/AlsaceS2Munster"
NOMMES = {
    H: "Hafren : niveau persistant",
    f"{H}/_Generated_/22VG0QIP9ATUQI633K86KWPFP": "Hafren : cellule de jeu (route, chrono, portes)",
    f"{H}/_Generated_/1LS8FPM8JIMX697U3QIPKC01K": "Hafren : cellule qui reçoit notre décor",
    f"{H}/_Generated_/A0I1JHQ2458PSST2XD0UTWQ2I": "Hafren : officiels du départ",
    f"{H}/_Generated_/0QY7AIYF1F7BYQ1BH0V2NX22R": "Hafren : officiels de l'arrivée",
    "/Game/Environments/WalesS4HafrenSouth/DataAssets/DA_WalesS4HafrenSouthBakedData": "Hafren : physique de la route (BakedData)",
    "/Game/Data/Pacenote/Tables/DT_PacenoteHafrenSouthForward": "Hafren : notes du copilote",
    M: "Munster : niveau persistant",
    f"{M}/_Generated_/D2JQMCALY1NBU69PBHEHCE3DW": "Munster : cellule qui reçoit notre cellule de jeu",
    f"{M}/_Generated_/69JPWJZ5Y8BD1EM0C24DUACC6": "Munster : cellule des officiels du départ",
    f"{M}/_Generated_/0N8AQVJ7YD78A7YCKXH4IQ0OG": "Munster : cellule des officiels de l'arrivée",
    f"{M}/_Generated_/AE9YTP5INQ12MTYV1Q07NQ9SX": "Munster : cellule qui pointe vers notre décor",
    "/Game/Data/Gameplay/PhysicalMaterials/DA_PhysMaterialsMappingCommon": "registre des surfaces de la physique",
    "/Game/Data/Gameplay/PhysicalMaterials/PM_SurfaceTarmacSmooth": "matière de l'enrobé de nos routes",
}
TYPES_OUTILS = ["DBTrack", "DBTrackVariant", "DBTrackLocation", "DBLevel", "BakedDataContainer", "DBStickerTrackLogo",
                "DBTrackLocationLogo", "DBTrackLocationBackground"]
ID_CELLULE = re.compile(r"\b[0-9A-Z]{25}\b")
CHEMIN_JEU = re.compile(r"/(?:Game|Engine)/[A-Za-z0-9_/.\-]+")


# --- lecture ------------------------------------------------------------------------------------------------------------
def chemin_jeu(p: str) -> str:
    """'../../../acr/Content/Levels/X.umap' -> '/Game/Levels/X' (paquet, sans extension)."""
    p = p.removeprefix("../../../")
    for prefixe, racine in (("acr/Content/", "/Game/"), ("Engine/Content/", "/Engine/")):
        if p.startswith(prefixe):
            p = racine + p[len(prefixe):]
            break
    return re.sub(r"\.[A-Za-z0-9]+$", "", p)


def lire_liste(f: Path):
    """Renvoie (paquets: {chemin: tuple des morceaux}, autres: {clé: empreinte}, conteneurs: Counter)."""
    paquets: dict[str, set] = defaultdict(set)
    autres: dict[str, str] = {}
    conteneurs: Counter = Counter()
    for ligne in f.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        c = ligne.split()
        if len(c) < 6:
            continue
        cont, ident, emp, typ, taille, chem = c[0], c[1], c[2], c[3], c[4], " ".join(c[5:])
        conteneurs[cont] += 1
        if chem == "-":
            autres[f"{cont}|{typ}|{ident if typ.startswith('Shader') else ''}"] = emp
        else:
            paquets[chemin_jeu(chem)].add((typ, emp, taille))
    return {k: tuple(sorted(v)) for k, v in paquets.items()}, autres, conteneurs


def lire_json(f: Path):
    try:
        return json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def zone(p: str) -> str:
    s = p.strip("/").split("/")
    if len(s) >= 3 and s[1] in ("Environments", "Levels", "Vehicles", "VehiclesShared", "Data", "Characters", "UI"):
        return "/" + "/".join(s[:3])
    return "/" + "/".join(s[:2])


# --- comparaisons -------------------------------------------------------------------------------------------------------
def comparer_paquets(a: dict, b: dict):
    ajoutes = sorted(set(b) - set(a))
    retires = sorted(set(a) - set(b))
    changes = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    return ajoutes, retires, changes


def lignes_table(d):
    if isinstance(d, list) and d and isinstance(d[0], dict):
        return d[0].get("Rows")
    return None


def schema(v, prefixe="", prof=0, acc=None):
    """Chemins des champs d'une valeur JSON (jusqu'à 4 niveaux), pour voir si la structure des lignes a changé."""
    acc = set() if acc is None else acc
    if prof > 4:
        return acc
    if isinstance(v, dict):
        for k, w in v.items():
            if k in ("LocalizedString", "SourceString", "CultureInvariantString"):
                continue
            acc.add(prefixe + k)
            schema(w, prefixe + k + ".", prof + 1, acc)
    elif isinstance(v, list):
        for w in v[:3]:
            schema(w, prefixe + "[].", prof + 1, acc)
    return acc


def comparer_table(a, b):
    ra, rb = lignes_table(a), lignes_table(b)
    if ra is None or rb is None:
        return None
    ser = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
    sa = set().union(*(schema(v) for v in ra.values())) if ra else set()
    sb = set().union(*(schema(v) for v in rb.values())) if rb else set()
    return {
        "lignes_avant": len(ra), "lignes_apres": len(rb),
        "ajoutees": sorted(set(rb) - set(ra)), "retirees": sorted(set(ra) - set(rb)),
        "changees": sorted(k for k in set(ra) & set(rb) if ser(ra[k]) != ser(rb[k])),
        "champs_ajoutes": sorted(sb - sa), "champs_retires": sorted(sa - sb),
    }


def aplatir(v, prefixe="", acc=None):
    acc = {} if acc is None else acc
    if isinstance(v, dict):
        for k, w in v.items():
            aplatir(w, f"{prefixe}.{k}" if prefixe else k, acc)
    elif isinstance(v, list):
        for i, w in enumerate(v):
            aplatir(w, f"{prefixe}[{i}]", acc)
    else:
        acc[prefixe] = v
    return acc


def comparer_export(a, b):
    """Écarts de valeurs entre deux exports acr-ref d'un même paquet (hors tables)."""
    if a is None or b is None:
        return None
    fa, fb = aplatir(a), aplatir(b)
    cles = sorted(set(fa) | set(fb))
    return [{"champ": k, "avant": fa.get(k), "apres": fb.get(k)} for k in cles if fa.get(k) != fb.get(k)]


def references_projets(depot: Path, ancien: dict):
    """Chemins du jeu cités par nos projets (factices du décor, configurations du rallye, matières) qui existaient dans
    l'ancienne version : ce sont des éléments du jeu que nos paquets importent."""
    refs: dict[str, set] = defaultdict(set)
    for projet in sorted(depot.glob("acr-*")):
        fichiers = [projet / "pc" / "etape2_unreal" / "factices.json", projet / "data" / "reference" / "matieres_du_jeu.json"]
        fichiers += sorted((projet / "pc" / "scripts").glob("rallye_*.json"))
        for f in fichiers:
            if not f.exists():
                continue
            for m in CHEMIN_JEU.findall(f.read_text(encoding="utf-8-sig", errors="replace")):
                p = m.rstrip("./")
                p = re.sub(r"\.[A-Za-z0-9_]+$", "", p) if "." in p.rsplit("/", 1)[-1] else p
                if p in ancien:
                    refs[p].add(projet.name)
    return refs


def ids_hote_munster(depot: Path):
    f = depot / "skill-speciale-rallye" / "hote_munster" / "hote_munster.toml"
    return sorted(set(ID_CELLULE.findall(f.read_text(encoding="utf-8", errors="replace")))) if f.exists() else []


def lire_mods(f: Path | None):
    """retoc list --path des conteneurs de mods (conteneur, morceau, type, chemin) : {conteneur: {paquets}}."""
    mods: dict[str, set] = defaultdict(set)
    if f and f.exists():
        for ligne in f.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            c = ligne.split()
            if len(c) >= 4 and c[-1].startswith("../"):
                mods[c[0]].add(chemin_jeu(c[-1]))
    return mods


# --- rapport ------------------------------------------------------------------------------------------------------------
def liste_md(elements, n=25, fmt=lambda x: f"`{x}`"):
    elements = list(elements)
    if not elements:
        return "aucun"
    t = ", ".join(fmt(e) for e in elements[:n])
    return t + (f" … (+{len(elements) - n})" if len(elements) > n else "")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ancienne", required=True, type=Path)
    ap.add_argument("--nouvelle", required=True, type=Path)
    ap.add_argument("--depot", required=True, type=Path)
    ap.add_argument("--mods", type=Path)
    ap.add_argument("--etat", type=Path)
    ap.add_argument("--sortie", required=True, type=Path)
    ap.add_argument("--rapport", type=Path)
    a = ap.parse_args()

    va, vb = a.ancienne.name, a.nouvelle.name
    pa, oa, ca = lire_liste(a.ancienne / "liste_retoc.txt")
    pb, ob, cb = lire_liste(a.nouvelle / "liste_retoc.txt")
    ajoutes, retires, changes = comparer_paquets(pa, pb)
    etat = lire_json(a.etat) if a.etat else {}
    etat = etat or {}
    ra, rb = lire_json(a.ancienne / "releve.json") or {}, lire_json(a.nouvelle / "releve.json") or {}

    # zones touchées
    zones = defaultdict(Counter)
    for nom, lst in (("ajoutés", ajoutes), ("retirés", retires), ("changés", changes)):
        for p in lst:
            zones[zone(p)][nom] += 1
    zones_triees = sorted(zones.items(), key=lambda kv: -sum(kv[1].values()))

    # groupes de dépendances
    groupes = {}
    for cle, (titre, rx) in GROUPES.items():
        groupes[cle] = {
            "titre": titre,
            "avant": sum(1 for p in pa if rx.search(p)), "apres": sum(1 for p in pb if rx.search(p)),
            "ajoutes": [p for p in ajoutes if rx.search(p)], "retires": [p for p in retires if rx.search(p)],
            "changes": [p for p in changes if rx.search(p)],
        }
    nommes = {}
    for p, quoi in NOMMES.items():
        nommes[p] = {"quoi": quoi, "etat": ("absent avant" if p not in pa else "retiré" if p not in pb else
                                            "changé" if pa[p] != pb[p] else "inchangé")}
    cell = lambda d, base: sum(1 for p in d if p.startswith(base + "/_Generated_/"))
    munster = {"cellules_avant": cell(pa, M), "cellules_apres": cell(pb, M),
               "ids_hote_munster": ids_hote_munster(a.depot)}
    munster["ids_absents"] = [i for i in munster["ids_hote_munster"] if f"{M}/_Generated_/{i}" not in pb]
    hafren_cellules = {"avant": cell(pa, H), "apres": cell(pb, H)}

    # éléments du jeu cités par nos projets
    refs = references_projets(a.depot, pa)
    refs_retires = {p: sorted(v) for p, v in refs.items() if p not in pb}
    refs_changes = {p: sorted(v) for p, v in refs.items() if p in pb and pa[p] != pb[p]}

    # mods mis de côté : ce qu'ils remplacent dans le jeu
    mods = {}
    for cont, pk in sorted(lire_mods(a.mods).items()):
        remplace = sorted(p for p in pk if p in pa or p in pb)
        mods[cont] = {"paquets": len(pk), "remplace": remplace,
                      "remplace_et_change": [p for p in remplace if p in pa and p in pb and pa[p] != pb[p]],
                      "nouveaux_conflits": [p for p in remplace if p not in pa and p in pb]}

    # tables et données exportées
    tables = {}
    for f in sorted((a.ancienne / "tables").glob("*.json")) if (a.ancienne / "tables").exists() else []:
        g = a.nouvelle / "tables" / f.name
        da, db = lire_json(f), lire_json(g) if g.exists() else None
        if db is None:
            tables[f.stem] = None
            continue
        t = comparer_table(da, db)
        tables[f.stem] = t if t is not None else {"export": True, "ecarts": (comparer_export(da, db) or [])[:200]}

    # moteur, shaders, conteneurs
    scripts_change = any(k.endswith("|ScriptObjects|") and ob.get(k) != v for k, v in oa.items())
    shaders = sum(1 for k in set(oa) | set(ob) if "|Shader" in k and oa.get(k) != ob.get(k))
    entetes = sum(1 for k in set(oa) | set(ob) if "|ContainerHeader|" in k and oa.get(k) != ob.get(k))
    cont_nouveaux = sorted(set(cb) - set(ca))
    cont_retires = sorted(set(ca) - set(cb))

    # fichier de correspondance : les types que lisent les outils de table ont-ils changé ?
    diff_usmap = etat.get("diff_usmap_texte") or ""
    types_touches = [t for t in TYPES_OUTILS if re.search(rf"\b{t}\b", diff_usmap)]

    resultat = {
        "ancienne": va, "nouvelle": vb, "date": datetime.now().isoformat(timespec="seconds"),
        "paquets": {"avant": len(pa), "apres": len(pb), "ajoutes": len(ajoutes), "retires": len(retires), "changes": len(changes)},
        "zones": {z: dict(c) for z, c in zones_triees}, "groupes": groupes, "nommes": nommes, "munster": munster,
        "hafren_cellules": hafren_cellules, "references_retirees": refs_retires, "references_changees": refs_changes,
        "mods": mods, "tables": tables, "moteur": {"script_objects_change": scripts_change, "shaders_changes": shaders,
                                                   "entetes_changes": entetes, "conteneurs_nouveaux": cont_nouveaux,
                                                   "conteneurs_retires": cont_retires},
        "types_outils_touches": types_touches, "etat": {k: v for k, v in etat.items() if k != "diff_usmap_texte"},
        "listes": {"ajoutes": ajoutes, "retires": retires, "changes": changes},
    }
    a.sortie.mkdir(parents=True, exist_ok=True)
    (a.sortie / "comparaison.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- verdicts ---
    V = []  # (sujet, niveau, texte) ; niveau : ok / a_faire / bloquant / info
    meme = va == vb
    V.append(("Version", "info", f"{va} → {vb}" + (" (essai à blanc : même version)" if meme else "")))
    inst = etat.get("instantane")
    if inst:
        V.append(("Instantané de l'ancienne version", "ok" if inst.startswith("intact") else "a_faire", inst))
    um = etat.get("mappings")
    if um:
        niveau = "ok" if etat.get("mappings_valide") else "bloquant"
        V.append(("Fichier de correspondance (.usmap)", niveau, um))
    if types_touches:
        V.append(("Types lus par nos outils de table", "bloquant",
                  f"changés dans le fichier de correspondance : {', '.join(types_touches)}. Le code de acr-ref rally-tables "
                  "et d'acr-additive est à revoir avant de refaire la table commune (voir diff_usmap.txt)."))
    elif um and etat.get("mappings_valide"):
        V.append(("Types lus par nos outils de table", "ok", "aucun des types des tables du menu n'a changé"))
    conv = etat.get("conversion")
    if conv:
        V.append(("Conversion des paquets (retoc --version UE5_6)", "ok" if conv.startswith("ok") else "bloquant", conv))
    gt = groupes["tables"]
    tchg = {k: v for k, v in tables.items() if isinstance(v, dict) and "lignes_avant" in v and (v["ajoutees"] or v["retirees"] or v["changees"])}
    struct = {k: v for k, v in tables.items() if isinstance(v, dict) and (v.get("champs_ajoutes") or v.get("champs_retires"))}
    if gt["changes"] or gt["ajoutes"] or gt["retires"]:
        detail = f"{len(gt['changes'])} table(s) changée(s) : {liste_md(p.rsplit('/', 1)[-1] for p in gt['changes'])}."
        if tchg:
            detail += " Lignes : " + "; ".join(f"{k} +{len(v['ajoutees'])} −{len(v['retirees'])} ~{len(v['changees'])}" for k, v in tchg.items()) + "."
        V.append(("Tables du menu", "a_faire", detail + " Notre table commune (copie complète des anciennes) cacherait ces "
                  "changements : elle est à refaire (reconstruire_speciales.ps1)."))
    else:
        V.append(("Tables du menu", "ok", "inchangées : l'ancienne table commune resterait juste, mais on la refait quand même"))
    if struct:
        V.append(("Structure des lignes des tables", "bloquant", "; ".join(
            f"{k} : champs ajoutés {liste_md(v['champs_ajoutes'], 8)}, retirés {liste_md(v['champs_retires'], 8)}" for k, v in struct.items())
            + ". rally-tables et acr-additive copient des lignes modèles : à vérifier avant de refaire la table."))
    gh = groupes["hafren"]
    nh = [f"{v['quoi']} ({v['etat']})" for p, v in nommes.items() if p.startswith(("/Game/Levels/Wales", "/Game/Environments/Wales", "/Game/Data/Pacenote")) and v["etat"] != "inchangé"]
    if gh["changes"] or gh["retires"] or gh["ajoutes"] or nh:
        V.append(("Hafren South", "a_faire", f"{len(gh['changes'])} paquets changés, {len(gh['ajoutes'])} ajoutés, {len(gh['retires'])} retirés "
                  f"(cellules {hafren_cellules['avant']} → {hafren_cellules['apres']}). Éléments utilisés : {liste_md(nh, 10, str)}. "
                  "Nos copies de Hafren sont à reconstruire ; regarder en jeu départ, arrivée, officiels et décor."))
    else:
        V.append(("Hafren South", "ok", f"inchangé ({gh['apres']} paquets) : les routes physiques se reconstruisent à l'identique"))
    mu = munster
    nm = [f"{v['quoi']} ({v['etat']})" for p, v in nommes.items() if p.startswith(M) and v["etat"] != "inchangé"]
    if mu["cellules_apres"] != 512 or mu["ids_absents"] or nm:
        V.append(("Munster (greffe)", "a_faire", f"{mu['cellules_avant']} → {mu['cellules_apres']} cellules (greffe_munster.ps1 a un nombre attendu par version : 512 en 0.6, 509 en 0.7) ; "
                  f"cellules de hote_munster.toml absentes : {liste_md(mu['ids_absents'], 10)} ; {liste_md(nm, 6, str)}. "
                  "Relever à nouveau hote_munster.toml (acr-grand-caunet/docs/21 § 21.11) avant de refaire la greffe."))
    else:
        V.append(("Munster (greffe)", "ok", f"512 cellules, toutes celles de hote_munster.toml présentes ; {len(groupes['munster']['changes'])} paquets changés"))
    gs = groupes["surfaces"]
    ns = [f"{v['quoi']} ({v['etat']})" for p, v in nommes.items() if "PhysicalMaterials" in p and v["etat"] != "inchangé"]
    V.append(("Surfaces de la physique", "a_faire" if (gs["changes"] or gs["retires"] or ns) else "ok",
              (f"{len(gs['changes'])} paquets changés ({liste_md(p.rsplit('/', 1)[-1] for p in gs['changes'])}) ; {liste_md(ns, 6, str)}. "
               if (gs["changes"] or gs["retires"] or ns) else "inchangées. ")
              + "La maniabilité annoncée change : refaire les mesures d'adhérence et de retour de force au pilote (docs/24)."))
    if refs_retires:
        V.append(("Éléments du jeu utilisés par nos décors", "bloquant",
                  f"{len(refs_retires)} n'existent plus : {liste_md(refs_retires)}. Ces objets manqueront dans le décor : "
                  "les remplacer dans les projets puis recuire le décor (chaine_decor.ps1)."))
    else:
        V.append(("Éléments du jeu utilisés par nos décors", "ok",
                  f"{len(refs)} éléments cités, tous présents ; {len(refs_changes)} changés (à regarder en jeu : {liste_md(refs_changes, 8)})"))
    for cont, m in mods.items():
        if not m["remplace"]:
            continue
        stale = m["remplace_et_change"] + m["nouveaux_conflits"]
        V.append((f"Mod mis de côté : {cont}", "a_faire" if stale else "info",
                  f"remplace {len(m['remplace'])} paquet(s) du jeu ({liste_md(p.rsplit('/', 1)[-1] for p in m['remplace'])})"
                  + (f" ; périmé(s) dans la nouvelle version : {liste_md(p.rsplit('/', 1)[-1] for p in stale)}. Ne pas le remettre tel quel."
                     if stale else " ; aucun n'a changé.")))
    V.append(("Moteur", "info", ("classes du jeu changées (attendu à chaque version) ; " if scripts_change else "classes du jeu inchangées ; ")
              + f"{shaders} morceaux de shaders et {entetes} en-têtes de conteneurs changés ; conteneurs nouveaux : {liste_md(cont_nouveaux, 8)}, retirés : {liste_md(cont_retires, 8)}"))
    caches = etat.get("caches")
    if caches:
        V.append(("Caches d'extraction (construction\\legacy-*)", "info", caches))

    bloquants = [v for v in V if v[1] == "bloquant"]
    marque = {"ok": "✅", "a_faire": "🔧", "bloquant": "⛔", "info": "ℹ️"}
    L = [f"# Passage du jeu de la version {va} à la version {vb}", "",
         f"*Rapport écrit le {datetime.now():%d/%m/%Y à %H h %M} par `comparer_versions.py` (kit `skill-speciale-rallye/mise_a_jour_jeu`).*", ""]
    if ra.get("steam") or rb.get("steam"):
        sa, sb = ra.get("steam", {}), rb.get("steam", {})
        L += [f"Manifeste du dépôt {sa.get('manifeste', '?')} → {sb.get('manifeste', '?')} ; exécutable "
              f"{(ra.get('exe') or {}).get('date', '?')} → {(rb.get('exe') or {}).get('date', '?')}.", ""]
    L += ["## Verdict", "",
          ("**Rien ne bloque** : la bascule (`basculer_version.ps1`) et la reconstruction (`reconstruire_speciales.ps1`) peuvent suivre."
           if not bloquants else f"**{len(bloquants)} point(s) bloquant(s)** : à régler avant de reconstruire."), "",
          "| | Sujet | Constat |", "|---|---|---|"]
    L += [f"| {marque[n]} | {s} | {t.replace('|', '/')} |" for s, n, t in V]
    L += ["", "## Ce que la mise à jour a touché", "",
          f"{len(pa)} paquets avant, {len(pb)} après : {len(ajoutes)} ajoutés, {len(retires)} retirés, {len(changes)} changés.", "",
          "| Zone | Ajoutés | Retirés | Changés |", "|---|---:|---:|---:|"]
    L += [f"| `{z}` | {c['ajoutés']} | {c['retirés']} | {c['changés']} |" for z, c in zones_triees[:30]]
    if len(zones_triees) > 30:
        L += [f"| … {len(zones_triees) - 30} autres zones | | | |"]
    L += ["", "## Éléments du jeu dont nos spéciales dépendent", "", "| Élément | Chemin | État |", "|---|---|---|"]
    L += [f"| {v['quoi']} | `{p}` | {v['etat']} |" for p, v in nommes.items()]
    L += ["", f"Cellules : Hafren South {hafren_cellules['avant']} → {hafren_cellules['apres']}, Munster {munster['cellules_avant']} → {munster['cellules_apres']}.", ""]
    for cle in ("tables", "hafren", "munster", "surfaces", "donnees"):
        g = groupes[cle]
        L += [f"### {g['titre']}", "", f"{g['avant']} → {g['apres']} paquets.", "",
              f"- changés : {liste_md(g['changes'], 40)}", f"- ajoutés : {liste_md(g['ajoutes'], 40)}", f"- retirés : {liste_md(g['retires'], 40)}", ""]
    if tables:
        L += ["## Tables et données exportées (lignes)", ""]
        for k, t in tables.items():
            if t is None:
                L += [f"- **{k}** : pas d'export dans la nouvelle version"]
            elif "lignes_avant" in t:
                L += [f"- **{k}** : {t['lignes_avant']} → {t['lignes_apres']} lignes ; ajoutées {liste_md(t['ajoutees'], 20)} ; "
                      f"retirées {liste_md(t['retirees'], 20)} ; changées {liste_md(t['changees'], 20)}"
                      + (f" ; champs ajoutés {liste_md(t['champs_ajoutes'], 10)} ; retirés {liste_md(t['champs_retires'], 10)}"
                         if t["champs_ajoutes"] or t["champs_retires"] else "")]
            else:
                e = t.get("ecarts") or []
                L += [f"- **{k}** : {len(e)} valeur(s) différente(s)" + (" :" if e else "")]
                L += [f"  - `{x['champ']}` : {x['avant']!r} → {x['apres']!r}" for x in e[:25]]
                if len(e) > 25:
                    L += [f"  - … (+{len(e) - 25}, voir comparaison.json)"]
        L += [""]
    if mods:
        L += ["## Mods mis de côté", "", "| Conteneur | Paquets | Remplace dans le jeu | Périmés |", "|---|---:|---|---|"]
        L += [f"| `{c}` | {m['paquets']} | {liste_md((p.rsplit('/', 1)[-1] for p in m['remplace']), 8)} | "
              f"{liste_md((p.rsplit('/', 1)[-1] for p in m['remplace_et_change'] + m['nouveaux_conflits']), 8)} |" for c, m in mods.items()]
        L += [""]
    if refs_changes or refs_retires:
        L += ["## Éléments du jeu cités par nos projets", "",
              f"- retirés : {liste_md((f'{p} ({chr(44).join(v)})' for p, v in refs_retires.items()), 40, str)}",
              f"- changés : {liste_md((f'{p} ({chr(44).join(v)})' for p, v in refs_changes.items()), 40, str)}", ""]
    L += ["## Suite", ""]
    if bloquants:
        L += ["1. Régler les points ⛔ ci-dessus (en général avec Claude : code des outils, relevés de Munster)."]
    L += [f"1. `basculer_version.ps1` (essai), puis `basculer_version.ps1 -Appliquer` : la chaîne passe à la version {vb}.",
          "1. `reconstruire_speciales.ps1`, puis `reconstruire_speciales.ps1 -Installer` (jeu fermé).",
          "1. Essai en jeu (LISEZMOI.md, § 5), puis nouvelles mesures au pilote automatique.", ""]
    texte = "\n".join(L)
    if a.rapport:
        a.rapport.write_text(texte, encoding="utf-8")
    for s, n, t in V:
        print(f"{marque[n]} {s} : {t}")
    print(f"BLOQUANTS : {len(bloquants)}")


if __name__ == "__main__":
    main()
