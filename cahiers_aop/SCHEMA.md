# Export des cahiers des charges AOP - schéma v1

Un fichier `appellations/<slug>.json` par appellation (307), plus `index.csv` (une ligne par appellation).
Source unique : Bulletin officiel du ministère de l'Agriculture (BO Agri). PDF et texte intégral non redistribués : `pdf_url` et `pdf.sha256` servent de preuve, les sections utiles restent dans les champs `brut`. Licence Ouverte Etalab 2.0.

## Champs d'un JSON

| Champ | Contenu |
|---|---|
| `schema_version` | Version du schéma (1). |
| `slug`, `nom`, `appellation_id`, `douanes` | Identité de l'appellation (`appellation_id` : identifiant opaque du projet Laureati). |
| `siqo` | `id_appellation` et libellé de l'appellation au référentiel INAO SIQO (jointure par code douane), ou `null`. |
| `statut` | `trouve`, `a_verifier` (PDF en tête de procédure nationale d'opposition, ou PDF retenu inutilisable)  ou `manquant`. |
| `motif_code`, `motif` | Pour `a_verifier` : `pno_en_tete`, `pdf_inexploitable`. Pour `manquant` : `hors_aop`, `mention`, `passe2_non_executee`, `passe2_sans_titre`. |
| `cahier.methode` | `passe1_objet_bo` (OBJET de la liste BO nommant l'appellation) `passe2_titre_pdf` (titre ou chapitre I du PDF) ou `source_hors_bo` (copie tierce déclarée dans `data/hors-bo.jsonl`, avec `source` et `fichier` ; texte éventuellement issu d'un OCR). |
| `cahier.recherche`, `cahier.via` | Terme cherché ; `nom` ou `mere` (appellation mère d'une dénomination complémentaire). |
| `cahier.bo_uuid`, `page_url`, `pdf_url` | Acte retenu et URL du PDF effectivement lu. Si le téléchargement BO est inexploitable, le registre peut fournir une copie PDF : même identifiant BO, même date d’homologation, titre concordant et empreinte vérifiée. `page_url` conserve alors la fiche BO ; `pdf_url` pointe vers la copie. |
| `cahier.type_bo`, `date_bo`, `objet`, `groupe` | Type BO (« Cahier des charges », parfois « Avis »), date BO, OBJET, cahier groupé. |
| `cahier.acte` | `date` (homologation), `date_source` (`legifrance_ou_objet`, `titre_pdf` ou `date_bo` par défaut ; `date` peut être nul, l'index prend alors la date BO), liens `legifrance`. |
| `cahier.nom_en_tete_pdf`, `pno_en_tete_pdf` | Contrôles du PDF : nom en tête ; mention de procédure nationale d'opposition. |
| `cahier.pdf` | `sha256`, `taille_octets`, `pages`. |
| `champs.portee`, `avertissement` | `appellation`, ou `appellation_mere` : dénomination complémentaire décrite par le cahier entier de son appellation mère, non restreint. |
| `champs.segment` | `unique`, `groupe_isole` (cahier isolé dans un PDF groupé), `groupe_non_isole`, `sans_chapitre`. |
| `champs.sections_trouvees` | Sections du chapitre I repérées : `couleur`, `aires`, `encepagement`, `rendements`. |
| `champs.couleurs_types` | `valeurs` : `couleurs` (blanc, rouge, rose, gris), `types` (tranquille, mousseux, doux…) ; `brut` : texte de la section III. |
| `champs.aire_geographique` | `valeurs` : `departements`, `communes`, `n_communes` ; `brut` : section IV 1°. |
| `champs.encepagement` | `valeurs` : blocs `{contexte, couleurs, principaux, accessoires, complementaires, cepages}`, `sous_convention` (variétés d'intérêt à fin d'adaptation, ou cépage cité « sous réserve de … convention »), chaque cépage `{nom, couleur_baie}` (N, B, G, Rs, Rg) ; un tableau « couleur des vins » est lu ligne par ligne, puis relu en colonnes si les couleurs restent mêlées (étiquette « Vins rouges et rosés », mention de vin doux naturel, ou type admis d'après le III) ; une ligne propre à une dénomination porte `denomination` ; un cépage admis sous condition (« pour les parcelles plantées avant le 31 juillet 1994 ») porte `condition` ; un bloc dont les couleurs restent mêlées porte `couleurs_melees: true` ; `brut` : section V 1°. |
| `champs.rendements` | `valeurs` : `rendement` et `rendement_butoir`, listes `{libelle, hl_ha}` ; `brut` : section VIII ; `lignes_propres: true` pour une dénomination (lignes qui la citent seules). |
| `champs.regles` | Règles de production du chapitre Ier. `valeurs` (clés présentes seulement si repérées) : `densite_min_pieds_ha`, `ecartement_rangs_max_m`, `degre_naturel_min_pct` (`min`, `max` : plusieurs seuils selon couleur ou mention), `degre_total_max_pct` (après enrichissement), `vendange_manuelle`, `modes_taille`, `yeux_max_par_pied`, `irrigation` (`interdite`, `autorisee`), `enrichissement` (`interdit`, `encadre`), `elevage_min_mois` (plus petite durée citée), `sucres_max_g_l` (`min`, `max` des teneurs maximales en sucres fermentescibles, tous types de vin et vins de base confondus), `degre_acquis_min_pct` (`min`, `max` des titres acquis minimaux). `brut` : extrait de contexte par clé. Extraction par expressions régulières, non relue : une clé absente ne prouve pas l'absence de la règle. |
| `date_export` | Horodatage UTC de l'export. |

Chaque champ garde `brut` : en cas de doute, la section d'origine prime sur `valeurs`.

## Limites connues

- « Dernier cahier » = document BO le plus récent nommant l'appellation ; aucun recoupement INAO ni Légifrance exhaustif.
- Cahier groupé : le PDF couvre plusieurs appellations ; `champs` porte sur le segment isolé de l'appellation.
- Extraction par règles sur `pdftotext -layout` : libellés de rendement parfois bruités ; communes absentes si l'aire est rédigée sans liste.
- Justesse mesurée le 2026-12-07 sur le même échantillon relu en entier (1 014 cellules) : précision 89 % (appellations propres 91 %, dénominations `appellation_mere` 68 %). Verdicts et méthode : `mesures/2026-12-07/` du dépôt.
- Justesse mesurée le 2026-12-01 sur 30 cahiers (graine 20261201), 13 champs par couleur, 999 verdicts : précision 69 % avant correction, 86 % après (appellations propres 84 → 86 %, dénominations `appellation_mere` 44 → 86 %). Détail par champ et par portée : `README.md` et `vins/site/cahier_justesse.json` de Laureati.
- Dénomination complémentaire (`portee: appellation_mere`) : `cepages`, `cepages_roles`, `types`, `n_communes`, `densite_min_pieds_ha`, `degre_naturel_min_pct`, `degre_naturel_max_pct`, `vendange_manuelle`, `enrichissement`, `elevage_min_mois` et `regles` sont vides dans `appellation_couleur.csv` (`qualite.omis_portee_mere` liste les champs vidés) : l'extraction les lit dans le cahier de l'appellation mère entier. Exception : une dénomination qui a ses propres lignes au tableau d'encépagement de la mère (Côtes de Provence Fréjus, Pierrefeu…) publie ces cépages, et seules les couleurs de ces lignes. Rendements : le texte brut est conservé ; seules les lignes qui citent la dénomination entre guillemets (seule ou dans un groupe) lui sont attribuées, les lignes de la mère et des autres dénominations sont écartées ; une ligne sans couleur ne remplit aucune colonne chiffrée, car les couleurs du tableau sont celles de la mère ; elle reste au détail. Sans ligne propre, les trois colonnes de rendement restent vides ; un tableau mal découpé se corrige par `corrections/corrections.csv` (`qualite.rendement: correction`).
- `via: mere` n'est posé que si la mère a un autre nom que l'appellation (Sancerre, Châteauneuf-du-Pape et sept autres ne sont plus classés par erreur en dénomination).
- `mise_en_marche` (contrat 1.7.0, JSON par couleur) : première mise en marché à destination du consommateur du vin sans mention. `regime: general` si le cahier renvoie à l’[article D645-17 du code rural](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000048009243) : 15 décembre de l’année de récolte (avançable au 1er décembre). `regime: cahier` si une date est donnée, avec `echeance` dans les termes du cahier. `mois_apres_recolte` compte depuis le 1er octobre, arrondi au mois (15 décembre : 2 ; 31 mars suivant : 6). `primeur: true` signale une mention « nouveau » ou « primeur » au cahier (troisième jeudi de novembre), sans remplacer la date ordinaire ni garantir cette mention pour chaque couleur.
- La fiche conserve la section dans `champs.mise_en_marche.brut`. La date commune vaut pour toutes les couleurs du cahier sauf disposition propre ; une dénomination doit être nommée dans la ligne de la mère. Section absente, illisible ou ambiguë : cellule vide, sans présomption de régime général. Méthode `regle` et citation dans `qualite.mise_en_marche` et `faits.csv`. Ni la circulation entre entrepositaires ni la fin d’élevage ne valent date de mise en marché.
- `elevage_min_mois` : durée en mois seulement ; une échéance datée (« jusqu'au 31 mars de l'année suivante ») reste dans `regles.elevage_echeance`, sans conversion ; les durées de conservation sur lies (mousseux) et « dont N mois » sont écartées. Le complément lu par modèle (`lectures.json`) écarte les mêmes cas (échéance datée, « dont N mois », conservation en bouteilles ou sur lies) d'après sa citation ; l'élevage des mousseux compté depuis le tirage est gardé.
- Cépages : une seule graphie par cépage et par appellation, celle qui garde accents et tirets (« sémillon », « cabernet-sauvignon ») ; un cépage unique sans code de baie (« issus du cépage pinot noir ») est lu, `couleur_baie` vide ; les variétés annoncées « sous réserve de … convention … : » avant leur liste sont `sous_convention`.
- Types : seuls les groupes de la section couleurs et types comptent (`sec`, `doux`, `liquoreux` cités ailleurs ne sont pas lus) ; les vins doux naturels désignés par une mention de teinte rejoignent leur couleur (« grenat », « tuilé » : rouge ; « ambré » : blanc).
- `n_communes` : aire géographique seule, hors aire parcellaire et aire de proximité immédiate.

## index.csv

Une ligne par appellation : `slug`, `nom`, `statut`, `motif_code`, `date_acte`, `date_source`, `methode`, `via`, `bo_uuid`, `pdf_sha256`, `pdf_url`, puis un résumé des champs : `champs_segment`, `couleurs`, `n_communes`, `n_cepages`, `n_rendements`, `n_butoirs`.

## appellation_couleur.csv

Une ligne par appellation × couleur (`rouge`, `rose`, `blanc`, `gris`, `effervescent`, ou `non_renseignee` si aucune couleur n'est identifiée). Généré par `cahiers-aop table` ; les champs en JSON sont sérialisés en texte. Une couleur est retenue si le cahier, le référentiel INAO SIQO ou les volumes Douanes la signalent.

| Champ | Contenu | Grain d'origine |
|---|---|---|
| `appellation_id`, `couleur`, `slug`, `nom` | Clé et identité | |
| `regions` | Régions viticoles (liste JSON) | appellation |
| `signe`, `delegation_inao`, `produits_siqo` | Signe (AOC/AOP), délégation INAO, nombre de produits SIQO de cette couleur | appellation, produits par couleur |
| `cahier_statut`, `cahier_date_acte`, `cahier_pdf_url`, `couleur_au_cahier` | Cahier retenu ; la couleur figure-t-elle au cahier (1 ou 0) | appellation |
| `cepages`, `rendement_hl_ha`, `rendement_butoir_hl_ha`, `rendements`, `n_communes` | Cépages et rendements du cahier ; une ligne « Vins rouges et rosés » vaut pour chaque couleur nommée ; lignes de jeunes vignes écartées ; ligne tranquille préférée à la ligne mousseux de même couleur. Pour un cahier propre, plusieurs lignes de même valeur sont retenues ; sinon les lignes de mention ou sous-niveau sont écartées si les lignes restantes donnent une valeur unique. Si l'ambiguïté persiste, le rendement reste vide. | couleur si le cahier distingue, sinon appellation |
| `cahier_portee`, `cahier_mere_nom` | Portée du cahier lu : `appellation` (cahier propre) ou `appellation_mere` (dénomination complémentaire régie par le cahier de sa mère, dont `cahier_mere_nom` donne le nom) ; vide sans cahier | appellation |
| `cepages_roles` | Cépages de la couleur avec leur rôle : liste `{nom, role, couleur_baie}` (plus `condition` pour un cépage admis sous condition), `role` parmi `principal`, `accessoire`, `complementaire`, `sous_convention`, `unique` (cépage seul d'une liste sans rôle) ou vide si le cahier ne distingue pas ; un même nom peut figurer deux fois avec deux couleurs de baie (grenache N et grenache B). Variétés sous convention comprises (absentes de `cepages`). Une liste sans couleur vaut pour toutes les couleurs, cépages d'une autre teinte compris (pinot noir du Champagne blanc) ; un bloc aux couleurs mêlées (plusieurs listes de cépages principaux non attribuées) ou une couleur absente du cahier est filtré par la couleur de la baie, sans rôle publié hors `sous_convention` | couleur si le cahier distingue, sinon appellation |
| `densite_min_pieds_ha`, `degre_naturel_min_pct`, `degre_naturel_max_pct`, `vendange_manuelle`, `irrigation`, `enrichissement`, `elevage_min_mois`, `regles` | Règles de production (voir `champs.regles`) | appellation |
| `mentions` | Mentions citées au chapitre Ier du cahier (JSON) : `primeur`, `vendanges_tardives`, `selection_grains_nobles`, `premier_cru`, `grand_cru`, `sur_lie`, `clairet`, `rancio`, `hors_d_age`, `ambre`, `tuile`, `grenat`, `methode_ancestrale`, `vin_jaune`, `vin_de_paille` ; présence du mot dans le texte, sans rattachement à une couleur ni preuve d'autorisation | appellation |
| `types` | Types de vin admis pour cette couleur (JSON) : `tranquille`, `mousseux`, `petillant`, `sec`, `demi_sec`, `doux`, `moelleux`, `liquoreux`, `vin_doux_naturel` ; chaque groupe « vins … » de la section couleurs et types du cahier relie ses types à ses couleurs ; la ligne `effervescent` reçoit `mousseux` et `petillant` ; liste vide si le cahier ne cite aucun type pour la couleur | couleur |
| `date_creation`, `date_creation_approximative`, `date_creation_source` | Première reconnaissance, ISO jour ou année ; approximative signalée | appellation |
| `surface_moy_ha` | Surface moyenne déclarée (Douanes, campagnes publiques) | appellation seulement |
| `volume_moy_hl`, `campagnes` | Volume annuel moyen par couleur (Douanes) ; vide pour le gris et quand la répartition est exclue | couleur |
| `aire_diametre_km`, `aire_departements`, `aire_communes_inao`, `aire_source` | Étendue de l'aire d'après la liste officielle des communes de l'INAO (data.gouv.fr) et les centres de communes (geo.api.gouv.fr) : plus grande distance entre deux centres de communes, nombre de départements et de communes ; `aire_source` : `nom` (aire de l'appellation) ou `mere` (aire de l'appellation mère, écartée quand le cahier de l'appellation liste un nombre de communes qui en diffère de plus de 2 communes et de plus de 2 %) ; vide si aucune aire n'est rattachée. Préférer ces colonnes à `n_communes`, extrait du cahier et parfois incomplet. | appellation |
| `surface_couleur_ha`, `volume_couleur_hl`, `rendement_effectif_hl_ha`, `douanes_campagnes`, `douanes_perimetre` | Surface en production et volume total produit par couleur (Douanes, déclarations de récolte, moyenne des campagnes publiées), rattachés par code produit INAO/Douanes : appellation et ses dénominations (premiers crus...) réunies ; rendement effectif = volume divisé par surface de la même couleur. Vides pour le gris, l'effervescent et les produits soumis au secret statistique, et pour une dénomination qui partage l'identifiant SIQO de son appellation (dénominations de Côtes de Provence, de Bourgogne...) : seule l'appellation dont le nom est celui du SIQO porte ces mesures, qui couvrent aussi ses dénominations. Les volumes comprennent les volumes non commercialisables. | couleur |
| `qualite` | Provenance et grain de chaque valeur (JSON) ; `origine_modele` liste les clés de règles complétées par le second lecteur | |
| `contrainte_score`, `contrainte_composantes` | Indice de contrainte (100 - diversité) et note de chaque dimension (D1, D2, D3) | couleur |
| `diversite_score`, `diversite_p10`, `diversite_p90`, `diversite_rang`, `diversite_rang_p10`, `diversite_rang_p90`, `diversite_confiance` | Diversité réglementaire potentielle, intervalles de score et de rang, population (`reference` ou `basse`) ; voir ci-dessous | couleur |

### Repères appellation × couleur

Calculés uniquement pour les lignes affichables (cahier trouvé, couleur présente). Les rangs de taille et les médianes de rendement sont calculés par couleur rouge, rosé ou blanc, jamais gris ou effervescent. Le centile est la proportion de valeurs strictement inférieures ; les bandes utilisent le centile entier arrondi. Les valeurs manquantes restent vides.

- `taille_centile`, `taille_bande` : rang de surface, bandes `tres_petite`, `petite`, `moyenne`, `grande`, `tres_grande` aux seuils 20, 40, 60, 80.
- `pyramide_niveau` : `denomination` pour un cahier mère, sinon `cru` si le nom de l'appellation porte « premier cru » ou « grand cru » ou si l'aire compte 1 à 3 communes (une simple mention de cru au cahier, comme en Champagne ou à Chablis, ne suffit pas), `locale` de 4 à 40, `sous_regionale` de 41 à 150, `regionale` au-delà. Approximation fondée sur le nom et l'aire de l'appellation.
- `contrainte_bande` : tercile du rang de diversité dans la population de référence, 1 étant le plus libre ; `incertaine` lorsque l'intervalle de rang couvre trois terciles.
- `rendement_ecart_pct`, `rendement_bande` : écart à la médiane de couleur, `strict` à -10 % ou moins, `genereux` à +10 % ou plus, sinon `median`. `rendement_recolte_pct` : rapport effectif/autorisé.
- `anciennete_annee`, `anciennete_bande` : date exacte ou complément officiel de confiance haute et non hérité d'un parent ; bandes `premieres_aoc` avant 1940, `avant_1970`, `1970_1995`, `apres_1995`.
- `soeurs` : liste JSON d'au plus trois slugs de même couleur dans la population de référence, hors même appellation. Distance : moitié Jaccard sur cépages principaux ou tous les cépages, moitié racine de la moyenne des carrés des écarts des centiles D1, D2, D3, log surface et rendement. Trois dimensions numériques communes au moins ; seuil provisoire 0,35. Égalités triées par slug. Ce rapprochement descriptif ne mesure pas la qualité.
- `patience_mois`, `patience_bande` (contrat 1.8.0) : mois écoulés depuis le 1er octobre de la récolte avant la première mise en marché à destination du consommateur, d'après `mise_en_marche` (régime général : 2) ou une durée minimale d'élevage plus longue (`elevage_min_mois`). Bandes : `regime_general` (2 mois au plus, 15 décembre de la récolte), `quelques_mois` (3 à 6), `pres_d_un_an` (7 à 12), `plus_d_un_an` (au-delà). Vide sans l'une ni l'autre donnée : l'absence ne prouve pas l'absence de règle. Une échéance d'élevage datée (`regles.elevage_echeance`) n'est pas une date de mise en marché et n'est pas comptée.
- `recolte_ecart_pct`, `recolte_bande` (contrat 1.9.0) : récolte moyenne réelle (`rendement_effectif_hl_ha`, Douanes) comparée à la médiane nationale des appellations de même couleur, en pourcentage arrondi ; bandes `basse` (10 % ou plus en dessous), `mediane`, `haute` (10 % ou plus au-dessus). Fait mesuré, sans interprétation : la récolte dépend du climat, des sols, des cépages, des millésimes et des pratiques, et ne mesure ni la qualité ni un choix de production. Préféré au ratio `rendement_recolte_pct`, qui dépend surtout des aléas des campagnes. Les campagnes publiées (2021 à 2024) comprennent des années de gel et de grêle.

### Second lecteur

`cahiers_aop/data/lectures.json` porte, par appellation, les valeurs lues par un modèle de langage dans le chapitre Ier du cahier (degré naturel et acquis minimum, sucres fermentescibles maximum, élevage minimum), chacune avec sa citation. Une valeur n'est gardée que si sa citation figure mot pour mot dans le texte du cahier et contient le nombre lu. La lecture n'est reprise que si l'empreinte `sha256` du PDF lu est celle du cahier exporté. Elle complète une règle absente, sans jamais remplacer une valeur extraite par règles. Justesse relue sur un échantillon aléatoire de 25 valeurs : 25 conformes à leur citation, dont 3 lues dans un tableau dont la mise en page laisse un doute.

### Indice de contrainte et diversité réglementaire potentielle (v1.0)

`diversite_score` (0 à 100) mesure l'**enveloppe de vins que le cahier permet** pour une couleur : 0 pour une enveloppe étroite, 100 pour une enveloppe large. `contrainte_score` en est le complément (`100 - diversite_score`) : haut pour un cahier très contraignant. C'est une estimation au mieux à partir du texte réglementaire, pas une mesure des écarts en bouche ni de la pratique des producteurs. Depuis le contrat 1.3.0, `contrainte_score` suit cette méthode ; l'ancien indice à neuf composantes est retiré.

Trois dimensions, à poids égaux (`contrainte_composantes` donne leur note) :

| Dimension | Variables | Grain |
|---|---|---|
| D1 assemblage | nombre de cépages permis pour la couleur | couleur |
| D2 style | nombre de types de vin permis pour la couleur ; écart entre les teneurs maximales en sucres citées | couleur ; appellation |
| D3 terroir | plus grande distance entre deux communes de l'aire INAO (`aire_diametre_km`) | appellation |

Chaque variable devient un rang centile, calculé sur la **population de référence** : lignes dont la couleur figure au cahier et dont le cahier est propre à l'appellation, soit 339 lignes. Une variable au grain appellation y compte une fois par appellation, quel que soit son nombre de couleurs. Une dimension est la moyenne de ses variables connues ; le score est la moyenne des dimensions connues. D1 et D2 sont exigées, sinon le score reste vide ; aucune valeur n'est imputée. Les lignes hors population sont notées sur la même échelle, sans rang, avec `diversite_confiance = basse` (cahier de l'appellation mère, couleur absente du cahier).

Robustesse, sans calibration par un expert : 400 scénarios, tirés avec une graine fixe, font varier les poids (Dirichlet), la normalisation (rang centile ou min-max du logarithme), l'agrégation (arithmétique ou géométrique), retirent une dimension une fois sur quatre et décalent une valeur sur dix (erreur de lecture simulée). `diversite_p10` et `diversite_p90` bornent le score sur les scénarios de même échelle (largeur médiane 13 points) ; `diversite_rang_p10` et `diversite_rang_p90` bornent le rang sur tous les scénarios (largeur médiane 80 places sur 339). Mesures de sensibilité (corrélation des rangs avec le score publié) : agrégation géométrique 0,98, normalisation min-max 0,99, sans D1 0,83, sans D2 0,96, sans D3 0,84. Les dimensions sont peu corrélées entre elles (0,25 à 0,37). Un écart de rang inférieur à l'intervalle publié ne départage pas deux appellations.

Limites : D2 repose surtout sur les types, souvent réduits à « tranquille » ; les sucres citent aussi les vins de base des mousseux ; une dénomination qui reprend le cahier de sa mère en hérite les valeurs. Propriétés vérifiées par `tests/test_indice.py` : sens, indépendance à l'ordre des lignes, grain appellation compté une fois, noyau exigé, déterminisme, rangs de 1 à n.

## faits.csv

Table longue de provenance : une ligne par valeur de `appellation_couleur.csv`. Colonnes : `appellation_id`, `slug`, `couleur`, `champ`, `valeur`, `source` (identifiant de `cahiers_aop/data/sources.yaml`, avec licence et date de mise à jour), `url`, `extrait` (passage du cahier ou précision), `methode`, `confiance`, `collecte`.
`methode` : `officiel` (valeur lue telle quelle dans une source officielle), `regle` (extraite d'un cahier par règles), `modele` (lue par un modèle, citation vérifiée mot pour mot dans le cahier), `calcul` (dérivée). `confiance` : `haute` (source officielle structurée), `moyenne` (règles, relue par échantillon), `basse` (modèle, date approximative, indice).

## controle_eambrosia.csv

Second regard sur le cahier : le document unique publié par l'UE (registre eAmbrosia) comparé à la table, par appellation. Colonnes : `slug`, `gi` (identifiant eAmbrosia), `piece` (pièce PDF lue), `date_document_unique`, `date_acte` (cahier exporté), `champ`, `table`, `document_unique` (JSON), `accord` (1 ou 0). Champs comparés : `rendement_butoir_hl_ha` (le rendement maximal du document unique est le rendement butoir du cahier ; accord si toutes les valeurs de la table y figurent), `densite_min_pieds_ha`, `degre_naturel_min_pct` (plus petite valeur), `cepages_principaux_absents_de_la_table`. Un document unique antérieur au cahier en vigueur explique une partie des écarts : comparer `date_document_unique` et `date_acte`. Rattachement par nom ou par appellation mère : une dénomination est comparée au document unique de sa mère. Régénéré par `python -m cahiers_aop.eambrosia [--collecter]`, et avec la table quand le cache local existe.

## Contrat de consommation

`cahiers_aop/data/contrat.json` liste les colonnes stables de `appellation_couleur.csv` avec leur type (`texte`, `entier`, `reel`, `json`), la clé (`appellation_id`, `couleur`) et une version sémantique. Ajouter une colonne change la version mineure ; retirer, renommer ou retyper une colonne change la version majeure et doit d'abord figurer dans `deprecie` pendant une version mineure. Un consommateur qui épingle une révision peut vérifier ce fichier avant de monter l'épingle.

## inventaire.csv

Inventaire des appellations de boissons publiées par l'INAO (référentiel SIQO du 2025-12-31) : 501 appellations, dont AOP, IGP et mentions géographiques. Colonnes : `id_appellation_inao`, `appellation`, `secteur` (`vin`, `cidre-poire`, `spiritueux`), `signe`, `delegation_inao`, `categories` (JSON : catégorie INAO et nombre de produits), `produits`, `aire_communes_inao` et `aire_diametre_km` (quand une aire est rattachée par le nom), `perimetre_dans_le_depot` (1 si l'appellation a une fiche et des lignes dans `appellation_couleur.csv`), `slug`. Sert à mesurer ce que le dépôt couvre ; un libellé d'artefact (`-------LR`) est conservé tel que publié par l'INAO.
