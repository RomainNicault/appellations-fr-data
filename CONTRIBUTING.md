# Contribuer

Le dépôt publie des données ouvertes sur les appellations françaises. Il s'améliore par les corrections des lecteurs et par des contributions de code ou de sources. Toute contribution est publiée sous la même [Licence Ouverte 2.0](LICENSE), sans accord de cession à signer.

## Le principe : on corrige la source, pas le fichier généré

Les fichiers de `export/` sont **générés**. Ne les modifiez pas à la main : une pull request qui ne touche que `export/` sera refusée. Corrigez plutôt ce qui les produit :

| Vous voulez corriger | Où |
|---|---|
| une règle d'extraction (communes, cépages, rendements, densité, degré, taille...) | `cahiers_aop/champs.py` |
| une mesure Douanes (surface, volumes par couleur) ou son rattachement | `cahiers_aop/mesures.py`, codes `douanes` de `cahiers_aop/data/appellations.json` |
| le choix du cahier retenu pour une appellation | `cahiers_aop/bo.py`, `passe1.py`, `passe2.py` |
| une source hors Bulletin officiel (copie tierce d'un cahier introuvable) | `cahiers_aop/data/hors-bo.jsonl` |
| la liste ou l'identité des appellations | `cahiers_aop/data/appellations.json` |
| une description, une limite, un champ | `cahiers_aop/SCHEMA.md` |

Le mainteneur régénère `export/` à partir des sources, par une collecte lancée ponctuellement (pas de tâche planifiée) : votre correction apparaît dans l'export à la publication suivante. La CI rejoue la table, les faits et l'inventaire depuis les sources du dépôt (`tests/test_regeneration.py`) et refuse un export qui ne leur correspond pas ; seule la collecte réseau (BO Agri, eAmbrosia) n'est pas rejouée.

## Corriger une valeur : `corrections/corrections.csv`

Quand une valeur extraite est fausse et que la règle d'extraction n'est pas à changer, ajoutez une ligne à `corrections/corrections.csv` (voir `corrections/README.md`) avec le lien et l'extrait du texte officiel. La preuve est obligatoire ; le test refuse une correction sans preuve. La correction prime sur la règle et sur le modèle et apparaît dans `export/faits.csv` avec `methode: correction`.

## Signaler une erreur de donnée

Ouvrez une issue « Erreur dans une fiche » avec : l'appellation (`slug`), le champ, la valeur publiée, la valeur attendue, et le passage du cahier officiel qui le prouve (page du PDF, lien BO Agri). Sans passage officiel, la correction ne peut pas être retenue.

## Proposer un changement de code

1. Une pull request par sujet, avec l'appellation témoin qui motive le changement.
2. `python tests/check_export.py` et `python -m unittest discover tests` doivent passer.
3. Un changement d'extraction ajoute un cas dans `tests/test_regles.py` : un extrait de cahier et la valeur attendue.
4. Le schéma est versionné (`schema_version` des fiches, `cahiers_aop/data/contrat.json` pour la table). Ajouter un champ est compatible (version mineure) ; renommer ou retirer un champ change la version majeure et se discute d'abord en issue.

## Ce que le dépôt ne contient pas

Pas de texte intégral des cahiers (il reste au BO Agri, lié par `pdf_url` et vérifiable par `pdf.sha256`), pas de PDF, pas de données personnelles.

## Après fusion

Le site de Laureati consomme ce dépôt à une révision épinglée. Une fusion n'atteint le site qu'après relecture et montée d'épingle.
