# Corrections

Une ligne de `corrections.csv` remplace la valeur d'un champ de `export/appellation_couleur.csv` pour une appellation (et une couleur, ou toutes si `couleur` est vide).

Colonnes : `slug`, `couleur`, `champ`, `valeur`, `preuve_url` (lien du texte officiel), `preuve_extrait` (passage copié du texte officiel contenant la valeur), `date` (AAAA-MM-JJ).

Règles : la preuve est obligatoire ; seuls les champs listés dans `cahiers_aop/data/contrat.json` sont corrigeables ; une correction est signalée dans `faits.csv` (`methode: correction`, confiance haute) ; elle prime sur la règle et sur le modèle. Une correction devenue inutile (la valeur extraite est désormais juste) est signalée par le rapport de régénération.

## Corrections d'extraction

Une ligne de `cahiers_aop/data/corrections_extraction.csv` (embarqué dans le paquet, lu par l'exporteur installé) corrige une erreur de saisie du cahier (virgule absente entre deux communes, par exemple) dans le texte lu par l'extracteur, avant le découpage du champ. Le texte `brut` publié reste celui du cahier ; la liste et le compte extraits restent cohérents entre eux.

Colonnes : `slug`, `champ` (`aire_geographique` seul), `ancien` (texte du cahier), `nouveau`, `preuve_url` (texte officiel), `preuve_extrait` (passage copié du texte officiel, contenant `ancien`), `date`.

Règles : tous les champs sont obligatoires et l'extrait doit contenir le texte remplacé ; seule l'insertion de virgules ou de points-virgules entre des mots existants est admise ; sinon l'export échoue. La correction vaut pour le document cité (`preuve_url`), dénominations qui lisent ce cahier comprises ; elle n'est appliquée que si `ancien` figure exactement une fois dans l'aire, hors sous-zones. Une correction non appliquée ou dont le document n'est plus lu est signalée à l'export.
