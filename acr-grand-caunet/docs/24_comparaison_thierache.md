# 24. Comparaison avec le mod Thiérache 2.1, et essai « gomme de la ligne à 0 »

Étude du 24 novembre 2026, à la demande du directeur : au volant, on a plus d'adhérence sur la spéciale asphalte du mod « Thiérache 2.1 » (Bois du Mont + Landouzy, 23,2 km) que chez nous. Elle a été faite en lecture seule : le mod est sous licence CC BY-NC-ND, donc rien n'en est réutilisé ni redistribué. Les sources sont `Z:\Projet_sainte_baume\Thierache_2.1` et la v6 de La Sainte Baume (`Z:\acrxs\unreal\dist\sainte_baume_v6`).

## 24.1 Ce qui a été lu

- **Les deux conteneurs du mod.** `zz_acrxs_s_acrxsthi03_P` contient 892 fichiers, tous sous `/Game/AcrXs/`. `zz_acrxs_thierache_registry_9_P` contient 5 tables : `DT_Levels`, `DT_Tracks`, `DT_TracksLocations`, `DT_TracksTextures` et `DT_TracksVariants`. **Aucun autre fichier du jeu n'est remplacé** : ni matière physique, ni table d'adhérence, de pneus ou de réglages globaux. La v6 non plus ne remplace aucun fichier global.
- **Le niveau principal**, objet par objet, contre la v6 et contre Hafren Sud d'origine, ainsi que les 163 cellules contre les nôtres.
- **Le BakedData.** Il est trop gros pour `acr-ref export` (manque de mémoire). Il a donc été lu en Python depuis `retoc to-legacy`, d'après la disposition décrite dans `BakedEdit.cs`. Les imports ont été résolus par la table d'imports du paquet.

## 24.2 Résultats

**Base Hafren Sud, certaine.** Le niveau a les 2 982 objets de Hafren Sud, à 9 noms près. Les 162 cellules communes ont la même composition que les nôtres. Le BakedData garde les 734 collisionneurs de Hafren, descendus vers 310 m. Le mod est construit avec la même chaîne que nous (ACR Extra Stages, retoc, CUE4Parse).

