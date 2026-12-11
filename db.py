"""База данных SQLite: подключение, схема, миграции и начальные данные."""
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "gamehub.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS games (
    id          INTEGER PRIMARY KEY,
    title       TEXT NOT NULL,
    genres      TEXT NOT NULL,     -- коды жанров через запятую: "rpg,adventures"
    platform    TEXT NOT NULL,     -- pc | ps4 | ps5
    price       INTEGER NOT NULL,  -- в рублях
    popularity  INTEGER NOT NULL,
    image       TEXT NOT NULL,     -- имя файла в static/images
    developer   TEXT NOT NULL,
    year        INTEGER NOT NULL,
    description TEXT NOT NULL,
    active      INTEGER NOT NULL DEFAULT 1  -- 0 = игру убрали из каталога, купить нельзя
);

CREATE TABLE IF NOT EXISTS orders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    total      INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_items (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    game_id  INTEGER NOT NULL REFERENCES games(id),
    title    TEXT NOT NULL DEFAULT '',  -- название на момент покупки
    price    INTEGER NOT NULL,          -- цена на момент покупки
    quantity INTEGER NOT NULL
);

-- На каждую купленную копию выдаётся свой ключ
CREATE TABLE IF NOT EXISTS game_keys (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_item_id INTEGER NOT NULL REFERENCES order_items(id) ON DELETE CASCADE,
    key           TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS reviews (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id),
    game_id    INTEGER REFERENCES games(id),
    author     TEXT NOT NULL,
    rating     INTEGER NOT NULL,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id),
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

# Колонки, которых не было в первых версиях базы: добавляются в уже существующий файл
MIGRATIONS = [
    ("games", "active", "INTEGER NOT NULL DEFAULT 1"),
    ("order_items", "title", "TEXT NOT NULL DEFAULT ''"),
    ("reviews", "user_id", "INTEGER REFERENCES users(id)"),
    ("reviews", "game_id", "INTEGER REFERENCES games(id)"),
    ("feedback", "user_id", "INTEGER REFERENCES users(id)"),
]

INDEXES = """
CREATE INDEX IF NOT EXISTS idx_reviews_game ON reviews(game_id);
CREATE INDEX IF NOT EXISTS idx_feedback_user ON feedback(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
"""

# id, название, жанры, платформа, цена, популярность, файл обложки, разработчик, год, описание
GAMES = [
    (1, "The Elder Scrolls V: Skyrim", "rpg,adventures", "pc", 1099, 95, "skyrim.jpg",
     "Bethesda Game Studios", 2011,
     "Открытый мир северной провинции Тамриэль. Станьте Довакином, изучайте крики драконов и сами выбирайте, как пройти свой путь."),
    (2, "The Evil Within 2", "horror,survival", "ps4", 1299, 84, "TEW2.jpg",
     "Tango Gameworks", 2017,
     "Детектив Себастьян Кастелланос возвращается в кошмарный город Юнион, чтобы спасти дочь. Хоррор с нехваткой патронов и выбором между боем и скрытностью."),
    (3, "Yakuza: Like a Dragon", "jrpg,adventures", "ps5", 1299, 89, "yakuza_like_a_dragon.jpg",
     "Ryu Ga Gotoku Studio", 2020,
     "Бывший якудза Ичибан Касуга начинает жизнь с нуля в Йокогаме. Пошаговые бои, а вместе с ними мини-игры и абсурдный юмор."),
    (4, "Dying Light", "horror,survival", "pc", 1499, 91, "Dying_Light.jpg",
     "Techland", 2015,
     "Паркур по крышам днём и борьба за выживание ночью. Город захлестнула эпидемия, а на улицах появляются самые опасные заражённые."),
    (5, "Horizon Zero Dawn", "action,rpg", "ps4", 799, 93, "horizon_zero_dawn.jpeg",
     "Guerrilla Games", 2017,
     "Охотница Элой выслеживает гигантских машин в мире после падения цивилизации. Красивый открытый мир, лук и ловушки."),
    (6, "Red Dead Redemption 2", "adventures", "pc", 1499, 99, "rdr2.jpg",
     "Rockstar Games", 2018,
     "История банды Датча на закате Дикого Запада. Огромный живой мир, охота, ограбления и неторопливый ритм жизни в лагере."),
    (7, "DOOM Eternal", "shooter,action", "pc", 1599, 88, "DOOM_Eternal.jpg",
     "id Software", 2020,
     "Быстрый шутер, где нужно постоянно двигаться и добивать демонов, чтобы пополнять здоровье и броню."),
    (8, "Mass Effect", "adventures", "ps4", 1599, 86, "MassEffect.jpg",
     "BioWare", 2007,
     "Командор Шепард собирает команду и отправляется в космос, чтобы остановить древнюю угрозу. Диалоги влияют на ход истории."),
    (9, "Dead Space", "horror", "ps5", 999, 90, "Dead_Space.jpg",
     "Motive Studio", 2023,
     "Инженер Айзек Кларк пробирается через заражённый корабль «Ишимура». Расчленение врагов вместо точных выстрелов в голову и мрачная атмосфера."),
    (10, "Hell is Us", "action,adventures", "ps5", 2599, 82, "Hell_is_Us.jpg",
     "Rogue Factor", 2025,
     "Страна охвачена гражданской войной и сверхъестественными угрозами. Здесь нет маркеров и подсказок: исследуйте мир и разгадывайте загадки сами."),
    (11, "Hitman 2", "stealth,action", "pc", 2199, 85, "Hitman_2.jpg",
     "IO Interactive", 2018,
     "Агент 47 выполняет заказы на больших открытых уровнях. Переодевайтесь, импровизируйте и придумывайте новые способы устранить цель."),
    (12, "The Witcher 3: Wild Hunt", "adventures,rpg", "pc", 699, 97, "The_Witcher_3.jpg",
     "CD Projekt RED", 2015,
     "Ведьмак Геральт ищет приёмную дочь Цири в мире, охваченном войной. Огромные локации, запоминающиеся задания и сложные моральные выборы."),
]


