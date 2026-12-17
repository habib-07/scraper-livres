# 🕷️ Scraper de catalogue de livres

| | |
|---|---|
| 🚀 **Dashboard en ligne** | [https://huggingface.co/spaces/KPHabib/scraper-livres](https://huggingface.co/spaces/KPHabib/scraper-livres) |
| 🗂️ **Données (Hugging Face)** | [KPHabib/catalogue-livres-toscrape](https://huggingface.co/datasets/KPHabib/catalogue-livres-toscrape) |
| 📁 **Données (ce dépôt)** | `data/livres.csv` et `data/livres.db`, mis à jour chaque lundi par GitHub Actions |

![CI](https://github.com/habib-07/scraper-livres/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![SQLite](https://img.shields.io/badge/stockage-SQLite-lightgrey)

Collecte complète et **éthique** du catalogue de
[books.toscrape.com](https://books.toscrape.com) (site conçu pour l'entraînement
au scraping) : 1 000 livres, 50 catégories, avec prix, notes, stocks et
descriptions. Les données sont stockées dans SQLite avec un **historique des
prix**, puis analysées avec pandas.

## Ce que montre ce projet

| Problème réel du scraping | Solution mise en place |
|---|---|
| Ne pas surcharger le site | Débit limité (verrou partagé entre threads), `User-Agent` explicite |
| Respecter les règles du site | Lecture et respect de `robots.txt` |
| Réseau instable | Reprises automatiques avec backoff exponentiel (429, 5xx) |
| Lenteur d'un scraping séquentiel | Collecte parallèle des fiches (`ThreadPoolExecutor`) |
| Une page cassée ne doit pas tout arrêter | Erreurs isolées et journalisées par fiche |
| Encodage (`Â£51.77`) | Forçage UTF-8 et extraction robuste des nombres |
| Collectes répétées | Upsert SQLite par UPC + table d'historique prix / stock |
| Tests sans dépendre du site | Parseurs purs testés sur des pages HTML enregistrées |
| Données à jour sans serveur | Collecte hebdomadaire automatisée avec GitHub Actions |

## Structure

```
src/scraper_livres/
├── client.py    # HTTP poli : robots.txt, débit, reprises
├── parseur.py   # extraction BeautifulSoup (fonctions pures)
├── stockage.py  # SQLite : livres + historique des prix
├── scraper.py   # orchestration et ligne de commande
└── analyse.py   # statistiques par catégorie, note, bonnes affaires
app.py           # dashboard Streamlit (local ou dans le navigateur)
index.html       # lance app.py dans le navigateur avec stlite (Hugging Face)
scripts/         # collecte complète + publication du catalogue sur Hugging Face
tests/fixtures/  # pages HTML de référence pour les tests
```

## Démarrage rapide

```bash
pip install -e ".[dev]"

# Une catégorie pour essayer (quelques secondes)
python -m scraper_livres.scraper --categorie Poetry

# Tout le catalogue, avec export CSV (environ 5 minutes avec le délai par défaut)
python -m scraper_livres.scraper --csv data/livres.csv

# Analyse
python -m scraper_livres.analyse
```

Options utiles : `--max-pages`, `--workers`, `--delai` (secondes entre deux requêtes).

### Collecte automatique (GitHub Actions)

Le workflow `.github/workflows/collecte.yml` lance le scraper chaque lundi sur les
serveurs de GitHub et enregistre le résultat dans `data/`. On peut aussi le lancer à
la main : onglet **Actions** → **Collecte du catalogue** → **Run workflow**. Si le
secret `HF_TOKEN` (jeton Hugging Face en écriture) est défini dans les paramètres du
dépôt, le catalogue est aussi publié sur Hugging Face.

Publier le catalogue sur Hugging Face depuis sa machine :

```bash
pip install huggingface_hub && hf auth login
python scripts/publier_huggingface.py
```

> Le dashboard tourne dans le navigateur : il ne peut pas scraper lui-même un autre
> site (règles CORS des navigateurs). La collecte se fait en local, le dashboard
> affiche le résultat publié.

## Exemple de requêtes SQL

```sql
-- Livres dont le prix a changé entre deux collectes
SELECT l.titre, MIN(h.prix_ttc) AS min_prix, MAX(h.prix_ttc) AS max_prix
FROM historique_prix h JOIN livres l USING (upc)
GROUP BY upc HAVING min_prix <> max_prix;

-- Catégories les mieux notées
SELECT categorie, ROUND(AVG(note), 2) AS note_moy, COUNT(*) AS n
FROM livres GROUP BY categorie HAVING n >= 10 ORDER BY note_moy DESC;
```

## Pistes d'amélioration

- Graphique d'évolution des prix à partir de `historique_prix`.
- Version asynchrone avec `httpx` + `asyncio`.

## Éthique

Ce projet cible un site **explicitement prévu pour le scraping**. Avant
d'adapter le code à un autre site, vérifiez ses conditions d'utilisation, son
`robots.txt` et la réglementation applicable (RGPD si données personnelles).
