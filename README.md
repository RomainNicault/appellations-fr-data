# appellations-fr-data

**Données ouvertes sur les appellations françaises, en fichiers structurés.** Le dépôt commence par les cahiers des charges des AOP viticoles ; il a vocation à accueillir aussi cidres, poirés, eaux-de-vie, dates de création, surfaces et volumes de production.

À ce jour, pour chaque appellation viticole : aire géographique, cépages, rendements, couleurs et types de vin, règles de production (densité, degré minimum, taille, irrigation, élevage), avec le lien vers le texte officiel.

*French wine appellation (AOP) specifications as open, machine-readable data: one JSON file per appellation, plus a CSV index and the Python tool that rebuilds them from the French agriculture ministry's official bulletin.*

## Pourquoi

Les cahiers des charges AOP sont publiés en PDF au Bulletin officiel du ministère de l'Agriculture (BO Agri), un document par appellation ou par groupe d'appellations. Les retrouver, savoir lequel est en vigueur et en extraire les règles demande un travail manuel. Ce dépôt le fait une fois et le tient à jour.

Usages : cartes et fiches d'appellations, comparateurs de cépages ou de rendements, outils de cave, recherche sur le vignoble français.

## Contenu

| Chemin | Rôle |
|---|---|
| `export/index.csv` | Une ligne par appellation : statut, date d'acte, lien du PDF officiel, empreinte du PDF, résumé des champs. |
| `export/appellations/<slug>.json` | Fiche complète : document BO retenu, acte d'homologation, et champs extraits (`valeurs` analysées et `brut` de la section d'origine). |
| `export/appellation_couleur.csv` | Table appellation × couleur : cahier, règles de production, date de création, surface et volumes moyens (Douanes), région, indice de contrainte (estimation au mieux, avec intervalles). |
| `export/faits.csv` | Provenance de chaque valeur : source, lien, extrait, méthode, confiance. |
| `export/inventaire.csv` | Les 501 appellations de boissons de l'INAO (vins, cidres et poirés, spiritueux) et ce que le dépôt en couvre. |
| `export/controle_eambrosia.csv` | Contrôle : document unique publié par l'UE (eAmbrosia) comparé à la table, écarts signalés. |
| `export/SCHEMA.md` | Description de chaque champ et limites connues. |
| `cahiers_aop/` | Code de collecte (BO Agri), d'extraction et d'export. |
| `cahiers_aop/data/` | Liste des 307 appellations, jointure avec le référentiel INAO SIQO, source complémentaire hors BO (Pierrevert). |

Couverture : 307 appellations suivies, 302 avec un cahier exploitable, 2 à vérifier (document BO retenu mais PDF illisible : `a_verifier`), 3 produits hors AOP viticole sans cahier. Le texte intégral des PDF n'est pas republié : le champ `pdf_url` pointe vers le BO Agri et `pdf.sha256` permet de vérifier le document.

## Exemple

```python
import json
fiche = json.load(open("export/appellations/pomerol.json"))
fiche["cahier"]["acte"]["date"]                          # 2021-10-12
fiche["champs"]["rendements"]["valeurs"]["rendement"]    # [{'libelle': 'général (énoncé en texte)', 'hl_ha': 49.0}]
```

## Fiabilité

L'extraction est automatique, par règles, sur le texte des PDF. Mesure du 2026-12-07, même échantillon de 30 cahiers relu en entier (1 014 cellules, verdicts et citations dans `mesures/2026-12-07/`) : précision **89 %**, 91 % sur les 22 appellations propres et 68 % sur les 8 dénominations complémentaires ; couverture 95 % sur les appellations propres, 20 % sur les dénominations. Par champ (appellations propres) : cépages 84 %, communes 98 %, rendements 100 %, élevage 75 %, enrichissement 88 %, irrigation 96 %, mentions 80 %, types 69 %, densité 93 %, degrés naturels et vendange manuelle 100 %. Comparaison au 2026-12-01 au niveau agrégé seulement, consigne réécrite : voir `mesures/2026-12-07/README.md`.

