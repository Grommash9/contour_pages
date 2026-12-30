const isStill = matchMedia('(prefers-reduced-motion: reduce)').matches;
const longEnoughToWatch = 350;
const waiting = new Map();

const nameKey = (key, isPlaying) => {
    key.setAttribute('aria-label', isPlaying ? key.dataset.pause : key.dataset.play);
    key.classList.toggle('is-playing', isPlaying);
};

const pictureLoader = new IntersectionObserver(entries => {
    for (const { target: clip, isIntersecting } of entries) {
        if (!isIntersecting) continue;
        clip.poster = clip.dataset.poster;
        pictureLoader.unobserve(clip);
    }
}, { rootMargin: '600px' });

const watcher = new IntersectionObserver(entries => {
    for (const { target: clip, isIntersecting } of entries) {
        clearTimeout(waiting.get(clip));
        if (!isIntersecting) clip.pause();
        else if (!isStill && !clip.dataset.stopped) {
            waiting.set(clip, setTimeout(() => clip.play().catch(() => {}), longEnoughToWatch));
        }
    }
}, { threshold: 0.35 });

for (const key of document.querySelectorAll('.clip-key')) {
    const clip = key.querySelector('video');
    clip.addEventListener('playing', () => nameKey(key, true));
    clip.addEventListener('pause', () => nameKey(key, false));
    key.addEventListener('click', () => {
        clearTimeout(waiting.get(clip));
        if (clip.paused) {
            delete clip.dataset.stopped;
            clip.play();
        } else {
            clip.dataset.stopped = 'yes';
            clip.pause();
        }
    });
    if (clip.dataset.poster) pictureLoader.observe(clip);
    watcher.observe(clip);
}
