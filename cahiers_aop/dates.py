"""Reconnaissance AOC/AOP : date certaine et attribuable, ou aucune.

Algorithme porté de Laureati (scripts/vins/site/faits.py), sans dépendance au site.
"""
from datetime import date
import re
import unicodedata

MOIS = ('janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre').split()
DATE = (r'(\d{1,2}|1er)\s+(janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|'
        r'septembre|octobre|novembre|d[ée]cembre)\s+(\d{4})')
MOTIFS = re.compile(
    r'(?:(?:initialement\s+)?reconnues?\s+(?:initialement\s+)?par\s+(?:les?\s+)?d[ée]crets?\s+'
    r'(?:n[°o]\s*\S+\s+)?(?:(?:du|le)\s+)?|d[ée]cret\s+de\s+reconnaissance\s+du\s+)' + DATE, re.I)
FIN_PHRASE = re.compile(r'[.!?](?:\s+|$)')
ORIGINE = re.compile(r"\b(?:aoc|aop|appellations? d origine (?:controlees?|protegees?))\b")
AUTRE_STATUT = re.compile(r'\b(?:vdqs|v d q s|vins? delimites? de qualite superieure|vins? de pays|arrete)\b')
TYPE_DE_VIN = (r'(?:vins?\s+)?(?:doux\s+naturels?|de\s+liqueur|mousseux|effervescents?|p[ée]tillants?)')
LIMITE_TYPE = re.compile(r'\s*,?\s*(?:uniquement\s+|seulement\s+|exclusivement\s+)?pour\s+(?:l[ea]s?|des?|du)\s+' + TYPE_DE_VIN, re.I)
ACTE_ECARTE = re.compile(r'\bannul(?:e|ee|es|ees|ation)\b')
COULEUR_VIN = TYPE_DE_VIN
ECHEANCE = (r'(?:en|le|du|d[èe]s)\s+(?:(?:\d{1,2}|1er)\s+(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|'
            r'septembre|octobre|novembre|d[ée]cembre)\s+)?(\d{4})')
RECONNU_PAR_TYPE = (
    re.compile(r'\b' + COULEUR_VIN + r'[^.;]{0,60}?\b(?:reconnu[e]?s?|reconnaissance)\b[^.;]{0,60}?\b' + ECHEANCE, re.I),
    re.compile(r'\bpour\s+(?:les?\s+)?' + COULEUR_VIN + r'(?:\s+\w+){0,2}?\s+' + ECHEANCE, re.I),
)
RECONNU_EXCLUSIF = (
    re.compile(r'\b(?:exclusivement|uniquement|seulement)\s+(?:pour\s+)?(?:les?\s+)?' + COULEUR_VIN, re.I),
    re.compile(r'\bpour\s+(?:les?\s+)?' + COULEUR_VIN + r'(?:\s+\w+){0,2}?\s+(?:exclusivement|uniquement|seulement)\b', re.I),
)
RECONNAISSANCE = re.compile(r'\b(?:reconnu[e]?s?|reconnait|reconnaissance)\b')
RECONNAISSANCE_IMPLICITE = re.compile(
    r'\breconnaissance (?:en|de l|de) (?:aoc|aop|appellation d origine (?:controlee|protegee))(?: [a-z]+){0,2}'
    r' (?:intervient|est intervenue|intervenait|a lieu|date|remonte|est acquise|est accordee|est obtenue|est prononcee)'
    r' (?:(?:en|des|le|a la date de) )?(?:\d{1,2} \w+ )?(\d{4})\b')
ANNEE_RECONNAISSANCE = re.compile(r'\b(1[89]\d\d|20\d\d) (?:par|avec|grace a) la reconnaissance\b(?:(?! 1[89]\d\d| 20\d\d).)*$')


def _norm(texte):
    retourne = unicodedata.normalize('NFKD', texte.lower())
    return ''.join(c for c in retourne if not unicodedata.combining(c))


