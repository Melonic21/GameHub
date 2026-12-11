// Список отзывов с кнопкой «Показать ещё». Используется на странице игры и на странице отзывов.
import { api, el, formatDate } from './common.js';

const PAGE_SIZE = 20;

export function createReview(review, showGame) {
    const heading = el('h3', { text: review.author });
    const info = el('p', { class: 'review-meta' },
        el('span', { class: 'stars', 'aria-label': `Оценка: ${review.rating} из 5`, text: '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating) }),
        el('time', { text: formatDate(review.created_at) }));
    if (showGame) {
        info.append(el('a', { href: `game.html?id=${review.game_id}`, text: review.game_title }));
    }
    return el('article', { class: 'review' }, heading, info, el('p', { text: review.text }));
}

export function initReviewFeed({ list, summary, moreButton, gameId = null, showGame = false }) {
    const reviews = new Map(); // по id: один и тот же отзыв не появится дважды
    let total = 0;
    let offset = 0;
    let loading = false;

    function render() {
        const sorted = [...reviews.values()].sort((a, b) => b.id - a.id);
        list.replaceChildren(...sorted.map((review) => createReview(review, showGame)));
        summary.textContent = total === 0 ? 'Отзывов пока нет.' : `Показано ${reviews.size} из ${total}`;
        moreButton.hidden = offset >= total;
    }

    async function loadMore() {
        if (loading) return null;
        loading = true;
        moreButton.disabled = true;
        try {
            const params = new URLSearchParams({ limit: PAGE_SIZE, offset });
            if (gameId !== null) params.set('game_id', gameId);
            const data = await api(`/api/reviews?${params}`);
            total = data.total;
            offset += data.items.length;
            for (const review of data.items) reviews.set(review.id, review);
            render();
            return data;
        } catch (error) {
            summary.textContent = `Не удалось загрузить отзывы: ${error.message}`;
            moreButton.hidden = false;
            return null;
        } finally {
            loading = false;
            moreButton.disabled = false;
        }
    }

    // Новый отзыв можно добавить в любой момент, даже пока список ещё грузится
    function add(review) {
        if (!reviews.has(review.id)) total += 1;
        reviews.set(review.id, review);
        render();
    }

    moreButton.addEventListener('click', loadMore);
    return { loadMore, add };
}
