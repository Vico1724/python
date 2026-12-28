"""Parois et talus de roche du décor : nos maillages, nos textures (27/12/2026).

Appelé par 16_paquet_unreal.py (poser), par 08_modele_3d.py (sommets_du_terrain) et par 15b (carte_de_roche). Tout vient de
data/reference/roche_lidar.npz et de textures_projet/roche_* (scripts/roche_lidar.py et textures_roche.py, dans le cloud).

Rien du jeu ici, à la demande du directeur : ni ses roches sculptées, ni leurs matières. Chaque paroi porte sa propre image :
la roche lue sur les photos 360° (roche_photos.py), à 6 mm par pixel dans les 3,5 premiers mètres depuis la route et à 12,5 mm au-delà, avec le grain fin de
scans libres. Le terrain passe juste derrière la roche visible (5 à 30 cm) et garde le niveau du sol à son pied : le sol physique suit le même relief brut.
"""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roche_lidar as rl  # noqa: E402

TEX = rl.REF / "textures_projet"
RES, PAGE, MARGE = 0.0125, 4096, 6                 # m par pixel, côté d'une planche de texture, marge autour d'une paroi (pixels)
LONGUEUR = 150                                     # colonnes de 25 cm au plus par morceau de paroi
PRES, FIN, LONGUEUR_PRES = 14, 2, 50               # rangs de 25 cm comptés depuis la route où la texture est deux fois plus fine (6 mm par pixel) : la roche que l'on frôle ; longueur de ces morceaux
ENFOUI, AVANT = 0.16, 0.015                        # m : bord de la paroi rentré dans le sol ; paroi devant
GENRES = {"massif": 20.0, "casse": 8.14, "marne": 3.0, "litiere": 2.0}
TRANCHE, PAS_U, JEU_U, JUPE, DOS = 0.05, 0.15, 0.03, 0.45, 0.5     # m : tranche de lecture en travers, pas du terrain sous la roche, recul en plus ; jupe au pied de la paroi ; épaisseur du dos


def lisse(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def normales(P, M):
    """Normales (vers le haut) du ruban, tirées des seules mailles de roche."""
    def pente(axe):
        a, b = np.roll(P, -1, axe), np.roll(P, 1, axe); ma, mb = np.roll(M, -1, axe), np.roll(M, 1, axe); i = [slice(None)] * 2; i[axe] = -1; ma[tuple(i)] = False; i[axe] = 0; mb[tuple(i)] = False
        return np.where((ma & mb)[..., None], (a - b) / 2, np.where(ma[..., None], a - P, np.where(mb[..., None], P - b, 0.0)))
    n = np.cross(pente(0), pente(1)); n /= np.maximum(np.linalg.norm(n, axis=2), 1e-9)[..., None]; return n * np.where(n[..., 2:] < 0, -1.0, 1.0)


def mailles(P, M):
    """Carreaux de roche : quatre sommets connus, pas repliés (virages serrés)."""
    q = M[:-1, :-1] & M[1:, :-1] & M[:-1, 1:] & M[1:, 1:]; a, b, c = P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1], P[1:, 1:] - P[:-1, 1:]; l1, l2 = (np.linalg.norm(v, axis=2) for v in (a, c)); n = np.linalg.norm(np.cross(a, b), axis=2)
    return q & (l1 > 0.06) & (l2 > 0.06) & (l1 < 0.9) & (l2 < 0.9) & (n > 0.008) & ((a * c).sum(2) > 0)


