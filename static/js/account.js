import { api, el, formatPrice, gameImage, getCurrentUser, PLATFORMS, toast } from './common.js';

const library = document.getElementById('library');
const ordersList = document.getElementById('orders');

function formatDate(value) {
    // SQLite хранит время в UTC в виде «2026-11-13 10:00:00»
    return new Date(value.replace(' ', 'T') + 'Z').toLocaleDateString('ru-RU', {
        day: 'numeric', month: 'long', year: 'numeric',
    });
}

function createLibraryCard(item) {
    const href = `game.html?id=${item.game_id}`;
    return el('article', { class: 'game-card' },
        el('a', { class: 'game-card-image', href, tabindex: '-1', 'aria-hidden': 'true' },
            gameImage(item.image, item.title)),
        el('div', { class: 'game-card-body' },
            el('h3', {}, el('a', { href, text: item.title })),
            el('p', { class: 'game-meta', text: PLATFORMS[item.platform] })));
}

function createOrder(order) {
    return el('li', { class: 'order' },
        el('div', { class: 'order-head' },
            el('strong', { text: `Заказ № ${order.id}` }),
            el('span', { class: 'muted', text: formatDate(order.created_at) })),
        el('ul', { class: 'order-items' },
            ...order.items.map((item) => el('li', {},
                el('span', { text: `${item.title} × ${item.quantity}` }),
                el('span', { text: formatPrice(item.price * item.quantity) })))),
        el('p', { class: 'price', text: `Итого: ${formatPrice(order.total)}` }));
}

async function main() {
    const user = await getCurrentUser();
    if (!user) {
        location.replace('login.html?next=account.html');
        return;
    }

    document.getElementById('profile-name').textContent = user.username;
    document.getElementById('profile-email').textContent = user.email;

    document.getElementById('logout-btn').addEventListener('click', async () => {
        await api('/api/logout', { method: 'POST' });
        location.href = 'index.html';
    });

    if (new URLSearchParams(location.search).has('ordered')) {
        toast('Заказ оформлен. Игры добавлены в вашу библиотеку');
    }

    try {
        const orders = await api('/api/orders/me');

        const owned = new Map();
        for (const order of orders) {
            for (const item of order.items) owned.set(item.game_id, item);
        }

        if (owned.size === 0) {
            library.replaceChildren(el('p', { class: 'empty', text: 'Вы пока ничего не купили.' }));
            ordersList.replaceChildren(el('li', { class: 'empty', text: 'Заказов пока нет.' }));
            return;
        }
        library.replaceChildren(...[...owned.values()].map(createLibraryCard));
        ordersList.replaceChildren(...orders.map(createOrder));
    } catch (error) {
        library.replaceChildren(el('p', { class: 'empty', text: error.message }));
    }
}

main();
