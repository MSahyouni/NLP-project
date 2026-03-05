/**
 * Basir-OSINT — نقطة الدخول
 */
(function () {
  'use strict';

  var AUTH_DISABLED = !!(window.BASIR_CONFIG && window.BASIR_CONFIG.AUTH_DISABLED);

  var loginModal = document.getElementById('login-modal');
  var loginForm = document.getElementById('login-form');
  var loginError = document.getElementById('login-error');
  var btnLogout = document.getElementById('btn-logout');
  var userLabel = document.getElementById('user-label');
  
  // Top Bar elements
  var modeBadge = document.getElementById('mode-badge');
  var lastUpdate = document.getElementById('last-update');
  var systemHealth = document.getElementById('system-health');
  var healthDot = systemHealth ? systemHealth.querySelector('.health-dot') : null;
  var healthText = systemHealth ? systemHealth.querySelector('.health-text') : null;
  var userRole = document.getElementById('user-role');
  var btnTheme = document.getElementById('btn-theme');

  // =========================
  // Location display (Arabic-first)
  // =========================
  function _normalizeLocKey(s) {
    if (!s) return '';
    return String(s)
      .trim()
      .toLowerCase()
      .replace(/[.,()/\[\]{}]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function _hasArabicLetters(s) {
    return /[\u0600-\u06FF]/.test(String(s || ''));
  }

  // Common geo names mapping (display only)
  var _LOC_AR_MAP = {
    // Countries / regions
    'united states': 'الولايات المتحدة',
    'united states of america': 'الولايات المتحدة',
    'usa': 'الولايات المتحدة',
    'u s a': 'الولايات المتحدة',
    'us': 'الولايات المتحدة',
    'u s': 'الولايات المتحدة',
    'america': 'أمريكا',
    'uk': 'المملكة المتحدة',
    'u k': 'المملكة المتحدة',
    'united kingdom': 'المملكة المتحدة',
    'britain': 'بريطانيا',
    'england': 'إنجلترا',
    'france': 'فرنسا',
    'germany': 'ألمانيا',
    'russia': 'روسيا',
    'ukraine': 'أوكرانيا',
    'turkey': 'تركيا',
    'iran': 'إيران',
    'iraq': 'العراق',
    'syria': 'سوريا',
    'lebanon': 'لبنان',
    'southern lebanon': 'جنوب لبنان',
    'south lebanon': 'جنوب لبنان',
    'south of lebanon': 'جنوب لبنان',
    'palestine': 'فلسطين',
    'israel': 'إسرائيل',
    'venezuela': 'فنزويلا',
    'china': 'الصين',
    'uae': 'الإمارات',
    'united arab emirates': 'الإمارات',
    'saudi arabia': 'السعودية',
    'egypt': 'مصر',
    'qatar': 'قطر',
    'jordan': 'الأردن',
    'yemen': 'اليمن',
    'libya': 'ليبيا',
    'tunisia': 'تونس',
    'algeria': 'الجزائر',
    'morocco': 'المغرب',
    'sudan': 'السودان',
    // Cities / hotspots
    'washington': 'واشنطن',
    'new york': 'نيويورك',
    'london': 'لندن',
    'paris': 'باريس',
    'berlin': 'برلين',
    'moscow': 'موسكو',
    'kyiv': 'كييف',
    'kiev': 'كييف',
    'beijing': 'بكين',
    'ankara': 'أنقرة',
    'istanbul': 'إسطنبول',
    'tehran': 'طهران',
    'baghdad': 'بغداد',
    'beirut': 'بيروت',
    'damascus': 'دمشق',
    'aleppo': 'حلب',
    'gaza': 'غزة',
    'jerusalem': 'القدس',
    'ramallah': 'رام الله',
    'riyadh': 'الرياض',
    'cairo': 'القاهرة',
    'dubai': 'دبي',
    'abu dhabi': 'أبوظبي',
    'doha': 'الدوحة',
  };

  window.toArabicLocationName = function (name) {
    if (!name) return name;
    var s = String(name).trim();
    if (!s) return s;
    if (_hasArabicLetters(s)) return s;

    var key = _normalizeLocKey(s);
    var mapped = _LOC_AR_MAP[key];
    if (mapped) return mapped;

    // Best-effort: try splitting on commas and map first part
    if (key.indexOf(',') !== -1) {
      var first = _normalizeLocKey(key.split(',')[0]);
      if (_LOC_AR_MAP[first]) return _LOC_AR_MAP[first];
    }

    // If unknown, keep original (display-only fallback).
    return s;
  };

  function applyTheme(theme) {
    var t = (theme === 'dark') ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', t);
    try { localStorage.setItem('basir_theme', t); } catch (e) {}
    if (btnTheme) btnTheme.textContent = (t === 'dark') ? 'مظهر: داكن' : 'مظهر: فاتح';
  }

  function initTheme() {
    var saved = null;
    try { saved = localStorage.getItem('basir_theme'); } catch (e) {}
    if (!saved) {
      saved = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
    }
    applyTheme(saved);
    if (btnTheme && !btnTheme.__bound) {
      btnTheme.__bound = true;
      btnTheme.addEventListener('click', function () {
        var cur = document.documentElement.getAttribute('data-theme') || 'light';
        applyTheme(cur === 'dark' ? 'light' : 'dark');
      });
    }
  }

  function updateConnection(ok) {
    if (!healthDot || !healthText) return;
    if (ok) {
      healthDot.className = 'health-dot green';
      healthText.textContent = 'صحي';
    } else {
      healthDot.className = 'health-dot red';
      healthText.textContent = 'خطأ';
    }
  }

  function updateLastUpdate() {
    if (!lastUpdate) return;
    var now = new Date();
    var timeStr = now.toLocaleTimeString('ar-SA', { hour: '2-digit', minute: '2-digit' });
    lastUpdate.textContent = 'آخر تحديث: ' + timeStr;
  }

  window.setLastUpdateTime = function () {
    updateLastUpdate();
  };

  var currentUserRole = null;
  
  function updateUserRole(role) {
    if (!userRole) return;
    userRole.textContent = role || '—';
    currentUserRole = role;
    
    // Executive Mode: إخفاء/إظهار العناصر حسب الدور
    if (role === 'executive') {
      enableExecutiveMode();
    } else {
      disableExecutiveMode();
    }
  }
  
  function enableExecutiveMode() {
    // إخفاء التبويبات غير الضرورية
    var hiddenTabs = ['documents', 'ai-review', 'profiles', 'stability', 'settings'];
    hiddenTabs.forEach(function(tab) {
      var navItem = document.querySelector('.nav-item[data-tab="' + tab + '"]');
      if (navItem) navItem.style.display = 'none';
    });
    
    // إخفاء أزرار Review/Details في Alerts
    document.body.classList.add('executive-mode');
  }
  
  function disableExecutiveMode() {
    var hiddenTabs = ['documents', 'ai-review', 'profiles', 'stability', 'settings'];
    hiddenTabs.forEach(function(tab) {
      var navItem = document.querySelector('.nav-item[data-tab="' + tab + '"]');
      if (navItem) navItem.style.display = '';
    });
    
    document.body.classList.remove('executive-mode');
  }
  
  // Expose for other modules (e.g., auth.js) if needed
  window.updateUserRole = updateUserRole;

  function checkHealth() {
    return window.apiRequest('/health').then(function () {
      updateConnection(true);
      return true;
    }).catch(function () {
      updateConnection(false);
      return false;
    });
  }

  /**
   * تحديث AI Status
   */
  function updateAIStatus() {
    var aiStatus = document.getElementById('ai-status');
    var aiStatusDot = aiStatus ? aiStatus.querySelector('.ai-status-dot') : null;
    var aiStatusText = aiStatus ? aiStatus.querySelector('.ai-status-text') : null;
    
    if (!aiStatus || !aiStatusDot || !aiStatusText) return;
    
    // محاولة جلب AI Status
    window.apiRequest('/ai/status')
      .then(function (status) {
        var aiStatusValue = status.status || 'unknown';
        var aiStatusClass = '';
        var aiStatusLabel = '';
        
        if (aiStatusValue === 'ok' || aiStatusValue === 'active') {
          aiStatusClass = 'green';
          aiStatusLabel = 'AI: OK';
        } else if (aiStatusValue === 'degraded') {
          aiStatusClass = 'yellow';
          aiStatusLabel = 'AI: Degraded';
        } else if (aiStatusValue === 'disabled' || aiStatusValue === 'unavailable') {
          aiStatusClass = 'red';
          aiStatusLabel = 'AI: Disabled';
        } else {
          aiStatusClass = 'gray';
          aiStatusLabel = 'AI: —';
        }
        
        aiStatusDot.className = 'ai-status-dot ' + aiStatusClass;
        aiStatusText.textContent = aiStatusLabel;
        
        // إضافة remaining budget إذا كان متوفراً
        if (status.remaining_budget !== undefined && status.remaining_budget !== null) {
          aiStatusText.textContent += ' (' + status.remaining_budget + ')';
        }
      })
      .catch(function (err) {
        // Fallback: افتراض أن AI متاح
        if (aiStatusDot) aiStatusDot.className = 'ai-status-dot green';
        if (aiStatusText) aiStatusText.textContent = 'AI: OK';
      });
  }
  
  // تحديث AI Status كل 30 ثانية
  if (window.apiRequest) {
    updateAIStatus();
    setInterval(updateAIStatus, 30000);
  }

  window.showLoginModal = function (errorMessage) {
    if (loginModal) loginModal.classList.add('open');
    if (loginError) {
      if (errorMessage) {
        loginError.textContent = errorMessage;
        loginError.style.display = 'block';
      } else {
        loginError.textContent = '';
        loginError.style.display = 'none';
      }
    }
  };

  window.hideLoginModal = function () {
    if (loginModal) loginModal.classList.remove('open');
  };

  function ensureAuth() {
    function _retry(fn, attempts, delayMs) {
      attempts = attempts || 20;
      delayMs = delayMs || 50;
      try {
        if (typeof fn === 'function') {
          fn();
          return;
        }
      } catch (e) {
        // If init throws due to partial script load, retry a few times.
      }
      if (attempts <= 0) return;
      setTimeout(function () {
        _retry(fn, attempts - 1, delayMs);
      }, delayMs);
    }

    if (AUTH_DISABLED) {
      if (userLabel) userLabel.textContent = 'مستخدم محلي';
      updateUserRole('admin');
      if (window.applyAdminOnlyNav) window.applyAdminOnlyNav();
      // tabs/sidebar scripts may still be loading when health check resolves fast
      _retry(window.initTabs, 20, 50);
      _retry(window.initSidebar, 20, 50);
      return;
    }
    if (window.isAuthenticated && window.isAuthenticated()) {
      if (userLabel) userLabel.textContent = 'مسجل';
      _retry(window.initTabs, 20, 50);
      _retry(window.initSidebar, 20, 50);
      return;
    }
    window.showLoginModal();
  }

  if (loginForm) {
    loginForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var u = document.getElementById('login-username');
      var p = document.getElementById('login-password');
      if (!u || !p) return;
      if (loginError) loginError.textContent = '';
      window.login(u.value.trim(), p.value)
        .then(function () { ensureAuth(); })
        .catch(function (err) {
          if (loginError) loginError.textContent = err.message || 'فشل تسجيل الدخول';
        });
    });
  }

  if (btnLogout) {
    btnLogout.addEventListener('click', function () {
      window.logout();
      ensureAuth();
    });
  }

  window.onLogin = function () {
    if (userLabel) userLabel.textContent = 'مسجل';
    
    // جلب role من JWT
    var role = window.getUserRole ? window.getUserRole() : null;
    if (role) {
      updateUserRole(role);
    } else {
      updateUserRole('viewer'); // افتراضي
    }
    
    ensureAuth();
    if (window.applyAdminOnlyNav) window.applyAdminOnlyNav();
  };

  window.onLogout = function () {
    if (userLabel) userLabel.textContent = '—';
    if (userRole) userRole.textContent = '—';
    // مسح محتوى الأقسام
    var sections = document.querySelectorAll('.content-section');
    for (var i = 0; i < sections.length; i++) {
      var section = sections[i];
      var viewport = section.querySelector('[id$="-viewport"], [id$="-list"], [id$="-cards"]');
      if (viewport) viewport.innerHTML = '';
    }
  };

  checkHealth().finally(function () {
    initTheme();
    if (AUTH_DISABLED) {
      ensureAuth();
      return;
    }
    if (window.isAuthenticated && window.isAuthenticated()) {
      ensureAuth();
      return;
    }
    window.showLoginModal();
  });

  // Polling موحّد - يتوقف تلقائياً عند الخروج من Dashboard/Stability
  var pollingIntervals = {};
  var POLLING_INTERVAL = 45000; // 45 ثانية
  
  function startPolling() {
    var currentTab = window.getCurrentTab ? window.getCurrentTab() : null;
    if (currentTab !== 'dashboard' && currentTab !== 'stability') {
      stopPolling();
      return;
    }
    
    // Health check (لجميع التبويبات)
    if (!pollingIntervals.health) {
      pollingIntervals.health = setInterval(checkHealth, POLLING_INTERVAL);
    }
    
    // Dashboard-specific polling
    if (currentTab === 'dashboard' && !pollingIntervals.dashboard) {
      pollingIntervals.dashboard = setInterval(function () {
        if (window.loadDashboard) window.loadDashboard({ forceRefresh: true });
      }, POLLING_INTERVAL);
    }
    
    // Stability-specific polling
    if (currentTab === 'stability' && !pollingIntervals.stability) {
      pollingIntervals.stability = setInterval(function () {
        if (window.loadStability) window.loadStability();
      }, POLLING_INTERVAL);
    }
  }
  
  function stopPolling() {
    for (var key in pollingIntervals) {
      if (pollingIntervals[key]) {
        clearInterval(pollingIntervals[key]);
        pollingIntervals[key] = null;
      }
    }
  }
  
  // بدء Polling عند تحميل الصفحة
  startPolling();
  
  // إعادة بدء/إيقاف Polling عند تغيير التبويب
  if (window.showTab) {
    var originalShowTab = window.showTab;
    window.showTab = function (tab) {
      originalShowTab(tab);
      setTimeout(startPolling, 100); // تأخير بسيط لضمان تحديث currentTab
    };
  }
  
  // Update last update time (كل دقيقة)
  setInterval(updateLastUpdate, 60000);
  updateLastUpdate(); // Initial update

  window.showToast = function (msg, type) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'toast';
    if (type === 'error') {
      el.style.background = 'var(--error)';
    } else if (type === 'warning') {
      el.style.background = 'var(--warning)';
    } else if (type === 'success') {
      el.style.background = 'var(--success)';
    } else {
      el.style.background = 'var(--text)';
    }
    el.classList.add('show');
    clearTimeout(window._toastT);
    window._toastT = setTimeout(function () { el.classList.remove('show'); }, 3000);
  };
})();
