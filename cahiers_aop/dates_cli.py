"""Rejoue les dates AOC/AOP sur des pièces publiques déjà disponibles, sans réseau."""
import argparse
import csv
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess

from cahiers_aop import JOINTURES, dates

EAMBROSIA = 'https://webgate.ec.europa.eu/eambrosia-api/api/v1/attachments/'
BO = re.compile(r'https://info\.agriculture\.gouv\.fr/boagri/document_administratif-([0-9a-f-]{36})/telechargement')
COLONNES = ('appellation_id', 'slug', 'nom', 'date_decret', 'source_date', 'url_date')


def texte_pdf(chemin):
    resultat = subprocess.run(['pdftotext', str(chemin), '-'], check=True, capture_output=True, timeout=60)
    return ' '.join(resultat.stdout.decode('utf-8', errors='replace').split())


def documents(app, sources, bo):
    for identifiant in app['eambrosia']:
        if not re.fullmatch(r'[0-9]+', identifiant):
            raise ValueError(f'Identifiant eAmbrosia invalide : {identifiant!r}')
        yield 'eambrosia', EAMBROSIA + identifiant, sources / f'eamb-{identifiant}.pdf'
    for doc in bo.get(app['slug'], {}).get('cdc', []):
        if doc['name_ok'] is not True:
            continue
        url = doc['url']
        if not (m := BO.fullmatch(url)):
            raise ValueError(f'URL BO Agri invalide : {url!r}')
        yield 'bo_agri', url, sources / 'bo-agri' / f'{m[1]}.bin'


def regenerer(apps, sources, bo):
    lire = lru_cache(maxsize=24)(texte_pdf)
    for app in apps:
        preuve = dates.determiner(app['nom'], (
            (source, url, lire(chemin)) for source, url, chemin in documents(app, sources, bo)
        ))
        if preuve:
            yield {k: app[k] for k in COLONNES[:3]} | preuve


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sources', type=Path, required=True)
    ap.add_argument('--bo', type=Path, required=True, help='registre BO Agri (JSON par slug, cdc triés et nom contrôlé)')
    ap.add_argument('--sortie', type=Path, required=True)
    args = ap.parse_args(argv)
    apps = json.loads(JOINTURES.read_text(encoding='utf-8'))
    bo = json.loads(args.bo.read_text(encoding='utf-8'))
    lignes = list(regenerer(apps, args.sources, bo))
    with args.sortie.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES, lineterminator='\n')
        writer.writeheader()
        writer.writerows(lignes)
    print(f'{len(lignes)} dates justifiées')


if __name__ == '__main__':
    main()
