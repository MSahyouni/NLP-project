/**
 * Basir-OSINT — AI Briefs
 * توليد وتصدير التقارير الموجزة
 */
(function () {
  'use strict';

  /**
   * Export Brief كـ JSON/Text
   */
  window.exportBrief = function (brief, format) {
    format = format || 'json';
    
    if (!brief) {
      if (window.showToast) window.showToast('لا يوجد تقرير للتصدير', 'warning');
      return;
    }
    
    if (format === 'pdf') {
      var base = (window.BASIR_CONFIG && window.BASIR_CONFIG.API_BASE) || '';
      var url = base + '/api/briefs/export-pdf';
      var token = window.getAuthToken ? window.getAuthToken() : null;
      var headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = 'Bearer ' + token;
      var periodLabel = brief.period || ('آخر ' + (brief.period_hours || 24) + ' ساعة');
      var body = { brief: brief, title: brief.title || 'تقرير موجز AI', period_label: periodLabel };
      fetch(url, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify(body)
      }).then(function (res) {
        if (!res.ok) throw new Error(res.statusText || 'فشل تصدير PDF');
        return res.blob();
      }).then(function (blob) {
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'brief_' + new Date().toISOString().split('T')[0] + '.pdf';
        a.click();
        URL.revokeObjectURL(url);
        if (window.showToast) window.showToast('تم تصدير التقرير PDF', 'success');
      }).catch(function (err) {
        if (window.showToast) window.showToast('فشل تصدير PDF: ' + (err.message || 'خطأ'), 'error');
      });
      return;
    }
    
    var content = '';
    var filename = 'brief_' + new Date().toISOString().split('T')[0] + '.' + format;
    
    if (format === 'json') {
      content = JSON.stringify(brief, null, 2);
      var blob = new Blob([content], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } else if (format === 'txt') {
      // تحويل إلى نص
      content = 'تقرير استخباراتي موجز\n';
      content += '='.repeat(50) + '\n\n';
      
      if (brief.title) content += 'العنوان: ' + brief.title + '\n';
      if (brief.period) content += 'الفترة: ' + brief.period + '\n\n';
      
      if (brief.executive_summary) {
        content += 'الملخص التنفيذي:\n';
        content += brief.executive_summary + '\n\n';
      }
      
      if (brief.top_alerts && brief.top_alerts.length > 0) {
        content += 'أهم التنبيهات:\n';
        brief.top_alerts.forEach(function(alert, i) {
          // Legacy: array of objects {severity, summary, recommendation}
          if (alert && typeof alert === 'object') {
            content += (i + 1) + '. [' + (alert.severity || '—') + '] ' + (alert.summary || '—') + '\n';
            if (alert.recommendation) content += '   - توصية: ' + alert.recommendation + '\n';
          } else {
            content += (i + 1) + '. ' + alert + '\n';
          }
        });
        content += '\n';
      }
      
      if (brief.top_events && brief.top_events.length > 0) {
        content += 'أهم الأحداث:\n';
        brief.top_events.forEach(function(event, i) {
          // Legacy: array of objects {title, summary, confidence}
          if (event && typeof event === 'object') {
            content += (i + 1) + '. ' + (event.title || '—') + ' (ثقة: ' + (event.confidence || 0) + '%)\n';
            if (event.summary) content += '   - ' + event.summary + '\n';
          } else {
            content += (i + 1) + '. ' + event + '\n';
          }
        });
        content += '\n';
      }
      
      // Legacy: recommended_actions
      if (brief.recommended_actions && brief.recommended_actions.length > 0) {
        content += 'الإجراءات المقترحة:\n';
        brief.recommended_actions.forEach(function(action, i) {
          content += (i + 1) + '. ' + action + '\n';
        });
      }
      
      var blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    }
    
    if (window.showToast) window.showToast('تم تصدير التقرير', 'success');
  };

  /**
   * توليد Brief جديد
   */
  window.generateBrief = function (periodHours) {
    periodHours = periodHours || 24;
    
    if (window.showToast) window.showToast('جاري توليد التقرير… قد يستغرق حتى دقيقتين.', 'info');
    
    return window.apiRequest('/api/briefs/custom?hours=' + encodeURIComponent(String(periodHours)), {
      method: 'POST',
      timeout: 180000
    })
    .then(function (brief) {
      if (window.showToast) window.showToast('تم توليد التقرير بنجاح', 'success');
      return brief;
    })
    .catch(function (err) {
      console.error('Failed to generate brief:', err);
      if (window.showToast) window.showToast('فشل توليد التقرير: ' + (err.message || 'خطأ غير معروف'), 'error');
      throw err;
    });
  };
})();
