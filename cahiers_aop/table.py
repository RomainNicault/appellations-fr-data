"""Table appellation × couleur : compile export des cahiers, SIQO, dates, Douanes et régions ; indice de contrainte.

Entrées : export/appellations/*.json (cahiers) et cahiers_aop/data/ (faits Douanes, dates, exclusions, SIQO, régions).
Sortie : export/appellation_couleur.csv, une ligne par appellation × couleur ; champs JSON sérialisés en texte.
Usage : cahiers-aop table [--export DIR]
"""
import argparse
import csv
import json
import math
import re
import unicodedata
from pathlib import Path

from cahiers_aop import DATA, EXPORT
from cahiers_aop.aires import norm as norm_aire
from cahiers_aop import reperes

COULEURS = ('rouge', 'rose', 'blanc', 'gris', 'effervescent')
INCONNUE = 'non_renseignee'
def norm(texte):
    texte = unicodedata.normalize('NFKD', texte.casefold())
    return ''.join(c for c in texte if not unicodedata.combining(c))


def couleur_de(mot):
    mot = norm(mot)
    for c in COULEURS:
        if c in mot:
            return c
    return None


def lire_json(nom):
    return json.loads((DATA / nom).read_text(encoding='utf-8'))


def lire_faits():
    """Mesures Douanes et date du décret par appellation, depuis faits_appellations.csv."""
    with (DATA / 'faits_appellations.csv').open(encoding='utf-8', newline='') as f:
        return {r['appellation_id']: r for r in csv.DictReader(f)}


def nombre(texte):
    return float(texte) if texte not in (None, '') else None


def couleurs_libelle(libelle):
    """Couleurs nommées par un libellé de rendement, hors noms cités entre guillemets (« Rosé de Loire ») :
    « Vins rouges et rosés » vaut pour le rouge et le rosé, « Vins blancs, rouges et rosés » pour les trois."""
    hors_noms = re.sub(r'[«“"][^»”"]*[»”"]', ' ', norm(libelle))
    return {c for c, p in (('rouge', r'\brouges?\b'), ('rose', r'\broses?\b'), ('blanc', r'\bblancs?\b'), ('gris', r'\bgris\b'))
            if re.search(p, hors_noms)}


