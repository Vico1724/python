r"""Chaussée physique fine : profil en travers mesuré et micro-relief (acr-grand-caunet docs/24 § 24.14-24.18), appelé
par 4_construire.ps1 (-Relief, -SansProfilFin).

1. Profil en travers fin (--profil, data/processed/profil_travers_fin.csv de l'étape 7c). Le ruban de route de l'étape 8
   n'a que trois points en travers (bord, axe, bord), soit deux pans plans. Il est remplacé, dans la primitive --surface,
   par un ruban de 21 points en travers (un tous les 0,3 m environ, comme Munster) et de --sous rangs par mètre, dont
   les points s'écartent des deux pans de la forme mesurée dans le relevé laser (sommet arrondi, creux, affaissements :
   écart type d'environ 5 mm). Les bords ne bougent pas (couture avec l'accotement), le tracé et le dévers non plus.
   Le ruban doit être en tête de la primitive, tel que l'écrit 09_export_stage_ir.py ; demi-largeurs et dénivelés de
   chaque ligne sont contrôlés contre le fichier de profil (sinon : ÉCHEC, relancer 07c).
2. Micro-relief (--rms). Les essais à pilote identique montrent le même pneu et le même retour de force sur nos routes
   que sur Munster, mais une route de Munster bien plus bosselée (variations rapides de charge +50 %, vibrations +60 %).
   Chaque sommet reçoit dy = h(x, z) : somme de 80 ondes planes (longueurs d'onde 0,7 à 8 m, amplitude en racine de la
   longueur d'onde, directions et phases tirées d'une graine fixe), d'écart type --rms mm ; h ne dépend que de la
   position, donc ni fissure entre triangles ni changement d'une construction à l'autre. Le relief s'annule
   progressivement à moins de --bord m d'un bord de la chaussée (pas de marche avec l'accotement).
   Les triangles du ruban fin sont assez petits (0,17 x 0,32 m) pour recevoir le relief tels quels ; les autres
   (enrobé des carrefours, ou tout le ruban sans --profil) sont redécoupés en N x N dans leur propre plan.
   Calage : 3,3 mm redonnent au Grand Caunet la texture mesurée sur Munster (charge avant p50 9,6 % contre 9,1 % ;
   gVibrations 0,339 contre 0,335) sans changer la courbe du pneu ; 5 mm dépassent (11,9 %).

Les autres primitives (DBK+, GRS+...), stage.json et objects_collision.glb ne changent pas. Le dossier reçoit
rugosite.json (réglages et mesures) : un dossier qui l'a déjà n'est pas retraité (rien appliqué deux fois).
Usage : python -P rugosite_chaussee.py <ir> [--sortie <ir>] [--profil <csv>] [--sous 6] [--rms 3.3] [--n 6] [--bord 0.6]
        [--graine 1] [--surface TSD+]
Sans --sortie, collision.glb est remplacé sur place (4_construire.ps1 le fait sur sa copie de travail).
"""
import argparse, csv, json, os, shutil, struct, sys
import numpy as np
from scipy.spatial import cKDTree

MARQUE = 'rugosite.json'

def lire_glb(p):
    d = open(p, 'rb').read(); off = 12; ch = []
    while off < len(d):
        n, t = struct.unpack_from('<II', d, off); ch.append(d[off + 8:off + 8 + n]); off += 8 + n
    return json.loads(ch[0]), ch[1]

def ecrire_glb(p, J, B):
    js = json.dumps(J, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4); B += b'\0' * ((4 - len(B) % 4) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(B)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(B), 0x004E4942) + B
    tmp = p + '.tmp'; open(tmp, 'wb').write(out); os.replace(tmp, p)

def acc(J, B, i):
    a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    if a['type'] == 'VEC3': return np.frombuffer(B, '<f4', a['count'] * 3, o).reshape(-1, 3).copy()
    if a['componentType'] == 5123: return np.frombuffer(B, '<u2', a['count'], o).astype(np.uint32)
    return np.frombuffer(B, '<u4', a['count'], o).copy()

