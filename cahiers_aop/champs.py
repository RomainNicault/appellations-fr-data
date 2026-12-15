"""X2 : champs structurés d'un cahier des charges AOP, depuis le texte `pdftotext -layout`.

Chaque champ garde le texte brut de sa section (`brut`) et une analyse (`valeurs`), pour relecture.
Sections du chapitre I : III couleur et types, IV aires, V encépagement, VIII rendements.
"""
import re, unicodedata

ROMAIN = r'(?:XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)'
# Tirets variés (- – ― − —), simples espaces, ou titre à la ligne suivante (« I. » seul, Champagne).
SEC = re.compile(r'^[ \t\f]*(' + ROMAIN + r')(?:[ \t]*[.\-–―−—][ \t.\-–―−—]*\n?[ \t]*|[ \t]{2,})([A-ZÉÈÀ][^\n]{2,})$', re.M)
CHAP1 = re.compile(r'^[ \t\f]*CHAPITRE[ \t]+(?:I[ \t]*er|1[ \t]*er|premier|I|1)[ \t]*$', re.M | re.I)
CHAP2 = re.compile(r'^[ \t\f]*CHAPITRE[ \t]+(?:II|2)[ \t]*$', re.M | re.I)
SOUS = re.compile(r'^\s*(\d)\s*°\s*[-–]?\s*(.*)$', re.M)
COUL = r'(?:N|B|G|Rs|Rg)'
ITEM = re.compile(r"([a-zà-ÿœA-ZÀ-Ÿ][\wà-ÿœ’'\- ]*?)\s+(" + COUL + r")\b")
ROLE = re.compile(r'c[ée]pages?\s+(principa(?:l|ux)|accessoires?|compl[ée]mentaires?|secondaires?)\s*:?\s*(.+?)(?=c[ée]pages?\s+(?:principa|accessoire|compl[ée]mentaire|secondaire)|vari[ée]t[ée]s?\s+d.int[ée]r[êe]t|$)', re.S | re.I)


def n(x):
    x = unicodedata.normalize('NFKD', x.casefold().replace('œ', 'oe').replace('æ', 'ae'))
    x = ''.join(c for c in x if not unicodedata.combining(c))
    return re.sub(r'\bst\b', 'saint', re.sub(r'\bste\b', 'sainte', ' '.join(re.findall('[a-z0-9]+', x))))


def plat(t):
    return ' '.join(t.replace('\f', ' ').split())


def segment(tx, noms):
    """Isole le cahier de l'appellation dans un PDF éventuellement groupé (chapitre Ier → chapitre II)."""
    debuts = [m.start() for m in CHAP1.finditer(tx)]
    if not debuts:
        return tx, 'sans_chapitre'
    if len(debuts) == 1:
        return tx[debuts[0]:], 'unique'
    cibles = {n(x) for x in noms}
    for i, d in enumerate(debuts):
        fin = debuts[i + 1] if i + 1 < len(debuts) else len(tx)
        tete = n(tx[max(0, d - 1500):d + 2500])
        m = re.search(r'seuls peuvent pretendre a l appellation d origine (?:controlee|protegee) (.{0,120}?) (?:initialement|les vins|qui )', tete)
        if m and any(c == m[1] or c in m[1].split(' ou ') for c in cibles):
            return tx[max(0, d - 1500):fin], 'groupe_isole'
    return None, 'groupe_non_isole'


def sections(seg):
    ch2 = CHAP2.search(seg)
    ch1 = seg[:ch2.start()] if ch2 else seg
    hits = list(SEC.finditer(ch1))
    out = {}
    for i, m in enumerate(hits):
        fin = hits[i + 1].start() if i + 1 < len(hits) else len(ch1)
        titre = n(m[2])
        key = ('couleur' if titre.startswith(('couleur', 'types de produit', 'type de produit')) else 'aires' if titre.startswith('aire') else
               'encepagement' if titre.startswith('encepagement') else 'rendements' if titre.startswith('rendement') else None)
        if key and key not in out:
            out[key] = ch1[m.end():fin]
    return out


def sous(txt, k):
    hits = list(SOUS.finditer(txt))
    for i, m in enumerate(hits):
        if m[1] == str(k):
            return txt[m.start():hits[i + 1].start() if i + 1 < len(hits) else len(txt)]
    return None


def couleurs(txt):
    k = n(txt)
    c = [x for x, p in (('blanc', r'\bblancs?\b'), ('rouge', r'\brouges?\b'), ('rose', r'\broses?\b'), ('gris', r'\bgris\b')) if re.search(p, k)]
    t = [x for x, p in (('sec', r'\bsecs?\b'), ('demi_sec', r'\bdemi[- ]secs?\b'), ('tranquille', r'\btranquilles?\b'), ('mousseux', r'\bmousseux\b'), ('petillant', r'\bpetillants?\b'),
                       ('doux', r'\bdoux\b'), ('liquoreux', r'\bliquoreux\b'), ('moelleux', r'\bmoelleux\b'),
                       ('vin_jaune', r'\bvins? jaunes?\b'), ('vin_de_paille', r'\bvins? de paille\b'), ('vin_doux_naturel', r'\bvins? doux naturels?\b'))
         if re.search(p, k)]
    tpc = types_par_couleur(k)
    if 'vin_doux_naturel' in t:
        # Vins doux naturels désignés par une mention de teinte (« grenat », « tuilé » : rouges ; « ambré » : blanc).
        for mention, teinte in (('grenat', 'rouge'), ('tuile', 'rouge'), ('ambre', 'blanc')):
            if re.search(r'\b' + mention + r'\b', k) and teinte in c and 'vin_doux_naturel' not in tpc.get(teinte, []):
                tpc[teinte] = sorted({*tpc.get(teinte, []), 'vin_doux_naturel'})
    return dict(couleurs=c, types=t, types_par_couleur=tpc)


TYPES = (('sec', r'\bsecs?\b'), ('demi_sec', r'\bdemi[- ]secs?\b'), ('tranquille', r'\btranquilles?\b'), ('mousseux', r'\bmousseux\b'),
         ('petillant', r'\bpetillants?\b'), ('doux', r'\bdoux\b'), ('liquoreux', r'\bliquoreux\b'), ('moelleux', r'\bmoelleux\b'),
         ('vin_doux_naturel', r'\bdoux naturels?\b'))
TEINTES = (('blanc', r'\bblancs?\b'), ('rouge', r'\brouges?\b'), ('rose', r'\broses?\b'), ('gris', r'\bgris\b'))


def types_par_couleur(k):
    """Types admis par couleur, lus mot à mot dans chaque groupe « vins … ».

    Les types placés avant la première couleur valent pour toutes les couleurs du groupe ; les types qui suivent
    une suite de couleurs (« blancs et rosés tranquilles ») valent pour cette suite :
    « vins tranquilles rouges, blancs secs et blancs doux » donne rouge : tranquille ; blanc : tranquille, sec, doux.
    Un groupe sans couleur s'applique à l'unique couleur de l'appellation, sinon il est ignoré.
    """
    jetons = [(m.lastgroup, m.group()) for m in JETON.finditer(re.sub(r'demi[- ]sec', 'demi_sec', k.replace('doux naturel', 'vin_doux_naturel')))]
    out, sans_couleur, toutes = {}, [], set()
    for g in re.split(r'\bvins?\b', ' '.join(t for _, t in jetons))[1:]:
        prefixe, suite, types_suite, vus, lie = [], [], False, False, False
        for m in JETON.finditer(g):
            if m.lastgroup == 'lien':
                lie = True
                continue
            if m.lastgroup == 'couleur':
                c = 'gris' if m.group() == 'gris' else COULEUR_DE[m.group().rstrip('s')]
                if types_suite or not lie or prefixe:  # « vins tranquilles rouges et blancs secs » : sec pour le blanc seul
                    suite, types_suite = [], False
                suite.append(c)
                lie = False
                vus = True
                toutes.add(c)
                out.setdefault(c, set()).update(prefixe)
            elif m.lastgroup == 'type':
                lie = False
                t = TYPE_DE[m.group()]
                if not vus:
                    prefixe.append(t)
                else:
                    types_suite = True
                    for c in suite:
                        out[c].add(t)
        if prefixe and not vus:
            sans_couleur.append(prefixe)
    if len(toutes) == 1:
        for ts in sans_couleur:
            out[next(iter(toutes))].update(ts)
    return {c: sorted(v) for c, v in sorted(out.items()) if v}


