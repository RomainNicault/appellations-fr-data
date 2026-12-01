"""Contrôle par eAmbrosia : compare le document unique publié par l'UE aux valeurs de la table appellation × couleur.

Le document unique sert de second regard, jamais de source principale : il peut être antérieur au cahier en vigueur.
Collecte (réseau) : cahiers-aop eambrosia --collecter ; les fiches et pièces PDF sont gardées sous CAHIERS_ROOT/eambrosia.
Sortie : export/controle_eambrosia.csv (une ligne par appellation et champ comparé, accord 1 ou 0).
Usage : python -m cahiers_aop.eambrosia [--collecter] [--export DIR]
"""
import argparse
import csv
import datetime
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

from cahiers_aop import DATA, EXPORT, ROOT

API = 'https://webgate.ec.europa.eu/eambrosia-api/api'
CACHE = ROOT / 'eambrosia'
CHAMPS = ('slug', 'gi', 'piece', 'date_document_unique', 'date_acte', 'champ', 'table', 'document_unique', 'accord')


def cle(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def telecharger(url, dest):
    if dest.exists():
        return dest.read_bytes()
    req = urllib.request.Request(url, headers={'User-Agent': 'appellations-fr-data (controle eAmbrosia)'})
    with urllib.request.urlopen(req, timeout=120) as r:
        b = r.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + '.part')
    part.write_bytes(b)
    part.replace(dest)
    time.sleep(0.5)
    return b


def rattacher(liste, appellations, jointure):
    """giIdentifier par appellation : nom, puis noms SIQO (mère comprise), « St- » développé."""
    index = {}
    for g in liste:
        if 'FR' in g.get('countries', []) and g.get('productType') == 'WINE' and g.get('giType') == 'PDO':
            for nom in g['protectedNames']:
                index.setdefault(cle(nom), g['giIdentifier'])
    lien = {}
    for a in appellations:
        noms = [a['nom']] + [nom for _, nom in jointure.get(a['slug'], {}).get('apps', [])]
        noms += [re.sub(r'\bSte-', 'Sainte-', re.sub(r'\bSt-', 'Saint-', nom)) for nom in noms]
        lien[a['slug']] = next((index[cle(nom)] for nom in noms if cle(nom) in index), None)
    return lien


def pieces(fiche, entree_liste):
    """Identifiants des pièces candidates, des plus récentes aux plus anciennes."""
    ids = {int(d['uri'].rsplit('/', 1)[-1]) for a in fiche.get('amendment') or [] for d in a.get('document') or []}
    ids |= {int(p['uri']) for p in entree_liste.get('publications') or [] if p['text'].startswith('Ares') and p['uri'].isdigit()}
    return sorted(ids, reverse=True)


def collecter():
    liste = json.loads(telecharger(f'{API}/v1/geographical-indications', CACHE / 'liste.json'))
    par_gi = {g['giIdentifier']: g for g in liste}
    lien = rattacher(liste, json.loads((DATA / 'appellations.json').read_text()), json.loads((DATA / 'jointure.json').read_text()))
    for gi in sorted({g for g in lien.values() if g}):
        fiche = json.loads(telecharger(f'{API}/v2/geographical-indications/{gi}', CACHE / 'fiches' / f'{gi}.json'))
        for i in pieces(fiche, par_gi[gi]):
            try:
                telecharger(f'{API}/v1/attachments/{i}', CACHE / 'pieces' / f'{i}.pdf')
            except OSError as e:
                print(gi, i, 'pièce indisponible :', e, file=sys.stderr)
    (CACHE / 'lien.json').write_text(json.dumps(lien, ensure_ascii=False, indent=0))


def _section(t, debut, fin):
    m = re.search(debut, t, re.I)
    if not m:
        return ''
    f = re.search(fin, t[m.end():], re.I)
    return t[m.end():m.end() + f.start()] if f else t[m.end():m.end() + 4000]


def _nb(x):
    return float(x.replace(',', '.'))


