import { api, createGameCard, el } from './common.js';

const container = document.getElementById('popular-games');

try {
    const games = await api('/api/games');
    const popular = games.sort((a, b) => b.popularity - a.popularity).slice(0, 6);
    container.replaceChildren(...popular.map(createGameCard));
} catch (error) {
    container.replaceChildren(el('p', { class: 'empty', text: error.message }));
}
