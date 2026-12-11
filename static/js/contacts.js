import { api, focusField, getCurrentUser, showMessage } from './common.js';

const form = document.getElementById('feedback-form');
const message = document.getElementById('feedback-message');
const hint = document.getElementById('feedback-hint');
const button = form.querySelector('button[type="submit"]');

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    message.textContent = '';
    button.disabled = true;
    try {
        await api('/api/feedback', { body: Object.fromEntries(new FormData(form)) });
        form.elements.message.value = '';
        showMessage(message, 'Сообщение отправлено. Мы ответим на указанную почту.', 'success');
    } catch (error) {
        showMessage(message, error.message);
        focusField(form, error.field);
    } finally {
        button.disabled = false;
    }
});

try {
    const user = await getCurrentUser();
    if (user) {
        form.elements.name.value = user.username;
        form.elements.email.value = user.email;
        hint.textContent = 'Обращение сохранится в вашем личном кабинете.';
    } else {
        hint.textContent = 'Войдите в аккаунт, и ваши обращения будут видны в личном кабинете.';
    }
} catch {
    hint.textContent = '';
}
