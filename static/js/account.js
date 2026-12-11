import {
    api, clearCart, el, focusField, formatDate, formatPrice, gameImage, getCurrentUser,
    PLATFORMS, showMessage, toast,
} from './common.js';

const library = document.getElementById('library');
const ordersList = document.getElementById('orders');
const feedbackList = document.getElementById('feedback');

function goToLogin() {
    location.replace('login.html?next=account.html');
}

// ---------- Выход ----------

function bindLogout(buttonId, endpoint) {
    const button = document.getElementById(buttonId);
    const message = document.getElementById('logout-message');
    button.addEventListener('click', async () => {
        message.textContent = '';
        button.disabled = true;
        try {
            await api(endpoint, { method: 'POST' });
        } catch (error) {
            if (error.status !== 401) { // 401 значит, что сессия уже закрыта: выходить не от чего
                showMessage(message, `Не удалось выйти: ${error.message}`);
                button.disabled = false;
                return;
            }
        }
        clearCart();
        location.href = 'index.html';
    });
}

// ---------- Смена пароля ----------

function bindPasswordForm() {
    const form = document.getElementById('password-form');
    const message = document.getElementById('password-message');
    const button = form.querySelector('button[type="submit"]');

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        message.textContent = '';
        button.disabled = true;
        const data = new FormData(form);
        try {
            await api('/api/password', {
                body: { current_password: data.get('current_password'), new_password: data.get('new_password') },
            });
            form.reset();
            showMessage(message, 'Пароль изменён. На других устройствах выполнен выход.', 'success');
        } catch (error) {
            if (error.status === 401) return goToLogin();
            showMessage(message, error.message);
            focusField(form, error.field);
        } finally {
            button.disabled = false;
        }
    });
}

// ---------- Библиотека, заказы, обращения ----------

// Одна игра, купленная несколько раз, превращается в одну карточку с суммой копий и всеми ключами
function collectLibrary(orders) {
    const owned = new Map();
    for (const order of orders) {
        for (const item of order.items) {
            const entry = owned.get(item.game_id) ?? { ...item, quantity: 0, keys: [] };
            entry.quantity += item.quantity;
            entry.keys.push(...item.keys);
            owned.set(item.game_id, entry);
        }
    }
    return [...owned.values()];
}

function createLibraryCard(entry) {
    const href = `game.html?id=${entry.game_id}`;
    const image = gameImage(entry.image, entry.title);
    const title = entry.available ? el('a', { href, text: entry.title }) : document.createTextNode(entry.title);

    return el('article', { class: 'game-card' },
        entry.available
            ? el('a', { class: 'game-card-image', href, tabindex: '-1', 'aria-hidden': 'true' }, image)
            : el('div', { class: 'game-card-image' }, image),
        el('div', { class: 'game-card-body' },
            el('h3', {}, title),
            el('p', { class: 'game-meta', text: `${PLATFORMS[entry.platform]} · копий: ${entry.quantity}` }),
            entry.available ? '' : el('p', { class: 'game-meta', text: 'Больше не продаётся' }),
            el('details', { class: 'keys' },
                el('summary', { text: `Ключи активации (${entry.keys.length})` }),
                el('ul', {}, ...entry.keys.map((key) => el('li', {}, el('code', { text: key })))))));
}

function createOrder(order) {
    return el('article', { class: 'order' },
        el('div', { class: 'order-head' },
            el('strong', { text: `Заказ № ${order.id}` }),
            el('span', { class: 'muted', text: formatDate(order.created_at) })),
        el('ul', { class: 'order-items' },
            ...order.items.map((item) => el('li', {},
                el('span', { text: `${item.title} × ${item.quantity}` }),
                el('span', { text: formatPrice(item.price * item.quantity) })))),
        el('p', { class: 'price', text: `Итого: ${formatPrice(order.total)}` }));
}

function createFeedback(item) {
    return el('article', { class: 'order' },
        el('div', { class: 'order-head' },
            el('strong', { text: `Обращение № ${item.id}` }),
            el('span', { class: 'muted', text: formatDate(item.created_at) })),
        el('p', { text: item.message }));
}

// Ошибка загрузки — это ошибка, а не «ничего нет»
async function fillSection(container, load, render, emptyText) {
    try {
        const data = await load();
        container.replaceChildren(...(data.length === 0 ? [el('p', { class: 'empty', text: emptyText })] : render(data)));
    } catch (error) {
        if (error.status === 401) return goToLogin();
        container.replaceChildren(el('p', { class: 'empty is-error', text: `Не удалось загрузить данные. ${error.message}` }));
    }
}

async function main() {
    let user;
    try {
        user = await getCurrentUser();
    } catch (error) {
        document.querySelectorAll('main section').forEach((section) => { section.hidden = true; });
        document.querySelector('main').append(el('p', { class: 'empty is-error', text: error.message }));
        return;
    }
    if (!user) return goToLogin();

    document.getElementById('profile-name').textContent = user.username;
    document.getElementById('profile-email').textContent = user.email;
    bindLogout('logout-btn', '/api/logout');
    bindLogout('logout-all-btn', '/api/logout-all');
    bindPasswordForm();

    const lastOrder = sessionStorage.getItem('gamehub_last_order');
    if (lastOrder) {
        sessionStorage.removeItem('gamehub_last_order');
        try {
            const { id, total } = JSON.parse(lastOrder);
            toast(`Заказ № ${id} оформлен на сумму ${formatPrice(total)}`);
        } catch {
            // Запись повреждена: просто не показываем сообщение
        }
    }

    const orders = api('/api/orders/me'); // один запрос на два раздела
    await Promise.all([
        fillSection(library, () => orders, (data) => collectLibrary(data).map(createLibraryCard), 'Вы пока ничего не купили.'),
        fillSection(ordersList, () => orders, (data) => data.map(createOrder), 'Заказов пока нет.'),
        fillSection(feedbackList, () => api('/api/feedback/me'), (data) => data.map(createFeedback), 'Обращений пока нет.'),
    ]);
}

main();
