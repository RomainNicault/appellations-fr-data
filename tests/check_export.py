"""Contrôle de cohérence de l'export : python tests/check_export.py"""
import csv
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent / 'export'
index = list(csv.DictReader((RACINE / 'index.csv').open(newline='')))
erreurs = []
for r in index:
    f = RACINE / 'appellations' / f"{r['slug']}.json"
    if not f.exists():
        erreurs.append(f"fiche absente : {r['slug']}")
        continue
    d = json.loads(f.read_text())
    if 'texte_integral' in json.dumps(d):
        erreurs.append(f"texte intégral publié : {r['slug']}")
    if d['schema_version'] != 1 or d['statut'] != r['statut']:
        erreurs.append(f"incohérence index/fiche : {r['slug']}")
    if d['statut'] == 'trouve' and (not (d['cahier'] or {}).get('pdf_url', '').startswith('http') or not (d['cahier'].get('pdf') or {}).get('sha256')):
        erreurs.append(f"lien PDF absent : {r['slug']}")
if len(list((RACINE / 'appellations').glob('*.json'))) != len(index):
    erreurs.append('nombre de fiches différent de l\'index')
if not (RACINE / 'appellation_couleur.csv').exists():
    erreurs.append('appellation_couleur.csv absent')
import csv as _csv
sources = set(line.split(':')[0] for line in (Path(__file__).resolve().parent.parent / 'cahiers_aop' / 'data' / 'sources.yaml').read_text().splitlines() if line and not line.startswith((' ', '#')))
with (RACINE / 'faits.csv').open(newline='') as _f:
    for _r in _csv.DictReader(_f):
        if _r['source'] not in sources:
            erreurs.append(f"source inconnue : {_r['source']}")
            break
_contrat = json.loads((Path(__file__).resolve().parent.parent / 'cahiers_aop' / 'data' / 'contrat.json').read_text())
with (RACINE / 'appellation_couleur.csv').open(newline='') as _f:
    _lecteur = _csv.DictReader(_f)
    _manquantes = [c for c in _contrat['colonnes'] if c not in (_lecteur.fieldnames or [])]
    if _manquantes:
        erreurs.append(f'colonnes du contrat absentes : {_manquantes}')
    _lignes = list(_lecteur)
    _cles = [(r['appellation_id'], r['couleur']) for r in _lignes]
    if len(_cles) != len(set(_cles)):
        erreurs.append('clé appellation_id × couleur dupliquée')
    for r in _lignes:
        _noms = sorted({c['nom'] for c in json.loads(r['cepages_roles'] or '[]') if c['role'] != 'sous_convention'})
        if _noms != json.loads(r['cepages'] or '[]'):
            erreurs.append(f"cepages et cepages_roles discordants : {r['slug']} {r['couleur']}")
if not (RACINE / 'inventaire.csv').exists():
    erreurs.append('inventaire.csv absent')
print(len(index), 'appellations,', len(erreurs), 'erreur(s)')
sys.exit(1 if erreurs else 0)