def rendements_couleur(champs, couleur, une_couleur=False, nom=None, appellations=frozenset()):
    rd = ((champs or {}).get('rendements') or {}).get('valeurs') or {}
    out = {}
    from cahiers_aop.champs import n as forme
    for cle in ('rendement', 'rendement_butoir'):
        vals = rd.get(cle) or []
        # Ligne unique : vaut pour toutes les couleurs d'une appellation propre. Lignes propres à une dénomination
        # (`lignes_propres`, posé par l'exporteur) : les couleurs du tableau sont celles de la mère (Chignin-Bergeron
        # n'est que blanc) ; seule une ligne qui nomme la couleur vaut, sinon la valeur reste au détail `rendements` ;
        # une ligne propre sans couleur vaut toutefois pour une dénomination d'une seule couleur (Coteaux du Layon Chaume).
        propres = ((champs or {}).get('rendements') or {}).get('lignes_propres')
        ecartees = False
        if not propres and nom:
            # Cahier commun (Anjou, Cabernet d'Anjou, Rosé d'Anjou) : les lignes qui citent une autre appellation du dépôt
            # (et pas celle-ci) sont écartées ; « premier cru » ou « gamay » ne sont pas des appellations.
            cites = lambda v: {forme(q) for q in re.findall(r'[«“]\s*([^»”]+?)\s*[»”]', v['libelle'])}
            autres = set(appellations) - {forme(nom)}
            gardees = [v for v in vals if forme(nom) in cites(v) or not (cites(v) & autres)]
            ecartees, vals = len(vals) > len(gardees), gardees
        if couleur != 'effervescent':
            # Lignes de vins mousseux ou pétillants : pas le rendement d'une couleur de vin tranquille.
            # Appellation seulement mousseuse (Bugey Cerdon) : ses lignes restent.
            vals = [v for v in vals if not re.search(r'\b(?:mousseux|petillants?)\b', norm(v['libelle'].split(' / ')[-1]))] or vals
        # Lignes de jeunes vignes (« Vignes en 3ème feuille ») : conditions particulières, écartées s'il reste d'autres lignes.
        vals = [v for v in vals if not re.search(r'\bfeuilles?\b', norm(v['libelle']))] or vals
        if not propres and any(v['libelle'] == 'général (énoncé en texte)' for v in vals):
            # Rendement général énoncé en texte (Côtes de Provence 55) : les lignes propres aux dénominations ne valent pas
            # pour l'appellation elle-même.
            vals = [v for v in vals if not re.search(r'\bdenominations?\b', norm(v['libelle']))]
        # Repli par unicité interdit si la ligne restante nomme d'autres couleurs, ou si des lignes d'autres appellations
        # viennent d'être écartées (Côtes de Bordeaux : la ligne AOC sans couleur vaut pour les rouges, les blancs relèvent
        # de « Blaye » et des autres dénominations).
        seule = not ecartees and len(vals) == 1 and not (couleurs_libelle(vals[0]['libelle']) - {couleur})
        unique = seule and (not propres or (une_couleur and not couleurs_libelle(vals[0]['libelle'])))
        choix = [v for v in vals if couleur in couleurs_libelle(v['libelle'])] or (vals if unique else [])
        if len(choix) > 1 and (champs or {}).get('portee') == 'appellation':
            valeurs = {v['hl_ha'] for v in choix}
            if len(valeurs) > 1:
                base = [v for v in choix if not re.search(
                    r'\b(?:mention|premiers? crus?|grands? crus?|vendanges? tardives?|selection de grains nobles|denominations? geographiques? complementaires?|villages|nom de (?:la )?commune)\b',
                    norm(v['libelle']))]
                choix = base or choix
            valeurs = {v['hl_ha'] for v in choix}
            out[cle] = next(iter(valeurs)) if len(valeurs) == 1 else None
        else:
            out[cle] = choix[0]['hl_ha'] if len(choix) == 1 else None
    return out, rd


BAIES = {'rouge': {'N', 'Rg'}, 'rose': {'N', 'Rg', 'G', 'Rs'}, 'blanc': {'B', 'G', 'Rs'}}


ROLES = (('principaux', 'principal'), ('complementaires', 'complementaire'), ('accessoires', 'accessoire'), ('cepages', None),
         ('sous_convention', 'sous_convention'))


def cepages_roles_couleur(champs, couleur, au_cahier=True):
    """Cépages de la couleur avec leur rôle : blocs qui la citent ; sinon blocs sans couleur.

    Un bloc sans couleur vaut pour toutes les couleurs (« Les vins sont issus des cépages suivants »), cépages d'appoint
    d'une autre teinte compris ; un bloc aux couleurs mêlées (tableau non lu, plusieurs listes de cépages principaux) ou une
    couleur absente du cahier filtre tous les blocs sans couleur par la couleur de la baie.
    Un cépage (nom et couleur de baie) cité sous plusieurs rôles garde le premier dans l'ordre de ROLES ; un cépage seul
    d'une liste sans rôle, lue sans filtre, est `unique` (« issus exclusivement du cépage chenin B ») ; un bloc filtré
    par la baie ne publie aucun rôle ordinaire (appartenance déduite, rôle non attribué par le cahier).
    """
    # Lignes propres à une dénomination (tableau de Côtes de Provence) : hors de l'appellation.
    blocs = [b for b in graphies_unifiees(((champs or {}).get('encepagement') or {}).get('valeurs') or []) if not b.get('denomination')]
    explicites = [b for b in blocs if any(couleur_de(c) == couleur for c in b['couleurs'])]
    retenus = explicites or [b for b in blocs if not b['couleurs']]
    melees = not explicites and (not au_cahier or any(b.get('couleurs_melees') for b in retenus))
    filtre = BAIES.get(couleur) if melees else None
    out = {}
    for cle, role in ROLES:
        for b in retenus:
            for c in b.get(cle, []):
                if (filtre is None or c.get('couleur_baie') in filtre) and (c['nom'], c.get('couleur_baie')) not in out:
                    # Bloc mêlé : appartenance à la couleur déduite de la baie, rôle non attribué par le cahier.
                    r = role if role == 'sous_convention' or not melees else None
                    out[(c['nom'], c.get('couleur_baie'))] = dict(nom=c['nom'], role=r, couleur_baie=c.get('couleur_baie'),
                                                                  **({'condition': c['condition']} if c.get('condition') else {}))
    ordinaires = [c for c in out.values() if c['role'] != 'sous_convention']
    if not melees and not any(b.get('sans_role_explicite') for b in retenus) and len(ordinaires) == 1 and ordinaires[0]['role'] is None:
        ordinaires[0]['role'] = 'unique'
    return sorted(out.values(), key=lambda c: (c['nom'], c['couleur_baie'] or ''))


