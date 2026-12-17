.PHONY: install scrape scrape-exemple analyse test lint

install:
	pip install -e ".[dev]"

scrape:
	python -m scraper_livres.scraper --csv data/livres.csv

scrape-exemple:
	python -m scraper_livres.scraper --categorie Poetry

analyse:
	python -m scraper_livres.analyse

test:
	pytest -q

lint:
	ruff check src tests