def cache(c, R, B, demi=None):
    """Roche visible la plus basse autour de chaque point du sol, vue en plan : (colonnes de 25 cm, tranches de 5 cm depuis le bord de l'enrobé),
    dans une fenêtre de deux colonnes et d'un pas de terrain de chaque côté ; inf s'il n'y a pas de roche. Un terrain qui reste sous cette
    surface, avec un sommet par pas, ne peut pas dépasser devant la paroi ; et il garde le niveau du sol au pied, sans fossé."""
    from scipy.ndimage import minimum_filter
    P, M, _ = R[c]; E, N = B[c]; q = mailles(P, M); a, b = np.nonzero(q); A, G, C, D = P[a, b], P[a + 1, b], P[a, b + 1], P[a + 1, b + 1]; Z = np.full((len(E), round((rl.PORTEE + 3) / TRANCHE)), np.inf)
    for u in (0.0, 0.5):
        e, n = (1 - u) * E[a, :2] + u * E[a + 1, :2], (1 - u) * N[a] + u * N[a + 1]
        for v in (0.0, 0.5):
            X = (1 - u) * (1 - v) * A + u * (1 - v) * G + (1 - u) * v * C + u * v * D; t = np.clip((((X[:, :2] - e) * n).sum(1) / TRANCHE).astype(int), 0, Z.shape[1] - 1)
            for d in ((0,) if u == 0 else (0, 1)):
                np.minimum.at(Z, (a + d, t), X[:, 2])
    k = round((PAS_U + JEU_U) / TRANCHE + 0.49); return minimum_filter(Z, size=(5, 2 * k + 1), mode="constant", cval=np.inf), np.isfinite(minimum_filter(Z, size=(3, 5), mode="constant", cval=np.inf)), np.isfinite(Z)


def sommets_du_terrain():
    """Sommets à donner au terrain (08) : sous et derrière la roche visible, un tous les 50 cm le long de la route et tous les 15 cm en travers
    (30 cm plus loin que 90 cm du pied) ; puis le sol voisin (nuage brut). Renvoie (points, souple) ; souple = de combien de mètres on peut encore descendre le sommet : presque rien au pied
    de la paroi (pas de fossé), jusqu'à 1,2 m quand la roche le cache."""
    from scipy.ndimage import maximum_filter1d
    if not rl.FICHIER.exists():
        return np.zeros((0, 3)), np.zeros(0)
    R, _ = rl.charger(); V = rl.sol_voisin(); B = rl.rubans(); S, F = [], []
    for c in "gd":
        E, N = B[c]; bas, roche, vue = cache(c, R, B); pied = maximum_filter1d(np.where(vue.any(1), np.argmax(vue, 1), 0), 5) * TRANCHE; pas = round(PAS_U / TRANCHE); i, j = np.nonzero(roche[::2, ::pas]); fin = ((pas * j + 0.5) * TRANCHE - pied[2 * i] < 0.9) | (j % 2 == 0); i, j = i[fin], j[fin]; i, t = 2 * i, pas * j; u = (t + 0.5) * TRANCHE; z = bas[i, t] - 0.02
        S.append(np.column_stack([E[i, :2] + N[i] * u[:, None], z])); F.append(np.clip(2 * (u - pied[i] - 0.15), 0.04, 1.20)); Q, G = V[c]; k = G.copy(); k[1::2] = False; k[:, 1::2] = False; i, r = np.nonzero(k); X = Q[i, r].copy()
        t = np.clip((((X[:, :2] - E[i, :2]) * N[i]).sum(1) / TRANCHE).astype(int), 0, bas.shape[1] - 1); X[:, 2] = np.minimum(X[:, 2], bas[i, t] - 0.02); ok = ~roche[i, t]; S.append(X[ok]); F.append(np.where(t[ok] * TRANCHE > pied[i[ok]] + 0.3, 0.60, 0.0) * (pied[i[ok]] > 0))
    return np.vstack(S), np.concatenate(F)


def limites():
    """Points que le terrain ne doit pas dépasser : la surface de roche tous les 12,5 cm, reculée de 5 cm."""
    if not rl.FICHIER.exists():
        return np.zeros((0, 3))
    R, _ = rl.charger(); L = []
    for c in "gd":
        P, M, _ = R[c]; Y = P - 0.05 * normales(P, M); q = mailles(P, M); a, b = np.nonzero(q); A, B, C, D = Y[a, b], Y[a + 1, b], Y[a, b + 1], Y[a + 1, b + 1]
        for u in (0.0, 0.5):
            for v in (0.0, 0.5):
                L.append((1 - u) * (1 - v) * A + u * (1 - v) * B + (1 - u) * v * C + u * v * D)
    return np.vstack(L)