def relief(V, rms, graine):
    """h(x, z) en mètres : somme d'ondes planes, densité spectrale de route en n^-2 (amplitude ∝ λ^0,5)."""
    rng = np.random.default_rng(graine); K = 80
    lam = np.exp(rng.uniform(np.log(0.7), np.log(8.0), K)); th = rng.uniform(0, 2 * np.pi, K); ph = rng.uniform(0, 2 * np.pi, K)
    amp = lam ** 0.5; amp *= (rms / 1000) / np.sqrt(0.5 * np.sum(amp ** 2))
    x, z = V[:, 0].astype(np.float64), V[:, 2].astype(np.float64)
    h = np.zeros(len(V))
    for q in range(K):
        h += amp[q] * np.cos(2 * np.pi / lam[q] * (np.cos(th[q]) * x + np.sin(th[q]) * z) + ph[q])
    return h

def echec(msg):
    print(f"ÉCHEC : {msg}"); sys.exit(2)

def lire_profil(p):
    with open(p, encoding='utf-8') as h:
        rows = list(csv.reader(h))
    tete, rows = rows[0], np.array(rows[1:], dtype=np.float64)
    cu = [i for i, c in enumerate(tete) if c.startswith('ecart_mm_u')]
    return dict(pk=rows[:, 0], lg=rows[:, 1], ld=rows[:, 2], dzg=rows[:, 3], dzd=rows[:, 4], S=rows[:, cu] / 1000.0,
                u=np.array([float(tete[i][len('ecart_mm_u'):]) for i in cu]))

