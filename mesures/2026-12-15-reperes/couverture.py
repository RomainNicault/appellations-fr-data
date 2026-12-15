"""E1 : couverture des 7 repères sur export/appellation_couleur.csv (lecture seule).

Usage : python -I couverture.py <export/appellation_couleur.csv> [--json]
Population affichable : cahier trouvé et couleur au cahier (lignes que le site montre).
"""
import csv
import json
import statistics
import sys
from collections import Counter


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def js(v, default):
    try:
        return json.loads(v) if v else default
    except ValueError:
        return default


def indicateurs(r):
    """Disponibilité par repère : dict nom -> bool, pour une ligne."""
    regles = js(r['regles'], {})
    mentions = js(r['mentions'], [])
    return {
        'taille': num(r['surface_couleur_ha']) is not None or num(r['volume_couleur_hl']) is not None,
        'taille_couleur_surface': num(r['surface_couleur_ha']) is not None,
        'taille_couleur_volume': num(r['volume_couleur_hl']) is not None,
        'taille_repli_appellation': num(r['surface_moy_ha']) is not None,
        'pyramide': r['cahier_portee'] in ('appellation', 'appellation_mere') and num(r['aire_communes_inao']) is not None,
        'pyramide_mention_cru': any(m in mentions for m in ('premier_cru', 'grand_cru')),
        'contrainte': num(r['contrainte_score']) is not None,
        'contrainte_reference': num(r['contrainte_score']) is not None and r['diversite_confiance'] == 'reference',
        'rendement_autorise': num(r['rendement_hl_ha']) is not None,
        'rendement_effectif': num(r['rendement_effectif_hl_ha']) is not None and num(r['rendement_hl_ha']) is not None,
        'anciennete': bool(r['date_creation']),
        'anciennete_exacte': bool(r['date_creation']) and r['date_creation_approximative'] != '1',
        'patience': num(r['elevage_min_mois']) is not None or 'elevage_echeance' in regles,
        'patience_mois': num(r['elevage_min_mois']) is not None,
        'patience_echeance': 'elevage_echeance' in regles,
        'jumelles': bool(js(r['cepages'], [])) and bool(js(r['regions'], [])) and num(r['contrainte_score']) is not None,
    }


def main(path, as_json=False):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    aff = [r for r in rows if r['cahier_statut'] == 'trouve' and r['couleur_au_cahier'] == '1']
    pops = {'toutes': rows, 'affichables': aff,
            'affichables_propres': [r for r in aff if r['cahier_portee'] == 'appellation'],
            'affichables_meres': [r for r in aff if r['cahier_portee'] == 'appellation_mere']}
    res = {'lignes': len(rows), 'populations': {k: len(v) for k, v in pops.items()},
           'couleurs_affichables': dict(Counter(r['couleur'] for r in aff)), 'couverture': {}}
    noms = list(indicateurs(rows[0]))
    for nom in noms:
        res['couverture'][nom] = {k: sum(indicateurs(r)[nom] for r in v) for k, v in pops.items()}
    # Couverture par couleur (affichables) des repères principaux
    par_couleur = {}
    for c in sorted(res['couleurs_affichables']):
        sous = [r for r in aff if r['couleur'] == c]
        par_couleur[c] = {n: sum(indicateurs(r)[n] for r in sous) for n in
                          ('taille', 'pyramide', 'contrainte', 'rendement_autorise', 'rendement_effectif',
                           'anciennete', 'patience', 'jumelles')}
    res['par_couleur'] = par_couleur
    # Repères chiffrés de calibration
    rdt = [num(r['rendement_hl_ha']) for r in aff if num(r['rendement_hl_ha']) is not None]
    surf = [num(r['surface_couleur_ha']) for r in aff if num(r['surface_couleur_ha']) is not None]
    eff = [num(r['rendement_effectif_hl_ha']) / num(r['rendement_hl_ha']) for r in aff
           if num(r['rendement_effectif_hl_ha']) and num(r['rendement_hl_ha'])]
    annees = [int(r['date_creation'][:4]) for r in aff if r['date_creation'][:4].isdigit()]
    largeurs = [num(r['diversite_p90']) - num(r['diversite_p10']) for r in aff
                if num(r['diversite_p90']) is not None and num(r['diversite_p10']) is not None]
    q = lambda xs: [round(x, 2) for x in statistics.quantiles(xs, n=4)] if len(xs) > 3 else None
    res['distributions'] = {
        'rendement_autorise_hl_ha_quartiles': q(rdt), 'surface_couleur_ha_quartiles': q(surf),
        'ratio_effectif_autorise_quartiles': q(eff), 'annee_creation_quartiles': q(annees),
        'contrainte_largeur_p10_p90_mediane': round(statistics.median(largeurs), 1) if largeurs else None,
        'rangs_reference': sum(1 for r in rows if r['diversite_confiance'] == 'reference'),
        'elevage_min_mois_valeurs': dict(Counter(r['elevage_min_mois'] for r in aff if r['elevage_min_mois'])),
    }
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    print(f"lignes {res['lignes']} ; populations {res['populations']}")
    n = len(aff)
    print(f"{'indicateur':28} {'toutes':>7} {'affich.':>8} {'%aff':>6} {'propres':>8} {'meres':>6}")
    for nom, c in res['couverture'].items():
        print(f"{nom:28} {c['toutes']:7} {c['affichables']:8} {100 * c['affichables'] / n:5.1f}% "
              f"{c['affichables_propres']:8} {c['affichables_meres']:6}")
    print('par couleur (affichables) :')
    for c, d in par_couleur.items():
        print(f"  {c:16} n={res['couleurs_affichables'][c]:3} {d}")
    print('distributions :', json.dumps(res['distributions'], ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1], '--json' in sys.argv)
