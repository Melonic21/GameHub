import { api, createGameCard, el } from './common.js';

const form = document.getElementById('filters-form');
const grid = document.getElementById('games-container');
const counter = document.getElementById('results-count');

const SORTERS = {
    default: (a, b) => a.id - b.id,
    'popular-desc': (a, b) => b.popularity - a.popularity,
    'price-asc': (a, b) => a.price - b.price,
    'price-desc': (a, b) => b.price - a.price,
};

let games = [];

function applyFilters() {
    const data = new FormData(form);
    const search = data.get('search').trim().toLowerCase();
    const platform = data.get('platform');
    const genres = data.getAll('genre');

    const result = games
        .filter((game) => game.title.toLowerCase().includes(search))
        .filter((game) => platform === 'all' || game.platform === platform)
        .filter((game) => genres.length === 0 || genres.some((genre) => game.genres.includes(genre)))
        .sort(SORTERS[data.get('sort')]);

    counter.textContent = `Найдено игр: ${result.length}`;
    if (result.length === 0) {
        grid.replaceChildren(el('p', { class: 'empty', text: 'Ничего не найдено. Попробуйте изменить фильтры.' }));
    } else {
        grid.replaceChildren(...result.map(createGameCard));
    }
}

form.addEventListener('input', applyFilters);
form.addEventListener('submit', (event) => event.preventDefault());
// Событие reset срабатывает до очистки полей, поэтому ждём следующего такта
form.addEventListener('reset', () => setTimeout(applyFilters));

try {
    games = await api('/api/games');
    applyFilters();
} catch (error) {
    grid.replaceChildren(el('p', { class: 'empty', text: error.message }));
}
