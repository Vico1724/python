"""Cycle 9 (28/11/2026) : hauteurs de roche nue relues sur Street View (vues de côté tous les 100 m), là où le relevé de la
vidéo de course donnait 5 à 20 m. La course comptait le talus entier ; Street View montre une bande de roche de 1 à 5 m sous
une garrigue dense. Écrit "hauteur_corrigee_m" et "note_cycle9" dans data/reference/parois_rocheuses.json (sauvegarde
journal/avant_cycle4/parois_rocheuses_avant_cycle9.json). Usage : python scripts/outils/corriger_parois_cycle9.py
"""
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
F = RACINE / "data" / "reference" / "parois_rocheuses.json"

# (PK de début arrondi, côté) -> (hauteur corrigée [min, max] en m, ce que montre Street View)
CORRECTIONS = {
    (510, "droite"): ([1.0, 2.5], "PK 600-700 droite : talus bas de 1 à 2 m, roche ocre en lits"),
    (5270, "droite"): ([1.0, 2.0], "PK 5 300 droite : talus de terre et de roche, 1 à 2 m, sous la garrigue"),
    (5800, "gauche"): ([1.5, 2.5], "PK 5 800 gauche : 1,5 m de roche claire sous des buissons denses"),
    (7100, "droite"): ([2.5, 4.0], "PK 7 100 droite : 3 à 4 m de lits ocre, végétation au-dessus"),
    (7190, "droite"): ([1.5, 3.0], "PK 7 200-7 300 droite : 2 à 3 m de lits beige-ocre"),
    (7750, "droite"): ([1.0, 2.0], "PK 7 800-7 900 droite : talus bas de lits blancs, 1,5 à 2 m"),
    (8526, "droite"): ([2.0, 4.0], "PK 8 600-8 700 droite : 2 à 4 m"),
    (8760, "droite"): ([2.5, 5.0], "PK 8 800-9 000 droite : 2 à 5 m, lits beige-brun"),
    (9252, "droite"): ([3.0, 5.0], "PK 9 300 droite : 4 à 5 m sous un filet de protection"),
    (9553, "droite"): ([1.5, 2.5], "PK 9 600 droite : environ 2 m de roche sous des buissons denses"),
    (9685, "droite"): ([1.5, 4.0], "PK 9 700-9 900 droite : 1,5 à 4 m"),
    (9970, "droite"): ([2.0, 5.0], "PK 10 000-10 100 droite : 4 à 5 m, puis talus végétalisé"),
    (10356, "droite"): ([2.0, 3.0], "PK 10 400 droite : 2 à 3 m"),
    (13899, "gauche"): ([1.5, 2.5], "PK 13 900 gauche : bande de 1 à 2 m sous la garrigue"),
    (15133, "gauche"): ([1.5, 3.0], "PK 15 100 gauche : talus végétalisé à blocs, 1,5 à 3 m"),
    (16732, "gauche"): ([1.5, 3.0], "PK 16 800 gauche : 1,5 à 2 m de roche sous un filet, garrigue au-dessus"),
}


def main():
    sauve = RACINE / "journal" / "avant_cycle4" / "parois_rocheuses_avant_cycle9.json"
    if not sauve.exists():
        shutil.copy(F, sauve)
    c = json.loads(F.read_text(encoding="utf-8"))
    faits = 0
    for e in c["parois"]:
        cle = (int(round(float(e["pk_debut_m"]))), e["cote"])
        if cle in CORRECTIONS:
            h, note = CORRECTIONS[cle]
            e["hauteur_corrigee_m"] = h
            e["note_cycle9"] = f"Street View 2025-10 (relu le 28/11/2026) : {note} ; relevé de la course : {e['hauteur_m']}"
            faits += 1
    manque = set(CORRECTIONS) - {(int(round(float(e["pk_debut_m"]))), e["cote"]) for e in c["parois"]}
    F.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{faits} parois corrigées ; introuvables : {sorted(manque)}")


if __name__ == "__main__":
    main()
