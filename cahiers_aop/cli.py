"""Commande unique des cahiers AOP : régénère l'export et signale les cahiers modifiés.

Usage : python -m cahiers_aop.cli regenerer [--dest DIR]
        python -m cahiers_aop.cli rafraichir [--dest DIR]   (réseau BO : rejoue les passes 1 et 2)
Le rapport des changements (nouveaux, modifiés, disparus) s'imprime et s'écrit dans
CAHIERS_ROOT/changements/<horodatage>.json ; l'export n'est basculé qu'une fois construit.
"""
import argparse
import csv
import datetime
import json
import shutil
import sys
from pathlib import Path

from cahiers_aop import BO_DIR, EXPORT, ROOT, donnee
from cahiers_aop import bo, exporter, passe1, passe2

CLES = ('statut', 'pdf_sha256', 'date_acte', 'bo_uuid')


def lire_index(dossier):
    f = Path(dossier) / 'index.csv'
    if not f.exists():
        return {}
    with f.open(newline='') as h:
        return {r['slug']: r for r in csv.DictReader(h)}


def comparer(avant, apres):
    """Écarts entre deux index : appellations nouvelles, disparues, et cahiers modifiés (clés CLES)."""
    modifies = {}
    for slug in sorted(avant.keys() & apres.keys()):
        diff = {k: [avant[slug][k], apres[slug][k]] for k in CLES if avant[slug][k] != apres[slug][k]}
        if diff:
            modifies[slug] = diff
    return dict(nouvelles=sorted(apres.keys() - avant.keys()), disparues=sorted(avant.keys() - apres.keys()), modifies=modifies)


def importer_marche(dest, source):
    """Actualise seulement la section consommateur depuis un export des mêmes PDF."""
    dest, source = Path(dest), Path(source)
    rapport = comparer(lire_index(dest), lire_index(source))
    if any(rapport.values()):
        raise ValueError('Les deux exports ne portent pas sur les mêmes cahiers')
    for fichier in (dest / 'appellations').glob('*.json'):
        fiche = json.loads(fichier.read_text(encoding='utf-8'))
        autre = json.loads((source / 'appellations' / fichier.name).read_text(encoding='utf-8'))
        champs = fiche.get('champs')
        if not champs:
            continue
        section = (autre.get('champs') or {}).get('mise_en_marche')
        if section:
            champs['mise_en_marche'] = section
        else:
            champs.pop('mise_en_marche', None)
        part = fichier.with_suffix('.part')
        part.write_text(json.dumps(fiche, ensure_ascii=False, indent=1), encoding='utf-8')
        part.replace(fichier)
    shutil.copy(Path(__file__).with_name('SCHEMA.md'), dest / 'SCHEMA.md')


