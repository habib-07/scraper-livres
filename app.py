"""Dashboard du catalogue de livres collecté par le scraper (Streamlit).

Les données sont lues depuis le dépôt Hugging Face alimenté par
`scripts/publier_huggingface.py`. Un navigateur ne peut pas scraper un autre
site directement (règles CORS) : la collecte se fait donc en local ou sur un
serveur, et le dashboard affiche le résultat.
"""
import io
import os
import sys
from pathlib import Path

RACINE = Path(__file__).parent
sys.path.insert(0, str(RACINE / "src"))

import pandas as pd
import streamlit as st

from scraper_livres.analyse import resume
from scraper_livres.parseur import parser_fiche

DATASET = "KPHabib/catalogue-livres-toscrape"
URL_CSV = os.getenv("URL_CSV",
                    f"https://huggingface.co/datasets/{DATASET}/resolve/main/livres.csv")

st.set_page_config(page_title="Catalogue de livres", page_icon="🕷️", layout="wide")
st.title("🕷️ Catalogue books.toscrape.com")
st.caption(f"Collecté par le scraper du projet · [jeu de données](https://huggingface.co/datasets/{DATASET})")


def telecharger_texte(url: str) -> str:
    if sys.platform == "emscripten":
        from pyodide.http import open_url
        return open_url(url).read()
    from urllib.request import urlopen
    with urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8")


@st.cache_data(show_spinner="Chargement du catalogue…")
def charger() -> pd.DataFrame | None:
    try:
        df = pd.read_csv(io.StringIO(telecharger_texte(URL_CSV)))
    except Exception:
        return None
    # Une page d'erreur (404…) peut être lue comme un CSV : on vérifie les colonnes.
    colonnes = {"upc", "titre", "categorie", "prix_ttc", "note", "stock", "url"}
    return df if colonnes <= set(df.columns) else None


df = charger()

if df is None or df.empty:
    st.warning("Le catalogue n'est pas encore publié sur Hugging Face. Lancez la collecte : "
               "`python scripts/publier_huggingface.py` (environ 5 minutes).")
    st.subheader("Démonstration du parseur sur des pages de test")
    fixtures = RACINE / "tests" / "fixtures"
    livres = [parser_fiche((fixtures / f).read_text(encoding="utf-8"), f).to_dict()
              for f in ["fiche_attic.html", "fiche_velvet.html", "fiche_soumission.html"]]
    st.dataframe(pd.DataFrame(livres), hide_index=True)
    st.stop()

with st.sidebar:
    st.header("Filtres")
    categories = sorted(df["categorie"].unique())
    choix = st.multiselect("Catégories", categories)
    notes = st.slider("Note (étoiles)", 1, 5, (1, 5))
    prix = st.slider("Prix (£)", 0.0, float(df["prix_ttc"].max()) + 1,
                     (0.0, float(df["prix_ttc"].max()) + 1))

f = df[df["note"].between(*notes) & df["prix_ttc"].between(*prix)]
if choix:
    f = f[f["categorie"].isin(choix)]

c = st.columns(4)
c[0].metric("Livres", len(f))
c[1].metric("Catégories", f["categorie"].nunique())
c[2].metric("Prix moyen", f"£{f['prix_ttc'].mean():.2f}" if len(f) else "–")
c[3].metric("Exemplaires en stock", int(f["stock"].sum()))

if f.empty:
    st.info("Aucun livre ne correspond aux filtres.")
    st.stop()

tableaux = resume(f)
gauche, droite = st.columns(2)
with gauche:
    st.subheader("Livres par catégorie")
    st.bar_chart(tableaux["par_categorie"]["nb_livres"].head(15), horizontal=True)
with droite:
    st.subheader("Prix moyen selon la note")
    st.bar_chart(tableaux["par_note"]["mean"])

st.subheader("💎 Bonnes affaires : 5 étoiles au prix le plus bas")
st.dataframe(tableaux["bonnes_affaires"], hide_index=True)

st.subheader("Catalogue")
st.dataframe(f[["titre", "categorie", "prix_ttc", "note", "stock", "url"]], hide_index=True,
             column_config={"url": st.column_config.LinkColumn("lien")})
st.download_button("Télécharger la sélection (CSV)", f.to_csv(index=False), "livres.csv")
st.caption(f"Corrélation note / prix : {f['note'].corr(f['prix_ttc']):.3f}")
