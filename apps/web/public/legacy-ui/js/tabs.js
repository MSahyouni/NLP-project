/**
 * Basir-OSINT — التبويبات
 */
(function () {
  'use strict';

  var currentTab = null;
  var tabInit = {
    dashboard: false,
    alerts: false,
    events: false,
    map: false,
    documents: false,
    entities: false,
    sources: false,
    indicators: false,
    thresholds: false,
    narratives: false,
    flags: false,
    'ai-review': false,
    'ai-briefing': false,
    profiles: false,
    stability: false,
    settings: false
  };
  
  // In-Flight Guard: منع تحميل مزدوج عند التنقل السريع
  var tabLoadingState = {};
  
  // Cache بسيط لآخر نتيجة لكل تبويب (10-30 ثانية)
  var tabCache = {};
  var CACHE_TTL = 15000; // 15 ثانية

  function sectionId(tab) {
    return tab + '-section';
  }

  function showTab(tab) {
    if (currentTab === tab) return;
    var sections = document.querySelectorAll('.content-section');
    for (var i = 0; i < sections.length; i++) {
      var s = sections[i];
      var id = s.id || '';
      var t = id.replace(/-section$/, '');
      s.classList.toggle('active', t === tab);
    }
    var navItems = document.querySelectorAll('.nav-item[data-tab]');
    for (var j = 0; j < navItems.length; j++) {
      navItems[j].classList.toggle('active', navItems[j].getAttribute('data-tab') === tab);
    }
    currentTab = tab;
    
    // Deep linking: تحديث URL hash
    if (window.history && window.history.pushState) {
      window.history.pushState(null, '', '#tab=' + tab);
    }

    // تبويبات بشرطة في الاسم تستخدم دوال camelCase (مثل ai-review -> initAiReviewTab)
    var initNameMap = { 'ai-review': 'initAiReviewTab', 'ai-briefing': 'initAiBriefingTab' };
    var initName = initNameMap[tab] || ('init' + tab.charAt(0).toUpperCase() + tab.slice(1).replace(/-./g, function (m) { return m.charAt(1).toUpperCase(); }) + 'Tab');
    if (tabInit[tab] === false && typeof window[initName] === 'function') {
      window[initName]();
      tabInit[tab] = true;
    }
    if (window.loadTabData && typeof window.loadTabData === 'function') {
      window.loadTabData(tab, {});
    }
  }

  window.initTabs = function () {
    var navItems = document.querySelectorAll('.nav-item[data-tab]');
    for (var i = 0; i < navItems.length; i++) {
      navItems[i].addEventListener('click', function () {
        var t = this.getAttribute('data-tab');
        if (t) showTab(t);
      });
    }
    
    // Deep linking: فتح التبويب من URL hash
    var hash = window.location.hash;
    var tabFromHash = null;
    if (hash && hash.startsWith('#tab=')) {
      tabFromHash = hash.replace('#tab=', '');
    } else if (hash && hash.startsWith('#documents')) {
      // P3.1: دعم #documents?search=...&source=... (فلاتر) و #documents?id=... (مستند)
      tabFromHash = 'documents';
    }
    
    var active = document.querySelector('.nav-item.active[data-tab]');
    var tab = tabFromHash || (active ? active.getAttribute('data-tab') : 'dashboard');
    if (!document.querySelector('.nav-item[data-tab="' + tab + '"]')) {
      tab = 'dashboard';
    }
    showTab(tab);
  };

  window.showTab = showTab;
  window.getCurrentTab = function () { return currentTab; };
  
  // تحميل بيانات التبويب مع In-Flight Guard + Cache
  window.loadTabData = function (tab, options) {
    options = options || {};
    if (!tab) return;

    // التحقق من Cache (إذا لم يكن هناك options خاصة)
    if (!options.forceRefresh && tabCache[tab]) {
      var cached = tabCache[tab];
      var now = Date.now();
      if (now - cached.timestamp < CACHE_TTL) {
        console.log('📦 استخدام Cache لتبويب ' + tab);
        return;
      }
      delete tabCache[tab];
    }

    if (tabLoadingState[tab]) {
      console.log('⏳ تحميل ' + tab + ' قيد التنفيذ — تم التخطي');
      return;
    }

    tabLoadingState[tab] = true;
    try {
      var loader = null;
      if (tab === 'dashboard' && window.loadDashboard) loader = window.loadDashboard;
      else if (tab === 'alerts' && window.loadAlerts) loader = window.loadAlerts;
      else if (tab === 'events' && window.loadEvents) loader = window.loadEvents;
      else if (tab === 'map' && window.initMapTab) loader = window.initMapTab;
      else if (tab === 'documents' && window.loadDocuments) loader = window.loadDocuments;
      else if (tab === 'entities' && window.loadEntities) loader = window.loadEntities;
      else if (tab === 'sources' && window.loadSourcesProfiles) loader = window.loadSourcesProfiles;
      else if (tab === 'indicators' && window.loadIndicators) loader = window.loadIndicators;
      else if (tab === 'thresholds' && window.loadEarlyWarningThresholds) loader = window.loadEarlyWarningThresholds;
      else if (tab === 'narratives' && window.loadNarratives) loader = window.loadNarratives;
      else if (tab === 'flags' && window.loadFlags) loader = window.loadFlags;
      else if (tab === 'ai-review' && window.loadAiReview) loader = window.loadAiReview;
      else if (tab === 'ai-briefing' && window.loadAiBriefing) loader = window.loadAiBriefing;
      else if (tab === 'profiles' && window.loadProfiles) loader = window.loadProfiles;
      else if (tab === 'stability' && window.loadStability) loader = window.loadStability;
      else if (tab === 'settings' && window.initSettingsTab) loader = window.initSettingsTab;
      
      if (loader) {
        var result = loader(options);
        // حفظ في Cache عند نجاح التحميل
        if (result && typeof result.then === 'function') {
          result.then(function () {
            tabCache[tab] = { timestamp: Date.now() };
          }).catch(function () {
            // لا نحفظ في Cache عند الخطأ
          });
        } else {
          tabCache[tab] = { timestamp: Date.now() };
        }
      }
    } finally {
      tabLoadingState[tab] = false;
    }
  };
  
  // مسح Cache لتبويب محدد
  window.clearTabCache = function (tab) {
    if (tab) {
      delete tabCache[tab];
    } else {
      tabCache = {};
    }
  };
})();
