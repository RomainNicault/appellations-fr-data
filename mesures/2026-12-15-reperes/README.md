# Repères appellation × couleur : couverture et définition (2026-12-15)

Export mesuré : commit `a29df56` (`export/appellation_couleur.csv`, contrat 1.5.0), 635 lignes.
Mesure : `python -I couverture.py export/appellation_couleur.csv [--json]` ; sortie dans `couverture.json`.

Ce document définit sept repères destinés à situer une appellation × couleur dans le référentiel. Il précède leur calcul : aucune colonne n'est encore publiée.

## Population

**Lignes affichables** : cahier trouvé et couleur au cahier, soit 597 lignes (443 à cahier propre, 154 dénominations régies par le cahier de leur mère). Les 13 lignes `effervescent` ont `couleur_au_cahier = 0` ; elles ne sont pas affichables. Le gris compte 3 lignes.

Les rangs se calculent par couleur (rouge, rosé, blanc) sur les lignes qui portent la valeur. Le gris, trop peu peuplé, n'a pas de rang.

## Couverture

| Repère | Grain d'origine | Lignes affichables couvertes | Cahier propre | Dénominations |
|---|---|---|---|---|
| Taille et rareté (`surface_couleur_ha`, `volume_couleur_hl`) | couleur | 380 / 597 (63,7 %) | 380 / 443 | 0 / 154 |
| Place dans la pyramide (`aire_communes_inao`, `cahier_portee`, `mentions`) | appellation | 562 / 597 (94,1 %) | 428 | 134 |
| Contrainte (`contrainte_score`, intervalles, population `reference`) | couleur (D3 au grain appellation) | 441 / 597 (73,9 %) | 441 | 0 |
| Générosité du rendement, autorisé (`rendement_hl_ha`) | couleur si le cahier distingue, sinon appellation | 346 / 597 (58,0 %) | 313 | 33 |
| Générosité du rendement, effectif / autorisé | couleur | 272 / 597 (45,6 %) | 272 | 0 |
| Ancienneté (`date_creation`) | appellation | 597 / 597, dont 380 exactes (63,7 %) | 443 (380 exactes) | 154 (toutes approximatives) |
| Patience imposée (`elevage_min_mois` ou `regles.elevage_echeance`) | appellation | 275 / 597 (46,1 %) : 57 durées, 245 échéances | 275 | 0 |
| Appellations sœurs (cépages, région, contrainte) | couleur | 441 / 597 (73,9 %) | 441 | 0 |

Constats :

- **Dénominations** : aucune n'a de mesure Douanes ni d'indice. Les Douanes rattachent la mesure au nom du produit SIQO ; l'indice exclut les cahiers de la mère. Les repères taille, contrainte, rendement effectif et sœurs y restent masqués.
- **Rendement autorisé** : 180 des 251 lignes sans `rendement_hl_ha` portent pourtant des valeurs dans `rendements`. La colonne reste vide quand plusieurs libellés de la même couleur divergent (appellation et premier cru, Beaujolais et Villages). Gain possible par extraction, sans nouvelle source.
- **Champagne** : ni surface, ni volume, ni rendement. Le produit Douanes est effervescent ; il n'est pas réparti en blanc et rosé.
- **Dates approximatives** : 217 lignes. Sources : autre 67, Wikipédia 61, Légifrance 43, INAO 41, eAmbrosia 5.
- **Patience** : une ligne sans élevage ni échéance ne prouve pas l'absence de règle. Le repère ne dit jamais « aucune contrainte ».

## Définitions

Principes communs : bandes qualitatives, jamais de score à la décimale ; un repère au grain appellation ne doit pas suggérer d'écart entre couleurs ; repères factuels, sans jugement de qualité ; mention « au mieux » et lien vers ce document.

### 1. Taille et rareté

- Formule : rang centile de `surface_couleur_ha` parmi les lignes de la même couleur ; volume en complément.
- Bandes (quintiles) : parmi les plus confidentielles (< 20 %), petite, moyenne, grande, parmi les plus vastes (≥ 80 %).
- Phrase : « En rouge, plus petite que 80 % des appellations (370 ha en production). »
- Affichage : valeur Douanes présente à la couleur. Jamais de report de la surface de la mère sur une dénomination.
- Quartiles de surface (affichables) : 54, 179, 737 ha.

### 2. Place dans la pyramide

