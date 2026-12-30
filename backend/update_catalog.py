"""Replace the products, categories and offers in the database with catalog.py."""
from . import database

if __name__ == "__main__":
    database.start()
    with database.engine.begin() as db:
        database.load_catalog(db)
    print(f"Catalog loaded into {database.engine.dialect.name}.")
