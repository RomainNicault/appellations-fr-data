"""Mesures Douanes par appellation (colonnes de mesure de data/faits_appellations.csv), reproductibles depuis le dépôt.

Source ouverte : Douanes (DGDDI), « Superficies et volumes déclarés en production », un classeur par campagne
(https://www.douane.gouv.fr/la-douane/opendata/mots-cles/vigne-et-vin). Rattachement aux appellations par les codes
produit de data/appellations.json (`douanes`, `alias_douanes`, `hors_perimetre_douanes`).

Deux étapes :
  python -m cahiers_aop.mesures extraire --cache DIR   télécharge les classeurs (réseau), vérifie leur empreinte et
                                                       écrit data/douanes_lignes.json (lignes AOP, libellé compris)
  python -m cahiers_aop.mesures regenerer [--sortie F] [--audit F]
                                                       recalcule les mesures hors ligne ; les colonnes de date de
                                                       faits_appellations.csv sont reprises telles quelles

Règles : lignes AOP (code 1B, 1R, 1S + numéro), Cognac exclu ; un code se rattache à l'appellation qui le revendique le
plus précisément (code exact, préfixe étoilé, numéro) ; libellé non confirmé par le nom ou un alias = périmètre incertain,
l'appellation n'a alors aucune mesure ; « donnée confidentialisée » masque la mesure de la campagne ; moyenne des
campagnes publiques, arrondie au dixième. Suffixe M ou P = effervescent, compté aussi dans sa couleur.
"""
import argparse
import csv
from collections import defaultdict
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys
import unicodedata
from urllib.request import Request, urlopen

from cahiers_aop import DATA

LIGNES = DATA / 'douanes_lignes.json'
REFERENCE = DATA / 'faits_appellations.csv'
BASE = 'https://www.douane.gouv.fr/sites/default/files/'
CLASSEURS = {
    2021: (BASE + '2022-07/11/Superficies%20et%20volumes%20d%C3%A9clar%C3%A9s%20en%20production%202021%20OPENDATA-1_0.xls',
           'f205d0227374cfcbbff138b7dc5da35afea97cf93638ba7cdc5ed391bb974c7d'),
    2022: (BASE + '2023-06/20/Copie%20de%20Superficies%20et%20volumes%20d%C3%A9clar%C3%A9s%20en%20production%202022%20OPENDATA.xlsx',
           '7680d3948774a272a740a01ca0faedf6e072abc404d461d1194ce677cbbb8af1'),
    2023: (BASE + '2024-08/12/Superficies%20et%20volumes%20d%C3%A9clar%C3%A9s%20en%20production%202023%20publication%20OPENDATA.xlsx',
           'bad5eb60246aae6cab9e6881504a8ed68d51c5ecdd86cc559006efb777bca772'),
    2024: (BASE + '2025-05/25/Superficies%20et%20volumes%20d%C3%A9clar%C3%A9s%20en%20production%202024%20publication%20OPENDATA_0.xlsx',
           '58c5b2d0f5b5af1f085fa8aa297a1b113659a90cdd98635aa1d78e1c513380bb'),
}
IDENTITE = ('appellation_id', 'slug', 'nom')
MESURES = ('surface_moy_ha', 'volume_moy_hl', 'rouge_hl', 'rose_hl', 'blanc_hl', 'effervescent_hl')
COULEURS = ('rouge', 'rose', 'blanc', 'effervescent')
CAMPAGNES_COULEURS = tuple(f'campagnes_{couleur}' for couleur in COULEURS)
DATES = ('date_decret', 'source_date', 'url_date')
COLONNES = (*IDENTITE, 'campagnes', *MESURES, *CAMPAGNES_COULEURS, *DATES)
ABREVIATIONS = {
    'st': 'saint', 'ste': 'sainte', 'ctes': 'cotes', '1c': 'premier cru',
    'bgne': 'bourgogne', 'cdrv': 'cotes du rhone villages', 'vds': 'vin de savoie',
}
AUDIT = ('appellation', 'code', 'libellé', 'décision', 'campagne', 'ligne')


def _norm(texte):
    decompose = unicodedata.normalize('NFKD', texte.lower())
    return ''.join(c for c in decompose if not unicodedata.combining(c))


def _mots(texte):
    return re.sub(r'[^\w]+', ' ', _norm(texte)).strip()


def _tableur(path):
    """Lignes de la première feuille ; xlrd et openpyxl ne servent qu'à l'extraction."""
    if path.suffix == '.xls':
        import xlrd

        with xlrd.open_workbook(str(path)) as classeur:
            feuille = classeur.sheet_by_index(0)
            yield from (feuille.row_values(i) for i in range(feuille.nrows))
    else:
        import openpyxl

        classeur = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            yield from classeur.active.values
        finally:
            classeur.close()


def _valeur(valeur, path, code):
    if type(valeur) in (int, float) and math.isfinite(valeur):
        return valeur
    if _norm(str(valeur).strip()) == 'donnee confidentialisee':
        return None
    raise ValueError(f'{path}: mesure Douanes invalide pour {code}: {valeur!r}')