def lire_document_unique(texte):
    """Rendements maximaux, densité minimale, degré naturel minimum et cépages principaux d'un document unique."""
    i = texte.find('DOCUMENT UNIQUE')
    if i < 0:
        return None
    du = texte[i:]
    titre = r'\n\s*\d+(?:\.\d+)*\.?\s+'
    rend = _section(du, r'Rendements?\s+maximaux', titre + r'(?:zone|aire|principale|lien)')
    var = _section(du, r'(?:Principale\(s\)\s+vari[ée]t[ée]\(s\)|C[ée]pages\s+principaux)[^\n]*', titre + r'(?:lien|autres|description)')
    plat = re.sub(r'\s+', ' ', du)
    dens = [int(re.sub(r'\D', '', x)) for x in re.findall(r'densit[ée][^.]{0,80}?(\d[\d  ]{2,6})\s*pieds', plat, re.I)]
    tav = [_nb(x) for x in re.findall(r'(?:TAV|titre alcoom[ée]trique volumique)\s+naturel\s+minimum[^.%]{0,40}?(\d{1,2}(?:,\d+)?)\s*%', plat, re.I)]
    cep = {cle(m[1]) for m in re.finditer(r'^\s*([A-Za-zÀ-ÿ\'’ -]{3,40}?)\s+(?:[BNGR]|Rs|Gr|Rg)\b(?:\s*[-–,].*)?$', var, re.M)}
    return dict(rendements=sorted({_nb(x) for x in re.findall(r'(\d{2,3}(?:,\d)?)\s*(?:hectolitres?|hl)', rend, re.I)}),
                densite=min(dens) if dens else None, tav_min=min(tav) if tav else None, cepages=sorted(cep - {''}))


def _texte_pdf(p):
    return subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(p), '-'], capture_output=True, timeout=120).stdout.decode('utf-8', 'replace')


def _date(fiche, piece):
    for a in fiche.get('amendment') or []:
        if any(d['uri'].endswith(f'/{piece}') for d in a.get('document') or []):
            d = a.get('approvalDate') or a.get('publicationDate')
            return datetime.datetime.strptime(d, '%d-%m-%Y').date().isoformat() if d else ''
    return ''


def comparer(table, du):
    """Lignes de contrôle pour une appellation : rendement maximal du document unique = rendement butoir du cahier."""
    acte = table[0]['cahier_date_acte'] or ''
    out = []

    def ligne(champ, valeur_table, valeur_du, accord):
        out.append(dict(champ=champ, table=json.dumps(valeur_table, ensure_ascii=False), document_unique=json.dumps(valeur_du, ensure_ascii=False),
                        accord=int(accord), date_acte=acte))

    butoir = sorted({float(r['rendement_butoir_hl_ha']) for r in table if r['rendement_butoir_hl_ha']})
    if butoir and du['rendements']:
        ligne('rendement_butoir_hl_ha', butoir, du['rendements'], set(butoir) <= set(du['rendements']))
    dens = [int(r['densite_min_pieds_ha']) for r in table if r['densite_min_pieds_ha']]
    if dens and du['densite']:
        ligne('densite_min_pieds_ha', min(dens), du['densite'], min(dens) == du['densite'])
    tav = [float(r['degre_naturel_min_pct']) for r in table if r['degre_naturel_min_pct']]
    if tav and du['tav_min']:
        ligne('degre_naturel_min_pct', min(tav), du['tav_min'], min(tav) == du['tav_min'])
    cep = {cle(c) for r in table if r['cepages'] for c in json.loads(r['cepages'])}
    if cep and du['cepages']:
        absents = sorted(set(du['cepages']) - cep)
        ligne('cepages_principaux_absents_de_la_table', [], absents, not absents)
    return out


def ecrire(export=EXPORT):
    lien = json.loads((CACHE / 'lien.json').read_text())
    par_gi = {g['giIdentifier']: g for g in json.loads((CACHE / 'liste.json').read_text())}
    with (Path(export) / 'appellation_couleur.csv').open(encoding='utf-8', newline='') as f:
        table = list(csv.DictReader(f))
    par_slug = {}
    for r in table:
        par_slug.setdefault(r['slug'], []).append(r)
    lignes = []
    for slug, gi in sorted(lien.items()):
        if not gi or slug not in par_slug:
            continue
        fiche = json.loads((CACHE / 'fiches' / f'{gi}.json').read_text())
        for i in pieces(fiche, par_gi[gi]):
            p = CACHE / 'pieces' / f'{i}.pdf'
            du = lire_document_unique(_texte_pdf(p)) if p.exists() else None
            if du:
                base = dict(slug=slug, gi=gi, piece=i, date_document_unique=_date(fiche, i))
                lignes += [dict(base, **x) for x in comparer(par_slug[slug], du)]
                break
    chemin = Path(export) / 'controle_eambrosia.csv'
    part = chemin.with_name(chemin.name + '.part')
    with part.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS, lineterminator='\n')
        w.writeheader()
        w.writerows(lignes)
    part.replace(chemin)
    return chemin, lignes


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers-aop eambrosia')
    ap.add_argument('--collecter', action='store_true', help='interroge eAmbrosia (réseau) avant de comparer')
    ap.add_argument('--export', default=str(EXPORT))
    a = ap.parse_args(argv)
    if a.collecter:
        collecter()
    chemin, lignes = ecrire(a.export)
    print(len({x['slug'] for x in lignes}), 'appellations comparées,', sum(1 for x in lignes if not x['accord']), 'écarts ->', chemin)


if __name__ == '__main__':
    main()
