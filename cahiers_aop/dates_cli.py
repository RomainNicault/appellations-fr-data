"""Rejoue les dates AOC/AOP sur des pièces publiques déjà disponibles, sans réseau."""
import argparse
import csv
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess

from cahiers_aop import DATA, JOINTURES, bo as BOA, dates

EAMBROSIA = 'https://webgate.ec.europa.eu/eambrosia-api/api/v1/attachments/'
BO = re.compile(r'https://info\.agriculture\.gouv\.fr/(?:boagri|gedei/site/bo-agri)/document_administratif-'
                r'([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/telechargement')
COLONNES = ('appellation_id', 'slug', 'nom', 'date_decret', 'source_date', 'url_date')


def texte_pdf(chemin):
    resultat = subprocess.run(['pdftotext', str(chemin), '-'], check=True, capture_output=True, timeout=60)
    return ' '.join(resultat.stdout.decode('utf-8', errors='replace').split())


def nom_en_tete(chemin, nom):
    """Contrôle hors ligne d'une pièce sans contrôle dans les passes : nom en tête, pas de procédure d'opposition."""
    try:
        resultat = subprocess.run(['pdftotext', '-l', '3', '-enc', 'UTF-8', str(chemin), '-'], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False  # contrôle impossible : pièce écartée, jamais acceptée par défaut
    texte = resultat.stdout.decode('utf-8', errors='replace')
    tete = BOA.n(texte[:4000])
    return any(f' {t} ' in f' {tete} ' for t in BOA.names_of(nom)) and 'procedure nationale d opposition' not in tete


def page_titree(chemin, page, nom):
    """Recueil de cahiers (passe 2) : la page indiquée doit porter le titre du cahier de l'appellation, nom exact
    (« Corton-Charlemagne » n'apparie pas Corton), sans procédure d'opposition. Contrôle impossible : refus."""
    try:
        resultat = subprocess.run(['pdftotext', '-f', str(int(page)), '-l', str(int(page)), '-enc', 'UTF-8', str(chemin), '-'],
                                  capture_output=True, timeout=60)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False
    if resultat.returncode:
        return False
    tete = resultat.stdout.decode('utf-8', errors='replace')[:1500]
    titre = re.search(r'cahier\s+des\s+charges\s+de\s+l.appellation\s+d.origine\s+(?:contr[ôo]l[ée]e|prot[ée]g[ée]e)\s*'
                      r'[«“"]\s*([^»”"]+?)\s*[»”"]', tete, re.I)
    return bool(titre) and BOA.n(titre[1]) in BOA.names_of(nom) and 'procedure nationale d opposition' not in BOA.n(tete)


def registre_bo(passe1, passe2, dossier):
    """Sélectionne les pièces des passes BO disponibles dans le dossier hors ligne.

    Une pièce n'est retenue que sur un appariement positif : contrôle de la passe (nom en tête, sans procédure
    d'opposition) ou, à défaut, le même contrôle refait sur le PDF. Retourne le registre, les pièces absentes et
    les pièces écartées faute d'appariement."""
    registre, absents, ecartes, vus, rejetes = {}, [], [], set(), set()
    for lignes, champ in ((passe1, 'suivants'), (passe2, 'autres')):
        for r in lignes:
            retenu = r.get('retenu')
            for doc in (retenu, *r.get(champ, [])):
                if not isinstance(doc, dict) or not doc.get('url'):
                    continue
                controle = doc.get('controle_pdf') or (r.get('controle_pdf') if doc is retenu else None)
                if controle is not None and (controle.get('pno_en_tete') or controle.get('nom_en_tete') is not True):
                    continue
                url = doc['url'].rstrip('/') + '/telechargement'
                if not (m := BO.fullmatch(url)):
                    raise ValueError(f'URL BO Agri invalide : {url!r}')
                cle = r['slug'], m[1]
                if cle in vus or (*cle, doc.get('page')) in rejetes:
                    continue
                chemin = dossier / f'{m[1]}.bin'
                if not chemin.is_file():
                    absents.append((r['slug'], url))
                    continue
                with chemin.open('rb') as f:
                    if f.read(5) != b'%PDF-':
                        absents.append((r['slug'], url))
                        continue
                # Nom de l'appellation, pas la cible de recherche (préfixe hérité de la passe 2).
                nom = r.get('nom') or doc.get('cible') or r.get('cible')
                if controle is None and doc.get('page'):
                    # Recueil : la page indiquée est relue, avant la déduplication par document.
                    ok = bool(nom) and page_titree(chemin, doc['page'], nom)
                else:
                    ok = controle is not None or (bool(nom) and nom_en_tete(chemin, nom))
                if not ok:
                    rejetes.add((*cle, doc.get('page')))
                    ecartes.append((r['slug'], url))
                    continue
                vus.add(cle)
                registre.setdefault(r['slug'], {'cdc': []})['cdc'].append({'url': url, 'name_ok': True})
    return registre, absents, ecartes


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


def approximatives():
    """Dates approximatives du complément sans date dans la référence principale (Irancy, Pernand-Vergelesses,
    Santenay) : non régénérées, car une ligne de la référence primerait et effacerait le marqueur ; le complément
    les garde avec leur provenance."""
    chemin, reference = DATA / 'faits_dates_complement.json', DATA / 'faits_appellations.csv'
    if not chemin.exists():
        return set()
    with reference.open(encoding='utf-8', newline='') as f:
        datees = {r['slug'] for r in csv.DictReader(f) if r.get('date_decret')}
    return {c['slug'] for c in json.loads(chemin.read_text(encoding='utf-8')) if c.get('approximative')} - datees


def regenerer(apps, sources, bo):
    lire = lru_cache(maxsize=24)(texte_pdf)
    exclues = approximatives()
    for app in apps:
        preuve = dates.determiner(app['nom'], (
            (source, url, lire(chemin)) for source, url, chemin in documents(app, sources, bo)
        ))
        if preuve and app['slug'] in exclues:
            print(f"Date approximative conservée au complément : {app['slug']}")
        elif preuve:
            yield {k: app[k] for k in COLONNES[:3]} | preuve


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sources', type=Path, required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--bo', type=Path, help='registre BO Agri (JSON par slug, cdc triés et nom contrôlé)')
    mode.add_argument('--passes', type=Path, nargs=2, metavar='JSONL', help='résultats des deux passes, dans l’ordre')
    ap.add_argument('--sortie', type=Path, required=True)
    args = ap.parse_args(argv)
    apps = json.loads(JOINTURES.read_text(encoding='utf-8'))
    if args.bo:
        bo = json.loads(args.bo.read_text(encoding='utf-8'))
    else:
        p1, p2 = (list(map(json.loads, f.read_text(encoding='utf-8').splitlines())) for f in args.passes)
        bo, absents, ecartes = registre_bo(p1, p2, args.sources / 'bo-agri')
        for slug, url in absents:
            print(f'Pièce BO absente ou non PDF : {slug} {url}')
        for slug, url in ecartes:
            print(f'Pièce BO écartée, nom absent de l’en-tête ou procédure d’opposition : {slug} {url}')
    lignes = list(regenerer(apps, args.sources, bo))
    with args.sortie.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES, lineterminator='\n')
        writer.writeheader()
        writer.writerows(lignes)
    print(f'{len(lignes)} dates justifiées')


if __name__ == '__main__':
    main()
