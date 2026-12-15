"""Cas témoins de l'extraction des règles de production : extrait de cahier, valeurs attendues."""
import unittest

from cahiers_aop import bo, champs

CAHIER = """CHAPITRE Ier
I. - Nom de l'appellation
VI. - Conduite du vignoble
1°- Modes de conduite
a) - Densité de plantation - Les vignes présentent une densité minimale à la plantation de 9000 pieds par hectare, avec un écartement, entre les rangs, inférieur ou égal à 1,25 mètre
b) - Règles de taille Les vignes sont taillées avec un maximum de 8 yeux francs par pied : soit en taille courte (cordon de Royat) ; soit en taille longue Guyot simple.
d) L'irrigation est interdite.
2°- Maturité du raisin RICHESSE MINIMALE EN SUCRE DES TITRE ALCOOMÉTRIQUE VOLUMIQUE NATUREL MINIMUM AOC « Pommard » 180 10,5 % Vins premier cru 189 11 %
Après enrichissement, les vins ne dépassent pas le titre alcoométrique volumique total de 13, 5 %.
CHAPITRE II
"""


class RegleTest(unittest.TestCase):
    def test_mise_en_marche_par_couleur_et_ambiguite(self):
        debut = 'Les vins sont mis en marché à destination du consommateur à partir du '
        suivant = ' de l’année qui suit celle de la récolte'
        cairanne = ('- Les vins blancs sont mis en marché à destination du consommateur selon les dispositions '
                    'de l’article D. 645-17 du code rural et de la pêche maritime ; - A l’issue de la période '
                    'd’élevage, les vins rouges sont mis en marché à destination du consommateur à partir du '
                    '1er mars' + suivant + '.')
        for nom, texte, couleur, mois in [
            ('Blaye', debut + '1er avril de la deuxième année qui suit celle de la récolte.', 'rouge', 18),
            ('Cadillac', debut + '31 mars' + suivant + '.', 'blanc', 6),
            ('Chablis', 'Les vins sont mis en marché à destination du consommateur selon les dispositions '
             'de l’article D. 645- 17 du code rural et de la pêche maritime.', 'blanc', 2),
            ('Cairanne', cairanne, 'blanc', 2), ('Cairanne', cairanne, 'rouge', 5),
        ]:
            with self.subTest(nom=nom, couleur=couleur):
                valeur = champs.mise_en_marche(texte, couleur)
                self.assertEqual(valeur['regime'], 'general' if mois == 2 else 'cahier')
                self.assertEqual(valeur['mois_apres_recolte'], mois)
                self.assertEqual('echeance' in valeur, mois != 2)
        rouge = 'Les vins rouges sont mis en marché à partir du 31 mars' + suivant + '.'
        self.assertIsNone(champs.mise_en_marche(rouge, 'blanc'))
        self.assertIsNone(champs.mise_en_marche(rouge + ' ' + rouge.replace('31 mars', '1er juin'), 'rouge'))
        self.assertIsNone(champs.mise_en_marche('Élevage jusqu’au 31 mars' + suivant, 'rouge'))
        cru = rouge.replace('rouges', 'rouges premier cru').replace('31 mars', '1er juin')
        self.assertIsNone(champs.mise_en_marche(cru, 'rouge'))
        self.assertEqual(champs.mise_en_marche(cru + ' ' + rouge, 'rouge')['echeance'], '31 mars' + suivant)
        self.assertIsNone(champs.mise_en_marche(rouge, 'rouge', 'Fréjus'))
        self.assertEqual(champs.mise_en_marche(rouge.replace('rouges', 'rouges « Fréjus »'), 'rouge',
                                               'Fréjus')['mois_apres_recolte'], 6)

    def test_marche_mentions_et_circulation(self):
        texte = ('Les vins sont mis en marché selon l’article D. 64517 ; les vins bénéficiant des '
                 'dénominations géographiques « Hautes Côtes de Beaune » sont mis en marché à partir '
                 'du 15 mars de l’année qui suit celle de la récolte.')
        self.assertEqual(champs.mise_en_marche(texte, 'rouge')['regime'], 'general')
        self.assertEqual(champs.mise_en_marche(texte, 'rouge', 'Hautes Côtes de Beaune')['mois_apres_recolte'], 5)
        bandol = 'Les vins rouges sont mis en marché à partir du 1er mai de la 2ème année qui suit celle de la récolte.'
        self.assertEqual(champs.mise_en_marche(bandol, 'rouge')['mois_apres_recolte'], 19)
        primeur = bandol.replace('rouges', 'rouges, à l’exception des vins « nouveau »,')
        self.assertTrue(champs.mise_en_marche(primeur, 'rouge')['primeur'])
        self.assertIsNone(champs.mise_en_marche('Date de mise en marché à destination du consommateur. '
                                               'Les vins circulent le 1er mai de l’année qui suit celle de la récolte.', 'rouge'))

    def test_tableau_cabardes(self):
        texte = """Les vins sont mis en marché à destination du consommateur :
             COULEUR DES VINS                         DATE
                                      Selon les dispositions de l’article D. 64517 du
 Vins rosés
                                      code rural et de la pêche maritime.

                                      A l’issue de la période d’élevage, à partir du 15
 Vins rouges
                                      avril de l’année qui suit celle de la récolte."""
        self.assertEqual(champs.mise_en_marche(texte, 'rose')['regime'], 'general')
        self.assertEqual(champs.mise_en_marche(texte, 'rouge')['mois_apres_recolte'], 6)

    def test_cremant_de_loire_convention_limitee_aux_varietes_adaptation(self):
        txt = ("1°- Encépagement\nLes vins sont issus des cépages et variétés suivants :\n"
               "- cépages blancs : chardonnay B, chenin B, orbois B ;\n"
               "- cépages noirs : cabernet franc N, cabernet-sauvignon N, grolleau N, grolleau gris G, "
               "pineau d’Aunis N, pinot noir N ;\n- variétés d’intérêt à fin d’adaptation : "
               "artaban N, gascon N, gouget N, jacquère B, sacy B, vidoc N, voltis B, sous réserve "
               "de la signature d’une convention conforme à la convention cadre.")
        bloc, = champs.encepagement(txt)
        self.assertEqual({c['nom'] for c in bloc.get('cepages', [])},
                         {'chardonnay', 'chenin', 'orbois', 'cabernet franc', 'cabernet-sauvignon',
                          'grolleau', 'grolleau gris', 'pineau d’aunis', 'pinot noir'})
        self.assertEqual({c['nom'] for c in bloc['sous_convention']},
                         {'artaban', 'gascon', 'gouget', 'jacquère', 'sacy', 'vidoc', 'voltis'})

    def test_alsace_grand_cru_pas_de_densite_unique(self):
        texte = ("VI. - Conduite du vignoble\n1°- Modes de conduite\na) – Densité de plantation\n"
                 "- Pour la production de vin blanc : Les vignes présentent une densité de plantation minimale de 4500 pieds à l'hectare.\n"
                 "Les vignes d'Altenberg de Bergheim présentent une densité de plantation minimale de 5500 pieds à l'hectare.\n"
                 "- Pour la production de vin rouge : Les vignes de Hengst présentent une densité de plantation minimale de 5500 pieds à l'hectare.\n"
                 "Les vignes de Kirchberg de Barr présentent une densité de plantation minimale de 5000 pieds à l'hectare.\n"
                 "- Quel que soit le type de vin : Les vignes ne peuvent présenter un écartement supérieur à 2 mètres.\n"
                 "b) - Règles de taille. La taille est de type Guyot simple.\n"
                 "X. - Lien avec la zone géographique\nLa densité minimum de plantation est de 5500 pieds par hectare.")
        valeurs = champs.regles(texte)['valeurs']
        self.assertNotIn('densite_min_pieds_ha', valeurs)
        self.assertIn('guyot simple', valeurs['modes_taille'])

    def test_chateau_chalon_communes_de_recolte_seulement(self):
        texte = ("1°- Aire géographique\n"
                 "a) - La récolte des raisins, la vinification, l’élaboration et l’élevage des vins ont lieu sur le territoire des "
                 "communes suivantes du département du Jura, sur la base du code officiel géographique de l’année 2025 : "
                 "Château-Chalon, Domblans (uniquement pour la partie correspondant au territoire de l’ancienne "
                 "commune de Domblans), Menétru-le-Vignoble, Nevy-sur-Seille.\n"
                 "b) - La vinification, l’élaboration et l’élevage des vins ont également lieu sur le territoire des communes "
                 "suivantes du département du Jura, sur la base du code officiel géographique de l’année 2025 : Arbois, Poligny.")
        self.assertEqual(champs.aires(texte)['communes'], ['Château-Chalon', 'Domblans', 'Menétru-le-Vignoble', 'Nevy-sur-Seille'])

    def test_section_types_sans_titre_couleur(self):
        for rubrique, attendu in [
            ('II – Types de produit\nL’appellation est réservée aux vins mousseux blancs ou rosés.', {'blanc': ['mousseux'], 'rose': ['mousseux']}),
            ('III – Types de produit\nLes appellations sont réservées aux vins blancs et rouges tranquilles.', {'blanc': ['tranquille'], 'rouge': ['tranquille']}),
        ]:
            with self.subTest(rubrique=rubrique):
                donnees = champs.extraire('CHAPITRE Ier\nI - Nom de l’appellation\nTémoin\n' + rubrique + '\nIV – Aires géographiques\n', ['Témoin'])
                self.assertEqual(donnees.get('couleurs_types', {}).get('valeurs', {}).get('types_par_couleur'), attendu)

    def test_pommard(self):
        v = champs.regles(CAHIER)['valeurs']
        self.assertEqual(v['densite_min_pieds_ha'], 9000)
        self.assertEqual(v['ecartement_rangs_max_m'], 1.25)
        self.assertEqual(v['yeux_max_par_pied'], 8)
        self.assertEqual(v['irrigation'], 'interdite')
        self.assertEqual(v['degre_naturel_min_pct'], {'min': 10.5, 'max': 11.0})
        self.assertEqual(v['degre_total_max_pct'], 13.5)
        self.assertIn('guyot simple', v['modes_taille'])

    def test_sucres_et_degre_acquis(self):
        texte = ("CHAPITRE Ier VII. - Normes Les vins présentent une teneur maximale en sucres fermentescibles (glucose + fructose) de : - 3 grammes par litre ; "
                 "b) - Titre alcoométrique volumique acquis minimum Les vins présentent un titre alcoométrique volumique acquis minimum de : blancs 11 % rouges 10,5 % CHAPITRE II")
        v = champs.regles(texte)['valeurs']
        self.assertEqual(v['sucres_max_g_l'], {'min': 3.0, 'max': 3.0})
        self.assertEqual(v['degre_acquis_min_pct'], {'min': 10.5, 'max': 11.0})

    def test_seuil_de_degre_pas_lu_comme_sucres(self):
        # Bandol : « inférieur ou égal à 14 % » qualifie le degré des rouges, pas la teneur en sucres.
        texte = ("CHAPITRE Ier Les vins présentent une teneur en sucres fermentescibles (glucose et fructose) inférieure ou égale à 3 grammes "
                 "pour les vins dont le titre alcoométrique volumique naturel est inférieur ou égal à 14 %. CHAPITRE II")
        self.assertEqual(champs.regles(texte)['valeurs']['sucres_max_g_l'], {'min': 3.0, 'max': 3.0})

    def test_degre_acquis_hors_degre_naturel(self):
        # Barsac : le titre acquis (12 %) suit le titre naturel (15 %) sans être un minimum naturel.
        texte = ("CHAPITRE Ier b) - Titre alcoométrique volumique naturel minimum. Les vins présentent un titre alcoométrique volumique naturel "
                 "minimum de 15 %. c) - Titre alcoométrique volumique acquis minimum. Les vins présentent un titre alcoométrique volumique "
                 "acquis minimum de 12 %. CHAPITRE II")
        v = champs.regles(texte)['valeurs']
        self.assertEqual(v['degre_naturel_min_pct'], {'min': 15.0, 'max': 15.0})
        self.assertEqual(v['degre_acquis_min_pct'], {'min': 12.0, 'max': 12.0})

    def test_mentions_du_chapitre_premier(self):
        texte = ("CHAPITRE Ier II. - Mentions L'appellation peut être complétée par la mention « vendanges tardives » ou « sélection de grains "
                 "nobles » et par la mention « primeur ». Les vins présentent une couleur allant jusqu'au jaune ambré.\nX. - Lien avec la zone géographique Le nom « Grands Crus » fut obtenu en 1925.\nXI. - Mesures transitoires\nCHAPITRE II\nLa mention « grand cru » n'est pas citée au chapitre Ier.")
        self.assertEqual(champs.mentions(texte), ['primeur', 'vendanges_tardives', 'selection_grains_nobles'])

    def test_numero_de_page_hors_tableau(self):
        texte = "Vins blancs                                     72\n\n                                                      17\n\fPublié au BO\n"
        self.assertNotIn('17', champs.PIED_DE_PAGE.sub('\n', texte))
        self.assertIn('72', champs.PIED_DE_PAGE.sub('\n', texte))

    def test_types_par_couleur(self):
        k = champs.n("L'appellation « Anjou » est réservée aux vins tranquilles blancs et rouges et aux vins mousseux blancs et rosés.")
        self.assertEqual(champs.types_par_couleur(k), {'blanc': ['mousseux', 'tranquille'], 'rose': ['mousseux'], 'rouge': ['tranquille']})
        k = champs.n("L'appellation « Vouvray » est réservée aux vins blancs tranquilles, mousseux et pétillants.")
        self.assertEqual(champs.types_par_couleur(k), {'blanc': ['mousseux', 'petillant', 'tranquille']})
        k = champs.n("« Francs » est réservée aux vins tranquilles rouges, blancs secs et blancs doux dits « liquoreux ».")
        self.assertEqual(champs.types_par_couleur(k), {'blanc': ['doux', 'liquoreux', 'sec', 'tranquille'], 'rouge': ['tranquille']})
        k = champs.n("« Blaye » est réservée aux vins tranquilles rouges et blancs secs ; « Anjou » aux vins blancs et rosés mousseux.")
        self.assertEqual(champs.types_par_couleur(k), {'blanc': ['mousseux', 'sec', 'tranquille'], 'rose': ['mousseux'], 'rouge': ['tranquille']})