COULEUR_DE = {'blanc': 'blanc', 'rouge': 'rouge', 'rose': 'rose', 'gris': 'gris'}
TYPE_DE = {'sec': 'sec', 'secs': 'sec', 'demi_sec': 'demi_sec', 'demi_secs': 'demi_sec', 'tranquille': 'tranquille', 'tranquilles': 'tranquille',
           'mousseux': 'mousseux', 'petillant': 'petillant', 'petillants': 'petillant', 'doux': 'doux', 'liquoreux': 'liquoreux',
           'moelleux': 'moelleux', 'vin_doux_naturel': 'vin_doux_naturel', 'vin_doux_naturels': 'vin_doux_naturel'}
JETON = re.compile(r'(?P<couleur>\b(?:blancs?|rouges?|roses?|gris)\b)|(?P<type>\b(?:' + '|'.join(sorted(TYPE_DE, key=len, reverse=True)) + r')\b)|(?P<vin>\bvins?\b)|(?P<lien>\b(?:et|ou)\b)')


PREFIXE_NOM = re.compile(r'^(?:et|ou|les|le|la|des|du|de|seuls?|suivant(?:e|s|es)?|vari[ée]t[ée]s?|vari[ée]t[ée]s?\s+d.int[ée]r[êe]t)\s+', re.I)
ENTETE_VINS = re.compile(r'^vins?\s+(?:(?:tranquilles?|blancs?|rouges?|ros[ée]s?|gris|mousseux|p[ée]tillants?|et|ou)\s+)+', re.I)


def nom_cepage(brut):
    """Nom de cépage nettoyé : préfixes empilés (« et les variétés aligoté »), en-tête « Vins rouges et rosés » collé, noms locaux."""
    nom = re.sub(r'^.*\bc[ée]pages?\s+', '', brut.strip(' -,;:'), flags=re.I)
    nom = re.sub(r'\s+', ' ', nom).strip().lower()
    for _ in range(6):
        avant = nom
        nom = PREFIXE_NOM.sub('', ENTETE_VINS.sub('', nom)).strip()
        if nom == avant:
            break
    return nom


def cepages_liste(s):
    out = []
    for m in ITEM.finditer(s):
        nom = nom_cepage(m[1])
        if 2 < len(nom) < 40 and not re.search(r'\b(?:suivants?|issus|vins?|sont|cepages?|cépages?|localement|d[ée]nomm[ée]e?s?)\b', nom):
            code = m[2]
            if (nom, code) not in out:
                out.append((nom, code))
    return [dict(nom=a, couleur_baie=b) for a, b in out]


NOM_CEPAGE = r"(?<![\wà-ÿœ’'])(?!(?:N|B|G|Rs|Rg)\b)[a-zà-ÿœA-ZÀ-Ÿ](?:[\wà-ÿœ’'\-]|\s(?!(?:N|B|G|Rs|Rg)\b)){1,38}?"
# Liste stricte « nom code, nom code et nom code » (alias entre parenthèses admis ; dernier nom sans code toléré,
# « et souvignier gris sous réserve »), sans point ni phrase.
LISTE_STRICTE = r"(?:" + NOM_CEPAGE + r"\s+" + COUL + r"\b(?:\s*\([^)]{0,60}\))?\s*(?:,|\bet\b)?\s*)+" + r"(?:" + NOM_CEPAGE + r"\s*,?\s*)?"
VARIETES_CONVENTION = re.compile(r"(?:(?:et\s+)?(?:des|la|les)\s+)?(?i:vari[ée]t[ée]s?)\b(?:[^:]{0,80}:\s*(.+?)|\s+(" + LISTE_STRICTE + r"))(?i:sous\s+r[ée]serve)[\s\S]{0,400}?(?i:convention)(?:\s+cadre[^.;]*)?")
# « Variétés d'intérêt à fin d'adaptation sous réserve de la signature … d'une convention … : Voltis B, Opalor B » :
# réserve énoncée avant la liste.
VARIETES_CONVENTION_AVANT = re.compile(r"(?i:vari[ée]t[ée]s?)\b[^:.;]{0,80}?(?i:sous\s+r[ée]serve)[^:]{0,400}?(?i:convention)[^:.;]{0,160}:\s*(" + LISTE_STRICTE + r")")
# « et marselan N (sous réserve de … convention …) » : cépage seul admis sous convention, dans une liste ordinaire.
CEPAGE_CONVENTION = re.compile(r"(?:\bet\s+)?(" + NOM_CEPAGE + r"\s+" + COUL + r")\s*\(\s*(?i:sous\s+r[ée]serve)[^)]{0,400}?(?i:convention)[^)]*\)")
LIGNE_TABLEAU = re.compile(r'(?:-\s*)?c[ée]pages?\s+principa(?:l|ux)\b', re.I)
ETIQUETTE_COULEUR = re.compile(r"\bvins?\s+((?:(?:rouges?|ros[ée]s?|blancs?|gris)(?:\s*,\s*|\s+(?:et|ou)\s+)?)+)", re.I)


def lignes_tableau(b):
    """Tableau « COULEUR DES VINS | CÉPAGES » aplati par pdftotext : une ligne par « cépage(s) principal(aux) ».

    Chaque ligne porte son étiquette (« Vins rouges ») à une place quelconque, intercalée dans les listes.
    Renvoie [(couleurs, texte sans étiquette)], ou [] si une ligne n'a pas exactement une étiquette.
    """
    if not re.search(r'couleur\s+des\s+vins', b, re.I):
        return []
    debuts = [m.start() for m in LIGNE_TABLEAU.finditer(b)]
    if len(debuts) < 2:
        return []
    out = []
    for i, d in enumerate(debuts):
        ligne = b[d:debuts[i + 1] if i + 1 < len(debuts) else len(b)]
        etiquettes = list(ETIQUETTE_COULEUR.finditer(ligne))
        if len(etiquettes) != 1:
            return []
        teintes = couleurs(etiquettes[0][1])['couleurs']
        if not teintes:
            return []
        out.append((teintes, ligne[:etiquettes[0].start()] + ' ' + ligne[etiquettes[0].end():]))
    return out


def tableau_cellules(txt):
    """Lit des cellules séparées par des lignes vides, sans deviner après aplatissement."""
    entete = re.search(r'^ *COULEUR DES VINS {3,}(?:ENC[ÉE]PAGEMENT|C[ÉE]PAGES) *$', txt, re.I | re.M)
    if not entete:
        return []
    lignes = txt[entete.end():].strip('\n').split('\n')
    blocs = re.split(r'\n[ \t]*\n', '\n'.join(lignes).rstrip())
    if len(blocs) != 3:
        return []
    out = []
    for bloc in blocs:
        etiquettes = list(re.finditer(r'^ *(Vins? (?:blancs?|rouges?|ros[ée]s?)) {3,}(\S.*)$', bloc, re.M | re.I))
        if len(etiquettes) != 1:
            return []
        etiquette = etiquettes[0]
        colonne = etiquette.start(2) - etiquette.start()
        autres = (bloc[:etiquette.start()] + bloc[etiquette.end():]).splitlines()
        if any(l.strip() and not l.startswith(' ' * colonne) for l in autres):
            return []
        contenu = plat(bloc[:etiquette.start()] + etiquette[2] + bloc[etiquette.end():])
        roles = roles_cepages(contenu)
        if not roles:
            return []
        out.append(dict(contexte=contenu[:200], couleurs=couleurs(etiquette[1])['couleurs'],
                        sans_role_explicite='cepages' in roles, **roles))
    if sorted(b['couleurs'] for b in out) != [['blanc'], ['rose'], ['rouge']]:
        return []
    return out


