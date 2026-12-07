"""Cas témoins des listes incomplètes relevées par la mesure du 2026-12-07 (mesures/2026-12-07/verdicts.json)."""
import unittest

from cahiers_aop import champs, table

CONVENTION = ("sous réserve de la signature entre l’INAO, l’ODG et les opérateurs habilités concernés, d’une convention "
              "conforme à la convention cadre approuvée par le comité national compétent")


class ListesTest(unittest.TestCase):
    def test_cepage_unique_sans_code(self):
        """Crémant d'Alsace rosé : « issus du cépage pinot noir. », sans code de baie."""
        roles = champs.roles_cepages(f"b) - Les vins rosés sont issus du cépage pinot noir. Variétés d’intérêt à fin "
                                     f"d’adaptation {CONVENTION} : Coliris N, Nebbiolo N, Syrah N.")
        self.assertEqual([c['nom'] for c in roles['cepages']], ['pinot noir'])
        self.assertEqual([c['nom'] for c in roles['sous_convention']], ['coliris', 'nebbiolo', 'syrah'])

    def test_convention_annoncee_avant_la_liste(self):
        """Crémant d'Alsace blanc : les variétés sous convention ne rejoignent pas les cépages."""
        roles = champs.roles_cepages(f"a) - Les vins blancs sont issus des cépages suivants : auxerrois B, riesling B. "
                                     f"Variétés d’intérêt à fin d’adaptation {CONVENTION} : Voltis B, Chenin B.")
        self.assertEqual([c['nom'] for c in roles['cepages']], ['auxerrois', 'riesling'])
        self.assertEqual([c['nom'] for c in roles['sous_convention']], ['voltis', 'chenin'])

    def test_vins_doux_naturels_par_mention_de_teinte(self):
        """Rasteau, Maury : « grenat » et « tuilé » sont des vins doux naturels rouges."""
        t = champs.couleurs("L'appellation d'origine contrôlée « Rasteau » est réservée aux vins doux naturels uniquement "
                            "élaborés selon les conditions de production fixées pour le bénéfice des mentions « ambré », "
                            "« blanc », « grenat », « rosé » ou « tuilé », et aux vins tranquilles rouges.")['types_par_couleur']
        self.assertEqual(t['rouge'], ['tranquille', 'vin_doux_naturel'])
        self.assertEqual(t['blanc'], ['vin_doux_naturel'])

    def test_types_limites_a_la_section_couleurs_et_types(self):
        """Moselle : la section III ne cite que « tranquilles » ; `sec` lu ailleurs n'est pas un type (contrat)."""
        t = champs.couleurs("L’appellation d’origine contrôlée « Moselle » est réservée aux vins tranquilles blancs, "
                            "rouges et rosés.")['types_par_couleur']
        self.assertEqual(t, {'blanc': ['tranquille'], 'rose': ['tranquille'], 'rouge': ['tranquille']})

    def test_densite_propre_a_une_couleur_non_generalisee(self):
        """Alsace Grand Cru : « Pour la production de vin blanc … densité de plantation minimale de 4500 » n'est pas
        un seuil commun aux rouges (contre-revue #12) ; ce libellé n'est pas lu comme règle d'appellation."""
        v = champs.regles("Pour la production de vin blanc, les vignes présentent une densité de plantation minimale de "
                          "4500 pieds à l'hectare.")['valeurs']
        self.assertNotIn('densite_min_pieds_ha', v)

    def test_lectures_elevage_sans_echeance_ni_sous_duree(self):
        """Côtes du Jura : « jusqu’au 15 novembre … dont 18 mois au moins sous bois » n'est pas une durée d'élevage."""
        lecture = {'sha256': 'x', 'valeurs': {'elevage_min_mois': [
            {'valeur': 18.0, 'citation': 'élevage au moins jusqu’au 15 novembre de la 3ème année dont 18 mois au moins sous bois.'},
            {'valeur': 60.0, 'citation': 'dont 60 mois au moins sous voile'},
            {'valeur': 9.0, 'citation': 'La durée de conservation en bouteilles sur lies est supérieure à 9 mois.'},
            {'valeur': 12.0, 'citation': 'Les vins font l’objet d’un élevage de 12 mois minimum.'}]}}
        lu = table.valeurs_lues(lecture, {'pdf': {'sha256': 'x'}})
        self.assertEqual([v['valeur'] for v in lu['elevage_min_mois']], [12.0])

    def test_graphies_doubles(self):
        """Côtes de Provence, Touraine : une seule graphie par cépage, accents et tirets gardés."""
        champs_ = {'encepagement': {'valeurs': [{'couleurs': ['blanc'],
                                                 'principaux': [{'nom': 'semillon', 'couleur_baie': 'B'}, {'nom': 'cot', 'couleur_baie': 'N'}],
                                                 'accessoires': [{'nom': 'sémillon', 'couleur_baie': 'B'}, {'nom': 'côt', 'couleur_baie': 'N'},
                                                                 {'nom': 'cabernet sauvignon', 'couleur_baie': 'N'},
                                                                 {'nom': 'cabernet-sauvignon', 'couleur_baie': 'N'}]}]}}
        self.assertEqual(table.cepages_couleur(champs_, 'blanc'), ['cabernet-sauvignon', 'côt', 'sémillon'])


if __name__ == '__main__':
    unittest.main()