def regenerer(dest, tolerance=3):
    dest = Path(dest)
    if not (BO_DIR / 'passe1.jsonl').exists():
        sys.exit(f"{BO_DIR / 'passe1.jsonl'} absent : lancer d'abord « cahiers-aop rafraichir » (premier remplissage du cache).")
    avant = lire_index(dest)
    nouveau = dest.with_name(dest.name + '.nouveau')
    sys.argv = ['exporter', '--dest', str(nouveau)]
    exporter.main()
    apres = lire_index(nouveau)
    perdus = sum(r['statut'] == 'trouve' for r in avant.values()) - sum(r['statut'] == 'trouve' for r in apres.values())
    if perdus > tolerance:
        sys.exit(f"{perdus} cahiers trouvés en moins : export refusé, ancien export conservé ({nouveau} à examiner).")
    rapport = comparer(avant, apres)
    if dest.exists():
        shutil.rmtree(dest)
    nouveau.rename(dest)
    rapport['date'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    rep = ROOT / 'changements'
    rep.mkdir(parents=True, exist_ok=True)
    (rep / (rapport['date'].replace(':', '') + '.json')).write_text(json.dumps(rapport, ensure_ascii=False, indent=1))
    n = len(rapport['modifies'])
    print(f"{len(rapport['nouvelles'])} nouvelles, {len(rapport['disparues'])} disparues, {n} modifiées")
    for slug, d in rapport['modifies'].items():
        print(' ', slug, {k: v[1] for k, v in d.items()})
    return rapport


def retenus(chemin):
    with open(chemin, encoding='utf-8') as f:
        return sum(1 for ligne in f if json.loads(ligne).get('retenu'))


def plus_ancien(retenu, precedent):
    """Vrai si `retenu` classe strictement avant `precedent` selon les clés de tri des passes : date d'acte
    (`act_date` en passe 1, `date` en passe 2), sinon date BO ; puis date BO."""
    def cle(c):
        acte = c.get('act_date') or c.get('date')
        return (acte or c.get('date_bo') or '', c.get('date_bo') or '')
    return cle(retenu) < cle(precedent)


def exploitable(rec):
    """Vrai si l'export accepterait le retenu précédent : PDF en cache lisible par `exporter.pdf_info` (même contrôle
    que l'export, code retour de pdftotext compris) et, en passe 1, sans bandeau de procédure nationale d'opposition.
    Seul un tel résultat est protégé contre un acte plus ancien : un candidat inexploitable ne bloque pas le retour
    d'un cahier valide."""
    b = rec['retenu']
    info, tx = exporter.pdf_info(b['url'])
    if not info:
        return False
    return 'controle_pdf' not in rec or not bo.pno_en_tete(tx, b.get('act_date'))


def reporter(nouveau, precedent):
    """Reporte les résultats précédents quand la collecte n'a rien retrouvé, ou n'a retrouvé qu'un acte plus ancien
    que celui déjà retenu : le classement du BO varie (Anjou 2026 absent d'une recherche sur deux), un cahier déjà
    retenu n'est ni perdu ni remplacé par une version antérieure. La protection contre l'acte plus ancien ne vaut que
    pour un résultat exploitable (voir `exploitable`) ; un mauvais choix exploitable se lève en retirant sa ligne de
    `bo/passe1.jsonl` ou `bo/passe2.jsonl` avant la collecte suivante."""
    if not precedent.exists():
        return []
    def lire(f):
        with open(f, encoding='utf-8') as h:
            return [json.loads(ligne) for ligne in h]
    anciens = {r['slug']: r for r in lire(precedent)}
    lignes, reportes = [], []
    for r in lire(nouveau):
        a = anciens.get(r['slug'])
        if a and a.get('retenu') and (not r.get('retenu') or (plus_ancien(r['retenu'], a['retenu']) and exploitable(a))):
            r = dict(a, reporte=True)
            reportes.append(r['slug'])
        lignes.append(r)
    with open(nouveau, 'w', encoding='utf-8') as h:
        for r in lignes:
            h.write(json.dumps(r, ensure_ascii=False) + '\n')
    return reportes


def rafraichir(tolerance=3):
    """Rejoue les passes 1 et 2 au BO Agri dans des fichiers `.nouveau` ; ne remplace les résultats que si la collecte n'en perd pas plus de `tolerance`."""
    BO_DIR.mkdir(parents=True, exist_ok=True)
    p1, p2 = BO_DIR / 'passe1.jsonl', BO_DIR / 'passe2.jsonl'
    n1, n2 = p1.with_name('passe1.jsonl.nouveau'), p2.with_name('passe2.jsonl.nouveau')
    bo.FRAIS[0] = True
    if bo.search('Pommard') is None:
        sys.exit('BO Agri injoignable : collecte annulée, résultats précédents conservés.')
    passe1.main(['passe1', str(donnee('tous.json')), str(n1)])
    sys.argv = ['passe2', str(n1), str(n2)]
    passe2.main_cli()
    avant = retenus(p1) + (retenus(p2) if p2.exists() else 0)
    reportes = reporter(n1, p1) + reporter(n2, p2)
    if reportes:
        print(len(reportes), 'résultats reportés de la collecte précédente :', ', '.join(sorted(reportes)))
    apres = retenus(n1) + retenus(n2)
    if apres < avant - tolerance:
        sys.exit(f"collecte refusée : {apres} cahiers retenus contre {avant} avant ; résultats précédents conservés ({n1.name}, {n2.name} à examiner). Réseau BO Agri injoignable ?")
    n1.replace(p1)
    n2.replace(p2)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers')
    ap.add_argument('commande', choices=['regenerer', 'rafraichir', 'table'])
    ap.add_argument('--dest', default=str(EXPORT))
    ap.add_argument('--marche-depuis', help='table : importer uniquement la mise en marché d’un export régénéré')
    a = ap.parse_args(argv)
    if a.marche_depuis:
        if a.commande != 'table':
            ap.error('--marche-depuis exige table')
        importer_marche(a.dest, a.marche_depuis)
    if a.commande == 'table':
        from cahiers_aop import table
        return table.main(['--export', a.dest])
    if a.commande == 'rafraichir':
        rafraichir()
    regenerer(a.dest)


if __name__ == '__main__':
    main()