SECTION_AOC = re.compile(r'^\s*AOC\s+«')
ROLE_PRINCIPAL = re.compile(r'^-?\s*c[ée]pages?\s+principa(?:l|ux)\b', re.I)
# Mentions de teinte des vins doux naturels (Rasteau, Maury) : ambré blanc, grenat et tuilé rouges.
TEINTES_MENTIONS = (('ambre', 'blanc'), ('grenat', 'rouge'), ('tuile', 'rouge'))


# « Toutefois, les cépages barbaroux Rs et calitor N sont autorisés en tant que cépages accessoires pour les parcelles
# plantées avant le 31 juillet 1994. » : cépages admis sous condition, la condition est gardée.
CONDITION = re.compile(r"Toutefois,?\s+les\s+c[ée]pages\s+(.+?)\s+sont\s+autoris[ée]s\s+en\s+tant\s+que\s+c[ée]pages?\s+\w+\s+(pour\s+les\s+parcelles\s+[^.;]+)", re.I)


def _teintes_etiquette(etiquette, types_par_couleur):
    """Couleurs d'une étiquette de ligne : couleurs citées, mentions de teinte, sinon couleurs admises pour le type cité
    (« Vins tranquilles » de Rasteau : rouges seulement, d'après le III)."""
    k = n(etiquette)
    teintes = couleurs(etiquette)['couleurs']
    if re.search(r'\bdoux naturels?\b', k):
        teintes += [t for m, t in TEINTES_MENTIONS if re.search(r'\b' + m + r'\b', k) and t not in teintes]
    if not teintes and types_par_couleur:
        types = [t for t, p in TYPES if re.search(p, k)]
        teintes = [c for c, ts in types_par_couleur.items() if types and all(t in ts for t in types)]
    return teintes


def tableau_colonnes(txt, types_par_couleur=None):
    """Tableau « COULEUR DES VINS | ENCÉPAGEMENT » lu en colonnes sur le texte `-layout`, avant aplatissement.

    L'étiquette (colonne de gauche, éventuellement sur plusieurs lignes et centrée verticalement) et les listes de
    cépages (colonne de droite) d'une même ligne du tableau sont réunies ; une ligne commence à une liste de cépages
    principaux ou après une ligne vide. Les sections « AOC « … » suivie de la dénomination … « X » » (Côtes de
    Provence) portent `denomination` ; la section de l'appellation seule n'en porte pas.
    Renvoie [] si une ligne n'a pas exactement une étiquette à couleur connue : l'aplatissement reprend alors.
    """
    entete = re.search(r'^.*\b(?:ENC[ÉE]PAGEMENT|C[ÉE]PAGES)\s*$', txt, re.M)
    if not entete or not re.search(r'COULEUR|TYPE DE PRODUIT', txt[max(0, entete.start() - 400):entete.end() + 200]):
        return []
    lignes, section, en_section, segments = txt[entete.end():].split('\n'), None, False, []
    seg = None

    def fermer():
        nonlocal seg
        if seg and seg['lignes']:
            segments.append(seg)
        seg = None

    for l in lignes:
        if re.match(r'^\s*\d\s*°', l) or re.match(r'^\s*[b-z]\)\s*[-–]', l):
            break  # 2° règles de proportion, b) matériel végétal : fin du tableau
        if re.search(r'Publi[ée] au BO', l) or (l.strip() and l.strip() == l.strip().upper() and re.search(r'[A-Z]{4}', l)):
            continue  # pied de page, en-têtes de colonnes répétés
        if not l.strip():
            if seg and any(d for _, d in seg['lignes']):
                fermer()
            continue
        if SECTION_AOC.match(l) or en_section:
            fermer()
            section = (section if en_section else '') + ' ' + l.strip()
            en_section = section.count('«') > section.count('»')
            continue
        gauche, droite = '', l.strip()
        m = re.match(r'^(\s{0,24})(\S.*?)(?:\s{3,}(\S.*))?$', l)
        if m and len(m[1]) < 25:
            gauche, droite = m[2].strip(), (m[3] or '').strip()
        if droite and ROLE_PRINCIPAL.match(droite) and seg and any(d for _, d in seg['lignes']):
            fermer()
        if seg is None:
            seg = dict(section=section, lignes=[])
        seg['lignes'].append((gauche, droite))
    fermer()
    # Plusieurs étiquettes « Vins … » sans ligne vide ni liste de principaux entre elles (Coteaux varois, Limoux) :
    # l'étiquette n'est pas toujours centrée ; la ligne du tableau finit à la dernière phrase close (point final)
    # entre deux étiquettes, sinon juste avant l'étiquette suivante.
    rangs = []
    for sg in segments:
        groupes = []
        for i, (g, _) in enumerate(sg['lignes']):
            if g and (re.match(r'^vins?\b', g, re.I) or not groupes):
                groupes.append([i, i])
            elif g:
                groupes[-1][1] = i
        debut = 0
        for k, (a, b) in enumerate(groupes):
            if k == len(groupes) - 1:
                fin = len(sg['lignes']) - 1
            else:
                suivant = groupes[k + 1][0]
                closes = [i for i in range(b, suivant) if sg['lignes'][i][1].endswith('.')]
                fin = closes[-1] if closes else suivant - 1
            part = sg['lignes'][debut:fin + 1]
            rangs.append(dict(section=sg['section'], gauche=[g for g, _ in part if g], droite=[d for _, d in part if d]))
            debut = fin + 1
        if not groupes:
            rangs.append(dict(section=sg['section'], gauche=[], droite=[d for _, d in sg['lignes'] if d]))
    out = []
    for r in rangs:
        etiquette = ' '.join(r['gauche'])
        if not re.match(r'^vins?\b', etiquette, re.I):
            return []
        teintes = list(dict.fromkeys(_teintes_etiquette(etiquette, types_par_couleur)))
        roles = roles_cepages(plat('\n'.join(r['droite'])))
        if not teintes or not roles:
            return []
        conditionnels = CONDITION.search(plat('\n'.join(r['droite'])))
        if conditionnels:
            noms = {c['nom'] for c in cepages_liste(conditionnels[1])}
            for liste in roles.values():
                for c in liste:
                    if c['nom'] in noms:
                        c['condition'] = plat(conditionnels[2])
        bloc = dict(contexte=etiquette[:200], couleurs=teintes, **roles)
        sec = r['section'] or ''
        if re.search(r'\bsuivie?\b', sec):
            noms = re.findall(r'«\s*([^»]+?)\s*»', sec)
            if len(noms) < 2:
                return []
            bloc['denomination'] = re.sub(r'\s*-\s*', '-', noms[-1])
        out.append(bloc)
    return out if len(out) >= 2 else []


