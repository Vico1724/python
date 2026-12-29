"""Ce que les photos 360° montrent au bord de la route, prêt à servir aux scripts de la chaîne (27/12/2026).

Relit data/reference/releve_bords/bords_*.json (508 photos, une tous les 10 à 15 m, des deux côtés) et le remet au PK final.
    L = Bords();  L.lire(pk, cote)  -> dict de tableaux pour des points quelconques (échantillon le plus proche)
Utilisé par 15b (matières du sol) et 16 (litière sur l'enrobé). N'utilise ni les photos ni le nuage laser.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "data" / "reference"
COUCHES = ("aiguilles_de_pin", "herbe_haute", "herbe_seche", "terre", "cailloux")          # le reste : fond de gravier clair
# Premier mètre, lu sur photo -> parts des couches du sol du jeu. Photos de septembre, course du 13 novembre : l'herbe jaunie de
# septembre a reverdi aux deux tiers (vidéo de l'ES 2 : « herbe bien verte »).
PREMIER = {"gravier_clair": (0.12, 0.10, 0.06, 0.10, 0.0), "herbe_seche": (0.14, 0.50, 0.24, 0.06, 0.0), "herbe_verte": (0.05, 0.88, 0.02, 0.0, 0.0), "feuilles_mortes": (0.84, 0.05, 0.03, 0.06, 0.0),
           "aiguilles": (0.95, 0.02, 0.0, 0.02, 0.0), "terre_rouge": (0.14, 0.05, 0.04, 0.74, 0.0), "terre_brune": (0.24, 0.08, 0.05, 0.60, 0.0), "roche": (0.10, 0.05, 0.05, 0.10, 0.70),
           "beton": (0.05, 0.0, 0.0, 0.0, 0.0), "enrobe": (0.05, 0.0, 0.0, 0.0, 0.0)}


class Bords:
    def __init__(self):
        P, vus = [], set()
        for f in sorted((REF / "releve_bords").glob("bords_*.json")):
            P += json.loads(f.read_text(encoding="utf-8"))
        P = [e for e in sorted(P, key=lambda e: e["pk"]) if not (e["photo"] in vus or vus.add(e["photo"]))]; pk = pk_releve.convertir([e["pk"] for e in P]); o = np.argsort(pk); self.pk = np.array([float(pk[k]) for k in o]); self.t = {}
        for c in "gd":
            L = [P[k][c] for k in o]; n = lambda x, d=0.0: float(x if x not in (None, "") else d)  # noqa: E731
            self.t[c] = {"premier": np.array([PREMIER.get(e.get("sol"), PREMIER["herbe_seche"]) for e in L]), "second": np.array([PREMIER.get(e.get("sol2") or e.get("sol"), PREMIER["herbe_seche"]) for e in L]),
                         "sol": np.array([e.get("sol") or "" for e in L]), "sol2": np.array([e.get("sol2") or "" for e in L]), "larg": np.array([min(n(e.get("larg")), 8.0) for e in L]), "apres": np.array([e.get("apres") or "" for e in L]),
                         "roche": np.array([n(e.get("roche")) / 100 for e in L]), "hroche": np.array([n(e.get("hroche")) for e in L]), "couvert": np.array([n((e.get("arbres") or {}).get("couvert")) / 100 for e in L]),
                         "buis": np.array([n((e.get("buis") or {}).get("dens")) / 100 for e in L]), "pins": np.array([sum(float(v or 0) for q, v in ((e.get("arbres") or {}).get("esp") or {}).items() if "pin" in q) / 100 for e in L]), "au_dela": np.array([self.au_dela(e) for e in L])}

    @staticmethod
    def au_dela(e):
        """Parts des couches au-delà de l'accotement, d'après ce qui suit (talus, descente, plat) et le couvert."""
        n = lambda x: float(x or 0) / 100  # noqa: E731
        a = e.get("apres") or ""; r = n(e.get("roche")); arbres = n((e.get("arbres") or {}).get("couvert")); buis = n((e.get("buis") or {}).get("dens")); ombre = min(1.0, max(arbres, 0.8 * buis)); s = e.get("sol")
        if a in ("aire", "chemin"):
            p = np.array([0.10, 0.12, 0.08, 0.16, 0.0])
        else:
            lit = 0.28 + 0.58 * ombre; h = (1 - lit) * 0.72; p = np.array([lit, 0.66 * h, 0.34 * h, 0.10, 0.0])
            if a == "talus_terre":
                p = 0.62 * p + np.array([0.0, 0.0, 0.0, 0.36, 0.0])
            # la roche elle-même est un maillage à part (paquet_roche.py), à la part lue sur les photos ; entre les parois, le sol n'est que
            # semé de pierraille : le peindre en roche donnait de grandes plaques claires que les photos ne montrent pas
            r = max(r, 0.75 if a == "paroi" else 0.35 if a == "talus_roche" else 0.0); p = p * (1 - 0.22 * r); p[4] += 0.10 * r; p[3] += 0.12 * r
        if s in ("terre_rouge", "terre_brune"):
            p = 0.75 * p + np.array([0.0, 0.0, 0.0, 0.22, 0.0])
        return p

    def rang(self, pk):
        i = np.clip(np.searchsorted(self.pk, pk), 1, len(self.pk) - 1); return np.where(np.abs(self.pk[i - 1] - pk) <= np.abs(self.pk[i] - pk), i - 1, i)

    def lire(self, pk, t, cle):
        """Valeur `cle` au point (pk final, écart t ; t < 0 : gauche)."""
        i = self.rang(pk); g, d = self.t["g"][cle][i], self.t["d"][cle][i]; m = np.asarray(t) < 0
        return np.where(m if g.ndim == 1 else m[:, None], g, d)


def herbe_lue(pk, gauche):
    """Herbe vue à l'œil sur le bas-côté : 1 si c'est le sol dominant, 0,55 si c'est le second, 0 si l'œil n'en voit pas ; entre deux photos, on interpole."""
    B = Bords(); out = np.zeros(len(pk)); g = np.asarray(gauche, bool); H = lambda s: np.char.startswith(s.astype(str), "herbe")  # noqa: E731
    for c, m in (("g", g), ("d", ~g)):
        out[m] = np.interp(np.asarray(pk)[m], B.pk, np.where(H(B.t[c]["sol"]), 1.0, np.where(H(B.t[c]["sol2"]), 0.55, 0.0)))
    return out


