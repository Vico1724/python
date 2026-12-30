"""Compare les résultats de la chaîne aux chiffres obtenus dans le cloud (contrôle de la bascule sur le PC).

    python bascule/chiffres.py                 après `tout_lancer.py` : chaque chiffre, attendu et obtenu ; code 1 s'il y a un vrai écart
    python bascule/chiffres.py --ecrire        (cloud) garde les résultats présents comme chiffres attendus et met à jour le tableau de BASCULE_PC.md

Un petit écart est normal (ordre des calculs, version des bibliothèques). « À REGARDER » : chercher d'abord un patch oublié ou une étape sautée.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATTENDUS, GUIDE = ROOT / "data" / "reference" / "chiffres_attendus.json", ROOT / "bascule" / "BASCULE_PC.md"
DEBUT, FIN = "<!-- chiffres : écrits par bascule/chiffres.py --ecrire -->", "<!-- fin des chiffres -->"


def lire(f):
    return json.loads((ROOT / f).read_text(encoding="utf-8"))


def mesurer():
    """{nom : (valeur, écart admis)} ; l'écart est en unités, ou en part de la valeur s'il est inférieur à 1 pour un nombre entier."""
    out = {}
    with open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        l = sorted(float(r["largeur_m"]) for r in csv.DictReader(f))
    out["07 largeur moyenne de la route (m)"] = (round(sum(l) / len(l), 2), 0.03); out["07 largeur dépassée par 95 % de la route (m)"] = (round(l[len(l) // 20], 2), 0.05); out["07 largeur dépassée par 5 % de la route (m)"] = (round(l[-len(l) // 20], 2), 0.08)
    c = next((ROOT / "export" / "stage_ir").glob("controle_*.json")); C = json.loads(c.read_text(encoding="utf-8"))
    out["09 longueur entre le départ et l'arrivée (m)"] = (round(C["longueur_competitive"]["length_m"], 1), 2.0); out["09 portes"] = (C["gauche_droite"]["portes"], 5); out["09 portes sans sol dessous"] = (C["sol_sous_portes"]["sans_sol"], 0)
    out["09 points de l'axe sans sol"] = (C["sol_le_long_de_l_axe_tous_les_m"]["sans_sol"], 0); v = C["notes_sens_vs_geometrie"]; out["09 virages annotés"] = (v["virages"], 3); out["09 virages annotés dans le mauvais sens"] = (v["virages"] - v["coherents"], 0); out["09 erreurs"] = (len(C.get("erreurs", [])), 0)
    with open(ROOT / "data" / "processed" / "arbres.csv", encoding="utf-8") as f:
        A = list(csv.DictReader(f))
    with gzip.open(ROOT / "data" / "processed" / "arbustes.csv.gz", "rt", encoding="utf-8") as f:
        n = sum(1 for _ in f) - 1
    vrai = [r for r in A if "relevé laser et photos" in (r.get("regle_essence") or "")]
    out["10b lignes d'arbres du couloir (feuillages compris)"] = (len(vrai), 0.02); out["10b troncs posés"] = (sum(1 for r in vrai if r.get("tronc")), 0.02); out["10b arbres et feuillages en tout"] = (len(A), 0.02); out["10b buissons"] = (n, 0.02)
    M = lire("paquet_unreal/manifeste.json"); E = M["elements"]; t = lambda k: sum(1 for e in E if e["type"] == k)                                  # noqa: E731
    for nom, k in (("maillages", "StaticMesh"), ("textures", "Texture2D"), ("matières", "MaterialInstance"), ("groupes d'instances", "InstanceGroup")):
        out[f"16 {nom}"] = (t(k), 0.02)
    out["16 plantes, pierres et objets posés"] = (sum(int(e.get("nombre") or 0) for e in E if e["type"] == "InstanceGroup"), 0.02); out["16 erreurs"] = (len((M.get("controle") or {}).get("erreurs", [])), 0)
    return out


def main():
    R = mesurer(); dit = lambda v: f"{v:,}".replace(",", " ").replace(".", ",")                                  # noqa: E731
    if "--ecrire" in sys.argv:
        ATTENDUS.write_text(json.dumps({k: {"attendu": v, "ecart_admis": e} for k, (v, e) in R.items()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        t = GUIDE.read_text(encoding="utf-8"); a, b = t.index(DEBUT) + len(DEBUT), t.index(FIN)
        GUIDE.write_text(t[:a] + "\n| Chiffre | Attendu |\n|---|---|\n" + "".join(f"| {k} | {dit(v)} |\n" for k, (v, _) in R.items()) + t[b:], encoding="utf-8"); print(f"{len(R)} chiffres gardés dans {ATTENDUS.relative_to(ROOT)} et {GUIDE.relative_to(ROOT)}"); return 0
    J = json.loads(ATTENDUS.read_text(encoding="utf-8")); faux = 0
    for k, (v, _) in R.items():
        if k not in J:
            print(f"  nouveau       {k} : {dit(v)}"); continue
        a, e = J[k]["attendu"], J[k]["ecart_admis"]; e = e * abs(a) if isinstance(a, int) and 0 < e < 1 else e; bon = abs(v - a) <= e; faux += not bon; print(f"  {'bon' if bon else 'À REGARDER':12s}  {k} : {dit(v)}" + ("" if v == a else f" (attendu {dit(a)})"))
    print("Tout correspond." if not faux else f"{faux} chiffre(s) à regarder."); return int(faux > 0)


if __name__ == "__main__":
    raise SystemExit(main())