def passer_derriere(T, Z, souple, X, tours=80, jeu=0.004):
    """Descend les sommets d'une triangulation (en plan), chacun de `souple` mètres au plus, pour que la surface passe sous les points X.
    La borne évite les fossés : le 28/12/2026, sans elle, le sol tombait de 25 à 50 cm au pied de presque toutes les parois. Renvoie (Z, bilan)."""
    s = T.find_simplex(X[:, :2]); ok = s >= 0; s, X = s[ok], X[ok]; tri = T.simplices[s]; W = T.transform[s]; b = np.einsum("ijk,ik->ij", W[:, :2], X[:, :2] - W[:, 2]); b = np.column_stack([b, 1 - b.sum(1)])
    lib = b * (souple[tri] > 0); n2 = (lib ** 2).sum(1); Z = Z.copy(); depart = Z.copy(); v0 = None
    for t in range(tours):
        v = (Z[tri] * b).sum(1) - X[:, 2]; v0 = v if v0 is None else v0; k = (v > jeu) & (n2 > 0.02)
        if not k.any():
            break
        dz = lib[k] * np.minimum(v[k] / n2[k], 3.0)[:, None]; D = np.zeros(len(Z)); np.maximum.at(D, tri[k].ravel(), dz.ravel()); Z = np.maximum(Z - D, depart - souple)
    v = (Z[tri] * b).sum(1) - X[:, 2]; e = depart - Z
    return Z, {"points": int(len(X)), "devant_avant": int((v0 > 0.03).sum()), "devant_apres": int((v > 0.03).sum()), "pire_avant_m": round(float(v0.max()), 2), "pire_apres_m": round(float(v.max()), 2), "sommets_descendus": int((e > 0.01).sum()), "descente_p95_m": round(float(np.percentile(e[e > 0.01], 95)) if (e > 0.01).any() else 0.0, 2), "tours": t}


def carte_de_roche(tr, forme):
    """Part de roche visible par point de la carte des sols (0..1) : le sol peint en roche déborde un peu autour des parois."""
    from scipy.ndimage import gaussian_filter
    A = np.zeros(forme, np.float32)
    if rl.FICHIER.exists():
        R, _ = rl.charger()
        for c in "gd":
            P, M, _ = R[c]; X = P[M]; col, lig = ~tr * (X[:, 0], X[:, 1]); ok = (lig >= 0) & (col >= 0) & (lig < forme[0]) & (col < forme[1]); A[lig[ok].astype(int), col[ok].astype(int)] = 1.0
    return np.clip(gaussian_filter(A, 0.7) * 1.1 - 0.15, 0, 1)


def finesse(m):
    """Pixels de 1,25 cm -> pixels du morceau : 2 tout près de la route, 1 ailleurs."""
    return FIN if m[4] <= PRES else 1


def morceaux(R):
    """Parois découpées : [(côté, i0, i1, k0, k1, carreaux)], rangées le long de la route ; coupées au rang PRES, où change la finesse."""
    from scipy.ndimage import find_objects, label
    out = []
    for c in "gd":
        q = mailles(*R[c][:2]); t, n = label(q)
        for m, (a, b) in enumerate(find_objects(t), 1):
            for lo, hi, pas in ((b.start, min(b.stop, PRES), LONGUEUR_PRES), (max(b.start, PRES), b.stop, LONGUEUR)):
                for i0 in range(a.start, a.stop, pas) if hi > lo else ():
                    g = t[i0:min(i0 + pas, a.stop), lo:hi] == m
                    if (t[max(i0 - 4, 0):i0 + pas + 4, b] == m).sum() < 12 or not g.any():
                        continue
                    ii, kk = np.flatnonzero(g.any(1)), np.flatnonzero(g.any(0)); out.append((c, i0 + int(ii[0]), i0 + int(ii[-1]) + 1, lo + int(kk[0]), lo + int(kk[-1]) + 1, g[ii[0]:ii[-1] + 1, kk[0]:kk[-1] + 1]))
    return sorted(out, key=lambda m: m[1])


