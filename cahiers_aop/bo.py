"""Recherche du cahier des charges en vigueur par la recherche rapide du BO Agri.

Pour chaque appellation : recherche « cahier des charges <nom> », lecture de la liste
(type, date, OBJET, lien Légifrance de l'arrêté), filtre sur le nom exact entre guillemets,
choix de l'acte d'homologation le plus récent, puis téléchargement et contrôle du PDF.
Réseau direct, ou par un proxy SOCKS (CAHIERS_SOCKS), 3 s entre requêtes ; réponses en cache (CACHE).
"""
import hashlib, re, subprocess, time, unicodedata
from pathlib import Path
from urllib.parse import quote_plus
from lxml import html

from cahiers_aop import CACHE, SOCKS

HERE = Path(__file__).resolve().parent
BO = 'https://info.agriculture.gouv.fr/boagri/'
MONTH = 'janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre'.split()
last = [0.0]
FRAIS = [False]


def get(url, force=False):
    """Réponse en cache, sauf rafraîchissement (pages de recherche) ou `force` ; un échec forcé garde le cache."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / hashlib.sha256(url.encode()).hexdigest()[:24]
    if p.exists() and not force and not (FRAIS[0] and not url.endswith('/telechargement')):
        return p.read_bytes()
    time.sleep(max(0, 3 - (time.monotonic() - last[0])))
    last[0] = time.monotonic()
    proxy = ['--socks5-hostname', SOCKS] if SOCKS else []
    r = subprocess.run(['curl', '-s', '-f', '-L', '-m', '60', *proxy,
                        '-A', 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36',
                        '-H', 'Accept: */*', '-H', 'Accept-Language: fr-FR,fr;q=0.9', url], capture_output=True)
    if r.returncode != 0:
        return p.read_bytes() if force and p.exists() else None
    p.write_bytes(r.stdout)
    return r.stdout


def n(x):
    x = unicodedata.normalize('NFKD', x.casefold().replace('œ', 'oe').replace('æ', 'ae'))
    x = ''.join(c for c in x if not unicodedata.combining(c))
    x = ' '.join(re.findall('[a-z0-9]+', x))
    return re.sub(r'\bst\b', 'saint', re.sub(r'\bste\b', 'sainte', x))


def date_fr(t):
    k = n(t)
    m = re.search(r'\b(\d{1,2})(?: ?er)? (' + '|'.join(MONTH) + r') (\d{4})', k)
    if m:
        return f'{m[3]}-{MONTH.index(m[2]) + 1:02d}-{int(m[1]):02d}'
    m = re.search(r'\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b', t)
    return f'{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}' if m else None


def quoted(t):
    return [n(q) for q in re.findall(r'[«“"]\s*([^»”"]+?)\s*[»”"]', t)]


def search(nom):
    """Union des recherches « cahier des charges <nom> » et « <nom> » : le classement BO change
    l'ensemble renvoyé (Anjou 2026 absent de la première, 2e de la seconde)."""
    a, b = search_one('cahier des charges ' + nom), search_one(nom)
    if a is None and b is None:
        return None
    seen, out = set(), []
    for it in (a or []) + (b or []):
        if it['url'] not in seen:
            seen.add(it['url']); out.append(it)
    return out


def search_one(terme):
    b = get(BO + 'recherche/resultat_recherche_rapide?titre=' + quote_plus(terme))
    if b is None:
        return None
    h = html.fromstring(b)
    out = []
    for li in h.xpath('//ul[@id="liste-resultat"]/li'):
        a = li.xpath('.//span/a[contains(@href,"document_administratif-")]')
        if not a:
            continue
        ps = li.xpath('./p')
        objet = ' '.join(ps[0].text_content().split()) if ps else ''
        lf = li.xpath('.//a[contains(@href,"legifrance")]')
        out.append(dict(type=' '.join(a[0].text_content().split()), url=a[0].get('href'),
                        date_bo=date_fr(' '.join(li.text_content().split())), objet=objet,
                        legifrance=[dict(titre=' '.join(x.text_content().split()), url=x.get('href')) for x in lf]))
    return out


