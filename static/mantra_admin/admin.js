'use strict';
document.addEventListener('DOMContentLoaded', function () {
    const sidebar = document.getElementById('nav-sidebar');

    // Menu button on phones
    const menuButton = document.getElementById('m-menu-btn');
    if (menuButton) {
        if (!sidebar) {
            menuButton.hidden = true;
        }
        menuButton.addEventListener('click', function () {
            const open = document.body.classList.toggle('m-menu-open');
            menuButton.setAttribute('aria-expanded', String(open));
        });
    }

    // Filter box of the side menu
    const filter = document.getElementById('nav-filter');
    if (!sidebar || !filter) {
        return;
    }
    function applyFilter() {
        const text = filter.value.trim().toLowerCase();
        let found = false;
        sidebar.querySelectorAll('.m-nav-group').forEach(function (group) {
            let groupHasMatch = false;
            group.querySelectorAll('.m-nav-item').forEach(function (item) {
                const match = item.textContent.toLowerCase().includes(text);
                item.style.display = match ? '' : 'none';
                groupHasMatch = groupHasMatch || match;
            });
            group.style.display = groupHasMatch ? '' : 'none';
            found = found || groupHasMatch;
        });
        filter.classList.toggle('no-results', !found);
    }
    ['input', 'change', 'keyup'].forEach(function (name) {
        filter.addEventListener(name, applyFilter);
    });
    applyFilter();
});
