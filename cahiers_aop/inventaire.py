"""Inventaire des appellations de boissons de l'INAO (vins, cidres et poirés, spiritueux) et état de leur couverture dans ce dépôt.

Entrée : cahiers_aop/data/siqo_inventaire.json (généré par `cahiers-aop douanes` depuis le référentiel SIQO), aires_etendue.json, appellations.json.
Sortie : export/inventaire.csv, une ligne par appellation INAO : secteur, signe, catégories, produits, aire, couverture.
"""
import csv
import json
from pathlib import Path

from cahiers_aop import DATA, EXPORT
from cahiers_aop.aires import norm

COLONNES = ('id_appellation_inao', 'appellation', 'secteur', 'signe', 'delegation_inao', 'categories', 'produits', 'aire_communes_inao',
            'aire_diametre_km', 'perimetre_dans_le_depot', 'slug')
CIDRE = ('Cidre', 'Poiré')
SPIRITUEUX = ('Eaux-de-vie', 'Rhum', 'Whisky', 'Liqueur', 'Crème de cassis', 'Autres boissons spiritueuses', 'Boissons aromatisées')


def secteur(categories):
    noms = list(categories)
    if any(n.startswith('Vin') for n in noms):
        return 'vin'
    if any(n in CIDRE for n in noms):
        return 'cidre-poire'
    if any(n.startswith(SPIRITUEUX) for n in noms):
        return 'spiritueux'
    return 'autre'


def lignes(export=EXPORT):
    inv = json.loads((DATA / 'siqo_inventaire.json').read_text(encoding='utf-8'))
    aires = json.loads((DATA / 'aires_etendue.json').read_text(encoding='utf-8'))
    suivies = {}
    # Ordre stable : l'appellation dont le nom est celui de l'INAO d'abord, puis l'ordre des slugs (glob dépend du disque).
    fiches = [json.loads(f.read_text(encoding='utf-8')) for f in sorted((Path(export) / 'appellations').glob('*.json'))]
    for d in sorted(fiches, key=lambda d: (norm(d.get('nom', '')) != norm((d.get('siqo') or {}).get('appellation', '')), d['slug'])):
        ident = (d.get('siqo') or {}).get('id_appellation')
        if ident:
            suivies.setdefault(ident, d['slug'])
    for ident, a in sorted(inv.items(), key=lambda x: x[1]['appellation']):
        aire = aires.get(norm(a['appellation']))
        yield {'id_appellation_inao': ident, 'appellation': a['appellation'], 'secteur': secteur(a['categories']), 'signe': a['signe'],
               'delegation_inao': a['delegation'], 'categories': json.dumps(a['categories'], ensure_ascii=False), 'produits': a['produits'],
               'aire_communes_inao': aire and aire['communes'], 'aire_diametre_km': aire and aire['diametre_km'],
               'perimetre_dans_le_depot': int(ident in suivies), 'slug': suivies.get(ident, '')}


def ecrire(export=EXPORT):
    chemin = Path(export) / 'inventaire.csv'
    part = chemin.with_name(chemin.name + '.part')
    n = 0
    with part.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, lineterminator='\n')
        w.writeheader()
        for ligne in lignes(export):
            w.writerow(ligne)
            n += 1
    part.replace(chemin)
    return n
