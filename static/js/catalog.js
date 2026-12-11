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

// Фильтры хранятся в адресе: ?q=bethesda&platform=pc&genre=rpg&genre=horror&sort=price-asc
function restoreFilters() {
    const params = new URLSearchParams(location.search);
    const sort = params.get('sort');
    const platform = params.get('platform');
    const genres = params.getAll('genre');

    form.elements.search.value = params.get('q') ?? '';
    if (Object.hasOwn(SORTERS, sort)) form.elements.sort.value = sort;
    if ([...form.elements.platform.options].some((option) => option.value === platform)) {
        form.elements.platform.value = platform;
    }
    for (const box of form.querySelectorAll('input[name="genre"]')) {
        box.checked = genres.includes(box.value);
    }
}

function saveFilters({ search, platform, genres, sort }) {
    const params = new URLSearchParams();
    if (search) params.set('q', search);
    if (platform !== 'all') params.set('platform', platform);
    for (const genre of genres) params.append('genre', genre);
    if (sort !== 'default') params.set('sort', sort);

    const query = params.toString();
    history.replaceState(null, '', query ? `?${query}` : location.pathname);
}

function readFilters() {
    const data = new FormData(form);
    return {
        search: data.get('search').trim(),
        platform: data.get('platform'),
        genres: data.getAll('genre'),
        sort: data.get('sort'),
    };
}

function applyFilters() {
    const filters = readFilters();
    const query = filters.search.toLowerCase();
    saveFilters(filters);

    const result = games
        .filter((game) => `${game.title} ${game.developer}`.toLowerCase().includes(query))
        .filter((game) => filters.platform === 'all' || game.platform === filters.platform)
        .filter((game) => filters.genres.length === 0 || filters.genres.some((genre) => game.genres.includes(genre)))
        .sort(SORTERS[filters.sort]);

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

restoreFilters();
try {
    games = await api('/api/games');
    applyFilters();
} catch (error) {
    counter.textContent = '';
    grid.replaceChildren(el('p', { class: 'empty', text: `Не удалось загрузить каталог. ${error.message}` }));
}
