// Общие функции для всех страниц: запросы к API, корзина, карточки игр, меню.

export const GENRES = {
    rpg: 'RPG',
    horror: 'Хоррор',
    action: 'Экшен',
    jrpg: 'JRPG',
    survival: 'Выживание',
    adventures: 'Приключения',
    shooter: 'Шутер',
    stealth: 'Стелс',
};

export const PLATFORMS = { pc: 'PC', ps4: 'PS4', ps5: 'PS5' };

const CART_KEY = 'gamehub_cart';
const MAX_QUANTITY = 10;

// ---------- Запросы к серверу ----------

export async function api(path, options = {}) {
    const init = { credentials: 'same-origin', ...options };
    if (options.body !== undefined) {
        init.method = options.method || 'POST';
        init.headers = { 'Content-Type': 'application/json' };
        init.body = JSON.stringify(options.body);
    }

    let response;
    try {
        response = await fetch(path, init);
    } catch {
        throw new Error('Нет связи с сервером. Проверьте, что он запущен.');
    }

    let data = null;
    try {
        data = await response.json();
    } catch {
        // Ответ без тела — это нормально, data останется null
    }
    if (!response.ok) {
        throw new Error(data?.detail || `Ошибка сервера (${response.status})`);
    }
    return data;
}

export async function getCurrentUser() {
    try {
        return await api('/api/me');
    } catch {
        return null;
    }
}

// Курс рубля к доллару из внешнего API (ключ не нужен). При ошибке возвращает null.
export async function getUsdRate() {
    const cached = sessionStorage.getItem('usd_rate');
    if (cached) return Number(cached);

    try {
        const response = await fetch('https://open.er-api.com/v6/latest/RUB');
        if (!response.ok) return null;
        const rate = (await response.json())?.rates?.USD;
        if (typeof rate !== 'number') return null;
        sessionStorage.setItem('usd_rate', String(rate));
        return rate;
    } catch {
        return null;
    }
}

// ---------- Помощники для интерфейса ----------

// Создаёт DOM-элемент. Текст вставляется через textContent, поэтому данные из базы безопасны.
export function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
        if (key === 'class') node.className = value;
        else if (key === 'text') node.textContent = value;
        else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
        else node.setAttribute(key, value);
    }
    node.append(...children);
    return node;
}

export function formatPrice(rub) {
    return `${rub.toLocaleString('ru-RU')} ₽`;
}

export function formatUsd(rub, rate) {
    return `≈ ${(rub * rate).toFixed(2)} $`;
}

export function toast(message) {
    let box = document.getElementById('toast');
    if (!box) {
        box = el('div', { id: 'toast', class: 'toast', role: 'status' });
        document.body.append(box);
    }
    box.textContent = message;
    box.classList.add('visible');
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => box.classList.remove('visible'), 2500);
}

export function showMessage(node, text, type = 'error') {
    node.textContent = text;
    node.classList.toggle('is-error', type === 'error');
    node.classList.toggle('is-success', type === 'success');
}

const PLACEHOLDER = 'data:image/svg+xml,' + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400">' +
    '<rect width="300" height="400" fill="#2b354a"/>' +
    '<text x="150" y="205" fill="#a0aec0" font-family="sans-serif" font-size="20" text-anchor="middle">Нет обложки</text>' +
    '</svg>'
);

export function gameImage(imageFile, title) {
    const img = el('img', {
        src: `images/${encodeURI(imageFile)}`,
        alt: `Обложка игры ${title}`,
        loading: 'lazy',
    });
    img.addEventListener('error', () => { img.src = PLACEHOLDER; }, { once: true });
    return img;
}

// ---------- Корзина (хранится в браузере: id игры и количество) ----------

export function getCart() {
    try {
        const cart = JSON.parse(localStorage.getItem(CART_KEY));
        return Array.isArray(cart) ? cart : [];
    } catch {
        return [];
    }
}

export function saveCart(cart) {
    localStorage.setItem(CART_KEY, JSON.stringify(cart));
    updateCartBadge();
}

export function addToCart(gameId) {
    const cart = getCart();
    const item = cart.find((entry) => entry.id === gameId);
    if (item) {
        item.quantity = Math.min(item.quantity + 1, MAX_QUANTITY);
    } else {
        cart.push({ id: gameId, quantity: 1 });
    }
    saveCart(cart);
}

export function updateCartBadge() {
    const badge = document.getElementById('cart-count');
    if (!badge) return;
    const count = getCart().reduce((sum, item) => sum + item.quantity, 0);
    badge.textContent = count;
    badge.hidden = count === 0;
}

export { MAX_QUANTITY };

// ---------- Карточка игры ----------

export function createGameCard(game) {
    const href = `game.html?id=${game.id}`;
    const meta = [PLATFORMS[game.platform], ...game.genres.map((genre) => GENRES[genre] ?? genre)].join(' · ');

    const addButton = el('button', {
        class: 'btn btn-small',
        type: 'button',
        text: 'В корзину',
        onclick: () => {
            addToCart(game.id);
            toast(`«${game.title}» добавлена в корзину`);
        },
    });

    return el('article', { class: 'game-card' },
        el('a', { class: 'game-card-image', href, tabindex: '-1', 'aria-hidden': 'true' },
            gameImage(game.image, game.title)),
        el('div', { class: 'game-card-body' },
            el('h3', {}, el('a', { href, text: game.title })),
            el('p', { class: 'game-meta', text: meta }),
            el('div', { class: 'game-card-footer' },
                el('strong', { class: 'price', text: formatPrice(game.price) }),
                addButton)));
}

// ---------- Меню: счётчик корзины и ссылка на аккаунт ----------

async function initNav() {
    updateCartBadge();
    const link = document.getElementById('account-link');
    if (!link) return;
    const user = await getCurrentUser();
    if (user) {
        link.textContent = user.username;
        link.href = 'account.html';
    }
}

initNav();