def roles_cepages(b):
    """Cépages d'un bloc par rôle ; les variétés admises sous convention forment le rôle `sous_convention`."""
    # Un en-tête commun annonce la liste ordinaire et les variétés ; la réserve ne vise que la liste dédiée.
    b = re.sub(r"\bc[ée]pages et vari[ée]t[ée]s suivant(?:s|es)\s*:", "cépages suivants :", b, flags=re.I)
    roles, conv = {}, []
    for m in VARIETES_CONVENTION.finditer(b):
        conv += [x for x in cepages_liste(m[1] or m[2]) if x not in conv]
    b = VARIETES_CONVENTION.sub(' ', b)
    for m in VARIETES_CONVENTION_AVANT.finditer(b):
        conv += [x for x in cepages_liste(m[1]) if x not in conv]
    b = VARIETES_CONVENTION_AVANT.sub(' ', b)
    for m in CEPAGE_CONVENTION.finditer(b):
        conv += [x for x in cepages_liste(m[1]) if x not in conv]
    b = CEPAGE_CONVENTION.sub(' ', b)
    if conv:
        roles['sous_convention'] = conv
    for m in ROLE.finditer(b):
        r = m[1].lower()
        r = 'principaux' if r.startswith('princ') else 'accessoires' if r.startswith('access') else 'complementaires'
        roles.setdefault(r, []).extend(x for x in cepages_liste(m[2]) if x not in roles.get(r, []))
    if not [k for k in roles if k != 'sous_convention']:
        lst = [x for x in cepages_liste(b) if x not in conv]
        # « Les vins rosés sont issus du cépage pinot noir. » : cépage unique, sans code de couleur de baie.
        m = CEPAGE_UNIQUE.search(b)
        if m and not any(x['nom'] == nom_cepage(m[1]) for x in lst + conv):
            lst.insert(0, dict(nom=nom_cepage(m[1]), couleur_baie=m[2]))
        if lst:
            roles['cepages'] = lst
    return roles


CEPAGE_UNIQUE = re.compile(r"\bissus?\s+(?:exclusivement\s+)?du\s+c[ée]page\s+([a-zà-ÿœ][a-zà-ÿœ'’\- ]{1,30}?)(?:\s+(N|B|G|Rs|Rg))?\s*[.;]")


def encepagement(txt, types_par_couleur=None):
    s1 = sous(txt, 1) or txt
    if cellules := tableau_cellules(s1):
        return cellules
    p = plat(s1)
    blocs = re.split(r'\s(?=[a-h]\)\s*[-–]?\s)', p)
    out = []
    for b in blocs:
        if not re.search(r'c[ée]page', b, re.I):
            continue
        ent = b[:200]
        b = re.split(r'\s2\s*°\s*[-–]', b)[0]
        tableau = lignes_tableau(b)
        if tableau:
            for teintes, ligne in tableau:
                roles = roles_cepages(ligne)
                if roles:
                    out.append(dict(contexte=ligne[:200].strip(), couleurs=teintes, **roles))
            continue
        roles = roles_cepages(b)
        if roles:
            # « 1° - Encépagement : Les vins rouges et rosés sont issus » : la tête court jusqu'à « issus » s'il figure.
            m_issus = re.search(r'\bissus\b', ent)
            tete = ent[:m_issus.start()] if m_issus else ent.split(':', 1)[0]
            bloc = dict(contexte=ent, couleurs=couleurs(tete)['couleurs'], **roles)
            if not bloc['couleurs'] and (re.search(r'couleur\s+des\s+vins', b, re.I) or ETIQUETTE_COULEUR.search(b)
                                         or len(LIGNE_TABLEAU.findall(b)) > 1):
                bloc['couleurs_melees'] = True
            out.append(bloc)
    # Couleurs restées mêlées après aplatissement : le tableau est relu en colonnes (Côtes de Provence, Rasteau).
    if any(b.get('couleurs_melees') for b in out) and (colonnes := tableau_colonnes(s1, types_par_couleur)):
        return colonnes
    return out


