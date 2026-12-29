"""PK des relevés à l'échelle de l'axe final : à relancer quand l'étape 07 a déplacé cet axe (28/12/2026).

    python scripts/outils/suivre_axe.py            # montre ce qui changerait
    python scripts/outils/suivre_axe.py --ecrire   # met à jour les PK, les distances au bord et l'axe de référence

Une partie des relevés (murets, aires, réparations, constructions, objets de course…) donne ses PK sur l'axe FINAL de la chaîne
(data/processed/chaussee_precise.csv). Quand un bord de route est corrigé, cet axe se déplace un peu de côté et sa longueur change de
quelques décimètres : les PK écrits ne désignent plus tout à fait le même endroit. data/reference/axe_final_des_releves.csv garde l'axe
sur lequel ils ont été écrits ; ce script reporte chaque PK d'un axe à l'autre (même point du terrain). À moins de 5 cm près, il ne
touche à rien.

Il en va de même des distances comptées depuis le bord de l'enrobé (« decalage_m ») : un objet ne bouge pas sur le terrain parce que le
bord a été mieux lu. Là où le bord s'est déplacé de plus de 10 cm, la distance est corrigée d'autant ; une aire garde son contour
extérieur. Dans releve_objets.csv, PK et distances sont recalculés depuis les coordonnées. `--bords-avant <chaussee_precise.csv>` ne
corrige que ces distances, depuis une ancienne route gardée à part (PK déjà à jour).
"""
import argparse
import csv
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import pk_releve as pr  # noqa: E402

REF = ROOT / "data" / "reference"; AXE = REF / "axe_final_des_releves.csv"; FINAL = ROOT / "data" / "processed" / "chaussee_precise.csv"
FICHIERS = ("aires_et_pistes.json", "arbres_remarquables.json", "aspect_chaussee.json", "constructions.json", "murets.json", "plantes_corrigees.json",
            "releve_course.json", "releve_permanent.json", "usure_et_peintures.json", "zone_depart.json")
CLE = r'"(?:pk|pk_m|pk_debut_m|pk_fin_m|poteau_pk_m|pied_pk_m)"\s*:\s*'; NB = r'-?\d+(?:\.\d+)?'


COLS = ("pk_m", "x_axe", "y_axe", "x_gauche", "y_gauche", "x_droite", "y_droite")


def lire(f):
    with open(f, encoding="utf-8") as h:
        r = list(csv.DictReader(h))
    return np.array([[float(v[k]) for k in COLS if k in v] for v in r])


def glissement(avant):
    """Déplacement vers l'extérieur (m) des deux bords entre l'ancienne route et la nouvelle, au PK final actuel."""
    N = lire(FINAL); u = np.arange(N[0, 0] + 2, N[-1, 0] - 2, 0.5); D = {}
    for c, sg, k in (("g", -1, 3), ("d", 1, 5)):
        e = []
        for T in (avant, N):
            s, t = pr.reperer(T[:, k:k + 2], "final"); o = np.argsort(s); e.append(np.interp(u, s[o], t[o]))
        D[c] = sg * (e[1] - e[0])
    return u, D


