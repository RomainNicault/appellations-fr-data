"""Cas témoins de la table appellation × couleur : cépages d'un cahier monocépage."""
import unittest
from pathlib import Path

from cahiers_aop import table


class CepagesTest(unittest.TestCase):
    def test_lecture_sur_autre_pdf_ignoree(self):
        lecture = {'sha256': 'a', 'valeurs': {'sucres_max_g_l': [{'valeur': 3.0, 'citation': '3 grammes'}]}}
        self.assertEqual(table.valeurs_lues(lecture, {'pdf': {'sha256': 'a'}}), lecture['valeurs'])
        self.assertEqual(table.valeurs_lues(lecture, {'pdf': {'sha256': 'b'}}), {})
        self.assertEqual(table.valeurs_lues(lecture, {}), {})

    def test_aire_mere_ecartee_si_le_cahier_liste_ses_communes(self):
        # Montpeyroux : 4 communes au cahier ; l'aire du Languedoc (530 communes, 4 départements, 206 km) n'est pas la sienne.
        languedoc = {'communes': 530, 'departements': 4, 'diametre_km': 206.0}
        self.assertEqual(table.aire_propre(languedoc, 'mere', 4), (None, None))
        self.assertEqual(table.aire_propre(languedoc, 'nom', 4), (languedoc, 'nom'))
        corse = {'communes': 182, 'departements': 2, 'diametre_km': 175.2}
        self.assertEqual(table.aire_propre(corse, 'mere', 184), (corse, 'mere'))  # même aire, écart de graphie
        self.assertEqual(table.aire_propre(corse, 'mere', None), (corse, 'mere'))

    def test_denomination_au_tableau_de_la_mere(self):
        # Côtes de Provence : « Cru Sainte-Victoire » n'a que rouges et rosés, avec ses propres cépages.
        cep = lambda *noms: [{'nom': x, 'couleur_baie': 'N'} for x in noms]
        champs = {'encepagement': {'valeurs': [
            {'couleurs': ['rouge', 'rose'], 'principaux': cep('cinsaut', 'tibouren')},
            {'couleurs': ['rouge', 'rose'], 'principaux': cep('cinsaut', 'syrah'), 'denomination': 'Cru Sainte-Victoire'},
            {'couleurs': ['rouge'], 'principaux': cep('grenache'), 'denomination': 'Fréjus'}]}}
        blocs = table.blocs_de_la_denomination(champs, 'Côtes de Provence Ste-Victoire', 'Côtes de Provence')
        self.assertEqual([b['denomination'] for b in blocs], ['Cru Sainte-Victoire'])
        self.assertEqual(table.blocs_de_la_denomination(champs, 'Côtes de Provence La Londe', 'Côtes de Provence'), [])

    def test_monocepage_sans_couleur_de_bloc(self):
        champs = {'encepagement': {'valeurs': [{'contexte': 'Les vins sont issus exclusivement du cépage chardonnay B.',
                                                'couleurs': [], 'cepages': [{'nom': 'chardonnay', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'blanc'), ['chardonnay'])
        self.assertEqual(table.cepages_roles_couleur(champs, 'blanc'), [{'nom': 'chardonnay', 'role': 'unique', 'couleur_baie': 'B'}])

    def test_bloc_par_couleur(self):
        champs = {'encepagement': {'valeurs': [
            {'contexte': 'rouges', 'couleurs': ['rouge'], 'principaux': [{'nom': 'syrah', 'couleur_baie': 'N'}]},
            {'contexte': 'blancs', 'couleurs': ['blanc'], 'principaux': [{'nom': 'viognier', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'rouge'), ['syrah'])

    def test_mesures_douanes_par_couleur(self):
        produits = {'1R411': {'2023': [100.0, 3000.0], '2024': [120.0, 3600.0]}, '1R412': {'2024': [10.0, 200.0]}, '1B300': {'2024': [5.0, 150.0]}}
        codes = {'215': {'1R411': 'base', '1R412': 'denomination', '1B300': 'base'}}
        m = table.mesures_douanes('215', 'rouge', codes, produits)
        self.assertEqual(m['campagnes'], '2023|2024')
        self.assertEqual(m['surface'], 115.0)
        self.assertEqual(table.mesures_douanes('215', 'gris', codes, produits), None)

    def test_filtre_par_couleur_de_baie_si_couleurs_melees(self):
        champs = {'encepagement': {'valeurs': [{'contexte': 'x', 'couleurs': [], 'couleurs_melees': True, 'cepages': [
            {'nom': 'niellucio', 'couleur_baie': 'N'}, {'nom': 'vermentino', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'rouge'), ['niellucio'])
        self.assertEqual(table.cepages_couleur(champs, 'blanc'), ['vermentino'])

    def test_bloc_filtre_sans_role_ni_unique(self):
        """Rosette rosé (couleur absente du cahier) : appartenance déduite de la baie, aucun rôle affirmé."""
        champs = {'encepagement': {'valeurs': [{'contexte': 'x', 'couleurs': [], 'cepages': [
            {'nom': 'sauvignon gris', 'couleur_baie': 'G'}, {'nom': 'semillon', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_roles_couleur(champs, 'rose', au_cahier=False),
                         [{'nom': 'sauvignon gris', 'role': None, 'couleur_baie': 'G'}])
        melees = {'encepagement': {'valeurs': [{'contexte': 'x', 'couleurs': [], 'couleurs_melees': True,
                                                'principaux': [{'nom': 'cabernet franc', 'couleur_baie': 'N'}]}]}}
        self.assertEqual(table.cepages_roles_couleur(melees, 'rose'), [{'nom': 'cabernet franc', 'role': None, 'couleur_baie': 'N'}])

    def test_titulaire_des_mesures_douanes(self):
        """Une dénomination qui partage l'identifiant SIQO de sa mère ne reçoit pas les mesures de toute l'appellation."""
        fiches = {'cotes-de-provence': {'nom': 'Côtes de Provence', 'siqo': {'id_appellation': '297', 'appellation': 'Côtes de Provence'}},
                  'cotes-de-provence-la-londe': {'nom': 'Côtes de Provence La Londe', 'siqo': {'id_appellation': '297', 'appellation': 'Côtes de Provence'}},
                  'vin-de-savoie': {'nom': 'Vin de Savoie', 'siqo': {'id_appellation': '235', 'appellation': 'Vin de Savoie ou Savoie'}},
                  'vin-de-savoie-arbin': {'nom': 'Vin de Savoie Arbin', 'siqo': {'id_appellation': '235', 'appellation': 'Vin de Savoie ou Savoie'}},
                  'sancerre': {'nom': 'Sancerre', 'siqo': {'id_appellation': '12', 'appellation': 'Sancerre'}}}
        self.assertEqual(table.titulaires_siqo(fiches), {'cotes-de-provence', 'vin-de-savoie', 'sancerre'})
        fiches['vin-de-savoie']['nom'] = 'Savoie'
        self.assertEqual(table.titulaires_siqo(fiches), {'cotes-de-provence', 'vin-de-savoie', 'sancerre'})
        fiches['cotes-de-provence']['nom'] = 'Provence'
        with self.assertRaises(ValueError):
            table.titulaires_siqo(fiches)

    def test_liste_sans_couleur_vaut_pour_toutes(self):
        """Champagne : « Les vins sont issus des cépages suivants » ; le pinot noir entre dans le blanc."""
        champs = {'encepagement': {'valeurs': [{'contexte': 'x', 'couleurs': [],
                                                'principaux': [{'nom': 'chardonnay', 'couleur_baie': 'B'}, {'nom': 'pinot noir', 'couleur_baie': 'N'}],
                                                'sous_convention': [{'nom': 'voltis', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'blanc'), ['chardonnay', 'pinot noir'])
        self.assertEqual(table.cepages_roles_couleur(champs, 'blanc'), [
            {'nom': 'chardonnay', 'role': 'principal', 'couleur_baie': 'B'},
            {'nom': 'pinot noir', 'role': 'principal', 'couleur_baie': 'N'},
            {'nom': 'voltis', 'role': 'sous_convention', 'couleur_baie': 'B'}])
        self.assertEqual(table.cepages_couleur(champs, 'rouge', au_cahier=False), ['pinot noir'])

    def test_correction_sans_preuve_refusee(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'c.csv'
            f.write_text('slug,couleur,champ,valeur,preuve_url,preuve_extrait,date\npommard,,densite_min_pieds_ha,9000,,,2026-01-01\n')
            with self.assertRaises(ValueError):
                table.lire_corrections(f)

    def test_correction_appliquee_et_tracee(self):
        lignes = [{'slug': 'pommard', 'couleur': 'rouge', 'densite_min_pieds_ha': '8000', 'qualite': '{}'}]
        corr = [{'slug': 'pommard', 'couleur': '', 'champ': 'densite_min_pieds_ha', 'valeur': '9000'}]
        out, inutiles = table.appliquer_corrections(lignes, corr)
        self.assertEqual(out[0]['densite_min_pieds_ha'], 9000)
        self.assertIn('densite_min_pieds_ha', out[0]['qualite'])
        self.assertEqual(inutiles, [])


class RendementBaseTest(unittest.TestCase):
    def test_valeur_de_base_et_ambiguite(self):
        cas = [
            ('rouge', [('AOC « Aloxe-Corton » / Vins rouges', 50), ('Vins susceptibles de bénéficier de la mention « premier cru » / Vins rouges', 48)], 50),
            ('blanc', [('Appellations visées à l’article I / Vins blancs', 50), ('Appellations complétées par la mention « vendanges tardives » / Vins blancs', 45), ('mention « sélection de grains nobles » / Vins blancs', 40)], 50),
            ('rose', [('Vins tranquilles rosés', 60), ('Vins tranquilles rosés', 60), ('Vins mousseux rosés', 67)], 60),
            ('rouge', [('Vins rouges secteur nord', 50), ('Vins rouges secteur sud', 48)], None),
        ]
        for couleur, paires, attendu in cas:
            with self.subTest(paires=paires):
                lignes = [dict(libelle=libelle, hl_ha=valeur) for libelle, valeur in paires]
                champs = {'portee': 'appellation', 'rendements': {'valeurs': {'rendement': lignes, 'rendement_butoir': lignes}}}
                rend, _ = table.rendements_couleur(champs, couleur)
                self.assertEqual(rend['rendement'], attendu)
                self.assertEqual(rend['rendement_butoir'], attendu)

    def test_denomination_ne_profite_pas_de_la_nouvelle_regle(self):
        lignes = [dict(libelle='Vins blancs', hl_ha=60), dict(libelle='Vins blancs', hl_ha=60)]
        champs = {'portee': 'appellation_mere', 'rendements': {'lignes_propres': True, 'valeurs': {'rendement': lignes}}}
        self.assertIsNone(table.rendements_couleur(champs, 'blanc')[0]['rendement'])


class PorteeMereTest(unittest.TestCase):
    def test_rendements_non_attribues_a_une_denomination(self):
        from cahiers_aop import exporter

        brut = 'AOC Languedoc (Vins blancs) 60'
        valeurs = {'rendement': [{'libelle': 'AOC Languedoc (Vins blancs)', 'hl_ha': 60.0}]}
        for via, attendu in [('mere', None), ('nom', 60.0)]:
            with self.subTest(via=via):
                champs = {'rendements': {'brut': brut, 'valeurs': valeurs}}
                exporter.appliquer_portee(champs, {'via': via, 'recherche': 'Languedoc'}, 'Saint-Christol')
                rend, detail = table.rendements_couleur(champs, 'blanc')
                self.assertEqual(rend['rendement'], attendu)
                self.assertEqual(detail, valeurs if attendu else {})
                self.assertEqual(champs['rendements']['brut'], brut)

    def test_rendements_propres_a_la_denomination_gardes(self):
        from cahiers_aop import exporter
        valeurs = {'rendement': [
            {'libelle': 'APPELLATION D’ORIGINE CONTRÔLÉE, / Vins blancs', 'hl_ha': 71.0},
            {'libelle': 'Dénominations géographiques complémentaires « Chautagne », « Chignin », « Jongieux » / Vins blancs', 'hl_ha': 68.0},
            {'libelle': 'Dénomination géographique complémentaire « Chignin-Bergeron»', 'hl_ha': 67.0}],
            'rendement_butoir': [{'libelle': 'Dénomination géographique complémentaire «Chignin-Bergeron»', 'hl_ha': 72.0}]}
        # Chignin-Bergeron : ligne propre sans couleur, gardée au détail, sans colonne chiffrée (couleurs de la mère).
        cas = [('Vin de Savoie Chignin-Bergeron', (None, None), [67.0]), ('Vin de Savoie Chignin', (68.0, None), [68.0])]
        for nom, (rend, butoir), detail in cas:
            with self.subTest(nom=nom):
                champs = {'rendements': {'brut': 'x', 'valeurs': valeurs}}
                exporter.appliquer_portee(champs, {'via': 'mere', 'recherche': 'Vin de Savoie'}, nom)
                for couleur in ('blanc', 'rouge', 'rose'):
                    r, rd = table.rendements_couleur(champs, couleur)
                    attendu = (rend, butoir) if couleur == 'blanc' else (None, None)
                    self.assertEqual((r['rendement'], r['rendement_butoir']), attendu)
                    self.assertEqual([x['hl_ha'] for x in rd['rendement']], detail)
        # Ligne unique d'une couleur nommée : pas reportée sur les autres couleurs d'une dénomination.
        blancs = {'rendement': [{'libelle': 'AOC « Beaujolais » suivie de la mention « Villages » / Vins blancs', 'hl_ha': 66.0}]}
        champs = {'rendements': {'brut': 'x', 'valeurs': blancs}}
        exporter.appliquer_portee(champs, {'via': 'mere', 'recherche': 'Beaujolais'}, 'Beaujolais-Villages')
        self.assertEqual(table.rendements_couleur(champs, 'blanc')[0]['rendement'], 66.0)
        self.assertIsNone(table.rendements_couleur(champs, 'rouge')[0]['rendement'])
        # Lignes de tableau fusionnées (Coteaux du Layon Chaume) : aucune valeur attribuée.
        fusion = {'rendement': [{'libelle': '« Coteaux du Layon » « Coteaux du Layon » suivie de la mention « premier cru » '
                                            'complétée de la dénomination géographique complémentaire « Chaume »', 'hl_ha': 35.0}]}
        champs = {'rendements': {'brut': 'x', 'valeurs': fusion}}
        exporter.appliquer_portee(champs, {'via': 'mere', 'recherche': 'Coteaux du Layon'}, 'Coteaux du Layon Chaume')
        self.assertEqual(champs['rendements']['valeurs'], {})

    def test_entete_d_exclusion_sur_deux_lignes_et_alinea_apres_tableau(self):
        """Bourgogne, VIII 1° : « à l'exception des / dénominations … « Tonnerre » » reste un en-tête d'exclusion ;
        l'alinéa b) qui suit le tableau ne se colle pas à la dernière ligne."""
        from cahiers_aop import champs, exporter
        section = '\n'.join([
            'a) - Le rendement visé à l’article D. 645-7 du code rural et de la pêche maritime est fixé à :',
            '                                             AOC « Bourgogne »',
            '  Vins blancs                                                                    68',
            '  Vins rouges et rosés                                                 60',
            '   AOC « Bourgogne » suivie par une dénomination géographique complémentaire, à l’exception des',
            '     dénominations géographiques complémentaires « Hautes Côtes de Beaune », « Hautes Côtes de',
            '                                     Nuits » et « Tonnerre »',
            '  Vins blancs                                                                    66',
            '  Vins rouges et rosés                                                           58',
            '    Dénominations géographiques complémentaires « Hautes Côtes de Beaune » et « Hautes Côtes de',
            '                                            Nuits »',
            '  Vins blancs                                                                    66',
            '  Vins rouges et rosés                                                           60',
            '                          Dénomination géographique complémentaire « Tonnerre »',
            '  Vins blancs                                                                    63',
            '',
            'b) - Pour les vignes présentant une densité de plantation inférieure à 5000 pieds par hectare, dans le vignoble',
            'délimité de l’appellation d’origine contrôlée « Bourgogne » suivie des dénominations géographiques',
            'complémentaires « Hautes Côtes de Beaune » et « Hautes Côtes de Nuits » (vignes dites « larges »), affecté de 0,90.'])
        lignes = [dict(libelle=x['libelle'], hl_ha=x['rendement']) for x in champs.table(section)]
        self.assertTrue(any('exception' in x['libelle'] and 'Tonnerre' in x['libelle'] for x in lignes))
        self.assertFalse(any('vignes dites' in x['libelle'] for x in lignes))
        attendu = {'Bourgogne Tonnerre': {'blanc': 63.0, 'rouge': None},
                   'Bourgogne Hautes Côtes de Beaune': {'blanc': 66.0, 'rouge': 60.0}}
        for nom, valeurs in attendu.items():
            champs_ = {'rendements': {'brut': 'x', 'valeurs': {'rendement': lignes}}}
            exporter.appliquer_portee(champs_, {'via': 'mere', 'recherche': 'Bourgogne'}, nom)
            for couleur, valeur in valeurs.items():
                with self.subTest(nom=nom, couleur=couleur):
                    self.assertEqual(table.rendements_couleur(champs_, couleur)[0]['rendement'], valeur)

    def test_denomination_sans_champs_de_la_mere(self):
        ligne = {'_portee': 'appellation_mere', 'cepages': '["syrah"]', 'n_communes': 530, 'degre_naturel_min_pct': 9.0, 'irrigation': 'interdite',
                 'qualite': '{}'}
        out = table.omettre_portee_mere(ligne)
        self.assertIsNone(out['n_communes'])
        self.assertIsNone(out['cepages'])
        self.assertEqual(out['irrigation'], 'interdite')
        self.assertIn('n_communes', __import__('json').loads(out['qualite'])['omis_portee_mere'])

    def test_appellation_propre_inchangee(self):
        ligne = {'_portee': 'appellation', 'n_communes': 18, 'qualite': '{}'}
        self.assertEqual(table.omettre_portee_mere(dict(ligne))['n_communes'], 18)


if __name__ == '__main__':
    unittest.main()
