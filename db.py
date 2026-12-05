"""База данных SQLite: подключение, схема и начальные данные."""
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
    description TEXT NOT NULL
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
    price    INTEGER NOT NULL,     -- цена на момент покупки
    quantity INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    author     TEXT NOT NULL,
    rating     INTEGER NOT NULL,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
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

REVIEWS = [
    ("Алексей (купил Skyrim)", 5,
     "Всё пришло моментально! Ключ активировался в Steam без проблем. Магазину доверять можно."),
    ("Мария (купила Horizon Zero Dawn)", 4,
     "Игра супер, цена отличная. Сняла одну звезду, потому что поддержка ответила только через 15 минут, но проблему решили."),
]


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


def init_db():
    """Создаёт таблицы и заполняет каталог и отзывы, если они пустые."""
    with db() as con:
        con.executescript(SCHEMA)
        # Каталог из GAMES синхронизируется при каждом запуске: правки в списке попадают в базу
        con.executemany(
            "INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET title=excluded.title, genres=excluded.genres, "
            "platform=excluded.platform, price=excluded.price, popularity=excluded.popularity, "
            "image=excluded.image, developer=excluded.developer, year=excluded.year, "
            "description=excluded.description",
            GAMES,
        )
        if con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0:
            con.executemany("INSERT INTO reviews(author, rating, text) VALUES (?,?,?)", REVIEWS)
