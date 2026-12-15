"""Contrats des repères et témoins de la table publiée."""
import copy
import json
import unittest
from pathlib import Path
from cahiers_aop import table, reperes


def ligne(slug, surface=10, rang=1):
    return dict(slug=slug, appellation_id=slug, couleur='rouge', cahier_statut='trouve', couleur_au_cahier=1,
                cahier_portee='appellation', mentions='[]', aire_communes_inao=5, surface_couleur_ha=surface,
                rendement_hl_ha=50, rendement_effectif_hl_ha=40, diversite_confiance='reference',
                diversite_rang=rang, diversite_rang_p10=rang, diversite_rang_p90=rang,
                contrainte_composantes=json.dumps(dict(D1=20, D2=30, D3=40)), cepages='["gamay"]', cepages_roles='[]')


class ReperesTest(unittest.TestCase):
    def test_taille_sur_table_et_pyramide(self):
        lignes = table.construire_lignes(Path(__file__).resolve().parent.parent / 'export')
        par_slug = {l['slug']: l for l in lignes if l['couleur'] == 'rouge'}
        niveaux = {l['slug']: l['pyramide_niveau'] for l in lignes if l.get('pyramide_niveau')}
        for slug, niveau in [('morgon', 'cru'), ('sancerre', 'locale'), ('beaujolais', 'sous_regionale'), ('bordeaux', 'regionale'),
                             ('champagne', 'regionale'), ('chablis', 'locale'), ('chablis-grand-cru', 'cru'), ('alsace-grand-cru', 'cru')]:
            self.assertEqual(niveaux[slug], niveau, slug)
        self.assertIsInstance(par_slug['morgon']['taille_centile'], int)

    def test_centiles_bandes_et_ordre(self):
        self.assertEqual([reperes.bande_taille(x) for x in (0, 19, 20, 39, 40, 59, 60, 79, 80, 100)],
                         ['tres_petite', 'tres_petite', 'petite', 'petite', 'moyenne', 'moyenne', 'grande', 'grande', 'tres_grande', 'tres_grande'])
        jeu = [ligne(str(i), i, i + 1) for i in range(5)]
        a = reperes.ajouter(copy.deepcopy(jeu), {})
        b = reperes.ajouter(list(reversed(copy.deepcopy(jeu))), {})
        self.assertEqual({l['slug']: l['taille_centile'] for l in a}, {l['slug']: l['taille_centile'] for l in b})
        self.assertEqual([l['taille_centile'] for l in a], [0, 20, 40, 60, 80])

    def test_contrainte_et_anciennete(self):
        jeu = [ligne(str(i), i, i + 1) for i in range(6)]
        jeu[0].update(diversite_rang_p10=1, diversite_rang_p90=6, date_creation='1936-01-01', date_creation_approximative=1)
        c = {jeu[0]['appellation_id']: dict(date='1936-01-01', source='wikipedia', confiance='haute', nature='decret')}
        a = reperes.ajouter(jeu, c)
        self.assertEqual(a[0]['contrainte_bande'], 'incertaine')
        self.assertIsNone(a[0]['anciennete_annee'])
        self.assertEqual(a[-1]['contrainte_bande'], 'encadree')

    def test_recolte_par_couleur(self):
        lignes = [ligne('a', 10, 1), ligne('b', 20, 2), ligne('c', 30, 3)]
        for l, effectif in zip(lignes, (30, 40, 50)):
            l['rendement_effectif_hl_ha'] = effectif
        reperes.ajouter(lignes, {})
        self.assertEqual([(l['recolte_ecart_pct'], l['recolte_bande']) for l in lignes],
                         [(-25, 'basse'), (0, 'mediane'), (25, 'haute')])

    def test_patience(self):
        self.assertIsNone(reperes.patience({}))
        self.assertEqual(reperes.patience({'mise_en_marche': '{"regime": "general", "mois_apres_recolte": 2}'}), 2)
        self.assertEqual(reperes.patience({'mise_en_marche': '{"regime": "general", "mois_apres_recolte": 2}', 'elevage_min_mois': 12}), 12)
        self.assertEqual(reperes.patience({'elevage_min_mois': '15'}), 15)
        self.assertEqual([reperes.bande_patience(m) for m in (2, 3, 6, 7, 12, 13)],
                         ['regime_general', 'quelques_mois', 'quelques_mois', 'pres_d_un_an', 'pres_d_un_an', 'plus_d_un_an'])

    def test_soeurs_deterministes_et_exclusion_identite(self):
        jeu = [ligne(str(i), 10, i + 1) for i in range(5)]
        jeu[1]['appellation_id'] = jeu[0]['appellation_id']
        a = reperes.ajouter(copy.deepcopy(jeu), {})
        b = reperes.ajouter(list(reversed(copy.deepcopy(jeu))), {})
        self.assertEqual({l['slug']: l['soeurs'] for l in a}, {l['slug']: l['soeurs'] for l in b})
        self.assertNotIn('1', json.loads(a[0]['soeurs']))
        self.assertIn('0', json.loads(a[2]['soeurs']))
        self.assertIn('2', json.loads(a[0]['soeurs']))


if __name__ == '__main__':
    unittest.main()