def aires(txt, corrections=(), non_appliquees=None):
    """Aire géographique (IV 1°). `corrections` : paires (ancien, nouveau) du registre cahiers_aop/data/corrections_extraction.csv,
    appliquées au texte de l'aire seule (hors sous-zones), jamais au brut publié, et seulement si `ancien` y figure
    exactement une fois ; sinon `ancien` est ajouté à `non_appliquees`."""
    s1 = sous(txt, 1) or txt
    # Recoller les coupures de ligne (« Corcoué- sur-Logne ») ; « (partie) » marque une commune partielle.
    p = re.sub(r'(\w)- (\w)', r'\1-\2', plat(s1))
    # Aire parcellaire et aire de proximité immédiate : hors de l'aire géographique comptée (Moselle : 7 communes de proximité).
    fin = re.search(r'(?:^|\s)(?:\d\s*[°.]\s*[-–]?\s*)?Aire\s+(?:de\s+proximit[ée]|parcellaire)', p)
    if fin:
        p = p[:fin.start()]
    # Certaines aires distinguent la récolte des opérations de chai dans le même IV 1°.
    chai_seul = re.search(r"\s[b-z]\)\s*[-–]?\s*La vinification, l[’']élaboration et l[’']élevage des vins ont également lieu\b", p, re.I)
    if chai_seul and re.search(r'\bla récolte des raisins\b', p[:chai_seul.start()], re.I):
        p = p[:chai_seul.start()]
    # Aires des dénominations complémentaires (Côtes de Provence b) à g)) : hors de l'aire de l'appellation.
    # Aire propre à une mention (Mâcon b) : « Pour la mention « Villages » ») : hors de l'aire de l'appellation.
    fin = re.search(r'\s(?:[b-z]\)\s*[-–]?\s*)?Pour\s+(?:(?:la|les)\s+d[ée]nominations?\s+g[ée]ographiques?(?:\s+compl[ée]mentaires?|\s+[«“"])|la\s+mention\s+[«“"]|l[’\']application des conditions de production particuli[èe]res)', p, re.I)
    if fin and fin.start() > 0:
        p = p[:fin.start()]
    for ancien, nouveau in corrections:
        if p.count(ancien) == 1:
            p = p.replace(ancien, nouveau)
        elif non_appliquees is not None:
            non_appliquees.append(ancien)
    # Aire définie par renvoi à la loi (Champagne : « territoires délimités par l'article 17 de la loi du 6 mai 1919 ») :
    # les communes citées ensuite sont des exceptions, pas l'aire ; nombre inconnu dans le cahier.
    renvoi = re.search(r'territoires?\s+d[ée]limit[ée]s?\s+par\s+l.article\s+\d+\s+de\s+la\s+loi', p, re.I)
    p = re.sub(r'\s*\([^)]*\)', '', p)  # « (partie) », « (pour le seul territoire des communes déléguées…) »
    # « Kaysersberg Vignoble pour le seul territoire des communes déléguées de Kientzheim et de Sigolsheim » : la commune seule.
    p = re.sub(r"\s+pour\s+(?:le\s+seul|la\s+seule|la\s+partie|une\s+partie)\b[^.;:,]*", '', p)
    p = re.sub(r"\s*\ben\s+partie\b(?=\s*[,;.]|\s+et\s|$)", '', p)
    # Pied de page du BO intercalé dans une liste : « Publié au BO Agri du MAASA le 11 décembre 2025 Le Pallet »,
    # « Publié au BO-AGRI le 12 décembre 2019 Casaglione », « Publié au BO AGRI du 25/01/24 Villedieu ».
    p = re.sub(r"(?:\d+\s*/\s*\d+\s+)?Publi[ée]\s+au\s+BO(?:[-\s]+agri)?(?:\s+du\s+[A-Z]{3,6})?\s+(?:le|du)\s+(?:\d{1,2}(?:er)?\s+\w+\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})\s*", '', p, flags=re.I)
    # En-tête de page intercalé dans une liste (Vin de Corse : « Arbori, AOC « Vin de Corse » ou « Corse » Arro, »).
    p = re.sub(r"\bAOC\s+«[^»]{1,60}»(?:\s+ou\s+«[^»]{1,60}»)*\s+(?=[A-ZÉÈÎÂ][\w’'\- ]{0,60}?(?:\s*[,;.]|\s+et\s))", '', p)
    deps = re.findall(r'(?i:d[ée]partements?)\s+(?:de\s+la\s+|de\s+l.|du\s+|des\s+|de\s+)([A-ZÉÈ][\w’\'\-]+(?:[ -](?:et-|de-|du-|sur-)?[A-ZÉÈ][\w’\'\-]+)*)', p)
    if renvoi:
        return dict(departements=sorted(set(deps)), communes=[], n_communes=None, renvoi=renvoi[0])
    communes = []
    NOM = r"([A-ZÉÈÎÂ][\w’'\-]+(?:(?: (?:d[’']|de |des |du |sur |sous )?)[A-ZÉÈÎÂ][\w’'\-]+)*)"
    PARTIE = r"(?:sur\s+)?(?:une|la)\s+partie\s+(?:du\s+territoire\s+)?de\s+la\s+commune\s+d(?:e\s+|['’])"
    DEP = re.compile(r"d[ée]partement\s+(?:de\s+la\s+|de\s+l[’']|du\s+|des\s+|de\s+|d[’'])([^():,;]+)\s*$", re.I)

    def ajouter(nom, dep=''):
        # Homonymes de départements différents (Aigues-Vives, Aude et Hérault) : deux communes, seulement si chaque
        # liste porte en tête un département et qu'ils diffèrent ; sinon une commune citée deux fois compte une fois.
        deja = vus.setdefault(nom, set())
        if not deja or (dep and '' not in deja and dep not in deja):
            communes.append(nom)
        deja.add(dep)

    vus = {}
    seule = re.search(r"territoire de la (?:seule )?commune (?:d(?:e la |e l['’]|e |u |’|'))" + NOM, p)
    if seule:
        ajouter(seule[1].strip())
    # « communes de X dans le département … et de Y dans le département … »
    for m in re.finditer(r"(?:\bcommunes? d(?:e |’|')|\bet d(?:e |’|'))" + NOM + r"(?= dans le d[ée]partement)", p):
        ajouter(m[1])
    # Une commune partielle peut être citée seule ou au sein d’une liste.
    partielles = [m[1] for m in re.finditer(PARTIE + NOM, p)]
    p = re.sub(PARTIE + NOM + r'[^,;.:]*', r'\1', p)
    FIN_LISTE = r'\s*[-–]\s*(?:D(?:[ée]partement|ans\s+le\s+d[ée]partement)\b|Communes?\s+retenues?\b)'
    for m in re.finditer(r':\s*([^:]+?)(?=' + FIN_LISTE + r'|\.\s|\.$|$)', p):
        frag = m[1]
        avant = p[max(0, m.start() - 160):m.start()]
        # « et » seulement entre espaces : « Bonneville-et-Saint-Avit-de-Fumadières » reste entier.
        noms = [x.strip(' ;.') for x in re.split(r',|;|\s+et\s+', frag) if x.strip(' ;.')]
        noms = [re.sub(r'^(?:les?|la|l[’\'])\s*(?=[A-ZÉÈÎÂ])', '', x) for x in noms]  # « le Burgaud » (article minuscule)
        mini = 1 if re.search(r'commune suivante|d[ée]partement|retenues?\s+en\s+(?:partie|totalit|entier)', avant, re.I) else 2
        def nom_ok(x):
            return re.fullmatch(r"[A-ZÉÈÎÂ][\w’'\- ]{1,60}", x)

        if len(noms) >= mini and all(nom_ok(x) for x in noms[:3]):
            # Une suite de description (« son prolongement jusqu'au chemin… ») n'est pas une commune.
            tete = DEP.search(avant.rsplit(':', 1)[-1].rsplit(' - ', 1)[-1])
            dep = re.sub(r"[^a-z0-9]", '', n(re.split(r'\s+(?:tel(?:le)?\s+que|sur\s+la\s+base)\b', tete[1], maxsplit=1, flags=re.I)[0])) if tete else ''
            for x in filter(nom_ok, noms):
                ajouter(x, dep)
    for nom in partielles:
        if nom not in vus:
            ajouter(nom)
    return dict(departements=sorted(set(deps)), communes=communes, n_communes=len(communes))


NUM = r'(\d{1,3}(?:[,.]\d)?)'


def _f(x):
    return float(x.replace(',', '.')) if x else None


# « Dénomination » commence une entrée seulement avec sa majuscule : « dénominations … » en minuscule continue
# l'en-tête précédent (Bourgogne : « … à l'exception des / dénominations géographiques complémentaires … »).
DEBUT = re.compile(r'^(?:Vins?\b|AOC\b|AOP\b|Mention\b|(?-i:D)[ée]nomination|Appellation|Les vins|Mo[ûu]ts|Pour les vins)', re.I)
# Alinéa en début de ligne après le tableau (« b) - Pour les vignes présentant… ») : fin du tableau, jusqu’au
# tableau suivant ; un alinéa indenté dans une cellule (Savoie : « c) - En l’absence… ») n’y met pas fin.
APRES_TABLEAU = re.compile(r'^\s{0,2}[b-z]\)\s*[-–]\s*(?:Pour|Le|La|Les|Dans|En|Sur)\b')