def cepages_couleur(champs, couleur, au_cahier=True):
    """Noms des cépages de la couleur, hors variétés admises sous convention."""
    return sorted({c['nom'] for c in cepages_roles_couleur(champs, couleur, au_cahier) if c['role'] != 'sous_convention'})


def graphies_unifiees(blocs):
    """Une seule graphie par cépage dans les blocs d'une appellation : « sémillon » et « semillon »,
    « cabernet-sauvignon » et « cabernet sauvignon » deviennent la graphie qui garde accents et tirets."""
    cle = lambda nom: ' '.join(re.findall('[a-z0-9]+', norm(nom)))
    formes = {}
    for b in blocs:
        for v in b.values():
            if isinstance(v, list):
                for c in v:
                    if isinstance(c, dict) and 'nom' in c:
                        formes.setdefault(cle(c['nom']), set()).add(c['nom'])
    choix = {k: max(sorted(v), key=lambda x: sum(not ch.isascii() or ch == '-' for ch in x)) for k, v in formes.items()}
    return [{k: ([dict(c, nom=choix[cle(c['nom'])]) if isinstance(c, dict) and 'nom' in c else c for c in v] if isinstance(v, list) else v)
             for k, v in b.items()} for b in blocs]


COLONNES_DOUANES = ('surface_couleur_ha', 'volume_couleur_hl', 'rendement_effectif_hl_ha', 'douanes_campagnes', 'douanes_perimetre')
COLONNES_AIRE = ('aire_diametre_km', 'aire_departements', 'aire_communes_inao', 'aire_source')
COLONNES = ('appellation_id', 'couleur', 'slug', 'nom', 'regions', 'signe', 'delegation_inao', 'produits_siqo', 'cahier_statut',
            'cahier_date_acte', 'cahier_pdf_url', 'couleur_au_cahier', 'cahier_portee', 'cahier_mere_nom', 'cepages', 'cepages_roles', 'rendement_hl_ha', 'rendement_butoir_hl_ha',
            'rendements', 'n_communes', 'densite_min_pieds_ha', 'degre_naturel_min_pct', 'degre_naturel_max_pct', 'vendange_manuelle',
            'irrigation', 'enrichissement', 'elevage_min_mois', 'mise_en_marche', 'regles', 'mentions', 'types', 'date_creation', 'date_creation_approximative',
            'date_creation_source', 'surface_moy_ha', 'volume_moy_hl', 'campagnes', 'qualite', *COLONNES_AIRE, *COLONNES_DOUANES, 'contrainte_score', 'contrainte_composantes',
            'diversite_score', 'diversite_p10', 'diversite_p90', 'diversite_rang', 'diversite_rang_p10', 'diversite_rang_p90', 'diversite_confiance', *reperes.COLONNES)


def dates_creation(faits):
    """Date de création par appellation : décret de la référence, sinon dates complémentaires (approximatives signalées)."""
    out = {i: {'date': r['date_decret'], 'approximative': False, 'source': r['source_date']} for i, r in faits.items() if r['date_decret']}
    for ligne in lire_json('faits_dates_complement.json'):
        out.setdefault(ligne['appellation_id'], {'date': ligne['date'], 'approximative': bool(ligne['approximative']) or len(ligne['date']) == 4,
                                                 'source': ligne['source']})
    return out