def names_of(nom):
    k = n(nom)
    return {k, *[n(p) for p in re.split(r'\bou\b', nom)]}


def pick(nom, items):
    target = names_of(nom)
    cands = []
    for it in items:
        texts = [it['objet']] + [l['titre'] for l in it['legifrance']]
        # Un cahier peut paraître sous un autre type (« Avis » pour Barsac 2026) : juger sur l'OBJET ou l'arrêté.
        if it['type'] != 'Cahier des charges' and not (
                n(it['objet']).startswith('cahier des charges') or any('homologuant le cahier des charges' in n(l['titre']) for l in it['legifrance'])):
            continue
        blob = n(' '.join(texts))
        if 'procedure nationale d opposition' in blob:
            continue
        qs = set(q for t in texts for q in quoted(t))
        alias = {p for q in qs for p in re.split(r' ou ', q)}
        if not (target & (qs | alias)):
            continue
        acts = [l for l in it['legifrance'] if re.search(r'homolog', n(l['titre']))]
        act_date = next((date_fr(l['titre']) for l in acts if date_fr(l['titre'])), None)
        if not act_date:
            m = re.search(r'(arrete|decret)[^.]{0,40}?du (\d{1,2}(?: er)? \w+ \d{4}|\d{1,2}/\d{1,2}/\d{4})', n(it['objet']) + ' ' + it['objet'].lower())
            act_date = date_fr(m[0]) if m else None
        cands.append(dict(it, groupe=len(qs) > 2, act_date=act_date, acte_legifrance=acts[0]['url'] if acts else None))
    # Sans date d'acte lisible, la date BO classe le document (Monbazillac 2017 : « Arrêté du 24 avril 2017 »).
    cands.sort(key=lambda c: (c['act_date'] or c['date_bo'] or '', c['date_bo'] or ''), reverse=True)
    return cands


def pno_en_tete(texte, date_acte):
    """Garde le signal PNO sauf si le titre a déjà donné la même homologation avant le chapitre Ier."""
    tete = texte[:4000]
    motif = 'procedure nationale d opposition'
    if motif not in n(tete):
        return False
    page_un = tete.split('\f', 1)[0]
    if motif in n(page_un):
        return True
    chapitres = re.split(r'\bchapitre\s+(?:i\s*er|1\s*er|premier)\b', page_un, maxsplit=1, flags=re.I)
    if len(chapitres) != 2:
        return True
    ouverture = chapitres[0]
    homologation = re.search(r'\bhomologu[ée]e?\s+par\s+(?:l[’\']\s*)?(?:arr[êe]t[ée]|d[ée]cret)\b[^\n\f]{0,100}', ouverture, re.I)
    return not (homologation and date_acte and date_fr(homologation[0]) == date_acte)


def check_pdf(c, nom):
    b = get(c['url'] + '/telechargement')
    if b and not b.startswith(b'%PDF-') and FRAIS[0]:
        # Document officiel non PDF (Word des deux Pouilly) : retesté à chaque rafraîchissement, pour que le PDF
        # officiel republié à la même adresse reprenne la priorité sur la copie de repli (hors-bo.jsonl, repli_bo).
        b = get(c['url'] + '/telechargement', force=True)
    if not b or not b.startswith(b'%PDF-'):
        return dict(pdf=False)
    tx = subprocess.run(['pdftotext', '-l', '3', '-enc', 'UTF-8', '-', '-'], input=b, capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
    head = n(tx[:4000])
    return dict(pdf=True, sha256=hashlib.sha256(b).hexdigest(), taille=len(b),
                nom_en_tete=any(t in head for t in names_of(nom)),
                pno_en_tete=pno_en_tete(tx, c.get('act_date')))