class JustesseTest(unittest.TestCase):
    """Défauts relevés à la relecture du 01/12/2026 (30 cahiers) : un cas témoin par cause."""

    def test_copie_du_meme_acte_si_le_document_bo_est_illisible(self):
        from cahiers_aop import exporter

        document = {'via': 'nom', 'bo_uuid': 'cahier', 'recherche': 'Pouilly-Loché',
                    'acte': {'date': '2024-11-18', 'date_source': 'legifrance_ou_objet'}}
        copie = {'bo_uuid': 'cahier', 'date': '2024-11-18', 'sha256': 'empreinte'}
        texte = ('Cahier des charges de l’appellation d’origine protégée « POUILLY-LOCHÉ » '
                 'homologué par l’arrêté du 18 novembre 2024.')
        info = {'sha256': 'empreinte'}
        self.assertTrue(exporter.admettre_copie_bo(document, copie, None, info, texte))
        self.assertFalse(exporter.admettre_copie_bo(document, copie, {'sha256': 'original'}, info, texte))
        self.assertFalse(exporter.admettre_copie_bo(document, dict(copie, date='2011-12-06'), None, info, texte))
        self.assertFalse(exporter.admettre_copie_bo(document, dict(copie, bo_uuid='autre'), None, info, texte))
        self.assertFalse(exporter.admettre_copie_bo(document, copie, None, {'sha256': 'autre'}, texte))
        self.assertFalse(exporter.admettre_copie_bo(dict(document, via='mere'), copie, None, info, texte))
        self.assertFalse(exporter.admettre_copie_bo(document, copie, None, info, texte.replace('LOCHÉ', 'VINZELLES')))
        self.assertFalse(exporter.admettre_copie_bo(document, copie, None, info, texte.replace('2024', '2023')))
        # Nom cité dans le corps sous le titre d'un autre cahier : refusé.
        autre = ('Cahier des charges de l’appellation d’origine protégée « POUILLY-FUISSÉ » homologué par l’arrêté '
                 'du 18 novembre 2024. Communes voisines de Pouilly-Loché.')
        self.assertFalse(exporter.admettre_copie_bo(document, copie, None, info, autre))

    def test_document_bo_non_pdf_reteste_au_rafraichissement(self):
        """Le Word officiel en cache ne fige pas la copie de repli : un PDF republié à la même URL reprend la priorité."""
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest import mock
        url = 'https://info.agriculture.gouv.fr/boagri/document_administratif-x'
        with tempfile.TemporaryDirectory() as d, mock.patch.object(bo, 'CACHE', Path(d)), \
                mock.patch.object(bo.time, 'sleep'), mock.patch.object(bo, 'FRAIS', [True]):
            cache = Path(d) / bo.hashlib.sha256((url + '/telechargement').encode()).hexdigest()[:24]
            cache.write_bytes(b'PK\x03\x04 word')
            appels = []

            def run(cmd, **kw):
                appels.append(cmd[0])
                if cmd[0] == 'curl':
                    return SimpleNamespace(returncode=0, stdout=b'%PDF-1.4 officiel')
                return SimpleNamespace(returncode=0, stdout='Cahier des charges « Pouilly-Loché »'.encode())

            with mock.patch.object(bo.subprocess, 'run', run):
                r = bo.check_pdf({'url': url, 'act_date': None}, 'Pouilly-Loché')
            self.assertEqual(appels.count('curl'), 1)
            self.assertTrue(r['pdf'])
            self.assertTrue(cache.read_bytes().startswith(b'%PDF-'))
            # Échec du nouvel essai : le cache est conservé, sans PDF inventé.
            cache.write_bytes(b'PK\x03\x04 word')
            with mock.patch.object(bo.subprocess, 'run', lambda cmd, **kw: SimpleNamespace(returncode=22, stdout=b'')):
                self.assertFalse(bo.check_pdf({'url': url, 'act_date': None}, 'Pouilly-Loché')['pdf'])
            self.assertEqual(cache.read_bytes(), b'PK\x03\x04 word')
            # Sans rafraîchissement, aucun appel réseau.
            with mock.patch.object(bo, 'FRAIS', [False]), mock.patch.object(bo.subprocess, 'run', run):
                appels.clear()
                bo.check_pdf({'url': url, 'act_date': None}, 'Pouilly-Loché')
            self.assertEqual(appels, [])

    def test_pno_et_entete_residuelle_apres_homologation(self):
        homologation = 'Cahier des charges « Beaumes de Venise »\nHomologué par arrêté du 5 février 2021\nCHAPITRE Ier\n'
        pno = 'Procédure nationale d’opposition suite à l’avis du Comité national\n'
        self.assertFalse(bo.pno_en_tete(homologation + '\f' + pno, '2021-02-05'))
        self.assertTrue(bo.pno_en_tete(pno + homologation, '2021-02-05'))
        self.assertTrue(bo.pno_en_tete(homologation + pno, '2021-02-05'))
        self.assertTrue(bo.pno_en_tete(homologation + '\f' + pno, '2026-02-05'))

    def test_communes_sans_aire_de_proximite(self):
        # Moselle : 18 communes ; les 7 de l'aire de proximité immédiate ne comptent pas.
        txt = ("1. Aire géographique Le périmètre englobe le territoire des communes suivantes : - Dans le département de Meurthe-et-Moselle : Arnaville "
               "- Dans le département de Moselle : Ancy-Dornot, Ars-sur-Moselle, Jussy. 2. Aire parcellaire Les parcelles sont délimitées. "
               "3. Aire de proximité immédiate Le territoire des communes suivantes du département de Moselle : Ay-sur-Moselle, Malling, Marsal.")
        self.assertEqual(champs.aires(txt)['communes'], ['Arnaville', 'Ancy-Dornot', 'Ars-sur-Moselle', 'Jussy'])

    def test_aire_sans_aire_propre_a_une_mention(self):
        # Mâcon : l'aire de la mention « Villages » (b) répète l'aire (a) avec une autre graphie ; elle n'en fait pas partie.
        txt = ("1°- Aire géographique a) - La récolte des raisins, la vinification et l’élaboration des vins ont lieu dans l’aire géographique dont le "
               "périmètre englobe le territoire des communes suivantes de Saône et Loire : Burgy, Chevagny-lès-Chevrières, Viré. "
               "b) - Pour la mention « Villages », la récolte des raisins ont lieu dans le territoire des communes suivantes : "
               "Burgy, Chevagny-les-Chevrières.")
        self.assertEqual(champs.aires(txt)['communes'], ['Burgy', 'Chevagny-lès-Chevrières', 'Viré'])

    def test_commune_a_article_minuscule(self):
        # Saint-Sardos : « le Burgaud » ne doit pas faire rejeter tout le département.
        txt = "1°- Aire géographique Le territoire des communes suivantes : - Département de la Haute-Garonne : Bellesserre, le Burgaud, Lagraulet-Saint-Nicolas ; - Département de Tarn-et-Garonne : Beaupuy, Belbèse."
        self.assertEqual(champs.aires(txt)['n_communes'], 5)

    def test_aire_communes_et_non_territoires_ou_sous_zones(self):
        cas = [
            ('Bellet', 'Les vins sont élaborés sur une partie du territoire de la commune de Nice dans le département des Alpes-Maritimes, au sein des lieudits suivants : « Candau », « Crémat ».', ['Nice']),
            ('Saint-Georges-Saint-Émilion', 'Les vins sont élaborés sur la partie du territoire de la commune de Montagne, dans le département de la Gironde, constituée par les sections cadastrales 410A1, 410A2.', ['Montagne']),
            ('Graves', 'Les vins sont élaborés sur le territoire des communes suivantes : Arbanats, Virelade, et sur une partie du territoire de la commune de Coimères correspondant à la section A du cadastre.', ['Arbanats', 'Virelade', 'Coimères']),
            ('Crémant de Bourgogne', 'a) - Les raisins sont récoltés dans les communes suivantes : - Département de la Côte-d’Or : Arcenant, Beaune. b) - Autres communes pour la vinification : - Département de la Côte-d’Or : Châtillon-sur-Seine. c) - Pour l’application des conditions de production particulières telles que définies aux rubriques VI et VIII, les communes suivantes constituent les Hautes Côtes : - Département de Côte d’Or : Arcenant, Beaune.', ['Arcenant', 'Beaune', 'Châtillon-sur-Seine']),
        ]
        for nom, texte, attendues in cas:
            with self.subTest(nom=nom):
                v = champs.aires('1°- Aire géographique ' + texte)
                self.assertCountEqual(v['communes'], attendues)
                self.assertEqual(v['n_communes'], len(attendues))

    def test_aire_renvoi_et_homonymes(self):
        renvoi = '1°- Aire géographique Les vins sont produits dans les territoires délimités par l’article 17 de la loi du 6 mai 1919. Exceptions : Corfélix, Corrobert.'
        self.assertIsNone(champs.aires(renvoi)['n_communes'])
        texte = ('1°- Aire géographique - Département de l’Aude : Aigues-Vives, Laure-Minervois. '
                 '- Département de l’Hérault : Aigues-Vives, Minerve ; - Communes retenues en partie : Minerve. '
                 'b) - Pour la dénomination géographique complémentaire « Témoin », communes suivantes : Hors-Liste, Hors-Aire.')
        self.assertEqual(champs.aires(texte)['communes'], ['Aigues-Vives', 'Laure-Minervois', 'Aigues-Vives', 'Minerve'])

    def test_aire_denomination_sans_mot_complementaire(self):
        texte = ('1°- Aire géographique a) - Dans le département de la Gironde tel que reconnu par décret : '
                 'Escoussans, Gornac, Targon. b) - Pour la dénomination géographique « Haut-Benauge », '
                 'territoire du département de la Gironde sur la base du code géographique : Escoussans, Gornac, Loupiac.')
        self.assertEqual(champs.aires(texte)['communes'], ['Escoussans', 'Gornac', 'Targon'])

    def test_aire_meme_departement_avec_precisions_distinctes(self):
        texte = ('1°- Aire géographique - Département de la Gironde tel que reconnu par décret : Escoussans, Gornac. '
                 '- Département de la Gironde sur la base du code géographique : Escoussans, Targon.')
        self.assertEqual(champs.aires(texte)['communes'], ['Escoussans', 'Gornac', 'Targon'])

    def test_aire_liste_avec_virgule_manquante_dans_le_cahier(self):
        """Erreur de saisie du cahier : corrigée par le registre cahiers_aop/data/corrections_extraction.csv, jamais par une règle."""
        from cahiers_aop import exporter
        registre = exporter.lire_corrections_extraction()
        cas = [
            ('cotes-de-provence', 'Rousset, Saint-Antonin-sur-Bayon Simiane-Collongue, Le Tholonet',
             ['Rousset', 'Saint-Antonin-sur-Bayon', 'Simiane-Collongue', 'Le Tholonet']),
            ('cremant-de-bourgogne', 'Étrigny, Fleurville Fley, Fontaines', ['Étrigny', 'Fleurville', 'Fley', 'Fontaines']),
        ]
        for slug, liste, attendues in cas:
            with self.subTest(slug=slug):
                texte = '1°- Aire géographique Communes suivantes : ' + liste
                self.assertEqual(len(champs.aires(texte)['communes']), len(attendues) - 1)
                url = next(c['preuve_url'] for c in registre if c['slug'] == slug)
                corr = exporter.corrections_pour(registre, url)['aire_geographique']
                self.assertEqual(champs.aires(texte, corr)['communes'], attendues)
        # Correction liée au document cité, pas au slug : un autre PDF ne la reçoit pas.
        self.assertEqual(exporter.corrections_pour(registre, 'https://autre'), {})
        # Texte absent, répété ou hors de l'aire (sous-zone) : non appliquée et signalée.
        corr = [('Fleurville Fley', 'Fleurville, Fley')]
        for texte in ('1°- Aire géographique Communes suivantes : Étrigny, Fontaines',
                      '1°- Aire géographique Communes suivantes : Fleurville Fley, Fleurville Fley',
                      '1°- Aire géographique Communes suivantes : Étrigny, Fontaines. b) - Pour la dénomination '
                      'géographique complémentaire « X » : Fleurville Fley, Lugny'):
            with self.subTest(texte=texte):
                signal = []
                champs.aires(texte, corr, signal)
                self.assertEqual(signal, ['Fleurville Fley'])

    def test_registre_extraction_embarque_dans_le_paquet(self):
        """Le cycle lance l'exporteur installé : le registre doit voyager avec les données du paquet."""
        from cahiers_aop import DATA, exporter
        self.assertEqual(exporter.CORRECTIONS_EXTRACTION.parent, DATA)
        self.assertTrue(exporter.lire_corrections_extraction())
        with self.assertRaises(OSError):
            exporter.lire_corrections_extraction(DATA / 'absent.csv')

    def test_registre_extraction_exige_une_preuve_contenant_le_texte(self):
        import tempfile
        from pathlib import Path
        from cahiers_aop import exporter
        entete = 'slug,champ,ancien,nouveau,preuve_url,preuve_extrait,date\n'
        for ligne in ('x,aire_geographique,Arbo Arro,"Arbo, Arro",https://bo.example/x,"C, D",2026-12-04\n',
                      'x,aire_geographique,Arbo Arro,"Arbo, Arro",,"Arbo Arro",2026-12-04\n',
                      'x,cepages,Arbo Arro,"Arbo, Arro",https://bo.example/x,"Arbo Arro",2026-12-04\n',
                      'x,aire_geographique,,X,https://bo.example/x,,2026-12-04\n',
                      'x,aire_geographique, ,X,https://bo.example/x, ,2026-12-04\n',
                      'x,aire_geographique,"Arbori, Arro",ArboriArro,https://bo.example/x,"Arbori, Arro",2026-12-04\n',
                      'x,aire_geographique,Arbo Arro,"Arbo, Arros",https://bo.example/x,"Arbo Arro",2026-12-04\n',
                      'x,aire_geographique,A B,"A, B",https://bo.example/x,"A B",2026-12-04\n'):
            with self.subTest(ligne=ligne), tempfile.TemporaryDirectory() as d:
                chemin = Path(d) / 'extraction.csv'
                chemin.write_text(entete + ligne)
                with self.assertRaises(ValueError):
                    exporter.lire_corrections_extraction(chemin)

    def test_aire_entete_et_pied_de_page_intercales(self):
        texte = ('1°- Aire géographique Département de la Corse-du-Sud : Arbellara, Arbori, '
                 'AOC « Vin de Corse » ou « Corse » Arro, Bastelicaccia, Calcatoggio, '
                 'Publié au BO-AGRI le 12 décembre 2019 Casaglione, Casalabriva, '
                 'Publié au BO AGRI du 25/01/24 Cauro.')
        self.assertEqual(champs.aires(texte)['communes'],
                         ['Arbellara', 'Arbori', 'Arro', 'Bastelicaccia', 'Calcatoggio', 'Casaglione', 'Casalabriva', 'Cauro'])

    def test_cepages_prefixes_empiles(self):
        liste = champs.cepages_liste('et les variétés aligoté B, chenin B, des variétés arinarnoa N et Vins rouges et rosés sémillon B, brun argenté N (localement dénommé camarèse N)')
        self.assertEqual([c['nom'] for c in liste], ['aligoté', 'chenin', 'arinarnoa', 'sémillon', 'brun argenté'])

    def test_tableau_couleur_des_vins_lu_par_ligne(self):
        """Cassis : étiquettes de couleur intercalées dans les listes par pdftotext."""
        txt = ("1°- Encépagement Les vins sont issus des cépages suivants : COULEUR DES VINS CEPAGES - cépages principaux : clairette B, "
               "marsanne B ; - cépages accessoires : bourboulenc B (dénommé Vins blancs localement « doucillon blanc »), pascal B. "
               "- cépages principaux: cinsaut N, grenache N ; - cépages accessoires: barbaroux Rs, Vins rosés clairette B, terret noir N. "
               "- cépages principaux: cinsaut N, grenache N ; Vins rouges - cépages accessoires: barbaroux Rs, carignan N et terret noir N. "
               "2°- Règles de proportion à l'exploitation - cépages principaux : cinsaut N.")
        blocs = {b['couleurs'][0]: b for b in champs.encepagement(txt)}
        self.assertEqual(sorted(blocs), ['blanc', 'rose', 'rouge'])
        self.assertEqual([c['nom'] for c in blocs['blanc']['accessoires']], ['bourboulenc', 'pascal'])
        self.assertEqual([c['nom'] for c in blocs['rose']['accessoires']], ['barbaroux', 'clairette', 'terret noir'])
        self.assertEqual([c['nom'] for c in blocs['rouge']['accessoires']], ['barbaroux', 'carignan', 'terret noir'])

    def test_tableau_encepagement_avec_listes_sans_role(self):
        txt = ('1°- Encépagement\nLes vins sont issus des cépages suivants :\nCOULEUR DES VINS                    ENCEPAGEMENT\n\n'
               ' Vins blancs                         Sauvignon B, sauvignon gris G.\n\n'
               '                                     - Cépage principal : cabernet franc N.\n'
               ' Vins rouges                         - Cépages accessoires : gamay N, gamay de Bouze N, gamay de Chaudenay N, merlot N, pinot noir N.\n\n'
               ' Vins rosés                          Cabernet franc N, gamay N, pinot noir N.')
        blocs = {b['couleurs'][0]: b for b in champs.encepagement(txt)}
        self.assertEqual([c['nom'] for c in blocs['blanc']['cepages']], ['sauvignon', 'sauvignon gris'])
        self.assertEqual([c['nom'] for c in blocs['rouge']['principaux']], ['cabernet franc'])
        self.assertEqual([c['nom'] for c in blocs['rose']['cepages']], ['cabernet franc', 'gamay', 'pinot noir'])
        ambigu = champs.plat(txt).replace('- Cépage principal : cabernet franc N.', '- Cépage principal : sauvignon B.')
        for bloc in champs.encepagement(ambigu):
            self.assertFalse(bloc['couleurs'] == ['rouge'] and bloc.get('principaux'), bloc)

        from cahiers_aop import table
        rec = {'encepagement': {'valeurs': champs.encepagement(txt.replace('Sauvignon B, sauvignon gris G.', 'Sauvignon B.'))}}
        self.assertEqual(table.cepages_roles_couleur(rec, 'blanc'), [{'nom': 'sauvignon', 'couleur_baie': 'B', 'role': None}])

    def test_tableau_encepagement_lu_en_colonnes(self):
        """Côtes de Provence : « Vins rouges et rosés » garde ses accessoires blancs ; condition de plantation gardée ;
        section d'une dénomination marquée ; étiquette centrée ou non (Coteaux varois) et lignes collées (Limoux)."""
        g = lambda gauche, droite='': f"{gauche:<40}{droite}"
        cdp = '\n'.join(['1°- Encépagement', 'Les vins sont issus des cépages suivants :', '', g('  APPELLATION', 'ENCEPAGEMENT'),
                         g('  COULEUR DES VINS'), '', '                    AOC « Côtes de Provence »',
                         g('', '- cépages principaux : cinsaut N, grenache N ;'),
                         g('  Vins rouges et rosés', '- cépages accessoires : carignan N, clairette B,'),
                         g('', 'rousseli Rs, vermentino B'),
                         g('', 'Toutefois, les cépages barbaroux Rs et calitor N'),
                         g('', 'sont autorisés en tant que cépages accessoires'),
                         g('', 'pour les parcelles plantées avant le 31 juillet 1994.'),
                         g('', '- cépages principaux : clairette B, vermentino B.'), g('  Vins blancs'), '',
                         '  AOC « Côtes de Provence » suivie de la dénomination géographique complémentaire « Fréjus »', '',
                         g('  Vins rouges', 'grenache N, syrah N.'), '', '2°- Règles de proportion'])
        blocs = champs.encepagement(cdp)
        rr, bl, fr = blocs
        self.assertEqual(rr['couleurs'], ['rouge', 'rose'])
        self.assertEqual([c['nom'] for c in rr['accessoires']], ['carignan', 'clairette', 'rousseli', 'vermentino', 'barbaroux', 'calitor'])
        self.assertEqual([c.get('condition') for c in rr['accessoires']][-2:], ['pour les parcelles plantées avant le 31 juillet 1994'] * 2)
        self.assertEqual((bl['couleurs'], [c['nom'] for c in bl['principaux']]), (['blanc'], ['clairette', 'vermentino']))
        self.assertEqual((fr['denomination'], fr['couleurs']), ('Fréjus', ['rouge']))
        from cahiers_aop import table
        rouge = table.cepages_roles_couleur({'encepagement': {'valeurs': blocs}}, 'rouge')
        self.assertNotIn('syrah', [c['nom'] for c in rouge])  # ligne de Fréjus écartée
        self.assertIn({'nom': 'clairette', 'role': 'accessoire', 'couleur_baie': 'B'}, rouge)

        varois = '\n'.join(['1°- Encépagement', 'Les vins sont issus des cépages suivants :', g('  COULEUR DES VINS', 'CEPAGES'), '',
                            g('', '- cépages principaux : cinsaut N, grenache N ;'), g('  Vins rouges et rosés'),
                            g('', '- cépages accessoires : carignan N, caladoc N'),
                            g('', '- variétés d’intérêt à fin d’adaptation :'), g('', 'vidoc N sous réserve de la'),
                            g('', 'signature d’une convention.'), g('', 'clairette B, ugni'), g('  Vins blancs'), g('', 'blanc B, vermentino B.'),
                            '', g('  Vins mousseux de la', '- cépage principal : mauzac B ;'), g('  mention « blanquette »', '- cépages accessoires : chenin B'),
                            g('  Vins mousseux de la'), g('', 'mauzac B'), g('  mention « méthode ancestrale »'), '', '2°- Règles'])
        # Couleurs des « Vins mousseux » d'après le III (types par couleur).
        rr, bl, bq, ma = champs.encepagement(varois, {'blanc': ['mousseux', 'tranquille'], 'rouge': ['tranquille']})
        self.assertEqual(bq['couleurs'], ['blanc'])
        self.assertEqual([c['nom'] for c in rr['sous_convention']], ['vidoc'])
        self.assertEqual([c['nom'] for c in bl['cepages']], ['clairette', 'ugni blanc', 'vermentino'])
        self.assertEqual(([c['nom'] for c in bq['accessoires']], [c['nom'] for c in ma['cepages']]), (['chenin'], ['mauzac']))

    def test_cepage_sous_convention_dans_une_liste(self):
        """Corbières : « et marselan N (sous réserve … d'une convention …) » n'est pas un cépage accessoire."""
        txt = ("1°- Encépagement Les vins rouges sont issus des cépages suivants : - cépages accessoires : cinsaut N, terret noir N. "
               "et marselan N (sous réserve de la signature entre l'INAO, l'ODG et l'opérateur habilité concerné, d'une convention "
               "conforme à la convention cadre approuvée par le comité national compétent)")
        bloc = champs.encepagement(txt)[0]
        self.assertEqual([c['nom'] for c in bloc['accessoires']], ['cinsaut', 'terret noir'])
        self.assertEqual([c['nom'] for c in bloc['sous_convention']], ['marselan'])

    def test_convention_ne_prend_que_le_cepage_qui_la_precede(self):
        txt = "1°- Encépagement Les vins rouges sont issus des cépages suivants : - cépages accessoires : cinsaut N et marselan N (sous réserve de la signature d'une convention)"
        bloc = champs.encepagement(txt)[0]
        self.assertEqual([c['nom'] for c in bloc['accessoires']], ['cinsaut'])
        self.assertEqual([c['nom'] for c in bloc['sous_convention']], ['marselan'])

    def test_convention_majuscule_et_phrase_non_franchie(self):
        txt = "1°- Encépagement Les vins rouges sont issus des cépages suivants : - cépages accessoires : cinsaut N, Marselan N (sous réserve de la signature d'une convention)"
        self.assertEqual([c['nom'] for c in champs.encepagement(txt)[0]['sous_convention']], ['marselan'])
        txt = ("1°- Encépagement Les vins blancs sont issus des cépages suivants : - cépages accessoires : les variétés chardonnay B, "
               "pinot blanc B. La variété voltis B est admise sous réserve de la signature d'une convention")
        bloc = champs.encepagement(txt)[0]
        self.assertIn('chardonnay', [c['nom'] for c in bloc['accessoires']])
        self.assertNotIn('chardonnay', [c['nom'] for c in bloc.get('sous_convention', [])])

    def test_convention_dernier_nom_sans_code(self):
        """Bordeaux blanc : « et les variétés floréal B, sauvignac B et souvignier gris sous réserve … convention »."""
        txt = ("1°- Encépagement Les vins blancs sont issus des cépages suivants : - cépages principaux : sémillon B ; "
               "- et les variétés floréal B, sauvignac B et souvignier gris sous réserve de la signature d'une convention cadre.")
        bloc = champs.encepagement(txt)[0]
        self.assertEqual([c['nom'] for c in bloc['principaux']], ['sémillon'])
        self.assertEqual([c['nom'] for c in bloc['sous_convention']], ['floréal', 'sauvignac'])

    def test_varietes_sous_convention_sans_deux_points(self):
        """Château-Chalon : « du cépage principal savagnin B et des variétés enfariné N, gringet B, sous réserve … convention »."""
        txt = ("1°- Encépagement Les vins sont issus du cépage principal savagnin B et des variétés enfariné N, gringet B, sous réserve "
               "de la signature entre l'INAO, l'ODG et les opérateurs habilités concernés d'une convention conforme à la convention cadre.")
        bloc = champs.encepagement(txt)[0]
        self.assertEqual([c['nom'] for c in bloc['principaux']], ['savagnin'])
        self.assertEqual([c['nom'] for c in bloc['sous_convention']], ['enfariné', 'gringet'])

    def test_elevage_echeance_datee_et_sous_durees(self):
        v = champs.regles('CHAPITRE Ier Les vins font l’objet d’un élevage au moins jusqu’au 31 mars de l’année qui suit celle de la récolte. CHAPITRE II')['valeurs']
        self.assertNotIn('elevage_min_mois', v)
        self.assertIn('31 mars', v['elevage_echeance'])
        v = champs.regles('CHAPITRE Ier Les vins font l’objet d’un élevage de douze mois minimum. Le délai de conservation en bouteilles sur lies ne peut être inférieur à 9 mois. CHAPITRE II')['valeurs']
        self.assertEqual(v['elevage_min_mois'], 12)


