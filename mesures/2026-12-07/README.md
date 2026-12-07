# Mesure de justesse du 2026-12-07

Export mesuré : commit `cb31a71` (`export/appellation_couleur.csv`).

## Échantillon

Les 30 appellations de la mesure du 2026-12-01 (graine 20261201, une appellation par région en rotation) : alsace-grand-cru, chenas, haut-medoc, bourgogne-aligote, bugey-mousseux, coteaux-champenois, ajaccio, cotes-du-jura, saint-christol, touraine-azay-le-rideau, moselle, cotes-de-provence, luberon, vin-de-savoie-ayze, monbazillac, cremant-d-alsace, beaujolais-villages, ste-croix-du-mont, bourgogne-cote-d-or, bugey-manicle, champagne, patrimonio, l-etoile, minervois, reuilly, cotes-de-toul, pierrevert, rasteau, vin-de-savoie-arbin, st-sardos.

13 champs par couleur, 1 014 cellules. Pierrevert est relu sur la copie OCR de son cahier (texte du PDF illisible), exclu de la mesure du 2026-12-01.

## Méthode

Relecture complète, assistée par modèle de langage, selon `CONSIGNE.md` : chaque valeur est comparée au texte du cahier, avec citation et numéro de ligne (`verdicts.json`). Verdicts : `juste`, `partiel`, `faux`, `absent` (valeur vide, règle présente au cahier), `na` (sans objet).

Le pilote a reclassé 41 verdicts, tracés dans `verdict_relecteur` et `reclassement`, quand la consigne contredisait le contrat publié (`export/SCHEMA.md`) :

- 25 `absent` → `na` : élevage fixé par une échéance datée, hors définition de `elevage_min_mois` ;
- 14 `partiel` → `juste` : cépages dont le seul manque est une variété sous convention, exclue de `cepages` (présente dans `cepages_roles`) ;
- 2 `faux` → `juste` : élevage de 11 mois cité au cahier d'Alsace Grand Cru.

Précision = justes / (justes + partiels + faux). Couverture = valeurs publiées / (valeurs publiées + absents).

## Résultats

| Portée | Justes | Partiels | Faux | Absents | Sans objet | Précision | Couverture |
|---|---|---|---|---|---|---|---|
| Appellations propres (22) | 499 | 35 | 15 | 31 | 122 | 90,9 % | 94,7 % |
| Dénominations `appellation_mere` (8) | 26 | 12 | 0 | 154 | 120 | 68,4 % | 19,8 % |
| Ensemble | 525 | 47 | 15 | 185 | 242 | 89,4 % | 76,0 % |

Précision par champ, appellations propres, 2026-12-01 → 2026-12-07 : cépages 62 → 84 %, communes 75 → 98 %, rendements 97 → 100 %, élevage 73 → 75 %, enrichissement 86 → 88 %, irrigation 94 → 96 %, mentions 71 → 80 %, types 68 → 69 %, densité 95 → 93 %, degrés naturels et vendange manuelle 100 %. Dénominations : rendements 0 → 100 %, mentions 67 → 43 %.

## Limites

- Comparaison au 2026-12-01 au niveau agrégé seulement : la consigne a été réécrite et les verdicts du 2026-12-01 ne sont plus disponibles.
- Densité : Alsace Grand Cru publie 5 500 pieds/ha (seuil de certains crus) au lieu du minimum général de 4 500 ; seule baisse due à une valeur modifiée depuis le 2026-12-01.
- Mentions des dénominations : valeurs inchangées depuis le 2026-12-01, baisse due à des relecteurs plus stricts sur les mentions citées hors de la dénomination.
- Erreurs résiduelles principales : cépages de blocs mêlant des couleurs (Rasteau, Côtes de Provence), enrichissement (Côtes de Provence, Monbazillac, Rasteau), élevage « dont N mois » (Côtes du Jura), irrigation par type de produit (Rasteau).
