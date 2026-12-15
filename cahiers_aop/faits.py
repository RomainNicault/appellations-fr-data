"""Table longue des faits : une ligne par valeur de la table appellation × couleur, avec sa provenance.

Sortie : export/faits.csv (appellation_id, slug, couleur, champ, valeur, source, url, extrait, methode, confiance, collecte).
methode : officiel (valeur lue telle quelle dans une source), regle (extraite d'un cahier par règles), modele (lue par un modèle,
citation vérifiée), calcul (dérivée). Les sources sont décrites dans cahiers_aop/data/sources.yaml.
"""
import csv
import json
from pathlib import Path

from cahiers_aop import DATA, EXPORT

CHAMPS = ('appellation_id', 'slug', 'couleur', 'champ', 'valeur', 'source', 'url', 'extrait', 'methode', 'confiance', 'collecte')
SIQO = ('signe', 'delegation_inao', 'produits_siqo')
CAHIER = ('cepages', 'rendement_hl_ha', 'rendement_butoir_hl_ha', 'n_communes')
REGLES = ('densite_min_pieds_ha', 'degre_naturel_min_pct', 'degre_naturel_max_pct', 'vendange_manuelle', 'irrigation', 'enrichissement',
          'elevage_min_mois')
DOUANES = ('surface_couleur_ha', 'volume_couleur_hl', 'rendement_effectif_hl_ha', 'surface_moy_ha', 'volume_moy_hl')
AIRE = ('aire_diametre_km', 'aire_departements', 'aire_communes_inao')
CALCUL = ('contrainte_score', 'diversite_score')
URL = {'inao_siqo': 'https://www.data.gouv.fr/datasets/aires-et-produits-aoc-aop-et-igp/',
       'inao_aires': 'https://www.data.gouv.fr/datasets/aires-geographiques-des-aoc-aop/',
       'douane_production': 'https://www.douane.gouv.fr/la-douane/opendata',
       'classification_regions': 'https://github.com/RomainNicault/appellations-fr-data',
       'calcul': 'https://github.com/RomainNicault/appellations-fr-data'}


def extrait_regle(fiche, champ):
    brut = (((fiche.get('champs') or {}).get('regles') or {}).get('brut')) or {}
    cle = 'degre_naturel_min_pct' if champ.startswith('degre_naturel') else champ
    return brut.get(cle, '')[:300]


SECTION = {'cepages': 'encepagement', 'rendement_hl_ha': 'rendements', 'rendement_butoir_hl_ha': 'rendements', 'n_communes': 'aire_geographique'}


def extrait_section(fiche, champ):
    return (((fiche.get('champs') or {}).get(SECTION[champ])) or {}).get('brut', '')[:300]


def lignes(table, export=EXPORT, collecte=''):
    fiches = {}
    for r in table:
        f = Path(export) / 'appellations' / f"{r['slug']}.json"
        if r['slug'] not in fiches:
            fiches[r['slug']] = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    for r in table:
        fiche = fiches[r['slug']]
        qualite = json.loads(r['qualite'])
        origine = set(qualite.get('origine_modele', []))
        corriges = set(qualite.get('origine_correction', []))
        base = dict(appellation_id=r['appellation_id'], slug=r['slug'], couleur=r['couleur'], collecte=collecte)

        def ligne(champ, source, url, methode, confiance, extrait=''):
            v = r.get(champ)
            if v in (None, '', '[]'):
                return None
            return dict(base, champ=champ, valeur=v, source=source, url=url or '', extrait=extrait, methode=methode, confiance=confiance)

        sortie = [ligne('regions', 'classification_regions', URL['classification_regions'], 'officiel', 'moyenne')]
        sortie += [ligne(c, 'inao_siqo', URL['inao_siqo'], 'officiel', 'haute') for c in SIQO]
        sortie += [ligne(c, 'bo_agri', r['cahier_pdf_url'], 'regle', 'moyenne', extrait_section(fiche, c)) for c in CAHIER]
        sortie += [ligne(c, 'bo_agri', r['cahier_pdf_url'], 'modele' if c in origine else 'regle', 'basse' if c in origine else 'moyenne',
                         extrait_regle(fiche, c)) for c in REGLES]
        sortie += [ligne('mise_en_marche', 'bo_agri', r['cahier_pdf_url'], 'regle', 'moyenne',
                         qualite.get('mise_en_marche', {}).get('citation', ''))]
        sortie += [ligne('date_creation', 'decrets_reconnaissance', '', 'officiel', 'basse' if r['date_creation_approximative'] == '1' else 'haute',
                         r['date_creation_source'])]
        sortie += [ligne(c, 'douane_production', URL['douane_production'], 'officiel', 'haute', 'campagnes ' + (r['douanes_campagnes'] or r['campagnes'] or ''))
                   for c in DOUANES]
        sortie += [ligne(c, 'inao_aires', URL['inao_aires'], 'calcul', 'haute', r['aire_source']) for c in AIRE]
        sortie += [ligne(c, 'calcul', URL['calcul'], 'calcul', 'basse', r['contrainte_composantes']) for c in CALCUL]
        for x in sortie:
            if x:
                if x['champ'] in corriges:
                    x.update(methode='correction', confiance='haute')
                yield x


def ecrire(table, export=EXPORT, collecte=''):
    chemin = Path(export) / 'faits.csv'
    part = chemin.with_name(chemin.name + '.part')
    with part.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS, lineterminator='\n')
        w.writeheader()
        n = 0
        for x in lignes(table, export, collecte):
            w.writerow(x)
            n += 1
    part.replace(chemin)
    return n
