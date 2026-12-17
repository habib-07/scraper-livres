"""Orchestration : parcours du catalogue, collecte parallèle des fiches, stockage.

    python -m scraper_livres.scraper                    # tout le catalogue (1 000 livres)
    python -m scraper_livres.scraper --categorie Poetry --max-pages 1
"""
from __future__ import annotations

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from .client import ClientPoli
from .parseur import Livre, parser_categories, parser_fiche, parser_liste
from .stockage import Base

URL_ACCUEIL = "https://books.toscrape.com/"
log = logging.getLogger("scraper_livres")


def collecter_liens(client, url_depart: str, max_pages: int | None = None) -> list[str]:
    liens, url, n = [], url_depart, 0
    while url and (max_pages is None or n < max_pages):
        page_liens, url = parser_liste(client.get(url), url)
        liens.extend(page_liens)
        n += 1
        log.info("Page %d : %d livres (total %d)", n, len(page_liens), len(liens))
    return liens


def collecter_fiches(client, liens: list[str], workers: int = 4) -> list[Livre]:
    livres, erreurs = [], 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futurs = {pool.submit(client.get, url): url for url in liens}
        for futur in as_completed(futurs):
            url = futurs[futur]
            try:
                livres.append(parser_fiche(futur.result(), url))
            except Exception as exc:  # une fiche cassée ne doit pas tout arrêter
                erreurs += 1
                log.warning("Échec sur %s : %s", url, exc)
    log.info("%d fiches collectées, %d erreurs", len(livres), erreurs)
    return livres


def lancer(categorie: str | None = None, max_pages: int | None = None,
           base: Base | None = None, client: ClientPoli | None = None,
           workers: int = 4, incremental: bool = False) -> int:
    client = client or ClientPoli()
    base = base or Base()

    url = URL_ACCUEIL
    if categorie:
        categories = parser_categories(client.get(URL_ACCUEIL), URL_ACCUEIL)
        if categorie not in categories:
            raise SystemExit(f"Catégorie inconnue. Choix : {sorted(categories)}")
        url = categories[categorie]

    liens = collecter_liens(client, url, max_pages)
    livres = collecter_fiches(client, liens, workers)
    if incremental:
        connus = base.upc_connus()
        log.info("%d nouveaux livres", sum(l.upc not in connus for l in livres))
    return base.enregistrer(livres)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--categorie")
    parser.add_argument("--max-pages", type=int)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--delai", type=float, default=0.3,
                        help="secondes minimum entre deux requêtes")
    parser.add_argument("--base", default="data/livres.db")
    parser.add_argument("--csv", help="exporter aussi en CSV")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    base = Base(args.base)
    n = lancer(args.categorie, args.max_pages, base, ClientPoli(args.delai), args.workers,
               incremental=True)
    log.info("%d livres enregistrés dans %s", n, args.base)
    if args.csv:
        log.info("Export CSV : %s", base.exporter_csv(args.csv))


if __name__ == "__main__":
    main()