def table(s):
    """Tableau en entrées : un libellé commence par Vins/AOC/Mention… ; les lignes suivantes
    complètent le libellé ; un ou deux nombres en fin de ligne (rendement, puis butoir) rejoignent l'entrée.

    Une ligne vide après le nombre d'une entrée la ferme (Coteaux du Layon : libellés « « Coteaux du Layon » … »).
    Avec deux colonnes « RENDEMENT » et « RENDEMENT BUTOIR » en en-tête, un nombre isolé va à la colonne la plus
    proche (Languedoc : butoir 60 sur la ligne du libellé, rendement 50 sur la suivante). Un butoir isolé entre deux
    entrées, la seconde sans butoir, est une cellule fusionnée : il vaut pour les deux (Cabrières rouges et rosés)."""
    out, cur, ctx, hors, colonnes, ferme, entre = [], None, '', False, None, False, False
    for l in s.splitlines():
        if re.search(r'RENDEMENT', l) and re.search(r'BUTOIR', l):
            pos = [m.start() for m in re.finditer(r'RENDEMENT', l)]
            if len(pos) == 2:
                colonnes = (pos[0] + len('RENDEMENT') // 2, pos[1] + len('RENDEMENT BUTOIR') // 2)
        if re.search(r'COULEUR|RENDEMENT|hectolitres par hectare\)|^\s*MENTION\s*$|Publié au BO|^\s*\d+/\d+\s*$', l):
            continue
        if re.search(r'fix[ée]s?\s*[àa]?\s*:\s*$|^\s*\d\s*°', l):
            cur, hors = None, False
            continue
        if APRES_TABLEAU.match(l):
            cur, hors = None, True
        if hors:
            continue
        if not l.strip():
            ferme = cur is not None and cur['rendement'] is not None
            entre = False  # une ligne vide rompt la cellule fusionnée
            continue
        m = re.match(r'^(.*?)(?:\s{3,}|^\s*)' + NUM + r'(?:\s{3,}' + NUM + r')?\s*$', l)
        texte = (m[1] if m else l).strip()
        texte = re.sub(r'^\d+/\d+\s+', '', texte)
        if texte and (cur is None or DEBUT.match(texte) or ferme):
            # Une entrée sans nombre suivie d'une autre entrée est un en-tête de groupe (« AOC « Beaune » », « premier cru »).
            if cur is not None and cur['rendement'] is None and not re.match(r'^Vins?\b', cur['libelle'], re.I):
                ctx = re.sub(r'^.* / ', '', cur['libelle']); out.remove(cur)
            elif cur is not None and cur['rendement'] is None:
                ctx = cur['libelle']; out.remove(cur)
            if entre and cur is not None:
                cur['butoir_partage'] = True
            cur = dict(libelle=(ctx + ' / ' if ctx and re.match(r'^Vins?\b', texte, re.I) else '') + texte, rendement=None, butoir=None)
            out.append(cur)
        elif texte:
            cur['libelle'] += ' ' + texte
        ferme = False
        entre = False
        if m and cur is None and not texte and not re.search(r'hectolitres?\s+par', l):
            cur = dict(libelle='général', rendement=None, butoir=None); out.append(cur)
        if m and cur is not None and not re.search(r'hectolitres?\s+par', l):
            if colonnes and not m[3]:
                butoir = abs(m.start(2) - colonnes[1]) < abs(m.start(2) - colonnes[0])
                if butoir and cur['butoir'] is None:
                    cur['butoir'] = _f(m[2])
                    entre = not texte and cur['rendement'] is not None
                elif not butoir and cur['rendement'] is None:
                    cur['rendement'] = _f(m[2])
            elif cur['rendement'] is None:
                cur['rendement'], cur['butoir'] = _f(m[2]), _f(m[3])
            elif cur['butoir'] is None:
                cur['butoir'] = _f(m[2])
    # Cellule fusionnée : la seconde entrée sans butoir reçoit celui de la première.
    for i, x in enumerate(out):
        suivant = out[i + 1] if i + 1 < len(out) else None
        if (x.pop('butoir_partage', False) and suivant and suivant['butoir'] is None
                and suivant['rendement'] is not None and x['butoir'] >= suivant['rendement']):
            suivant['butoir'] = x['butoir']
    return [x for x in out if x['rendement'] is not None]


def prose(s, butoir):
    p = plat(s)
    mot = r'\brendement butoir' if butoir else r'\brendement(?! butoir)(?! et)'
    # « est fixé à 60 hl/ha » ou « est fixé, pour les vins blancs, à 60 hectolitres par (l’)hectare ».
    # Libellé « pour … » : virgules admises entre guillemets (« Cru Sainte-Victoire », « Fréjus » …), virgule finale facultative.
    rx = mot + r'\s+vis[ée][\s\S]{0,220}?fix[ée]s?\s*(?:,\s*(pour (?:[^,«]|«[^»]{0,60}»|,\s*(?=«)){3,240}?),?\s*)?[àa]\s+' + NUM + r'\s+hectolitres?\s+par\s+(?:l.)?hectare'
    out = [dict(libelle=m[1] or 'général (énoncé en texte)', valeur=_f(m[2])) for m in re.finditer(rx, p, re.I)]
    if out:
        return out
    # « est fixé à : - 30 hectolitres de moût à l'hectare pour les vins doux naturels ; - 40 hectolitres par hectare pour … »
    bloc = re.search(mot + r'\s+vis[ée][\s\S]{0,220}?fix[ée]s?\s*[àa]\s*:\s*((?:-\s*' + NUM + r'\s+hectolitres?[^;.]*[;.]\s*)+)', p, re.I)
    if not bloc:
        return out
    for it in re.finditer(r'-\s*' + NUM + r'\s+hectolitres?\s+(?:de\s+\S+\s+)?(?:par|à)\s+(?:l.)?hectare(?:\s+pour\s+([^;.]{3,120}))?', bloc[1], re.I):
        out.append(dict(libelle=it[2] or 'général (énoncé en texte)', valeur=_f(it[1])))
    return out


def rendements(txt):
    s1, s2 = sous(txt, 1) or '', sous(txt, 2) or ''
    t1 = table(s1)
    out = dict(rendement=[dict(libelle=x['libelle'], hl_ha=x['rendement']) for x in t1],
               rendement_butoir=[dict(libelle=x['libelle'], hl_ha=x['butoir']) for x in t1 if x['butoir'] is not None])
    if not out['rendement_butoir'] and s2:
        out['rendement_butoir'] = [dict(libelle=x['libelle'], hl_ha=x['rendement']) for x in table(s2)]
    if not out['rendement']:
        out['rendement'] = [dict(libelle=x['libelle'], hl_ha=x['valeur']) for x in prose(s1, False)]
    if not out['rendement_butoir']:
        out['rendement_butoir'] = [dict(libelle=x['libelle'], hl_ha=x['valeur']) for x in prose(s1 + ' ' + s2, True)]
    # Sous 10 hl/ha : numéro de page lu dans le tableau, jamais un rendement d'AOP.
    for k in out:
        out[k] = [x for x in out[k] if x['hl_ha'] is not None and x['hl_ha'] >= 10]
    return out


MENTIONS = (('primeur', r'\bprimeur\b'), ('vendanges_tardives', r'\bvendanges? tardives?\b'),
            ('selection_grains_nobles', r'\bselections? de grains nobles\b'), ('premier_cru', r'\bpremiers? crus?\b'),
            ('grand_cru', r'\bgrands? crus?\b'), ('sur_lie', r'\bsur lie\b'), ('clairet', r'\bclairets?\b'),
            ('rancio', r'\brancio\b'), ('hors_d_age', r'\bhors d age\b'), ('ambre', r'\bambres?\b'), ('tuile', r'\btuiles?\b'),
            ('grenat', r'\bgrenats?\b'), ('methode_ancestrale', r'\bmethode ancestrale\b'), ('vin_jaune', r'\bvins? jaunes?\b'),
            ('vin_de_paille', r'\bvins? de paille\b'))


def mentions(seg):
    """Mentions citées entre guillemets au chapitre Ier, sans préjuger de la couleur à laquelle elles s'appliquent.

    Les guillemets écartent les descriptions du lien à l'origine (« jaune ambré », « vins clairets » de l'histoire).
    """
    ch2 = CHAP2.search(seg)
    ch1 = seg[:ch2.start()] if ch2 else seg
    lien = re.search(r'lien\s+avec\s+(?:la\s+)?zone\s+g[ée]ographique', ch1, re.I)
    if lien:  # section X (histoire, typicité) : écartée jusqu'à la section XI
        fin = re.search(r'^\s*XI\s*[.\-–]', ch1[lien.end():], re.M)
        ch1 = ch1[:lien.start()] + (ch1[lien.end() + fin.start():] if fin else '')
    cites = ' | '.join(n(x) for x in re.findall(r'[«“"]([^»”"]{2,80})[»”"]', ch1))
    return [nom for nom, motif in MENTIONS if re.search(motif, cites)]


PIED_DE_PAGE = re.compile(r'\n[ \t]*\d{1,3}[ \t]*\n(?=[ \t\n]*\f)')


_MARCHE = r'mis(?:e|es)?\s+en\s+march[ée]'
_DESTINATION = _MARCHE + r'\s+à\s+destination\s+du\s+consommateur'
_PRIMEUR = r'[«“"]\s*(?:primeur|nouveau)\s*[»”"]'


_MOIS_MARCHE = 'janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre'.split()
_ANNEES = 'premiere deuxieme troisieme quatrieme cinquieme sixieme septieme huitieme neuvieme dixieme'.split()
_DATE_MARCHE = re.compile(
    r"\b(\d{1,2})(?:\s*er?)? (janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre) "
    r"(?:de (?:l['’] *(?:ann[ée]e)|la (\w+) ann[ée]e) )?(qui suit (?:celle de )?|suivant )?(?:de )?la r[ée]colte\b", re.I)


def _date_marche(ligne):
    dates = list(_DATE_MARCHE.finditer(ligne))
    general = re.search(r'\bD\.? *645 *[-–]? *17\b', ligne, re.I)
    if not dates and general:
        return dict(regime='general', mois_apres_recolte=2)
    if len(dates) != 1 or general:
        return None
    date = dates[0]
    jour, mois, rang, suite = date.groups()
    an = int(bool(suite))
    if rang:
        ordinal = re.fullmatch(r'([1-9])(?:e|eme|ere)', n(rang))
        if not suite or not (ordinal or n(rang) in _ANNEES):
            return None
        an = int(ordinal[1]) if ordinal else _ANNEES.index(n(rang)) + 1
    mois = _MOIS_MARCHE.index(n(mois)) + 1
    delai = 12 * an + mois - 10 + (int(jour) > 15)
    if delai < 0 or not 1 <= int(jour) <= 31:
        return None
    return dict(regime='cahier', echeance=date[0], mois_apres_recolte=delai)


def _lignes_marche(texte):
    # La colonne de gauche peut être centrée entre deux lignes de la date (Cabardès).
    entete = re.search(r'COULEURS? DES VINS\s+DATE\b', texte, re.I)
    if entete:
        for bloc in re.split(r'\n[ \t]*\n', texte[entete.end():].strip()):
            etiquette = re.findall(r'^\s*Vins? (?:rouges?|blancs?|rosés?)\b', bloc, re.I | re.M)
            if len(etiquette) == 1:
                yield plat(etiquette[0] + ' ' + bloc.replace(etiquette[0], '', 1))
        return
    # Ne pas aplatir les autres tableaux : leurs en-têtes et leurs dates se mêleraient.
    if re.search(r'\bDATE\b', texte) or re.search(r'\bentrepositaires?\b', texte, re.I):
        return
    for phrase in re.split(r';|(?<!D)\.(?=\s|$)', plat(texte), flags=re.I):
        if re.search(_MARCHE, phrase, re.I):
            yield phrase.strip(' -')


def regle_marche(texte, couleur, denomination=None, primeur=False):
    """Date ordinaire et citation. Une règle de couleur prime sur la disposition commune."""
    propres, communes = [], []
    for ligne in _lignes_marche(texte):
        libelle = n(ligne).split('a l exception')[0].split('autres que')[0]
        if denomination:
            if ' ' + n(denomination) + ' ' not in ' ' + libelle + ' ':
                continue
        elif re.search(r'\b(?:denominations?|appellation d origine|geographiques?)\b', libelle):
            continue
        if re.search(r'\b(?:mentions?|superieurs?|crus?|villages|primeur|nouveau)\b', libelle) and 'sans mention' not in libelle:
            continue
        couleurs = set(re.findall(r'\b(rouge|blanc|rose|gris)s?\b', libelle))
        if couleurs and n(couleur) not in couleurs:
            continue
        valeur = _date_marche(ligne)
        if valeur or couleurs:
            (propres if couleurs else communes).append((valeur, ligne))
    choix = propres or communes
    if not choix or any(v != choix[0][0] for v, _ in choix):
        return None, None
    valeur, citation = choix[0]
    if valeur and (primeur or re.search(_PRIMEUR, texte, re.I)):
        valeur['primeur'] = True
    return valeur, citation


def mise_en_marche(texte, couleur, denomination=None):
    return regle_marche(texte, couleur, denomination)[0]


def section_marche(seg):
    """Conserve la disposition consommateur, avant la circulation entre entrepositaires et le lien à l’origine."""
    chapitre = CHAP2.split(seg, 1)[0]
    avant = re.split(r'lien\s+avec\s+(?:la\s+)?zone\s+g[ée]ographique', chapitre, maxsplit=1, flags=re.I)[0]
    ancre = re.search(_DESTINATION, avant, re.I)
    if not ancre:
        return None
    titres = list(re.finditer(r'^\s*\d\s*°[^\n]*Dispositions', avant[:ancre.start()], re.I | re.M))
    debut = titres[-1].start() if titres else max(avant.rfind('\n\n', 0, ancre.start()), 0)
    fin = re.search(r'^\s*(?:(?:[b-d]\s*\)\s*[-–]?\s*)?(?:Date de circulation|Dispositions relatives à la circulation|Période au cours|Les vins peuvent circuler)|X\s*[.\-–]|\d°)',
                    avant[ancre.end():], re.I | re.M)
    brut = avant[debut:ancre.end() + fin.start() if fin else None].strip()
    if len(brut) > 4000:
        return None
    section = dict(brut=brut)
    if re.search(_PRIMEUR, avant, re.I):
        section['primeur'] = True
    return section


def extraire(tx_layout, noms, corrections=None, non_appliquees=None):
    """`corrections` : {champ: [(ancien, nouveau), …]} du registre cahiers_aop/data/corrections_extraction.csv pour ce cahier."""
    corrections = corrections or {}
    # Numéro de page seul avant un saut de page : sinon lu comme une colonne de tableau (butoir de Touraine à 15 hl/ha).
    tx_layout = PIED_DE_PAGE.sub('\n', tx_layout)
    seg, mode = segment(tx_layout, noms)
    if seg is None:
        return dict(segment=mode)
    s = sections(seg)
    out = dict(segment=mode, sections_trouvees=sorted(s))
    if 'couleur' in s:
        out['couleurs_types'] = dict(valeurs=couleurs(s['couleur']), brut=plat(s['couleur'])[:3000])
    if 'aires' not in s and non_appliquees is not None:
        non_appliquees.extend(a for a, _ in corrections.get('aire_geographique', ()))
    if 'aires' in s:
        out['aire_geographique'] = dict(valeurs=aires(s['aires'], corrections.get('aire_geographique', ()), non_appliquees), brut=plat(sous(s['aires'], 1) or s['aires'])[:8000])
    if 'encepagement' in s:
        tpc = ((out.get('couleurs_types') or {}).get('valeurs') or {}).get('types_par_couleur')
        out['encepagement'] = dict(valeurs=encepagement(s['encepagement'], tpc), brut=plat(sous(s['encepagement'], 1) or s['encepagement'])[:6000])
    if 'rendements' in s:
        out['rendements'] = dict(valeurs=rendements(s['rendements']), brut=plat(s['rendements'])[:4000])
    marche = section_marche(seg)
    if marche:
        out['mise_en_marche'] = marche
    out['regles'] = regles(seg)
    out['mentions'] = dict(valeurs=mentions(seg))
    return out


NOMBRE = r'(\d{1,2}(?:\s*[,.]\s*\d)?)\s*(?:%|degr)'
MODES_TAILLE = (('guyot simple', r'guyot\s+simple'), ('guyot double', r'guyot\s+double'), ('cordon de royat', r'cordon\s+de\s+royat'),
                ('cordon bilateral', r'cordon\s+bilat[ée]ral'), ('gobelet', r'gobelet'), ('eventail', r'[ée]ventail'),
                ('taille courte', r'taille\s+courte'), ('taille longue', r'taille\s+longue'), ('cordon', r'\bcordon\b'))


MOIS_LETTRES_VAL = {'six': 6, 'sept': 7, 'huit': 8, 'neuf': 9, 'dix': 10, 'onze': 11, 'douze': 12, 'quinze': 15, 'dix-huit': 18, 'vingt-quatre': 24, 'trente-six': 36}
MOIS_LETTRES = '|'.join(sorted(MOIS_LETTRES_VAL, key=len, reverse=True))


def _nb(texte):
    return float(re.sub(r'\s+', '', texte).replace(',', '.'))


def _contexte(t, m, avant=80, apres=260):
    return t[max(0, m.start() - avant):m.end() + apres].strip()


def regles(seg):
    """Règles de production du chapitre Ier (conduite, maturité, élaboration) : valeurs repérées par règles et contexte brut."""
    ch2 = CHAP2.search(seg)
    t = plat(seg[:ch2.start()] if ch2 else seg)
    k = t
    valeurs, brut = {}, {}

    def garde(cle, m, valeur):
        valeurs[cle] = valeur
        brut[cle] = _contexte(t, m)

    zone_densite = re.search(r'^\s*a\)\s*[-–]?\s*Densité de plantation\b(.*?)(?=^\s*b\)|\Z)', seg, re.I | re.M | re.S)
    seuils = set()
    if zone_densite and re.search(r'\bPour la production de vins?\s+(?:blancs?|rouges?|rosés?)\s*:', zone_densite[1], re.I):
        seuils = {int(re.sub(r'\s+', '', x)) for x in re.findall(
            r'densit[ée]\s+de plantation minimale\s+de\s+(\d[\d\s]{2,6}\d)\s*pieds', zone_densite[1], re.I)}
    m = re.search(r'densit[ée]\s+(?:minimale|minimum)[^.;]{0,120}?(\d[\d\s]{2,6}\d)\s*pieds', k, re.I)
    if m and len(seuils) <= 1:
        garde('densite_min_pieds_ha', m, int(re.sub(r'\s+', '', m[1])))
    m = re.search(r'entre\s+(?:les\s+)?rangs[^.;]{0,60}?(?:inf[ée]rieur(?:e)?\s+ou\s+[ée]gal(?:e)?\s+[àa]|maximum\s+de)\s*(\d[,.]\d{1,2})\s*m', k, re.I)
    if m:
        garde('ecartement_rangs_max_m', m, _nb(m[1]))
    ancre = re.search(r'volumiques?\s+naturels?\s+minimum', k, re.I)
    if ancre:
        zone = k[ancre.start():ancre.start() + 700]
        coupe = re.search(r'enrichissement|rendements?|\bacquis\b|\b[IVX]{1,5}\s*[.\-–]\s*[A-ZÉ]', zone[40:])
        if coupe:
            zone = zone[:40 + coupe.start()]
        nombres = [_nb(x) for x in re.findall(NOMBRE, zone) if 7 <= _nb(x) <= 18]
        if nombres:
            valeurs['degre_naturel_min_pct'] = dict(min=min(nombres), max=max(nombres))
            brut['degre_naturel_min_pct'] = _contexte(k, ancre, 0, 500)
    else:
        m = re.search(r'titre\s+alcoom[ée]trique\s+volumique\s+naturel\s+minimum[^.;]{0,120}?' + NOMBRE, k, re.I)
        if m:
            garde('degre_naturel_min_pct', m, dict(min=_nb(m[1]), max=_nb(m[1])))
    m = re.search(r'(?:vendanges?|r[ée]coltes?)\s+(?:est\s+|sont\s+)?(?:r[ée]alis[ée]e?s?\s+)?manuel(?:le|les|lement)|manuellement|[àa]\s+la\s+main', k, re.I)
    if m:
        garde('vendange_manuelle', m, True)
    modes = [nom for nom, motif in MODES_TAILLE if re.search(motif, k, re.I)]
    if modes:
        m = re.search(r'r[èe]gles\s+de\s+taille', k, re.I)
        valeurs['modes_taille'] = modes
        if m:
            brut['modes_taille'] = _contexte(k, m, 0, 500)
    m = re.search(r'maximum\s+de\s+(\d{1,2})\s+yeux', k, re.I)
    if m:
        garde('yeux_max_par_pied', m, int(m[1]))
    for m in re.finditer(r'irrigation', k, re.I):
        ctx = k[max(0, m.start() - 150):m.end() + 200]
        etat = 'interdite' if re.search(r'interdit', ctx, re.I) else 'autorisee' if re.search(r'autoris', ctx, re.I) else None
        if etat:
            garde('irrigation', m, etat)
            break
    m = re.search(r'enrichissement[^.;]{0,160}?(?:interdit|n\'est pas autoris)', k, re.I)
    if m:
        garde('enrichissement', m, 'interdit')
    elif re.search(r'enrichissement', k, re.I):
        m = re.search(r'enrichissement', k, re.I)
        garde('enrichissement', m, 'encadre')
    m = re.search(r'titre\s+alcoom[ée]trique\s+volumique\s+total[^.;]{0,80}?(\d{1,2}(?:\s*[,.]\s*\d)?)\s*%', k, re.I)
    if m:
        garde('degre_total_max_pct', m, _nb(m[1]))
    sucres = []
    for m in re.finditer(r'sucres?\s+(?:fermentescibles|r[ée]siduels?)', k, re.I):
        zone = k[m.end():m.end() + 260]
        for v in re.finditer(r'(?:inf[ée]rieure?\s+ou\s+[ée]gale?|maximale?\s+de|maximum\s+de)\s*[àa]?\s*(\d{1,3}(?:[,.]\d)?)(?!\d|[,.]\d|\s*(?:[,.]\s*\d+)?\s*%)', zone, re.I):
            if 0.5 <= _nb(v[1]) <= 60:
                sucres.append(_nb(v[1]))
            brut.setdefault('sucres_max_g_l', _contexte(k, m, 0, 300))
    for m in re.finditer(r'teneur\s+maximale\s+en\s+sucres?\s+(?:fermentescibles|r[ée]siduels?)[^:]{0,60}:\s*(?:-\s*)?(\d{1,2}(?:[,.]\d)?)\s*grammes?\s+par\s+litre', k, re.I):
        sucres.append(_nb(m[1]))
        brut.setdefault('sucres_max_g_l', _contexte(k, m, 0, 300))
    if sucres:
        valeurs['sucres_max_g_l'] = dict(min=min(sucres), max=max(sucres))
    ancre = re.search(r'titre\s+alcoom[ée]trique\s+volumique\s+acquis\s+minimum', k, re.I)
    if ancre:
        vals = [_nb(x) for x in re.findall(NOMBRE, k[ancre.end():ancre.end() + 500]) if 7 <= _nb(x) <= 18]
        if vals:
            valeurs['degre_acquis_min_pct'] = dict(min=min(vals), max=max(vals))
            brut['degre_acquis_min_pct'] = _contexte(k, ancre, 0, 400)
    mois, echeances = [], []
    for m in re.finditer(r'[ée]levage[^.;]{0,160}?(\d{1,2}|' + MOIS_LETTRES + r')\s*mois', k, re.I):
        avant = k[max(0, m.start() - 250):m.start()]
        contexte = k[m.start():m.end()]
        # Durées de conservation sur lies (mousseux, méthode ancestrale) et « dont N mois » : sous-durées, pas l'élevage des vins.
        if re.search(r'sur\s+lies|conservation|dont\s+\d', contexte, re.I) or re.search(r'mousseux|p[ée]tillants?|ancestrale|conservation', avant, re.I):
            continue
        if re.search(r'jusqu.au\s+\d', k[m.start():m.end()], re.I):
            continue
        mois.append(int(m[1]) if m[1].isdigit() else MOIS_LETTRES_VAL[m[1].lower()])
        brut.setdefault('elevage_min_mois', _contexte(k, m, 40, 200))
    # Échéance datée (« jusqu'au 31 mars de l'année qui suit la récolte ») : ni convertie en mois, ni lue comme une durée.
    for m in re.finditer(r'[ée]levage[^.;]{0,80}?jusqu.au\s+(\d{1,2}(?:er)?\s+[a-zéû]+)\s+de\s+(?:l.ann[ée]e|la\s+\d[eè]?\w*\s+ann[ée]e)[^.;]{0,60}', k, re.I):
        echeances.append(m[0][m[0].lower().index('jusqu'):])
    if echeances:
        valeurs['elevage_echeance'] = echeances[0]
    if mois:
        valeurs['elevage_min_mois'] = min(mois)
    return dict(valeurs=valeurs, brut=brut)
