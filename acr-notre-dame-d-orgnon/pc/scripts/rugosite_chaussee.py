r"""Micro-relief de la chaussée physique (acr-grand-caunet docs/24 § 24.14-24.16), appelé par 4_construire.ps1 -Relief.

Les essais à pilote identique montrent le même pneu et le même retour de force sur nos routes que sur Munster, mais une
route de Munster bien plus bosselée (variations rapides de charge +50 %, vibrations +60 %). Ce script redonne à la
chaussée physique (primitive --surface, TSD+ par défaut, de collision.glb) un relief aléatoire de quelques millimètres,
sans toucher au tracé ni au dévers :
- chaque triangle d'enrobé est redécoupé en N x N dans son propre plan (forme inchangée avant relief) ;
- chaque sommet reçoit dy = h(x, z) : somme de 80 ondes planes (longueurs d'onde 0,7 à 8 m, amplitude en racine de la
  longueur d'onde, directions et phases tirées d'une graine fixe), d'écart type --rms mm ; h ne dépend que de la
  position, donc ni fissure entre triangles ni changement d'une construction à l'autre ;
- le relief s'annule progressivement à moins de --bord m d'un bord de la chaussée (pas de marche avec l'accotement).
Calage : 3,3 mm redonnent au Grand Caunet la texture mesurée sur Munster (charge avant p50 9,6 % contre 9,1 % ;
gVibrations 0,339 contre 0,335) sans changer la courbe du pneu ; 5 mm dépassent (11,9 %).

Les autres primitives (DBK+, GRS+...), stage.json et objects_collision.glb ne changent pas. Le dossier reçoit
rugosite.json (réglages et mesures) : un dossier qui l'a déjà n'est pas retraité (pas de relief appliqué deux fois).
Usage : python -P rugosite_chaussee.py <ir> [--sortie <ir>] [--rms 3.3] [--n 6] [--bord 0.6] [--graine 1] [--surface TSD+]
Sans --sortie, collision.glb est remplacé sur place (4_construire.ps1 le fait sur sa copie de travail).
"""
import argparse, json, os, shutil, struct, sys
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

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('ir'); ap.add_argument('--sortie')
    ap.add_argument('--rms', type=float, default=3.3); ap.add_argument('--n', type=int, default=6)
    ap.add_argument('--bord', type=float, default=0.6); ap.add_argument('--graine', type=int, default=1)
    ap.add_argument('--surface', default='TSD+')
    a = ap.parse_args(); sys.stdout.reconfigure(encoding='utf-8')
    src = os.path.abspath(a.ir); dst = os.path.abspath(a.sortie) if a.sortie else src
    if os.path.exists(os.path.join(src, MARQUE)):
        m = json.load(open(os.path.join(src, MARQUE), encoding='utf-8'))
        print(f"relief déjà présent dans {src} ({m.get('rms_mm')} mm, {m.get('fait_le', '?')}) : rien à refaire")
        if dst != src: shutil.copytree(src, dst, dirs_exist_ok=True)
        return
    if a.rms <= 0:
        print('relief 0 mm : chaussée laissée lisse'); return
    if dst != src:
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f != 'collision.glb' and os.path.isfile(os.path.join(src, f)): shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    J, B = lire_glb(os.path.join(src, 'collision.glb'))
    prims = J['meshes'][0]['primitives']
    ks = [i for i, p in enumerate(prims) if J['materials'][p['material']]['name'] == a.surface]
    if not ks:
        noms = sorted({J['materials'][p['material']]['name'] for p in prims})
        print(f"ÉCHEC : pas de primitive {a.surface} dans collision.glb (surfaces : {', '.join(noms)})"); sys.exit(2)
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
    # redécoupage N x N de chaque triangle dans son plan (barycentrique), même sens de parcours que l'original
    n = a.n; gi = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]; idx = {g: q for q, g in enumerate(gi)}
    W = np.array([[1 - (i + j) / n, i / n, j / n] for i, j in gi])
    tris = []
    for i in range(n):
        for j in range(n - i):
            tris.append((idx[(i, j)], idx[(i + 1, j)], idx[(i, j + 1)]))
            if i + j < n - 1: tris.append((idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]))
    tris = np.array(tris)
    V = np.einsum('vk,tkc->tvc', W, P[I]).reshape(-1, 3)
    F = (tris[None, :, :] + (np.arange(len(I)) * len(gi))[:, None, None]).reshape(-1, 3)
    h = relief(V, a.rms, a.graine)
    dbord, _ = arbre.query(np.c_[V[:, 0], V[:, 2]]); t = np.clip(dbord / a.bord, 0, 1); taper = t * t * (3 - 2 * t)
    V[:, 1] += (h * taper).astype(np.float32)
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
    ht = h * taper
    mes = dict(rms_mm=a.rms, n=n, bord_m=a.bord, graine=a.graine, surface=a.surface,
               triangles_avant=int(len(I)), triangles_apres=int(len(F)), aretes_de_bord=int(len(bord)),
               ecart_type_mm=round(1000 * float(ht.std()), 2), ecart_type_plein_centre_mm=round(1000 * float(h[taper > 0.99].std()), 2),
               max_mm=round(1000 * float(np.abs(ht).max()), 1), part_bande_de_bord=round(float(np.mean(taper < 1)), 3),
               fait_le=__import__('datetime').datetime.now().isoformat(timespec='seconds'))
    json.dump(mes, open(os.path.join(dst, MARQUE), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{a.surface} : {len(I)} -> {len(F)} triangles ; {len(P)} -> {len(V)} sommets ; bords : {len(bord)} arêtes")
    print(f"relief ajouté : écart type {mes['ecart_type_mm']:.2f} mm (plein centre {mes['ecart_type_plein_centre_mm']:.2f} mm), "
          f"max {mes['max_mm']:.1f} mm ; {100 * mes['part_bande_de_bord']:.1f} % des sommets dans la bande de bord")

if __name__ == '__main__':
    main()
