"""Superficies et volumes en production par produit (Douanes, open data) rattachés aux appellations par code produit.

Sources ouvertes :
  Douanes, « Superficies et volumes en production par produit », une feuille par campagne : https://www.douane.gouv.fr/la-douane/opendata
  INAO, référentiel SIQO (colonne cvi_douane) : https://www.data.gouv.fr/
Sortie : cahiers_aop/data/douanes_produits.json, par code produit de base : {campagne: [surface_ha, volume_hl]}.
Le code produit commence par 1 (AOP) puis B (blanc), R (rouge) ou S (rosé) ; un suffixe lettre (D vin apte, M vin de base...) distingue
des produits intermédiaires, exclus : seuls les codes de base et le suffixe S sont gardés.
Usage : cahiers-aop douanes --fichier 2022=F.xlsx --fichier 2023=F.xlsx ... --siqo siqo.csv
"""
import argparse
import csv
import json
import re
from pathlib import Path

from cahiers_aop import DATA

CODE = re.compile(r'(1[BRS]\d{3})(S?)')
COULEUR = {'B': 'blanc', 'R': 'rouge', 'S': 'rose'}


def lire_feuille(chemin):
    """Lignes AOP d'une feuille Douanes : code de base -> (surface_ha, volume_hl), valeurs confidentialisées ignorées."""
    chemin = Path(chemin)
    if chemin.suffix == '.xls':
        import xlrd
        feuille = xlrd.open_workbook(chemin).sheet_by_index(0)
        lignes = [feuille.row_values(i) for i in range(feuille.nrows)]
    else:
        import openpyxl
        lignes = list(openpyxl.load_workbook(chemin, read_only=True, data_only=True).active.iter_rows(values_only=True))
    out = {}
    for r in lignes:
        if not r or r[0] != 'AOP':
            continue
        m = CODE.fullmatch(str(r[1]).strip().replace(' ', ''))
        if not m or not isinstance(r[3], (int, float)) or not isinstance(r[4], (int, float)):
            continue
        s, v = out.get(m[1], (0.0, 0.0))
        out[m[1]] = (s + r[3], v + r[4])
    return out


def lire_siqo(chemin):
    """Produits viticoles publiés : appellation (identifiant INAO) -> codes de base, avec leur type (base ou dénomination)."""
    par_app = {}
    with open(chemin, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            if r['secteur'].upper() != 'VITICOLE' or r['lib_etat'] != 'Publié':
                continue
            m = CODE.match(r['cvi_douane'].strip().replace(' ', ''))
            if not m:
                continue
            type_ = 'base' if r['denomination'].strip().casefold() == r['appellation'].strip().casefold() else 'denomination'
            par_app.setdefault(r['id_appellation'], {})[m[1]] = type_
    return par_app


def inventaire_siqo(chemin):
    """Appellations publiées du secteur boissons de l'INAO : libellé, signe, délégation, catégories et nombre de produits."""
    out = {}
    with open(chemin, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            if r['secteur'].upper() != 'VITICOLE' or r['lib_etat'] != 'Publié':
                continue
            a = out.setdefault(r['id_appellation'], dict(appellation=r['appellation'], signe=r['signe_fr'].strip() or r['signe_ue'].strip(),
                                                         delegation=r['delegation_territoriale_inao'], categories={}, produits=0))
            a['categories'][r['categorie']] = a['categories'].get(r['categorie'], 0) + 1
            a['produits'] += 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers-aop douanes')
    ap.add_argument('--fichier', action='append', required=True, help='CAMPAGNE=fichier (ex. 2024=douane-2024.xlsx)')
    ap.add_argument('--siqo', required=True)
    a = ap.parse_args(argv)
    produits = {}
    for item in a.fichier:
        camp, chemin = item.split('=', 1)
        for code, (s, v) in lire_feuille(chemin).items():
            produits.setdefault(code, {})[camp] = [round(s, 2), round(v, 1)]
    (DATA / 'douanes_produits.json').write_text(json.dumps(produits, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    siqo = lire_siqo(a.siqo)
    (DATA / 'siqo_codes.json').write_text(json.dumps(siqo, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (DATA / 'siqo_inventaire.json').write_text(json.dumps(inventaire_siqo(a.siqo), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(len(produits), 'codes Douanes,', len(siqo), 'appellations SIQO')


if __name__ == '__main__':
    main()
