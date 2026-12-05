import { api, showMessage } from './common.js';

const form = document.getElementById('feedback-form');
const message = document.getElementById('feedback-message');
const button = form.querySelector('button[type="submit"]');

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    message.textContent = '';
    button.disabled = true;
    try {
        await api('/api/feedback', { body: Object.fromEntries(new FormData(form)) });
        form.reset();
        showMessage(message, 'Сообщение отправлено. Мы ответим на указанную почту.', 'success');
    } catch (error) {
        showMessage(message, error.message);
    } finally {
        button.disabled = false;
    }
});
