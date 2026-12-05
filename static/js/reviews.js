import { api, el, getCurrentUser, showMessage } from './common.js';

const list = document.getElementById('reviews-list');
const form = document.getElementById('review-form');
const message = document.getElementById('review-message');
const button = form.querySelector('button[type="submit"]');

function createReview(review) {
    const stars = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
    return el('article', { class: 'review' },
        el('h3', { text: review.author }),
        el('span', { class: 'stars', 'aria-label': `Оценка: ${review.rating} из 5`, text: stars }),
        el('p', { text: review.text }));
}

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    message.textContent = '';
    button.disabled = true;

    const data = new FormData(form);
    try {
        const review = await api('/api/reviews', {
            body: { author: data.get('author'), rating: Number(data.get('rating')), text: data.get('text') },
        });
        list.prepend(createReview(review));
        form.elements.text.value = '';
        showMessage(message, 'Спасибо за отзыв!', 'success');
    } catch (error) {
        showMessage(message, error.message);
    } finally {
        button.disabled = false;
    }
});

try {
    const reviews = await api('/api/reviews');
    list.replaceChildren(...reviews.map(createReview));
} catch (error) {
    list.replaceChildren(el('p', { class: 'empty', text: error.message }));
}

const user = await getCurrentUser();
if (user) form.elements.author.value = user.username;
