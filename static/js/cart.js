import {
    api, clearCart, el, formatPrice, formatUsd, gameImage, getCart, getUsdRate,
    MAX_QUANTITY, onCartChange, PLATFORMS, saveCart, toast,
} from './common.js';
import { orderTotal } from './cart-utils.js';

const content = document.getElementById('cart-content');
const emptyNote = document.getElementById('cart-empty');
const list = document.getElementById('cart-list');
const totalText = document.getElementById('cart-total');
const totalUsd = document.getElementById('cart-total-usd');
const checkoutButton = document.getElementById('checkout-btn');

let games = new Map();
let usdRate = null;
let submitting = false;

// Корзину могли изменить в другой вкладке, поэтому всегда читаем её заново
// и пропускаем игры, которых уже нет в каталоге
function currentCart() {
    return getCart().filter((item) => games.has(item.id));
}

function changeQuantity(id, delta) {
    const cart = getCart();
    const item = cart.find((entry) => entry.id === id);
    if (item) {
        item.quantity = Math.min(Math.max(item.quantity + delta, 1), MAX_QUANTITY);
        saveCart(cart);
    }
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
    const cart = currentCart();
    content.hidden = cart.length === 0;
    emptyNote.hidden = cart.length !== 0;

    const result = orderTotal(cart.map((item) => ({ gameId: item.id, quantity: item.quantity })), [...games.values()]);
    list.replaceChildren(...cart.map(createItem));
    totalText.textContent = result.ok ? formatPrice(result.total) : '—';
    totalUsd.textContent = result.ok && usdRate ? formatUsd(result.total, usdRate) : '';
}

async function checkout() {
    if (submitting) return; // второй клик, пока первый запрос не закончился
    const cart = currentCart();
    if (cart.length === 0) {
        toast('Корзина пуста. Добавьте игры из каталога');
        return;
    }

    submitting = true;
    checkoutButton.disabled = true;
    let leaving = false;
    try {
        const order = await api('/api/orders', {
            body: { items: cart.map((item) => ({ game_id: item.id, quantity: item.quantity })) },
        });
        // Сумма заказа — та, что посчитал сервер
        sessionStorage.setItem('gamehub_last_order', JSON.stringify(order));
        clearCart();
        leaving = true;
        location.href = 'account.html';
    } catch (error) {
        if (error.status === 401) {
            // На страницу входа отправляем только тогда, когда сервер сказал «не вошли»
            toast('Войдите в аккаунт, чтобы оформить заказ');
            leaving = true;
            setTimeout(() => { location.href = 'login.html?next=cart.html'; }, 1200);
        } else {
            toast(error.message);
        }
    } finally {
        if (!leaving) {
            submitting = false;
            checkoutButton.disabled = false;
        }
    }
}

checkoutButton.addEventListener('click', checkout);
onCartChange(render);

try {
    games = new Map((await api('/api/games')).map((game) => [game.id, game]));
    render();
    usdRate = await getUsdRate();
    render();
} catch (error) {
    emptyNote.hidden = false;
    emptyNote.textContent = `Не удалось загрузить корзину. ${error.message}`;
    content.hidden = true;
}
