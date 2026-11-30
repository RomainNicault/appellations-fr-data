"""Étendue géographique des aires d'appellation : communes INAO (data.gouv.fr) et centres de communes (geo.api.gouv.fr).

Sources ouvertes (Licence Ouverte 2.0) :
  Aires géographiques des AOC/AOP (INAO) : https://www.data.gouv.fr/datasets/aires-geographiques-des-aoc-aop/
  Communes, centres : https://geo.api.gouv.fr/communes?fields=code,nom,centre,codeDepartement
Sortie : cahiers_aop/data/aires_etendue.json, par nom d'aire normalisé (minuscules, sans accents, Saint développé).
Usage : cahiers-aop aires --aires FICHIER.csv --communes FICHIER.json
"""
import argparse
import csv
import json
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from cahiers_aop import DATA

RAYON_TERRE_KM = 6371.0088


def distance_km(a, b):
    """Distance orthodromique entre deux points (lon, lat) en degrés."""
    (lo1, la1), (lo2, la2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(h))


def enveloppe(points):
    """Enveloppe convexe (Andrew), points en (lon, lat) ; suffisante pour le diamètre."""
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def croix(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    bas, haut = [], []
    for p in pts:
        while len(bas) >= 2 and croix(bas[-2], bas[-1], p) <= 0:
            bas.pop()
        bas.append(p)
    for p in reversed(pts):
        while len(haut) >= 2 and croix(haut[-2], haut[-1], p) <= 0:
            haut.pop()
        haut.append(p)
    return bas[:-1] + haut[:-1]


def diametre_km(points):
    hull = enveloppe(points)
    return max((distance_km(a, b) for i, a in enumerate(hull) for b in hull[i + 1:]), default=0.0)


def norm(texte):
    t = unicodedata.normalize('NFKD', texte.casefold().replace('œ', 'oe'))
    t = ' '.join(re.findall('[a-z0-9]+', ''.join(c for c in t if not unicodedata.combining(c))))
    return re.sub(r'\bste\b', 'sainte', re.sub(r'\bst\b', 'saint', t))


def construire(aires_csv, communes_json):
    centres = {c['code']: tuple(c['centre']['coordinates']) for c in json.loads(Path(communes_json).read_text(encoding='utf-8'))
               if c.get('centre')}
    par_nom, noms = defaultdict(set), {}
    with open(aires_csv, encoding='cp1252', newline='') as f:
        for r in csv.DictReader(f, delimiter=';'):
            cle = norm(r['Aire géographique'])
            par_nom[cle].add(r['CI'])
            noms[cle] = r['Aire géographique']
    sortie = {}
    for cle, codes in sorted(par_nom.items()):
        pts = [centres[c] for c in codes if c in centres]
        sortie[cle] = dict(libelle=noms[cle], communes=len(codes), communes_localisees=len(pts), departements=len({c[:2] for c in codes}),
                           diametre_km=round(diametre_km(pts), 1) if len(pts) > 1 else 0.0)
    return sortie


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers-aop aires')
    ap.add_argument('--aires', required=True)
    ap.add_argument('--communes', required=True)
    a = ap.parse_args(argv)
    sortie = construire(a.aires, a.communes)
    (DATA / 'aires_etendue.json').write_text(json.dumps(sortie, ensure_ascii=False, indent=0, separators=(',', ':')), encoding='utf-8')
    print(len(sortie), 'appellations ->', DATA / 'aires_etendue.json')


if __name__ == '__main__':
    main()
