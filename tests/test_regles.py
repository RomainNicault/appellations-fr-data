"""Cas témoins de l'extraction des règles de production : extrait de cahier, valeurs attendues."""
import unittest

from cahiers_aop import champs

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
    def test_pommard(self):
        v = champs.regles(CAHIER)['valeurs']
        self.assertEqual(v['densite_min_pieds_ha'], 9000)
        self.assertEqual(v['ecartement_rangs_max_m'], 1.25)
        self.assertEqual(v['yeux_max_par_pied'], 8)
        self.assertEqual(v['irrigation'], 'interdite')
        self.assertEqual(v['degre_naturel_min_pct'], {'min': 10.5, 'max': 11.0})
        self.assertEqual(v['degre_total_max_pct'], 13.5)
        self.assertIn('guyot simple', v['modes_taille'])


if __name__ == '__main__':
    unittest.main()
