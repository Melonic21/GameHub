import { initReviewFeed } from './review-feed.js';

const feed = initReviewFeed({
    list: document.getElementById('reviews-list'),
    summary: document.getElementById('reviews-summary'),
    moreButton: document.getElementById('reviews-more'),
    showGame: true,
});

feed.loadMore();
