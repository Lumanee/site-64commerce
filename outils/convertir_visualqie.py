#!/usr/bin/env python3
"""Convertit l'export « Liste des offres » de VisualQie en annonces.js pour le site.

Usage :
  python3 outils/convertir_visualqie.py --offres export.csv [--offres autre.csv] \
      --publication publication.csv --sortie annonces.js

Règles de sécurité (voir PUBLIER.md) :
  * seules les références listées dans publication.csv avec publier = oui sont publiées ;
  * seuls des champs « publics » sont lus : jamais mandant, propriétaire, adresse exacte,
    mandat, notes, honoraires, e-mails, téléphones ;
  * la position sur la carte est décalée (pas l'adresse exacte) ;
  * les fiches sans prix, inactives ou marquées « prix confidentiel » ne sont pas publiées.
"""
import argparse, csv, hashlib, io, json, math, os, re, sys

TRANSACTIONS = {  # début du libellé VisualQie -> (transaction site, type site)
    'cession': ('Cession', 'Droit au bail'),
    'vente fonds': ('Vente', 'Fonds de commerce'),
    'vente murs': ('Vente', 'Murs commerciaux'),
    'location': ('Location', None),
}
TYPE_BIEN = {'bureaux': 'Bureaux', 'entrepot': 'Entrepôt', 'local d\'activite': "Local d'activité",
             'murs commerciaux': 'Murs commerciaux'}
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
TEL = re.compile(r'(?:\+33|0)[\s.]?[1-9](?:[\s.]?\d{2}){4}')


def lire_csv(chemin):
    brut = open(chemin, 'rb').read()
    try:
        texte = brut.decode('utf-8-sig')
    except UnicodeDecodeError:
        texte = brut.decode('cp1252')  # export Windows de VisualQie
    return list(csv.DictReader(io.StringIO(texte, newline=''), delimiter=';'))


def nombre(v):
    v = (v or '').strip().replace('\xa0', '').replace(' ', '').replace(',', '.')
    try:
        return float(v)
    except ValueError:
        return 0.0


def sans_accents(t):
    import unicodedata
    return unicodedata.normalize('NFD', t or '').encode('ascii', 'ignore').decode().lower().strip()


def ville_propre(v):
    v = re.sub(r'\s+', ' ', (v or '').strip()).lower()
    return re.sub(r"(^|[\s'-])(\w)", lambda m: m.group(1) + m.group(2).upper(), v).replace(' De ', ' de ') \
        .replace(' Du ', ' du ').replace(' Sur ', ' sur ').replace(' La ', ' la ').replace(' Le ', ' le ')


def decaler(ref, lat, lon, sel):
    """Point proche, décalé de 300 à 500 m dans une direction pseudo-aléatoire (non réversible sans le sel)."""
    h = hashlib.sha256((sel + ref).encode()).digest()
    angle = h[0] / 255 * 2 * math.pi
    dist = 300 + h[1] / 255 * 200  # mètres
    dlat = dist * math.cos(angle) / 111000
    dlon = dist * math.sin(angle) / (111000 * math.cos(math.radians(lat)))
    return round(lat + dlat, 3), round(lon + dlon, 3)