- Formule : niveau dérivé de l'aire INAO, de la portée et des mentions.
  - **cru** : nom de l'appellation portant « premier cru » ou « grand cru », ou 1 à 3 communes (une mention de cru au cahier ne suffit pas) ;
  - **locale** : 4 à 40 communes ;
  - **sous-régionale** : 41 à 150 communes ;
  - **régionale** : plus de 150 communes.
  - Une dénomination se situe « au sein de » sa mère (`cahier_mere_nom`).
- Témoins : Morgon (1 commune) cru ; Sancerre (14) locale ; Beaujolais (96) sous-régionale ; Bordeaux (501), Languedoc (530), Champagne (635) régionales.
- Affichage : `aire_communes_inao` présent. Les seuils restent une approximation tant que la hiérarchie INAO n'est pas lue (E1b).
- Limite : `pyramide_mention_cru` vaut pour l'appellation, pas pour chaque vin.

### 3. Contrainte

- Formule : rang de `contrainte_score` dans la population `reference` (441 lignes), en terciles.
- Bandes : parmi le tiers le plus encadré, dans la moyenne, parmi le tiers le plus libre.
- Affichage : population `reference` et intervalle de rang (`diversite_rang_p10` à `p90`) contenu dans au plus deux bandes. Sinon : « position incertaine ». Largeur médiane de l'intervalle de score : 14,4 points.
- **Origine du « indice d'encépagement 28/100 » de Morgon** : le front (`src/lib/cahier.ts`, rangée « Encépagement ») affiche `diversite_score` sous ce libellé. Or `diversite_score` mesure la diversité réglementaire potentielle sur trois dimensions : D1 cépages, D2 styles, D3 étendue de l'aire. Pour Morgon rouge : D1 39,2, D2 36,9, D3 8,1, score 28,1. Le libellé est trompeur ; le bloc « En un coup d'œil » le remplace par le repère de contrainte.
- Note : le schéma cite une population de 339 lignes ; l'export en compte 441.

### 4. Générosité du rendement

- Formule A : `rendement_hl_ha` comparé à la médiane de la même couleur. Bandes : plus strict (≤ médiane - 10 %), proche de la médiane, plus généreux (≥ médiane + 10 %). Quartiles : 50, 55, 60 hl/ha.
- Formule B : `rendement_effectif_hl_ha / rendement_hl_ha`. Phrase : « Récolte moyenne à 71 % du plafond autorisé. » Quartiles du ratio : 0,63, 0,71, 0,79.
- Affichage : A si le rendement est au grain couleur ou commun à toutes les couleurs ; B si les deux mesures sont présentes à la couleur.

### 5. Ancienneté

- Formule : année de `date_creation`. Bandes : parmi les premières AOC (avant 1940), avant 1970, de 1970 à 1995, après 1995. Quartiles : 1937, 1968, 1993.
- Affichage : date exacte, ou approximative de source officielle (Légifrance, INAO, eAmbrosia), alors en décennie (« vers 1970 »). Sources Wikipédia et « autre » : masquées jusqu'à leur remplacement (E1b).

### 6. Patience imposée

- Formule : `elevage_min_mois` (« au moins 12 mois d'élevage ») ou `regles.elevage_echeance` (« pas avant le 15 janvier qui suit la récolte »).
- Pas de rang : la donnée manque sur plus de la moitié des lignes. Affichage là où la donnée existe, sans phrase négative ailleurs.

### 7. Appellations sœurs

- Formule : même couleur, population `reference`. Distance = 0,5 × (1 - Jaccard des cépages principaux, sinon de tous) + 0,5 × distance euclidienne normalisée sur D1, D2, D3, log de la surface et rendement autorisé (composante absente ignorée). Trois plus proches, hors dénominations de la même mère.
- Affichage : au moins trois voisins sous un seuil de distance fixé sur témoins (E2).
- Relecture : Morgon, Languedoc, Champagne, Sancerre, Bordeaux, lors du calcul.

## Seuil d'affichage et suites

Un repère part en v1 si sa couverture dépasse 60 % des lignes affichables. Sinon, il passe d'abord par les recherches de complétude (E1b).

| Repère | v1 | Recherche prioritaire |
|---|---|---|
| Taille | oui (63,7 %) | effervescent et gris (Douanes) |
| Pyramide | oui (94,1 %) | hiérarchie INAO |
| Contrainte | oui (73,9 %) | - |
| Rendement | non (58,0 % / 45,6 %) | lecture des `rendements` multi-libellés |
| Ancienneté | oui (63,7 % exactes) | dates des dénominations (Légifrance) |
| Patience | là où la donnée existe | élevage et mise en marché (document unique eAmbrosia) |
| Sœurs | oui (73,9 %) | - |
