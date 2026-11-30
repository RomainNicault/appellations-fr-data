"""Étendue des aires : distance, diamètre, normalisation des noms."""
import unittest

from cahiers_aop import aires


class AiresTest(unittest.TestCase):
    def test_distance_paris_lyon(self):
        d = aires.distance_km((2.3522, 48.8566), (4.8357, 45.7640))
        self.assertTrue(390 < d < 395)

    def test_diametre_carre(self):
        pts = [(0, 45), (0.1, 45), (0, 45.1), (0.1, 45.1), (0.05, 45.05)]
        self.assertTrue(12 < aires.diametre_km(pts) < 15)

    def test_norm_saint(self):
        self.assertEqual(aires.norm('St-Émilion'), aires.norm('Saint-Émilion'))


if __name__ == '__main__':
    unittest.main()
