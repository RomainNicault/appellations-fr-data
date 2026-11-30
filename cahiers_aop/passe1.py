"""Passe 1 : cahier BO par nom développé (St→Saint), puis par appellation mère (jointure SIQO).

Usage : python -m cahiers_aop.passe1 [ENTREE.json] [SORTIE.jsonl]
Défauts : bo/tous.json → bo/passe1.jsonl sous CAHIERS_ROOT.
"""
import json
import re
import sys
from pathlib import Path

from cahiers_aop import BO_DIR, donnee
from cahiers_aop import bo as M


def full(nom):
    return re.sub(r'\bSte-', 'Sainte-', re.sub(r'\bSt-', 'Saint-', nom))


def main(argv):
    src = Path(argv[1]) if len(argv) > 1 else donnee('tous.json')
    out = Path(argv[2]) if len(argv) > 2 else BO_DIR / 'passe1.jsonl'
    J = json.loads(donnee('jointure.json').read_text())
    rows = json.loads(src.read_text())
    with out.open('w') as f:
        for r in rows:
            apps = J.get(r['slug'], {}).get('apps', [])
            mere = apps[0][1] if len(apps) == 1 else None
            essais = [full(r['nom'])] + ([mere] if mere and M.n(mere) != M.n(full(r['nom'])) else [])
            rec = dict(r, mere=mere)
            for nom in essais:
                c = M.pick(nom, M.search(nom) or [])
                if c:
                    rec.update(cible=nom, via='mere' if nom == mere and nom != essais[0] else 'nom', retenu=c[0], n_candidats=len(c),
                               suivants=[(x['act_date'], x['objet'][:100]) for x in c[1:3]], controle_pdf=M.check_pdf(c[0], nom))
                    break
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            f.flush()
            b = rec.get('retenu') or {}
            print(r['slug'], rec.get('via'), rec.get('cible'), b.get('act_date'), flush=True)


if __name__ == '__main__':
    main(sys.argv)