def lignes_classeur(path):
    """Lignes AOP d'un classeur : (numéro de ligne, code, libellé, ha, hl), None si confidentialisé."""
    for numero, ligne in enumerate(_tableur(path), 1):
        segment, code, nom, ha, hl = (*ligne, None, None, None, None, None)[:5]
        if str(segment).strip() != 'AOP' or not re.match(r'^1[BRS]\d{3}', str(code)):
            continue
        if 'cognac' in _norm(str(nom)):
            continue
        yield numero, str(code).rstrip(), str(nom), _valeur(ha, path, code), _valeur(hl, path, code)


def _json_lignes(document):
    """JSON valide, une ligne Douanes par ligne de texte : diff lisible d'une republication."""
    blocs = []
    for annee, campagne in document['campagnes'].items():
        lignes = ',\n'.join('    ' + json.dumps(ligne, ensure_ascii=False) for ligne in campagne['lignes'])
        blocs.append(f'  {json.dumps(annee)}: {{"url": {json.dumps(campagne["url"])}, '
                     f'"sha256": {json.dumps(campagne["sha256"])}, "lignes": [\n{lignes}\n  ]}}')
    return f'{{"source": {json.dumps(document["source"])}, "campagnes": {{\n' + ',\n'.join(blocs) + '\n}}\n'


