"""Сервер магазина GameHub: API на FastAPI + раздача статических страниц."""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.exceptions import HTTPException as StarletteHTTPException

from db import db, init_db, new_key

STATIC_DIR = Path(__file__).parent / "static"
COOKIE_NAME = "gamehub_session"
SESSION_DAYS = 7
HASH_ITERATIONS = 200_000
MAX_QUANTITY = 10  # копий одной игры в одном заказе (то же число в static/js/common.js)

USERNAME_RE = r"^[A-Za-z0-9_.-]+$"
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="GameHub", lifespan=lifespan)


class FieldError(HTTPException):
    """Ошибка, привязанная к полю формы: браузер подсветит это поле."""

    def __init__(self, status_code: int, detail: str, field: str | None = None):
        super().__init__(status_code, detail)
        self.field = field


# ---------- Понятные сообщения об ошибках ----------

FIELD_LABELS = {
    "username": "Логин", "email": "Email", "password": "Пароль", "login": "Логин или email",
    "current_password": "Текущий пароль", "new_password": "Новый пароль",
    "name": "Имя", "message": "Сообщение", "text": "Текст отзыва", "rating": "Оценка",
    "quantity": "Количество", "game_id": "Игра", "items": "Список игр",
    "limit": "Размер страницы", "offset": "Смещение",
}

PATTERN_HINTS = {
    "username": "только латинские буквы, цифры, точка, дефис и подчёркивание, без пробелов",
    "email": "укажите адрес вида name@example.com",
}


def describe_error(error: dict) -> tuple[str | None, str]:
    """Превращает ошибку проверки pydantic в фразу с названием поля."""
    path = [str(part) for part in error["loc"] if part not in ("body", "query")]
    field = path[-1] if path and not path[-1].isdigit() else None
    kind, ctx = error["type"], error.get("ctx", {})
    if field is None:
        return None, "Некорректный запрос"

    label = FIELD_LABELS.get(field, field)
    if kind == "missing":
        reason = "обязательное поле"
    elif kind == "string_too_short":
        reason = "не может быть пустым" if ctx["min_length"] == 1 else f"минимум символов: {ctx['min_length']}"
    elif kind == "string_too_long":
        reason = f"максимум символов: {ctx['max_length']}"
    elif kind == "string_pattern_mismatch":
        reason = PATTERN_HINTS.get(field, "недопустимое значение")
    elif kind in ("greater_than_equal", "less_than_equal"):
        reason = "значение вне допустимого диапазона"
    elif kind == "too_short":
        reason = "нужна хотя бы одна позиция"
    elif kind == "too_long":
        reason = "слишком много позиций"
    elif kind in ("int_parsing", "int_type"):
        reason = "нужно целое число"
    else:
        reason = "недопустимое значение"
    return field, f"{label}: {reason}"


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    field, message = describe_error(exc.errors()[0])
    return JSONResponse(status_code=422, content={"detail": message, "field": field})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    # Неизвестная страница отдаёт 404.html, неизвестный адрес API — JSON
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return FileResponse(STATIC_DIR / "404.html", status_code=404)
    detail = "Не найдено" if exc.detail == "Not Found" else exc.detail
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail, "field": getattr(exc, "field", None)},
        headers=exc.headers,
    )


# ---------- Модели входных данных ----------

Trimmed = Annotated[str, StringConstraints(strip_whitespace=True)]  # пароли не обрезаем


class RegisterIn(BaseModel):
    username: Trimmed = Field(min_length=3, max_length=30, pattern=USERNAME_RE)
    email: Trimmed = Field(max_length=100, pattern=EMAIL_RE)
    password: str = Field(min_length=6, max_length=100)


class LoginIn(BaseModel):
    login: Trimmed = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=100)


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=100)
    new_password: str = Field(min_length=6, max_length=100)


class OrderItemIn(BaseModel):
    game_id: int
    quantity: int = Field(ge=1, le=MAX_QUANTITY)