def convertir(offre, pub, sel, villes):
    ref = offre['Référence'].strip()
    tr_txt = sans_accents(offre['Transaction'])
    tr = next((v for k, v in TRANSACTIONS.items() if tr_txt.startswith(k)), None)
    if not tr:
        return None, 'transaction inconnue : ' + offre['Transaction']
    tr, typ = tr
    tb = sans_accents(offre['Type offre'])
    if typ is None:
        typ = TYPE_BIEN.get(tb, 'Local commercial')
    surf = nombre(offre['Surface totale'])
    loyer = nombre(offre['Loyer annuel'])
    if tr == 'Cession':
        prix = nombre(offre['Droit au bail'])
    elif tr == 'Location':
        prix = loyer
    else:
        prix = nombre(offre['Prix de vente'])
    if offre.get('Actif', 'Oui').strip().lower() != 'oui':
        return None, 'fiche inactive'
    if prix <= 0:
        return None, 'pas de prix dans VisualQie'
    if surf <= 0:
        return None, 'pas de surface'
    if sans_accents(pub.get('prix_confidentiel', '')) in ('oui', 'o', '1'):
        return None, 'prix confidentiel'
    cp = (offre.get('AdresseCPWeb') or offre.get('CP') or '').strip()
    ville = ville_propre(offre.get('AdresseVilleWeb') or offre.get('Ville'))
    lat, lon = nombre(offre['Latitude']), nombre(offre['Longitude'])
    if not (cp and ville and lat and lon):
        return None, 'ville ou position manquante'
    zlat, zlon = decaler(ref, lat, lon, sel)
    villes.setdefault(ville, [round(lat, 2), round(lon, 2), cp])  # centre approximatif de la ville
    titre = (pub.get('titre') or '').strip()
    desc = (pub.get('descriptif') or '').strip()
    a_completer = []
    if not titre:
        titre = {'Cession': 'Droit au bail', 'Vente': typ, 'Location': typ}[tr]
        titre = f"{titre} de {int(surf)} m², {ville}"
        a_completer.append('titre')
    if not desc:
        desc = f"{typ} de {int(surf)} m² à {ville}. Contactez l'agence pour recevoir la fiche complète et organiser une visite."
        a_completer.append('descriptif')
    for nom, txt in (('titre', titre), ('descriptif', desc)):
        if EMAIL.search(txt) or TEL.search(txt):
            return None, f"{nom} contient un e-mail ou un téléphone (à retirer)"
    pts = [p.strip() for p in (pub.get('points_forts') or '').split('|') if p.strip()]
    photos = [p.strip() for p in (pub.get('photos') or '').split('|') if p.strip()]
    ann = {'ref': ref.replace(' ', '').replace('/', '-'), 't': titre, 'type': typ, 'tr': tr, 'v': ville,
           'd': int(cp[:2]) if cp[:2].isdigit() else 0, 'p': int(prix), 's': int(round(surf)),
           'ca': int(nombre(pub.get('chiffre_affaires'))), 'loyer': int(loyer), 'desc': desc, 'pts': pts,
           'z': [zlat, zlon]}
    if tr == 'Location':
        ann['per'] = '/an'
    if photos:
        ann['photos'] = photos
    nego = (pub.get('negociateur') or '').strip()
    if nego:
        ann['nego'] = nego
    return ann, ('à compléter : ' + ', '.join(a_completer)) if a_completer else ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offres', action='append', required=True, help="CSV « ListeOffres » de VisualQie (répétable)")
    ap.add_argument('--publication', required=True, help="publication.csv : fiches à publier + textes + photos")
    ap.add_argument('--sortie', default='annonces.js')
    ap.add_argument('--sel', default=os.environ.get('SEL_POSITION', 'changez-moi'),
                    help="mot secret qui décale les positions (ou variable SEL_POSITION)")
    a = ap.parse_args()

    offres = {}
    for f in a.offres:
        for r in lire_csv(f):
            offres[r['Référence'].strip()] = r
    pubs = {r['reference'].strip(): r for r in lire_csv(a.publication) if r.get('reference', '').strip()}

    annonces, villes, rapport = [], {}, []
    for ref, pub in pubs.items():
        if sans_accents(pub.get('publier', '')) not in ('oui', 'o', '1'):
            continue
        if ref not in offres:
            rapport.append((ref, 'REFUSÉE', 'référence absente de l\'export VisualQie'))
            continue
        ann, info = convertir(offres[ref], pub, a.sel, villes)
        if ann is None:
            rapport.append((ref, 'REFUSÉE', info))
        else:
            ann['id'] = len(annonces) + 1
            annonces.append(ann)
            rapport.append((ref, 'publiée', info))

    # ids stables : triés par référence pour que les liens favoris ne changent pas entre deux exports
    annonces.sort(key=lambda x: x['ref'])
    for i, an in enumerate(annonces, 1):
        an['id'] = i
    js = ('/* Fichier généré par outils/convertir_visualqie.py — ne pas modifier à la main. */\n'
          'window.ANNONCES_REELLES=true;\n'
          'window.VILLES=' + json.dumps(villes, ensure_ascii=False, sort_keys=True) + ';\n'
          'window.ANNONCES=' + json.dumps(annonces, ensure_ascii=False, indent=1) + ';\n')
    open(a.sortie, 'w', encoding='utf-8').write(js)
    print(f"{len(annonces)} annonce(s) écrite(s) dans {a.sortie}")
    for ref, etat, info in rapport:
        print(f"  {etat:8} {ref}  {info}")
    if a.sel == 'changez-moi':
        print("ATTENTION : choisissez un mot secret (--sel ou SEL_POSITION) pour décaler les positions.", file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
