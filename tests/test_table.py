"""Cas témoins de la table appellation × couleur : cépages d'un cahier monocépage."""
import unittest

from cahiers_aop import table


class CepagesTest(unittest.TestCase):
    def test_monocepage_sans_couleur_de_bloc(self):
        champs = {'encepagement': {'valeurs': [{'contexte': 'Les vins sont issus exclusivement du cépage chardonnay B.',
                                                'couleurs': [], 'cepages': [{'nom': 'chardonnay', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'blanc'), ['chardonnay'])

    def test_bloc_par_couleur(self):
        champs = {'encepagement': {'valeurs': [
            {'contexte': 'rouges', 'couleurs': ['rouge'], 'principaux': [{'nom': 'syrah', 'couleur_baie': 'N'}]},
            {'contexte': 'blancs', 'couleurs': ['blanc'], 'principaux': [{'nom': 'viognier', 'couleur_baie': 'B'}]}]}}
        self.assertEqual(table.cepages_couleur(champs, 'rouge'), ['syrah'])


if __name__ == '__main__':
    unittest.main()
