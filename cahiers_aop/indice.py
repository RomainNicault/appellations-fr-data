"""Diversité réglementaire potentielle (DRP) v1.0 et indice de contrainte (son complément à 100).

L'indice mesure l'enveloppe de vins que le cahier permet, pas la diversité observée dans les bouteilles : 0 = enveloppe étroite,
100 = enveloppe large. Trois dimensions à poids égaux :
- D1 assemblage : nombre de cépages permis pour la couleur ;
- D2 style : nombre de types de vin permis pour la couleur, écart des teneurs maximales en sucres citées (appellation) ;
- D3 terroir : plus grande distance entre deux communes de l'aire INAO (appellation).
Chaque variable est convertie en rang centile sur la population de référence : lignes dont la couleur figure au cahier et dont le
cahier est propre à l'appellation (pas celui de la mère). Une variable au grain appellation compte une fois par appellation.
Noyau exigé : D1 et D2 connues, sinon score vide. Pas d'imputation.

Robustesse (pas de calibration par un expert) : TIRAGES scénarios tirés avec une graine fixe font varier les poids (Dirichlet),
la normalisation (rang centile ou min-max du logarithme), l'agrégation (arithmétique ou géométrique), le retrait d'une dimension
et des erreurs d'extraction (une valeur sur dix décalée). Intervalle de rang (quantiles 10 et 90 %) : tous les scénarios ;
intervalle de score : les seuls scénarios à l'échelle du score publié (rang centile, moyenne arithmétique).
"""
import bisect
import json
import math
import random

TIRAGES = 400
GRAINE = 20261201
DIMENSIONS = ('D1', 'D2', 'D3')


def _liste(texte):
    return json.loads(texte) if texte else None


def variables(ligne):
    """Variables brutes d'une ligne : (valeur ou None, grain)."""
    cep = _liste(ligne.get('cepages'))
    types = _liste(ligne.get('types'))
    regles = _liste(ligne.get('regles')) or {}
    sucres = regles.get('sucres_max_g_l')
    km = ligne.get('aire_diametre_km')
    return {
        'D1.cepages': (len(cep) if cep else None, 'couleur'),
        'D2.types': (len(types) if types else None, 'couleur'),
        'D2.ecart_sucres': ((sucres['max'] - sucres['min']) if sucres else None, 'appellation'),
        'D3.etendue_km': (float(km) if km not in (None, '') else None, 'appellation'),
    }


def _centile(tri, v):
    """Rang centile moyen de v parmi tri (ex æquo au rang moyen), 0 à 100."""
    n = len(tri)
    if n < 2:
        return 50.0
    bas, haut = bisect.bisect_left(tri, v), bisect.bisect_right(tri, v)
    egal = haut - bas
    rang = bas + (egal - 1) / 2 if egal else bas - 0.5
    return min(100.0, max(0.0, 100 * rang / (n - 1)))


def _minmax_log(tri, v):
    lo, hi = math.log1p(tri[0]), math.log1p(tri[-1])
    return 50.0 if hi == lo else min(100.0, max(0.0, 100 * (math.log1p(v) - lo) / (hi - lo)))


def _dimensions(lignes, refs, vals, normaliser):
    """Score 0-100 de chaque dimension, par ligne (None si inconnue)."""
    noms = list(lignes[0]['_vars'])
    tris = {}
    for nom in noms:
        tri = sorted(v for i, v in _ref_vals(lignes, refs, vals, nom))
        tris[nom] = tri
    out = []
    for k in range(len(lignes)):
        dims = {}
        for d in DIMENSIONS:
            notes = [normaliser(tris[nom], vals[k][nom]) for nom in noms if nom.startswith(d + '.') and vals[k][nom] is not None and tris[nom]]
            dims[d] = math.fsum(notes) / len(notes) if notes else None
        out.append(dims)
    return out


def _ref_vals(lignes, refs, vals, nom):
    vus = set()
    for i in refs:
        v = vals[i][nom]
        if v is None:
            continue
        if lignes[i]['_vars'][nom][1] == 'appellation':
            if lignes[i]['slug'] in vus:
                continue
            vus.add(lignes[i]['slug'])
        yield i, v


def _agreger(dims, poids, geometrique):
    if dims['D1'] is None or dims['D2'] is None:
        return None
    connus = [(d, dims[d]) for d in DIMENSIONS if dims[d] is not None and poids.get(d, 0) > 0]
    total = math.fsum(poids[d] for d, _ in connus)
    if not connus or total == 0:
        return None
    if geometrique:
        return math.exp(math.fsum(poids[d] * math.log1p(v) for d, v in connus) / total) - 1
    return math.fsum(poids[d] * v for d, v in connus) / total


