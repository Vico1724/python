# 22. Nombre de triangles de la route physique et adhérence

Étude du 19 novembre 2026, en lecture seule, à la demande du directeur. Rien n'a été construit, installé ni modifié. La question : le très gros écart de nombre de triangles entre notre asphalte physique et celui de Munster peut-il expliquer le sous-virage ressenti ?

Repères utilisés dans cette note : **[lu]** dans les données ou le code du jeu ou d'acr-ref, **[mesuré]** calculé pour cette note, **[supposé]** déduit sans preuve.

## 22.1 Réponse courte

**C'est peu plausible.** Le nombre de triangles, en lui-même, ne devrait pas changer l'adhérence. Notre chaussée a environ 30 fois moins de triangles au mètre carré que celle de Munster, mais elle est **plus lisse** : elle a moins de plis, et des plis aussi faibles. Si la géométrie jouait, elle jouerait plutôt en notre faveur. De plus, le sous-virage a varié d'un build à l'autre alors que la route physique gardait exactement le même nombre de triangles.

Une seule particularité géométrique est propre à notre route : un **faîte le long de l'axe**. Le profil en travers n'a que trois points (bord, axe, bord). Son effet calculé est minime (§ 22.4).

Une expérience peu coûteuse permettrait de trancher (§ 22.6). Elle n'a pas été lancée.

## 22.2 Les chiffres

Sources : les maillages asphalte déjà extraits des BakedData (`Z:\acrxs\construction\phys_cmp\gc_tarmac.npz`, `munster_tarmac.npz`, du 17/11) et les relectures de nos builds. Le script de mesure a été lancé hors du projet, en lecture seule.

