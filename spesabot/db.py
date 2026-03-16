import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "spesabot.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS stores (
                id         INTEGER PRIMARY KEY,
                name       TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS store_aliases (
                id       INTEGER PRIMARY KEY,
                store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                alias    TEXT NOT NULL UNIQUE  -- always lowercase
            );

            CREATE TABLE IF NOT EXISTS categories (
                id         INTEGER PRIMARY KEY,
                name       TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS cat_keywords (
                id          INTEGER PRIMARY KEY,
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                keyword     TEXT NOT NULL UNIQUE  -- always lowercase
            );

            CREATE TABLE IF NOT EXISTS items (
                id          INTEGER PRIMARY KEY,
                name        TEXT NOT NULL,        -- normalized: lowercase, no store
                category_id INTEGER REFERENCES categories(id),
                store_id    INTEGER REFERENCES stores(id),
                checked     INTEGER NOT NULL DEFAULT 0,
                added_by    INTEGER,              -- telegram user_id
                added_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS recurring (
                id          INTEGER PRIMARY KEY,
                name        TEXT NOT NULL UNIQUE,
                category_id INTEGER REFERENCES categories(id),
                store_id    INTEGER REFERENCES stores(id)
            );

            CREATE TABLE IF NOT EXISTS purchase_history (
                id          INTEGER PRIMARY KEY,
                name        TEXT NOT NULL,
                category_id INTEGER REFERENCES categories(id),
                store_id    INTEGER REFERENCES stores(id),
                bought_by   INTEGER,
                bought_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        _seed(conn)


def _seed(conn: sqlite3.Connection):
    """Insert default stores and categories if tables are empty."""

    # --- Stores ---
    if conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0] == 0:
        stores = [
            (1, "Consum",       1),
            (2, "Ametller",     2),
            (3, "Ca La Nasia",  3),
            (4, "La Fogaina",   4),
            (5, "Mercato Olot", 5),
            (6, "Vario",       90),
            (7, "Granel",      91),
        ]
        conn.executemany(
            "INSERT INTO stores (id, name, sort_order) VALUES (?, ?, ?)", stores
        )

        aliases = [
            # Consum
            (1, "consum"),
            # Ametller
            (2, "ametller"),
            # Ca La Nasia
            (3, "ca la nasia"),
            (3, "nasia"),
            # La Fogaina
            (4, "la fogaina"),
            (4, "l fogaina"),
            (4, "fogaina"),
            # Mercato Olot
            (5, "mercato olot"),
            (5, "mercato"),
            # Vario
            (6, "vario"),
            # Granel
            (7, "granel"),
        ]
        conn.executemany(
            "INSERT INTO store_aliases (store_id, alias) VALUES (?, ?)", aliases
        )

    # --- Categories ---
    if conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        categories = [
            (1,  "Frutta & Verdura", 1),
            (2,  "Carne",            2),
            (3,  "Pesce",            3),
            (4,  "Latticini",        4),
            (5,  "Salumi",           5),
            (6,  "Panetteria",       6),
            (7,  "Pasta & Riso",     7),
            (8,  "Conserve",         8),
            (9,  "Surgelati",        9),
            (10, "Bevande",         10),
            (11, "Igiene",          11),
            (12, "Casa",            12),
            (13, "Altro",           99),
        ]
        conn.executemany(
            "INSERT INTO categories (id, name, sort_order) VALUES (?, ?, ?)", categories
        )

        keywords = [
            # Frutta & Verdura
            (1, "mela"), (1, "mele"), (1, "pera"), (1, "pere"), (1, "banana"),
            (1, "banane"), (1, "arancia"), (1, "arance"), (1, "limone"), (1, "limoni"),
            (1, "pomodoro"), (1, "pomodori"), (1, "zucchina"), (1, "zucchine"),
            (1, "carota"), (1, "carote"), (1, "cipolla"), (1, "cipolle"),
            (1, "patata"), (1, "patate"), (1, "insalata"), (1, "lattuga"),
            (1, "spinaci"), (1, "broccoli"), (1, "broccolo"), (1, "aglio"),
            (1, "peperone"), (1, "peperoni"), (1, "fragola"), (1, "fragole"),
            (1, "uva"), (1, "remolatxa"), (1, "barbabietola"),
            # Carne
            (2, "pollo"), (2, "manzo"), (2, "maiale"), (2, "agnello"),
            (2, "bistecca"), (2, "fettina"), (2, "salsiccia"), (2, "braciola"),
            (2, "tacchino"), (2, "coniglio"), (2, "hamburger"),
            # Pesce
            (3, "pesce"), (3, "salmone"), (3, "tonno"), (3, "merluzzo"),
            (3, "gamberi"), (3, "cozze"), (3, "vongole"), (3, "branzino"),
            (3, "orata"), (3, "baccala"), (3, "baccalà"),
            # Latticini
            (4, "latte"), (4, "yogurt"), (4, "burro"), (4, "panna"),
            (4, "mozzarella"), (4, "formaggio"), (4, "formaggi"), (4, "ricotta"),
            (4, "parmigiano"), (4, "grana"), (4, "pecorino"),
            (4, "brie"), (4, "gorgonzola"), (4, "taleggio"), (4, "asiago"),
            (4, "uova"), (4, "uovo"),
            # Salumi
            (5, "prosciutto"), (5, "salame"), (5, "mortadella"), (5, "bresaola"),
            (5, "speck"), (5, "pancetta"), (5, "coppa"),
            # Panetteria
            (6, "pane"), (6, "focaccia"), (6, "grissini"), (6, "crackers"),
            (6, "brioche"), (6, "cornetto"), (6, "biscotti"), (6, "fette biscottate"),
            # Pasta & Riso
            (7, "pasta"), (7, "riso"), (7, "spaghetti"), (7, "penne"),
            (7, "rigatoni"), (7, "fusilli"), (7, "lasagne"), (7, "gnocchi"),
            (7, "farro"), (7, "orzo"), (7, "cous cous"),
            # Conserve
            (8, "olio"), (8, "aceto"), (8, "sale"), (8, "zucchero"),
            (8, "farina"), (8, "passata"), (8, "pelati"), (8, "fagioli"),
            (8, "ceci"), (8, "lenticchie"), (8, "mais"), (8, "olive"),
            (8, "capperi"), (8, "senape"), (8, "ketchup"), (8, "maionese"),
            (8, "brodo"), (8, "dado"), (8, "marmellata"), (8, "sardine"),
            (8, "saladitos"),
            # Surgelati
            (9, "surgelat"), (9, "congelat"), (9, "gelato"), (9, "piselli surgelati"),
            # Bevande
            (10, "acqua"), (10, "vino"), (10, "birra"), (10, "succo"),
            (10, "aranciata"), (10, "coca"), (10, "sprite"), (10, "the"),
            (10, "caffe"), (10, "caffè"),
            # Igiene
            (11, "shampoo"), (11, "bagnoschiuma"), (11, "sapone"), (11, "dentifricio"),
            (11, "spazzolino"), (11, "deodorante"), (11, "rasoio"), (11, "cotton"),
            (11, "assorbenti"), (11, "pannolini"),
            # Casa
            (12, "detersivo"), (12, "ammorbidente"), (12, "carta igienica"),
            (12, "scottex"), (12, "spugna"), (12, "sacchetti"), (12, "pellicola"),
            (12, "alluminio"), (12, "candela"), (12, "pile"),
        ]
        conn.executemany(
            "INSERT INTO cat_keywords (category_id, keyword) VALUES (?, ?)", keywords
        )
