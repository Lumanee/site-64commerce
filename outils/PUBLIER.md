# Publier les annonces VisualQie sur le site

Le site est statique : il lit le fichier `annonces.js`. Ce fichier est fabriqué à partir de l'export VisualQie par un petit script. Rien n'est envoyé automatiquement : on garde la main sur ce qui devient public.

## Les 4 étapes (environ 10 minutes)
1. **Exporter** dans VisualQie la « Liste des offres » (fichier CSV). Ce fichier contient des données privées : il reste sur l'ordinateur, jamais dans GitHub (le dépôt l'ignore).
2. **Remplir `publication.csv`** (modèle : `outils/exemples/publication-test.csv`, s'ouvre dans Excel, séparateur « ; »). Une ligne par fiche :
   - `reference` : la référence VisualQie ; `publier` : oui / non
   - `titre`, `descriptif`, `points_forts` (séparés par `|`), `photos` (noms de fichiers séparés par `|`), `chiffre_affaires`, `negociateur`
   - `prix_confidentiel` : oui = la fiche n'est pas publiée
3. **Lancer** : `python3 outils/convertir_visualqie.py --offres export.csv --publication publication.csv --sortie annonces.js --sel MOT_SECRET`. Le script affiche, fiche par fiche, « publiée » ou « REFUSÉE » avec la raison.
4. **Déposer** `annonces.js` (et les photos dans `img/annonces/`) sur GitHub : le site se met à jour.

## Ce qui est publié / jamais publié
| Publié | Jamais lu ni publié |
|---|---|
| type, transaction, prix (ou droit au bail, ou loyer), surface, ville et code postal, loyer, titre et descriptif écrits par l'agent, photos, négociateur | adresse exacte, mandant, propriétaire, apporteur, mandat, notes, honoraires, e-mails, téléphones, avancement (sous-option) |

- Seules les fiches marquées `oui` sont publiées. Une nouvelle fiche VisualQie n'apparaît jamais toute seule.
- La position sur la carte est décalée de 300 à 500 m (cercle de 800 m sur la carte). Le mot secret `--sel` empêche de retrouver l'adresse.
- Refusées automatiquement : fiche inactive, sans prix, sans surface, prix confidentiel, texte contenant un e-mail ou un téléphone.
- Sans titre ni descriptif, le script en fabrique un neutre (« Droit au bail de 45 m², Bordeaux »), signalé « à compléter ».

## Limites connues
- Photos, titres et descriptifs ne sont pas dans l'export : à fournir (voir plan).
- L'export contient le prix de vente et le droit au bail mais pas le chiffre d'affaires : à saisir dans `publication.csv`.
- Vérifier avant mise en ligne que le mandat est en cours (le script ne bloque pas les mandats échus).
- Le numéro interne d'une annonce dépend de l'ordre des références ; les favoris des visiteurs (stockés dans leur navigateur) peuvent donc se décaler quand on ajoute des fiches.