LETTRE_COULEUR = {'blanc': 'B', 'rouge': 'R', 'rose': 'S'}


def mesures_douanes(id_siqo, couleur, siqo_codes, produits):
    """Surface et volume moyens par couleur : somme des produits de l'appellation et de ses dénominations, moyenne des campagnes publiées."""
    lettre = LETTRE_COULEUR.get(couleur)
    codes = [c for c in siqo_codes.get(id_siqo, {}) if lettre and c[1] == lettre]
    # math.fsum : somme exacte, identique quelle que soit la version de Python (sum() compense depuis 3.12).
    par_campagne = {}
    for c in codes:
        for camp, (surface, volume) in (produits.get(c) or {}).items():
            tot = par_campagne.setdefault(camp, ([], []))
            tot[0].append(surface)
            tot[1].append(volume)
    if not par_campagne:
        return None
    n = len(par_campagne)
    surface = math.fsum(math.fsum(t[0]) for t in par_campagne.values()) / n
    volume = math.fsum(math.fsum(t[1]) for t in par_campagne.values()) / n
    return dict(surface=round(surface, 1), volume=round(volume), campagnes='|'.join(sorted(par_campagne)),
                rendement=round(volume / surface, 1) if surface > 0 else None)


def aire_de(nom, mere, aires):
    """Étendue INAO de l'aire : par nom de l'appellation, sinon de l'appellation mère."""
    for cle, source in ((norm_aire(nom), 'nom'), (norm_aire(mere or ''), 'mere')):
        if cle in aires:
            return aires[cle], source
    return None, None


def aire_propre(aire, source, n_communes):
    """Aire de l'appellation mère gardée seulement si le cahier ne donne pas d'autre aire : quand il liste ses communes
    et que leur nombre diffère de celui de l'aire mère (Montpeyroux : 4 communes, aire du Languedoc 530), l'étendue
    de la mère (diamètre, départements) serait fausse ; aucune aire n'est alors rattachée."""
    if source == 'mere' and aire and n_communes and abs(aire['communes'] - n_communes) > max(2, 0.02 * n_communes):
        return None, None
    return aire, source


def lectures_modele():
    """Valeurs lues par le second lecteur (citation vérifiée mot pour mot), par appellation ; absentes si le fichier n'existe pas."""
    f = DATA / 'lectures.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}


def types_couleur(champs, couleur):
    """Types admis pour une couleur de la table ; la ligne effervescent reçoit les types mousseux et pétillant de toutes les couleurs."""
    par = (champs.get('couleurs_types') or {}).get('valeurs', {}).get('types_par_couleur') or {}
    if couleur == 'effervescent':
        return sorted({t for ts in par.values() for t in ts if t in ('mousseux', 'petillant')})
    return par.get(couleur, [])


def valeurs_lues(lecture, cahier):
    """Valeurs du second lecteur, seulement si elles ont été lues sur la version exportée du PDF (même sha256)."""
    sha = (cahier.get('pdf') or {}).get('sha256')
    if not lecture or not sha or lecture.get('sha256') != sha:
        return {}
    valeurs = dict(lecture.get('valeurs') or {})
    if valeurs.get('elevage_min_mois'):
        # Comme la règle (champs.regles) : ni échéance datée, ni sous-durée « dont N mois », ni durée de conservation en bouteilles
        # ou sur lies, qui ne sont pas des durées d'élevage des vins.
        valeurs['elevage_min_mois'] = [v for v in valeurs['elevage_min_mois']
                                       if not re.search(r"jusqu.au\s+\d|\bdont\s+\d|sur\s+lies|conservation\s+en\s+bouteilles", v.get('citation') or '', re.I)]
    return valeurs


def complete(valeur, lu, cle, mini=True):
    """Valeur par règle si elle existe, sinon plus petite valeur lue par le modèle (ou la plus grande si mini est faux)."""
    if valeur is not None:
        return valeur, 'regle'
    vals = [v['valeur'] for v in lu.get(cle, [])]
    if not vals:
        return None, None
    return (min(vals) if mini else max(vals)), 'modele'


CORRECTIONS = Path(__file__).resolve().parent.parent / 'corrections' / 'corrections.csv'