def ranger(L):
    """Planches de texture : parois voisines ensemble ; renvoie [(planche, x, y)] en pixels, dans l'ordre de L."""
    px = round(rl.PAS / RES); T = [((m[2] - m[1]) * px * finesse(m) + 2 * MARGE, (m[4] - m[3]) * px * finesse(m) + 2 * MARGE) for m in L]; place = [None] * len(L)

    def essayer(I):
        x = y = haut = 0; pos = {}
        for i in sorted(I, key=lambda i: -T[i][1]):
            w, h = T[i]
            if x + w > PAGE:
                x, y, haut = 0, y + haut, 0
            if y + h > PAGE:
                return None
            pos[i] = (x, y); x += w; haut = max(haut, h)
        return pos
    page, a = 0, 0
    while a < len(L):
        b, pos = a + 1, essayer([a])
        while b < len(L) and (p := essayer(range(a, b + 1))) is not None:
            b, pos = b + 1, p
        for i, xy in pos.items():
            place[i] = (page, *xy)
        page, a = page + 1, b
    return place, page


def ordre(L, place):
    """Liste des morceaux et de leur place dans les planches, telle que gardée à côté des images (roche_photo.json)."""
    return [[c, int(i0), int(i1), int(k0), int(k1), *(int(v) for v in p)] for (c, i0, i1, k0, k1, _), p in zip(L, place)]


def verifier_ordre(L, place):
    """Les images de roche ne valent que pour le relief avec lequel elles ont été lues : sinon, chaque morceau en montrerait un autre."""
    import json
    f = TEX / "roche_photo.json"
    if f.exists() and json.loads(f.read_text(encoding="utf-8"))["morceaux"] != ordre(L, place):
        raise SystemExit("Les images de roche (roche_photo_*.webp) ne correspondent plus au relief (roche_lidar.npz) : relancer scripts/roche_photos.py "
                         "(il faut les photos 360°), ou reprendre les deux ensemble depuis le dépôt.")


