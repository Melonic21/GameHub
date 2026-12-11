// Чистые функции для корзины и заказа: не трогают страницу и браузер, поэтому легко проверяются.

// Складывает строки корзины с одинаковым id. Количество обрезается сверху до maxQuantity,
// игры с суммой меньше 1 в результат не попадают. Исходный массив не меняется.
export function mergeCart(items, maxQuantity) {
    const sums = new Map();
    for (const { id, quantity } of items) {
        sums.set(id, (sums.get(id) ?? 0) + quantity);
    }
    return [...sums]
        .filter(([, quantity]) => quantity >= 1)
        .map(([id, quantity]) => ({ id, quantity: Math.min(quantity, maxQuantity) }))
        .sort((a, b) => a.id - b.id);
}

const MIN_ORDER_QUANTITY = 1;
const MAX_ORDER_QUANTITY = 10;

// Считает сумму заказа по ценам каталога, а не по тем, что пришли вместе со строками.
export function orderTotal(lines, catalog) {
    const quantities = new Map();
    for (const { gameId, quantity } of lines) {
        quantities.set(gameId, (quantities.get(gameId) ?? 0) + quantity);
    }
    const games = new Map(catalog.map((game) => [game.id, game]));

    for (const gameId of quantities.keys()) {
        if (!games.has(gameId)) return { ok: false, reason: 'unknown', gameId };
    }
    for (const [gameId, quantity] of quantities) {
        if (quantity < MIN_ORDER_QUANTITY || quantity > MAX_ORDER_QUANTITY) {
            return { ok: false, reason: 'quantity', gameId };
        }
    }

    const items = [...quantities]
        .sort(([a], [b]) => a - b)
        .map(([gameId, quantity]) => {
            const game = games.get(gameId);
            return { gameId, title: game.title, quantity, lineTotal: game.price * quantity };
        });
    return { ok: true, total: items.reduce((sum, item) => sum + item.lineTotal, 0), items };
}