def lire_corrections(chemin=CORRECTIONS):
    """Corrections contribuées : preuve obligatoire, champ existant du contrat."""
    if not Path(chemin).exists():
        return []
    contrat = lire_json('contrat.json')['colonnes']
    with Path(chemin).open(encoding='utf-8', newline='') as f:
        lignes = list(csv.DictReader(f))
    for i, c in enumerate(lignes, 2):
        if not c['preuve_url'].startswith('https://') or not c['preuve_extrait'].strip() or c['champ'] not in contrat:
            raise ValueError(f'{chemin}:{i}: correction sans preuve officielle ou champ inconnu')
        if c['champ'] in ('appellation_id', 'couleur'):
            raise ValueError(f'{chemin}:{i}: clé non corrigeable')
    return lignes


def appliquer_corrections(lignes, corrections):
    """Remplace les valeurs corrigées ; retourne les lignes et la liste des corrections inutiles (valeur déjà identique)."""
    inutiles = []
    for c in corrections:
        trouve = False
        for ligne in lignes:
            if ligne['slug'] == c['slug'] and (not c['couleur'] or ligne['couleur'] == c['couleur']):
                trouve = True
                if str(ligne.get(c['champ'])) in (c['valeur'], str(int(float(c['valeur']))) if c['valeur'].replace('.', '', 1).isdigit() else c['valeur']):
                    inutiles.append((c['slug'], c['champ']))
                type_ = lire_json('contrat.json')['colonnes'][c['champ']]
                ligne[c['champ']] = int(float(c['valeur'])) if type_ == 'entier' else float(c['valeur']) if type_ == 'reel' else c['valeur']
                q = json.loads(ligne['qualite'])
                q.setdefault('origine_correction', [])
                q['origine_correction'] = sorted(set(q['origine_correction']) | {c['champ']})
                if c['champ'] == 'rendement_hl_ha':
                    q['rendement'] = 'correction'
                ligne['qualite'] = json.dumps(q, ensure_ascii=False)
        if not trouve:
            raise ValueError(f"correction sans ligne cible : {c['slug']} {c['couleur']}")
    return lignes, inutiles


# Champs que l'extraction lit dans le cahier de l'appellation mère entier : faux pour une dénomination complémentaire (relecture du 01/12/2026 :
# degrés 18 faux sur 29, communes 26 sur 29, élevage 12 sur 15, cépages et types 9 faux). Non publiés tant qu'aucune lecture propre à la dénomination n'existe.
CHAMPS_MERE_OMIS = ('cepages', 'cepages_roles', 'types', 'n_communes', 'densite_min_pieds_ha', 'degre_naturel_min_pct', 'degre_naturel_max_pct',
                    'vendange_manuelle', 'enrichissement', 'elevage_min_mois', 'regles')


def nom_propre(nom, mere):
    from cahiers_aop.champs import n
    propre = n(nom)
    for alias in re.split(r'\s+ou\s+', mere or ''):
        if alias and propre.startswith(n(alias) + ' '):
            propre = propre[len(n(alias)) + 1:]
    return propre


def blocs_de_la_denomination(champs, nom, mere):
    """Lignes du tableau d'encépagement propres à la dénomination (`denomination`, posé par la lecture en colonnes) :
    « Côtes de Provence Ste-Victoire » ↔ « Cru Sainte-Victoire ». [] si aucune ligne ne la nomme."""
    from cahiers_aop.champs import n
    propre = nom_propre(nom, mere)
    blocs = graphies_unifiees(((champs or {}).get('encepagement') or {}).get('valeurs') or [])
    return [b for b in blocs if b.get('denomination') and (n(b['denomination']) == propre or n(b['denomination']).endswith(' ' + propre))]


def omettre_portee_mere(ligne):
    """Vide les champs mère-seulement d'une dénomination (portée appellation_mere) et le note dans `qualite`."""
    propres = ligne.pop('_cepages_propres', False)
    if ligne.get('_portee') != 'appellation_mere':
        return ligne
    gardes = ('cepages', 'cepages_roles') if propres else ()
    omis = [c for c in CHAMPS_MERE_OMIS if ligne.get(c) is not None and c not in gardes]
    for c in omis:
        ligne[c] = None
    q = json.loads(ligne['qualite'])
    q['omis_portee_mere'] = omis
    ligne['qualite'] = json.dumps(q, ensure_ascii=False)
    return ligne