class OrderIn(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: Trimmed = Field(min_length=10, max_length=1000)


class FeedbackIn(BaseModel):
    name: Trimmed = Field(min_length=1, max_length=50)
    email: Trimmed = Field(max_length=100, pattern=EMAIL_RE)
    message: Trimmed = Field(min_length=10, max_length=2000)


# ---------- Пароли и сессии ----------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, digest_hex = stored.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), HASH_ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response: Response, con: sqlite3.Connection, user_id: int):
    """Создаёт сессию и отправляет браузеру токен в защищённой cookie."""
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions(token_hash, user_id) VALUES (?, ?)", (hash_token(token), user_id))
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax", max_age=SESSION_DAYS * 86400)


def current_user(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    with db() as con:
        row = con.execute(
            "SELECT u.id, u.username, u.email FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.created_at > datetime('now', ?)",
            (hash_token(token), f"-{SESSION_DAYS} days"),
        ).fetchone()
    return dict(row) if row else None


def require_user(user: dict | None = Depends(current_user)) -> dict:
    if user is None:
        raise HTTPException(401, "Войдите в аккаунт")
    return user


# ---------- Аккаунт ----------

@app.post("/api/register", status_code=201)
def register(data: RegisterIn, response: Response):
    password_hash = hash_password(data.password)
    with db() as con:
        if con.execute("SELECT 1 FROM users WHERE username = ?", (data.username,)).fetchone():
            raise FieldError(409, "Логин уже занят", "username")
        if con.execute("SELECT 1 FROM users WHERE email = ?", (data.email,)).fetchone():
            raise FieldError(409, "Email уже зарегистрирован", "email")
        try:
            cur = con.execute(
                "INSERT INTO users(username, email, password_hash) VALUES (?, ?, ?)",
                (data.username, data.email, password_hash),
            )
        except sqlite3.IntegrityError as exc:
            # Два запроса с одним логином пришли одновременно: проверка выше их обоих пропустила,
            # а базе мешает уникальный индекс. Отвечаем так же, как в обычном случае.
            if "users.email" in str(exc):
                raise FieldError(409, "Email уже зарегистрирован", "email") from exc
            raise FieldError(409, "Логин уже занят", "username") from exc
        start_session(response, con, cur.lastrowid)
    return {"username": data.username, "email": data.email}


@app.post("/api/login")
def login(data: LoginIn, response: Response):
    with db() as con:
        user = con.execute(
            "SELECT id, username, email, password_hash FROM users WHERE username = ? OR email = ?",
            (data.login, data.login),
        ).fetchone()
        if user is None or not verify_password(data.password, user["password_hash"]):
            raise HTTPException(401, "Неверный логин или пароль")
        start_session(response, con, user["id"])
    return {"username": user["username"], "email": user["email"]}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    """Закрывает сессию только в этом браузере."""
    token = request.cookies.get(COOKIE_NAME)
    if token:
        with db() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@app.post("/api/logout-all")
def logout_all(response: Response, user: dict = Depends(require_user)):
    """Закрывает все сессии пользователя на всех устройствах."""
    with db() as con:
        con.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@app.post("/api/password")
def change_password(data: PasswordIn, response: Response, user: dict = Depends(require_user)):
    with db() as con:
        row = con.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
        if not verify_password(data.current_password, row["password_hash"]):
            raise FieldError(403, "Текущий пароль указан неверно", "current_password")
        if data.current_password == data.new_password:
            raise FieldError(400, "Новый пароль совпадает с текущим", "new_password")
        con.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(data.new_password), user["id"]))
        # Все старые сессии закрываются, этому браузеру выдаётся новая
        con.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        start_session(response, con, user["id"])
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(require_user)):
    return {"username": user["username"], "email": user["email"]}


# ---------- Каталог ----------

def game_to_dict(row: sqlite3.Row) -> dict:
    game = {key: row[key] for key in row.keys() if key != "active"}
    game["genres"] = game["genres"].split(",")
    return game


@app.get("/api/games")
def list_games():
    with db() as con:
        rows = con.execute("SELECT * FROM games WHERE active = 1 ORDER BY id").fetchall()
    return [game_to_dict(row) for row in rows]


