"""Passe 2 (E2) : appellations sans candidat en passe 1, via les cahiers BO à OBJET générique.

Pour chaque échec : relit les résultats BO (nom développé puis appellation mère, en cache),
garde les « Cahier des charges » dont l'OBJET ne nomme aucune appellation entre guillemets,
télécharge le PDF et cherche dans tout le texte un titre de cahier qui nomme la cible.
Sortie : passe2.jsonl. Même tunnel NAS et même rythme (3 s) que la passe 1.
Usage : python -m cahiers_aop.passe2 [PASSE1.jsonl] [PASSE2.jsonl] (défauts sous CAHIERS_ROOT/bo)
"""
import json, re, subprocess, sys

from cahiers_aop import BO_DIR
from cahiers_aop import bo

n, search, get, date_fr = bo.n, bo.search, bo.get, bo.date_fr
TITRE = re.compile(r'cahier des charges (?:modifie )?(?:de l |des )?appellations? d origine (?:controlees?|protegees?)\s+(.{0,160}?)\s+(?:homologu|annexe|chapitre|partie|i\b)')
# Ancre du chapitre I, présente dans chaque cahier, y compris sous un titre espacé lettre par lettre.
CHAP = re.compile(r'seuls peuvent pretendre a l appellation d origine (?:controlee|protegee) (.{0,120}?) (?:initialement|les vins|qui )')


def full(nom):
    return re.sub(r'\bSte-', 'Sainte-', re.sub(r'\bSt-', 'Saint-', nom))


def texte(url):
    b = get(url + '/telechargement')
    if not b or not b.startswith(b'%PDF-'):
        return None
    return subprocess.run(['pdftotext', '-enc', 'UTF-8', '-', '-'], input=b, capture_output=True, timeout=60).stdout.decode('utf-8', 'replace')


def titres(tx):
    """Titres de cahier trouvés page par page : (page, noms cités, date d'homologation)."""
    out = []
    for p, pg in enumerate(tx.split('\f'), 1):
        k = n(pg[:3000])
        if 'procedure nationale d opposition' in k:
            continue
        for m in TITRE.finditer(k):
            seg = k[m.start():m.start() + 600]
            hd = re.search(r'homologu\w* par (?:l )?(?:arrete|decret)[^.]{0,60}?du (\d{1,2} (?:er )?\w+ \d{4})', seg)
            out.append(dict(page=p, noms=m[1], date=date_fr(hd[1]) if hd else None))
        if not any(o['page'] == p for o in out):
            for m in CHAP.finditer(n(pg)):
                hd = re.search(r'homologu\w* par (?:l )?(?:arrete|decret)[^.]{0,60}?du (\d{1,2} (?:er )?\w+ \d{4})', k)
                out.append(dict(page=p, noms=m[1], date=date_fr(hd[1]) if hd else None, ancre='chapitre_i'))
    return out


def main_cli():
    a1 = sys.argv[1] if len(sys.argv) > 1 else BO_DIR / 'passe1.jsonl'
    a2 = sys.argv[2] if len(sys.argv) > 2 else BO_DIR / 'passe2.jsonl'
    p1 = [json.loads(l) for l in open(a1)]
    todo = [r for r in p1 if not r.get('retenu')]
    with open(a2, 'w') as f:
        for r in todo:
            cibles = [full(r['nom'])] + ([r['mere']] if r.get('mere') else [])
            vus, trouves = set(), []
            for c in cibles:
                for it in search(c) or []:
                    if it['type'] != 'Cahier des charges' or it['url'] in vus:
                        continue
                    if bo.quoted(it['objet']) or any(bo.quoted(l['titre']) for l in it['legifrance']):
                        continue
                    vus.add(it['url'])
                    tx = texte(it['url'])
                    if not tx:
                        continue
                    for t in titres(tx):
                        if any(n(x) == t['noms'] or n(x) in t['noms'].split(' ou ') or t['noms'].startswith(n(x) + ' ') for x in cibles):
                            trouves.append(dict(url=it['url'], date_bo=it['date_bo'], objet=it['objet'], **t, cible=c))
            trouves.sort(key=lambda t: (t['date'] or t['date_bo'] or ''), reverse=True)
            rec = dict(slug=r['slug'], nom=r['nom'], mere=r.get('mere'), generiques_lus=len(vus), retenu=trouves[0] if trouves else None, autres=trouves[1:4])
            f.write(json.dumps(rec, ensure_ascii=False) + '\n'); f.flush()
            b = rec['retenu'] or {}
            print(r['slug'], len(vus), b.get('date'), b.get('date_bo'), b.get('noms', '')[:60], flush=True)


if __name__ == '__main__':
    main_cli()
