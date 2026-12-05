"""Сервер магазина GameHub: API на FastAPI + раздача статических страниц."""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from db import db, init_db

STATIC_DIR = Path(__file__).parent / "static"
COOKIE_NAME = "gamehub_session"
SESSION_DAYS = 7
HASH_ITERATIONS = 200_000


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="GameHub", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, _exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Проверьте правильность заполнения полей"})


# ---------- Модели входных данных ----------

class Body(BaseModel):
    """Базовая модель: лишние пробелы по краям строк обрезаются."""
    model_config = ConfigDict(str_strip_whitespace=True)


class RegisterIn(Body):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[\w.-]+$")
    email: str = Field(max_length=100, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=100)


class LoginIn(Body):
    login: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=100)


class OrderItemIn(Body):
    game_id: int
    quantity: int = Field(ge=1, le=10)


class OrderIn(Body):
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class ReviewIn(Body):
    author: str = Field(min_length=1, max_length=50)
    rating: int = Field(ge=1, le=5)
    text: str = Field(min_length=10, max_length=1000)


class FeedbackIn(Body):
    name: str = Field(min_length=1, max_length=50)
    email: str = Field(max_length=100, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    message: str = Field(min_length=10, max_length=2000)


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
    with db() as con:
        taken = con.execute(
            "SELECT 1 FROM users WHERE username = ? OR email = ?", (data.username, data.email)
        ).fetchone()
        if taken:
            raise HTTPException(409, "Логин или email уже заняты")
        cur = con.execute(
            "INSERT INTO users(username, email, password_hash) VALUES (?, ?, ?)",
            (data.username, data.email, hash_password(data.password)),
        )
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
    token = request.cookies.get(COOKIE_NAME)
    if token:
        with db() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(require_user)):
    return {"username": user["username"], "email": user["email"]}


# ---------- Каталог ----------

def game_to_dict(row: sqlite3.Row) -> dict:
    game = dict(row)
    game["genres"] = game["genres"].split(",")
    return game


@app.get("/api/games")
def list_games():
    with db() as con:
        rows = con.execute("SELECT * FROM games ORDER BY id").fetchall()
    return [game_to_dict(row) for row in rows]


@app.get("/api/games/{game_id}")
def get_game(game_id: int):
    with db() as con:
        row = con.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Такой игры нет в каталоге")
    return game_to_dict(row)


# ---------- Заказы ----------

@app.post("/api/orders", status_code=201)
def create_order(data: OrderIn, user: dict = Depends(require_user)):
    quantities: dict[int, int] = {}
    for item in data.items:
        quantities[item.game_id] = quantities.get(item.game_id, 0) + item.quantity

    with db() as con:
        marks = ",".join("?" * len(quantities))
        games = con.execute(f"SELECT id, price FROM games WHERE id IN ({marks})", list(quantities)).fetchall()
        if len(games) != len(quantities):
            raise HTTPException(400, "Одной из игр из корзины нет в каталоге")

        # Цену берём из базы, а не из запроса: браузеру доверять нельзя
        total = sum(game["price"] * quantities[game["id"]] for game in games)
        order_id = con.execute(
            "INSERT INTO orders(user_id, total) VALUES (?, ?)", (user["id"], total)
        ).lastrowid
        con.executemany(
            "INSERT INTO order_items(order_id, game_id, price, quantity) VALUES (?, ?, ?, ?)",
            [(order_id, g["id"], g["price"], quantities[g["id"]]) for g in games],
        )
    return {"id": order_id, "total": total}


@app.get("/api/orders/me")
def my_orders(user: dict = Depends(require_user)):
    with db() as con:
        rows = con.execute(
            "SELECT o.id AS order_id, o.total, o.created_at, "
            "       i.game_id, i.price, i.quantity, g.title, g.image, g.platform "
            "FROM orders o "
            "JOIN order_items i ON i.order_id = o.id "
            "JOIN games g ON g.id = i.game_id "
            "WHERE o.user_id = ? ORDER BY o.id DESC, i.id",
            (user["id"],),
        ).fetchall()

    orders: dict[int, dict] = {}
    for row in rows:
        order = orders.setdefault(
            row["order_id"],
            {"id": row["order_id"], "total": row["total"], "created_at": row["created_at"], "items": []},
        )
        order["items"].append({key: row[key] for key in ("game_id", "title", "image", "platform", "price", "quantity")})
    return list(orders.values())


# ---------- Отзывы и обратная связь ----------

@app.get("/api/reviews")
def list_reviews():
    with db() as con:
        rows = con.execute("SELECT id, author, rating, text FROM reviews ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/reviews", status_code=201)
def add_review(data: ReviewIn):
    with db() as con:
        review_id = con.execute(
            "INSERT INTO reviews(author, rating, text) VALUES (?, ?, ?)",
            (data.author, data.rating, data.text),
        ).lastrowid
    return {"id": review_id, "author": data.author, "rating": data.rating, "text": data.text}


@app.post("/api/feedback", status_code=201)
def add_feedback(data: FeedbackIn):
    with db() as con:
        con.execute(
            "INSERT INTO feedback(name, email, message) VALUES (?, ?, ?)",
            (data.name, data.email, data.message),
        )
    return {"ok": True}


# Статические страницы подключаются последними, чтобы не перекрывать /api
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
