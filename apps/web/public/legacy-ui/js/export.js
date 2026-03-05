/**
 * Basir-OSINT — Export Center
 * P3.5: تصدير المستندات (CSV/JSON/Intel Brief HTML)
 */
(function () {
  'use strict';

  function downloadBlob(blob, filename) {
    var link = document.createElement('a');
    var url = URL.createObjectURL(blob);
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }

  function resolveFilename(response, fallback) {
    var disposition = response.headers.get('Content-Disposition') || '';
    var match = disposition.match(/filename="?([^"]+)"?/);
    return match ? match[1] : fallback;
  }

  function exportViaApi(docIds, format) {
    if (!docIds || docIds.length === 0) {
      if (window.showToast) window.showToast('لا توجد مستندات للتصدير', 'warning');
      return;
    }

    var base = (window.BASIR_CONFIG && window.BASIR_CONFIG.API_BASE) || '';
    var token = window.getAuthToken ? window.getAuthToken() : null;
    var includeContent = format !== 'csv';
    var payload = {
      document_ids: docIds,
      format: format,
      include_content: includeContent
    };

    var headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = 'Bearer ' + token;

    fetch(base + '/api/v1/documents/export', {
      method: 'POST',
      headers: headers,
      body: JSON.stringify(payload)
    }).then(function(res) {
      if (!res.ok) {
        return res.text().then(function(text) {
          throw new Error(text || 'HTTP ' + res.status);
        });
      }
      var defaultName = 'basir-documents-' + new Date().toISOString().slice(0, 10) + '.' + (format === 'intel_html' ? 'html' : format);
      var filename = resolveFilename(res, defaultName);
      return res.blob().then(function(blob) {
        downloadBlob(blob, filename);
        if (window.showToast) window.showToast('تم تصدير المستندات', 'success');
      });
    }).catch(function(err) {
      if (window.showToast) window.showToast('فشل التصدير: ' + (err.message || ''), 'error');
    });
  }

  /**
   * P3.5: دالة رئيسية للتصدير (من documents.js)
   */
  window.exportDocuments = function(docIds, format) {
    format = format || 'csv';
    if (format === 'csv') {
      exportViaApi(docIds, 'csv');
    } else if (format === 'json') {
      exportViaApi(docIds, 'json');
    } else if (format === 'brief' || format === 'html' || format === 'intel_html') {
      exportViaApi(docIds, 'intel_html');
    } else {
      if (window.showToast) window.showToast('صيغة غير مدعومة', 'error');
    }
  };

  /**
   * P3.5: تصدير من Modal (مستند واحد)
   */
  window.exportSingleDocument = function(docId, format) {
    format = format || 'csv';
    window.exportDocuments([docId], format);
  };
})();