def flou(A, s):
    """Flou gaussien ; au-delà de 8 pixels, calculé sur une image réduite (dix à cent fois plus vite, même résultat à 1 % près)."""
    import cv2
    r = max(1, int(s / 5)); h, w = A.shape[:2]; r = min(r, max(1, min(h, w) // 6))
    if s <= 8 or r < 2:
        return cv2.GaussianBlur(A, (0, 0), s, borderType=cv2.BORDER_REPLICATE)
    p = cv2.resize(A, (max(1, round(w / r)), max(1, round(h / r))), interpolation=cv2.INTER_AREA); return cv2.resize(cv2.GaussianBlur(p, (0, 0), s / r, borderType=cv2.BORDER_REPLICATE), (w, h), interpolation=cv2.INTER_LINEAR)


def _image(f, mode="RGB"):
    from PIL import Image
    return np.asarray(Image.open(TEX / f).convert(mode))


def genres(P, M):
    """Part des trois genres de roche (massif, cassé, marne), d'après la pente, et de litière (photos), par maille de 25 cm ; et normales du ruban."""
    from scipy.ndimage import gaussian_filter
    from sol_des_photos import litiere_de_paroi
    W, N = {}, {}
    for c in "gd":
        N[c] = normales(P[c], M[c]); pente = np.degrees(np.arccos(np.clip(N[c][..., 2], 0, 1))); pente = gaussian_filter(np.where(M[c], pente, 0), 2.0) / (gaussian_filter(M[c].astype(np.float32), 2.0) + 1e-4)
        w = np.stack([lisse(pente, 50, 66), np.zeros_like(pente), 1 - lisse(pente, 31, 43)], -1); w[..., 1] = np.clip(1 - w[..., 0] - w[..., 2], 0, 1); w /= w.sum(2, keepdims=True); f, t = (v[..., None] * M[c][..., None] for v in litiere_de_paroi(c, pente)); w = w * (1 - f - 0.8 * t) + 0.8 * t * np.array([0.0, 0.0, 1.0]); W[c] = np.concatenate([w, f], -1).astype(np.float32)
    return W, N


_LU = {}


def detail(W, c, col, rang, pas, relief=False):
    """Grain des scans libres au point (colonne, rang) : clarté relative (h, l) ou relief (h, l, 3) ; « pas » en pixels de 1,25 cm (0,5 tout près de la route)."""
    import cv2
    S = 0; i0 = max(0, int(col.min()) - 2); w = cv2.remap(W[i0:int(col.max()) + 3], rang.astype(np.float32), (col - i0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); u, v = col * rl.PAS + (7.3 if c == "d" else 0.0), rang * rl.PAS
    for q, (nom, cote) in enumerate(GENRES.items()):
        k = (nom, relief, pas)
        if k not in _LU:
            T = _image(f"roche_{nom}_relief.png").astype(np.float32) / 127.5 - 1 if relief else _image(f"roche_{nom}_detail.jpg", "L").astype(np.float32) / 127.5; n = round(cote / (RES * pas)); _LU[k] = cv2.resize(T, (n, n), interpolation=cv2.INTER_AREA) if n < T.shape[0] else T
        T = _LU[k]; n = T.shape[0]; S = S + w[..., q:q + 1] * np.atleast_3d(cv2.remap(T, ((u / cote * n) % n).astype(np.float32), ((-v / cote * n) % n).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP))
    return S if relief else S[..., 0]


@functools.lru_cache(maxsize=1)
def _terrain():
    """Hauteur du terrain modélisé (modele/terrain.glb, étape 8) autour des parois : fonction (n, 2) Lambert-93 -> altitude ; ou None."""
    from scipy.interpolate import LinearNDInterpolator
    from scipy.spatial import cKDTree
    f = rl.REF.parents[1] / "modele" / "terrain.glb"
    if not f.exists():
        return None
    ref = json.loads((f.parent / "repere.json").read_text(encoding="utf-8")); b = f.read_bytes(); n = int(np.frombuffer(b, "<u4", 1, 12)[0]); g = json.loads(b[20:20 + n]); V = []
    for m in g["meshes"]:
        for p in m["primitives"]:
            a = g["accessors"][p["attributes"]["POSITION"]]; v = g["bufferViews"][a["bufferView"]]; V.append(np.frombuffer(b, "<f4", a["count"] * 3, 28 + n + v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, 3))
    V = np.unique(np.vstack(V).astype(float), axis=0); V = np.column_stack([V[:, 0], -V[:, 2], V[:, 1]]); o = np.array([ref["x0"], ref["y0"]]); R, _ = rl.charger()
    k = np.isfinite(cKDTree(np.vstack([R[c][0][R[c][1]][:, :2] for c in "gd"]) - o).query(V[:, :2], distance_upper_bound=4.0)[0]); c = V[k, :2].mean(0); f = LinearNDInterpolator(V[k, :2] - c, V[k, 2])
    return lambda xy: f(np.asarray(xy) - o - c) + ref["z0"]


def jupe(g, pris, Y, NN, route):
    """Ferme le jour entre le bord libre d'une paroi et le terrain (28/12). g : carreaux du morceau ; pris : carreaux de tout le côté,
    élargis d'un rang ; route : direction de la route, par colonne. Au pied : rideau vertical, tourné vers la route. En haut et sur les flancs : dos de la roche, une bande qui
    recule de 50 cm dans la paroi et descend jusque sous le terrain (roche détachée, terrain plus bas derrière), tournée vers le dehors ; un simple
    rideau vertical ne fermait pas un flanc droit, et l'on voyait le ciel derrière quelques rochers. La couleur de la bande est celle de la roche
    voisine, en miroir. Renvoie (positions, normales, décalage en pixels de texture, colonne, rang, triangles)."""
    X, V, I, K, T = [], [], [], [], []; a, b = np.nonzero(g); n0 = 0; sol = _terrain()

    def sous_le_sol(W, mini, maxi):
        z = sol(W[:, :2]) if sol else np.full(len(W), np.nan); W[:, 2] -= np.clip(np.nan_to_num(W[:, 2] - z + 0.10, nan=0.0), mini, maxi); return W
    for da, db, (p, q) in ((0, -1, ((0, 0), (1, 0))), (0, 1, ((0, 1), (1, 1))), (-1, 0, ((0, 0), (0, 1))), (1, 0, ((1, 0), (1, 1)))):
        k = ~pris[a + 1 + da, b + 1 + db]; i, j = a[k], b[k]
        if not len(i):
            continue
        A, B = (i + p[0], j + p[1]), (i + q[0], j + q[1]); n = len(i); dehors = (Y[A] + Y[B]) / 2 - (Y[i, j] + Y[i + 1, j + 1]) / 2; pied = db == -1
        Wa, Wb = (sous_le_sol(Y[E].copy(), JUPE, 3.0) if pied else sous_le_sol(Y[E] - DOS * NN[E], 0.0, 4.0) for E in (A, B)); s = np.stack([Y[A], Y[B], Wb, Wa], 1)
        f = np.cross(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]); inv = ((f[:, :2] * route[i]).sum(1) if pied else (f * dehors).sum(1)) < 0; m = n0 + 4 * np.arange(n)[:, None]; n0 += 4 * n; f /= np.maximum(np.linalg.norm(f, axis=1), 1e-9)[:, None]; f[inv] *= -1
        T.append(np.where(inv[:, None], m + [0, 2, 1, 0, 3, 2], m + [0, 1, 2, 0, 2, 3]).reshape(-1, 3)); X.append(s.reshape(-1, 3)); bord = 0.5 * NN[A] + 0.5 * f, 0.5 * NN[B] + 0.5 * f; V.append(np.stack([*bord, f, f], 1).reshape(-1, 3))
        La, Lb = (np.linalg.norm(s[:, u] - s[:, v], axis=1) / rl.PAS for u, v in ((3, 0), (2, 1))); I.append(np.stack([A[0], B[0], B[0] - da * Lb, A[0] - da * La], 1).ravel()); K.append(np.stack([A[1], B[1], B[1] - db * Lb, A[1] - db * La], 1).ravel())
    if not X:
        return None
    X, V, I, K, T = (np.concatenate(v) for v in (X, V, I, K, T)); V /= np.maximum(np.linalg.norm(V, axis=1), 1e-9)[:, None]
    return X, V, np.zeros((len(X), 2)), np.clip(I, 0, g.shape[0]), np.clip(K, 0, g.shape[1]), T


def poser(P, m16, ref, sol, qualite=88):
    """Textures, matières et maillages des parois ; renvoie un petit bilan."""
    import cv2
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    if not rl.FICHIER.exists():
        print("  parois du projet : aucune (roche_lidar.npz absent)"); return {}
    R, pk0 = rl.charger(); BR = rl.rubans(); L = morceaux(R); place, pages = ranger(L); verifier_ordre(L, place); px = round(rl.PAS / RES); D, T, essais = f"{m16.UE}/Bridges/Meshes", f"{m16.UE}/Shared/Textures", ["complet"]
    W, N = genres({c: R[c][0] for c in "gd"}, {c: R[c][1] for c in "gd"}); QM = {c: mailles(*R[c][:2]) for c in "gd"}; bilan = {"planches": pages, "parois": len(L), "maillages": 0, "triangles": 0, "surface_m2": 0}
    if "T_GC_ORM_R230M000" not in P.vus:
        P.texture("T_GC_ORM_R230M000", "commun", T, m16.image_unie((255, 230, 0)), essais)
    fl = flou
    for pg in range(pages):
        I = [i for i in range(len(L)) if place[i][0] == pg]; blocs = {}; G, B = np.ones((PAGE, PAGE), np.float32), np.zeros((PAGE // 2, PAGE // 2, 3), np.float32); B[..., 2] = 1.0; A = _image(f"roche_photo_{pg:02d}.webp"); fin = A.shape[0] == PAGE; F = cv2.resize(A, (PAGE // 2, PAGE // 2), interpolation=cv2.INTER_AREA) if fin else A; H = np.zeros((PAGE // 2, PAGE // 2), np.float32)
        for i in I:
            c, i0, i1, k0, k1, g = L[i]; _, x0, y0 = place[i]; f = finesse(L[i]); m = px * f; w, h = (i1 - i0) * m + 2 * MARGE, (k1 - k0) * m + 2 * MARGE

            def grille(n):
                return np.meshgrid(i0 + ((np.arange(w // n) + 0.5) * n - MARGE) / m, k0 + (h - (np.arange(h // n) + 0.5) * n - MARGE) / m)
            d = np.log(np.clip(detail(W[c], c, *grille(1), 1 / f), 0.25, 2.0)); G[y0:y0 + h, x0:x0 + w] = np.exp((0.35 if fin else 0.75) * np.clip(d - fl(d, 4.0 * f), -0.7, 0.5))[:PAGE - y0, :PAGE - x0]                                      # grain fin (moins de 5 cm)
            s = np.s_[y0 // 2:(y0 + h) // 2, x0 // 2:(x0 + w) // 2]; z = np.log(np.maximum(F[s].astype(np.float32).mean(2) / 255, 0.05)) * 2.2; H = 0.022 / f ** 0.5 * np.clip(z - fl(z, 5.0 * f), -1.2, 0.5) + 0.030 * np.clip(fl(z, 3.0 * f) - fl(z, 14.0 * f), -0.8, 0.5)          # creux sombres, bosses claires (m)
            n = detail(W[c], c, *grille(2), 2 / f, True); gy, gx = np.gradient(H, 2 * RES / f); B[s] = np.dstack([n[..., 0] / np.maximum(n[..., 2], 0.2) * 0.45 - np.clip(gx, -0.9, 0.9), n[..., 1] / np.maximum(n[..., 2], 0.2) * 0.45 + np.clip(-gy, -0.9, 0.9), np.ones_like(gx)])
            blocs.setdefault(int(i0 * rl.PAS // 100), []).append(i); bilan["surface_m2"] += float(g.sum()) * rl.PAS ** 2
        A = (A if fin else cv2.resize(F, (PAGE, PAGE), interpolation=cv2.INTER_CUBIC)).astype(np.float32) / 255; A = np.where(A <= 0.04045, A / 12.92, ((A + 0.055) / 1.055) ** 2.4) * G[..., None]
        A = np.where(A <= 0.0031308, 12.92 * A, 1.055 * np.maximum(A, 0) ** (1 / 2.4) - 0.055); B /= np.maximum(np.linalg.norm(B, axis=2, keepdims=True), 1e-6); nom = f"T_GC_Calcaire_{pg:02d}"
        P.texture(nom, "roche", T, Image.fromarray((np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8)), essais, qualite=qualite); P.texture(nom + "_N", "roche", T, Image.fromarray(np.clip((B * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)), essais, relief=True)
        P.materiau(f"MI_GC_Calcaire_{pg:02d}", f"{m16.UE}/Shared/Materials", {"couleur": nom, "orm": "T_GC_ORM_R230M000", "relief": nom + "_N"}, essais, note="paroi du projet : couleur et fissures lues sur les photos 360° (Région Sud, Panoramax, Etalab 2.0), grain de scans Poly Haven (CC0)")
        for b, J in sorted(blocs.items()):
            pos, nrm, uv, tri = [], [], [], []; n0 = 0
            for i in J:
                c, i0, i1, k0, k1, g = L[i]; _, x0, y0 = place[i]; m = px * finesse(L[i]); X, NN = R[c][0][i0:i1 + 1, k0:k1 + 1], N[c][i0:i1 + 1, k0:k1 + 1]; ni, nk = X.shape[:2]; pl = np.pad(g, 1); tous = pl[:-1, :-1] & pl[1:, :-1] & pl[:-1, 1:] & pl[1:, 1:]; un = pl[:-1, :-1] | pl[1:, :-1] | pl[:-1, 1:] | pl[1:, 1:]
                # bords communs à deux morceaux d'une même paroi : ce ne sont pas des bords libres
                qp = np.pad(QM[c], 1)[i0:i1 + 2, k0:k1 + 2]; tous = qp[:-1, :-1] & qp[1:, :-1] & qp[:-1, 1:] & qp[1:, 1:]
                Y = X + NN * np.where(tous, AVANT, -ENFOUI)[..., None]; num = -np.ones((ni, nk), int); num[un] = np.arange(un.sum()); a, bb = np.nonzero(g); q = np.column_stack([num[a, bb], num[a + 1, bb], num[a + 1, bb + 1], num[a, bb + 1]]); court = np.linalg.norm(Y[a, bb] - Y[a + 1, bb + 1], axis=1) <= np.linalg.norm(Y[a + 1, bb] - Y[a, bb + 1], axis=1)
                f = np.where(court[:, None], q[:, [0, 1, 2, 0, 2, 3]], q[:, [0, 1, 3, 1, 2, 3]]).reshape(-1, 3); f = f if c == "g" else f[:, [0, 2, 1]]; ii, kk = np.nonzero(un)
                pos.append(m16.m08.to_gltf(Y[un], ref).astype(float)); e = NN[un]; nrm.append(np.column_stack([e[:, 0], e[:, 2], -e[:, 1]])); uv.append(np.column_stack([(x0 + MARGE + ii * m) / PAGE, (y0 + MARGE + (nk - 1 - kk) * m) / PAGE])); tri.append(f + n0); n0 += int(un.sum())
                if (bj := jupe(g, qp, Y, NN, -BR[c][1][i0:i1 + 1])) is not None:
                    Xj, e, dj, ii, kk, f = bj; pos.append(m16.m08.to_gltf(Xj, ref).astype(float)); nrm.append(np.column_stack([e[:, 0], e[:, 2], -e[:, 1]])); uv.append(np.column_stack([(x0 + MARGE + ii * m + dj[:, 0]) / PAGE, (y0 + MARGE + (nk - 1 - kk) * m - dj[:, 1]) / PAGE])); tri.append(f + n0); n0 += len(Xj)
            tri = np.vstack(tri).astype(np.uint32); s0 = pk0 + min(L[i][1] for i in J) * rl.PAS; s1 = pk0 + max(L[i][2] for i in J) * rl.PAS
            P.maillage(f"SM_{m16.NOM}Wall_{pg:02d}_{b:03d}", "roche", D, np.vstack(pos), np.vstack(nrm), np.vstack(uv), tri, f"MI_GC_Calcaire_{pg:02d}", essais, pk=(s0, s1)); bilan["maillages"] += 1; bilan["triangles"] += len(tri)
    bilan["surface_m2"] = round(bilan["surface_m2"]); print(f"  parois du projet : {bilan['parois']} parois, {bilan['surface_m2']} m2, {bilan['maillages']} maillages, {bilan['triangles']} triangles, {pages} planches de couleur"); return bilan
