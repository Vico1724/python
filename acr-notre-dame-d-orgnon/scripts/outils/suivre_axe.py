"""PK des relevés à l'échelle de l'axe final : à relancer quand l'étape 07 a déplacé cet axe (28/12/2026).

    python scripts/outils/suivre_axe.py            # montre ce qui changerait
    python scripts/outils/suivre_axe.py --ecrire   # met à jour les PK et l'axe de référence

Une partie des relevés (murets, aires, réparations, constructions, objets de course…) donne ses PK sur l'axe FINAL de la chaîne
(data/processed/chaussee_precise.csv). Quand un bord de route est corrigé, cet axe se déplace un peu de côté et sa longueur change de
quelques décimètres : les PK écrits ne désignent plus tout à fait le même endroit. data/reference/axe_final_des_releves.csv garde l'axe
sur lequel ils ont été écrits ; ce script reporte chaque PK d'un axe à l'autre (même point du terrain), sans rien changer d'autre dans
les fichiers. À moins de 5 cm près, il ne touche à rien.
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


def lire(f):
    with open(f, encoding="utf-8") as h:
        r = list(csv.DictReader(h))
    return np.array([[float(v[k]) for k in ("pk_m", "x_axe", "y_axe")] for v in r])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ecrire", action="store_true"); a = ap.parse_args()
    if not AXE.exists():
        sys.exit(f"{AXE.name} absent : rien à comparer")
    A = lire(AXE); neuf = pr.reperer(A[:, 1:3], "final")[0]; ecart = neuf - A[:, 0]; f = lambda p: float(np.interp(p, A[:, 0], neuf))
    print(f"axe final : écart de PK de {ecart.min():+.2f} à {ecart.max():+.2f} m")
    if np.abs(ecart).max() < 0.05:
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
    if a.ecrire:
        ecrire_axe()


def ecrire_axe():
    N = lire(FINAL)
    with open(AXE, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["pk_m", "x_axe", "y_axe"]); w.writerows([[f"{v[0]:.0f}", f"{v[1]:.2f}", f"{v[2]:.2f}"] for v in N])
    print(f"axe de référence mis à jour : {AXE.name}")


if __name__ == "__main__":
    main()