def decaler(texte, u, D, aires=False):
    """Distances au bord d'un fichier de relevé (PK déjà à jour) : l'objet garde sa place sur le terrain. Renvoie (texte, corrections)."""
    n = 0

    def bloc(m):
        nonlocal n
        b = m.group(0); cote = re.search(r'"cote"\s*:\s*"([gd])', b); p = [float(q.group(1)) for k in ("pk_m", "pk_debut_m", "pk_fin_m") if (q := re.search(rf'"{k}"\s*:\s*({NB})', b))]
        if cote is None or not p:
            return b
        if '"echelle_pk"' in b:
            p = [float(v) for v in pr.convertir(np.array(p), "releve", "final")]
        d = D[cote.group(1)]; g = [float(np.interp(v, u, d)) for v in (p[0], p[-1])]; aire = re.search(rf'"profondeur_m"\s*:\s*({NB})', b) if aires else None
        if aire and p[-1] > p[0]:
            g = [float(d[(u >= p[0]) & (u <= p[-1])].mean())] * 2
        if max(abs(v) for v in g) < 0.10:
            return b
        f = lambda v, s: v if v == 0 else (max(0.15, v - s) if v > 0 else v - s)  # noqa: E731
        if aire:                                                                                                       # contour extérieur gardé
            v = float(re.search(rf'"decalage_m"\s*:\s*({NB})', b).group(1)); fin = v + float(aire.group(1)) - g[0]; w = 0.0 if v < 0.15 else max(0.0, v - g[0])
            n += 1; b = re.sub(rf'("decalage_m"\s*:\s*){NB}', lambda q: f"{q.group(1)}{w:.1f}", b); return re.sub(rf'("profondeur_m"\s*:\s*){NB}', lambda q: f"{q.group(1)}{max(0.8, fin - w):.1f}", b)

        def nombres(q):
            v = [float(x) for x in re.findall(NB, q.group(2))]; s = np.linspace(g[0], g[1], len(v)) if len(v) > 1 and "pk_fin_m" in b else [g[0]] * len(v); w = iter(f"{f(x, y):.2f}" for x, y in zip(v, s)); return q.group(1) + re.sub(NB, lambda _: next(w), q.group(2))
        neuf = re.sub(rf'("(?:decalage_m|decalages_m|decalage_fin_m|bord_m)"\s*:\s*)({NB}|\[[^\[\]]*\])', nombres, b); n += neuf != b
        return neuf
    return re.sub(r'\{[^{}]*\}', bloc, texte), n


def bords_deplaces(avant, ecrire):
    if avant.shape[1] < 7:
        print("  distances au bord : l'axe de référence ne porte pas encore les bords, rien à comparer"); return
    u, D = glissement(avant); print(f"bords de l'enrobé : déplacés de {min(v.min() for v in D.values()):+.2f} à {max(v.max() for v in D.values()):+.2f} m, de plus de 10 cm sur {sum((np.abs(v) > 0.1).sum() for v in D.values()) / 2:.0f} m")
    for nom in FICHIERS:
        p = REF / nom; t = p.read_text(encoding="utf-8")
        if nom in ("usure_et_peintures.json", "aspect_chaussee.json", "zone_depart.json", "murets.json"):              # refaits par ailleurs, ou sans distance au bord
            continue
        neuf, n = decaler(t, u, D, nom == "aires_et_pistes.json"); print(f"  {nom} : {n} objets gardés à leur place")
        if ecrire and n:
            p.write_text(neuf, encoding="utf-8", newline="\n")