| | Notre route (`TSD+`, build 17 à 25) | Munster (`PM_SurfaceTarmacSmooth`) |
|---|---|---|
| Triangles d'asphalte | **32 398** [lu : `controle_grand_caunet.json`, identique dans l'extraction du 17/11 et le build du 18/11] | **3 208 746** [mesuré], dans 492 collisionneurs [lu, `docs/21`] |
| Sommets | 25 208 | 2 055 408 |
| Surface d'asphalte | 50 898 m² (route principale et annexes) | 163 914 m² (toutes les variantes et routes du niveau) |
| Densité | **0,64 triangle/m²** | **19,6 triangles/m²** (× 30) |
| Surface d'un triangle (médiane) | 1,61 m² | 0,051 m² |
| Longueur des arêtes | 1,0 m en long, environ 3,0 à 3,3 m en travers ; médiane 2,99 m, moyenne 2,48 m | médiane 0,33 m, moyenne 0,36 m (maillage d'environ 30 cm) |
| Triangles par mètre de route | **4** (une section par mètre, deux facettes de chaque côté de l'axe) | environ **86** (19,6/m² × 4,4 m de chaussée) (× 21) |
| Profil en travers | 3 points : bord, axe, bord [lu, `scripts/08_modele_3d.py`] | environ 14 points sur 4,4 m [mesuré, d'après les arêtes] |

Niveaux entiers [lu, `docs/21` et `acr-stage-anatomy.md`] : Munster porte 8,21 M de triangles physiques, Hafren South d'origine 4,77 M (dont 3,84 M en `GravelFine`, route et sol confondus), et notre build 759 734 (asphalte 32 398, bas-côtés `DBK+` 92 518, herbe `GRS+` 634 818). La route de Hafren South n'a pas été mesurée à part. Elle est en gravier, et notre build la remplace entièrement : elle ne compte pas dans la comparaison.

### Plis entre facettes voisines [mesuré]

Seules les facettes de roulement sont comptées (normale à moins de 18° de la verticale). Les bordures et les faces verticales de Munster sont donc exclues.

| | Nous | Munster |
|---|---|---|
| Angle entre facettes voisines, arêtes courtes, médiane / 90 % / 99 % | 0,63° / 2,1° / 4,5° (ce sont les arêtes de l'**axe**) | 0,11° / 0,75° / 3,0° |
| Angle, arêtes longues (en travers), médiane / 90 % / 99 % | 0,24° / 0,69° / 1,65° | 0,62° / 3,6° / 11° (rares : 8 850 arêtes) |
| Longueur de plis de plus de 0,5° par m² de chaussée | 0,51 m | 1,49 m |
| … de plus de 1° | 0,14 m | 0,63 m |
| … de plus de 2° | 0,03 m | 0,22 m |
| Rugosité (écart à la surface lissée sur 1 m) [lu, `docs/14` § 16.1] | 4 mm | 10 mm |

Lecture : Munster est découpé finement, mais il est plus **bosselé**. Il a trois à sept fois plus de plis par mètre carré, et une rugosité 2,5 fois plus forte. Notre route est faite de grandes facettes planes, avec un pli régulier, mais faible, sur l'axe.

## 22.3 Ce que le moteur fait de la géométrie

| Point | Ce qu'on sait | Statut |
|---|---|---|
| Moteur physique | **dmphysics de Kunos, pas Chaos.** La question « collision simple ou complexe » de Chaos ne se pose donc pas. | [lu, `acr-stage-anatomy.md` § 3] |
| Données de collision | `BakedMeshCollisionData` : positions, indices, une couleur par sommet, une matière par collisionneur. **Pas de normales stockées.** | [lu] |
| Normale de contact | Rien n'étant stocké, le moteur calcule les normales lui-même : très probablement la normale de la facette touchée, sans lissage entre facettes, comme dans Assetto Corsa. | [supposé] |
| Contact des roues | La télémétrie publie un point et une normale de contact par roue (`tyreContactPoint`, `tyreContactNormal`) : un contact par roue, sans doute un lancer de rayon. | [lu, `validation.md`, mise en page de la mémoire partagée] ; contact unique [supposé] |
| Matière physique | Une par collisionneur, la même que Munster. Aucune variation par triangle sur la chaussée (8 m² de gravier affleurant sur 50 800 m²). | [lu, `docs/14` § 16.1, `docs/18` § 18.2] |
| Couleurs physiques (débris) | Lues sommet par sommet, mais constantes (0,0,0,1) chez Munster comme chez nous. La densité de sommets n'y change donc rien. | [lu] |
| Micro-relief | La matière asphalte ajoute elle-même une ondulation simulée (`DebrisSinHeight` 2 mm, `DebrisSinLength` 3,5 m), quelle que soit la géométrie. | [lu, `docs/18` § 18.2] |
| Ligne idéale, gomme, billes | Calculées d'après la spline `IdealSpline`, pas d'après les triangles. | [lu, `docs/18` § 18.4] |
| `IrregularityHighGripLevel` Fast | Sens inconnu. Si l'« irrégularité » se mesure sur la géométrie, elle pénaliserait le Munster bosselé, pas notre route lisse. | [supposé] |
| Ornières (`RutMode` RaycastMod) | Déformation lue par rayon. Sans doute sans effet sur l'asphalte. | [supposé] |

## 22.4 Mécanismes possibles, chiffrés

1. **Inclinaison de la normale sur une facette.** Au faîte de l'axe (0,63° en médiane), la force d'appui penche d'au plus 1,1 % de la charge, et dans un sens opposé de chaque côté. En ligne droite, c'est symétrique. En virage, notre dévers est d'une seule pente (6,5 à 7 % vers l'intérieur) et le faîte disparaît. **Effet négligeable sur l'équilibre sous-virage/survirage** [mesuré pour les angles ; effet calculé].
2. **Chocs aux plis.** À 25 m/s, passer un pli de 0,24° en long donne un à-coup vertical de 0,1 m/s. Munster en donne plus, et de plus forts. Or les variations de charge font **perdre** de l'adhérence moyenne : un pneu est moins efficace quand sa charge fluctue. Notre route plus lisse devrait donc accrocher autant ou mieux [supposé, principe général des modèles de pneus].
3. **Marches entre triangles.** Notre maillage a 17 802 arêtes libres. Ce sont surtout les deux bords (environ 15 600) et les raccords des routes annexes. Le contrôle hors jeu d'acr-ref lance un rayon au moins tous les mètres sur l'axe, sans trou. Rien n'indique de marche sur la trajectoire [lu, `StageBuild.cs` ; mesuré].
4. **Lissage des normales.** Si le moteur lissait les normales entre facettes voisines, de grandes facettes donneraient une normale « en escalier » sur 3 m au lieu de 0,3 m. Avec des plis de 0,2 à 0,6°, l'écart resterait sous 1 % de la charge [supposé : le lissage lui-même n'est pas prouvé].
5. **Taille des triangles et recherche spatiale.** Nos plus longues arêtes font 10 m, celles de Munster jusqu'à 85 m. Le moteur gère donc de grands triangles sans difficulté [mesuré].
6. **Ce qui varierait avec le nombre de sommets** : seulement des données portées par les sommets. Elles sont constantes ici [lu].

## 22.5 Comparaison avec les essais

- **Le nombre de triangles n'a jamais changé** entre le build 17 (sous-virage face à Munster), le build 18 (« sous-vire toujours ») et le build 19 (« tenue de route un peu meilleure »). C'est 32 398 triangles d'asphalte, sur la même géométrie [lu : extraction du 17/11, `controle_grand_caunet.json` du 18/11, en-têtes de `choisir_decor.ps1`].
- L'amélioration du build 19 coïncide avec des changements **sans rapport avec la géométrie** (`docs/14` § 16.1) : ligne idéale calculée au lieu de l'axe, gomme comme Munster, humidité de base du niveau ramenée de 0,1 à 0. Les builds 20 à 23 ont ensuite élargi le couloir, renforcé la gomme et passé à la météo Alsace à 30 °C. Le niveau « Adhérence de départ » sur Optimale (+13 % par rapport à Green) reste le premier réglage à vérifier (`docs/18` § 18.3).
- Ce qui reste différent de Munster et peut **se ressentir** comme du sous-virage sans être un manque d'adhérence : une chaussée de 6,5 m au lieu de 4,4 m (on entre plus vite dans les virages), d'autres rayons et d'autres pentes, une trajectoire plus large, donc un appui différent. Le ressenti seul ne permet pas de séparer ces causes d'un vrai écart d'adhérence [supposé].

## 22.6 Expériences proposées (non lancées)

**A. Route densifiée, même surface (la plus probante).** On subdivise le ruban d'asphalte sans déplacer aucun point : chaque facette est découpée dans son propre plan. On vise le pas de Munster, environ 0,33 m en long et 14 points en travers, soit environ 600 000 à 900 000 triangles. La surface est géométriquement identique, seul le nombre de triangles change.
- Si le comportement change, le moteur dépend vraiment de la densité (échantillonnage, interpolation).
- Sinon, l'hypothèse est écartée.

Coût : une étape dans l'export de la route physique (`scripts/09_export_stage_ir.py`, primitive `TSD+`), puis une reconstruction de la route physique seule et un essai. Le décor ne change pas. Mesure à faire : mêmes virages, même voiture, même option « Adhérence de départ ».

**B. Variante « faîte adouci ».** Même densité que A, avec un profil en travers à 9 à 14 points qui arrondit l'axe en bombement continu. Elle isole le seul défaut géométrique propre à notre route. Elle n'est utile que si A montre un effet.

**C. Mesure plutôt que ressenti (recommandée en parallèle).** L'enregistreur `tools/stage-validate` d'acr-extrastages lit la télémétrie en lecture seule. Il enregistre :
- `surface_grip`, le niveau d'adhérence que le jeu applique ;
- les charges, angles de dérive et accélérations latérales ;
- les normales de contact par roue.

Deux passages, sur Munster et chez nous, dans des virages de rayon comparable, montreraient :
- si `surface_grip` diffère ;
- si l'accélération latérale maximale diffère vraiment ;
- si la normale de contact est bruitée aux facettes.

Il n'est pas compilé sur ce PC. Il faut Rust (cargo) et le dépôt `acr-rewind`, absents tous les deux, donc **l'accord du directeur avant toute installation**. Autre voie sans installation, à évaluer : un petit lecteur Python de la mémoire partagée `Local\acpmf_*`. Il faudrait connaître la disposition des pages, qui vient de `acr-rewind`.

**Mise à jour du 19/11, expérience C préparée.** Rust était déjà installé et `acr-rewind` déjà dans le cache de cargo. Il ne manquait que quelques bibliothèques, téléchargées depuis crates.io avec l'accord du directeur. L'enregistreur est compilé dans `Z:\acrxs\construction\telemetrie` (20 tests OK), le dépôt d'acr-extrastages n'est pas modifié. Le mode d'emploi et la comparaison sont dans `Z:\acrxs\construction\telemetrie\LISEZMOI.md` et `comparer_adherence.py`. L'essai en jeu reste à faire.

Ordre conseillé : C d'abord si l'installation est acceptée, car elle dit si l'écart est réel et d'où il vient. Ensuite A, si l'on veut écarter définitivement la piste des triangles.

## 22.7 Limites

- Les mesures de Munster portent sur tout son asphalte (toutes variantes, routes de village), pas sur la seule trajectoire.
- Le traitement exact du contact par dmphysics (un rayon ou plusieurs, normale de facette ou lissée) n'a pas été lu dans `acr.exe`. Il reste supposé.
- La route de Hafren South (gravier) n'a pas été mesurée à part.

## 22.8 Résultat de l'expérience C (19/11/2026, deux passages sur chaque spéciale)

Le directeur a roulé deux fois Munster (« Vallée de Munster Montée ») puis deux fois Le Grand Caunet (build 25), dans les mêmes conditions. Enregistrements et résultat complet : `Z:\acrxs\construction\telemetrie\` (`munster_1.csv`, `munster_2.csv`, `grand_caunet_1.csv`, `grand_caunet_2.csv`, `resultat_essais_1_et_2.txt`). `surface_grip` n'est pas publié par le jeu (toujours 0).

| | Munster 1 / 2 | Grand Caunet 1 / 2 |
|---|---|---|
| Accélération latérale p99, toutes vitesses (d'après la vitesse) | 1,42 / 1,44 g | 1,64 / 1,56 g |
| Variation de charge d'un échantillon au suivant, médiane | 7,2 à 7,8 % | 5,0 à 6,0 % |
| Saut p99 de la normale de contact | 0,019 à 0,035 | 0,006 à 0,018 |
| Dérive avant − arrière, 1,0 à 1,2 g | +1,92° / +2,25° | +2,76° / +3,08° |
| Dérive avant − arrière, 1,2 à 1,4 g | +2,44° / +2,81° | +3,59° / +3,74° |
| Dérive arrière, 1,0 à 1,2 g | 4,13° / 4,21° | 3,74° / 3,88° |
| Échantillons entre 1,0 et 1,4 g | 1 762 / 1 724 | 3 230 / 3 546 |

Lecture, confirmée par les deux passages :

- **L'adhérence n'est pas plus faible chez nous** : on tient au moins autant de g que sur Munster.
- **La géométrie de la route n'est pas en cause** : notre contact est plus calme (charges et normales moins bruitées). La piste des triangles est écartée ; l'expérience A n'est pas nécessaire.
- **Le sous-virage est réel** : à appui égal, l'écart avant − arrière est plus grand de 0,7 à 1,1° au-delà de 0,8 g. Il vient surtout de l'**arrière, qui dérive moins** (la voiture pivote moins), l'avant dérivant autant ou un peu plus.
- Notre spéciale passe **deux fois plus de temps en appui soutenu** (1,0 à 1,4 g) : longues courbes rapides, chaussée lisse et dévers vers l'intérieur. Un virage tenu longtemps, sans bosse ni freinage tardif pour déstabiliser l'arrière, sous-vire naturellement plus. C'est l'explication la plus probable [supposé] ; le pilotage sur une spéciale moins connue (moins de rotation à l'entrée) peut y contribuer.

## 22.9 Expérience A lancée (19/11/2026, 20 h 25)

À la demande du directeur, qui sent nettement la différence au volant (§ 22.8 : 20 à 30 % de braquage en plus à appui égal).

- **Maillage** : `Z:\acrxs\construction\essai_densifie\densifier.py` découpe chaque triangle de la chaussée (`TSD+`) en 5 × 5 triangles dans son propre plan. 32 398 → **809 950 triangles** (24 189 → 444 652 sommets) ; arêtes médianes 0,60 m (0,2 m en long, 0,6 m en travers ; Munster 0,33 m). Surface 50 898,122 m² avant et après ; écart des nouveaux sommets au plan d'origine : 0,06 mm au plus. `DBK+` et `GRS+` identiques à l'octet. Dossier d'échange modifié : `Z:\acrxs\construction\essai_densifie\ir` (celui du projet n'est pas touché).
- **Construction** : `4_construire.ps1 -Ir Z:\acrxs\construction\essai_densifie\ir` avec les options du build 25 ; contrôles hors jeu sans FAIL, copie ALL PASS ; BakedData relu : `PM_SurfaceTarmacSmooth` 809 950 triangles. Journal : `construire.log`.
- **Version** : `Z:\acrxs\unreal\dist\sol_jeu_densifie_A` = décor du build 25 + route densifiée + table commune du 19/11 à 13 h 12 (celle installée, avec La Sainte Baume). Installée jeu fermé. Le build 25 reste dans `sol_jeu` (sa table, du 18/11, n'a pas La Sainte Baume : pour y revenir, ne remettre que `zz_acrxs_grandcaunet_P.*`).
- **Mesure à faire** : un ou deux passages au Grand Caunet avec l'enregistreur (`grand_caunet_A_1.csv`), même voiture et mêmes réglages, puis comparaison avec `grand_caunet_1/2` et `munster_1/2` (braquage et dérive avant − arrière à appui égal).

## 22.10 Résultat de l'expérience A (19/11/2026, un passage)

Le directeur a roulé la route densifiée (`grand_caunet_A_1.csv`) ; impression d'un peu plus d'adhérence, « peut-être un effet placebo ».

| | GC 1 / 2 (32 398 triangles) | GC A (809 950 triangles) | Munster 1 / 2 |
|---|---|---|---|
| Vitesse moyenne sur l'enregistrement | 89,7 / 96,6 km/h | 96,2 km/h | 92,9 / 98,8 km/h |
| Accélération latérale p99 (d'après acc_g_x), 100-130 km/h | 1,60 / 1,55 g | 1,54 g | 1,65 / 1,54 g |
| Braquage, 1,0-1,2 g | 0,194 / 0,209 | 0,231 | 0,155 / 0,182 |
| Braquage, 1,2-1,4 g | 0,235 / 0,240 | 0,241 | 0,196 / 0,197 |
| Dérive avant − arrière, 1,0-1,2 g | +2,76° / +3,08° | +3,57° | +1,92° / +2,25° |
| Dérive avant − arrière, 1,2-1,4 g | +3,59° / +3,74° | +3,95° | +2,44° / +2,81° |

**Lecture** : aucun gain mesuré. Même vitesse moyenne qu'au passage 2, même adhérence maximale, et un équilibre égal ou un peu plus sous-vireur (l'écart reste de l'ordre de la dispersion entre deux passages). Découper la chaussée 25 fois plus fin ne rapproche pas la voiture de Munster : **le nombre de triangles n'est pas la cause du sous-virage** (un seul passage ; un second confirmerait). La cause est à chercher dans le tracé et le profil de la route (courbes longues en appui soutenu, dévers, largeur), pas dans le maillage.

## 22.11 Expérience A au pas de Munster (19/11/2026, `sol_jeu_densifie_A9`, un passage)

Chaussée découpée en 9 × 9 dans le plan de chaque triangle : 2 624 238 triangles, arêtes médianes 0,33 m (celles de Munster), forme identique. Le directeur ne sent pas de différence nette.

| | GC 1 / 2 (32 398) | GC A (809 950) | GC A9 (2 624 238) | Munster 1 / 2 |
|---|---|---|---|---|
| Vitesse moyenne | 89,7 / 96,6 km/h | 96,2 km/h | 97,9 km/h | 92,9 / 98,8 km/h |
| Accélération latérale p99 (acc_g_x), 100-130 km/h | 1,60 / 1,55 g | 1,54 g | 1,56 g | 1,65 / 1,54 g |
| Braquage, 1,0-1,2 g | 0,194 / 0,209 | 0,231 | 0,220 | 0,155 / 0,182 |
| Braquage, 1,2-1,4 g | 0,235 / 0,240 | 0,241 | 0,242 | 0,196 / 0,197 |
| Dérive avant − arrière, 1,0-1,2 g | +2,76° / +3,08° | +3,57° | +3,38° | +1,92° / +2,25° |
| Dérive avant − arrière, 1,2-1,4 g | +3,59° / +3,74° | +3,95° | +3,84° | +2,44° / +2,81° |

**Conclusion** : de 32 000 à 2,6 millions de triangles, rien ne bouge au-delà de la dispersion entre passages, et l'écart avec Munster reste entier. **Le nombre de triangles est écarté.** Le sous-virage tient au tracé et au profil de la route (courbes longues en appui soutenu, dévers, largeur, profil en travers à 3 points), pas à la finesse du maillage.
