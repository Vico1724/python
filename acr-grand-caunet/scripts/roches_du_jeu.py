"""Parois rocheuses sculptées du jeu posées le long de nos parois (appelé par 16_paquet_unreal.py, parois_rocheuses).

Pourquoi (12/12/2026). Nos faces fabriquées (bancs débités en marches) : « qualité médiocre », strates « en escalier »,
« excroissances », parois « modélisées à moitié ». Le recoupement vidéos / Street View (releve_parois_videos.json) le
confirme : les vraies faces sont planes, à joints, sans marche saillante, et sortent du sol à l'aplomb, à 0,3-0,8 m de
l'enrobé. Le jeu a ses propres parois de bord de route, sculptées par le studio pour Bollène : on les pose telles
quelles (maillage désigné par son chemin, acteur avec rotation complète et échelle), à notre teinte.

Méthode, par paroi relevée (PK, côté, hauteur le long du PK, distance du pied, inclinaison) :
  - on avance le long de la paroi ; à chaque pas on essaie toutes les pièces retenues (releves/roches_du_jeu.json), à une
    ou deux échelles, et on garde celle qui colle le mieux ;
  - une pièce est rigide : on règle son cap, sa pente en long, son dévers (pour redresser la face à l'inclinaison
    relevée), sa position et son enfoncement, en boucle, jusqu'à ce que la LIGNE OÙ LA ROCHE SORT DU SOL suive la
    distance relevée au bord de l'enrobé et que sa crête suive la hauteur relevée ;
  - jamais de roche visible à moins de `marge_m` du bord de l'enrobé ; le bas de la pièce reste sous terre ;
  - les pièces se recouvrent d'un mètre : pas de trou entre deux pièces.
Repère de calcul « U » : celui du paquet (X est, Y sud, Z haut), en mètres ; c'est aussi celui des maillages du jeu.
"""
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
RELEVE = ROOT / "pc" / "etape2_unreal" / "releves" / "roches_du_jeu.json"

REGLAGES = {
    "marge_m": 0.20,                 # aucune roche visible plus près du bord de l'enrobé
    "recouvrement_m": 2.5,
    "longueur_m": (4.5, 34.0),
    "fleche_m": 0.25,                # 12/12/2026 : écart maximal d'une pièce rigide au tracé courbe du bord       # longueur posée d'une pièce (route sinueuse : une pièce rigide trop longue s'en écarte)
    "sommets_essai": 2600,           # sommets tirés au sort pour régler et noter une pose
    "tours": 7,
    # échelle préférée et inclinaison par type relevé : A front massif, B bande basse de bancs cassés, C plaquettes, E blocs
    "types": {"A": {"echelle": 0.50, "bornes": (0.34, 0.80)}, "B": {"echelle": 0.32, "bornes": (0.22, 0.50)},
              "C": {"echelle": 0.28, "bornes": (0.20, 0.45)}, "E": {"echelle": 0.26, "bornes": (0.20, 0.40)}},
    "inclinaison_max_deg": 84.0, "devers_deg": (-8.0, 34.0),
    "classes": (0.25, 0.35, 0.5, 0.7, 1.0),     # classes d'échelle : le carrelage de la texture est compensé par classe
    "poids": {"pied": 1.8, "hauteur": 1.3, "flottant": 6.0, "trou": 2.5, "redite": 0.30, "echelle": 0.45, "inclinaison": 0.012},
}


def rotateur(R):
    """(lacet, tangage, roulis) Unreal en degrés d'une rotation R (colonnes = images des axes X, Y, Z du maillage)."""
    tangage = math.asin(max(-1.0, min(1.0, R[2, 0])))
    lacet = math.atan2(R[1, 0], R[0, 0])
    roulis = math.atan2(-R[2, 1], R[2, 2])
    return math.degrees(lacet), math.degrees(tangage), math.degrees(roulis)


def matrice(lacet, tangage, roulis):
    """Matrice d'un Rotator Unreal (FRotationMatrix), colonnes = images des axes : contrôle de `rotateur`."""
    cy, sy, cp, sp, cr, sr = (f(math.radians(a)) for a in (lacet, tangage, roulis) for f in (math.cos, math.sin))
    return np.array([[cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy)],
                     [cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy],
                     [sp, -sr * cp, cr * cp]])


