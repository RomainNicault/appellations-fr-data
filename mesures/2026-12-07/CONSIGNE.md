# Consigne de relecture Q7 (2026-12-07)

Langue : français. Lecture seule partout, sauf ton fichier de sortie.

But : juger, cellule par cellule, si la valeur extraite automatiquement d'un cahier des charges AOP est juste au regard du texte officiel. Tu ne corriges rien ; tu juges et tu cites.

## Entrées, par slug

- `fiches/<slug>.json` : `couleurs` (valeur extraite par couleur et par champ ; `null` = vide), `extraits` (passages source de l'extracteur), `portee` (`appellation` = cahier propre ; `appellation_mere` = dénomination complémentaire lue dans le cahier de sa mère, nommée dans `mere`).
- `fiches/<slug>.txt` : texte intégral du cahier (pdftotext -layout ; OCR pour pierrevert). Un PDF peut regrouper plusieurs cahiers : isole le chapitre de l'appellation visée par son titre. Utilise search_files puis read_file avec offset et limit ; jamais de lecture intégrale aveugle.
- Pour une `appellation_mere`, juge par rapport aux règles qui s'appliquent à la dénomination dans le cahier de la mère (dispositions propres à la dénomination, sinon dispositions générales qui la couvrent).

## Champs à juger (13 ; ignorer tout autre champ)

- `cepages` : noms des cépages autorisés pour la couleur, rôles ignorés, graphie tolérée (accents, tirets, synonymes du cahier). Intrus, nom mal coupé ou cépage manquant = partiel ; liste d'une autre couleur = faux.
- `rendement_hl_ha` : rendement (hl/ha) de la couleur pour l'appellation ou la dénomination ; vide attendu si ambigu entre couleurs.
- `rendement_butoir_hl_ha` : rendement butoir de la couleur.
- `n_communes` : nombre de communes listées dans l'aire géographique (récolte, vinification, élaboration), communes « en partie » comprises, aire de proximité immédiate exclue. Tolérance zéro.
- `densite_min_pieds_ha` : densité minimale de plantation (grain appellation).
- `degre_naturel_min_pct` : le plus BAS des seuils de richesse / titre alcoométrique volumique naturel minimal du cahier, toutes couleurs et mentions confondues (grain appellation).
- `degre_naturel_max_pct` : le plus HAUT de ces mêmes seuils minimaux naturels (grain appellation). Ce n'est PAS le titre total maximal après enrichissement.
- `vendange_manuelle` : `1` si une récolte manuelle est imposée (même partiellement : note-le dans `attendu`), sinon vide.
- `irrigation` : `interdite` ou `autorisee` selon le cahier.
- `enrichissement` : `interdit`, `autorise` ou `encadre` (taux, techniques limitées = encadre).
- `elevage_min_mois` : durée minimale d'élevage en mois avant mise en marché ou circulation (grain couleur si le cahier distingue) ; une date fixe (« jusqu'au 15 décembre ») se convertit en mois depuis la récolte au 1er octobre seulement si le cahier ne donne pas de durée.
- `mentions` : mentions du chapitre Ier présentes dans le texte parmi `primeur`, `vendanges_tardives`, `selection_grains_nobles`, `premier_cru`, `grand_cru`, `sur_lie`, `clairet`, `rancio`, `hors_d_age`, `ambre`, `tuile`, `grenat`, `methode_ancestrale`, `vin_jaune`, `vin_de_paille` (présence du mot, sans rattachement à une couleur). Manque ou intrus = partiel.
- `types` : types de vin admis pour cette couleur parmi `tranquille`, `mousseux`, `petillant`, `sec`, `demi_sec`, `doux`, `moelleux`, `liquoreux`, `vin_doux_naturel`. Manque ou intrus = partiel.

## Verdicts (un seul par cellule)

- `juste` : valeur conforme au cahier.
- `partiel` : liste incomplète ou avec intrus (cepages, mentions, types seulement).
- `faux` : valeur présente mais différente du cahier, ou présente alors que le cahier ne fixe rien.
- `absent` : valeur vide alors que le cahier fixe la règle pour cette couleur.
- `na` : valeur vide et le cahier ne fixe pas la règle (sans objet).

## Sortie

Un seul fichier JSON (tableau), une entrée par cellule de chaque couleur de chaque slug confié, soit 13 entrées par couleur :
`{"slug", "couleur", "champ", "valeur" (copie exacte de la fiche), "verdict", "attendu" (valeur lue au cahier, courte, ou null), "preuve" (citation mot pour mot du .txt, 250 caractères max, ou null pour na), "ligne" (numéro de ligne dans le .txt, ou null)}`.
Vérifie avant de finir : nombre d'entrées = 13 × nombre de couleurs des fiches confiées ; JSON valide (relis-le). Ne t'arrête pas après le premier slug : tous les slugs confiés sont dus.
Rapport final : nombre d'entrées, verdicts par type, erreurs relevées (faux et absents) en une ligne chacune.
