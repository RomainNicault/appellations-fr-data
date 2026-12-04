"""La date de création n’est ni celle d’un autre cru, ni celle de l’homologation."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cahiers_aop import dates, dates_cli


class DatesTest(unittest.TestCase):
    def test_registre_bo_exclut_les_projets_et_rapporte_les_absences(self):
        prefixe = 'https://info.agriculture.gouv.fr/boagri/document_administratif-'
        u1 = '1' * 8 + '-1111-1111-1111-' + '1' * 12
        u2, u3 = u1.replace('1', '2'), u1.replace('1', '3')
        r1 = {'slug': 'temoin', 'retenu': {'url': prefixe + u1}, 'controle_pdf': {'pno_en_tete': True}}
        r2 = {'slug': 'temoin', 'retenu': {'url': prefixe + u2}, 'autres': [{'url': prefixe + u3}, {'url': prefixe + u2}]}
        with TemporaryDirectory() as tmp:
            racine = Path(tmp)
            (racine / f'{u1}.bin').write_bytes(b'%PDF-')
            (racine / f'{u2}.bin').write_bytes(b'%PDF-')
            trouve, absents = dates_cli.registre_bo([r1], [r2], racine)
        self.assertEqual(trouve, {'temoin': {'cdc': [{'url': prefixe + u2 + '/telechargement', 'name_ok': True}]}})
        self.assertEqual(absents, [('temoin', prefixe + u3 + '/telechargement')])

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
