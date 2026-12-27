"""Reporte le travail du cloud dans le projet recréé sur le PC avec le skill du PC (étape 2 de BASCULE_PC.md).

    python <copie du cloud>/acr-notre-dame-d-orgnon/bascule/reporter.py <projet du PC>            # essai : dit ce qui serait fait
    python <copie du cloud>/acr-notre-dame-d-orgnon/bascule/reporter.py <projet du PC> --ecrire   # le fait

1. copie les données (speciale.json, data/reference, relevés, images du menu) et les scripts nouveaux ;
2. repose les patches de bascule/patches/ un par un. Un patch refusé n'arrête rien : il est listé à la fin, à refaire à la main d'après
   le commentaire en tête du patch.
Ne supprime aucun fichier du projet du PC. Refuse de s'écrire dans la copie du cloud, dans le Grand Caunet ou dans une autre spéciale.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
CLOUD, DEPART = ICI.parent, "e97a815"
# modifiés et repris tels quels (données) ; les scripts modifiés passent par les patches
DONNEES = ("speciale.json", "data/reference/", "data/processed/", "docs/", "figures/", "pc/etape2_unreal/releves/", "pc/etape2_unreal/ui/", "pc/etape2_unreal/factices.json", "pc/scripts/", ".gitignore", "bascule/", "README.md", "REPRISE.md", "DECISIONS.md", "RAPPORT.md")


def git(*a):
    return subprocess.run(["git", "-c", "core.quotepath=off", *a], cwd=CLOUD, capture_output=True, check=True).stdout.decode("utf-8")


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]; ecrire = "--ecrire" in sys.argv
    if len(arg) != 1:
        sys.exit(__doc__)
    cible = Path(arg[0]).resolve(); S = json.loads((cible / "speciale.json").read_text(encoding="utf-8")) if (cible / "speciale.json").exists() else {}
    if S.get("id") != "notre_dame_d_orgnon" or cible == CLOUD:
        sys.exit(f"REFUS : {cible} n'est pas le projet Notre-Dame d'Orgnon recréé sur le PC")
    suivis = [f for f in git("ls-files", "--", ".").split("\n") if f]; neufs = {f for f in git("diff", "--name-only", "--relative", "--diff-filter=A", DEPART, "HEAD", "--", ".").split("\n") if f}
    absents = {f for f in suivis if f.startswith(("scripts/", "pc/")) and not (cible / f).exists()}
    copie = [f for f in suivis if (f in neufs or f in absents or f.startswith(DONNEES)) and (CLOUD / f).is_file()]; change = [f for f in copie if not (cible / f).exists() or (cible / f).read_bytes() != (CLOUD / f).read_bytes()]
    print(f"{len(copie)} fichiers de données et de scripts nouveaux, dont {len(change)} à copier")
    if absents - neufs:
        print(f"  scripts que le skill du PC ne crée pas (copiés, à vérifier) : {sorted(absents - neufs)[:8]}")
    if ecrire:
        for f in change:
            (cible / f).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(CLOUD / f, cible / f)
    refus = []; hors_depot = {**os.environ, "GIT_CEILING_DIRECTORIES": str(cible.parent)}          # patch simple, sans chercher de dépôt autour du projet
    for p in sorted((ICI / "patches").glob("*.patch")):
        f = p.read_text(encoding="utf-8").split("\n", 1)[0].removeprefix("Fichier : "); a, b = cible / f, CLOUD / f
        if a.exists() and a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n"):
            print(f"  {p.name:28s} déjà fait"); continue
        r = subprocess.run(["git", "apply", "--ignore-whitespace", *([] if ecrire else ["--check"]), str(p)], cwd=cible, env=hors_depot, capture_output=True, text=True, encoding="utf-8")
        ok = r.returncode == 0; print(f"  {p.name:28s} {'posé' if ok and ecrire else 'se pose' if ok else 'REFUSÉ : ' + r.stderr.strip()[:150]}"); refus += [] if ok else [p.name]
    print("à refaire à la main : " + ", ".join(refus) if refus else "tous les patches passent"); sys.exit(1 if refus else 0)


if __name__ == "__main__":
    main()
