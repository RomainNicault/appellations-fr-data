"""Report des résultats de collecte : le classement du BO varie, un cahier retenu n'est ni perdu ni remplacé par un acte
plus ancien, sauf s'il est inexploitable pour l'export."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cahiers_aop import cli, exporter
from cahiers_aop.cli import reporter

ANJOU_2026 = dict(url='u-2026', act_date='2026-04-27', date_bo='2026-04-27')
ANJOU_2024 = dict(url='u-2024', act_date='2024-01-12', date_bo='2024-01-12')
PDF_LU = dict(pdf=True, sha256='x', taille=1, nom_en_tete=True, pno_en_tete=False)
LISIBLE = (dict(sha256='x', taille_octets=1, pages=1), 'Cahier des charges homologué')


def ecrire(chemin, lignes):
    chemin.write_text(''.join(json.dumps(r) + '\n' for r in lignes), encoding='utf-8')


def lire(chemin):
    return [json.loads(ligne) for ligne in chemin.read_text(encoding='utf-8').splitlines()]


class ReporterTest(unittest.TestCase):
    def rejouer(self, precedent, nouveau, pdf=LISIBLE, pno=False):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(cli.exporter, 'pdf_info', return_value=pdf), \
                mock.patch.object(cli.bo, 'pno_en_tete', return_value=pno):
            p, n = Path(tmp) / 'passe1.jsonl', Path(tmp) / 'passe1.jsonl.nouveau'
            ecrire(p, precedent)
            ecrire(n, nouveau)
            reportes = reporter(n, p)
            return reportes, lire(n)

    def test_acte_plus_ancien_reporte(self):
        precedent = dict(slug='anjou', retenu=ANJOU_2026, controle_pdf=PDF_LU)
        reportes, lignes = self.rejouer([precedent], [dict(slug='anjou', retenu=ANJOU_2024, controle_pdf=PDF_LU)])
        self.assertEqual(reportes, ['anjou'])
        self.assertEqual(lignes[0]['retenu']['url'], 'u-2026')
        self.assertTrue(lignes[0]['reporte'])

    def test_precedent_illisible_ne_bloque_pas_un_acte_plus_ancien(self):
        # controle_pdf de la collecte peut dire pdf=True pour un PDF tronqué : seul le contrôle de l'export compte.
        precedent = dict(slug='anjou', retenu=ANJOU_2026, controle_pdf=PDF_LU)
        reportes, lignes = self.rejouer([precedent], [dict(slug='anjou', retenu=ANJOU_2024, controle_pdf=PDF_LU)],
                                        pdf=(None, None))
        self.assertEqual(reportes, [])
        self.assertEqual(lignes[0]['retenu']['url'], 'u-2024')

    def test_precedent_en_procedure_d_opposition_ne_bloque_pas(self):
        precedent = dict(slug='anjou', retenu=ANJOU_2026, controle_pdf=PDF_LU)
        reportes, lignes = self.rejouer([precedent], [dict(slug='anjou', retenu=ANJOU_2024, controle_pdf=PDF_LU)], pno=True)
        self.assertEqual(reportes, [])
        self.assertEqual(lignes[0]['retenu']['url'], 'u-2024')

    def test_precedent_illisible_reporte_si_rien_retrouve(self):
        precedent = dict(slug='anjou', retenu=ANJOU_2026, controle_pdf=dict(pdf=False))
        reportes, _ = self.rejouer([precedent], [dict(slug='anjou', retenu=None)], pdf=(None, None))
        self.assertEqual(reportes, ['anjou'])

    def test_acte_plus_recent_retenu(self):
        reportes, lignes = self.rejouer([dict(slug='anjou', retenu=ANJOU_2024)], [dict(slug='anjou', retenu=ANJOU_2026)])
        self.assertEqual(reportes, [])
        self.assertEqual(lignes[0]['retenu']['url'], 'u-2026')

    def test_meme_acte_non_reporte(self):
        reportes, _ = self.rejouer([dict(slug='anjou', retenu=ANJOU_2026)], [dict(slug='anjou', retenu=dict(ANJOU_2026))])
        self.assertEqual(reportes, [])

    def test_absence_reportee(self):
        reportes, lignes = self.rejouer([dict(slug='anjou', retenu=ANJOU_2026)], [dict(slug='anjou', retenu=None)])
        self.assertEqual(reportes, ['anjou'])
        self.assertEqual(lignes[0]['retenu']['url'], 'u-2026')

    def test_passe2_compare_la_date_du_titre(self):
        ancien = dict(url='a', date='2023-05-02', date_bo='2023-05-10')
        recent = dict(url='b', date='2025-06-01', date_bo='2025-06-03')
        reportes, lignes = self.rejouer([dict(slug='x', retenu=recent)], [dict(slug='x', retenu=ancien)], pno=True)
        self.assertEqual(reportes, ['x'], 'passe 2 : pas de contrôle de procédure d’opposition, comme à l’export')
        self.assertEqual(lignes[0]['retenu']['url'], 'b')


@unittest.skipUnless(shutil.which('pdftotext'), 'pdftotext absent')
class PdfTronqueTest(unittest.TestCase):
    def test_pdf_tronque_inexploitable(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(exporter, 'CACHE', Path(tmp)):
            exporter.cache_path('u-2026/telechargement').write_bytes(b'%PDF-1.7\n1 0 obj\n<<')
            self.assertFalse(cli.exploitable(dict(slug='anjou', retenu=ANJOU_2026, controle_pdf=PDF_LU)))


if __name__ == '__main__':
    unittest.main()
