"""Cas témoin du contrôle eAmbrosia : lecture d'un document unique et comparaison à la table."""
import unittest

from cahiers_aop import eambrosia

DOCUMENT = """2.   DOCUMENT UNIQUE
 2.4.    Description du ou des vins
         Les vins présentent un TAV naturel minimum de 11 %.
         Les vignes présentent une densité minimale à la plantation de 4000 pieds à l’hectare.
       2.5.2. Rendements maximaux
            1.          Béarn - Vins rouges, rosés et blancs
            60 hectolitre par hectare
2.6.   Zone géographique délimitée
2.7.   Principale(s) variété(s) à raisins de cuve
       Cabernet franc N
       Syrah N - Shiraz
2.8.   Lien avec la zone géographique
"""


class EambrosiaTest(unittest.TestCase):
    def test_lecture_et_comparaison(self):
        du = eambrosia.lire_document_unique(DOCUMENT)
        self.assertEqual(du, dict(rendements=[60.0], densite=4000, tav_min=11.0, cepages=['cabernet franc', 'syrah']))
        table = [dict(cahier_date_acte='2024-01-01', rendement_butoir_hl_ha='60.0', densite_min_pieds_ha='4000', degre_naturel_min_pct='11.0',
                      cepages='["cabernet franc"]')]
        accords = {x['champ']: x['accord'] for x in eambrosia.comparer(table, du)}
        self.assertEqual(accords, {'rendement_butoir_hl_ha': 1, 'densite_min_pieds_ha': 1, 'degre_naturel_min_pct': 1,
                                   'cepages_principaux_absents_de_la_table': 0})


if __name__ == '__main__':
    unittest.main()