@app.get("/api/games/{game_id}")
def get_game(game_id: int):
    with db() as con:
        row = con.execute("SELECT * FROM games WHERE id = ? AND active = 1", (game_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Такой игры нет в каталоге")
    return game_to_dict(row)


# ---------- Заказы ----------

@app.post("/api/orders", status_code=201)
def create_order(data: OrderIn, user: dict = Depends(require_user)):
    # Строки с одинаковым game_id складываются, и предел проверяется уже по сумме
    quantities: dict[int, int] = {}
    for item in data.items:
        quantities[item.game_id] = quantities.get(item.game_id, 0) + item.quantity
    if any(quantity > MAX_QUANTITY for quantity in quantities.values()):
        raise FieldError(400, f"Не больше {MAX_QUANTITY} копий одной игры в заказе", "quantity")

    with db() as con:
        marks = ",".join("?" * len(quantities))
        games = con.execute(
            f"SELECT id, title, price FROM games WHERE active = 1 AND id IN ({marks}) ORDER BY id",
            list(quantities),
        ).fetchall()
        if len(games) != len(quantities):
            raise HTTPException(400, "Одной из игр из корзины нет в продаже")

        # Цену берём из базы, а не из запроса: браузеру доверять нельзя
        total = sum(game["price"] * quantities[game["id"]] for game in games)
        order_id = con.execute(
            "INSERT INTO orders(user_id, total) VALUES (?, ?)", (user["id"], total)
        ).lastrowid
        for game in games:
            quantity = quantities[game["id"]]
            item_id = con.execute(
                "INSERT INTO order_items(order_id, game_id, title, price, quantity) VALUES (?, ?, ?, ?, ?)",
                (order_id, game["id"], game["title"], game["price"], quantity),
            ).lastrowid
            con.executemany(
                "INSERT INTO game_keys(order_item_id, key) VALUES (?, ?)",
                [(item_id, new_key()) for _ in range(quantity)],
            )
    return {"id": order_id, "total": total}


@app.get("/api/orders/me")
def my_orders(user: dict = Depends(require_user)):
    """Заказы и ключи только текущего пользователя."""
    with db() as con:
        rows = con.execute(
            "SELECT o.id AS order_id, o.total, o.created_at, "
            "       i.id AS item_id, i.game_id, i.title, i.price, i.quantity, "
            "       g.image, g.platform, g.active "
            "FROM orders o "
            "JOIN order_items i ON i.order_id = o.id "
            "JOIN games g ON g.id = i.game_id "
            "WHERE o.user_id = ? ORDER BY o.id DESC, i.id",
            (user["id"],),
        ).fetchall()
        key_rows = con.execute(
            "SELECT k.order_item_id, k.key FROM game_keys k "
            "JOIN order_items i ON i.id = k.order_item_id "
            "JOIN orders o ON o.id = i.order_id "
            "WHERE o.user_id = ? ORDER BY k.id",
            (user["id"],),
        ).fetchall()

    keys: dict[int, list[str]] = {}
    for row in key_rows:
        keys.setdefault(row["order_item_id"], []).append(row["key"])

    orders: dict[int, dict] = {}
    for row in rows:
        order = orders.setdefault(
            row["order_id"],
            {"id": row["order_id"], "total": row["total"], "created_at": row["created_at"], "items": []},
        )
        order["items"].append({
            "game_id": row["game_id"],
            "title": row["title"],
            "image": row["image"],
            "platform": row["platform"],
            "price": row["price"],
            "quantity": row["quantity"],
            "available": bool(row["active"]),
            "keys": keys.get(row["item_id"], []),
        })
    return list(orders.values())


# ---------- Отзывы ----------

def has_bought(con: sqlite3.Connection, user_id: int, game_id: int) -> bool:
    return con.execute(
        "SELECT 1 FROM order_items i JOIN orders o ON o.id = i.order_id "
        "WHERE o.user_id = ? AND i.game_id = ? LIMIT 1",
        (user_id, game_id),
    ).fetchone() is not None


@app.get("/api/reviews")
def list_reviews(
    game_id: int | None = None,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    user: dict | None = Depends(current_user),
):
    """Отзывы страницами: `total` показывает, сколько их всего, а не только на этой странице."""
    with db() as con:
        rows = con.execute(
            "SELECT r.id, r.author, r.rating, r.text, r.created_at, r.game_id, g.title AS game_title "
            "FROM reviews r JOIN games g ON g.id = r.game_id "
            "WHERE (? IS NULL OR r.game_id = ?) ORDER BY r.id DESC LIMIT ? OFFSET ?",
            (game_id, game_id, limit, offset),
        ).fetchall()
        total = con.execute(
            "SELECT COUNT(*) FROM reviews r WHERE r.game_id IS NOT NULL AND (? IS NULL OR r.game_id = ?)",
            (game_id, game_id),
        ).fetchone()[0]
        can_review = bool(user) and game_id is not None and has_bought(con, user["id"], game_id)
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "logged_in": user is not None,
        "can_review": can_review,
    }


@app.post("/api/games/{game_id}/reviews", status_code=201)
def add_review(game_id: int, data: ReviewIn, user: dict = Depends(require_user)):
    with db() as con:
        game = con.execute("SELECT title FROM games WHERE id = ?", (game_id,)).fetchone()
        if game is None:
            raise HTTPException(404, "Такой игры нет в каталоге")
        if not has_bought(con, user["id"], game_id):
            raise HTTPException(403, "Отзыв можно оставить только на купленную игру")
        # Имя автора берём из сессии, а не из запроса
        review_id = con.execute(
            "INSERT INTO reviews(user_id, game_id, author, rating, text) VALUES (?, ?, ?, ?, ?)",
            (user["id"], game_id, user["username"], data.rating, data.text),
        ).lastrowid
        created_at = con.execute("SELECT created_at FROM reviews WHERE id = ?", (review_id,)).fetchone()[0]
    return {
        "id": review_id, "author": user["username"], "rating": data.rating, "text": data.text,
        "created_at": created_at, "game_id": game_id, "game_title": game["title"],
    }


# ---------- Обратная связь ----------

@app.post("/api/feedback", status_code=201)
def add_feedback(data: FeedbackIn, user: dict | None = Depends(current_user)):
    with db() as con:
        con.execute(
            "INSERT INTO feedback(user_id, name, email, message) VALUES (?, ?, ?, ?)",
            (user["id"] if user else None, data.name, data.email, data.message),
        )
    return {"ok": True}


@app.get("/api/feedback/me")
def my_feedback(user: dict = Depends(require_user)):
    """Только обращения, отправленные из этого аккаунта."""
    with db() as con:
        rows = con.execute(
            "SELECT id, message, created_at FROM feedback WHERE user_id = ? ORDER BY id DESC LIMIT 50",
            (user["id"],),
        ).fetchall()
    return [dict(row) for row in rows]


# Статические страницы подключаются последними, чтобы не перекрывать /api
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