class RendementsTest(unittest.TestCase):
    """Tableaux de rendement : entrées fermées par une ligne vide, deux colonnes, cellule fusionnée ; couleurs d'un libellé."""
    g = staticmethod(lambda libelle, *cols: libelle.ljust(50) + ''.join(str(c).rjust(w) for c, w in cols))

    def test_ligne_vide_ferme_une_entree(self):
        # Coteaux du Layon : chaque libellé commence par « « Coteaux du Layon » » ; le butoir de Chaume (30) n'est pas celui de l'AOC (40).
        s = '\n'.join(['  « Coteaux du Layon »'.ljust(80) + '40', '', '  « Coteaux du Layon » suivie du nom de la',
                       ' ' * 80 + '35', '  commune de provenance des raisins', '', '  « Coteaux du Layon » suivie de la mention',
                       '  « premier cru » « Chaume »'.ljust(80) + '30'])
        self.assertEqual([x['rendement'] for x in champs.table(s)], [40.0, 35.0, 30.0])

    def test_deux_colonnes_et_cellule_fusionnee(self):
        # Languedoc : butoir sur la ligne du libellé, rendement sur la suivante ; Cabrières : un butoir pour rouges et rosés.
        s = '\n'.join(['  DÉNOMINATIONS'.ljust(40) + 'RENDEMENT'.ljust(30) + 'RENDEMENT BUTOIR',
                       '  AOC « Languedoc » - Vins'.ljust(80) + '60', ' ' * 51 + '50', '  rouges',
                       '  Dénomination « Cabrières »'.ljust(51) + '42', '  (Vins rouges)', ' ' * 80 + '50',
                       '  Dénomination « Cabrières »'.ljust(51) + '46', '  (Vins rosés)'])
        t = champs.table(s)
        self.assertEqual([(x['rendement'], x['butoir']) for x in t], [(50.0, 60.0), (42.0, 50.0), (46.0, 50.0)])

    def test_prose_libelle_avec_noms_entre_guillemets(self):
        s = ("1°- Rendement b) - Le rendement visé à l’article D. 645-7 du code rural et de la pêche maritime est fixé, pour les vins "
             "susceptibles de bénéficier des dénominations « Fréjus », « La Londe » et « Notre-Dame des Anges », à 50 hectolitres par hectare.")
        self.assertEqual([x['valeur'] for x in champs.prose(s, False)], [50.0])

    def test_libelle_a_plusieurs_couleurs(self):
        from cahiers_aop import table
        self.assertEqual(table.couleurs_libelle('« Amboise » / Vins blancs, rouges et rosés'), {'blanc', 'rouge', 'rose'})
        self.assertEqual(table.couleurs_libelle('« Rosé de Loire »'), set())
        rd = {'rendements': {'lignes_propres': True, 'valeurs': {'rendement': [{'libelle': '« Amboise » / Vins rouges et rosés', 'hl_ha': 55.0}],
                                                                 'rendement_butoir': [{'libelle': '« Chaume »', 'hl_ha': 30.0}]}}}
        self.assertEqual(table.rendements_couleur(rd, 'rose')[0], {'rendement': 55.0, 'rendement_butoir': None})
        self.assertEqual(table.rendements_couleur(rd, 'rose', une_couleur=True)[0], {'rendement': 55.0, 'rendement_butoir': 30.0})

    def test_contre_exemples_de_revue(self):
        from cahiers_aop import table
        # Ligne vide : pas de butoir partagé entre deux entrées indépendantes.
        h = ' ' * 40 + 'RENDEMENT'.ljust(30) + 'RENDEMENT BUTOIR'
        t = champs.table('\n'.join([h, 'Vins rouges'.ljust(45) + '50', ' ' * 78 + '60', '', 'Vins blancs'.ljust(45) + '70']))
        self.assertEqual([(x['rendement'], x['butoir']) for x in t], [(50.0, 60.0), (70.0, None)])
        # Une ligne rouge ne renseigne pas le rosé.
        rd = {'rendements': {'valeurs': {'rendement': [{'libelle': 'Vins rouges', 'hl_ha': 50},
                                                      {'libelle': 'Vins rosés en 3ème feuille', 'hl_ha': 35}]}}}
        self.assertIsNone(table.rendements_couleur(rd, 'rose')[0]['rendement'])
        # Cahier commun : Cabernet d'Anjou ne prend pas les lignes d'Anjou ; Anjou rosé ne prend pas la ligne mousseux.
        lignes = [('« Anjou » / Vins tranquilles rouges', 60), ('« Anjou » / Vins mousseux blancs et rosés', 67),
                  ('« Cabernet d’Anjou » / Vins tranquilles rosés', 60)]
        rd = {'rendements': {'valeurs': {'rendement': [{'libelle': l, 'hl_ha': v} for l, v in lignes]}}}
        # Côtes de Bordeaux : ligne AOC sans couleur, appellation réservée aux rouges ; le blanc reste vide.
        rdb = {'rendements': {'valeurs': {'rendement_butoir': [{'libelle': 'AOC « Côtes de Bordeaux »', 'hl_ha': 65},
                                                               {'libelle': 'Dénomination « Blaye »', 'hl_ha': 72}]}}}
        args = dict(nom='Côtes de Bordeaux', appellations={champs.n('Blaye'), champs.n('Côtes de Bordeaux')})
        self.assertIsNone(table.rendements_couleur(rdb, 'blanc', **args)[0]['rendement_butoir'])
        noms = {champs.n('Anjou'), champs.n('Cabernet d’Anjou')}
        self.assertIsNone(table.rendements_couleur(rd, 'rouge', nom='Cabernet d’Anjou', appellations=noms)[0]['rendement'])
        self.assertEqual(table.rendements_couleur(rd, 'rose', nom='Cabernet d’Anjou', appellations=noms)[0]['rendement'], 60)
        self.assertIsNone(table.rendements_couleur(rd, 'rose', nom='Anjou', appellations=noms)[0]['rendement'])


if __name__ == '__main__':
    unittest.main()