def titulaires_siqo(fiches):
    """Appellations porteuses des mesures Douanes de leur identifiant SIQO.

    Plusieurs appellations peuvent partager un identifiant SIQO (dénominations de Côtes de Provence, de Bourgogne...) :
    seule celle dont le nom est celui du SIQO ou l'un de ses alias (« Vin de Savoie ou Savoie ») garde les mesures, qui
    couvrent l'appellation et toutes ses dénominations ; un groupe sans titulaire unique fait échouer l'export.
    Identifiant non partagé : l'appellation reste titulaire.
    """
    from collections import defaultdict
    from cahiers_aop.champs import n
    groupes = defaultdict(list)
    for slug, fiche in fiches.items():
        s = fiche.get('siqo') or {}
        if s.get('id_appellation'):
            groupes[s['id_appellation']].append((slug, n(fiche.get('nom') or ''), n(s.get('appellation') or '')))
    titulaires = set()
    for membres in groupes.values():
        if len(membres) == 1:
            titulaires.add(membres[0][0])
            continue
        nom_siqo = membres[0][2]
        alias = set(nom_siqo.split(' ou ')) | {nom_siqo}
        retenus = {slug for slug, nom, siqo in membres if nom in alias}
        if len(retenus) != 1:
            raise ValueError(f"identifiant SIQO partagé sans titulaire unique : {sorted(s for s, _, _ in membres)} -> {sorted(retenus)}")
        titulaires |= retenus
    return titulaires


