from pathlib import Path

import pytest

from scraper_livres.analyse import resume
from scraper_livres.parseur import nombre, parser_categories, parser_fiche, parser_liste
from scraper_livres.scraper import URL_ACCUEIL, lancer
from scraper_livres.stockage import Base

FIXTURES = Path(__file__).parent / "fixtures"
CAT = URL_ACCUEIL + "catalogue/"


def html(nom: str) -> str:
    return (FIXTURES / nom).read_text(encoding="utf-8")


class FauxClient:
    """Remplace le réseau : chaque URL renvoie une page enregistrée."""
    PAGES = {
        URL_ACCUEIL: "accueil.html",
        CAT + "page-2.html": "page2.html",
        CAT + "a-light-in-the-attic_1000/index.html": "fiche_attic.html",
        CAT + "tipping-the-velvet_999/index.html": "fiche_velvet.html",
        CAT + "soumission_998/index.html": "fiche_soumission.html",
    }

    def __init__(self, en_panne: set[str] = frozenset()):
        self.appels: list[str] = []
        self.en_panne = en_panne

    def get(self, url: str) -> str:
        self.appels.append(url)
        if url in self.en_panne or url not in self.PAGES:
            raise ConnectionError(url)
        return html(self.PAGES[url])


@pytest.mark.parametrize("texte,attendu", [
    ("£51.77", 51.77), ("Â£51.77", 51.77), ("12,5 €", 12.5), ("3", 3.0)])
def test_nombre(texte, attendu):
    assert nombre(texte) == attendu


def test_nombre_invalide():
    with pytest.raises(ValueError):
        nombre("gratuit")


def test_parser_liste():
    liens, suivant = parser_liste(html("accueil.html"), URL_ACCUEIL)
    assert liens == [CAT + "a-light-in-the-attic_1000/index.html",
                     CAT + "tipping-the-velvet_999/index.html"]
    assert suivant == CAT + "page-2.html"
    assert parser_liste(html("page2.html"), suivant)[1] is None


def test_parser_categories():
    cats = parser_categories(html("accueil.html"), URL_ACCUEIL)
    assert cats["Poetry"] == CAT + "category/books/poetry_23/index.html"
    assert "Books" not in cats


def test_parser_fiche():
    url = CAT + "a-light-in-the-attic_1000/index.html"
    livre = parser_fiche(html("fiche_attic.html"), url)
    assert livre.upc == "a897fe39b1053632"
    assert livre.titre == "A Light in the Attic"
    assert livre.categorie == "Poetry"
    assert livre.prix_ttc == 51.77
    assert livre.note == 3
    assert livre.stock == 22
    assert livre.description.startswith("It's hard to imagine")
    assert livre.image_url.endswith("a897fe39b1053632.jpg")


def test_parser_fiche_invalide():
    with pytest.raises(ValueError):
        parser_fiche("<html></html>", "x")


def test_bout_en_bout():
    base = Base(":memory:")
    n = lancer(base=base, client=FauxClient(), workers=2)
    assert n == 3
    df = base.vers_dataframe()
    assert set(df["note"]) == {1, 3, 5}
    assert resume(df)["par_categorie"]["nb_livres"].sum() == 3


def test_fiche_en_panne_ne_bloque_pas():
    base = Base(":memory:")
    panne = {CAT + "tipping-the-velvet_999/index.html"}
    assert lancer(base=base, client=FauxClient(panne)) == 2


def test_max_pages():
    client = FauxClient()
    lancer(base=Base(":memory:"), client=client, max_pages=1)
    assert CAT + "page-2.html" not in client.appels


def test_upsert_et_historique():
    base = Base(":memory:")
    livre = parser_fiche(html("fiche_attic.html"), "u")
    base.enregistrer([livre])
    livre.prix_ttc = 40.0
    base.enregistrer([livre])
    assert len(base.vers_dataframe()) == 1
    assert base.vers_dataframe().loc[0, "prix_ttc"] == 40.0
    assert base.upc_connus() == {"a897fe39b1053632"}
