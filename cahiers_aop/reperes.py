"""Repères descriptifs calculés à partir de la table, sans collecte extérieure."""
import bisect
import json
import unicodedata
import re
import math
import statistics

COULEURS = ('rouge', 'rose', 'blanc')
COLONNES = ('taille_centile', 'taille_bande', 'pyramide_niveau', 'contrainte_bande',
            'rendement_ecart_pct', 'rendement_bande', 'rendement_recolte_pct',
            'anciennete_annee', 'anciennete_bande', 'soeurs', 'patience_mois', 'patience_bande',
            'recolte_ecart_pct', 'recolte_bande')
SEUIL_DISTANCE = 0.35


def nombre(v):
    return float(v) if v not in (None, '') else None


def centile(tri, valeur):
    return 100 * bisect.bisect_left(tri, valeur) / len(tri)


def bande_taille(v):
    return ('tres_petite', 'petite', 'moyenne', 'grande', 'tres_grande')[min(int(v // 20), 4)]


def pyramide(l):
    if l.get('cahier_portee') == 'appellation_mere':
        return 'denomination'
    # Une mention « premier cru » ou « grand cru » au cahier ne fait pas de l'appellation un cru (Champagne,
    # Chablis) : seul le nom de l'appellation ou une aire de une à trois communes le fait.
    nom = unicodedata.normalize('NFKD', (l.get('nom') or '').casefold())
    n = nombre(l.get('aire_communes_inao'))
    if re.search(r'\b(?:premier|grand)\s+cru\b', nom) or (n is not None and 1 <= n <= 3):
        return 'cru'
    if n is None:
        return None
    return 'locale' if n <= 40 else 'sous_regionale' if n <= 150 else 'regionale'


def tercile(rang, total):
    return min(2, int(3 * (rang - 1) / total))


def anciennete(l, complements):
    date = l.get('date_creation')
    if not date:
        return None
    exact = l.get('date_creation_approximative') in (0, '0', False)
    c = complements.get(l.get('appellation_id'), {})
    officiel = (c.get('date') == date and c.get('source') in ('legifrance', 'inao', 'eambrosia', 'bo_agri')
                and c.get('confiance') == 'haute' and c.get('nature') != 'parent')
    return int(date[:4]) if exact or officiel else None


def patience(l):
    """Mois depuis le 1er octobre de la récolte avant la première mise en marché : date du cahier ou régime
    général (15 décembre), allongée par une durée minimale d'élevage plus longue. None sans l'une ni l'autre."""
    marche = json.loads(l.get('mise_en_marche') or 'null') or {}
    valeurs = [v for v in (marche.get('mois_apres_recolte'), nombre(l.get('elevage_min_mois'))) if v is not None]
    return int(max(valeurs)) if valeurs else None


def bande_patience(mois):
    return 'regime_general' if mois <= 2 else 'quelques_mois' if mois <= 6 else 'pres_d_un_an' if mois <= 12 else 'plus_d_un_an'


def cepages(l):
    roles = json.loads(l.get('cepages_roles') or '[]')
    principaux = {x['nom'] for x in roles if x.get('role') == 'principal'}
    return principaux or set(json.loads(l.get('cepages') or '[]'))


def distance(a, b):
    ca, cb = a['_cepages'], b['_cepages']
    if not ca or not cb:
        return None
    communs = [(x, y) for x, y in zip(a['_normalise'], b['_normalise']) if x is not None and y is not None]
    if len(communs) < 3:
        return None
    return 0.5 * (1 - len(ca & cb) / len(ca | cb)) + 0.5 * math.sqrt(sum((x-y)**2 for x, y in communs) / len(communs))


def ajouter(lignes, complements):
    for l in lignes:
        l.update({c: None for c in COLONNES})
    affichables = [l for l in lignes if l.get('cahier_statut') == 'trouve' and l.get('couleur_au_cahier') in (1, '1')]
    refs = [l for l in affichables if l.get('diversite_confiance') == 'reference' and l.get('diversite_rang') not in (None, '')]
    total = len(refs)
    for l in affichables:
        l['pyramide_niveau'] = pyramide(l)
        mois = patience(l)
        if mois is not None:
            l['patience_mois'], l['patience_bande'] = mois, bande_patience(mois)
        annee = anciennete(l, complements)
        if annee is not None:
            l['anciennete_annee'] = annee
            l['anciennete_bande'] = 'premieres_aoc' if annee < 1940 else 'avant_1970' if annee < 1970 else '1970_1995' if annee <= 1995 else 'apres_1995'
        if l in refs:
            rang, p10, p90 = (nombre(l.get(k)) for k in ('diversite_rang', 'diversite_rang_p10', 'diversite_rang_p90'))
            if p10 is not None and p90 is not None and tercile(p90, total) - tercile(p10, total) > 1:
                l['contrainte_bande'] = 'incertaine'
            else:
                l['contrainte_bande'] = ('libre', 'moyenne', 'encadree')[tercile(rang, total)]
    for couleur in COULEURS:
        groupe = [l for l in affichables if l['couleur'] == couleur]
        surfaces = sorted(nombre(l['surface_couleur_ha']) for l in groupe if nombre(l.get('surface_couleur_ha')) is not None)
        rendements = sorted(nombre(l['rendement_hl_ha']) for l in groupe if nombre(l.get('rendement_hl_ha')) is not None)
        med = statistics.median(rendements) if rendements else None
        effectifs = [nombre(l['rendement_effectif_hl_ha']) for l in groupe if nombre(l.get('rendement_effectif_hl_ha')) is not None]
        med_effectif = statistics.median(effectifs) if effectifs else None
        for l in groupe:
            surface = nombre(l.get('surface_couleur_ha'))
            if surface is not None:
                v = round(centile(surfaces, surface))
                l['taille_centile'], l['taille_bande'] = v, bande_taille(v)
            rendement, effectif = nombre(l.get('rendement_hl_ha')), nombre(l.get('rendement_effectif_hl_ha'))
            if rendement is not None and med:
                ecart = 100 * (rendement / med - 1)
                l['rendement_ecart_pct'] = round(ecart)
                l['rendement_bande'] = 'strict' if ecart <= -10 + 1e-9 else 'genereux' if ecart >= 10 - 1e-9 else 'median'
            if rendement and effectif is not None:
                l['rendement_recolte_pct'] = round(100 * effectif / rendement)
            # Intensité de production : récolte moyenne réelle (Douanes) comparée à la médiane nationale de la couleur.
            if effectif is not None and med_effectif:
                ecart = 100 * (effectif / med_effectif - 1)
                l['recolte_ecart_pct'] = round(ecart)
                l['recolte_bande'] = 'basse' if ecart <= -10 + 1e-9 else 'haute' if ecart >= 10 - 1e-9 else 'mediane'
        candidats = [l for l in refs if l['couleur'] == couleur]
        for l in candidats:
            d = json.loads(l.get('contrainte_composantes') or '{}')
            surface = nombre(l.get('surface_couleur_ha'))
            l['_brut'] = [nombre(d.get(x)) for x in ('D1', 'D2', 'D3')] + [math.log1p(surface) if surface is not None and surface >= 0 else None, nombre(l.get('rendement_hl_ha'))]
            l['_cepages'] = cepages(l)
        tris = [sorted(l['_brut'][i] for l in candidats if l['_brut'][i] is not None) for i in range(5)]
        for l in candidats:
            l['_normalise'] = [centile(tris[i], x) / 100 if x is not None else None for i, x in enumerate(l['_brut'])]
        for l in candidats:
            voisins = []
            for autre in candidats:
                if l is autre or l.get('appellation_id') == autre.get('appellation_id'):
                    continue
                if l.get('cahier_portee') == autre.get('cahier_portee') == 'appellation_mere' and l.get('cahier_mere_nom') and l['cahier_mere_nom'] == autre.get('cahier_mere_nom'):
                    continue
                dist = distance(l, autre)
                if dist is not None and dist <= SEUIL_DISTANCE:
                    voisins.append((dist, autre['slug']))
            voisins.sort()
            if voisins:
                l['soeurs'] = json.dumps([slug for _, slug in voisins[:3]], ensure_ascii=False)
        for l in candidats:
            for cle in ('_brut', '_cepages', '_normalise'):
                l.pop(cle)
    return lignes