def construire_lignes(export=EXPORT):
    identite = lire_json('appellations.json')
    faits, dates, regions, siqo = lire_faits(), None, lire_json('regions.json'), lire_json('siqo_viticole.json')
    dates = dates_creation(faits)
    exclues = lire_json('faits_mesures_exclues.json')
    aires = lire_json('aires_etendue.json')
    jointure = lire_json('jointure.json')
    siqo_codes, produits = lire_json('siqo_codes.json'), lire_json('douanes_produits.json')
    lectures = lectures_modele()
    lignes = []
    fiches = {}
    for appellation in identite:
        f = Path(export) / 'appellations' / f"{appellation['slug']}.json"
        fiches[appellation['slug']] = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    titulaires = titulaires_siqo(fiches)
    from cahiers_aop.champs import n as forme
    noms_appellations = frozenset(forme(a['nom']) for a in identite)
    for appellation in sorted(identite, key=lambda j: j['slug']):
        ident, slug = appellation['appellation_id'], appellation['slug']
        fiche = fiches[slug]
        champs, cahier = fiche.get('champs'), fiche.get('cahier') or {}
        app_siqo = siqo.get((fiche.get('siqo') or {}).get('id_appellation'), {})
        rf = faits.get(ident) if slug not in exclues['toute_mesure'] else None
        parts = slug not in exclues['repartition']
        volumes = {c: (nombre(rf.get(f'{c}_hl')) if rf and (parts or c == 'effervescent') else None) for c in COULEURS if c != 'gris'}
        couleurs_cahier = {couleur_de(c) for c in ((champs or {}).get('couleurs_types') or {}).get('valeurs', {}).get('couleurs', [])} - {None}
        couleurs = couleurs_cahier | set(app_siqo.get('couleurs', {})) | {c for c, v in volumes.items() if v}
        propres = blocs_de_la_denomination(champs, appellation['nom'], cahier.get('recherche')) if (champs or {}).get('portee') == 'appellation_mere' else []
        if propres:
            # Dénomination au tableau d'encépagement de la mère (Côtes de Provence Fréjus) : ses couleurs et ses cépages,
            # pas ceux de la mère ni de l'identifiant SIQO partagé.
            couleurs = couleurs_cahier = {c for b in propres for c in b['couleurs']}
            champs = dict(champs, encepagement=dict(champs['encepagement'], valeurs=[dict(b, denomination=None) for b in propres]))
        d = dates.get(ident)
        apps = jointure.get(slug, {}).get('apps', [])
        id_siqo = (fiche.get('siqo') or {}).get('id_appellation')
        aire, aire_source = aire_de(appellation['nom'], apps[0][1] if len(apps) == 1 else None, aires)
        rg = dict(((champs or {}).get('regles') or {}).get('valeurs') or {})
        lu = valeurs_lues(lectures.get(slug), cahier)
        origine = {}
        for cle, source_cle, mini in (('elevage_min_mois', 'elevage_min_mois', True),):
            valeur, o = complete(rg.get(cle), lu, source_cle, mini)
            if o == 'modele':
                rg[cle] = int(valeur)
                origine[cle] = 'modele'
        for cle in ('degre_naturel_min_pct', 'degre_acquis_min_pct', 'sucres_max_g_l'):
            if cle not in rg and lu.get(cle):
                vals = [v['valeur'] for v in lu[cle]]
                rg[cle] = dict(min=min(vals), max=max(vals))
                origine[cle] = 'modele'
        n_com = (((champs or {}).get('aire_geographique') or {}).get('valeurs') or {}).get('n_communes')
        if (champs or {}).get('portee') == 'appellation':  # n_communes d'une dénomination : celui de la mère
            aire, aire_source = aire_propre(aire, aire_source, n_com)
        for c in (sorted(couleurs & set(COULEURS), key=COULEURS.index) or [INCONNUE]):
            rend, rd = rendements_couleur(champs, c, len(couleurs & set(COULEURS)) == 1, fiche.get('nom') or appellation['nom'], noms_appellations)
            qualite = {'origine_modele': sorted(origine), 'grain_appellation': ['regions', 'signe', 'delegation_inao', 'date_creation', 'surface_moy_ha', 'n_communes'],
                       'volume': 'couleur' if volumes.get(c) else 'absent',
                       'couleur_source': [s for s, ok in (('cahier', c in couleurs_cahier), ('siqo', c in app_siqo.get('couleurs', {})),
                                                          ('douanes', bool(volumes.get(c)))) if ok],
                       'rendement': 'couleur' if rend['rendement'] is not None else 'absent_ou_ambigu'}
            marche = None
            section = (champs or {}).get('mise_en_marche')
            if section and c in couleurs_cahier and fiche.get('statut') == 'trouve':
                from cahiers_aop.champs import regle_marche
                denomination = None
                if champs.get('portee') == 'appellation_mere':
                    denomination = nom_propre(appellation['nom'], cahier.get('recherche'))
                marche, citation = regle_marche(section['brut'], c, denomination, section.get('primeur'))
                if marche:
                    qualite['mise_en_marche'] = dict(methode='regle', citation=citation)
            dm = mesures_douanes(id_siqo, c, siqo_codes, produits) if slug in titulaires else None
            camp = (rf or {}).get(f'campagnes_{c}') or (rf or {}).get('campagnes') or ''
            lignes.append({
                'appellation_id': ident, 'couleur': c, 'slug': slug, 'nom': fiche.get('nom') or appellation['nom'],
                'regions': json.dumps(regions.get(ident, []), ensure_ascii=False), 'signe': app_siqo.get('signe'),
                'delegation_inao': app_siqo.get('delegation'), 'produits_siqo': app_siqo.get('couleurs', {}).get(c, 0),
                'cahier_statut': fiche.get('statut'), 'cahier_date_acte': (cahier.get('acte') or {}).get('date') or cahier.get('date_bo'),
                'cahier_pdf_url': cahier.get('pdf_url'), 'couleur_au_cahier': int(c in couleurs_cahier),
                'cahier_portee': (champs or {}).get('portee'),
                'cahier_mere_nom': cahier.get('recherche') if (champs or {}).get('portee') == 'appellation_mere' else None,
                'cepages': json.dumps(cepages_couleur(champs, c, c in couleurs_cahier or not couleurs_cahier), ensure_ascii=False) if champs else None,
                'cepages_roles': json.dumps(cepages_roles_couleur(champs, c, c in couleurs_cahier or not couleurs_cahier), ensure_ascii=False) if champs else None,
                'rendement_hl_ha': rend['rendement'], 'rendement_butoir_hl_ha': rend['rendement_butoir'],
                'rendements': json.dumps(rd, ensure_ascii=False) if rd else None, 'n_communes': n_com,
                'densite_min_pieds_ha': rg.get('densite_min_pieds_ha'),
                'degre_naturel_min_pct': (rg.get('degre_naturel_min_pct') or {}).get('min'),
                'degre_naturel_max_pct': (rg.get('degre_naturel_min_pct') or {}).get('max'),
                'vendange_manuelle': int(rg['vendange_manuelle']) if 'vendange_manuelle' in rg else None,
                'irrigation': rg.get('irrigation'), 'enrichissement': rg.get('enrichissement'), 'elevage_min_mois': rg.get('elevage_min_mois'),
                'mise_en_marche': json.dumps(marche, ensure_ascii=False) if marche else None,
                'regles': json.dumps(rg, ensure_ascii=False) if rg else None,
                'types': json.dumps(types_couleur(champs, c), ensure_ascii=False) if champs and champs.get('couleurs_types') else None,
                'mentions': json.dumps(((champs or {}).get('mentions') or {}).get('valeurs') or [], ensure_ascii=False) if champs else None,
                'date_creation': d and d['date'], 'date_creation_approximative': int(d['approximative']) if d else None,
                'date_creation_source': d and d['source'], 'surface_moy_ha': nombre(rf.get('surface_moy_ha')) if rf else None,
                'volume_moy_hl': volumes.get(c) or None, 'campagnes': camp or None,
                'qualite': json.dumps(qualite, ensure_ascii=False),
                'aire_diametre_km': aire and aire['diametre_km'], 'aire_departements': aire and aire['departements'],
                'aire_communes_inao': aire and aire['communes'], 'aire_source': aire_source,
                'surface_couleur_ha': dm and dm['surface'], 'volume_couleur_hl': dm and dm['volume'],
                'rendement_effectif_hl_ha': dm and dm['rendement'], 'douanes_campagnes': dm and dm['campagnes'],
                'douanes_perimetre': 'appellation_et_denominations' if dm else None,
                '_portee': (champs or {}).get('portee'), '_cepages_propres': bool(propres)})
    lignes = [omettre_portee_mere(l) for l in lignes]
    lignes, inutiles = appliquer_corrections(lignes, lire_corrections())
    for slug, champ in inutiles:
        print('correction inutile (valeur déjà identique) :', slug, champ)
    from cahiers_aop import indice
    indice.ajouter(lignes)
    complements = {c['appellation_id']: c for c in lire_json('faits_dates_complement.json')}
    return reperes.ajouter(lignes, complements)


