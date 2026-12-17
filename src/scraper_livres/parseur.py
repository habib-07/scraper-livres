"""Extraction des données depuis le HTML de books.toscrape.com.

Les fonctions sont pures (HTML en entrée, données en sortie), ce qui permet de
les tester sur des pages enregistrées, sans réseau.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

NOTES = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


@dataclass
class Livre:
    upc: str
    titre: str
    url: str
    categorie: str
    prix_ht: float
    prix_ttc: float
    note: int
    stock: int
    nb_avis: int
    description: str
    image_url: str

    def to_dict(self) -> dict:
        return asdict(self)


def nombre(texte: str) -> float:
    """« £51.77 » ou « Â£51.77 » → 51.77"""
    trouve = re.search(r"\d+(?:[.,]\d+)?", texte or "")
    if not trouve:
        raise ValueError(f"Aucun nombre dans {texte!r}")
    return float(trouve.group().replace(",", "."))


def parser_liste(html: str, url_page: str) -> tuple[list[str], str | None]:
    """Retourne (URLs des fiches livres, URL de la page suivante ou None)."""
    soup = BeautifulSoup(html, "html.parser")
    liens = [urljoin(url_page, a["href"])
             for a in soup.select("article.product_pod h3 a[href]")]
    suivant = soup.select_one("li.next a[href]")
    return liens, urljoin(url_page, suivant["href"]) if suivant else None


def parser_categories(html: str, url_page: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    return {a.get_text(strip=True): urljoin(url_page, a["href"])
            for a in soup.select("div.side_categories ul li ul li a[href]")}


def parser_fiche(html: str, url: str) -> Livre:
    soup = BeautifulSoup(html, "html.parser")
    principal = soup.select_one("div.product_main")
    if principal is None:
        raise ValueError(f"Page produit inattendue : {url}")

    infos = {th.get_text(strip=True): td.get_text(strip=True)
             for th, td in zip(soup.select("table.table th"),
                               soup.select("table.table td"), strict=False)}

    note_tag = principal.select_one("p.star-rating")
    classes = note_tag.get("class", []) if note_tag else []
    note = next((NOTES[c] for c in classes if c in NOTES), 0)

    fil = soup.select("ul.breadcrumb li a")
    categorie = fil[-1].get_text(strip=True) if len(fil) >= 3 else "Inconnue"

    desc_tag = soup.select_one("#product_description + p")
    img = soup.select_one("div.item.active img, #product_gallery img")

    stock_txt = infos.get("Availability", "")
    stock = re.search(r"\((\d+) available\)", stock_txt)

    return Livre(
        upc=infos.get("UPC", ""),
        titre=principal.h1.get_text(strip=True),
        url=url,
        categorie=categorie,
        prix_ht=nombre(infos.get("Price (excl. tax)", "0")),
        prix_ttc=nombre(infos.get("Price (incl. tax)", "0")),
        note=note,
        stock=int(stock.group(1)) if stock else 0,
        nb_avis=int(nombre(infos.get("Number of reviews", "0"))),
        description=desc_tag.get_text(strip=True) if desc_tag else "",
        image_url=urljoin(url, img["src"]) if img else "",
    )
