/**
 * Basir-OSINT — Utilities (Sanitization & Helpers)
 * أدوات مساعدة: Sanitization و Helper Functions
 */
(function () {
  'use strict';

  /**
   * Safe Text Content (منع XSS)
   * استخدام textContent بدلاً من innerHTML
   */
  window.setText = function (element, text) {
    if (!element) return;
    element.textContent = text || '';
  };

  /**
   * Safe HTML (مع Sanitization بسيط)
   * استخدام فقط للبيانات الموثوقة
   */
  window.setSafeHtml = function (element, html) {
    if (!element) return;
    
    // Sanitization بسيط: إزالة script tags
    var sanitized = html
      .replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '')
      .replace(/javascript:/gi, '')
      .replace(/on\w+\s*=/gi, '');
    
    element.innerHTML = sanitized;
  };

  /**
   * Escape HTML (للنصوص)
   */
  window.escapeHtml = function (text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  };

  /**
   * Sanitize Text (إزالة روابط/أسماء حساسة)
   */
  window.sanitizeText = function (text, options) {
    options = options || {};
    if (!text) return '';
    
    var sanitized = text;
    
    // إزالة روابط (اختياري)
    if (options.removeLinks) {
      sanitized = sanitized.replace(/https?:\/\/[^\s]+/g, '[رابط]');
    }
    
    // إزالة أرقام هواتف (اختياري)
    if (options.removePhones) {
      sanitized = sanitized.replace(/\b\d{10,}\b/g, '[رقم]');
    }
    
    return sanitized;
  };

  /**
   * مؤشر تحميل أوضح للعمليات الطويلة (Trace، تقرير موجز)
   * @param {string} text - رسالة تُعرض تحت السبينر
   */
  window.showLoadingOverlay = function (text) {
    window.hideLoadingOverlay();
    var el = document.createElement('div');
    el.className = 'loading-overlay';
    el.id = 'basir-loading-overlay';
    el.setAttribute('aria-live', 'polite');
    el.innerHTML =
      '<div class="loading-overlay-spinner"></div>' +
      '<div class="loading-overlay-text">' + (window.escapeHtml ? window.escapeHtml(text) : String(text).replace(/[<>]/g, '')) + '</div>';
    document.body.appendChild(el);
  };

  window.hideLoadingOverlay = function () {
    var el = document.getElementById('basir-loading-overlay');
    if (el && el.parentNode) el.parentNode.removeChild(el);
  };

  /**
   * Format Date (عربي)
   */
  window.formatDate = function (dateStr) {
    if (!dateStr) return '—';
    try {
      var d = new Date(dateStr);
      return d.toLocaleString('ar-SA', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch (e) {
      return dateStr;
    }
  };

  /**
   * Format Number (عربي)
   */
  window.formatNumber = function (num) {
    if (num === null || num === undefined) return '—';
    return new Intl.NumberFormat('ar-SA').format(num);
  };
})();