def _date_fr(match):
    jour, mois, annee = match.groups()
    return date(int(annee), MOIS.index(_norm(mois)) + 1, 1 if jour.lower() == '1er' else int(jour)).isoformat()


def _mots(texte):
    return re.sub(r'[^\w]+', ' ', _norm(texte)).strip()


def _decrets_reconnus(texte, nom):
    texte = re.sub(r'\bA\.\s*O\.\s*([CP])\.',
                   lambda m: f'AO{m[1]}'.ljust(len(m[0])), texte, flags=re.I)
    fin_acte = 0
    for match in MOTIFS.finditer(texte):
        avant = FIN_PHRASE.split(texte[:match.start()])[-1]
        apres = FIN_PHRASE.split(texte[match.end():], maxsplit=1)[0]
        objet = texte[max(fin_acte, match.start() - len(avant)):match.start()]
        fin_acte = match.end()
        phrase = _mots(avant + match[0] + apres)
        if not ORIGINE.search(phrase) or AUTRE_STATUT.search(phrase):
            continue
        citations = list(re.finditer(r'«([^»]+)»', objet))
        for i in range(len(citations) - 1, -1, -1):
            cite = citations[i]
            if i + 1 < len(citations) and _mots(objet[cite.end():citations[i + 1].start()]) not in (
                    '', 'et', 'ou', 'et a l appellation d origine controlee',
                    'et a l appellation d origine protegee'):
                break
            if _mots(cite[1]) == _mots(nom):
                yield match
                break


def _reconnaissance_par_type(texte, nom):
    """Dates de reconnaissance d'un type de vin ; « exclusif » quand l'AOC ne vaut que pour un type."""
    nom = _mots(nom)
    unique = len(re.findall(r'cahier des charges de l', texte, re.I)) <= 1
    for phrase in FIN_PHRASE.split(texte):
        normalise = _mots(phrase)
        citations = {_mots(c[1]) for c in re.finditer(r'«([^»]+)»', phrase)}
        if (not RECONNAISSANCE.search(normalise) or not ORIGINE.search(normalise) or AUTRE_STATUT.search(normalise)
                or re.search(r'\b(?:demande|sollicit\w*|souhait\w*)\b', normalise)
                or (citations - {nom}) or not (nom in citations or unique)):
            continue
        for motif in RECONNU_PAR_TYPE:
            for match in motif.finditer(phrase):
                yield match[1]
        if any(motif.search(phrase) for motif in RECONNU_EXCLUSIF):
            yield 'type'


def _acte_incertain(texte, nom):
    """Vrai si la date est écartée : décret annulé ou limité à un type de vin, reconnaissance par type."""
    for match in _decrets_reconnus(texte, nom):
        if LIMITE_TYPE.match(texte[match.end():]):
            return True
        avant = FIN_PHRASE.split(texte[:match.start()])[-1]
        reste = FIN_PHRASE.split(texte[match.end():], maxsplit=2)[:2]
        if ACTE_ECARTE.search(_mots(' '.join([avant, match[0], *reste]))):
            return True
    return False