def objets_releves(ecrire):
    """releve_objets.csv : PK, écart à l'axe et distance au bord recalculés depuis les coordonnées."""
    import plantes_du_bord as pb
    p = REF / "releve_objets.csv"
    with open(p, encoding="utf-8", newline="") as h:
        r = csv.DictReader(h); L = list(r); champs = r.fieldnames
    pk, t, bord, _ = pb.au_bord(np.array([[float(v["x_l93"]), float(v["y_l93"])] for v in L]), pb.bords()); n, m = 0, 0.0
    for v, a, b, c in zip(L, pk, t, bord):
        m = max(m, abs(float(v["bord_m"]) - c)); neuf = {"pk_m": f"{a:.1f}", "ecart_axe_m": f"{b:.2f}", "bord_m": f"{c:.2f}"}; n += abs(float(v["bord_m"]) - c) > 0.1; v.update(neuf)
    print(f"  releve_objets.csv : {len(L)} objets, distance au bord changée de plus de 10 cm pour {n} ({m:.2f} m au plus)")
    if ecrire:
        with open(p, "w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, champs, lineterminator="\n"); w.writeheader(); w.writerows(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ecrire", action="store_true"); ap.add_argument("--bords-avant", type=Path); a = ap.parse_args()
    if a.bords_avant:
        bords_deplaces(lire(a.bords_avant), a.ecrire); objets_releves(a.ecrire)
        if a.ecrire:
            ecrire_axe()
        return
    if not AXE.exists():
        sys.exit(f"{AXE.name} absent : rien à comparer")
    A = lire(AXE); neuf = pr.reperer(A[:, 1:3], "final")[0]; ecart = neuf - A[:, 0]; f = lambda p: float(np.interp(p, A[:, 0], neuf))
    print(f"axe final : écart de PK de {ecart.min():+.2f} à {ecart.max():+.2f} m")
    if np.abs(ecart).max() < 0.05 and (A.shape[1] < 7 or max(np.abs(v).max() for v in glissement(A)[1].values()) < 0.10):
        return

    def nombre(m):
        t = m.group(0); d = len(t.split(".")[1]) if "." in t else 0; v = f(float(t))
        return f"{v:.{d}f}" if d else (t if abs(v - float(t)) < 0.5 else str(round(v)))
    for nom in FICHIERS:
        p = REF / nom; t = p.read_text(encoding="utf-8")
        if nom == "releve_course.json":                                                  # certains objets y sont à l'échelle des photos : « echelle_pk » le dit
            morceaux = re.split(r'(\{[^{}]*\})', t); neuf_t = "".join(m if '"echelle_pk"' in m else re.sub(CLE + rf'(?:{NB}|\[[^\]]*\])', lambda q: re.match(CLE, q.group(0)).group(0) + re.sub(NB, nombre, q.group(0)[re.match(CLE, q.group(0)).end():]), m) for m in morceaux)
        else:
            neuf_t = re.sub(CLE + rf'(?:{NB}|\[[^\]]*\])', lambda q: re.match(CLE, q.group(0)).group(0) + re.sub(NB, nombre, q.group(0)[re.match(CLE, q.group(0)).end():]), t)
            neuf_t = re.sub(r'("points_pk_decalage"\s*:\s*\[)((?:\s*\[[^\]]*\]\s*,?)+)', lambda q: q.group(1) + re.sub(rf'\[\s*({NB})', lambda z: z.group(0)[: z.start(1) - z.start(0)] + nombre(re.match(NB, z.group(1))), q.group(2)), neuf_t)
        n = sum(x != y for x, y in zip(re.findall(NB, t), re.findall(NB, neuf_t)))
        print(f"  {nom} : {n} valeurs changées", "" if len(re.findall(NB, t)) == len(re.findall(NB, neuf_t)) else "(!! nombre de valeurs différent)")
        if a.ecrire and n:
            p.write_text(neuf_t, encoding="utf-8", newline="\n")
    for nom, cle in (("releve_objets.csv", "pk_m"), ("teinte_du_bord.csv", "pk_m")):
        p = REF / nom; brut = p.read_bytes(); fin = "\r\n" if b"\r\n" in brut[:2000] else "\n"
        with open(p, encoding="utf-8", newline="") as h:
            r = csv.DictReader(h); L = list(r); champs = r.fieldnames
        n = 0
        for v in L:
            for c in (cle, *(("pk_fin_m",) if "pk_fin_m" in v and nom == "releve_objets.csv" else ())):
                if v[c] not in ("", None):
                    x = float(v[c]); d = len(v[c].split(".")[1]) if "." in v[c] else 0; y = f"{f(x):.{d}f}"; n += y != v[c]; v[c] = y
        print(f"  {nom} : {n} valeurs changées")
        if a.ecrire and n:
            with open(p, "w", encoding="utf-8", newline="") as h:
                w = csv.DictWriter(h, champs, lineterminator=fin); w.writeheader(); w.writerows(L)
    bords_deplaces(A, a.ecrire); objets_releves(a.ecrire)
    if a.ecrire:
        ecrire_axe()


def ecrire_axe():
    N = lire(FINAL)
    with open(AXE, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(COLS); w.writerows([[f"{v[0]:.0f}", *(f"{x:.2f}" for x in v[1:])] for v in N])
    print(f"axe de référence mis à jour : {AXE.name}")


if __name__ == "__main__":
    main()
