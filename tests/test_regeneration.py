"""Cohérence sources ↔ fichiers générés : la table, les faits, l'inventaire et les mesures Douanes se régénèrent à l'identique depuis le dépôt.

La collecte BO et eAmbrosia (réseau) n'est pas rejouée ; tout le reste l'est, sans accès réseau ni cache local.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DEPOT = Path(__file__).resolve().parent.parent
GENERES = ('appellation_couleur.csv', 'faits.csv', 'inventaire.csv')


class RegenerationTest(unittest.TestCase):
    def test_table_regeneree_a_l_identique(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = Path(tmp) / 'export'
            shutil.copytree(DEPOT / 'export', export)
            env = dict(os.environ, CAHIERS_ROOT=str(Path(tmp) / 'racine-vide'), PYTHONPATH=str(DEPOT))
            subprocess.run([sys.executable, '-m', 'cahiers_aop.table', '--export', str(export)], check=True, env=env,
                           capture_output=True, cwd=tmp)
            for nom in GENERES:
                self.assertEqual((export / nom).read_bytes(), (DEPOT / 'export' / nom).read_bytes(),
                                 f'{nom} ne correspond pas aux sources : régénérer avec « python -m cahiers_aop.table »')

    def test_mesures_douanes_regenerees_a_l_identique(self):
        with tempfile.TemporaryDirectory() as tmp:
            sortie = Path(tmp) / 'faits_appellations.csv'
            env = dict(os.environ, CAHIERS_ROOT=str(Path(tmp) / 'racine-vide'), PYTHONPATH=str(DEPOT))
            subprocess.run([sys.executable, '-m', 'cahiers_aop.mesures', 'regenerer', '--sortie', str(sortie)],
                           check=True, env=env, capture_output=True, cwd=tmp)
            reference = DEPOT / 'cahiers_aop/data/faits_appellations.csv'
            self.assertEqual(sortie.read_bytes(), reference.read_bytes(),
                             'faits_appellations.csv ne correspond pas aux lignes Douanes : « python -m cahiers_aop.mesures regenerer »')

    def test_audit_ne_remplace_ni_reference_ni_sortie(self):
        from unittest import mock
        from cahiers_aop import mesures
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            reference = tmp / 'reference.csv'
            shutil.copy(DEPOT / 'cahiers_aop/data/faits_appellations.csv', reference)
            avant = reference.read_bytes()
            sortie = tmp / 'sortie.csv'
            (tmp / 'lien-ref.csv').symlink_to(reference)
            (tmp / 'lien-sortie.csv').symlink_to(sortie)
            (tmp / 'existant.csv').write_text('garde')
            with mock.patch.object(mesures, 'REFERENCE', reference):
                for audit in (reference, sortie, tmp / 'x' / '..' / 'sortie.csv', tmp / 'lien-ref.csv',
                              tmp / 'lien-sortie.csv', tmp / 'existant.csv'):
                    with self.subTest(audit=audit):
                        (tmp / 'x').mkdir(exist_ok=True)
                        with self.assertRaises(ValueError):
                            mesures.regenerer(sortie, audit)
                        self.assertEqual(reference.read_bytes(), avant)
                        self.assertFalse(sortie.exists())
                        self.assertEqual((tmp / 'existant.csv').read_text(), 'garde')
                mesures.regenerer(sortie, tmp / 'audit.csv')
            self.assertEqual(sortie.read_bytes(), avant)
            self.assertTrue((tmp / 'audit.csv').read_text().startswith(','.join(mesures.AUDIT)))


if __name__ == '__main__':
    unittest.main()