def _mentions_reconnaissance(texte, nom):
    """Indices de désaccord : ils ne suffisent pas à attester une date."""
    nom = _mots(nom)
    origine = r'(?:aoc|aop|appellation d origine (?:controlee|protegee))'
    sujet = re.compile(r'\b' + origine + r' ' + re.escape(nom) + r'\b')
    reconnaissance = re.compile(r'\b(?:reconnu[e]?s?|reconnaissance)\b')
    dates = re.compile(DATE, re.I)
    unique = len(re.findall(r'cahier des charges de l', texte, re.I)) <= 1
    yield from _reconnaissance_par_type(texte, nom)
    for phrase in FIN_PHRASE.split(texte):
        citations = list(re.finditer(r'«([^»]+)»', phrase))
        for i, citation in enumerate(citations):
            if _mots(citation[1]) != nom:
                continue
            # La citation suivante peut introduire une autre appellation.
            fin = citations[i + 1].start() if i + 1 < len(citations) else len(phrase)
            avant = phrase[citations[i - 1].end() if i else 0:citation.start()]
            suite = phrase[citation.end():fin]
            if not ORIGINE.search(_mots(phrase)) or AUTRE_STATUT.search(_mots(avant + suite)):
                continue
            historique = re.match(r'\s*[,–-]?\s*(?:[^,«»]{1,30},\s*)?(?:(?:a été|est|fut|initialement)\s+)*reconnu[e]?s?\b',
                                  suite, re.I)
            if historique:
                yield from _dates_historiques(suite[historique.end():])
                if not i and (annee := re.search(r'(?:^|[,;])\s*en\s+(\d{4})\s*,\s*[^,;]+$', avant, re.I)):
                    yield annee[1]
            elif reconnaissance.search(_mots(avant)) and not dates.search(avant):
                yield from _dates_historiques(suite)
                if annee := ANNEE_RECONNAISSANCE.search(_mots(avant)):
                    yield annee[1]
        # Sujet implicite : « La reconnaissance en AOC intervient en 1976 » vise l'appellation d'un cahier unique.
        if unique and (implicite := RECONNAISSANCE_IMPLICITE.search(_mots(phrase[:citations[0].start()] if citations else phrase))):
            yield implicite[1]
        if not citations:
            normalise = _mots(phrase)
            for occurrence in sujet.finditer(normalise):
                suite = normalise[occurrence.end():]
                verbe = re.match(r'\s+(?:(?:a ete|est|fut|initialement)\s+)*reconnu[e]?s?\b', suite)
                if verbe and not AUTRE_STATUT.search(suite):
                    yield from _dates_historiques(suite[verbe.end():])


def _dates_historiques(texte):
    lien = r'\s*,?\s*(?:(?:officiellement|initialement|par\s+(?:les?\s+)?d[ée]crets?)\s*,?\s*)*'
    if match := re.match(lien + r'(?:le|du|d[èe]s|en)\s+' + DATE, texte, re.I):
        yield _date_fr(match)
    elif match := re.match(lien + r'(?:en|d[èe]s)\s+(\d{4})\b', texte, re.I):
        yield match[1]


def _preuves(texte, nom):
    for match in _decrets_reconnus(texte, nom):
        yield _date_fr(match)
        suite = FIN_PHRASE.split(texte[match.end():], maxsplit=1)[0].split('«', 1)[0]
        suite = re.split(r'\b(?:modifi[ée]e?s?|homologu[ée]e?s?|abrog[ée]e?s?|publi[ée]e?s?)\b', suite,
                         maxsplit=1, flags=re.I)[0]
        for acte in re.finditer(r'(?:(?:[,;)]\s*|\bet\s+|\bpar\s+)(?:le\s+d[ée]cret\s+)?'
                                r'|\bd[ée]cret\s+n[°o]\s*\S+\s+)du\s+' + DATE, suite, re.I):
            yield _date_fr(acte)
        for mention in re.finditer(r'\b(?:et|puis)\s+((?:en|le)\s+[^,;]+?)\s+pour\s+les\b', suite, re.I):
            yield from _dates_historiques(mention[1])


def determiner(nom, documents):
    """Documents ordonnés (source, URL, texte) ; une divergence interdit une date certaine."""
    candidats = []
    indices = set()
    for source, url, contenu in documents:
        if _acte_incertain(contenu, nom):
            return {}
        candidats.extend((iso, source, url) for iso in _preuves(contenu, nom))
        indices.update(_mentions_reconnaissance(contenu, nom))
    if len({iso for iso, _, _ in candidats}) != 1:
        return {}
    decret, source, url = candidats[0]
    if any(indice not in (decret, decret[:4]) for indice in indices):
        return {}
    return {'date_decret': decret, 'source_date': source, 'url_date': url}
