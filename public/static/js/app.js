/* Makeup & Mehendi Art — Core UI interactions (accessible, zero dependencies) */
document.addEventListener('DOMContentLoaded', () => {
    // 1. Mobile Navigation Toggle
    const toggle = document.getElementById('navToggle');
    const navLinks = document.getElementById('navLinks');
    if (toggle && navLinks) {
        toggle.addEventListener('click', () => {
            const isOpen = navLinks.classList.toggle('open');
            toggle.setAttribute('aria-expanded', String(isOpen));
        });
    }

    // 2. Dismissible alert banners
    document.querySelectorAll('.alert-close').forEach((btn) => {
        btn.addEventListener('click', () => {
            const alert = btn.closest('.alert');
            if (alert) alert.remove();
        });
    });

    // 3. Portfolio Lightbox
    const lightbox = document.getElementById('portfolioLightbox');
    if (lightbox) {
        const img = document.getElementById('lightboxImg');
        const title = document.getElementById('lightboxTitle');
        const desc = document.getElementById('lightboxDesc');
        const closeBtn = document.getElementById('lightboxClose');

        const closeLightbox = () => {
            lightbox.classList.remove('open');
            document.body.style.overflow = '';
        };

        document.querySelectorAll('[data-lightbox]').forEach((card) => {
            card.addEventListener('click', () => {
                if (!img) return;
                img.src = card.dataset.image || '';
                img.alt = card.dataset.title || '';
                if (title) title.textContent = card.dataset.title || '';
                if (desc) desc.textContent = card.dataset.description || '';
                lightbox.classList.add('open');
                document.body.style.overflow = 'hidden';
            });
        });

        if (closeBtn) closeBtn.addEventListener('click', closeLightbox);
        lightbox.addEventListener('click', (e) => {
            if (e.target === lightbox) closeLightbox();
        });
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && lightbox.classList.contains('open')) closeLightbox();
        });
    }

    // 4. Subtle scroll reveal
    const reveals = document.querySelectorAll('.reveal');
    if ('IntersectionObserver' in window && reveals.length) {
        const observer = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('visible');
                        observer.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.1 }
        );
        reveals.forEach((el) => observer.observe(el));
    } else {
        reveals.forEach((el) => el.classList.add('visible'));
    }
});
