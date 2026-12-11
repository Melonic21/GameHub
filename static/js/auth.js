import { api, focusField, getCurrentUser, showMessage } from './common.js';

// После входа возвращаем человека на страницу, с которой он пришёл (только на свои страницы)
const nextParam = new URLSearchParams(location.search).get('next') ?? '';
const nextPage = /^[a-z]+\.html(\?[\w=&]*)?$/.test(nextParam) ? nextParam : 'account.html';

function bindForm(formId, endpoint, buildBody) {
    const form = document.getElementById(formId);
    const message = form.querySelector('.form-message');
    const button = form.querySelector('button[type="submit"]');

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        message.textContent = '';
        button.disabled = true;
        try {
            await api(endpoint, { body: buildBody(new FormData(form)) });
            location.href = nextPage;
        } catch (error) {
            showMessage(message, error.message);
            focusField(form, error.field);
            button.disabled = false;
        }
    });
}

bindForm('login-form', '/api/login', (data) => ({
    login: data.get('login'),
    password: data.get('password'),
}));

bindForm('register-form', '/api/register', (data) => ({
    username: data.get('username'),
    email: data.get('email'),
    password: data.get('password'),
}));

try {
    if (await getCurrentUser()) location.replace(nextPage);
} catch {
    // Сервер недоступен: формы всё равно показываются, ошибку человек увидит при отправке
}
