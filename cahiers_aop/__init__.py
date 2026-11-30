"""Cahiers des charges AOP viticoles : récupération au BO Agri, extraction de champs, export structuré.

Racine des données : variable CAHIERS_ROOT (défaut ./donnees).
  bo/            résultats des passes, jointure SIQO, cache des PDF (cache-pdf/)
  export/        export publié : appellations/<slug>.json, index.csv, SCHEMA.md
Réseau : BO Agri, éventuellement par un proxy SOCKS (CAHIERS_SOCKS, vide = connexion directe), 3 s entre requêtes.
"""
import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('CAHIERS_ROOT', 'donnees'))
BO_DIR = ROOT / 'bo'
CACHE = BO_DIR / 'cache-pdf'
EXPORT = Path(os.environ.get('CAHIERS_EXPORT', ROOT / 'export'))
SOCKS = os.environ.get('CAHIERS_SOCKS', '')
DATA = PACKAGE / 'data'
JOINTURES = DATA / 'appellations.json'


def donnee(nom):
    """Fichier d'entrée : celui de CAHIERS_ROOT/bo s'il existe, sinon la copie embarquée dans le paquet."""
    local = BO_DIR / nom
    return local if local.exists() else DATA / nom

