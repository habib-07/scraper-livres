"""Collecte tout le catalogue puis le publie sur le Hugging Face Hub.

    pip install -e . huggingface_hub
    hf auth login                       # une seule fois
    python scripts/publier_huggingface.py          # ~5 minutes de collecte

Le dashboard du Space lit `livres.csv` dans ce dépôt : il s'affiche dès la
fin de la publication. Relancez le script pour mettre à jour prix et stocks
(l'historique des prix est conservé dans `livres.db`).

Option `--sans-envoi` : écrit seulement la fiche dans `hub/`.
"""
from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scraper_livres.client import ClientPoli  # noqa: E402
from scraper_livres.scraper import lancer  # noqa: E402
from scraper_livres.stockage import Base  # noqa: E402

DEPOT = "KPHabib/catalogue-livres-toscrape"
SPACE = "https://huggingface.co/spaces/KPHabib/scraper-livres"


def carte(n_livres: int | None) -> str:
    configs = ("configs:\n  - config_name: default\n    data_files: livres.csv\n"
               if n_livres else "")
    statut = (f"Dernière collecte : **{n_livres} livres**." if n_livres else
              "La première collecte n'a pas encore été publiée : lancez "
              "`python scripts/publier_huggingface.py` depuis le dépôt du projet.")
    return f"""---
license: mit
language:
- en
pretty_name: Catalogue books.toscrape.com
size_categories:
- n<1K
task_categories:
- tabular-regression
tags:
- web-scraping
- books
{configs}---

# Catalogue books.toscrape.com

Catalogue complet du site [books.toscrape.com](https://books.toscrape.com), un site
**conçu pour l'entraînement au web scraping** (livres et prix fictifs), collecté par
le scraper du projet.

- **Code du scraper** : https://github.com/habib-07/scraper-livres
- **Dashboard** : {SPACE}
- **Collecte** : automatique chaque lundi (GitHub Actions) ; les mêmes fichiers sont
  aussi dans le dossier `data/` du dépôt GitHub

{statut}

## Fichiers

- `livres.csv` : un livre par ligne (dernière collecte) ;
- `livres.db` : base SQLite avec les tables `livres` et `historique_prix`
  (une ligne par livre et par collecte, pour suivre prix et stocks dans le temps).

## Colonnes de `livres.csv`

| Colonne | Description |
|---|---|
| `upc` | identifiant produit |
| `titre`, `url`, `categorie` | |
| `prix_ht`, `prix_ttc` | prix en livres sterling |
| `note` | 1 à 5 étoiles |
| `stock` | exemplaires disponibles |
| `nb_avis` | nombre d'avis |
| `description` | résumé du livre |
| `image_url` | couverture |
| `maj_le` | date de la collecte (UTC) |
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sans-envoi", action="store_true")
    parser.add_argument("--base", default="data/livres.db")
    args = parser.parse_args()

    sortie = Path("hub")
    sortie.mkdir(exist_ok=True)
    if args.sans_envoi:
        (sortie / "README.md").write_text(carte(None), encoding="utf-8")
        print(f"Fichier écrit dans {sortie}/")
        return

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    base = Base(args.base)
    lancer(base=base, client=ClientPoli(delai=0.3), incremental=True)
    n = len(base.vers_dataframe())
    base.exporter_csv(sortie / "livres.csv")
    base.conn.close()
    shutil.copy(args.base, sortie / "livres.db")
    (sortie / "README.md").write_text(carte(n), encoding="utf-8")

    from huggingface_hub import HfApi
    api = HfApi()
    api.create_repo(DEPOT, repo_type="dataset", exist_ok=True)
    api.upload_folder(folder_path=sortie, repo_id=DEPOT, repo_type="dataset",
                      commit_message=f"Collecte de {n} livres")
    print(f"Publié : https://huggingface.co/datasets/{DEPOT}")


if __name__ == "__main__":
    main()
