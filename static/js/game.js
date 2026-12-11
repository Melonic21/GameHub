import {
    api, addGameToCart, el, focusField, formatPrice, formatUsd, gameImage, getUsdRate,
    GENRES, PLATFORMS, showMessage,
} from './common.js';
import { initReviewFeed } from './review-feed.js';

const title = document.getElementById('game-title');
const meta = document.getElementById('game-meta');
const description = document.getElementById('game-description');
const cover = document.getElementById('game-cover');
const extra = document.getElementById('game-extra');
const specs = document.getElementById('game-specs');
const price = document.getElementById('game-price');
const priceUsd = document.getElementById('game-price-usd');
const addButton = document.getElementById('add-btn');

const reviewsSection = document.getElementById('reviews-section');
const reviewNote = document.getElementById('review-note');
const reviewForm = document.getElementById('review-form');
const reviewMessage = document.getElementById('review-message');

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
    addButton.addEventListener('click', () => addGameToCart(game));
    extra.hidden = false;

    getUsdRate().then((rate) => {
        if (rate) priceUsd.textContent = formatUsd(game.price, rate);
    });
}

async function showReviews(gameId) {
    reviewsSection.hidden = false;
    const feed = initReviewFeed({
        list: document.getElementById('reviews-list'),
        summary: document.getElementById('reviews-summary'),
        moreButton: document.getElementById('reviews-more'),
        gameId,
    });

    // Форма нужна только покупателю: сервер сообщает, можно ли этому человеку писать отзыв
    const data = await feed.loadMore();
    if (data?.can_review) {
        reviewNote.hidden = true;
        reviewForm.hidden = false;
    } else if (data && !data.logged_in) {
        reviewNote.replaceChildren(
            el('a', { href: `login.html?next=game.html%3Fid%3D${gameId}`, text: 'Войдите' }),
            ' в аккаунт, чтобы оставить отзыв. Писать отзывы могут только покупатели игры.');
    } else if (data) {
        reviewNote.textContent = 'Отзыв может оставить только тот, кто купил эту игру.';
    } else {
        reviewNote.textContent = 'Форма отзыва появится, когда список загрузится.';
    }

    const button = reviewForm.querySelector('button[type="submit"]');
    reviewForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        reviewMessage.textContent = '';
        button.disabled = true;
        const formData = new FormData(reviewForm);
        try {
            const review = await api(`/api/games/${gameId}/reviews`, {
                body: { rating: Number(formData.get('rating')), text: formData.get('text') },
            });
            feed.add(review);
            reviewForm.elements.text.value = '';
            showMessage(reviewMessage, 'Спасибо за отзыв!', 'success');
        } catch (error) {
            showMessage(reviewMessage, error.message);
            focusField(reviewForm, error.field);
        } finally {
            button.disabled = false;
        }
    });
}

const id = Number(new URLSearchParams(location.search).get('id'));

try {
    if (!Number.isInteger(id) || id < 1) throw new Error('Такой игры нет в каталоге');
    showGame(await api(`/api/games/${id}`));
    showReviews(id);
} catch (error) {
    title.textContent = 'Игра не найдена';
    description.textContent = error.message;
}
