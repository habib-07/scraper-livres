"""Stockage SQLite avec historique des prix.

- `livres` : dernière version connue de chaque livre (clé = UPC) ;
- `historique_prix` : une ligne par collecte, pour suivre l'évolution des prix
  et des stocks dans le temps (utile si le scraper tourne chaque jour).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .parseur import Livre

SCHEMA = """
CREATE TABLE IF NOT EXISTS livres (
    upc TEXT PRIMARY KEY,
    titre TEXT NOT NULL,
    url TEXT NOT NULL,
    categorie TEXT,
    prix_ht REAL,
    prix_ttc REAL,
    note INTEGER,
    stock INTEGER,
    nb_avis INTEGER,
    description TEXT,
    image_url TEXT,
    maj_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS historique_prix (
    upc TEXT NOT NULL REFERENCES livres(upc),
    collecte_le TEXT NOT NULL,
    prix_ttc REAL,
    stock INTEGER,
    PRIMARY KEY (upc, collecte_le)
);
CREATE INDEX IF NOT EXISTS idx_livres_categorie ON livres(categorie);
"""


class Base:
    def __init__(self, chemin: str | Path = "data/livres.db"):
        if str(chemin) != ":memory:":
            Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(chemin, check_same_thread=False)
        self.conn.executescript(SCHEMA)

    def enregistrer(self, livres: list[Livre]) -> int:
        maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
        lignes = [{**l.to_dict(), "maj_le": maintenant} for l in livres]
        with self.conn:
            self.conn.executemany("""
                INSERT INTO livres VALUES (:upc, :titre, :url, :categorie, :prix_ht,
                    :prix_ttc, :note, :stock, :nb_avis, :description, :image_url, :maj_le)
                ON CONFLICT(upc) DO UPDATE SET
                    titre=excluded.titre, prix_ht=excluded.prix_ht,
                    prix_ttc=excluded.prix_ttc, stock=excluded.stock,
                    note=excluded.note, nb_avis=excluded.nb_avis,
                    maj_le=excluded.maj_le
            """, lignes)
            self.conn.executemany("""
                INSERT OR REPLACE INTO historique_prix VALUES
                    (:upc, :maj_le, :prix_ttc, :stock)
            """, lignes)
        return len(lignes)

    def upc_connus(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT upc FROM livres")}

    def vers_dataframe(self) -> pd.DataFrame:
        return pd.read_sql("SELECT * FROM livres", self.conn)

    def exporter_csv(self, chemin: str | Path) -> Path:
        chemin = Path(chemin)
        self.vers_dataframe().to_csv(chemin, index=False)
        return chemin