Mesure précédente, du 2026-12-01 sur 30 cahiers relus contre le texte officiel (13 champs par couleur, 999 verdicts) : précision (justes sur justes, partiels et faux) de 69 % avant correction, **86 % après** ; 20 appellations propres (86 %) et 10 dénominations complémentaires (44 % avant, 86 % après). Par champ, avant → après : cépages 42 → 63 %, communes 45 → 76 %, élevage 28 → 73 %, degré naturel 76-80 → 100 %, densité 79 → 95 %, vendange manuelle 59 → 100 %, types 57 → 68 %. Prix de la correction : pour une dénomination complémentaire, les champs lus dans le cahier de l'appellation mère entière (cépages, types, communes, densité, degrés, vendange manuelle, enrichissement, élevage) ne sont plus publiés ; la couverture globale reste de 60 %. Erreurs résiduelles : communes de listes à `…` ou à communes partielles, cépages de blocs mêlant des couleurs, mentions. Chaque champ garde son texte `brut` : en cas de doute, il prime sur `valeurs`. Voir `export/SCHEMA.md`.

## Régénérer

```bash
pip install .            # Python 3.10+, poppler-utils (pdftotext)
export CAHIERS_ROOT=donnees
cahiers-aop rafraichir   # premier remplissage : interroge le BO Agri (3 s entre requêtes, plus d'une heure), puis exporte
cahiers-aop regenerer    # ensuite : rebuild hors réseau depuis le cache, rapport des cahiers nouveaux, disparus ou modifiés
```

`regenerer` refuse un export qui perd plus de 3 cahiers trouvés et garde l'ancien. `CAHIERS_SOCKS=hôte:port` fait passer les requêtes par un proxy SOCKS si le BO bloque votre réseau. Le dépôt ne contient pas les PDF : ils sont téléchargés dans `CAHIERS_ROOT/bo/cache-pdf/`.

### Rejouer les dates de reconnaissance hors ligne

Préparer les pièces publiques dans un répertoire de sources. Nommer les PDF eAmbrosia `eamb-<identifiant>.pdf` et les téléchargements BO Agri `bo-agri/<uuid>.bin`. Fournir les fichiers `passe1.jsonl` et `passe2.jsonl` de la collecte dont sont issues les pièces.

```bash
python -m cahiers_aop.dates_cli --sources sources \
  --passes donnees/bo/passe1.jsonl donnees/bo/passe2.jsonl \
  --sortie dates-rejouees.csv
```

La commande signale les pièces BO absentes ou non PDF, et écarte une pièce sans appariement positif (contrôle de la passe, nom lu par la passe 2 dans le titre d’une page, ou nom en tête du PDF). Les dates approximatives du complément absentes de la référence principale ne sont pas régénérées : le complément garde leur marqueur. Elle écrit un nouveau CSV et ne modifie ni les sources ni les dates publiées. Avant d'adopter une date, vérifier les écarts de preuve et les marqueurs de date approximative.

## Limites à connaître

- Source : le Bulletin officiel, sauf Pierrevert (copie tierce du texte officiel, `methode: source_hors_bo`). Le PDF officiel prime toujours.
- `acte.date` est vide pour 54 fiches : `date_acte` de l'index prend alors la date de publication au BO (`date_source: date_bo`).
- Les sections `brut` peuvent être tronquées ou bruitées par l'extraction.

## Projets voisins

[Open Wine Map](https://github.com/devloed-com/open-wine-map) (carte et wiki des appellations européennes, pipeline INAO/BO Agri, MIT) et [Open Wine Atlas](https://github.com/doma17-wc/open-wine-atlas) (contours) couvrent d'autres besoins. Ici : les fiches de cahiers en données, versionnées, avec détection des cahiers modifiés.

## Contribuer

Une erreur dans une fiche, une source manquante, une règle d'extraction à améliorer : voir [CONTRIBUTING.md](CONTRIBUTING.md). On corrige les sources et le code, jamais les fichiers générés de `export/`.

## Licence et source

Données : [Licence Ouverte 2.0 (Etalab)](LICENSE). Source : Bulletin officiel du ministère de l'Agriculture et de la Souveraineté alimentaire (info.agriculture.gouv.fr/boagri), arrêtés d'homologation sur Légifrance. Ce projet n'est ni officiel ni validé par l'administration. À citer : « Cahiers des charges AOP, ministère de l'Agriculture (BO Agri), via appellations-fr-data, mise à jour du `date_export` de la fiche ». Le code du dépôt est publié sous la même licence.

Projet de [Romain Nicault](https://github.com/RomainNicault), issu de la base de vignerons Laureati.
