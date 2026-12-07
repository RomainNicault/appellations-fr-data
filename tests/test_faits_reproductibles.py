"""Comportements des faits publics (mesures Douanes, dates de reconnaissance), portés de Laureati (VX8).

Les cas viennent de scripts/vins/site/tests/test_site_export.py, retirés de Laureati quand son générateur privé
a cédé la place à ce dépôt : ils s'exécutent ici sur `mesures.mesures` et `dates.determiner`.
"""
import unittest

from cahiers_aop import dates, mesures

URL = 'https://info.agriculture.gouv.fr/document_administratif-abcd/telechargement'


def _apps(jointures):
    return [dict(appellation_id=slug, nom=nom, slug=slug, douanes=codes) for slug, nom, codes in jointures]


def _campagnes(lignes):
    """{année: [(segment, code, libellé, ha, hl)]} → lignes publiques numérotées (numéro, code, libellé, ha, hl)."""
    return {annee: [(i, code, libelle, ha, hl) for i, (_, code, libelle, ha, hl) in enumerate(produits, 1)]
            for annee, produits in lignes.items()}


def _volumes(jointures, lignes):
    par_app, _ = mesures.mesures(_campagnes(lignes), _apps(jointures))
    return {slug: m['volume_moy_hl'] for slug, m in par_app.items() if 'volume_moy_hl' in m}


def _date(texte, nom='Test', sources=('eambrosia', 'bo_agri')):
    """Date attribuée, identique quelle que soit la source du document ; None sinon."""
    resultats = {source: dates.determiner(nom, [(source, URL, texte)]) for source in sources}
    for source, resultat in resultats.items():
        if resultat:
            assert resultat['source_date'] == source and resultat['url_date'] == URL
    valeurs = {r.get('date_decret') for r in resultats.values()}
    assert len(valeurs) == 1, resultats
    return valeurs.pop()