def extraire(cache):
    """Télécharge les classeurs absents du cache, vérifie leur empreinte, écrit data/douanes_lignes.json."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    document = {'source': 'https://www.douane.gouv.fr/la-douane/opendata/mots-cles/vigne-et-vin', 'campagnes': {}}
    for annee, (url, empreinte) in CLASSEURS.items():
        path = cache / f'{annee}{Path(url).suffix}'
        if not path.is_file():
            requete = Request(url, headers={'User-Agent': 'appellations-fr-data (+https://github.com/RomainNicault/appellations-fr-data)'})
            with urlopen(requete, timeout=120) as reponse:
                path.write_bytes(reponse.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != empreinte:
            raise ValueError(f'{path}: empreinte différente de la référence ; classeur republié, vérifier avant de remplacer')
        document['campagnes'][str(annee)] = {'url': url, 'sha256': empreinte,
                                             'lignes': [list(ligne) for ligne in lignes_classeur(path)]}
    LIGNES.write_text(_json_lignes(document), encoding='utf-8')
    return {annee: len(c['lignes']) for annee, c in document['campagnes'].items()}


def _index(apps):
    index = defaultdict(lambda: defaultdict(set))
    for app in apps:
        for cle in app['douanes']:
            if re.fullmatch(r'[0-9]{3}', cle):
                numero = cle
            elif re.fullmatch(r'1[BRS][0-9]{3}[ A-Z0-9]*\*?', cle):
                numero = cle[2:5]
            else:
                raise ValueError(f"Jointure Douanes invalide pour {app['slug']}: {cle!r}")
            index[numero][cle].add(app['slug'])
    return index


def _appellation(code, index):
    revendications = defaultdict(set)
    for cle, slugs in index.get(code[2:5], {}).items():
        if cle == code:
            precision = (2, 0)
        elif cle.endswith('*') and code.startswith(cle[:-1]):
            precision = (1, len(cle))
        elif cle == code[2:5]:
            precision = (0, 0)
        else:
            continue
        revendications[precision].update(slugs)
    if not revendications:
        return None
    slugs = revendications[max(revendications)]
    if len(slugs) > 1:
        raise ValueError(f"Conflit de jointure Douanes pour {code}: {', '.join(sorted(slugs))}")
    return next(iter(slugs))


def _totaux(lignes):
    totaux = defaultdict(float)
    masques = set()
    for code, ha, hl in lignes:
        cles = (code[1], 'E') if code[5:6] in ('M', 'P') else (code[1],)
        if ha is None or hl is None:
            masques.update(('ha', 'hl'))
        else:
            totaux['ha'] += ha
            totaux['hl'] += hl
        for cle in cles:
            if hl is None:
                masques.add(cle)
            else:
                totaux[cle] += hl
    return totaux, masques


def _moyennes(campagnes):
    par_annee = {annee: _totaux(lignes) for annee, lignes in campagnes.items()}
    mesures = {}
    colonnes = ('campagnes', 'campagnes', *CAMPAGNES_COULEURS)
    for champ, cle, colonne in zip(MESURES, ('ha', 'hl', 'R', 'S', 'B', 'E'), colonnes, strict=True):
        publics = {a: t[cle] for a, (t, m) in par_annee.items() if cle in t and cle not in m}
        if publics or not any(cle in m for _, m in par_annee.values()):
            publics.update((a, t.get(cle, 0.0)) for a, (t, m) in par_annee.items() if not m)
        if publics:
            mesures[champ] = round(mean(publics.values()), 1)
            mesures[colonne] = '|'.join(f'{a}-{a + 1}' for a in sorted(publics))
    return mesures


def _libelle(texte):
    if 'Ã' in texte:
        try:
            texte = texte.encode('cp1252').decode('utf-8')
        except UnicodeError:
            pass
    return ' ' + ' '.join(ABREVIATIONS.get(m, m) for m in _mots(texte).split()) + ' '


def _confirme(libelle, noms):
    normalise = _libelle(libelle)
    return any(nom.strip() and nom in normalise for nom in noms)


def mesures(campagnes, apps):
    """Mesures par slug et audit des rattachements, depuis {année: [(numéro, code, libellé, ha, hl)]}."""
    index = _index(apps)
    noms = {a['slug']: tuple(map(_libelle, [a['nom'], *a.get('alias_douanes', [])])) for a in apps}
    exclusions = {a['slug']: set(a.get('hors_perimetre_douanes', [])) for a in apps}
    par_app = defaultdict(lambda: defaultdict(list))
    incertains = set()
    audit = []
    attribution = {}
    for annee, lignes in campagnes.items():
        for numero, code, libelle, ha, hl in lignes:
            if code not in attribution:
                attribution[code] = _appellation(code, index)
            slug = attribution[code]
            if slug is None:
                candidats = index.get(code[2:5], {})
                for candidat in sorted(set().union(*candidats.values())):
                    decision = 'hors_codes'
                    if code in exclusions[candidat]:
                        decision = 'hors_perimetre'
                    elif _confirme(libelle, noms[candidat]):
                        incertains.add(candidat)
                        decision = 'code_non_confirme'
                    audit.append((candidat, code, libelle, decision, annee, numero))
                continue
            if code in exclusions[slug]:
                decision = 'hors_perimetre'
            elif not _confirme(libelle, noms[slug]):
                incertains.add(slug)
                decision = 'libelle_non_confirme'
            else:
                par_app[slug][annee].append((code, ha, hl))
                decision = 'retenu'
            audit.append((slug, code, libelle, decision, annee, numero))
    audit = [(slug, code, libelle, 'perimetre_incertain' if d == 'retenu' and slug in incertains else d, a, n)
             for slug, code, libelle, d, a, n in audit]
    return {slug: _moyennes(c) for slug, c in par_app.items() if slug not in incertains}, audit


def regenerer(sortie=REFERENCE, audit=None):
    """Recalcule les colonnes de mesure ; dates reprises de la référence ; écrit la table et, sur demande, l'audit."""
    if audit is not None:
        # Refus avant toute écriture : l'audit ne remplace jamais la référence, la sortie ni un fichier existant.
        cible = Path(audit)
        if cible.resolve() in {REFERENCE.resolve(), Path(sortie).resolve()}:
            raise ValueError(f"audit {audit} : désigne la référence ou la sortie")
        if cible.exists() or cible.is_symlink():
            raise ValueError(f"audit {audit} : fichier déjà présent")
    apps = json.loads((DATA / 'appellations.json').read_text(encoding='utf-8'))
    document = json.loads(LIGNES.read_text(encoding='utf-8'))
    campagnes = {int(a): [tuple(ligne) for ligne in c['lignes']] for a, c in document['campagnes'].items()}
    par_app, decisions = mesures(campagnes, apps)
    with REFERENCE.open(encoding='utf-8', newline='') as fichier:
        dates = {r['slug']: {c: r[c] for c in DATES if r[c]} for r in csv.DictReader(fichier)}
    lignes = []
    for app in apps:
        valeurs = par_app.get(app['slug'], {}) | dates.get(app['slug'], {})
        if valeurs:
            lignes.append({k: app[k] for k in IDENTITE} | valeurs)
    contenu = StringIO(newline='')
    writer = csv.DictWriter(contenu, COLONNES, lineterminator='\n')
    writer.writeheader()
    writer.writerows(lignes)
    Path(sortie).write_text(contenu.getvalue(), encoding='utf-8', newline='')
    if audit is not None:
        with Path(audit).open('x', encoding='utf-8', newline='') as fichier:
            csv.writer(fichier, lineterminator='\n').writerows([AUDIT, *decisions])
    return {'lignes': len(lignes), 'avec_mesures': sum(1 for m in par_app.values() if m)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers_aop.mesures', description=__doc__.split('\n')[0])
    sous = ap.add_subparsers(dest='commande', required=True)
    sous.add_parser('extraire').add_argument('--cache', required=True, help='Dossier des classeurs téléchargés')
    regen = sous.add_parser('regenerer')
    regen.add_argument('--sortie', default=str(REFERENCE))
    regen.add_argument('--audit')
    a = ap.parse_args(argv)
    try:
        resultat = extraire(a.cache) if a.commande == 'extraire' else regenerer(a.sortie, a.audit)
    except ValueError as e:
        ap.error(str(e))
    json.dump(resultat, sys.stdout, ensure_ascii=False)
    print()


if __name__ == '__main__':
    main()
