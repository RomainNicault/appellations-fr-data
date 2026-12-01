"""Cohérence sources ↔ fichiers générés : la table, les faits et l'inventaire se régénèrent à l'identique depuis le dépôt.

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


if __name__ == '__main__':
    unittest.main()
