/**
 * Basir-OSINT — حفظ التفضيلات (فلاتر البحث، إلخ.)
 */
(function () {
  'use strict';

  var KEY = 'basir_prefs';

  function load() {
    try {
      var s = localStorage.getItem(KEY);
      return s ? JSON.parse(s) : {};
    } catch (e) { return {}; }
  }

  function save(obj) {
    try {
      localStorage.setItem(KEY, JSON.stringify(obj || {}));
    } catch (e) {}
  }

  window.getPrefs = function () {
    return load();
  };

  window.setPrefs = function (obj) {
    var prev = load();
    for (var k in obj) if (Object.prototype.hasOwnProperty.call(obj, k)) prev[k] = obj[k];
    save(prev);
  };

  window.getDocFilters = function () {
    var p = load();
    return {
      search: p.doc_search || '',
      source: p.doc_source || '',
      category: p.doc_category || '',
      date_from: p.doc_date_from || '',
      date_to: p.doc_date_to || '',
      language: p.doc_language || ''
    };
  };

  window.setDocFilters = function (f) {
    if (!f) return;
    window.setPrefs({
      doc_search: f.search || '',
      doc_source: f.source || '',
      doc_category: f.category || '',
      doc_date_from: f.date_from || '',
      doc_date_to: f.date_to || '',
      doc_language: f.language || ''
    });
  };

  window.prefsSaveFilters = function () {
    var cb = document.getElementById('pref-save-filters');
    if (cb) return !!cb.checked;
    var p = load();
    return !!p.save_filters;
  };

  window.getPrefSaveFilters = function () {
    var p = load();
    return !!p.save_filters;
  };

  window.setPrefSaveFilters = function (v) {
    window.setPrefs({ save_filters: !!v });
  };

  // Saved Views
  window.saveView = function (name, viewType, filters) {
    if (!name || !viewType || !filters) return false;
    try {
      var p = load();
      if (!p.saved_views) p.saved_views = {};
      if (!p.saved_views[viewType]) p.saved_views[viewType] = {};
      p.saved_views[viewType][name] = {
        filters: filters,
        created_at: new Date().toISOString()
      };
      save(p);
      return true;
    } catch (e) {
      return false;
    }
  };

  window.getSavedViews = function (viewType) {
    try {
      var p = load();
      return (p.saved_views && p.saved_views[viewType]) || {};
    } catch (e) {
      return {};
    }
  };

  window.deleteSavedView = function (name, viewType) {
    try {
      var p = load();
      if (p.saved_views && p.saved_views[viewType] && p.saved_views[viewType][name]) {
        delete p.saved_views[viewType][name];
        save(p);
        return true;
      }
      return false;
    } catch (e) {
      return false;
    }
  };

  window.initSettingsTab = function () {
    var cb = document.getElementById('pref-save-filters');
    if (!cb) return;
    cb.checked = !!window.getPrefSaveFilters();
    if (cb._prefsBound) return;
    cb._prefsBound = true;
    cb.addEventListener('change', function () {
      window.setPrefSaveFilters(cb.checked);
    });
  };
})();