# автор, оценка, id игры, текст
REVIEWS = [
    ("Алексей", 5, 1, "Всё пришло моментально! Ключ активировался в Steam без проблем. Магазину доверять можно."),
    ("Мария", 4, 5, "Игра супер, цена отличная. Сняла одну звезду, потому что поддержка ответила только через 15 минут, но проблему решили."),
]

KEY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_key() -> str:
    """Ключ вида XXXXX-XXXXX-XXXXX (без похожих символов 0/O и 1/I)."""
    return "-".join("".join(secrets.choice(KEY_ALPHABET) for _ in range(5)) for _ in range(3))


@contextmanager
def db():
    """Открывает соединение, сохраняет изменения при успехе и откатывает при ошибке."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def ensure_column(con, table, column, definition):
    columns = [row["name"] for row in con.execute(f"PRAGMA table_info({table})")]
    if column not in columns:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def sync_games(con):
    """Каталог повторяет список GAMES. Убранные из списка игры скрываются, но не удаляются:
    на них ссылаются старые заказы."""
    con.executemany(
        "INSERT INTO games(id, title, genres, platform, price, popularity, image, developer, year, description) "
        "VALUES (?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET title=excluded.title, genres=excluded.genres, "
        "platform=excluded.platform, price=excluded.price, popularity=excluded.popularity, "
        "image=excluded.image, developer=excluded.developer, year=excluded.year, "
        "description=excluded.description, active=1",
        GAMES,
    )
    marks = ",".join("?" * len(GAMES))
    con.execute(f"UPDATE games SET active = 0 WHERE id NOT IN ({marks})", [game[0] for game in GAMES])


def backfill_old_orders(con):
    """Заказы, сделанные до появления названий и ключей, получают их задним числом."""
    con.execute(
        "UPDATE order_items SET title = (SELECT title FROM games WHERE games.id = order_items.game_id) "
        "WHERE title = ''"
    )
    missing = con.execute(
        "SELECT i.id, i.quantity - COUNT(k.id) AS lack "
        "FROM order_items i LEFT JOIN game_keys k ON k.order_item_id = i.id "
        "GROUP BY i.id HAVING lack > 0"
    ).fetchall()
    for row in missing:
        con.executemany(
            "INSERT INTO game_keys(order_item_id, key) VALUES (?, ?)",
            [(row["id"], new_key()) for _ in range(row["lack"])],
        )


def seed_reviews(con):
    # Отзывы старой версии были общими; два демонстрационных привязываем к играм
    con.execute("UPDATE reviews SET game_id = 1, author = 'Алексей' "
                "WHERE game_id IS NULL AND author = 'Алексей (купил Skyrim)'")
    con.execute("UPDATE reviews SET game_id = 5, author = 'Мария' "
                "WHERE game_id IS NULL AND author = 'Мария (купила Horizon Zero Dawn)'")
    if con.execute("SELECT COUNT(*) FROM reviews WHERE game_id IS NOT NULL").fetchone()[0] == 0:
        con.executemany("INSERT INTO reviews(author, rating, game_id, text) VALUES (?,?,?,?)", REVIEWS)


def init_db():
    """Создаёт таблицы, дополняет старую базу новыми колонками и обновляет каталог."""
    with db() as con:
        con.executescript(SCHEMA)
        for table, column, definition in MIGRATIONS:
            ensure_column(con, table, column, definition)
        con.executescript(INDEXES)
        sync_games(con)
        backfill_old_orders(con)
        seed_reviews(con)
