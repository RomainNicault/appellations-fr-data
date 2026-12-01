"""Propriétés de l'indice de diversité réglementaire : sens, invariance, grain, noyau, déterminisme, complément."""
import json
import random
import unittest

from cahiers_aop import indice


def ligne(slug, couleur, n_cep, types, sucres, km, ref=True):
    return {'slug': slug, 'couleur': couleur, 'couleur_au_cahier': 1 if ref else 0, '_portee': 'appellation',
            'cepages': json.dumps([f'c{i}' for i in range(n_cep)]) if n_cep else None,
            'types': json.dumps(types) if types is not None else None,
            'regles': json.dumps({'sucres_max_g_l': {'min': sucres[0], 'max': sucres[1]}}) if sucres else None,
            'aire_diametre_km': km}


def jeu():
    r = random.Random(7)
    return [ligne(f'a{i}', 'rouge', r.randint(1, 15), ['tranquille'] + (['mousseux'] if r.random() < 0.3 else []),
                  (2.0, r.choice((2.0, 4.0, 12.0))), r.uniform(0, 200)) for i in range(40)]


def par_slug(lignes):
    return {(l['slug'], l['couleur']): {k: v for k, v in l.items() if k.startswith(('diversite', 'contrainte'))} for l in lignes}


class IndiceTest(unittest.TestCase):
    def test_plus_de_cepages_ne_baisse_pas_le_score(self):
        a, b = jeu(), jeu()
        b[0]['cepages'] = json.dumps([f'c{i}' for i in range(30)])
        sa, sb = indice.ajouter(a)[0]['diversite_score'], indice.ajouter(b)[0]['diversite_score']
        self.assertGreater(sb, sa)

    def test_ordre_des_lignes_sans_effet(self):
        a = jeu()
        b = jeu()
        random.Random(1).shuffle(b)
        self.assertEqual(par_slug(indice.ajouter(a)), par_slug(indice.ajouter(b)))

    def test_deterministe(self):
        self.assertEqual(par_slug(indice.ajouter(jeu())), par_slug(indice.ajouter(jeu())))

    def test_grain_appellation_compte_une_fois(self):
        # Ajouter une couleur à une appellation ne déplace pas l'étendue (grain appellation) des autres.
        a = indice.ajouter(jeu())
        b = jeu()
        b.append(dict(b[0], couleur='blanc'))
        b = indice.ajouter(b)
        d3 = lambda ls: {(l['slug'], l['couleur']): json.loads(l['contrainte_composantes'])['D3'] for l in ls}
        da, db = d3(a), d3(b)
        self.assertEqual({k: v for k, v in db.items() if k in da}, da)

    def test_noyau_assemblage_et_style_exige(self):
        a = jeu()
        a[0]['cepages'] = None
        out = indice.ajouter(a)
        self.assertIsNone(out[0]['diversite_score'])
        self.assertIsNone(out[0]['contrainte_score'])

    def test_contrainte_complement_et_intervalle(self):
        for l in indice.ajouter(jeu()):
            self.assertAlmostEqual(l['contrainte_score'], round(100 - l['diversite_score'], 1), places=6)
            self.assertLessEqual(l['diversite_p10'], l['diversite_score'] + 0.05)
            self.assertGreaterEqual(l['diversite_p90'], l['diversite_score'] - 0.05)
            self.assertLessEqual(l['diversite_rang_p10'], l['diversite_rang_p90'])

    def test_rangs_de_1_a_n(self):
        out = indice.ajouter(jeu())
        rangs = sorted(l['diversite_rang'] for l in out)
        meilleur = max(out, key=lambda l: l['diversite_score'])
        self.assertEqual(meilleur['diversite_rang'], 1)
        self.assertTrue(1 <= rangs[0] and rangs[-1] <= len(out))

    def test_hors_reference_note_sans_rang(self):
        a = jeu()
        a.append(ligne('hors', 'rouge', 5, ['tranquille'], (2.0, 4.0), 50.0, ref=False))
        out = {l['slug']: l for l in indice.ajouter(a)}
        self.assertEqual(out['hors']['diversite_confiance'], 'basse')
        self.assertIsNone(out['hors']['diversite_rang'])
        self.assertIsNotNone(out['hors']['diversite_score'])


if __name__ == '__main__':
    unittest.main()
