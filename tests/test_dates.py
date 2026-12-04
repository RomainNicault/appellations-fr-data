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
        u4 = u1.replace('1', '4')
        r1 = {'slug': 'temoin', 'retenu': {'url': prefixe + u1}, 'controle_pdf': {'pno_en_tete': True}}
        r2 = {'slug': 'temoin', 'cible': 'Témoin', 'retenu': {'url': prefixe + u2},
              'autres': [{'url': prefixe + u3}, {'url': prefixe + u2},
                         {'url': prefixe + u4, 'controle_pdf': {'nom_en_tete': True, 'pno_en_tete': False}}]}
        with TemporaryDirectory() as tmp:
            racine = Path(tmp)
            for u in (u1, u2, u4):
                (racine / f'{u}.bin').write_bytes(b'%PDF-')
            trouve, absents, ecartes = dates_cli.registre_bo([r1], [r2], racine)
        # Sans contrôle dans la passe, une pièce n'est retenue que si le PDF porte le nom en tête : ici, PDF vide.
        self.assertEqual(trouve, {'temoin': {'cdc': [{'url': prefixe + u4 + '/telechargement', 'name_ok': True}]}})
        self.assertEqual(absents, [('temoin', prefixe + u3 + '/telechargement')])
        self.assertEqual(ecartes, [('temoin', prefixe + u2 + '/telechargement')])
        # Recueil de cahiers : nom lu par la passe 2 dans le titre d'une page, appariement positif.
        recueil = {'slug': 'temoin', 'retenu': {'url': prefixe + u2, 'noms': 'temoin', 'page': 248}}
        with TemporaryDirectory() as tmp:
            (Path(tmp) / f'{u2}.bin').write_bytes(b'%PDF-')
            trouve, _, ecartes = dates_cli.registre_bo([], [recueil], Path(tmp))
        self.assertEqual(trouve, {'temoin': {'cdc': [{'url': prefixe + u2 + '/telechargement', 'name_ok': True}]}})
        self.assertEqual(ecartes, [])

    def test_dates_approximatives_laissees_au_complement(self):
        self.assertLessEqual({'irancy', 'pernand-vergelesses', 'santenay'}, dates_cli.approximatives())
        apps = [{'slug': 'irancy', 'nom': 'Irancy', 'appellation_id': 'a', 'eambrosia': []}]
        self.assertEqual(list(dates_cli.regenerer(apps, Path('/inexistant'), {})), [])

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
