"""La date de création n’est ni celle d’un autre cru, ni celle de l’homologation."""
import unittest

from cahiers_aop import dates


class DatesTest(unittest.TestCase):
    def test_date_preuve_attribuee_et_concordante(self):
        texte = ('Peuvent prétendre à l’appellation d’origine contrôlée « Beaune », '
                 'initialement reconnue par le décret du 11 septembre 1936. '
                 'Le cahier des charges a été homologué par arrêté du 6 juin 2024.')
        self.assertEqual(dates.determiner('Beaune', [('bo_agri', 'url', texte)]), {
            'date_decret': '1936-09-11', 'source_date': 'bo_agri', 'url_date': 'url',
        })
        self.assertEqual(dates.determiner('Pommard', [('bo_agri', 'url', texte)]), {})
        self.assertEqual(dates.determiner('Beaune', [
            ('bo_agri', 'url', texte),
            ('eambrosia', 'autre', texte.replace('1936', '1937')),
        ]), {})

    def test_date_limitee_a_un_type_non_attribuee(self):
        texte = ('L’appellation d’origine contrôlée « Témoin » est reconnue par le décret '
                 'du 11 septembre 1936 uniquement pour les vins mousseux.')
        self.assertEqual(dates.determiner('Témoin', [('bo_agri', 'url', texte)]), {})
