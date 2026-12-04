"""Export des cahiers des charges : un JSON par appellation + index.csv + SCHEMA.md.

Entrées (lecture seule, aucun réseau) sous CAHIERS_ROOT/bo : passe1.jsonl, passe2.jsonl,
hors-bo.jsonl (sources hors BO, fichiers sous CAHIERS_ROOT), jointure.json, cache-pdf/ ; identité des appellations : cahiers_aop/data/ (copies embarquées de jointure.json et appellations.json, remplaçables sous CAHIERS_ROOT/bo).
Le texte intégral des PDF n'est pas publié : champs structurés, sections brutes et liens BO.
Sortie : CAHIERS_ROOT/export (écrite en .part puis basculée).
Usage : python -m cahiers_aop.exporter [--dest DIR]
"""
import argparse, csv, datetime, hashlib, json, os, re, shutil, subprocess
from pathlib import Path

from cahiers_aop import BO_DIR, CACHE, EXPORT, JOINTURES, ROOT, donnee
from cahiers_aop import champs as CHM

BOT = BO_DIR
JOINT = JOINTURES
BO = 'https://info.agriculture.gouv.fr/boagri/document_administratif-'
SCHEMA_VERSION = 1
HORS_AOP = {'cidre', 'poire', 'pommeau', 'vaucluse', 'cotes-de-gascogne'}
MENTIONS = {'maury-ambre', 'maury-grenat', 'maury-tuile', 'rivesaltes-ambre', 'rivesaltes-tuile'}


def cache_path(url):
    return CACHE / hashlib.sha256(url.encode()).hexdigest()[:24]


def pdf_info(page_url):
    p = cache_path(page_url + '/telechargement')
    if not p.exists():
        return None, None
    b = p.read_bytes()
    if not b.startswith(b'%PDF-'):
        return None, None
    tx = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(p), '-'], capture_output=True, timeout=120).stdout.decode('utf-8', 'replace')
    pages = tx.count('\f') + (0 if tx.endswith('\f') else 1)
    return dict(sha256=hashlib.sha256(b).hexdigest(), taille_octets=len(b), pages=pages), tx


def corrige(tx, corrections):
    for ancien, nouveau in corrections or []:
        tx = tx.replace(ancien, nouveau)
    return tx


def pdf_info_fichier(rel, rel_texte, corrections=None):
    b = (ROOT / rel).read_bytes()
    tx = corrige(subprocess.run(['pdftotext', '-enc', 'UTF-8', str(ROOT / (rel_texte or rel)), '-'], capture_output=True, timeout=120, check=False).stdout.decode('utf-8', 'replace'), corrections)
    pages = tx.count('\f') + (0 if tx.endswith('\f') else 1)
    return {'sha256': hashlib.sha256(b).hexdigest(), 'taille_octets': len(b), 'pages': pages}, tx


