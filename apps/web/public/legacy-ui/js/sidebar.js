/**
 * Basir-OSINT — الشريط الجانبي
 * التنقل يُدار من tabs.js؛ إخفاء عناصر Admin-only لغير الأدمن.
 */
(function () {
  'use strict';

  function applyAdminOnlyNav() {
    var roleEl = document.getElementById('user-role');
    var role = (roleEl && roleEl.textContent || '').trim().toLowerCase();
    var isAdmin = role === 'أدمن' || role === 'admin';
    var items = document.querySelectorAll('.nav-item[data-admin-only]');
    for (var i = 0; i < items.length; i++) {
      items[i].classList.toggle('hidden', !isAdmin);
    }
  }

  function setSidebarOpen(open) {
    var sidebar = document.getElementById('sidebar');
    var overlay = document.getElementById('sidebar-overlay');
    if (sidebar) sidebar.classList.toggle('open', !!open);
    if (overlay) overlay.classList.toggle('open', !!open);
    document.body.classList.toggle('sidebar-open', !!open);
    if (overlay) overlay.setAttribute('aria-hidden', open ? 'false' : 'true');
  }

  function bindSidebarToggle() {
    var btn = document.getElementById('btn-sidebar');
    var overlay = document.getElementById('sidebar-overlay');
    var sidebar = document.getElementById('sidebar');
    if (!btn || !sidebar) return;

    btn.addEventListener('click', function () {
      var isOpen = sidebar.classList.contains('open');
      setSidebarOpen(!isOpen);
    });

    if (overlay) {
      overlay.addEventListener('click', function () {
        setSidebarOpen(false);
      });
    }

    // Close drawer after selecting a tab (mobile UX)
    var nav = sidebar.querySelector('.nav');
    if (nav) {
      nav.addEventListener('click', function (e) {
        var t = e.target;
        var navItem = t && t.closest ? t.closest('.nav-item') : null;
        if (navItem) {
          setSidebarOpen(false);
        }
      });
    }

    // Escape closes drawer
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') setSidebarOpen(false);
    });
  }

  window.initSidebar = function () {
    applyAdminOnlyNav();
    bindSidebarToggle();
  };

  window.applyAdminOnlyNav = applyAdminOnlyNav;
})();