class Piece:
    def __init__(self, nom, m, dossier, rng):
        self.nom, self.m = nom, m
        d = np.load(Path(dossier) / f"{nom}.npz")
        V = d["V"].astype(np.float64)
        self.F = d["F"]
        self.n_tri = int(len(self.F))
        f = np.array(m["face"], float)
        f /= np.linalg.norm(f)                                # arrondie dans le relevé
        a = np.array([-f[1], f[0]])
        self.e_t, self.e_q = np.array([a[0], a[1], 0.0]), np.array([f[0], f[1], 0.0])
        self.c3 = np.array([m["centre_m"][0], m["centre_m"][1], m["z_pied_median_m"]])
        rel = V - self.c3
        t, q, z = rel @ self.e_t, rel @ self.e_q, rel[:, 2]
        self.t0, self.L = float(t.min()), float(t.max() - t.min())
        self.tqz_tout = np.column_stack([t, q, z])
        # bas de la nappe : les 8 % les plus bas de chaque tranche de 1 m (ils doivent rester sous terre)
        b = np.minimum(((t - self.t0) / self.L * max(3, int(self.L))).astype(int), max(3, int(self.L)) - 1)
        bas = np.zeros(len(V), bool)
        for i in np.unique(b):
            s = b == i
            bas[s] = z[s] <= np.quantile(z[s], 0.08)
        k = rng.permutation(len(V))[:REGLAGES["sommets_essai"]]
        self.tqz, self.bas = self.tqz_tout[k], bas[k]
        self.h, self.incl = float(m["hauteur_mediane_m"]), float(m["inclinaison_deg"])


def bibliotheque(seed=0):
    d = json.loads(RELEVE.read_text(encoding="utf-8"))
    dossier = Path(d["gabarits"])
    if not dossier.exists():
        raise SystemExit(f"{dossier} absent : lancer pc/etape2_unreal/outils/relever_roches.py (formes des parois du jeu)")
    rng = np.random.default_rng(seed)
    return [Piece(nom, m, dossier, rng) for nom, m in sorted(d["pieces"].items()) if m["retenue"]]


class Paroi:
    """Une paroi relevée : stations le long du bord de l'enrobé, vers l'extérieur, terrain en travers, cibles."""

    def __init__(self, S, B, dehors, H, T, OO, o_cible, type_releve, inclinaison):
        self.S = np.asarray(S, float)
        self.BU = np.asarray(B, float)[:, [0, 2, 1]]                       # glTF du projet (x, haut, z) -> U (x, y, haut)
        n = np.asarray(dehors, float)[:, [0, 2]]
        self.n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        self.H, self.T, self.OO = np.asarray(H, float), np.asarray(T, float), np.asarray(OO, float)
        self.do = float(self.OO[1] - self.OO[0])
        self.o_cible = float(o_cible)
        self.type = type_releve if type_releve in REGLAGES["types"] else "B"
        self.incl = min(float(np.mean(inclinaison)), REGLAGES["inclinaison_max_deg"]) if inclinaison else 75.0
        self.arbre = cKDTree(self.BU[:, :2])
        self.pas = float(np.median(np.diff(self.S)))
        self.par_m = max(1, int(round(1.0 / self.pas)))                    # stations par tranche de 1 m
        self.nb = (len(self.S) + self.par_m - 1) // self.par_m
        self.Hb = np.array([self.H[i * self.par_m:(i + 1) * self.par_m].mean() for i in range(self.nb)])
        tg = np.gradient(self.BU[:, :2], axis=0)
        self.tg = tg / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
        # courbure du bord (1/m), lissée sur 3 m : une pièce rigide ne doit pas s'écarter de plus de `fleche_m` du tracé
        th = np.unwrap(np.arctan2(self.tg[:, 1], self.tg[:, 0]))
        k_ = np.abs(np.gradient(th) / max(self.pas, 1e-6))
        w_ = max(1, int(round(3.0 / max(self.pas, 1e-6))))
        self.kappa = np.convolve(np.pad(k_, w_, mode="edge"), np.ones(w_) / w_, mode="same")[w_:-w_]

    def sol(self, i, o):
        """Altitude du terrain visible à la station i, au décalage o du bord de l'enrobé (chaussée : niveau du bord)."""
        x = np.clip((o - self.OO[0]) / self.do, 0.0, self.T.shape[1] - 1.001)
        j = np.floor(x).astype(int)
        r = x - j
        rel = self.T[i, j] * (1 - r) + self.T[i, j + 1] * r
        rel = np.where(o < self.OO[0], rel * np.clip(o / max(self.OO[0], 1e-6), 0.0, 1.0), rel)
        return self.BU[i, 2] + rel

    def lire(self, W):
        """Pour des points U : station, décalage au bord, hauteur au-dessus du bord, visible (au-dessus du terrain)."""
        _, i = self.arbre.query(W[:, :2])
        o = np.einsum("ij,ij->i", W[:, :2] - self.BU[i, :2], self.n[i])
        return i, o, W[:, 2] - self.BU[i, 2], W[:, 2] > self.sol(i, o) + 0.03