def ecrire(lignes, export=EXPORT):
    chemin = Path(export) / 'appellation_couleur.csv'
    part = chemin.with_name(chemin.name + '.part')
    with part.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, extrasaction='raise', lineterminator='\n')
        w.writeheader()
        w.writerows(lignes)
    part.replace(chemin)
    return chemin


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cahiers-aop table')
    ap.add_argument('--export', default=str(EXPORT))
    a = ap.parse_args(argv)
    lignes = construire_lignes(a.export)
    chemin = ecrire(lignes, a.export)
    from cahiers_aop import faits
    with chemin.open(encoding='utf-8', newline='') as f:
        n_faits = faits.ecrire(list(csv.DictReader(f)), a.export)
    from cahiers_aop import inventaire
    print(inventaire.ecrire(a.export), 'appellations INAO ->', Path(a.export) / 'inventaire.csv')
    print(n_faits, 'faits ->', Path(a.export) / 'faits.csv')
    print(len(lignes), 'lignes,', len({r['appellation_id'] for r in lignes}), 'appellations ->', chemin)
    from cahiers_aop import eambrosia
    if (eambrosia.CACHE / 'lien.json').exists():
        controle, lignes_controle = eambrosia.ecrire(a.export)
        print(sum(1 for x in lignes_controle if not x['accord']), 'écarts eAmbrosia ->', controle)


if __name__ == '__main__':
    main()
