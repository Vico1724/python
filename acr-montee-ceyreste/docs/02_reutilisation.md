# 02 - Ce qui vient du Grand Caunet, ce qui est neuf, ce qui est paramétré

Origine de toutes les copies : dossier `acr-grand-caunet/` du dépôt, branche `claude/epic-shannon-a8f6rp`, **commit `f93fded4d9e10cc2a6e50bb898c3fd38438ba12f`** (17/11/2026). Ce dossier n'est ni modifié ni lu par la montée : le projet est autonome (vérifié en le rendant inaccessible pendant une reconstruction complète, voir `ETAT.md`).

## 1. Recouvrement des tracés

Aucun tronçon commun (D3 pour la montée ; D3D puis D1 pour l'ES du Grand Caunet). Contact en un point : carrefour D3/D3D = PK 3746 de la montée = PK −183 du Grand Caunet. Il n'y avait donc ni chaussée, ni parois, ni glissières, ni mobilier relevés à reprendre : tout ce qui est propre au lieu a été recalculé (IGN), et ce qui ne se calcule pas (glissières, parapets, parois, mobilier, carrefours) reste **à relever** sur vidéo ou photos.

## 2. Données copiées (dans `data/reference/`)

| Fichier ici | Fichier d'origine | Nature |
|---|---|---|
| `matieres_du_jeu.json` | `acr-grand-caunet/data/reference/matieres_du_jeu.json` | matières physiques et matériaux lus dans le jeu (build 25170642) |
| `catalogue_jeu_25170642.txt.gz` | idem | catalogue des archives du jeu (noms seulement) |
| `acr_paks_build_25170642.csv` | idem | tailles d'archives, contrôle de version (0_controle) |
| `aspect_chaussee.json`, `marquage_route.json` | idem | aspect et marquage de l'enrobé (jugés en jeu sur le Grand Caunet) |
| `ressources_cc0.json` | idem | textures CC0 (Poly Haven) et crédits |
| `zone_depart.json` (objet « parking » seulement) | `acr-grand-caunet/data/reference/zone_depart.json` | emprise Lambert-93 du parking du Grand Caunet, aplani et utilisé comme parc d'assistance (au bout de la route modélisée) |
| `ouvrages_parapets.json` (rubrique `types`), `glissieres.json` (`geometrie`, `jeu`), `carrefours_annexes.json` (`balisage_par_defaut`) | fichiers de même nom | types, géométrie et noms des maillages du jeu ; **aucune position** reprise |

Kit PC (`pc/`) copié de `acr-grand-caunet/pc/` : `scripts/` (sauf ajouts ci-dessous), `patches/` (retouches d'ACR Extra Stages, inchangées), `etape2_unreal/{scripts_pc, scripts_editeur, outils, projet}`, `factices.json`, `elements_jeu_utiles.json`, `hauteurs_maillages.json` et, dans `etape2_unreal/releves/`, les seuls relevés **du jeu** (`acteurs`, `maillages_arbres`, `maillages_vegetation`, `materiaux_maitres`, `niveau_hote`, `profils_arbres`, `textures`, `variantes`). Le relevé de placement du Grand Caunet n'est **pas** copié : celui de la montée sera relevé après sa propre route physique.

Non copiés : vidéos, relevés vidéo et de reconnaissance, corrections de chaussée, parois, mobilier, aires et pistes, notes retouchées, calages en jeu (tout est propre au Grand Caunet), docs.

## 3. Scripts copiés et adaptés (`scripts/`)

Les 37 scripts de la chaîne (01 à 25 et modules) sont copiés. Principe : **les valeurs propres au lieu sont lues dans `epreuve.json`** (`acr_geo.param`), avec pour défaut la valeur d'origine ; rien n'est réécrit. Changements par rapport à l'origine (lignes de diff entre parenthèses) :

- `acr_geo.py` (35) : racine = dossier du projet ; `epreuve.json` ; `fichier_ref()` (lecture de `data/reference`) ; emprise et fichier officiel paramétrés ; `ouvrir_csv()` (.csv ou .csv.gz).
- `02_trace_es.py` (33) : routes, noms, calage **sans PK officiels** (origine = projection du départ).
- `06_figures.py` (20), `07_chaussee_precise.py` (28) : titres, légendes, étendue traitée, point de fin, extraits ; pas d'extrait au-delà de l'arrivée.
- `09_export_stage_ir.py` (50) : identifiant, lieu, temps intermédiaires, point d'arrêt, sortie du parc ; **contrôle du sens des notes par cap cumulé** (le contrôle d'origine se trompait sur les épingles de plus de 180°, absentes du Grand Caunet).
- `10_semis_arbres.py` (25) : extraits de contrôle tolérants à une formation absente ; arbustes toujours compressés.
- `11_route_ouvrages.py` (47) : ouvrages d'une seule route (`route_par_defaut`), vues de rendu paramétrées.
- `15_vues_decor.py` (14) : vues lues dans `epreuve.json`, temps vidéo facultatif.
- `16_paquet_unreal.py` (30) : nom du niveau (`MonteeCeyreste`), PK de contrôle, essai E3, relevé de placement propre.
- `regles_arbres.py` (37), `aplanissements.py`, `mobilier.py`, `pierres_calcaires.py`, `calage_reco.py`, 17 à 25 : lecture des relevés par `fichier_ref`, racine du projet.
- 08, 13, 14 : nom du générateur glTF seulement.

## 4. Kit PC adapté (`pc/`)

- `commun.ps1` : identifiant `ceyreste_rally_01_route_0`, conteneurs `zz_acrxs_ceyreste_P` et `zz_acrxs_ceyreste_table_9_P`, décor `zz_cey_cey_P`, noms affichés `pc/config/noms-ceyreste.toml`, **atelier propre** (`ACR_ATELIER`, sinon `<disque du jeu>\acrxs_ceyreste`), jeu par `ACR_JEU`.
- `4_construire.ps1`, `6_table_asphalte.ps1`, `0_controle.ps1`, `7_tout_refaire.ps1` : noms et chemins de la montée.
- `5_installer.ps1` : jusqu'au 26/11/2026, refusait d'installer si un conteneur du Grand Caunet était en place (renvoi à la bascule). Depuis le 27/11 : mode ajout, voir § 7.
- **Neufs** : `bascule_vers_ceyreste.ps1`, `bascule_vers_grand_caunet.ps1` (voir `ETAT.md`, coexistence ; ancien montage seulement depuis le 27/11).
- `etape2_unreal/` : `repere_unreal.py` porte la racine, le lieu, le nom du niveau et le relevé de placement ; `chaine_decor.ps1`, `cuire_et_empaqueter.ps1`, `relire_decor.py`, `relever_placement.py`, `liste_factices.py`, `zones_decor.py`, `decor_hybride.py`, `construire_niveau.py` les utilisent ; préfixe de conteneur `zz_cey_`.

## 5. Neuf

`epreuve.json`, `data/reference/montee_ceyreste_officiel.json`, `lignes_es.json`, versions vides ou partielles des relevés de site, `pc/config/noms-ceyreste.toml`, les deux scripts de bascule, la documentation.

## 6. Écarts connus avec le Grand Caunet

- Pas de vidéo : lignes, largeurs, parois, glissières, parapets, carrefours et mobilier non relevés.
- Le point intermédiaire `INTER_JEU` (PK 1500) et la zone d'arrêt `ARRET` (PK 3700) n'existent pas sur l'épreuve réelle : ce sont des points techniques pour le format du jeu.

## 7. Reprise du 27/11/2026 : améliorations du Grand Caunet (builds 22 à 25) et de La Sainte Baume (cycles 1 à 8)

Sources lues : `git log c156fc1..origin/sainte-baume` sur `acr-grand-caunet/` et `skill-speciale-rallye/` ; docs 18 à 24 et `resume_session_16_22_11.md` du Grand Caunet ; `SKILL.md`, `references/pieges.md`, `generalisations.md`, `valeurs_calibrees.md`, `hote_munster/LISEZMOI.md`, `scripts/creer_speciale.py`, `installer_auto.ps1` du skill ; `LISEZMOI.md`, `DECISIONS.md`, `RAPPORT.md`, `REPRISE.md`, `STRATEGIE_RENDU.md` de La Sainte Baume ; comparaison fichier par fichier de `pc/` et `scripts/` des trois projets. Les trois dossiers sources n'ont pas été modifiés. Méthode pour les fichiers de `pc/etape2_unreal/` : fusion à trois voies (`git merge-file`), base = le Grand Caunet au commit d'origine `f93fded`, « nous » = la montée, « eux » = La Sainte Baume (noms ramenés à ceux du Grand Caunet), puis noms de la montée lus dans `epreuve.json` (`R.NOM_NIVEAU`).

**Statut** : *portée* = reprise telle quelle ; *adaptée* = reprise avec les noms ou le montage de la montée ; *non applicable* ; *non portée* (avec la raison). Rien de ce qui est côté PC n'a été exécuté pour la montée (pas de Windows ici).

| Amélioration (origine) | Statut | Où, et comment |
|---|---|---|
| Mode ajout : copie de Hafren South par spéciale (GC docs/20 § 20.1-20.8, vu en jeu) | adaptée | `commun.ps1` (`IdAjout` = `pc.id_ajout` = `Ceyreste`), `4_construire.ps1` (fusion GC), `ajout_copie.ps1` (copie) ; conteneurs gardant les noms de la montée |
| Plus de bascule avec le Grand Caunet | adaptée | niveau, cellule de décor et conteneurs propres : la bascule n'a plus d'objet ; `bascule_*.ps1` gardés pour l'ancien montage (`-AncienMontage`) ; seule la table du menu reste partagée |
| Rallye commun « Sainte Baume Rallye » (spéciale ajoutée, table commune du GC) | adaptée | `5_installer.ps1 -Table Commune` (auto si la table du GC est installée) : dépôt de `ceyreste.json` dans `speciales_ajoutees` et `6_table_asphalte.ps1` du GC, comme `installer_auto.ps1` |
| Table du menu sans le Grand Caunet | neuve | `6_table_asphalte.ps1` réécrit : table autonome (tables du jeu, lieu Alsace, spéciale modèle Munster, variante de Hafren en asphalte) ; l'ancien script devient `6_table_ancien_montage.ps1` |
| Rallye propre (lieu, logo, fond, plaques ; GC docs/19, retouches 0007/0009/0010) | non portée par défaut, proposée | les autres spéciales rejoignent le rallye commun ; `rally-tables` demande les lignes modèles du mod BioBio. Proposition : `pc/scripts/rallye_ceyreste.json` (« Montées historiques de Provence ») et images neutres faites par script, `pc/etape2_unreal/outils/images_rallye.py` → `ui/T_MonteeCeyresteLogo.png`, `T_MonteeCeyresteFond.png` (aucun logo officiel). Décision 10 de `ETAT.md` |
| Logo officiel du Sainte-Baume Rallye, plaques de la voiture (`logo_sainte_baume.py`, `plaques_voiture.py`) | non applicable | propre au rallye et au directeur ; la montée n'a pas de logo libre |
| Météo Alsace (été) et 30 °C de référence (build 23, vu en jeu) | adaptée | table autonome : spéciale copiée de Munster (Alsace, 30 °C) et `pneus_asphalte.py --meteo Alsace` ; table commune : héritées du GC |
| Pneus et table d'asphalte (`pneus_asphalte.py --derniere`) | portée | `pc/scripts/pneus_asphalte.py` (version GC) |
| Gomme de la ligne idéale de Munster (GC build 25, SB DECISIONS 66) | portée | `scripts/09_export_stage_ir.py`, `IDEALE["gomme"]` ; export régénéré |
| Micro-relief 3,3 mm calé sur Munster (GC docs/24 § 24.15-16, SB DECISIONS 72) | portée | `pc/scripts/rugosite_chaussee.py`, `4_construire.ps1 -Relief` (défaut 3,3 ; 0 = lisse) |
| Officiels et foule de l'arrivée (0008), STOP (0010), rallye (0007, 0009) | portée | `pc/patches/0007` à `0010` (appliquées par `2_recuperer_acrxs.ps1`) |
| Pas de champ de distance sur nos maillages (SB DECISIONS 74, axe 1) | portée | `construire_niveau.py` (fusion SB) |
| Pas d'ombre portée pour chaussée, marquage, raccords (SB DECISIONS 74, axe 2) | adaptée | `16_paquet_unreal.py` : `FAMILLES_SANS_OMBRE` + nappes d'enrobé et de peinture de la famille `depart` |
| Construction incrémentale du décor (SB DECISIONS 73) | portée | `construire_niveau.py --incremental`, `chaine_decor.ps1` (défaut ; `-Complet`), faux module |
| Feuillages « _Proche », vraies bornes des arbres, M_SpeedTree (SB DECISIONS 67-68) | portée | `construire_niveau.py`, `liste_factices.py`, `creer_factices.py`, `outils/relever_vegetation_jeu.py`, `releves/vegetation_du_jeu.json` (relevé du jeu, copié) |
| Composants d'instances en cases de 500 m à 4 km (SB DECISIONS 68) | portée | `construire_niveau.py` |
| Niveaux de détail des parois et falaises (SB DECISIONS 68) | adaptée | `LODS_AUTO` sur `SM_MonteeCeyresteRock_`, `…Cliff` |
| Relais de l'imposteur par groupe (SB DECISIONS 68-71 : tapis 0,4 ; buissons Boxthorn03 0,6) | adaptée | tapis seulement (sans effet ici) ; les buissons de la montée (Willow, Boxthorn à échelle uniforme) gardent les distances du jeu |
| Tapis de garrigue 3D, bois fermés, sol sous la végétation, relief lointain affiné, parois en lits fins (SB cycles 4-6) | non portée | réponses à des défauts vus en jeu sur La Sainte Baume (16,8 km de massif) ; la montée n'a jamais été vue en jeu, et sa chaîne de décor a ses propres relevés (§ 9 à 12 de `03_affinage_reel.md`). À reconsidérer après le premier essai |
| Relecture « CONFORME HORS NIVEAU » au-delà de 1,1 M d'instances (SB DECISIONS 49) | portée | `relire_decor.py` (sans effet attendu : 243 000 instances) |
| Contrôle du placement périmé (SB DECISIONS 24) | adaptée | `7_tout_refaire.ps1` refait l'étape 16 si le relevé du placement change |
| Installation automatique (`installer_auto.ps1` du skill) | adaptée | `5_installer.ps1` (contrôles, versions rangées, attente du jeu, sauvegarde de ce qui est remplacé) et `construire_et_installer.ps1` (commande unique) ; `6_desinstaller.ps1` remet ce qui a été remplacé |
| Hôte Munster (greffe, skill `hote_munster/`, 25/11) | portée en option | `pc/hote_munster/` (copie), `pc/scripts/variante_munster.ps1` ; jamais vue en jeu, hors chaîne et hors paquet du testeur |
| Compatibilité jeu 0.7 | adaptée (prévue, non essayée) | version unique `pc.build_jeu` / `ACR_BUILD` ; `0_controle.ps1` (liste d'archives par build), `3_usmap.ps1 -AutreVersion` ; procédure `guide_pc.md` § 7 |
| Rampe de béton de la zone de départ du GC (`12_carrefours_annexes.py`, `beton_rampe`) | non applicable | matière d'un objet propre à la zone de départ du GC |
| Gomme / études d'adhérence (GC docs/18, 22, 23) | portée (résultats) | gomme de Munster, humidité 0, météo Alsace, `PM_SurfaceTarmacSmooth` déjà en place |
| Relevé Street View à trois vues, plafond de 500 (skill) | non portée | la montée est relevée sur Panoramax (couverture complète) ; pas de clé Google ici |
| Priorité haute des constructions (SB DECISIONS 55) | non portée | surveillant propre au PC du directeur, sans effet sur le résultat |
| Paquet du testeur | neuf | `pc/scripts/paquet_testeur.ps1`, `pc/testeur/`, `docs/NOTICE_TESTEUR.md` |