def ruban_fin(P, I, pr, sous):
    """Remplace le ruban à trois points (en tête de P) par le ruban fin. Renvoie P, I, masque des triangles fins, mesures."""
    nr, nu = len(pr['pk']), len(pr['u'])
    if len(P) < 3 * nr:
        echec(f"{len(P)} sommets dans la primitive, moins que les 3 x {nr} du ruban décrit par le profil (relancer 07c)")
    Q = P[:3 * nr].astype(np.float64); Gp, Ap, Dp = Q[0::3], Q[1::3], Q[2::3]
    err = np.max(np.abs(np.stack([np.linalg.norm((Ap - Gp)[:, [0, 2]], axis=1) - pr['lg'],
                                  np.linalg.norm((Dp - Ap)[:, [0, 2]], axis=1) - pr['ld'],
                                  (Ap[:, 1] - Gp[:, 1]) - pr['dzg'], (Ap[:, 1] - Dp[:, 1]) - pr['dzd']])), axis=0)
    if np.mean(err > 0.01) > 0.001:
        echec(f"le ruban de collision.glb ne correspond pas au profil ({int(np.sum(err > 0.01))} lignes sur {nr} à plus de "
              f"1 cm) : relancer 07c_profil_travers_fin.py sur la chaussée exportée")
    rub = (I < 3 * nr).all(axis=1)
    if rub.sum() != 4 * (nr - 1) or (I[~rub] < 3 * nr).any():
        echec("ruban de route non reconnu en tête de la primitive (4 triangles par mètre attendus)")
    if abs(pr['S'][:, 0]).max() > 1e-6 or abs(pr['S'][:, -1]).max() > 1e-6:
        echec("le profil ne s'annule pas aux bords")
    # rangs intermédiaires : interpolation linéaire des bords, de l'axe et de la forme entre deux lignes
    tt = np.arange((nr - 1) * sous + 1) / sous; k0 = np.minimum(np.floor(tt).astype(int), nr - 2); f = (tt - k0)[:, None]
    mix = lambda X: X[k0] * (1 - f) + X[k0 + 1] * f
    Gi, Ai, Di, Si = mix(Gp), mix(Ap), mix(Dp), mix(pr['S'])
    u = pr['u'][None, :, None]
    Vr = np.where(u < 0, Ai[:, None, :] + (Ai - Gi)[:, None, :] * u, Ai[:, None, :] + (Di - Ai)[:, None, :] * u)
    Vr[:, :, 1] += Si
    m = len(tt); q = np.arange(m - 1)[:, None] * nu; j = np.arange(nu - 1)[None, :]
    a_, b_ = (q + j).ravel(), (q + j + 1).ravel(); a2, b2 = a_ + nu, b_ + nu
    # même sens que 08_modele_3d.route : (bord, vers l'axe, vers l'avant) tourne vers le haut
    Tf = np.concatenate([np.stack([a_, b_, b2], 1), np.stack([a_, b2, a2], 1)]).astype(np.int64)
    Vr = Vr.reshape(-1, 3)
    P2 = np.vstack([Vr, P[3 * nr:].astype(np.float64)])
    I2 = np.vstack([Tf, I[~rub].astype(np.int64) - 3 * nr + len(Vr)])
    fin = np.zeros(len(I2), bool); fin[:len(Tf)] = True
    mes = dict(lignes=nr, rangs_par_metre=sous, points_en_travers=nu, triangles_ruban_avant=int(rub.sum()),
               triangles_ruban_fin=int(len(Tf)), ecart_type_forme_mm=round(1000 * float(Si.std()), 2),
               max_forme_mm=round(1000 * float(np.abs(Si).max()), 2), controle_max_ecart_m=round(float(err.max()), 4))
    return P2, I2, fin, mes

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('ir'); ap.add_argument('--sortie')
    ap.add_argument('--profil'); ap.add_argument('--sous', type=int, default=6)
    ap.add_argument('--rms', type=float, default=3.3); ap.add_argument('--n', type=int, default=6)
    ap.add_argument('--bord', type=float, default=0.6); ap.add_argument('--graine', type=int, default=1)
    ap.add_argument('--surface', default='TSD+')
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8')
    src = os.path.abspath(a.ir); dst = os.path.abspath(a.sortie) if a.sortie else src
    if os.path.exists(os.path.join(src, MARQUE)):
        m = json.load(open(os.path.join(src, MARQUE), encoding='utf-8'))
        print(f"relief déjà présent dans {src} ({m.get('rms_mm')} mm, profil fin : {'oui' if m.get('profil') else 'non'}, "
              f"{m.get('fait_le', '?')}) : rien à refaire")
        if dst != src: shutil.copytree(src, dst, dirs_exist_ok=True)
        return
    if a.rms <= 0 and not a.profil:
        print('relief 0 mm et pas de profil fin : chaussée laissée lisse'); return
    if dst != src:
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f != 'collision.glb' and os.path.isfile(os.path.join(src, f)): shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    J, B = lire_glb(os.path.join(src, 'collision.glb'))
    prims = J['meshes'][0]['primitives']
    ks = [i for i, p in enumerate(prims) if J['materials'][p['material']]['name'] == a.surface]
    if not ks:
        noms = sorted({J['materials'][p['material']]['name'] for p in prims})
        echec(f"pas de primitive {a.surface} dans collision.glb (surfaces : {', '.join(noms)})")
    k = ks[0]
    P = acc(J, B, prims[k]['attributes']['POSITION']); I = acc(J, B, prims[k]['indices']).reshape(-1, 3)
    # bords de la chaussée : arêtes portées par un seul triangle (sommets soudés au mm), échantillonnées tous les 0,2 m
    E = np.sort(np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]), axis=1)
    key = np.round(P * 1000).astype(np.int64); _, uid = np.unique(key, axis=0, return_inverse=True); uid = uid.ravel()
    Eu = np.sort(uid[E], axis=1); _, inv, cnt = np.unique(Eu, axis=0, return_inverse=True, return_counts=True)
    bord = E[cnt[inv.ravel()] == 1]
    pts = []
    for e0, e1 in bord:
        L = np.linalg.norm(P[e1] - P[e0]); m = max(2, int(L / 0.2) + 1)
        pts.append(P[e0] + np.outer(np.linspace(0, 1, m), P[e1] - P[e0]))
    arbre = cKDTree(np.concatenate(pts)[:, [0, 2]])
    tri_avant, som_avant = len(I), len(P)
    # 1. profil en travers fin
    mes_profil = None
    if a.profil:
        P2, I2, fin, mes_profil = ruban_fin(P, I, lire_profil(a.profil), a.sous)
        mes_profil['fichier'] = os.path.basename(a.profil)
    else:
        P2, I2, fin = P.astype(np.float64), I.astype(np.int64), np.zeros(len(I), bool)
    # 2. micro-relief : triangles fins tels quels, les autres redécoupés N x N dans leur plan (barycentrique)
    n = a.n if a.rms > 0 else 1
    gi = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]; idx = {g: q for q, g in enumerate(gi)}
    W = np.array([[1 - (i + j) / n, i / n, j / n] for i, j in gi])
    tris = []
    for i in range(n):
        for j in range(n - i):
            tris.append((idx[(i, j)], idx[(i + 1, j)], idx[(i, j + 1)]))
            if i + j < n - 1: tris.append((idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]))
    tris = np.array(tris)
    If, Ia = I2[fin], I2[~fin]
    usedf = np.unique(If) if len(If) else np.zeros(0, np.int64)
    remap = np.full(len(P2), -1, np.int64); remap[usedf] = np.arange(len(usedf))
    Vf, Ff = P2[usedf], remap[If]
    Va = np.einsum('vk,tkc->tvc', W, P2[Ia]).reshape(-1, 3)
    Fa = (tris[None, :, :] + (np.arange(len(Ia)) * len(gi))[:, None, None]).reshape(-1, 3) + len(Vf)
    V = np.vstack([Vf, Va]); F = np.vstack([Ff, Fa]) if len(Ff) else Fa
    if a.rms > 0:
        h = relief(V, a.rms, a.graine)
        dbord, _ = arbre.query(np.c_[V[:, 0], V[:, 2]]); t = np.clip(dbord / a.bord, 0, 1); taper = t * t * (3 - 2 * t)
        V[:, 1] += (h * taper).astype(np.float32)        # comme avant le profil fin : même route à l'octet sans --profil
        ht = h * taper
    V = V.astype(np.float32)
    # écriture : les deux vues de la primitive sont remplacées, les autres recopiées (alignement 4 octets)
    ia, ii = prims[k]['attributes']['POSITION'], prims[k]['indices']
    neuf = {J['accessors'][ia]['bufferView']: V.astype('<f4').tobytes(), J['accessors'][ii]['bufferView']: F.astype('<u4').tobytes()}
    NB = bytearray()
    for vi, v in enumerate(J['bufferViews']):
        data = neuf.get(vi, B[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        NB += b'\0' * ((4 - len(NB) % 4) % 4); v['byteOffset'] = len(NB); v['byteLength'] = len(data); NB += data
    J['buffers'][0]['byteLength'] = len(NB)
    J['accessors'][ia].update(count=len(V), min=V.min(0).tolist(), max=V.max(0).tolist())
    J['accessors'][ii].update(count=F.size, componentType=5125); J['accessors'][ii].pop('byteOffset', None)
    J['accessors'][ia].pop('byteOffset', None)
    ecrire_glb(os.path.join(dst, 'collision.glb'), J, bytes(NB))
    mes = dict(rms_mm=a.rms, n=n, bord_m=a.bord, graine=a.graine, surface=a.surface,
               triangles_avant=int(tri_avant), triangles_apres=int(len(F)), aretes_de_bord=int(len(bord)), profil=mes_profil,
               fait_le=__import__('datetime').datetime.now().isoformat(timespec='seconds'))
    if a.rms > 0:
        mes.update(ecart_type_mm=round(1000 * float(ht.std()), 2), ecart_type_plein_centre_mm=round(1000 * float(h[taper > 0.99].std()), 2),
                   max_mm=round(1000 * float(np.abs(ht).max()), 1), part_bande_de_bord=round(float(np.mean(taper < 1)), 3))
    json.dump(mes, open(os.path.join(dst, MARQUE), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{a.surface} : {tri_avant} -> {len(F)} triangles ; {som_avant} -> {len(V)} sommets ; bords : {len(bord)} arêtes")
    if mes_profil:
        print(f"profil fin ajouté : {mes_profil['lignes']} lignes, {mes_profil['points_en_travers']} points en travers, "
              f"{mes_profil['rangs_par_metre']} rangs par mètre ; forme : écart type {mes_profil['ecart_type_forme_mm']} mm, "
              f"max {mes_profil['max_forme_mm']} mm ; contrôle du ruban à {1000 * mes_profil['controle_max_ecart_m']:.1f} mm")
    if a.rms > 0:
        print(f"relief ajouté : écart type {mes['ecart_type_mm']:.2f} mm (plein centre {mes['ecart_type_plein_centre_mm']:.2f} mm), "
              f"max {mes['max_mm']:.1f} mm ; {100 * mes['part_bande_de_bord']:.1f} % des sommets dans la bande de bord")

if __name__ == '__main__':
    main()
