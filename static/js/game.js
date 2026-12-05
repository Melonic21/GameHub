import { api, addToCart, el, formatPrice, formatUsd, gameImage, getUsdRate, GENRES, PLATFORMS, toast } from './common.js';

const title = document.getElementById('game-title');
const meta = document.getElementById('game-meta');
const description = document.getElementById('game-description');
const cover = document.getElementById('game-cover');
const extra = document.getElementById('game-extra');
const specs = document.getElementById('game-specs');
const price = document.getElementById('game-price');
const priceUsd = document.getElementById('game-price-usd');
const addButton = document.getElementById('add-btn');

function row(label, value) {
    return el('div', {}, el('dt', { text: label }), el('dd', { text: value }));
}

function showGame(game) {
    const genres = game.genres.map((genre) => GENRES[genre] ?? genre).join(', ');

    document.title = `${game.title} — GameHub`;
    title.textContent = game.title;
    meta.textContent = `${PLATFORMS[game.platform]} · ${genres}`;
    description.textContent = game.description;
    cover.replaceChildren(gameImage(game.image, game.title));
    specs.replaceChildren(
        row('Разработчик', game.developer),
        row('Год выхода', String(game.year)),
        row('Платформа', PLATFORMS[game.platform]),
        row('Жанры', genres),
    );
    price.textContent = formatPrice(game.price);
    addButton.addEventListener('click', () => {
        addToCart(game.id);
        toast(`«${game.title}» добавлена в корзину`);
    });
    extra.hidden = false;

    getUsdRate().then((rate) => {
        if (rate) priceUsd.textContent = formatUsd(game.price, rate);
    });
}

const id = Number(new URLSearchParams(location.search).get('id'));

try {
    if (!Number.isInteger(id) || id < 1) throw new Error('Такой игры нет в каталоге');
    showGame(await api(`/api/games/${id}`));
} catch (error) {
    title.textContent = 'Игра не найдена';
    description.textContent = error.message;
}
