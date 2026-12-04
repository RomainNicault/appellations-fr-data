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

    def test_commune_a_article_minuscule(self):
        # Saint-Sardos : « le Burgaud » ne doit pas faire rejeter tout le département.
        txt = "1°- Aire géographique Le territoire des communes suivantes : - Département de la Haute-Garonne : Bellesserre, le Burgaud, Lagraulet-Saint-Nicolas ; - Département de Tarn-et-Garonne : Beaupuy, Belbèse."
        self.assertEqual(champs.aires(txt)['n_communes'], 5)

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


if __name__ == '__main__':
    unittest.main()