def _quantile(tri, q):
    if not tri:
        return None
    pos = q * (len(tri) - 1)
    a = int(pos)
    b = min(a + 1, len(tri) - 1)
    return tri[a] + (tri[b] - tri[a]) * (pos - a)


def _rangs(scores, refs):
    """Rang de chaque score parmi les scores de la population de référence (1 = enveloppe la plus large)."""
    tri = sorted((s for i, s in enumerate(scores) if i in refs and s is not None), reverse=True)
    neg = [-s for s in tri]
    return [None if s is None else bisect.bisect_left(neg, -s) + 1 for s in scores]


def _perturber(tirage, lignes, vals):
    """Erreurs d'extraction simulées ; générateur propre à chaque ligne, donc indépendant de l'ordre des lignes."""
    out = []
    for ligne, v in zip(lignes, vals):
        rng = random.Random(f"{GRAINE}:{tirage}:{ligne['slug']}:{ligne['couleur']}")
        w = dict(v)
        for nom, x in sorted(v.items()):
            if x is not None and rng.random() < 0.1:
                w[nom] = max(1, x + rng.choice((-1, 1))) if nom in ('D1.cepages', 'D2.types') else x * rng.uniform(0.8, 1.2)
        out.append(w)
    return out


def ajouter(lignes):
    """Ajoute diversite_* et contrainte_* à chaque ligne ; consomme la clé temporaire _portee."""
    for ligne in lignes:
        ligne['_vars'] = variables(ligne)
    refs = {i for i, l in enumerate(lignes) if l.get('couleur_au_cahier') == 1 and l.get('_portee') == 'appellation'}
    base = [{n: v for n, (v, _) in l['_vars'].items()} for l in lignes]
    egal = {d: 1 / 3 for d in DIMENSIONS}
    dims = _dimensions(lignes, refs, base, _centile)
    central = [_agreger(d, egal, False) for d in dims]
    rng = random.Random(GRAINE)
    tirages_s, tirages_r = [[] for _ in lignes], [[] for _ in lignes]
    for tirage in range(TIRAGES):
        g = [rng.gammavariate(10, 1) for _ in DIMENSIONS]
        poids = {d: x / math.fsum(g) for d, x in zip(DIMENSIONS, g)}
        if rng.random() < 0.25:  # retrait d'une dimension
            poids[rng.choice(DIMENSIONS)] = 0.0
        normaliser = _centile if rng.random() < 0.5 else _minmax_log
        geometrique = rng.random() < 0.5
        vals = _perturber(tirage, lignes, base)
        scores = [_agreger(d, poids, geometrique) for d in _dimensions(lignes, refs, vals, normaliser)]
        meme_echelle = normaliser is _centile and not geometrique
        for k, (s, r) in enumerate(zip(scores, _rangs(scores, refs))):
            if s is not None:
                if meme_echelle:  # intervalle de score : poids, retrait et erreurs, sur l'échelle du score publié
                    tirages_s[k].append(s)
                tirages_r[k].append(r)  # intervalle de rang : tous les scénarios, méthodes comprises
    rangs_centraux = _rangs(central, refs)
    for k, ligne in enumerate(lignes):
        ligne.pop('_vars')
        portee = ligne.pop('_portee', None)
        s = central[k]
        ts, tr = sorted(tirages_s[k]), sorted(tirages_r[k])
        r1 = lambda x: None if x is None else round(x, 1)
        ligne['diversite_score'] = r1(s)
        ligne['diversite_p10'] = r1(_quantile(ts, 0.1)) if s is not None else None
        ligne['diversite_p90'] = r1(_quantile(ts, 0.9)) if s is not None else None
        ligne['diversite_rang'] = rangs_centraux[k] if k in refs else None
        ligne['diversite_rang_p10'] = round(_quantile(tr, 0.1)) if s is not None and k in refs else None
        ligne['diversite_rang_p90'] = round(_quantile(tr, 0.9)) if s is not None and k in refs else None
        ligne['diversite_confiance'] = None if s is None else ('reference' if k in refs else 'basse')
        ligne['contrainte_score'] = r1(100 - s) if s is not None else None
        ligne['contrainte_composantes'] = json.dumps({d: r1(v) for d, v in dims[k].items()}, ensure_ascii=False)
    return lignes
