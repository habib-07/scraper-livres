"""Analyse rapide des données collectées.

    python -m scraper_livres.analyse --base data/livres.db
"""
from __future__ import annotations

import argparse

import pandas as pd


def resume(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    par_categorie = (df.groupby("categorie")
                     .agg(nb_livres=("upc", "count"),
                          prix_moyen=("prix_ttc", "mean"),
                          note_moyenne=("note", "mean"),
                          stock_total=("stock", "sum"))
                     .round(2).sort_values("nb_livres", ascending=False))
    par_note = (df.groupby("note")["prix_ttc"]
                .describe()[["count", "mean", "50%", "min", "max"]].round(2))
    meilleurs = (df[df["note"] == 5].nsmallest(10, "prix_ttc")
                 [["titre", "categorie", "prix_ttc", "stock"]])
    return {"par_categorie": par_categorie, "par_note": par_note,
            "bonnes_affaires": meilleurs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="data/livres.db")
    args = parser.parse_args()
    from .stockage import Base  # SQLite n'est utile qu'en ligne de commande
    df = Base(args.base).vers_dataframe()
    if df.empty:
        raise SystemExit("Base vide : lancez d'abord le scraper.")
    print(f"{len(df)} livres, {df['categorie'].nunique()} catégories\n")
    for nom, tableau in resume(df).items():
        print(f"=== {nom} ===\n{tableau.head(15).to_string()}\n")
    print("Corrélation note / prix :", round(df["note"].corr(df["prix_ttc"]), 3))


if __name__ == "__main__":
    main()
