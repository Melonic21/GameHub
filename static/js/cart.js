import {
    api, el, formatPrice, formatUsd, gameImage, getCart, getCurrentUser, getUsdRate,
    MAX_QUANTITY, PLATFORMS, saveCart, toast,
} from './common.js';

const content = document.getElementById('cart-content');
const emptyNote = document.getElementById('cart-empty');
const list = document.getElementById('cart-list');
const totalText = document.getElementById('cart-total');
const totalUsd = document.getElementById('cart-total-usd');
const checkoutButton = document.getElementById('checkout-btn');

let games = new Map();
let usdRate = null;

function changeQuantity(id, delta) {
    const cart = getCart();
    const item = cart.find((entry) => entry.id === id);
    item.quantity = Math.min(Math.max(item.quantity + delta, 1), MAX_QUANTITY);
    saveCart(cart);
    render();
}

function removeItem(id) {
    saveCart(getCart().filter((entry) => entry.id !== id));
    render();
}

function createItem(item) {
    const game = games.get(item.id);
    const href = `game.html?id=${game.id}`;
    const quantityButton = (label, text, delta) =>
        el('button', { type: 'button', 'aria-label': `${label}: ${game.title}`, text, onclick: () => changeQuantity(game.id, delta) });

    return el('li', { class: 'cart-item' },
        gameImage(game.image, game.title),
        el('div', { class: 'cart-item-info' },
            el('a', { href, text: game.title }),
            el('p', { text: `${PLATFORMS[game.platform]} · ${formatPrice(game.price)}` })),
        el('div', { class: 'qty' },
            quantityButton('Уменьшить количество', '−', -1),
            el('span', { text: String(item.quantity), 'aria-label': `Количество: ${item.quantity}` }),
            quantityButton('Увеличить количество', '+', 1)),
        el('strong', { class: 'price', text: formatPrice(game.price * item.quantity) }),
        el('button', {
            class: 'icon-btn',
            type: 'button',
            'aria-label': `Удалить из корзины: ${game.title}`,
            text: '✕',
            onclick: () => removeItem(game.id),
        }));
}

function render() {
    const cart = getCart();
    content.hidden = cart.length === 0;
    emptyNote.hidden = cart.length !== 0;

    const total = cart.reduce((sum, item) => sum + games.get(item.id).price * item.quantity, 0);
    list.replaceChildren(...cart.map(createItem));
    totalText.textContent = formatPrice(total);
    totalUsd.textContent = usdRate ? formatUsd(total, usdRate) : '';
}

async function checkout() {
    const cart = getCart();
    if (cart.length === 0) return;

    if (!(await getCurrentUser())) {
        toast('Войдите в аккаунт, чтобы оформить заказ');
        setTimeout(() => { location.href = 'login.html?next=cart.html'; }, 1200);
        return;
    }

    checkoutButton.disabled = true;
    try {
        await api('/api/orders', { body: { items: cart.map((item) => ({ game_id: item.id, quantity: item.quantity })) } });
        saveCart([]);
        location.href = 'account.html?ordered=1';
    } catch (error) {
        toast(error.message);
        checkoutButton.disabled = false;
    }
}

checkoutButton.addEventListener('click', checkout);

try {
    games = new Map((await api('/api/games')).map((game) => [game.id, game]));
    // Убираем из корзины игры, которых больше нет в каталоге
    const cart = getCart();
    const actual = cart.filter((item) => games.has(item.id));
    if (actual.length !== cart.length) saveCart(actual);

    render();
    usdRate = await getUsdRate();
    render();
} catch (error) {
    emptyNote.hidden = false;
    emptyNote.textContent = error.message;
    content.hidden = true;
}