class MesuresDouanesTest(unittest.TestCase):
    def test_jointure_douanes_exclusive(self):
        lignes = {2021: [('AOP', '1B105D', 'Bordeaux blanc', 1, 10),
                         ('AOP', '1B105D2', 'Bordeaux supérieur blanc', 2, 20)]}
        for code in ('105', '1B105D2', '1B105*'):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, r'1B105.*bordeaux.*superieur'):
                _volumes([('bordeaux', 'Bordeaux', [code]), ('superieur', 'Bordeaux supérieur', [code])], lignes)
        for base in ('105', '1B105*'):
            with self.subTest(base=base):
                self.assertEqual(_volumes([('bordeaux', 'Bordeaux', [base]),
                                           ('superieur', 'Bordeaux supérieur', ['1B105D2'])], lignes),
                                 {'bordeaux': 10, 'superieur': 20})

    def test_libelle_et_precision_douanes(self):
        cremant = ('cremant', 'Crémant d’Alsace', ['001'])
        alsace = ('alsace', 'Alsace', ['1B001*'])
        lignes = [('AOP', '1B001M', 'Vin de base Crémant d’Alsace', 2, 20),
                  ('AOP', '1B001S', 'Alsace', 8, 80)]
        for apps, produits, attendu in (
            # Libellé « Alsace » non confirmé pour le Crémant : périmètre incertain, aucune mesure.
            ([cremant], lignes, {}),
            ([alsace, (*cremant[:2], ['1B001M*'])], lignes, {'alsace': 80, 'cremant': 20}),
            ([alsace, (*cremant[:2], ['1B001M*'])],
             [('AOP', '1B001M', 'Alsace', 2, 20), lignes[1]], {'alsace': 80}),
            # Abréviation Douanes « 1C » = premier cru.
            ([('chablis', 'Chablis Premier Cru', ['1B332 01'])],
             [('AOP', '1B332 01', 'Chablis 1C Beauroy', 2, 20)], {'chablis': 20}),
        ):
            with self.subTest(apps=apps, produits=produits):
                self.assertEqual(_volumes(apps, {2021: produits}), attendu)

    def test_mesures_masquees_et_zero_observe(self):
        masque = 'Donnée confidentialisée'
        self.assertIsNone(mesures._valeur(masque, 'classeur', '1B105D'))
        with self.assertRaises(ValueError):
            mesures._valeur('n.c.', 'classeur', '1B105D')
        m = None  # valeur masquée telle que lue par lignes_classeur
        for complet in (False, True):
            with self.subTest(complet=complet):
                lignes = {a: [('AOP', '1B105D', 'Chinon blanc', m, m),
                              ('AOP', '1R105S', 'Chinon rouge', 0, 0),
                              ('AOP', '1S105S', 'Chinon rosé', 3, 20 if a == 2022 else m)]
                          for a in (2021, 2022)}
                if complet:
                    lignes[2023] = [('AOP', '1R105S', 'Chinon rouge', 3, 10)]
                par_app, _ = mesures.mesures(_campagnes(lignes), _apps([('chinon', 'Chinon', ['105'])]))
                item = par_app['chinon']
                # Blanc toujours masqué : aucune valeur, jamais un zéro.
                self.assertNotIn('blanc_hl', item)
                self.assertNotIn('campagnes_blanc', item)
                self.assertEqual(item['rose_hl'], 10.0 if complet else 20.0)
                # Zéro observé : publié comme zéro, pas masqué.
                self.assertEqual(item['rouge_hl'], 3.3 if complet else 0)
                attendues = {'campagnes_rouge': '2021-2022|2022-2023', 'campagnes_rose': '2022-2023'}
                if complet:
                    attendues = {'campagnes_rouge': '2021-2022|2022-2023|2023-2024',
                                 'campagnes_rose': '2022-2023|2023-2024',
                                 'campagnes_effervescent': '2023-2024'}
                self.assertEqual({k: v for k, v in item.items() if k.startswith('campagnes_')}, attendues)
                if complet:
                    # Seule la campagne sans masque porte surface et volume (pas de renormalisation).
                    self.assertEqual((item['surface_moy_ha'], item['volume_moy_hl'], item['effervescent_hl']),
                                     (3, 10, 0))
                    self.assertEqual(item['campagnes'], '2023-2024')
                else:
                    self.assertFalse({'surface_moy_ha', 'volume_moy_hl', 'effervescent_hl', 'campagnes'} & item.keys())

    def test_campagnes_communes_sans_double_compte(self):
        apps = [dict(appellation_id=f'id-{s}', nom=n, slug=s, douanes=[c])
                for s, n, c in (('toul', 'Côtes de Toul', '052'), ('moselle', 'Moselle', '706'))]
        trois = lambda num, nom, a, m=1: [(f'1B{num}S', f'{nom} blanc', a, 10 * a * m), (f'1R{num}S', f'{nom} rouge', a, 20 * a),
                                          (f'1S{num}S', f'{nom} rosé', a, 30 * a)]
        lignes = {
            2021: trois('052', 'Côtes de Toul', 1) + trois('706', 'Moselle', 1)
            + [('AOP', '1B706S01', 'Moselle blanc Pinot Gris', 1, 5)],  # sous-code : double compte possible
            2022: trois('052', 'Côtes de Toul', 2) + [(c, n, None if c.startswith('1B') else ha, hl)
                                                       for c, n, ha, hl in trois('706', 'Moselle', 2)],  # masque
            2023: trois('052', 'Côtes de Toul', 3) + trois('706', 'Moselle', 3),
            2024: trois('052', 'Côtes de Toul', 5) + trois('706', 'Moselle', 5),
        }
        lignes = {a: [('AOP', *l) if len(l) == 4 else l for l in ls] for a, ls in lignes.items()}
        campagnes = _campagnes(lignes)
        resultat = mesures.campagnes_communes(['id-toul', 'id-moselle'], campagnes, apps, exclues=set())
        self.assertEqual(resultat['campagnes'], ['2023-2024', '2024-2025'])
        self.assertEqual(resultat['appellations']['id-moselle'], {
            'surface_ha': 12, 'volumes': {'rouge': 80, 'rose': 120, 'blanc': 40}})
        # Seule, Côtes de Toul garde ses quatre campagnes.
        self.assertEqual(mesures.campagnes_communes(['id-toul'], campagnes, apps, exclues=set())['campagnes'],
                         ['2021-2022', '2022-2023', '2023-2024', '2024-2025'])
        # Effervescent, couleur manquante, aucune campagne commune, inconnue : aucun résultat.
        for annee in (2023, 2024):
            lignes[annee] = [l if l[1] != '1B706S' else ('AOP', '1B706M', 'Moselle blanc', *l[3:]) for l in lignes[annee]]
        self.assertIsNone(mesures.campagnes_communes(['id-toul', 'id-moselle'], _campagnes(lignes), apps, exclues=set()))
        self.assertIsNone(mesures.campagnes_communes(['id-toul', 'inconnue'], campagnes, apps, exclues=set()))
        self.assertIsNone(mesures.campagnes_communes([], campagnes, apps, exclues=set()))
        # Libellé non confirmé : périmètre incertain, aucun résultat.
        incertain = {a: ls + [('AOP', '1B052D', 'Autre blanc', 1, 1)] for a, ls in lignes.items()}
        self.assertIsNone(mesures.campagnes_communes(['id-toul'], _campagnes(incertain), apps, exclues=set()))

    def test_campagnes_communes_lorraine_et_exclusions(self):
        """Données publiées : Côtes de Toul et Moselle, deux campagnes communes ; appellation exclue refusée."""
        import json
        from cahiers_aop import DATA
        apps = {a['slug']: a['appellation_id'] for a in json.loads((DATA / 'appellations.json').read_text(encoding='utf-8'))}
        resultat = mesures.campagnes_communes([apps['cotes-de-toul'], apps['moselle']])
        self.assertEqual(resultat['campagnes'], ['2023-2024', '2024-2025'])
        self.assertEqual(resultat['appellations'][apps['cotes-de-toul']]['surface_ha'], 75.3858)
        self.assertEqual(resultat['appellations'][apps['moselle']]['volumes'],
                         {'rouge': 544.795, 'rose': 116.45, 'blanc': 1252.46})
        listes = json.loads(mesures.EXCLUSIONS.read_text(encoding='utf-8'))
        self.assertIsNone(mesures.campagnes_communes([apps[listes['toute_mesure'][0]]]))
        # Bandol : trois lignes par campagne, dont un rouge « vin apte » ; exclu de la répartition, donc de l'agrégat.
        self.assertIn('bandol', listes['repartition'])
        self.assertIsNone(mesures.campagnes_communes([apps['bandol']]))
        self.assertIsNotNone(mesures.campagnes_communes([apps['bandol']], exclues=set()))


