# Corrections

Une ligne de `corrections.csv` remplace la valeur d'un champ de `export/appellation_couleur.csv` pour une appellation (et une couleur, ou toutes si `couleur` est vide).

Colonnes : `slug`, `couleur`, `champ`, `valeur`, `preuve_url` (lien du texte officiel), `preuve_extrait` (passage copié du texte officiel contenant la valeur), `date` (AAAA-MM-JJ).

Règles : la preuve est obligatoire ; seuls les champs listés dans `cahiers_aop/data/contrat.json` sont corrigeables ; une correction est signalée dans `faits.csv` (`methode: correction`, confiance haute) ; elle prime sur la règle et sur le modèle. Une correction devenue inutile (la valeur extraite est désormais juste) est signalée par le rapport de régénération.