def uuid_of(url):
    m = re.search(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', url or '')
    return m[0] if m else None


def resume(ch):
    if not ch:
        return dict(champs_segment='', couleurs='', n_communes='', n_cepages='', n_rendements='', n_butoirs='')
    enc = (ch.get('encepagement') or {}).get('valeurs') or []
    rd = (ch.get('rendements') or {}).get('valeurs') or {}
    noms = {c['nom'] for b in enc for k, v in b.items() if isinstance(v, list) and k != 'couleurs' for c in v}
    return dict(champs_segment=ch.get('segment', ''), couleurs='|'.join(((ch.get('couleurs_types') or {}).get('valeurs') or {}).get('couleurs', [])),
                n_communes=((ch.get('aire_geographique') or {}).get('valeurs') or {}).get('n_communes', 0), n_cepages=len(noms),
                n_rendements=len(rd.get('rendement', [])), n_butoirs=len(rd.get('rendement_butoir', [])))


CORRECTIONS_EXTRACTION = Path(__file__).resolve().parent.parent / 'corrections' / 'extraction.csv'
CHAMPS_CORRIGEABLES = {'aire_geographique'}


def insertion_de_separateurs(ancien, nouveau):
    """Seule correction admise : insérer des virgules ou points-virgules entre des mots existants, sans fusion,
    retrait de séparateur ni autre changement (« Fleurville Fley » → « Fleurville, Fley »)."""
    if re.search(r'[,;]', ancien) or not re.search(r'[,;]', nouveau):
        return False
    return (nouveau.replace(',', ' ').replace(';', ' ').split() == ancien.split()
            and re.fullmatch(r'[^,;\s]+(?:[,;]?\s+[^,;\s]+)*', nouveau) is not None)


def lire_corrections_extraction(chemin=CORRECTIONS_EXTRACTION):
    """Lignes du registre : champs obligatoires non vides, extrait cité contenant le texte remplacé,
    insertion de séparateurs seule. Toute ligne invalide fait échouer l'export."""
    if not Path(chemin).exists():
        return []
    with open(chemin, newline='') as f:
        lignes = list(csv.DictReader(f))
    for i, c in enumerate(lignes, 2):
        if any(not (c.get(k) or '').strip() for k in ('slug', 'champ', 'ancien', 'nouveau', 'preuve_url', 'preuve_extrait', 'date')):
            raise ValueError(f'{chemin}:{i} : champ obligatoire vide')
        if c['champ'] not in CHAMPS_CORRIGEABLES:
            raise ValueError(f'{chemin}:{i} : champ non corrigeable {c["champ"]!r}')
        if not c['preuve_url'].startswith('https://') or c['ancien'] not in c['preuve_extrait']:
            raise ValueError(f'{chemin}:{i} : preuve absente ou extrait sans le texte remplacé')
        if len(c['ancien'].strip()) < 5 or not insertion_de_separateurs(c['ancien'], c['nouveau']):
            raise ValueError(f'{chemin}:{i} : seule l’insertion de virgules ou points-virgules entre mots est admise')
    return lignes


def corrections_pour(registre, pdf_url):
    """{champ: [(ancien, nouveau), …]} du document cité (`preuve_url`) : la dénomination qui lit le cahier de sa
    mère reçoit la même correction ; un cahier republié ailleurs ne la reçoit plus (signalé à l'export)."""
    out = {}
    for c in registre:
        if c['preuve_url'] == pdf_url:
            out.setdefault(c['champ'], []).append((c['ancien'], c['nouveau']))
    return out


def motif_manquant(slug, p2):
    if slug in HORS_AOP:
        return 'hors_aop', 'Produit hors AOP viticole (cidre, poiré, pommeau ou IGP) : pas de cahier AOP au BO.'
    if slug in MENTIONS:
        return 'mention', "Mention d'une AOP (ambré, grenat, tuilé) : relève du cahier de l'appellation, non rattachée."
    if p2 is None:
        return 'passe2_non_executee', 'Absente de la passe 1 ; passe 2 (OBJET générique) non encore exécutée.'
    return 'passe2_sans_titre', f"Absente de la passe 1 ; passe 2 : {p2['generiques_lus']} cahiers génériques lus sans titre nommant l'appellation."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dest', default=str(EXPORT))
    a = ap.parse_args()
    dest = Path(a.dest)
    part = dest.with_name(dest.name + '.part')
    if part.exists():
        shutil.rmtree(part)
    (part / 'appellations').mkdir(parents=True)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    ident = {j['slug']: j for j in json.loads(JOINT.read_text())}
    siqo = json.loads(donnee('jointure.json').read_text())
    p1 = {r['slug']: r for r in map(json.loads, open(BOT / 'passe1.jsonl'))}
    p2 = {r['slug']: r for r in map(json.loads, open(BOT / 'passe2.jsonl'))} if (BOT / 'passe2.jsonl').exists() else {}
    hb_path = donnee('hors-bo.jsonl')
    hb = {r['slug']: r for r in map(json.loads, hb_path.read_text().splitlines()) if (ROOT / r['fichier']).exists()} if hb_path.exists() else {}
    corr_ext, docs_corriges = lire_corrections_extraction(), set()
    rows = []
    for slug in sorted(ident):
        j, r1, r2 = ident[slug], p1[slug], p2.get(slug)
        apps = siqo.get(slug, {}).get('apps', [])
        rec = dict(schema_version=SCHEMA_VERSION, slug=slug, nom=j['nom'], appellation_id=j['appellation_id'],
                   douanes=j['douanes'], siqo=dict(id_appellation=apps[0][0], appellation=apps[0][1]) if len(apps) == 1 else None,
                   date_export=now)
        cahier = None
        if r1.get('retenu'):
            b = r1['retenu']
            cahier = dict(methode='passe1_objet_bo', recherche=r1['cible'], via=r1['via'], bo_uuid=uuid_of(b['url']),
                          page_url=b['url'], pdf_url=b['url'] + '/telechargement', type_bo=b['type'],
                          date_bo=b['date_bo'], objet=b['objet'], groupe=b['groupe'],
                          acte=dict(date=b['act_date'], date_source='legifrance_ou_objet' if b['act_date'] else 'date_bo',
                                    legifrance=b['legifrance']),
                          nom_en_tete_pdf=(r1.get('controle_pdf') or {}).get('nom_en_tete'),
                          pno_en_tete_pdf=(r1.get('controle_pdf') or {}).get('pno_en_tete'))
        elif r2 and r2.get('retenu'):
            b = r2['retenu']
            cahier = dict(methode='passe2_titre_pdf', recherche=b['cible'], via='mere' if b['cible'] == r2.get('mere') and CHM.n(b["cible"]) != CHM.n(j["nom"]) else 'nom',
                          bo_uuid=uuid_of(b['url']), page_url=b['url'], pdf_url=b['url'] + '/telechargement', type_bo='Cahier des charges',
                          date_bo=b['date_bo'], objet=b['objet'], groupe=None,
                          acte=dict(date=b['date'] or None, date_source='titre_pdf' if b['date'] else 'date_bo', legifrance=[]),
                          titre_pdf=dict(page=b['page'], noms=b['noms'], ancre=b.get('ancre', 'titre')),
                          nom_en_tete_pdf=True, pno_en_tete_pdf=None)
        elif slug in hb:
            b = hb[slug]
            cahier = {'methode': 'source_hors_bo', 'recherche': j['nom'], 'via': 'nom', 'bo_uuid': None, 'page_url': b['url'],
                      'pdf_url': b['url'], 'type_bo': None, 'date_bo': None, 'objet': b['objet'], 'groupe': None,
                      'source': b['source'], 'fichier': b['fichier'],
                      'acte': {'date': b['date'], 'date_source': 'titre_pdf', 'legifrance': []},
                      'nom_en_tete_pdf': True, 'pno_en_tete_pdf': None}
        if cahier:
            info, tx = pdf_info_fichier(cahier['fichier'], hb[slug].get('fichier_texte'), hb[slug].get('corrections_ocr')) if cahier['methode'] == 'source_hors_bo' else pdf_info(cahier['page_url'])
            cahier['pdf'] = info
            champs = None
            if info:
                lay_src = ROOT / (hb[slug].get('fichier_texte') or cahier['fichier']) if cahier['methode'] == 'source_hors_bo' else cache_path(cahier['pdf_url'])
                lay = corrige(subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(lay_src), '-'],
                                             capture_output=True, timeout=120, check=False).stdout.decode('utf-8', 'replace'),
                              hb[slug].get('corrections_ocr') if cahier['methode'] == 'source_hors_bo' else None)
                corr, non_appliquees = corrections_pour(corr_ext, cahier['pdf_url']), []
                champs = CHM.extraire(lay, [j['nom'], cahier['recherche']], corr, non_appliquees)
                docs_corriges.add(cahier['pdf_url'])
                for anc in non_appliquees:
                    print(f'correction d’extraction non appliquée ({slug}) : {anc!r} absent ou répété dans la section')
                if cahier.get('via') == 'mere':
                    # Dénomination complémentaire : les champs décrivent le cahier de l'appellation mère entier.
                    champs.update(portee='appellation_mere', avertissement=(
                        f"Champs du cahier de l'appellation mère « {cahier['recherche']} », non restreints à la dénomination « {j['nom']} »."))
                else:
                    champs['portee'] = 'appellation'
            rec.update(statut='trouve', motif=None, cahier=cahier, champs=champs)
            if not info:
                rec.update(statut='a_verifier', motif_code='pdf_inexploitable',
                           motif="Un document BO est retenu mais son PDF n'a pas pu être téléchargé ou lu : aucun champ extrait.")
            if cahier.get('pno_en_tete_pdf'):
                # Une procédure nationale d'opposition porte un projet de modification : jamais une preuve de vigueur.
                rec.update(statut='a_verifier', motif_code='pno_en_tete',
                           motif="Le PDF retenu porte en tête une procédure nationale d'opposition : projet, pas cahier homologué.")
        else:
            code, motif = motif_manquant(slug, r2)
            rec.update(statut='manquant', motif_code=code, motif=motif, cahier=None, champs=None)
        (part / 'appellations' / f'{slug}.json').write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        c = rec['cahier'] or {}
        rows.append(dict(slug=slug, nom=j['nom'], statut=rec['statut'], motif_code=rec.get('motif_code', ''),
                         date_acte=(c.get('acte') or {}).get('date') or c.get('date_bo') or '',
                         date_source=(c.get('acte') or {}).get('date_source', ''), methode=c.get('methode', ''),
                         via=c.get('via', ''), bo_uuid=c.get('bo_uuid', ''), pdf_sha256=(c.get('pdf') or {}).get('sha256', ''),
                         pdf_url=c.get('pdf_url', ''), **resume(rec.get('champs'))))
    for c in corr_ext:
        if c['preuve_url'] not in docs_corriges:
            print(f"correction d’extraction sans document lu ({c['slug']}) : {c['preuve_url']}")
    with open(part / 'index.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    shutil.copy(Path(__file__).with_name('SCHEMA.md'), part / 'SCHEMA.md')
    old = dest.with_name(dest.name + '.old')
    if dest.exists():
        if old.exists():
            shutil.rmtree(old)
        os.replace(dest, old)
    os.replace(part, dest)
    if old.exists():
        shutil.rmtree(old)
    print(len(rows), sum(r['statut'] == 'trouve' for r in rows), 'trouvées')


if __name__ == '__main__':
    main()