class DatesReconnaissanceTest(unittest.TestCase):
    def test_decret_nomme_dans_sa_phrase(self):
        extrait = 'initialement reconnue par le décret du 31 juillet 1937'
        for nom, attendu in (('Côte-d’Or', '1937-07-31'), ('Autre appellation', None)):
            with self.subTest(nom=nom):
                texte = f'Le nom « Côte d\'Or » figure dans le document. L’AOC « {nom} », {extrait}.'
                self.assertEqual(_date(texte, "COTE D'OR"), attendu)

    def test_reconnaissance_par_decret(self):
        for extrait, attendu in (
            ('initialement reconnue par décret du 29 décembre 1999', '1999-12-29'),
            ('est citée avec « Autre », initialement reconnue par décret du 29 décembre 1999', None),
            ('initialement reconnue par arrêté du 29 décembre 1999', None),
            ('reconnue le 29 décembre 1999', None),
            ('initialement reconnue par décret du 29 décembre 1999 comme VDQS', None),
        ):
            with self.subTest(extrait=extrait):
                self.assertEqual(_date(f'L’AOC « Test », {extrait}.'), attendu)

    def test_dates_de_reconnaissance_concordantes(self):
        initiale = 'initialement reconnue par le décret du 21 février 1959'
        historique = 'Après la reconnaissance de l’AOC « Autre » en 1936, l’AOC « Test » a été reconnue le '
        debut = f'L’appellation d’origine contrôlée « Test », {initiale}'
        for suite, attendu in (
            ('. ' + historique + '21 février 1959.', '1959-02-21'),
            (' pour les vins tranquilles et le décret du 18 février 1938 pour les mousseux.', None),
            ('. ' + historique + '15 juillet 1955.', None),
            ('. ' + historique + '21 mars 1959.', None),
            ('. L’AOC « Autre » est reconnue par décret du 15 juillet 1955.', '1959-02-21'),
            (', modifiée par le décret du 15 juillet 1960.', '1959-02-21'),
            ('. L’AOC Test Villages est reconnue dès 1955.', '1959-02-21'),
            ('. L’AOC Test est reconnue dès 1955.', None),
            (' pour les rouges et en 1960 pour les blancs.', None),
        ):
            with self.subTest(suite=suite):
                self.assertEqual(_date(debut + suite), attendu)
        # Deux documents de la même appellation en désaccord : aucune date.
        self.assertEqual(dates.determiner('Test', [
            ('eambrosia', URL, debut + '.'),
            ('bo_agri', URL, 'L’AOC « Test » est reconnue par décret du 15 juillet 1955.'),
        ]), {})

    def test_decret_annule_limite_ou_contredit_par_l_historique(self):
        debut = 'Seuls peuvent prétendre à l’appellation d’origine contrôlée « Test », '
        autre = ' « Calvi » et « Figari ».'
        for texte, attendu in (
            # Témoins positifs : le même cahier sans défaut garde sa date.
            (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. Historique. '
             'La reconnaissance en appellation d’origine contrôlée intervient en 1972, avec les dénominations :' + autre,
             '1972-12-22'),
            (debut + 'initialement reconnue par le décret du 5 janvier 1944, les vins répondant aux dispositions.',
             '1944-01-05'),
            (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. Les autres dispositions '
             'pour les vins rouges de l’exploitation sont fixées ailleurs.', '1972-12-22'),
            # Reconnaissance de l’appellation entière à une autre date, sujet implicite (Vin de Corse).
            (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. Historique. '
             'La reconnaissance en appellation d’origine contrôlée intervient en 1976, avec les dénominations :' + autre,
             None),
            # Décret limité à un type de vin (Rasteau).
            (debut + 'initialement reconnue par le décret du 5 janvier 1944 pour les vins doux naturels, les vins.', None),
            (debut + 'initialement reconnue par le décret du 5 janvier 1944, uniquement pour le vin doux naturel.', None),
            (debut + 'initialement reconnue par le décret du 5 janvier 1944 pour les mousseux, les vins.', None),
            # Année de la reconnaissance d’un autre type, placée avant le nom (Rasteau, 2010).
            (debut + 'initialement reconnue par le décret du 5 janvier 1944, les vins. Cette réputation se traduit '
             'en 2010 par la reconnaissance des vins rouges en appellation d’origine contrôlée « Test ».', None),
            # Une demande ancienne n’est pas la reconnaissance (Clairette du Languedoc).
            (debut + 'initialement reconnue par le décret du 5 janvier 1944, les vins. Ils sollicitent, dès 1936, '
             'la reconnaissance en appellation d’origine contrôlée « Test », laquelle est obtenue le 5 janvier 1944.',
             '1944-01-05'),
            # Décret annulé ou abrogé.
            (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. Ce décret a été annulé par le '
             'Conseil d’État.', None),
            # Abrogation par l’homologation d’un cahier : la reconnaissance reste acquise (Champagne).
            (debut + 'initialement reconnue par le décret du 22 décembre 1972. Le décret du 22 décembre 1972 est abrogé.',
             '1972-12-22'),
            # Couleurs reconnues plus tard : « AOC dès » la première reconnaissance (Reuilly, Jurançon, Entre-Deux-Mers).
            (debut + 'initialement reconnue par le décret du 9 septembre 1937, les vins. Les producteurs œuvrent pour '
             'des vins rouges et rosés qui seront reconnus en appellation d’origine contrôlée en 1961.', '1937-09-09'),
            (debut + 'initialement reconnue par le décret du 8 décembre 1936, les vins. Le vignoble est reconnu en '
             'appellation d’origine contrôlée pour les vins blancs moelleux en 1936 et pour les vins blancs secs en 1975.',
             '1936-12-08'),
            (debut + 'initialement reconnue par le décret du 31 juillet 1937, les vins. Le décret du 31 juillet 1937 '
             'reconnait l’appellation d’origine contrôlée « Test », pour les vins blancs uniquement.', '1937-07-31'),
            # Incise avant le verbe, date de l'historique différente (Gevrey-Chambertin).
            (debut + 'initialement reconnue par le décret du 11 septembre 1936, les vins. L’appellation d’origine '
             'contrôlée « Test », quant à elle, est reconnue par décret, en 1937.', None),
            # Autre catégorie de produit reconnue à une autre date : pas de date unique.
            (debut + 'initialement reconnue par le décret du 24 décembre 1939, les vins. Les vins mousseux sont reconnus '
             'en appellation d’origine contrôlée en 1946.', None),
            (debut + 'initialement reconnue par le décret du 24 décembre 1939, les vins. L’appellation d’origine '
             'contrôlée « Test » est reconnue uniquement pour les vins mousseux.', None),
            # Témoins : tous les types reconnus à la même date, ou demande ancienne.
            (debut + 'initialement reconnue par le décret du 16 février 1937, les vins. L’appellation d’origine '
             'contrôlée « Test » est reconnue le 16 février 1937, pour les vins blancs et les vins rouges.', '1937-02-16'),
            (debut + 'initialement reconnue par le décret du 28 avril 1948, les vins. En 1935, les producteurs '
             'déposent une demande de reconnaissance en appellation d’origine contrôlée pour les vins rouges.', '1948-04-28'),
            (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. Texte suivant. '
             'Le décret relatif à une autre matière a été abrogé.', '1972-12-22'),
        ):
            with self.subTest(texte=texte):
                self.assertEqual(_date(texte, sources=('eambrosia',)), attendu)

        # Plusieurs cahiers dans un document : une reconnaissance sans nom ne vise pas l’appellation exportée.
        groupe = (debut + 'initialement reconnue par le décret du 22 décembre 1972, les vins. CAHIER DES CHARGES DE '
                  'L’APPELLATION D’ORIGINE CONTRÔLÉE « Autre ». La reconnaissance en appellation d’origine contrôlée '
                  'intervient en 1976.')
        self.assertEqual(_date('CAHIER DES CHARGES DE L’APPELLATION « Test ». ' + groupe, sources=('eambrosia',)),
                         '1972-12-22')


if __name__ == '__main__':
    unittest.main()