| | Thiérache 2.1 | La Sainte Baume v6 | Le Grand Caunet (référence du 20/11) |
|---|---|---|---|
| Matière de la chaussée | `PM_SurfaceTarmacSmooth` (le béton est importé mais n'est pas utilisé) | idem | idem |
| Gomme de la ligne (`SkidIntensity`) | **0** | 0,54 à 0,96 (médiane 0,75 : « route très roulée », la décision du § 23.14 n'a pas été reprise) | 0,17 à 0,6 (médiane 0,24) |
| Ligne idéale, couloir | l'axe, ±1,5 m | calculée, 1,5 à 6 m | calculée, 1,5 à 6 m |
| Météo, `OptimalAirTemperature` | Wales, 5 °C (valeurs de l'hôte) | Alsace, 30 °C | Alsace, 30 °C |
| Humidité de base du niveau | 0,1 | 0 | 0 |
| Type de surface des secteurs | Gravel (valeur de l'hôte) | Tarmac | Tarmac |
| Profil en travers | bombé symétrique (environ 3 % de chaque côté), **sans dévers** | profil laser : dévers médian de 3,2 %, à contre-pente dans 18 % des courbes de 60 à 150 m | profil laser (`docs/23` § 23.13) |
| Rugosité en travers, changements de pente en long (p90 tous les 2 m) | 0,8 mm ; 0,29 % | 2,1 mm (5,4 au p90) ; 0,54 % | — |
| Rayons de plus de 150 m | 88 % | 50 % | — |
| Bas-côtés | herbe | gravier dur (`DBK+`), sans recouvrir la chaussée (0,008 %) | idem |
| Maillage de la route de décor | `NoCollision` | `BlockAll`, sans accès CPU (il ne peut donc pas servir de collisionneur à l'exécution, `acr-stage-anatomy.md` § 3) | idem |

**Ce qui reste invérifiable sans le code du moteur :** le sens de l'effet de `SkidIntensity`, l'usage d'`OptimalAirTemperature`, et le rôle du type de surface des secteurs.

## 24.3 Essai A/B préparé : gomme de la ligne à 0 (24/11/2026)

- **Dossier d'échange :** `Z:\acrxs\construction\essai_gomme_zero\ir`. C'est celui de `sol_jeu_gomme_munster` (`essai_gomme_ligne\ir`), avec la seule gomme mise à 0 par `gomme_zero.py` (contrôle : rien d'autre ne change).
- **Construction :** `4_construire.ps1 -Ir Z:\acrxs\construction\essai_gomme_zero\ir`, avec les options de la référence (journal `essai_gomme_zero\construire.log`). Aucun FAIL dans les contrôles hors jeu, copie ALL PASS. Le rapport donne « skid 0-0 ». Les outils (`acr-ref` du 18/11, scripts du 18/11) sont ceux de la référence.
- **Relecture :** le conteneur est identique à l'octet à celui de `sol_jeu_gomme_munster`, sauf la cellule `22VG0QIP9ATUQI633K86KWPFP`. Dans cette cellule (relue par CUE4Parse), seul `DMSplineMetadata.SkidIntensity` change : 0 au lieu de 0,17-0,6. Le couloir est inchangé (150 à 600 cm).
- **Version :** `Z:\acrxs\unreal\dist\sol_jeu_gomme_zero` = `zz_acrxs_grandcaunet_P` (essai) + table commune du 24/11 (Grand Caunet et La Sainte Baume) + décor `zz_gc_gc_P` du build 25.
- **Essai en jeu :** `pwsh -ExecutionPolicy Bypass -File Z:\acrxs\construction\telemetrie\essai_gomme_zero.ps1`. Le script enregistre un passage au Grand Caunet, puis, si on le veut, un passage à Thiérache. Il compare ensuite à `grand_caunet_ligne_1.csv`, qui est la référence `sol_jeu_gomme_munster`, dans les mêmes conditions.
- **Installation (24/11/2026, jeu fermé, décision du directeur : retirer Thiérache le temps de l'essai).** Les 6 fichiers Thiérache de `~mods` ont été déplacés, sans être supprimés, dans `Z:\acrxs\construction\thierache_retire_20261124`. Ce sont les originaux, version « compatibilité Sando ». On les remet avec `Installer_Thierache.exe` (choix 2), ou en les recopiant dans `~mods`. Ensuite, `zz_acrxs_grandcaunet_P` et la table commune ont été copiés : les 9 fichiers de `~mods` sont identiques à `sol_jeu_gomme_zero`. Relecture de ce que le jeu chargera (jeu, Sando et `~mods`) : Grand Caunet en Tarmac, pneus TarmacSnow, météo Alsace ; BioBio toujours au menu ; Thiérache absent ; `SkidIntensity` à 0 sur 932 points. La Sainte Baume reste inscrite dans la table, mais son paquet n'est pas installé : il ne faut pas la choisir.

- **Retour à l'état d'avant (24/11/2026, après le passage `grand_caunet_gomme_zero_1.csv`, demande du directeur).** Thiérache est remis dans `~mods` (empreintes conformes à `SHA256SUMS.txt`). `zz_acrxs_grandcaunet_P` et la table commune sont retirés de `~mods` ; leur copie reste dans `sol_jeu_gomme_zero`. Menu relu : Thiérache et BioBio présents, Grand Caunet absent. Pour rejouer l'essai, refaire l'installation ci-dessus.

## 24.5 Résultat de l'essai (24/11/2026, `grand_caunet_gomme_zero_1.csv` et `thierache_1.csv`)

Les deux passages ont été faits avec la même voiture (Skoda Fabia RS Rally2) et le réglage d'origine. Thiérache n'a été roulé qu'en partie (8,3 km). Comparaison faite avec `comparer_reglage.py`, puis par adhérence à dérive égale (méthode du § 23.12) et à température de pneu égale.

**1. La gomme de la ligne à 0 ne change rien.** On passe d'une gomme de 0,24 à 0. Le braquage va de 0,216 à 0,223. La dérive avant (adhérence 0,80-0,95) va de 6,94° à 7,30°. L'équilibre va de +3,65° à +3,79°. L'adhérence maximale utilisée va de 1,217 à 1,214. La courbe des pneus à dérive égale est la même, à la dispersion près. Comme le passage précédent de 0,75 à 0,24 (§ 23.12), l'effet est sous la dispersion entre passages. **La gomme est écartée.** On garde la convention Munster.

**2. Thiérache n'a pas plus d'adhérence maximale.** L'adhérence avant p95 vaut 1,131, contre 1,092 à 1,113 au Grand Caunet. L'arrière vaut 1,481, contre 1,488 à 1,526. Ce qui diffère, c'est l'avant à petite dérive : 0,674 à 2-3° (0,573 au Grand Caunet) et 0,767 à 3-4° (0,692 à 0,718). La voiture répond plus tôt au volant, et c'est ce qu'on ressent comme « plus de grip ».

**3. [Lecture retirée au § 24.13] Cette réponse semblait venir de la température des pneus.** À dérive égale, l'adhérence de l'avant **baisse quand les pneus chauffent**, sur toutes les spéciales, Munster compris. À 3-4,5° de dérive, le Grand Caunet donne 0,82 à 0,86 entre 15 et 30 °C à cœur, mais 0,67 à 0,72 entre 60 et 80 °C. **À température égale, Thiérache n'est pas au-dessus** : il donne 0,69 à 0,78 entre 15 et 50 °C. Mais ses pneus restent froids :

| | Grand Caunet (gomme 0,24 / 0) | Thiérache |
|---|---|---|
| Air | 12,9 / 12,7 °C (météo Alsace) | 7,8 °C (météo Wales) |
| Cœur des pneus avant en appui (médiane) ; à l'arrivée | 47 / 55 °C ; 69 / 74 °C | 29 °C ; 47 °C |
| Temps au-delà de 0,9 g | 44 / 47 % | 12 % |
| Avant sur le plateau de sa courbe (6-9°) | 63 / 57 % des appuis | 55 % |
| Dévers sous les roues en appui | +6,1 % | +1,5 % |

**Lecture.** Au Grand Caunet, les pneus chauffent (route qui tient l'appui longtemps, air plus doux), et leur adhérence baisse. À Thiérache, l'air est froid (Wales) et la route fait moins travailler les pneus. Ils restent dans leur zone la plus adhérente. Ni la route physique ni la ligne idéale de Thiérache ne donnent plus d'adhérence.

## 24.6 bis Le maillage de décor sert-il de sol aux roues ? Non (mesuré le 24/11/2026)

Question du directeur : notre route de décor est en collision `BlockAll`, celle de Thiérache en `NoCollision`. Est-ce une piste ?

Méthode : on compare les points de contact des 4 roues publiés par le jeu (`cp_x/y/z`, 11 224 points au-dessus de 30 km/h par passage) à la surface du BakedData du Grand Caunet (`DA_AcrXsGrandCaunetBakedData`, relu par `retoc to-legacy`). Notre route de décor est confondue avec la route physique (« décalage route / décor 0,0 cm », `docs/14`). En revanche, nos maillages de décor posés dessus sont **plus hauts** : reprises et fissures à 8 et 11 mm, marquage à 15 mm (`PROTOCOLE.md`). Si le jeu se servait du décor comme sol, les roues seraient portées par ces maillages : une partie notable des contacts serait à 8, 11 ou 15 mm au-dessus de la route physique.

| | `grand_caunet_gomme_zero_1` | `grand_caunet_ligne_1` |
|---|---|---|
| Écart du contact à la surface physique : médiane ; p5 à p95 | 0,0 mm ; −0,2 à +0,1 mm | 0,0 mm ; −0,2 à +0,1 mm |
| Contacts entre 6 et 20 mm au-dessus | 0,17 % | 0,10 % |
| Matière sous les roues | enrobé 97,6 %, gravier dur 2,4 %, herbe 0,03 % | enrobé 97,1 %, gravier dur 2,4 %, herbe 0,5 % |

**Conclusion : les roues roulent uniquement sur le BakedData.** Les maillages de décor ne servent jamais de sol, comme le prévoyait le moteur, qui refuse tout maillage sans accès CPU (`acr-stage-anatomy.md` § 3). Leur collision `BlockAll` n'a donc pas d'effet sur l'adhérence. On peut la passer en `NoCollision` par propreté, mais pas pour le grip. Les 2,4 % sur le gravier dur sont les roues sur l'accotement, comme au § 23.8.

## 24.6 Suite possible
- **Essai sur la table seule** : Grand Caunet en météo Wales et `OptimalAirTemperature` à 5 °C, pour voir si l'air plus froid garde les pneus dans leur zone. On s'écarte alors du climat provençal.
- **Côté pilote** : une gomme de pneu plus dure, ou des pressions à froid plus basses, pour les spéciales chaudes et rapides.
- **Rien à corriger côté route** : le comportement est celui du modèle de pneus du jeu, sur une route qui chauffe les pneus.

## 24.8 Essai « météo Wales à 5 °C » (préparé et installé le 24/11/2026)

- **Table** : construite par `6_table_asphalte.ps1 -LongueurKm 6.737 -Meteo Wales -Rallye Z:\acrxs\construction\essai_meteo_wales\rallye_wales.json`. Le fichier `rallye_wales.json` est une copie de `rallye_grand_caunet.json` où seuls changent `weather_distribution` (Wales) et `optimal_air_temperature` (5 °C). L'original n'est pas touché. Journal : `essai_meteo_wales\table.log`.
- **Relecture champ par champ**, contre la table du 24/11 en Alsace. On a seulement `DT_Tracks.GrandCaunet` (tirage Alsace devenu Wales, 30 °C devenus 5 °C) et `DT_TracksVariants.AcrXsGrandCaunetFullForward.WeatherConfig` (Alsace devenu Wales). La Sainte Baume suit, mais elle n'est pas installée. `DT_TracksLocations` et `DT_Levels` sont inchangées.
- **Version** : `Z:\acrxs\unreal\dist\sol_jeu_meteo_wales`. Elle contient la route physique de référence (`sol_jeu_gomme_munster`, gomme 0,24, identique à l'octet), la table Wales et le décor `zz_gc_gc_P`.
- **Installation (jeu fermé)** : Thiérache est de nouveau mis de côté dans `Z:\acrxs\construction\thierache_retire_20261124`. Relecture de ce que le jeu chargera : Grand Caunet en Wales (tirage Wales, 5 °C), Tarmac, TarmacSnow, gomme 0,17 à 0,6 ; BioBio présent ; Thiérache absent.
- **Essai** : `pwsh -ExecutionPolicy Bypass -File Z:\acrxs\construction\telemetrie\essai_meteo_wales.ps1`. Il faut choisir le **temps clair**, parce que le tirage Wales donne souvent de la pluie. Le passage est comparé à `grand_caunet_ligne_1.csv` (même route, Alsace) et à `thierache_1.csv`.
- **Revenir en arrière** : remettre les 6 fichiers Thiérache dans `~mods` et retirer `zz_acrxs_grandcaunet_P.*` et `zz_acrxs_grandcaunet_table_9_P.*` (leurs copies sont dans `sol_jeu_meteo_wales`).

## 24.9 Résultat de l'essai météo (24/11/2026, `grand_caunet_meteo_wales_1.csv`)

Même voiture (Fabia RS Rally2), même route physique que `grand_caunet_ligne_1` (gomme 0,24). Seules la météo et `OptimalAirTemperature` changent.

| | GC Alsace 30 °C (`ligne_1`) | GC Wales 5 °C | Thiérache |
|---|---|---|---|
| Air | 12,9 °C | **3,5 °C** | 7,8 °C |
| Cœur des pneus avant en appui (médiane) ; à l'arrivée | 47 °C ; 69 °C | 44 °C ; 64 °C | 29 °C ; 47 °C |
| Braquage (90-130 km/h, 0,8-1,2 g) | 0,216 | 0,218 | 0,206 |
| Équilibre av − ar à 1,0-1,2 g | +3,65° | +3,75° | +3,28° |
| Adhérence maximale utilisée (p99) | 1,217 | 1,230 | 1,204 |
| Adhérence avant à 2-3° / 3-4° de dérive | 0,575 / 0,718 | 0,618 / 0,714 | 0,674 / 0,767 |
| Temps au-delà de 0,9 g | 44 % | 46 % | 12 % |

**Lecture.**
- **À température de pneu égale, les trois passages suivent la même courbe.** La météo ne change pas l'adhérence du pneu en elle-même. `OptimalAirTemperature` n'a pas d'effet visible.
- **L'air plus froid (3,5 °C, plus froid qu'à Thiérache) ne refroidit les pneus que de 3 à 5 °C.** Au Grand Caunet, ce qui les chauffe, c'est le travail que la route leur demande : 46 % du temps au-delà de 0,9 g, dévers de 6 %, appuis longs. Thiérache ne fait travailler les pneus que 12 % du temps, et ils y restent à 29 °C.
- **Le gain est faible** : +7 % d'adhérence avant à 2-3° de dérive. Le braquage, l'équilibre et l'adhérence maximale ne changent pas. On ne retrouve pas la sensation de Thiérache.

**Conclusion de l'étude (§ 24.2 à 24.9).** La différence ressentie avec Thiérache vient du **caractère de la route** : la leur ménage les pneus, la nôtre les met longtemps à la limite et les chauffe. Elle ne vient ni de la physique du mod (matière, gomme de la ligne, collision du décor, maillage), ni de la météo. Rien n'est à corriger dans le mod pour l'adhérence. On garde la météo Alsace, plus fidèle au climat provençal. Leviers possibles côté pilote : une gomme de pneu plus dure ou des pressions à froid plus basses.

## 24.10 Pourquoi n'atteint-on pas les chiffres de Munster ? (24/11/2026)

On a réuni 6 passages au Grand Caunet, 3 à Munster montée, 1 à la Mossig et 1 à Thiérache, tous avec la même voiture. Les mesures sont faites en virage établi, au-dessus de 60 km/h.

**Ce qui est écarté, à situation égale :**
- **L'accélérateur.** On est à fond 74 à 86 % du temps en appui partout, avec le même glissement longitudinal. À pied à fond, le Grand Caunet est à +2,8 à +3,3° et Munster à +1,7 à +2,1°.
- **La pente.** La Mossig descend (−0,9 %) et se comporte comme Munster, qui monte de 8 %.
- **Le dévers, le rayon, la durée de l'appui et les bosses**, pris un par un. Avec les mêmes valeurs, l'écart d'environ 1° de la tranche « 0,8-1,2 g » demeure.
- **Les tables et le niveau hôte.** Comparés à Munster, ils n'ont aucun écart physique (surface, pneus, usure, météo, température ; gestionnaire de surface, physique, ligne). Restent des réglages d'affichage, et l'humidité de Hafren, que nous remettons à 0.

**Ce que montrent les tranches fines :**
1. **Un biais de mesure.** Dans la tranche « 0,8-1,2 g », le Grand Caunet est en médiane à 1,07 g, et Munster à 0,97 g. Or l'équilibre monte avec l'appui. La comparaison large exagère donc l'écart.
2. **L'arrière est identique partout**, à adhérence utilisée égale : par exemple 3,05 / 3,13 / 3,22° à 0,90-0,95, et 4,30 / 4,22 / 4,06° à 1,00-1,05 (Munster / Mossig / Grand Caunet).
3. **À la limite (adhérence utilisée de 1,0 ou plus), le Grand Caunet vaut la Mossig**, une spéciale asphalte d'origine. Équilibre : +3,84 à +4,14° chez nous, +3,91 à +4,67° à la Mossig. **C'est Munster qui est à part** (+2,9 à +3,65°).
4. **L'écart propre au Grand Caunet** se situe à adhérence moyenne (0,6 à 0,95). L'avant y dérive de 0,3 à 1,0° de plus, soit un équilibre plus haut de 0,4 à 0,9°.

**Lecture.**
- Munster montée est une référence atypique. Elle grimpe de 8 % tout du long, avec des appuis très courts : l'avant de la voiture y est rarement à sa limite.
- Face à une autre spéciale asphalte du jeu (la Mossig), on est au même niveau à la limite.
- Reste un petit écart à appui moyen : l'avant dérive un peu plus pour la même force. Les causes possibles, non tranchées, sont des pneus avant plus chauds (l'appui est plus long), le profil en travers et le pilotage (plus de braquage dans les longues courbes).
- On ne retrouvera pas les chiffres de Munster sans changer de route : c'est la nature de la spéciale, pas un défaut du mod.

## 24.11 Réglage d'adhérence du Grand Caunet reporté sur La Sainte Baume ; état installé (25/11/2026)

Demande du directeur : remettre le Grand Caunet et La Sainte Baume, et donner à La Sainte Baume les paramètres d'adhérence du Grand Caunet.
- **Le seul écart était la gomme de la ligne idéale.** La Sainte Baume avait gardé la gomme « route très roulée » (0,54 à 0,96), reprise du skill, qui n'avait pas été mis à jour après le § 23.14. Elle passe à la règle de Munster du Grand Caunet : 0,17 à 0,69, médiane 0,33 (plus haute qu'au Grand Caunet parce qu'il y a plus de virages serrés). Le reste était déjà identique : matière, humidité 0, couloir, météo Alsace, 30 °C, Tarmac, TarmacSnow.
- **Construction et relecture** (acr-sainte-baume, DECISIONS 66) : l'export est identique à l'octet hors gomme, 0 FAIL, et seule `SkidIntensity` change dans le conteneur. La version est `sainte_baume_v6_gomme_gc`.
- **Table commune** refaite en Alsace (`6_table_asphalte.ps1 -LongueurKm 6.737`). Elle remplace celle de l'essai Wales dans `construction\dist`.
- **Installé dans ~mods (jeu fermé) :** Grand Caunet (`zz_acrxs_grandcaunet_P` de `sol_jeu_gomme_munster`, `zz_gc_gc_P`), La Sainte Baume (route neuve et décor de la v6), table Alsace. Relecture de ce que le jeu charge : les deux spéciales sont dans « Sainte Baume Rallye », en Alsace à 30 °C, Tarmac et TarmacSnow. La gomme vaut 0,17-0,60 au Grand Caunet et 0,17-0,69 à La Sainte Baume. BioBio est présent.
- **Thiérache est mis de côté** dans `Z:\acrxs\construction\thierache_retire_20261124`, parce que sa table de menu et la nôtre s'excluent. Le skill `speciale-rallye` (`references/valeurs_calibrees.md`, ligne `IDEALE`) porte maintenant la gomme de Munster.

**Tri du 25/11/2026 (accord du directeur).** Ont été supprimés : les versions d'essai `sol_jeu_gomme_zero` et `sol_jeu_meteo_wales`, les extractions et les vues de cette étude, ainsi que les fichiers Thiérache d'acrxs. Les dossiers d'échange `essai_gomme_zero` et `essai_meteo_wales` (avec leurs scripts), les enregistrements et les scripts de télémétrie sont gardés : pour rejouer un essai, il suffit de reconstruire la version avec les commandes des § 24.3 et 24.8.

## 24.12 L'outil « Grip Happens » 1.0.1 (DaveTheAve/ACR-GripHappens), lu le 25/11/2026

Lu en lecture seule : dépôt cloné dans le scratchpad, rien n'a été exécuté ni installé.

**Fonctionnement.** Ce n'est pas un mod de `~mods`. C'est un outil PowerShell/WPF qui **modifie sur place** trois fichiers du jeu, après avoir vérifié leurs empreintes :
- `acr.exe` : deux sections de code ajoutées, environ 110 points d'entrée détournés (dégâts, boîte de vitesses, freins, moteur, refroidissement) et une garde « hors ligne » sur Steam et HTTP ;
- `pakchunk1-Windows.ucas` : 114 zones réécrites ;
- `pakchunk1-Windows.utoc` : les empreintes de ces zones.

Il n'accepte qu'une version exacte du jeu, et c'est celle du directeur : `acr.exe` 42c359b0…, `utoc` 22906c2c…. Il a sa propre restauration ; une vérification des fichiers par Steam remet aussi tout d'origine.

**Ce qui touche à l'adhérence (2 réglages sur une vingtaine) :**
1. **L'usure des pneus.** D'origine, `DA_PhysicsGlobalSettings.TiresConsumptionRate` vaut 0 (usure coupée). L'outil l'active, puis met à l'échelle `TreadConsumptionK` dans 112 fiches de pneus (2,5 d'origine, × 0,005 par défaut). **L'adhérence ne baisse pas pour autant** : la courbe d'usure des pneus, `WearCurve = FC_WearNone`, vaut 1,0 de 0 à 2,9 mm d'usure et ne tombe qu'une fois la bande de roulement épuisée (épaisseur 3 mm). L'outil le dit lui-même : « stock_wear_to_grip_untouched », pas de pénalité ajoutée. Effet possible au second ordre : la thermique (`ThermalTreadShapeGain`).
2. **L'asphalte mouillé.** `PM_SurfaceTarmacSmooth.FrictionReductionConstantWet` passe de 0,0007 à 0,00049 (préréglage « Moderate », × 0,7 ; de × 0,4 à × 1). Moins de perte d'adhérence **sous la pluie seulement**. Le frottement sur sec n'est pas une donnée du fichier (il est dans le moteur, `docs/18` § 18.2), et l'outil n'y touche pas.

**Pour notre recherche de grip : rien à en tirer sur sec.** Nos essais sont sur route sèche (humidité 0), et la cause mesurée est la température des pneus (§ 24.5 à 24.10). L'outil ne touche ni à la thermique, ni aux courbes de pneus, ni aux niveaux d'adhérence de piste. Il confirme au passage que, dans les fichiers, seuls les coefficients de mouillé et de neige de l'asphalte sont réglables.

**Précautions si on l'installait un jour :**
- `pakchunk1-Windows.ucas` est relié par lien dur à `Z:crxsanilla` et à neuf de nos vues. Comme l'outil écrit sur place, notre « vanilla » serait modifié aussi. Nos constructions n'en souffriraient pas (elles n'utilisent aucun des fichiers modifiés), mais toute nouvelle lecture des pneus ou de l'asphalte « d'origine » serait faussée. Il faudrait d'abord remplacer ces liens par de vraies copies.
- Le jeu modifié est réservé au jeu hors ligne (l'outil l'exige).
- Il faut le désinstaller avant chaque mise à jour du jeu.

## 24.13 Correction : la température des pneus n'explique pas l'adhérence (25/11/2026)

Remarque du directeur : « on a bien vu que la température avait finalement peu d'impact ». **C'est juste**, et la lecture des § 24.5 et 24.9 (« le grip de Thiérache vient de pneus froids ») est retirée.

**Ce que dit le jeu lui-même.** Fiche `DA_MichelinT00_M` (asphalte sec Medium) :
- `ThermalData` : `OptimumTemperature` 70 °C ; côté froid `FalloffCold` 0,65 et `GammaTempCold` 190 ; côté chaud `FalloffHot` 0,55 et `GammaTempHot` 180 ; surchauffe à 125 °C.
- En supposant la forme quadratique d'Assetto Corsa, l'adhérence maximale vaut 98,4 % à 29 °C, 99,3 % à 44 °C et 100 % entre 64 et 80 °C.

Entre les températures relevées (29 à 75 °C), l'adhérence ne varie donc que de 1 à 2 %, et **le pneu froid accroche un peu moins, pas plus**. Cela rejoint les § 23.6 et 23.8 (à température égale, l'écart avec Munster demeure) et l'essai météo du § 24.9.

**Pourquoi la télémétrie semblait dire le contraire.** Dans un passage, la température du pneu ne fait que monter avec la distance. Les cases « pneus froids » sont donc toujours les premiers kilomètres. La baisse d'adhérence apparente selon la température mélange le tronçon de route, la mise en action du pilote en début de spéciale, et peut-être la raideur de la carcasse (`ThermalCarcassStiffnessGain` 1,5), qui joue sur la réponse à petite dérive et non sur l'adhérence maximale. On ne peut pas les séparer avec nos enregistrements.

**Ce qui reste établi** (§ 24.2 à 24.10) :
- l'adhérence maximale est la même partout ;
- l'arrière se comporte de la même façon partout ;
- à la limite, le Grand Caunet vaut la Mossig ;
- Thiérache ne donne pas plus d'adhérence maximale. Il ne diffère que par la réponse de l'avant à petite dérive, dont la cause n'est pas prouvée.

**Aucun manque d'adhérence n'est donc mesuré dans nos spéciales.** Le reste de l'écart ressenti tient au tracé, et à un petit écart de réponse de l'avant à appui moyen, encore inexpliqué.

## 24.14 Essais à pilote identique : forces des pneus et retour de force (25/11/2026)

Le directeur a demandé de creuser en autonomie, avec des essais directs en jeu.

**Ce qui a été fait.**
- **Recherche :** les notes du patch 0.3 du jeu (février 2026) disent : « Tire thermal evolution is currently disable as we work on an evolution of the system ». L'évolution thermique des pneus est désactivée, ce qui confirme le § 24.13. Le même patch a revu le « pneumatic trail », donc le retour de force. Des joueurs décrivent un « pas de grip » sur asphalte qui serait en fait un problème de retour de force.
- **Enregistreur complété** (`telemetrie\enregistreur_ffb`, copie de `enregistreur_pneus`, 20 tests passent). Il ajoute, pour chaque roue, la force latérale réelle `fy_*`, la force longitudinale `fx_*` et le couple d'auto-alignement `mz_*`. Il ajoute aussi la force envoyée au volant `final_ff`, les vibrations, les températures de surface et les vitesses locales. Vérifié en jeu : le jeu les publie.
- **Pilote automatique** (`telemetrie\pilote\pilote_auto.py`). Il lit la mémoire partagée et appuie sur Z/Q/S/D/R par code de balayage, seulement quand acr.exe est au premier plan. Il suit une trajectoire de référence (un passage enregistré, ou la ligne idéale de l'IR convertie avec le `placement` du rapport de construction) avec une règle unique : 0,6 g visés en virage, 110 km/h au plus, 0,25 g d'accélération et 0,5 g de freinage. Il réapparaît seul (R) après une sortie, et resynchronise ses touches après une perte de premier plan. **Il n'envoie jamais Échap** : un Échap tombé dans la fenêtre de Claude interrompt la tâche.
- **Passages roulés par le pilote**, mêmes voiture (Fabia RS Rally2, boîte automatique le temps des essais) et règles :
  - Grand Caunet : `auto_gc_1` + `auto_gc_3`, presque toute la spéciale ;
  - La Sainte Baume, hôte Hafren : `auto_sb_1`, 8,5 km ;
  - La Sainte Baume, hôte Munster : `auto_sbm_1`, 8,5 km ;
  - Vallée de Munster Montée : `auto_munster_1`, 7,9 km.
- **Analyse :** `telemetrie\pilote\analyse_ffb.py`.

**Résultats (médianes) :**

| | Munster | SB (Hafren) | SB (Munster) | Grand Caunet |
|---|---|---|---|---|
| Pneu avant ext. : \|Fy\|/charge à 1-2° de dérive | 0,536 | 0,537 | 0,542 | 0,538 |
| idem à 2-3° | 0,770 | 0,812 | 0,808 | 0,781 |
| Pneu arrière ext. à 1-2° | 0,473 | 0,476 | 0,473 | 0,444 |
| Couple d'auto-alignement avant à 0,6-0,8 g (N·m) | 197 | 211 | 203 | 216 |
| Force au volant \|finalFF\| à 0,6-0,8 g | 0,314 | 0,335 | 0,327 | 0,339 |
| idem à 0,8-1,0 g | 0,338 | 0,379 | 0,381 | 0,388 |
| Variation rapide de la charge avant (p50 ; p90) | 9,1 % ; 28 % | 6,1 % ; 18 % | 6,3 % ; 19 % | 6,2 % ; 20 % |
| `gVibrations` (p50) | 0,335 | 0,202 | 0,208 | 0,210 |

**Lecture.**
1. **Même pneu partout.** À dérive égale, dans toute la zone de conduite normale (0,5 à 3°), la force des pneus avant et arrière est la même sur Munster et sur nos spéciales. Au-delà, les sorties de route du pilote faussent les cases.
2. **L'hôte n'y est pour rien.** La Sainte Baume sur Hafren et sur Munster donne les mêmes chiffres, à 1-2 % près, sur tous les points.
3. **Le volant n'est pas plus léger chez nous.** Le couple d'auto-alignement et la force envoyée au volant sont même un peu plus forts qu'à Munster, de 5 à 15 % à appui égal.
4. **La seule différence physique mesurée : Munster est bosselée.** Ses variations rapides de charge et ses vibrations verticales sont plus fortes d'environ 50 %. Nos routes (relevé laser lissé) et Thiérache (0,8 mm) sont lisses. Le jeu publie ces vibrations (`gVibrations`) ; un logiciel de volant qui ajoute des effets tirés de la télémétrie en transmettra donc moins chez nous. Ce n'est pas un manque d'adhérence, c'est un manque de texture.

**Conclusion de la recherche du grip.** Aucune différence d'adhérence, de pneu ou de retour de force entre nos spéciales et une spéciale asphalte du jeu, à pilote égal. Les écarts ressentis tiennent au tracé (longues courbes tenues, § 24.10), à la façon de piloter, et peut-être à une route plus lisse que les spéciales du jeu. **Piste possible, non essayée :** redonner à notre route physique une micro-irrégularité comparable à Munster (quelques millimètres sur 1 à 5 m), pour retrouver la texture au volant, sans toucher au tracé ni au dévers.

État en fin d'essais : boîte de vitesses du jeu remise en **manuel** (« Aide à la conduite ») ; `~mods` non touché.

## 24.15 Essai « micro-relief de la chaussée » (25-26/11/2026)

Demande du directeur (« oui, essaie ») après le § 24.14 : redonner à notre route physique la texture de Munster.

**Méthode.** Script `Z:\acrxs\construction\essai_rugosite\rugosite.py`, appliqué au dossier d'échange de la référence (`essai_gomme_ligne\ir`).
- Chaque triangle d'enrobé (TSD+) est découpé en 6 × 6 dans son plan : de 32 398 à 1 166 328 triangles.
- Chaque sommet monte ou descend de h(x, z) : une somme de 80 ondes planes (longueurs d'onde de 0,7 à 8 m, amplitude ∝ λ^0,5, graine fixe). h ne dépend que de la position, donc pas de fissure entre triangles.
- Le relief s'annule en douceur à moins de 0,6 m d'un bord, pour qu'aucune marche ne se forme avec l'accotement. Accotements, terrain, obstacles et stage.json sont identiques à l'octet.
- Construction sans `-Asphalte`, pour ne pas toucher à la table du menu. 0 FAIL, copie ALL PASS. Le conteneur ne diffère de la référence que par le BakedData et par les deux cellules d'officiels, que le constructeur pose sur le sol.

**Mesures, avec le pilote automatique** (mêmes règles qu'au § 24.14, entre 50 et 100 km/h) :

| | GC lisse (référence) | GC relief 3,3 mm | GC relief 5 mm | Munster |
|---|---|---|---|---|
| Variation rapide de la charge avant, p50 ; p90 | 6,2 % ; 19,5 % | **9,6 % ; 24,2 %** | 11,9 % ; 29,6 % | **9,1 % ; 27,9 %** |
| `gVibrations`, p50 ; p90 | 0,210 ; 0,595 | **0,339 ; 0,675** | 0,438 ; 0,804 | **0,335 ; 0,722** |
| Force au volant, part rapide (p50) | 0,019 | 0,024 | 0,028 | 0,018 |
| Pneu avant : \|Fy\|/charge à 1-2° ; 2-3° | 0,538 ; 0,781 | 0,540 ; 0,794 | 0,532 ; 0,787 | 0,536 ; 0,770 |
| Force au volant \|finalFF\| à 0,6-0,8 g | 0,339 | 0,332 | 0,335 | 0,314 |

**Lecture.**
- **Le relief de 3,3 mm d'écart type donne au Grand Caunet la texture de Munster** en médiane : variations rapides de charge et vibrations au même niveau.
- La courbe des pneus et la force moyenne au volant ne changent pas : il n'y a ni perte ni gain d'adhérence, seulement plus de vie dans la voiture et dans le volant.
- À 5 mm, on dépasse Munster.

**Versions** (`Z:\acrxs\unreal\dist`) :
- `sol_jeu_rugosite_33` (3,3 mm) : **installée dans ~mods le 26/11** pour que le directeur l'essaie ;
- `sol_jeu_rugosite` (5 mm) ;
- `sol_jeu_gomme_munster` : la route lisse de référence. Pour y revenir, recopier ses fichiers `zz_acrxs_grandcaunet_P.*` dans ~mods, jeu fermé.

**Décision du directeur (26/11)** : « Oui, étends-le » — relief gardé, reporté sur La Sainte Baume et intégré à la chaîne (§ 24.16).

## 24.16 Relief gardé : La Sainte Baume et chaîne de construction (26/11/2026)

**Dans la chaîne.** `pc/scripts/rugosite_chaussee.py` (Grand Caunet et La Sainte Baume, fichier identique) est appelé par `pc/scripts/4_construire.ps1`, nouvelle option `-Relief` :
- 3,3 mm par défaut, `-Relief 0` pour une route lisse ;
- appliqué à la copie de travail (`acr-extrastages\work\ir\<id>`), juste après sa copie : le dossier d'échange `export\stage_ir\<id>` reste lisse, et `stage-verify` / `stage-check` comparent la route construite à la copie en relief ;
- réglages fixes : 6 × 6, 80 ondes de 0,7 à 8 m, graine 1, bord de 0,6 m, surface `TSD+`. Le même dossier d'échange donne donc toujours la même route ;
- le script écrit `rugosite.json` (réglages et mesures) dans le dossier traité. Un dossier `-Ir` qui en a déjà un n'est pas retraité. Les dossiers d'essai `essai_rugosite\ir`, `ir_33` et `ir_sb_33` ont reçu ce fichier ;
- une nouvelle spéciale créée par le skill reprend tout cela, puisque `creer_speciale.py` copie `pc/scripts` du Grand Caunet. La valeur est notée dans `references/valeurs_calibrees.md` du skill.

**Contrôle de la chaîne.** Le Grand Caunet a été reconstruit par `4_construire.ps1` avec le relief par défaut, à partir du même dossier que l'essai (`essai_gomme_ligne\ir`). Le `collision.glb` de travail est identique à l'octet à celui de l'essai. Les 167 morceaux du conteneur ont les mêmes empreintes que ceux de `sol_jeu_rugosite_33`, qui reste installée ; seul l'ordre dans le `.ucas` change. Remarque : le dossier d'échange `export\stage_ir\grand_caunet` diffère de `essai_gomme_ligne\ir` par la gomme de la ligne, celle de la formule `IDEALE` (moyenne 0,275, contre 0,260 transposée de Munster). Une reconstruction à partir de l'export n'est donc pas identique à l'octet à la version installée.

**La Sainte Baume.**
- Le relief est appliqué à `export\stage_ir\sainte_baume`, c'est-à-dire la gomme du Grand Caunet (DECISIONS 66) : 70 297 → 2 530 692 triangles d'enrobé, 3,04 mm d'écart type (3,32 mm en plein centre), 35 095 arêtes de bord.
- Construction avec les options de la v6 : 0 FAIL, copie ALL PASS. Le conteneur diffère de celui d'avant par le BakedData (2 530 692 triangles `PM_SurfaceTarmacSmooth`, 458 Mo contre 408 Mo) et par les deux cellules d'officiels, et par rien d'autre.
- Version `Z:\acrxs\unreal\dist\sainte_baume_v8_relief` : route neuve ; décor de la v8 et table commune en liens durs. Installée dans ~mods le 26/11 à 19 h 54 (seul `zz_acrxs_saintebaume_P.*` change). Retour à la route lisse : les trois fichiers `zz_acrxs_saintebaume_P.*` de `dist\sainte_baume_v8`, jeu fermé.

**Mesure au pilote automatique** (`auto_sbr_1.csv`, 483 s, point 8 513 sur 17 164, comme `auto_sb_1`), entre 50 et 100 km/h :

| | SB lisse | SB relief | GC relief | Munster |
|---|---|---|---|---|
| Variation rapide de la charge avant, p50 ; p90 | 6,1 % ; 18,3 % | **9,8 % ; 24,5 %** | 9,6 % ; 24,2 % | **9,1 % ; 27,9 %** |
| `gVibrations`, p50 ; p90 | 0,202 ; 0,593 | **0,348 ; 0,680** | 0,339 ; 0,675 | **0,335 ; 0,722** |
| Pneu avant : \|Fy\|/charge à 1-2° ; 2-3° | 0,537 ; 0,812 | 0,544 ; 0,831 | 0,540 ; 0,794 | 0,536 ; 0,770 |
| Force au volant \|finalFF\| à 0,6-0,8 g | 0,335 | 0,341 | 0,332 | 0,314 |
| Force au volant, part rapide (p50), tout le passage | 0,023 | 0,042 | 0,024 | 0,018 |
| Idem, braquage calme du pilote | 0,0026 | **0,0057** | 0,0060 | **0,0052** |
| Couple des roues avant, part rapide, braquage calme | 1,6 N·m | **3,4 N·m** | 3,9 N·m | **3,4 N·m** |

« Braquage calme » : la part rapide du braquage reste sous 0,003 pendant ±0,3 s, soit 3 à 9 % des échantillons selon le passage.

**Lecture.**
- La Sainte Baume a maintenant la texture de Munster : charge, vibrations, et ce que la route seule envoie au volant. La courbe du pneu et la force moyenne au volant ne changent pas.
- Sur tout le passage, la part rapide de la force au volant double pourtant (0,023 → 0,042), contre +30 % au Grand Caunet. Cela vient du pilote automatique, pas de la route.
  - Son braquage s'agite deux fois plus sur cette route sinueuse, lisse (0,0083 contre 0,0052 au Grand Caunet) comme en relief (0,0146).
  - Quand il ne braque pas, la route envoie au volant autant que celle de Munster.
- À juger au volant. Si le volant paraît trop agité sur La Sainte Baume, reconstruire avec `-Relief 2.5`, ou moins.

## 24.17 Profil en travers à trois points comparé à Munster (27/11/2026)

Question du directeur : notre route n'est définie en travers que par trois points (bord, axe, bord). Est-ce une cause de l'écart avec Munster ?

**Mesure.** Le profil est relevé directement sur les maillages physiques d'asphalte, tous les 10 m le long de la trajectoire du pilote automatique. La ligne de mesure est perpendiculaire au cap, avec un point tous les 5 cm et 0,3 m écartés à chaque bord.
- Maillages : Munster (`phys_cmp\munster_tarmac.npz`) ; La Sainte Baume lisse (`export\stage_ir\sainte_baume`) et en relief (`essai_rugosite\ir_sb_33`) ; le Grand Caunet en relief (`ir_33`).
- Trajectoires : `auto_munster_1`, `auto_sb_1`, `auto_sbr_1`, `auto_gc_rug33_1`. Le repère du Stage IR est recalé sur celui du jeu : rotation et translation par recalage itératif de l'axe sur la trajectoire, écart médian de 0,8 à 1 m.
- Scripts : `Z:\acrxs\construction\telemetrie\profil_travers\` (`profil_travers.py`, `forme_moyenne.py`, `fleche_courbure.py`).

| Médiane (p10 ; p90) | Munster | SB lisse | SB relief | GC relief |
|---|---|---|---|---|
| Largeur d'enrobé | 4,2 m | 6,9 m | 6,9 m | 6,4 m |
| \|Dévers\| d'ensemble | 4,2 % (0,8 ; 9,4) | 2,8 % (0,5 ; 6,2) | 2,8 % | 4,3 % |
| Flèche du bombement (milieu contre corde des bords) | 12 mm (−19 ; 50) | 22 mm (−19 ; 67) | 21 mm | 12 mm |
| Pente de chaque pan, flèche / demi-largeur utile | 0,68 % | 0,69 % | 0,66 % | 0,43 % |
| Pli au milieu : changement de pente entre ±0,1 et ±0,6 m | 1,40 % | 1,48 % | 1,46 % | 0,88 % |
| Écart au meilleur toit à deux pans | 4,8 mm | 0,3 mm | 1,4 mm | 1,4 mm |
| Pente en travers sur 0,6 m, écart type autour du dévers | 2,5 % | 1,3 % | — | — |

Dans les virages, les deux routes gardent un bombement. Sous 100 m de rayon, la pente de chaque pan vaut 0,55 % à Munster et 0,78 % à La Sainte Baume ; entre 100 et 300 m, 0,55 % et 0,58 %.

**Forme moyenne** (dévers retiré, de bord à bord) :
- La Sainte Baume a un toit exact et symétrique : deux pentes droites et une arête nette sur l'axe, à 11 mm au-dessus des quarts.
- Munster a un sommet arrondi, un peu décalé à droite, à 8 mm au-dessus des quarts : la pente y change sur environ 1 m. On y voit aussi :
  - un creux de 3 mm à mi-chemin entre l'axe et le bord gauche ;
  - des bords irréguliers : le droit tombe d'environ 7 mm de plus que le bombement sur les 60 derniers centimètres, le gauche remonte de 3 mm.

**Lecture.**
- **Le faîte n'est pas une particularité de notre route.** Munster porte le même bombement que nous : même pente de pan (0,7 %), même changement de pente au milieu (1,4 % contre 1,5 %), y compris en virage. La seule différence est que, chez nous, ce changement se fait sur une ligne, et à Munster sur environ un mètre. Pour une roue, cela représente 1,5 % de pente à franchir. En changeant de côté à 1 ou 2 m/s de vitesse latérale, cela donne un à-coup vertical de 0,02 à 0,03 m/s au passage de l'axe : rien de perceptible. La note 22 (§ 22.4) donnait déjà un effet calculé d'au plus 1,1 % de la charge.
- **Ce que trois points ne savent pas faire, c'est le désordre en travers.** La pente sous une roue varie deux fois plus à Munster (écart type 2,5 % contre 1,3 %). Cela vient des creux dans les traces, de l'affaissement des bords et du gauchissement du revêtement relevé. Le micro-relief n'en rend qu'une partie, puisqu'il est le même dans toutes les directions : 1,4 mm d'écart au toit, contre 4,8 mm à Munster.
- **Effet sur la conduite.** Une pente locale de 2,5 % donne une poussée latérale de 2,5 % de la charge de la roue, qui change d'un mètre à l'autre : une voiture un peu plus « vivante », pas une adhérence différente. Les mesures à pilote identique le confirment :
  - courbe du pneu identique partout (§ 24.14) ;
  - en relief, ce que la route seule envoie au volant (braquage calme) est déjà celui de Munster (0,0057 contre 0,0052, § 24.16).
- **Conclusion : le profil à trois points n'explique pas l'écart.** Le bombement est fidèle à Munster et au relevé laser (dévers vérifié au § 23.13).
- **Variante possible, sans grand effet attendu.** `rugosite_chaussee.py` redécoupe déjà l'enrobé en 6 × 6, soit 13 points en travers. On pourrait y arrondir l'arête sur ±0,5 m et y affaisser les bords de 10 à 15 mm sur 0,3 m. L'affaissement des bords est la partie la plus visible au volant, quand une roue mord le bord. Non lancée ; le profil mesuré du § 24.18 a été essayé puis retiré.

## 24.18 Profil en travers fin, mesuré dans le relevé laser (27/11/2026, retiré)

**Retiré le 27/11/2026 au soir, à la demande du directeur (« remet comme avant »).** Les routes d'avant sont réinstallées (`dist\sainte_baume_v8_relief`, `dist\sol_jeu_rugosite_33`) ; l'étape 07c, l'option `--profil` de `rugosite_chaussee.py`, `-SansProfilFin` et les ajouts au skill sont retirés de la chaîne (retour au commit 7ebfe95, notes mises à part). Ce qui suit décrit l'essai tel qu'il a été fait. Pour le reprendre : `git show 7b0ac26` ; les versions construites restent dans `dist\sainte_baume_v9_fin` et `dist\sol_jeu_profil_fin`.

Demande du directeur : « une précision transversale similaire à Munster, et qui n'est pas forcément sur les mêmes pans ».

**Ce que dit le relevé laser.** Le MNT LiDAR HD à 0,5 m est relu de bord à bord, tous les mètres, en 41 points ; on retire de chaque profil le meilleur toit à deux pans (scripts d'étude : `Z:\acrxs\construction\telemetrie\profil_travers\mnt_travers.py`, `snr_travers.py`).
- L'écart typique au toit est de 5 mm (médiane de |écart|). Les fortes valeurs sont rares : 6 % des points sont à plus de 30 mm (voitures, bordures, végétation, bandes de vol).
- Ces points écartés, et après un lissage de 4 à 8 m le long de la route, il reste une forme de 6 à 7 mm d'écart type. Le bruit de mesure n'y pèse que 0,6 à 1,1 mm : deux estimations faites sur les mètres pairs et impairs concordent à 0,89-0,95.
- Ordre de grandeur de Munster (4,8 mm). La forme médiane a un sommet arrondi : le milieu est 3,4 mm sous l'arête du toit.
- Le relevé ne distingue pas une vraie déformation d'une erreur systématique du LiDAR (décalage entre bandes de vol). Le lissage et la borne de 20 mm en limitent l'effet.

**Dans la chaîne.**
- Nouvelle étape de données `scripts/07c_profil_travers_fin.py` (n° 71 de `tout_lancer.py`, et première passe de `7_tout_refaire.ps1`). Elle écrit `data/processed/profil_travers_fin.csv`, c'est-à-dire, pour chaque ligne de `chaussee_precise.csv`, l'écart aux deux pans en 21 points.
  - MNT d'origine (`.original.tif` s'il existe) ; ajustement robuste ; points à plus de 30 mm écartés ; lissage gaussien de 4 m.
  - Pans plans retirés une seconde fois. Forme nulle sur 0,3 m à chaque bord, nulle sur les tabliers (raccord de 5 m), bornée à 20 mm (tanh).
- `pc/scripts/rugosite_chaussee.py --profil` remplace, sur la copie de travail, le ruban de l'étape 8 (3 points en travers, 1 rang par mètre) par un ruban de 21 points en travers et 6 rangs par mètre.
  - Le micro-relief s'applique ensuite tel quel aux sommets de ce ruban, sans redécoupage ; l'enrobé des carrefours reste redécoupé en 6 × 6.
  - Bords, tracé et dévers inchangés ; le décor aussi.
  - Les demi-largeurs et dénivelés de chaque ligne sont contrôlés contre le fichier de profil : si 07/07b ont été relancés sans 07c, la construction s'arrête.
- `4_construire.ps1` le passe par défaut si le fichier existe ; `-SansProfilFin` garde les trois points.
- Sans `--profil`, le script redonne la route précédente à l'octet près. La copie de travail de la chaîne est identique à l'octet à la route d'essai.

| Forme mesurée (07c) | La Sainte Baume | Grand Caunet |
|---|---|---|
| Écart aux deux pans : écart type ; p50 / p90 / p99 de \|écart\| | 5,2 mm ; 3,2 / 8,9 / 14,2 mm | 4,5 mm ; 2,7 / 7,5 / 13,0 mm |
| Lignes sans forme (tabliers et raccords, mesure manquante) | 375 sur 17 489 | 233 sur 7 549 |
| Triangles d'enrobé, avant → après (relief compris) | 2 530 692 → 4 209 540 | 1 890 936 (contre 1 166 328) |

**Constructions et installation** (jeu fermé, 27/11 vers 18 h 20). Les deux constructions sont conformes (0 FAIL, copie ALL PASS).
- La Sainte Baume : `Z:\acrxs\unreal\dist\sainte_baume_v9_fin`, soit la route neuve avec le décor v9 et la table en liens durs ; conteneur de 504 Mo contre 480.
- Grand Caunet : `dist\sol_jeu_profil_fin`, construit depuis `essai_gomme_ligne\ir` comme la version précédente.
- Seuls `zz_acrxs_saintebaume_P.*` et `zz_acrxs_grandcaunet_P.*` changent dans `~mods`.
- Retour en arrière : les trois fichiers de `dist\sainte_baume_v8_relief` et de `dist\sol_jeu_rugosite_33`.

**Profil relevé sur la route construite** (outil du § 24.17), médianes :

| | Munster | SB relief | SB fin + relief | GC relief | GC fin + relief |
|---|---|---|---|---|---|
| Écart au meilleur toit | 4,8 mm | 1,4 mm | **4,1 mm** | 1,4 mm | **3,1 mm** |
| Profils mieux décrits par une parabole que par un toit | 54 % | 13 % | **59 %** | 17 % | **64 %** |
| Pli au milieu | 1,40 % | 1,46 % | 0,44 % | 0,88 % | 0,17 % |
| Pente en travers sur 0,6 m, écart type | 2,5 % | 1,3 % (lisse) | 1,5 % | — | — |

**Mesure au pilote automatique** (`auto_sbf_1`, `auto_gcf_1` : même voiture, mêmes réglages et même parcours que `auto_sbr_1` et `auto_gc_rug33_1`), entre 50 et 100 km/h :

| | SB relief | SB fin + relief | GC relief | GC fin + relief | Munster |
|---|---|---|---|---|---|
| Variation rapide de la charge avant, p50 | 9,8 % | **9,2 %** | 9,6 % | **9,0 %** | 9,1 % |
| `gVibrations`, p50 | 0,348 | **0,330** | 0,339 | **0,332** | 0,335 |
| Pneu avant : \|Fy\|/charge à 1-2° | 0,544 | 0,528 | 0,540 | 0,525 | 0,536 |
| Force au volant, part rapide, tout le passage | 0,042 | **0,028** | 0,024 | 0,023 | 0,018 |
| Idem, braquage calme du pilote | 0,0057 | 0,0060 | 0,0060 | 0,0079 | 0,0052 |
| Braquage du pilote, part rapide (p50) | 0,0146 | **0,0091** | 0,0047 | 0,0063 | 0,0040 |

**Lecture.**
- La chaussée a maintenant 21 points en travers, comme Munster en a environ 14 sur sa largeur plus faible. Les points ne sont plus sur deux pans : sommet arrondi dans 59 à 64 % des profils, et un écart au toit de 3 à 4 mm, contre 4,8 mm à Munster.
- La texture reste celle de Munster ; charge et vibrations s'en rapprochent même un peu. La courbe du pneu ne change pas (écarts de l'ordre de la dispersion entre passages).
- À La Sainte Baume, le pilote braque bien plus calmement qu'avec le relief seul (0,0091 contre 0,0146, près de la route lisse à 0,0083). La part rapide au volant sur tout le passage retombe donc de 0,042 à 0,028. Le doublement noté au § 24.16 venait en partie du relief posé sur deux pans, redécoupés à 0,53 m en travers.
- Au Grand Caunet, le volant en braquage calme est un peu plus vif qu'avant (0,0079 contre 0,0060 et 0,0052 à Munster). L'échantillon est petit (331 points, 3 % du passage) et le parcours a eu 4 réapparitions au lieu de 3. À confirmer au volant.
- À juger au volant : la route doit paraître plus « vivante » en travers, sans être plus glissante ni plus agitée.

## 24.19 Version 0.7 du jeu : le souci d'adhérence semble résolu (28/11/2026)

Le 27/11/2026, le jeu est passé à la 0.7 (build 26756580 ; `skill-speciale-rallye/mise_a_jour_jeu/LISEZMOI.md` § 9). Kunos annonce une maniabilité revue « sur toutes les voitures, surfaces et météos », appuyée sur des données réelles et un pilote WRC, ainsi qu'un retour de force revu. Les fichiers le confirment :

- l'enrobé `PM_SurfaceTarmacSmooth` reçoit de nouveaux paramètres de frottement (`SurfaceFactorDry`, `FrictionRain`, facteurs mouillé et neige ; réductions par la pluie et la neige revues) ;
- le registre des surfaces (`DA_PhysMaterialsMappingCommon`) revoit ses pourcentages d'adhérence (`GripLevelToGripPercentage`) ;
- les types du modèle de pneu changent (`TyreModelSurfaceEntry`, `TyreModelSurfaceMod`, `FrictionParams`, `RollingThermalParams`, `SurfaceRoughnessParams`).

Nos routes physiques utilisent l'enrobé du jeu : elles en profitent sans changement de notre part. Elles ont été reconstruites sur la 0.7 par la même chaîne, micro-relief de 3,3 mm compris.

**Constat du directeur, au volant, le 28/11/2026 : la mise à jour semble avoir résolu le souci de grip.** Pas de nouvelle mesure au pilote : il les juge inutiles. Les mesures et comparaisons de ce document (§ 24.5 à 24.18), comme celles de docs/22 et docs/23, valent pour la 0.6 : ce ne sont plus des références en 0.7.

Conséquences :

- la recherche sur l'adhérence est close ;
- le micro-relief (§ 24.16) reste dans la chaîne tel quel ;
- les pistes de ce document ne sont à reprendre que sur nouvelle demande.

## 24.7 Pistes notées avant l'essai

1. Une table d'essai avec la météo Wales et `OptimalAirTemperature` à 5 °C (ne change que la table).
2. Des secteurs en Gravel (ne change que la table).
3. Le profil : un lissage léger, au prix de la fidélité au relevé laser (non recommandé sans mesure préalable).
