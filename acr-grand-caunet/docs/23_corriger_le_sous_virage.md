# 23. Corriger le sous-virage : diagnostic approfondi et plan

Étude du 19 novembre 2026, à la demande du directeur (« réfléchir longuement à comment corriger ce manque de grip »), après les expériences de `docs/22` qui ont écarté le nombre de triangles. Rien n'a été changé dans le jeu ni dans le projet ; seul un enregistreur de télémétrie complété a été compilé à part (§ 23.5).

Données : 6 passages enregistrés le 19/11 (`Z:\acrxs\construction\telemetrie\`) : Munster montée × 2, Grand Caunet build 25 × 2, route densifiée × 2 (même forme, comptés avec le build 25 quand c'est utile). Scripts d'analyse : dossier de travail de la session (`scratchpad\grip\`), lecture seule des CSV.

## 23.1 Ce que les mesures établissent

> **Lecture corrigée le 20/11 (§ 23.12).** Les comparaisons « dérive à adhérence égale » de ce paragraphe et des suivants surestiment l'écart de l'avant : à dérive égale, les pneus avant donnent la même adhérence sur les trois spéciales. Ce qui diffère, c'est le temps que l'avant passe sur le plateau de sa courbe (au-delà de 7°). Le braquage plus fort, lui, est bien réel.

**Méthode.** Comparer « à g égal » ne suffit pas : notre `acc_g_x` est l'accélération **cinématique** (vérifié : coefficient 0,98 à 1,01 sur l'accélération de la trajectoire, aucun terme de dévers). Or nos virages sont relevés de 5 à 7 % vers l'intérieur (mesuré sous les roues, d'après les points de contact), contre 1 à 3 % à Munster : à `acc_g_x` égal, nos pneus fournissent donc 4 à 6 % de force latérale en moins. La bonne mesure est l'**adhérence utilisée par essieu** : force latérale des pneus (m·g·(acc_g_x − sin dévers), répartie 47/53) divisée par la charge verticale de l'essieu (télémétrie), en virage établi (accélération de lacet faible), puis la dérive nécessaire pour l'obtenir.

| Constat | Munster | Grand Caunet | Lecture |
|---|---|---|---|
| Adhérence maximale utilisée (p99) | 1,27 | 1,30 (build 25), 1,23 (densifiée) | **même adhérence maximale** |
| Pneus **arrière** : dérive pour 0,65-0,80 / 0,80-0,95 / 0,95-1,10 d'adhérence, sur la ligne | 1,96° / 2,56° / 3,62° | 1,81° / 2,71° / 3,84° | **identiques** |
| Pneus **avant** : idem | 3,36° / 4,82° / 7,00° | 4,70° / 6,73° / 8,11° | **+40 % de dérive à l'avant** |
| Braquage à même vitesse (110 km/h) et même adhérence avant (0,80-0,95) | 0,151 | 0,229 | +50 % de braquage |
| Dérive avant (0,80-0,95) selon la vitesse : 60-90 / 90-110 / 110-130 / > 130 km/h | 7,2° / 4,6° / 4,8° / 4,5° | 7,3° / 7,4° / 7,3° / 5,9° | l'écart naît **au-dessus de 90 km/h** |
| Temps au-delà de 0,9 g | 7 % du parcours, appuis de 0,5 s (max 1,8 s) | **30 à 35 %**, appuis de 0,8 à 1,1 s (max 4,3 s) | nos courbes rapides sont longues |
| Travail de glissement des pneus avant (puissance filtrée sur 10 s, médiane) | 6,8 kW | 14,0 kW | l'avant travaille **deux fois plus** |
| Dérive avant (0,80-0,95) selon l'avancement : 1er / 2e / 3e tiers | 4,3° / 4,9° / 5,6° | 6,3° / 6,8° / 7,9° | elle **monte au fil de la spéciale**, partout |
| Dérive avant selon le temps passé dans l'appui : < 0,5 s / 0,5-1 s / 1-2 s | 4,7° / 5,9° / 5,4° | 6,1° / 7,4° / 8,0° | elle monte dans les appuis longs |
| Écart à la ligne idéale du niveau (médiane ; > 1,5 m) | 0,5 m ; 5 % du temps | 0,7 m ; **16 %** du temps | on roule plus souvent hors de notre ligne |
| Dérive avant (0,75-0,90) selon la position par rapport à notre ligne : extérieur 1,5-2,5 m / sur la ligne / intérieur 1,5-2,5 m | — | 7,97° / 6,72° / 5,90° | **aucune perte côté intérieur** : le couloir couvre bien toute la chaussée (build 20) ; la dérive plus forte côté extérieur est l'effet du sous-virage, qui pousse la voiture au large, pas sa cause |
| Transfert de charge latéral avant (0,80-0,95) | 0,53 | 0,57 | un peu plus fort, mais l'écart avant existe à transfert égal |
| Butées de suspension, vrillage de la route sous la voiture | rares ; vrillage p90 2 à 3 % | plus rares ; vrillage p90 1 % | **rien contre nous** : notre route est plus régulière |
| Glissement longitudinal (quatre roues motrices, mêmes valeurs av/ar) | 0,028-0,037 | 0,032-0,045 | voisin |

**Conclusion des mesures.** Ce n'est pas un manque d'adhérence général : l'arrière et l'adhérence maximale sont ceux de Munster. C'est un **affaiblissement des seuls pneus avant**, au-dessus de 90 km/h, qui grandit avec la durée des appuis et au fil de la spéciale, sur une spéciale où l'avant travaille deux fois plus qu'à Munster. Le directeur le ressent justement au volant (+50 % de braquage à conditions égales).

## 23.2 Les causes possibles, classées

1. **Échauffement des pneus avant** — *mesuré le 20/11 (§ 23.6) : l'avant chauffe bien plus vite chez nous, mais à température égale l'écart demeure ; c'est un symptôme qui aggrave, pas la cause principale.* Hypothèse de départ : Tout concorde : l'écart touche l'essieu qui glisse le plus, grandit dans les appuis longs et au fil de la spéciale, apparaît dans les courbes rapides (les longues), et notre spéciale fait travailler l'avant deux fois plus. Un pneu trop chaud (ou trop gonflé par la chaleur) perd de la rigidité de dérive et de l'adhérence. Il manque la mesure directe : la télémétrie enregistrée ne contenait pas les températures (§ 23.5).
2. ~~Sortie de la ligne idéale~~ **écartée** (remarque du directeur : « la piste idéale s'étendait sur toute la route »). Le couloir de notre ligne couvre toute la chaussée depuis le build 20 (1,5 à 6 m de chaque côté, 6,56 m au total en médiane). La mesure le confirme : à 1,5-2,5 m **à l'intérieur** de la ligne, la dérive avant est égale ou plus faible que sur la ligne. La dérive plus forte à l'extérieur vient de ce que la voiture qui sous-vire s'élargit : c'est la conséquence, pas la cause.
3. **Le tracé lui-même (certain, c'est le terrain).** Longues courbes rapides, chaussée large et dévers de 5 à 7 % : on y tient l'appui longtemps et vite. Ce n'est pas un défaut si c'est la vraie route ; c'est ce qui révèle (1).
4. Écartés par les mesures : nombre de triangles (`docs/22`), rugosité, vrillage, butées, débris (couleurs physiques identiques), matière (`PM_SurfaceTarmacSmooth` comme Munster), température de référence (30 °C comme Munster), gomme de la ligne (la nôtre est plus forte : 0,5 à 1 contre 0,2).

## 23.3 Les corrections possibles

| Correction | Côté | Effet attendu | Coût | Fidélité au réel |
|---|---|---|---|---|
| ~~A. Ligne idéale tirée des passages réels~~ | — | **sans objet** : le couloir couvre déjà toute la chaussée et la mesure ne montre aucune perte en dehors de la ligne (§ 23.2, point 2) | — | — |
| **B. Réglage de la voiture** pour les courbes rapides : pressions avant plus basses à froid, gomme plus dure si l'avant chauffe, barre antiroulis avant plus souple / arrière plus ferme, un peu plus de carrossage négatif à l'avant | joueur (menu Réglages) | rééquilibre la voiture, comme le font les équipages pour une spéciale rapide | nul pour le mod | totale |
| **C. Conditions plus fraîches** si l'échauffement est confirmé : heure de départ plus fraîche, ou température de référence plus basse que 30 °C (Sainte-Baume à 700 m : 15 à 25 °C la plupart de l'année) | mod (table) ou menu | pneus moins chauds | faible | à choisir selon la saison voulue |
| D. Vérifier la géométrie des grandes courbes (rayons et dévers) contre le relevé laser et la vidéo de reconnaissance | mod | si le lissage a allongé ou adouci des courbes, la vraie route est plus variée et moins éprouvante pour l'avant | moyen | meilleure |
| E. Augmenter l'adhérence de la chaussée (autre matière, gomme plus forte) | mod | masque le symptôme ; ne corrige pas l'équilibre | faible | **non** : à éviter |

## 23.4 Plan proposé

1. **Mesure des pneus** (décisive pour la cause 1) : un passage à Munster et un au Grand Caunet (build 25 installé), avec l'enregistreur complété. Il note les températures des pneus (cœur, intérieur/milieu/extérieur), les pressions, le carrossage, l'usure, et les températures de l'air et de la route. On saura si l'avant chauffe plus chez nous, et si les deux essais ont été faits dans les mêmes conditions.
2. ~~Correction A~~ : abandonnée (§ 23.2, point 2).
3. Selon les températures : **B** (réglage conseillé, à écrire dans la note de la spéciale) et/ou **C**.
4. **D** plus tard, si l'écart reste net.

## 23.5 Enregistreur complété

`Z:\acrxs\construction\telemetrie\enregistreur_pneus\target\release\stage-validate.exe` : copie de `tools\stage-validate` d'acr-extrastages (le dépôt partagé n'est pas modifié), avec 30 colonnes de plus lues dans la page physique de la mémoire partagée : `tyre_core_*`, `tyre_i_*`, `tyre_m_*`, `tyre_o_*` (températures), `press_*`, `camber_*`, `wear_*`, `air_temp`, `road_temp`. Lecture seule, comme l'original ; compilé hors ligne, 20 tests passent. Si le jeu ne publie pas une valeur, la colonne restera à 0 (le fichier `.meta.json` le dit).

## 23.6 Résultat de la mesure des pneus (nuit du 19 au 20/11/2026, un passage de chaque)

Fichiers : `munster_pneus_1.csv`, `grand_caunet_pneus_1.csv`. Le jeu publie la température à cœur des pneus (en kelvins), les pressions (en psi), et les températures de l'air et de la route ; il ne publie **pas** les températures de surface (intérieur / milieu / extérieur), le carrossage ni l'usure (colonnes à 0).

| | Munster | Grand Caunet |
|---|---|---|
| Air / route | 9,8 °C / 9,9 °C | 12,8 °C / 12,8 °C |
| Pneus au départ, pression à froid av / ar | 13 °C, 26 / 27 psi | 13 °C, 26 / 27 psi (même réglage) |
| Cœur des pneus avant à mi-parcours / à l'arrivée | 49 °C (183 s) / 69 °C (366 s) | 48 °C (119 s) / 72 °C (237 s) |
| Écart de température avant − arrière (après 30 % du parcours) | +7 °C | **+13,5 °C** |
| Pression avant à l'arrivée | 30,3 psi | 30,0 psi |

**Lecture.**
- Les deux essais ont été roulés au frais (10 à 13 °C), dans des conditions voisines. Les pneus partent froids et chauffent tout le long : 70 °C à l'avant à l'arrivée sur les deux spéciales.
- Chez nous, l'avant chauffe **une fois et demie plus vite** (même température en 237 s qu'en 366 s à Munster), et l'écart avec l'arrière est deux fois plus grand : c'est la trace directe d'un avant qui travaille plus.
- **Mais la chaleur n'est pas la cause principale.** À adhérence utilisée égale ET à température avant égale (cases de 0,05 × 10 °C), l'avant extérieur dérive encore de +0,7° en moyenne de plus chez nous (66 % des cases), l'arrière de +0,2° seulement. L'hypothèse 1 du § 23.2 devient un **symptôme qui aggrave** l'écart au fil de la spéciale, pas son origine.
- **Où est l'écart ?** Roue par roue, c'est l'avant extérieur (celui qui porte). Le long de la spéciale (5 passages réunis), l'excès est faible ou nul jusqu'au PK 2 500, puis de +1 à +1,8° jusqu'à l'arrivée. Cette seconde partie est aussi celle où les pneus sont chauds et où la route monte (+2 à +5 %) : avec ces données, on ne peut pas séparer chaleur, pente et tracé.
- Écartés au passage : les charges (à appui égal, charges par essieu et répartition identiques à Munster), le transfert de charge, le freinage.

**Où en est le diagnostic.** La voiture n'est pas « cassée » chez nous : arrière, adhérence maximale et charges sont ceux de Munster. Le Grand Caunet fait travailler l'avant beaucoup plus (longues courbes rapides en appui soutenu), l'avant chauffe plus vite, et il reste un petit écart propre à l'avant (+0,5 à +1°) que les données ne permettent pas d'attribuer avec certitude.

## 23.7 Suite proposée

1. **Essai de réglage** (le plus parlant, sans rien toucher au mod) : un passage au Grand Caunet avec un avant moins sollicité, par exemple pressions avant à froid −2 psi (24 au lieu de 26), barre antiroulis avant plus souple, arrière un peu plus ferme ; même enregistreur. Si le braquage et la dérive avant reviennent près de Munster, le remède est un réglage de voiture adapté aux spéciales rapides, comme pour une vraie équipe.
2. **Côté mod**, vérifier la géométrie de la seconde partie (PK 2 500 à l'arrivée), où l'écart se concentre : dévers (souvent 6 à 9 % sous les roues), profil en long et rayons, contre le relevé laser et la vidéo de reconnaissance.

## 23.8 Résultat de l'essai de réglage (20/11/2026, `grand_caunet_reglage_1.csv`)

Réglage : pneus avant 24 psi à froid (au lieu de 26), antiroulis avant 2 crans plus souple, arrière 1 cran plus ferme. Le réglage a bien été pris : pression de départ 24,0 psi, pression avant à l'arrivée 27,7 psi (au lieu de 30,0) ; transfert de charge latéral avant à 1,0-1,2 g ramené de 0,573 à 0,511 (Munster 0,535), arrière porté de 0,663 à 0,699.

| | Munster | GC réglage d'origine | GC réglage d'essai |
|---|---|---|---|
| Braquage, 90-130 km/h, 0,8-1,2 g | 0,149 | 0,216 | 0,225 |
| Dérive avant ext., adhérence 0,80-0,95 | 5,96° | 7,20° | 6,95° |
| Dérive arrière ext., adhérence 0,80-0,95 | 2,83° | 2,73° | 2,71° |
| Équilibre av − ar à 1,0-1,2 g | +2,38° | +3,69° | +3,66° |
| Cœur des pneus avant à l'arrivée | 69 °C | 72 °C | 74 °C |

**Lecture : le réglage ne change rien au sous-virage**, alors qu'il a bien déplacé le transfert de charge et la pression. Le passage de contrôle `grand_caunet_2.csv` (réglage d'origine, la veille) redonne les mêmes chiffres que `grand_caunet_pneus_1.csv` : la mesure est reproductible.

Autres vérifications du 20/11 : les roues roulent sur l'enrobé 97 à 99 % du temps en appui (accotement 1 à 3 %, surtout la roue avant intérieure) ; le sol sous l'avant extérieur et l'arrière extérieur a la même inclinaison (4,0°). Ni le bord de chaussée ni le profil sous les roues n'expliquent un écart propre à l'avant.

**Bilan provisoire.** L'écart avant ne dépend ni du transfert de charge, ni de la pression, ni de la température, ni du bord. Il dépend de la spéciale (absent sous 80 km/h, faible sur les 2,5 premiers kilomètres, net ensuite). Deux lectures restent possibles :
- **c'est le comportement normal de cette voiture dans ce type de virage** (longues courbes rapides en appui soutenu), et Munster, toute en montée à 8 %, avec des appuis courts, est une référence qui ne s'y prête pas ;
- ou un effet du jeu propre à notre route, non encore identifié.

**Expérience de contrôle proposée** : rouler avec l'enregistreur une autre spéciale asphalte d'origine du jeu qui a des courbes rapides (par exemple Munster en descente, ou une spéciale rapide de Saverne ou de Bollène). Si la voiture y montre le même écart avant dans les longues courbes rapides, c'est son comportement normal, et rien n'est à corriger dans le mod. Si elle s'y comporte comme à Munster montée, l'effet est propre à notre route et on cherche dans la géométrie (§ 23.7, point 2).

## 23.9 Expérience de contrôle : La Traversée de la Mossig (20/11/2026, `controle_La_traversée_de_la_mossig_1.csv`)

Spéciale asphalte d'origine du jeu (Alsace), réglage d'origine (26 psi), air 17 °C.

| | Munster montée | Mossig | Grand Caunet |
|---|---|---|---|
| Braquage, 90-130 km/h, 0,8-1,2 g | 0,149 | **0,153** | 0,216 |
| Dérive avant ext., adhérence 0,65-0,80 / 0,80-0,95 | 3,93° / 5,96° | **3,70° / 5,82°** | 4,71° / 7,20° |
| Dérive arrière ext., adhérence 0,80-0,95 | 2,83° | 2,64° | 2,73° |
| Équilibre av − ar à 1,0-1,2 g | +2,38° | **+2,60°** | +3,69° |
| Pente médiane ; dévers en appui | +7,9 % ; +1,9 % | −2,2 % ; +4,6 % | −0,8 % ; +6,1 % |
| Temps au-delà de 0,9 g ; appuis médians | 9 % ; 0,5 s | 13 % ; 0,5 s | **36 % ; 1,0 s** |
| Cœur des pneus avant à l'arrivée | 69 °C (366 s) | 55 °C (195 s) | 72 °C (237 s) |

**Lecture : sur une autre spéciale du jeu, la voiture se comporte comme à Munster.** L'écart est propre au Grand Caunet.

Autres vérifications du 20/11 :
- **Activité au volant** en appui : plus faible chez nous (0,14 /s) qu'à Munster (0,30) et à la Mossig (0,23). Notre courbure n'est pas irrégulière ; nos virages sont au contraire longs et réguliers.
- **Vent** (le cap change d'une spéciale à l'autre) : à zone de la spéciale égale, l'écart ne dépend pas du cap. Piste écartée (les données de vent ne sont pas enregistrées, mais l'effet attendu n'apparaît pas).
- L'écart dépend de la **zone** : faible jusqu'au PK 2 500, de +0,7 à +1,9° ensuite, quel que soit le cap.

**Lecture d'ensemble, la plus cohérente avec toutes les mesures : l'échauffement de la surface des pneus avant.** Le jeu ne publie que la température à cœur, qui suit avec retard. Dans un appui long, la surface du pneu chauffe en quelques secondes, bien plus que le cœur : à cœur égal, un pneu qui sort d'une longue courbe a une surface plus chaude qu'un pneu qui sort d'un virage court. Cela explique, ensemble :
- l'écart qui grandit pendant l'appui (dérive avant de 6,1° à 8,0° entre 0,5 et 2 s d'appui) et au fil de la spéciale ;
- l'avant qui chauffe une fois et demie plus vite que chez Munster, et l'écart de température avant − arrière doublé ;
- l'écart restant à température à cœur égale (+0,7°) ;
- l'échec du réglage d'essai (pression plus basse : avant encore plus chaud à l'arrivée, 74 °C) ;
- la Mossig et Munster, aux appuis courts (0,5 s), sans écart.

Ce n'est pas prouvé (pas de température de surface publiée), mais une expérience simple peut le confirmer (§ 23.10).

## 23.10 Suite proposée

1. **Essai de gomme** (le plus parlant) : un passage au Grand Caunet avec une gomme plus dure (Hard, ou Medium si la gomme habituelle est Soft), réglage d'origine pour le reste. Une gomme plus dure supporte mieux la chaleur : si le braquage et la dérive avant se rapprochent de Munster, l'échauffement de surface est confirmé. Le remède sera alors un **choix de gomme et de réglage** adapté à une spéciale rapide, comme en vrai.
2. **Côté mod**, en parallèle : vérifier que notre route n'est pas **plus coulée qu'en vrai**. 36 % du temps au-delà de 0,9 g, c'est trois à quatre fois plus qu'à Munster et à la Mossig. Il faut comparer les rayons des grandes courbes de la seconde moitié et le dévers (6,1 % en médiane en appui, souvent 7 à 9 %) au relevé laser brut et à la vidéo de reconnaissance. Si le lissage a allongé les courbes ou si le dévers est surestimé, c'est notre route qui chauffe trop l'avant, et c'est à corriger.

## 23.11 Essai de gomme des pneus (20/11/2026, `grand_caunet_gomme_1.csv`) et piste de la gomme de la ligne idéale

**Gomme des pneus Medium** (déclarée par le directeur ; pressions de départ 25 psi aux quatre roues) : braquage 0,214 (au lieu de 0,216), dérive avant extérieure 4,07° / 7,38° / 8,31° selon l'adhérence (au lieu de 4,71° / 7,20° / 8,07°), arrière un peu plus forte, équilibre +3,43° (au lieu de +3,69°). **Pas d'effet net** : l'échauffement de surface (§ 23.9) n'est pas confirmé.

**Nouvelle piste, la plus nette jusqu'ici : la gomme posée sur notre ligne idéale** (`SkidIntensity`). Sur 7 passages (18 500 échantillons), l'excès de dérive avant extérieur (par rapport à Munster, à adhérence égale) suit la gomme de la ligne à l'endroit où l'on roule :

| Gomme de la ligne | 0,55-0,65 | 0,65-0,75 | 0,75-0,85 | > 0,85 |
|---|---|---|---|---|
| Excès, tous virages | −0,2° | +0,8° | +1,5° | +2,8° |
| à 110-130 km/h | 0,0° | +0,9° | +2,2° | — |
| à 130-250 km/h | −0,4° | +0,8° | +2,0° | — |
| rayon 90-130 m | +0,4° | +0,6° | +1,6° | — |

L'effet tient à vitesse égale et, en partie, à rayon égal (la gomme étant calculée d'après le rayon, les deux ne se séparent pas complètement). Munster porte une gomme de 0,2 en médiane ; nous, depuis le build 20, 0,5 à 1 (« route très roulée »), au lieu de 0,24 au build 19 — le build 19 est celui que le directeur avait trouvé « un peu mieux ». Le sens exact de `SkidIntensity` dans le moteur n'est pas lisible (gomme sur la trajectoire, billes ramassées par les pneus qui glissent : `MarblesPickupAccumulationSpeed`, `MarblesMuK`) ; un pneu qui glisse plus, l'avant chez nous, en serait plus pénalisé, ce qui expliquerait un effet propre à l'avant, croissant au fil de la spéciale, et insensible au réglage et à la gomme des pneus.

**Expérience préparée** : `Z:\acrxs\construction\essai_gomme_ligne\ir` = dossier d'échange du build 25 avec la seule gomme de la ligne transposée sur celle de Munster et de Hafren (médiane 0,24, de 0,17 à 0,60 ; script `gomme_munster.py`, contrôle : rien d'autre ne change). À construire (route physique seule) et à rouler avec l'enregistreur.

**Construite et installée le 20/11/2026 à 1 h 12** (jeu fermé) : `Z:\acrxs\unreal\dist\sol_jeu_gomme_munster` = décor du build 25 + route physique reconstruite depuis `essai_gomme_ligne\ir` + table commune du 19/11 (avec La Sainte Baume). Contrôles hors jeu sans FAIL, copie ALL PASS ; le rapport de construction confirme la gomme écrite dans le niveau : « skid 0.17-0.6 » (build 25 : 0.54-0.93). Le build 25 reste dans `sol_jeu` (pour y revenir : ne remettre que `zz_acrxs_grandcaunet_P.*`, la table de `sol_jeu` n'a pas La Sainte Baume). Essai : `Z:\acrxs\construction\telemetrie\essai_ligne.ps1` (réglage et gomme de pneus habituels), comparaison automatique au passage `grand_caunet_pneus_1.csv`.

## 23.12 Essai « gomme de la ligne comme Munster » (20/11/2026, `grand_caunet_ligne_1.csv`) et lecture corrigée

| | Munster | GC build 25 | GC gomme Medium | GC gomme de ligne Munster |
|---|---|---|---|---|
| Braquage, 90-130 km/h, 0,8-1,2 g | 0,149 | 0,216 | 0,214 | **0,216** |
| Dérive avant ext., adhérence 0,80-0,95 | 5,96° | 7,20° | 7,38° | 6,94° |
| Dérive arrière ext., adhérence 0,80-0,95 | 2,83° | 2,73° | 3,01° | 2,48° |
| Équilibre av − ar à 1,0-1,2 g | +2,38° | +3,69° | +3,43° | **+3,65°** |

**La gomme de la ligne n'est pas la cause** : l'équilibre et le braquage ne bougent pas. Les deux essieux dérivent environ 0,25° de moins (un peu plus d'adhérence partout, ou l'écart d'un passage à l'autre). La corrélation du § 23.11 venait du rayon, d'après lequel notre gomme est calculée.

**Lecture corrigée de tout le § 23 : les pneus avant ne sont pas plus faibles chez nous.** En mesurant l'adhérence obtenue **à dérive égale** (et non l'inverse), les courbes des pneus sont les mêmes sur les trois spéciales, à l'avant comme à l'arrière :

| Dérive avant ext. | 2-3° | 3-4° | 4-5° | 6-7° | 7-8° | 9-11° |
|---|---|---|---|---|---|---|
| Adhérence avant, Munster | 0,589 | 0,720 | 0,801 | 0,898 | 0,959 | 0,973 |
| Mossig | 0,580 | 0,731 | 0,813 | 0,897 | 0,938 | 0,958 |
| Grand Caunet | 0,605 | 0,727 | 0,816 | 0,916 | 0,956 | 0,989 |
| **Part du temps en appui entre 6 et 9°** | Munster 16 % | Mossig 19 % | **GC 45 %** | | | |

La courbe du pneu avant **plafonne dès 7° environ** (0,95 à 0,99) : au-delà, braquer plus ne donne plus d'adhérence. Au Grand Caunet, l'avant passe presque la moitié des appuis sur ce plateau, contre un sixième à Munster. C'est exactement la sensation de sous-virage : on tourne le volant, il ne se passe plus rien. L'arrière, lui, a encore de la marge (son adhérence continue de monter jusqu'à 1,3).

L'« excès de dérive à adhérence égale » des paragraphes précédents était un **artefact de mesure** : sur le plateau, une même adhérence correspond à toute une plage de dérives, et la médiane suit simplement le temps passé sur le plateau.

**Conclusion.** Même voiture, mêmes pneus, même adhérence partout. Cette voiture sature de l'avant vers 1,1 à 1,2 g, comme toute voiture réglée sous-vireuse. Le Grand Caunet la tient à cette limite beaucoup plus longtemps que les spéciales du jeu : 36 % du temps au-delà de 0,9 g, en appuis d'une seconde, contre 9 à 13 % en appuis d'une demi-seconde. Le sous-virage ressenti vient donc du **tracé**, pas de l'adhérence. Reste une seule question : **notre tracé est-il fidèle à la vraie route ?** Courbes trop régulières ou trop longues après lissage, ou dévers trop fort (6 à 9 % en appui) qui fait passer plus vite. Si oui, le comportement est réaliste ; sinon, c'est la géométrie qu'il faut corriger (§ 23.10, point 2).

## 23.13 Fidélité du tracé (20/11/2026)

**Tracé en plan.** Déjà contrôlé par la chaîne du projet (`data/processed/regularisation_chaussee.json`, `comparaison_video.json`) : l'axe et les bords viennent du relevé laser (LiDAR HD) et de l'orthophoto, mètre par mètre ; le lissage déplace l'axe de 3 cm en moyenne (36 cm au plus), garde le rayon au sommet de chaque virage à 1,1 % près en médiane (6,8 % au plus), le même enchaînement et les mêmes angles ; les 52 virages du tracé sont retrouvés dans les trois vidéos embarquées (M3 2023, VMRS 2025, Clio Rally5 2025), aucun suspect. Largeur médiane 6,5 m, mesurée. **Le tracé n'a pas été adouci.**

**Dévers.** Comparé à trois sources (zone de l'ES, signé : > 0 = intérieur du virage plus bas) :

| Rayon de l'axe | Laser brut (`chaussee_precise_brut`) | Notre route physique (`chaussee_precise`) | Remesure indépendante dans le MNT LiDAR |
|---|---|---|---|
| < 40 m | +7,0 % [p10 +4,3 ; p90 +9,8] | +7,1 % | +7,8 % |
| 40-60 m | +6,6 % | +6,6 % | +7,0 % |
| 60-100 m | +5,8 % | +5,8 % | +6,0 % |
| 100-150 m | +4,9 % | +5,0 % | +5,2 % |
| 150-300 m | +3,3 % | +3,3 % | +3,4 % |
| > 300 m | +0,5 % | +0,6 % | +0,5 % |

Notre route porte le dévers mesuré (écart médian 0,01 point, p90 0,55 point) ; la remesure directe dans le MNT (profil tous les 25 cm entre les bords, 40 cm écartés à chaque bord) confirme (écart médian +0,14 point). La gradation (7 % en épingle, 5 à 6 % à 60-150 m, 2,5 à 3 % au-delà) est celle d'une route départementale bien construite. La seconde moitié n'est pas plus relevée que la première (5,8 % contre 6,3 % dans les virages de moins de 150 m). **Le dévers est fidèle.**

**Vitesse d'une vraie voiture de course.** La BMW M3 E30 de la vidéo de 2023 (vitesse de course, calée sur des repères à ±15 m, `releve_video.json` → v5) roule à **113 km/h de moyenne** du départ au PK 6 495 ; nos passages en jeu font 99 km/h sur la même distance. Les vitesses par tronçon de la vidéo sont trop incertaines pour une comparaison fine (repères espacés, interpolation linéaire), mais l'ordre de grandeur est clair : **la vraie route est au moins aussi rapide que la nôtre en jeu**.

**Conclusion du § 23.** Rien n'est faux dans notre spéciale : route physique (maillage, matière, gomme de la ligne), tracé et dévers sont fidèles, et les pneus se comportent comme sur les spéciales du jeu. Le Grand Caunet est une route rapide et coulée, à longues courbes relevées, où cette voiture — limitée par l'avant, dont l'adhérence plafonne vers 7° de dérive alors que l'arrière en a encore — reste longtemps à sa limite. Munster et la Mossig, aux appuis courts, ne la mettent pas dans cette situation. **Le sous-virage ressenti est le comportement réaliste de cette voiture sur cette route.**

Ce qui reste possible :
- **côté pilotage et réglage** (comme pour une vraie équipe sur une spéciale rapide) : moins de braquage dès que l'avant atteint sa limite (au-delà, il ne donne plus rien), faire pivoter la voiture à l'entrée (frein tenu, lever de pied), et un réglage qui donne plus de capacité à l'avant ou plus de rotation (carrossage avant, répartition du couple vers l'arrière, différentiels) — le réglage essayé (pression, antiroulis) ne suffisait pas ;
- **côté mod**, rien à corriger pour la fidélité. Seule décision ouverte : garder la gomme de ligne « route très roulée » du build 20 ou prendre celle de Munster et Hafren (`sol_jeu_gomme_munster`, installée), qui est la convention des spéciales du jeu et a donné un peu moins de dérive aux deux essieux. S'écarter du réel (moins de dévers, matière plus adhérente) masquerait le comportement sans le corriger, et n'est pas recommandé.

## 23.14 Décision du 20/11/2026 : gomme de Munster par défaut

Décision du directeur : la gomme de la ligne idéale de Munster et de Hafren Sud devient le réglage par défaut du projet.
- `scripts/09_export_stage_ir.py`, `IDEALE["gomme"]` : (0,8 ; 0,65 ; 0,4 ; 0,25 ; 0,17 ; 0,2) au lieu de (1,0 ; 0,95 ; 0,85 ; 0,7 ; 0,55 ; 0,5), mêmes rayons et même lissage.
- Export régénéré (`export/stage_ir/grand_caunet`, 20/11 à 1 h 52) : `collision.glb` et `objects_collision.glb` identiques à l'octet à ceux du build 25 ; dans `stage.json`, seuls `ideal_line.skid_intensity` (0,17 à 0,63, médiane 0,25) et sa médiane dans `bilan` changent ; contrôle de relecture (`controle_grand_caunet.json`) sans écart. Ancien export gardé dans `Z:\acrxs\construction\sauvegarde_export_avant_gomme_20261120\`.
- Écart avec la variante essayée en jeu (`sol_jeu_gomme_munster`, gomme transposée valeur par valeur) : 0,007 en médiane, 0,11 au plus (lissage appliqué avant ou après la transposition). La version installée est donc celle que produira le prochain build, à ce détail près.
- `docs/18` § 18.4 mis à jour. À reporter aussi dans le skill speciale-rallye (`references/valeurs_calibrees.md`, ligne `IDEALE`), qui porte encore la gomme « route très roulée ».