def marche(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)


def peindre(p, X, Y, lig, col, dist, bruits, vif=1.0):
    """Remplace, près de la route, les parts des couches `p` (dict de tableaux 2-D, modifiés sur place) aux pixels (lig, col), de centre (X, Y) et à
    `dist` m du bord (0 sous l'enrobé). bruits : trois champs 0..1 (1,5 m, 4 m et 12 m) aux mêmes pixels. Renvoie le poids du relevé en chaque pixel."""
    B = Bords(); pk, t = pk_releve.reperer(np.column_stack([X, Y])); n1, n2, n3 = bruits; pj = pk + 7.0 * (n3 - 0.5) + 3.0 * (n2 - 0.5)            # limites irrégulières entre deux photos
    larg = B.lire(pj, t, "larg") * (0.75 + 0.5 * n2); a, b, c = B.lire(pj, t, "premier"), B.lire(pj, t, "second"), B.lire(pj, t, "au_dela"); bord = np.where(dist > 0, dist, 0.0)
    m2 = marche(0.65 * n1 + 0.35 * n2, 0.52, 0.66)[:, None]; acc = a * (1 - m2) + b * m2; loin = marche(bord, np.maximum(larg - 0.4, 0.2), larg + 0.6)[:, None]
    # au-delà de l'accotement : taches de roche, de litière et d'herbe au lieu d'un mélange uni
    tache = np.column_stack([0.55 + 0.9 * n2, 0.45 + 1.1 * (1 - n2), 0.6 + 0.8 * n1, 0.5 + 1.0 * (1 - n1), 0.45 + 1.1 * marche(0.5 * n1 + 0.5 * n2, 0.25, 0.75)]); q = acc * (1 - loin) + c * tache * loin
    tot = np.maximum(q.sum(1), 1.0); q = q / tot[:, None]; w = 1.0 - marche(bord, larg + 5.0, larg + 11.0); dedans = (pk > B.pk[0] - 8) & (pk < B.pk[-1] + 8); w = w * dedans * vif
    for k, nom in enumerate(COUCHES):
        p[nom][lig, col] = (p[nom][lig, col] * (1 - w) + q[:, k] * w).astype(np.float32)
    return w