def _base(fw, tau, rho):
    aw = np.array([-fw[1], fw[0]])
    A = np.array([aw[0], aw[1], 0.0])
    F = np.array([fw[0], fw[1], 0.0])
    Z = np.array([0.0, 0.0, 1.0])
    A1 = math.cos(tau) * A + math.sin(tau) * Z                              # pente en long
    Z1 = -math.sin(tau) * A + math.cos(tau) * Z
    Z2 = math.cos(rho) * Z1 + math.sin(rho) * F                             # dévers : le haut de la face avance vers la route
    F2 = math.cos(rho) * F - math.sin(rho) * Z1
    return A1, F2, Z2


def regler(par, pc, s, i0, sens, rng):
    """Règle une pièce à l'échelle s à partir de la station i0. Renvoie (note, pose) ou None."""
    R = REGLAGES
    lg = pc.L * s
    i1 = min(len(par.S) - 1, i0 + int(round(lg / par.pas)))
    im = (i0 + i1) // 2
    n_m = par.n[im]
    # la face regarde la route ; l'axe de la pièce suit la route dans un sens ou dans l'autre (sens)
    corde = par.BU[i1, :2] - par.BU[i0, :2]
    corde = corde / max(np.linalg.norm(corde), 1e-9) * sens
    fw = np.array([corde[1], -corde[0]])                                    # aw = (-fw_y, fw_x) = corde
    if fw @ n_m > 0:                                                        # la face tournerait le dos à la route
        return None
    rho = math.radians(float(np.clip(par.incl - pc.incl, *R["devers_deg"])))
    tau = 0.0
    # départ : milieu de la pièce au milieu du tronçon, pied à la distance voulue, crête à la hauteur voulue
    t_mil = pc.t0 + pc.L / 2
    P0 = np.array([*(par.BU[im, :2] + n_m * (par.o_cible + 0.6)), par.BU[im, 2] - 0.5])
    b0, b1 = i0 // par.par_m, i1 // par.par_m
    nbins = b1 - b0 + 1
    bilan = None
    for tour in range(R["tours"] + 1):
        A1, F2, Z2 = _base(fw, tau, rho)
        aw = np.array([-fw[1], fw[0]])
        W = P0 + s * ((pc.tqz[:, 0:1] - t_mil) * A1 + pc.tqz[:, 1:2] * F2 + pc.tqz[:, 2:3] * Z2)
        i, o, h, vis = par.lire(W)
        b = i // par.par_m - b0
        dans = (b >= 0) & (b < nbins)
        pied = np.full(nbins, np.nan)
        haut = np.zeros(nbins)
        v = vis & dans
        if v.sum() >= 12:
            np.minimum.at(pied_ := np.full(nbins, np.inf), b[v], o[v])
            pied = np.where(np.isfinite(pied_), pied_, np.nan)
            np.maximum.at(haut, b[v], h[v])
        Hb = par.Hb[b0:b1 + 1]
        u = np.array([(par.BU[min((b0 + k) * par.par_m + par.par_m // 2, len(par.S) - 1), :2] - P0[:2]) @ aw for k in range(nbins)])
        e_h = Hb - haut
        okp = np.isfinite(pied)
        e_o = np.where(okp, par.o_cible - pied, 0.0)
        hors = vis & ~dans                                                   # roche visible au-delà du tronçon visé
        bilan = (float(np.sqrt(np.mean(e_o[okp] ** 2))) if okp.any() else 9.0, float(np.sqrt(np.mean(e_h ** 2))),
                 float((vis & pc.bas).sum() / max(pc.bas.sum(), 1)), float(1.0 - (haut > np.minimum(0.5 * Hb, 0.25 + 0.3 * Hb)).mean()),
                 float(np.quantile(o[vis], 0.03)) if vis.any() else 9.0, float(hors.mean()),
                 float(np.sqrt(np.mean(np.maximum(haut - Hb - 0.3, 0.0) ** 2))))       # roche qui dépasse la hauteur voulue
        if tour == R["tours"]:
            break
        g = 0.8 if tour < R["tours"] - 2 else 0.5
        if okp.sum() >= 3:
            beta, alpha = np.polyfit(u[okp], e_o[okp], 1)
        else:
            beta, alpha = 0.0, (float(e_o[okp].mean()) if okp.any() else 0.3)
        P0[:2] += n_m * g * alpha
        aw2 = aw + g * float(np.clip(beta, -0.15, 0.15)) * n_m
        aw2 /= np.linalg.norm(aw2)
        fw = np.array([aw2[1], -aw2[0]])
        e_h = np.where(e_h < 0, 2.0 * e_h, e_h)                               # dépasser est pire que manquer (lames en bout)
        bh, ah = np.polyfit(u, e_h, 1) if nbins >= 3 else (0.0, float(e_h.mean()))
        P0[2] += g * ah
        tau += g * math.atan(float(np.clip(bh, -0.12, 0.12)))
    rms_o, rms_h, flott, trou, o_min, deborde, depasse = bilan
    recule = 0.0
    if o_min < R["marge_m"]:                                                 # trop près de l'enrobé : on recule d'autant
        recule = R["marge_m"] - o_min + 0.03
        P0[:2] += n_m * recule
        rms_o += recule
    A1, F2, Z2 = _base(fw, tau, rho)
    Rm = np.outer(A1, pc.e_t) + np.outer(F2, pc.e_q) + np.outer(Z2, np.array([0.0, 0.0, 1.0]))
    return {"rms_pied": rms_o, "rms_hauteur": rms_h, "flottant": flott, "trou": trou, "deborde": deborde, "depasse": depasse, "recule": recule,
            "P0": P0, "R": Rm, "s": s, "t_mil": t_mil, "i0": i0, "i1": i1, "incl": pc.incl + math.degrees(rho)}


def note(par, pc, r, usage, s_pref):
    w = REGLAGES["poids"]
    return (w["pied"] * r["rms_pied"] + w["hauteur"] * r["rms_hauteur"] + w["flottant"] * r["flottant"] + w["trou"] * r["trou"]
            + 4.0 * r["deborde"] + 3.0 * r["depasse"] + w["redite"] * usage.get(pc.nom, 0) + w["echelle"] * abs(math.log(r["s"] / s_pref))
            + w["inclinaison"] * abs(par.incl - r["incl"]))


def poser(par, pieces, rng, usage):
    """Habille la paroi : liste de poses (pièce, échelle, rotation, position U du centre de référence, lecture finale)."""
    R = REGLAGES
    cfg = R["types"][par.type]
    poses = []
    i = 0
    n = len(par.S)
    while (n - 1 - i) * par.pas > R["longueur_m"][0] * 0.6:
        reste = (n - 1 - i) * par.pas
        meilleur = None
        for strict in (True, False):           # sans pièce assez courte pour la courbe : la meilleure malgré tout
            if meilleur is not None:
                break
            for pc in pieces:
                jH = slice(i, min(n, i + int(min(pc.L * cfg["echelle"], 30.0) / par.pas) + 1))
                Hq = float(np.quantile(par.H[jH], 0.9))
                s1 = max(cfg["echelle"], 1.2 * Hq / pc.h)
                for s in {round(float(np.clip(s1, *cfg["bornes"])), 3), round(float(np.clip(1.45 * s1, *cfg["bornes"])), 3)}:
                    lg = pc.L * s
                    kmax = float(par.kappa[i:min(n, i + int(lg / par.pas) + 1)].max())
                    l_courbe = math.sqrt(8.0 * R["fleche_m"] / kmax) if (kmax > 1e-6 and strict) else 1e9
                    if not (R["longueur_m"][0] <= lg <= min(R["longueur_m"][1], reste + 0.5, max(l_courbe, R["longueur_m"][0]))) \
                            or s * pc.h < 1.1 * Hq:
                        continue
                    for sens in (1.0, -1.0):
                        r = regler(par, pc, s, i, sens, rng)
                        if r is None:
                            continue
                        c = note(par, pc, r, usage, cfg["echelle"]) + (0.0 if strict else 0.5 * max(0.0, lg - 4.5))
                        if meilleur is None or c < meilleur[0]:
                            meilleur = (c, pc, r)
        if meilleur is None:
            break
        c, pc, r = meilleur
        r["note"] = c
        r["piece"] = pc
        poses.append(r)
        usage[pc.nom] = usage.get(pc.nom, 0) + 1
        i = max(i + int(2.0 / par.pas), r["i1"] - int(round(R["recouvrement_m"] / par.pas)))
    return poses


def lecture(par, pose, degager=True):
    """Lecture complète. degager : la pièce est reculée tant qu'un de ses sommets au-dessus du niveau du bord (visible
    une fois le terrain dégagé devant elle) approche l'enrobé à moins de marge_m."""
    for _ in range(4 if degager else 0):
        lec = _lecture(par, pose)
        if lec["o_degage"] is None or lec["o_degage"] >= REGLAGES["marge_m"] or pose["recule"] > 0.8:
            break
        d = REGLAGES["marge_m"] - lec["o_degage"] + 0.02
        pose["P0"] = pose["P0"].copy()
        pose["P0"][:2] += par.n[(pose["i0"] + pose["i1"]) // 2] * d
        pose["recule"] += d
    return _lecture(par, pose)


def _lecture(par, pose):
    """Lecture complète d'une pose (tous les sommets) : par tranche de 1 m, pied et crête visibles, pour l'emprise, la
    végétation de crête et le bilan. Renvoie aussi la position et la rotation de l'acteur (origine du maillage)."""
    pc, s, Rm, P0 = pose["piece"], pose["s"], pose["R"], pose["P0"]
    A1, F2, Z2 = Rm @ pc.e_t, Rm @ pc.e_q, Rm @ np.array([0.0, 0.0, 1.0])
    tqz = pc.tqz_tout
    W = P0 + s * ((tqz[:, 0:1] - pose["t_mil"]) * A1 + tqz[:, 1:2] * F2 + tqz[:, 2:3] * Z2)
    i, o, h, vis = par.lire(W)
    b = i // par.par_m
    tr = {}
    for k in np.unique(b[vis]):
        m = vis & (b == k)
        j = np.flatnonzero(m)
        jc = j[np.argmax(h[j])]
        tr[int(k)] = {"pied_o": float(o[j].min()), "crete_o": float(o[jc]), "crete_h": float(h[jc]), "crete_U": W[jc].copy(),
                      "o_max": float(o[j].max()), "pied_h": float(h[j].min())}
    # acteur : monde = Pos + s R v, avec v sommet du maillage ; ici monde = P0 + s R (v - c3) - s t_mil A1
    pos = P0 - s * (Rm @ pc.c3) - s * pose["t_mil"] * A1
    lacet, tangage, roulis = rotateur(Rm)
    assert np.abs(matrice(lacet, tangage, roulis) - Rm).max() < 1e-6, "rotation mal convertie"
    return {"tranches": tr, "pos_U": pos, "lacet": lacet, "tangage": tangage, "roulis": roulis,
            "visible": float(vis.mean()), "o_min": float(o[vis].min()) if vis.any() else None,
            "o_degage": float(o[h > 0.05].min()) if (h > 0.05).any() else None,
            "masque": float(((h > 0.15) & ~vis).sum() / max((h > 0.15).sum(), 1)),      # part au-dessus de la route cachée par le terrain
            "h_max": float(h[vis].max()) if vis.any() else 0.0, "W": W, "vis": vis}


def classe(s):
    c = np.array(REGLAGES["classes"])
    return float(c[np.argmin(np.abs(np.log(c / s)))])
