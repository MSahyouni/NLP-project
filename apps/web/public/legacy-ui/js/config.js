/**
 * Basir-OSINT — إعدادات الواجهة وربط الداتا مع الـ API
 */
(function () {
  'use strict';

  function normalizeBase(url) {
    if (!url) return '';
    return String(url).replace(/\/$/, '');
  }

  function inferLocalApiBase() {
    if (!window || !window.location) return '';
    var protocol = window.location.protocol || 'http:';
    var hostname = window.location.hostname || '127.0.0.1';
    return protocol + '//' + hostname + ':8000';
  }

  var runtimeApiBase = (window && window.__BASIR_API_BASE_URL) || '';
  var defaultApiBase = normalizeBase(runtimeApiBase);

  if (!defaultApiBase) {
    defaultApiBase = inferLocalApiBase();
  }

  window.BASIR_CONFIG = {
    API_BASE: defaultApiBase,
    HEALTH_INTERVAL_MS: 60000,
    DOCS_REFRESH_MS: 30000,
    AUTH_DISABLED: true
  };
})();
