/**
 * Basir-OSINT — التنبيهات
 * أهم شاشة للمحلل: Why-Explanation + Region + Severity + Status
 */
(function () {
  'use strict';

  var listEl = document.getElementById('alerts-list');
  var inited = false;
  var searchEl = document.getElementById('alerts-search');
  var severityEl = document.getElementById('alerts-severity');
  var typeEl = document.getElementById('alerts-type');
  var hideDismissedEl = document.getElementById('alerts-hide-dismissed');
  var refreshBtn = document.getElementById('alerts-refresh');
  var metaEl = document.getElementById('alerts-meta');

  var ALERTS_DISMISSED_KEY = 'basir_alerts_dismissed';
  var alertsContext = {}; // alert_id -> { origin, event, anomaly }

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }

  function formatTime(dateStr) {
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
  }

  function getSeverityClass(severity) {
    if (!severity) return 'low';
    var s = String(severity).toLowerCase();
    if (s.indexOf('critical') !== -1) return 'critical';
    if (s.indexOf('high') !== -1) return 'high';
    if (s.indexOf('medium') !== -1) return 'medium';
    return 'low';
  }

  function normalize(s) {
    return (String(s || '')).toLowerCase().trim();
  }

  function getDismissedMap() {
    try {
      var raw = localStorage.getItem(ALERTS_DISMISSED_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (e) {
      return {};
    }
  }

  function setDismissed(alertId, action) {
    if (!alertId) return;
    var m = getDismissedMap();
    m[String(alertId)] = { at: new Date().toISOString(), action: action || 'dismiss' };
    try { localStorage.setItem(ALERTS_DISMISSED_KEY, JSON.stringify(m)); } catch (e) {}
  }

  function isDismissed(alertId) {
    var m = getDismissedMap();
    return !!m[String(alertId)];
  }

  function setMeta(text) {
    if (!metaEl) return;
    metaEl.textContent = text || '—';
  }

  function renderAlert(alert) {
    var severity = alert.severity || alert.level || 'LOW';
    var severityClass = getSeverityClass(severity);
    var alertType = alert.alert_type || alert.type || '—';
    var regionRaw = alert.region || alert.location || 'غير محدد';
    var region = window.toArabicLocationName ? window.toArabicLocationName(regionRaw) : regionRaw;
    var explanation = alert.explanation || alert.message || '—';
    var time = formatTime(alert.created_at || alert.timestamp);
    var status = alert.acknowledged ? 'reviewed' : 'new';
    var statusText = alert.acknowledged ? 'تمت المراجعة' : 'جديد';
    var alertId = alert.alert_id || alert.id || '';
    var eventId = alert.event_id || '';
    var origin = alert.origin || 'unknown';

    // Title: prefer event title if present in context
    var title = '';
    var ctx = alertsContext[String(alertId)];
    if (ctx && ctx.event) title = ctx.event.title || ctx.event.summary || '';
    if (!title && alert.title) title = alert.title;
    if (!title) title = (alertType === 'EVENT_VALIDATION') ? 'تحقق من حدث' : (alertType === 'ANOMALY' ? 'شذوذ' : 'تنبيه');

    // chips
    var chips = '';
    chips += '<span class="alert-chip"><strong>📍</strong> ' + escapeHtml(region) + '</span>';
    if (ctx && ctx.event) {
      var conf = ctx.event.confidence_score != null ? Math.round(ctx.event.confidence_score * 100) : null;
      var sources = ctx.event.source_count != null ? ctx.event.source_count : null;
      if (conf != null) chips += '<span class="alert-chip"><strong>الثقة</strong> ' + escapeHtml(String(conf)) + '%</span>';
      if (sources != null) chips += '<span class="alert-chip"><strong>المصادر</strong> ' + escapeHtml(String(sources)) + '</span>';
    }
    if (origin === 'review_alert') chips += '<span class="alert-chip"><strong>مصدر</strong> مراجعة</span>';
    else if (origin === 'anomaly') chips += '<span class="alert-chip"><strong>مصدر</strong> شذوذ</span>';
    else if (origin === 'event_validation') chips += '<span class="alert-chip"><strong>مصدر</strong> تحقق</span>';

    return '<div class="alert-card" data-alert-id="' + escapeHtml(alertId) + '"' + 
           (eventId ? ' data-event-id="' + escapeHtml(eventId) + '"' : '') +
           ' data-alert-type="' + escapeHtml(alertType) + '"' +
           ' data-origin="' + escapeHtml(origin) + '"' +
           '>' +
      '<div class="alert-header">' +
        '<div>' +
          '<span class="alert-severity ' + severityClass + '">' + escapeHtml(String(severity).toUpperCase()) + '</span>' +
          '<span class="alert-type"> · ' + escapeHtml(alertType) + '</span>' +
          '<div class="alert-title">' + escapeHtml(title) + '</div>' +
          '<div class="alert-subline">' + chips + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="alert-explanation">' + escapeHtml(explanation) + '</div>' +
      '<div class="alert-ai-explanation" id="ai-explanation-' + escapeHtml(alertId) + '" style="display: none; margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border);">' +
        '<div id="ai-explanation-content-' + escapeHtml(alertId) + '"></div>' +
      '</div>' +
      '<div class="alert-meta">' +
        '<span>' + escapeHtml(time) + '</span>' +
        '<span class="alert-status ' + status + '">' + escapeHtml(statusText) + '</span>' +
        '<button type="button" class="btn btn-sm btn-ghost" data-action="ai-explain" data-alert-id="' + escapeHtml(alertId) + '" style="margin-left: 0.5rem; font-size: 0.85rem;">🤖 AI تفسير</button>' +
        '<button type="button" class="btn btn-sm btn-ghost" data-action="trace" data-alert-id="' + escapeHtml(alertId) + '" style="margin-left: 0.5rem; font-size: 0.85rem;">🔍 Trace</button>' +
      '</div>' +
      '<div class="alert-actions">' +
        '<button type="button" class="btn btn-sm" data-action="view-event">عرض الحدث</button>' +
        '<button type="button" class="btn btn-sm btn-primary" data-action="confirm">تأكيد</button>' +
        '<button type="button" class="btn btn-sm" data-action="reject">رفض</button>' +
        '<button type="button" class="btn btn-sm" data-action="escalate">تصعيد</button>' +
      '</div>' +
    '</div>';
  }

  window.loadAlerts = function () {
    if (!listEl || !window.getAuthToken || !window.getAuthToken()) return;
    listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    setMeta('جاري التحميل…');
    alertsContext = {};

    // جلب التنبيهات من Review Queue و Anomalies + Events للحصول على بيانات حقيقية
    var reviewPromise = window.apiRequest('/review/queue').catch(function (err) {
      if (err && err.status === 401) throw err;
      return { queue: {} };
    });
    
    var anomaliesPromise = window.apiRequest('/events/anomalies').catch(function (err) {
      if (err && err.status === 401) throw err;
      return { anomalies: [] };
    });
    
    // جلب أحداث غير مؤكدة أو عالية الخطورة كتنبيهات إضافية
    var eventsPromise = window.apiRequest('/events/cluster?page=1&per_page=50').catch(function (err) {
      if (err && err.status === 401) throw err;
      return { events: [] };
    });

    Promise.all([reviewPromise, anomaliesPromise, eventsPromise]).then(function (res) {
      var reviewData = res[0];
      var anomaliesData = res[1];
      var eventsData = res[2];

      var alerts = [];

      // 1. من Review Queue - High Risk Alerts
      var queue = (reviewData && reviewData.queue) || {};
      var highRiskAlerts = queue.high_risk_alerts || [];
      for (var i = 0; i < highRiskAlerts.length; i++) {
        var alert = highRiskAlerts[i];
        var a1 = {
          alert_id: alert.alert_id || alert.id,
          alert_type: alert.alert_type || alert.type || 'PATTERN',
          severity: (alert.risk_score >= 0.8) ? 'HIGH' : (alert.risk_score >= 0.6) ? 'MEDIUM' : 'LOW',
          region: alert.region || 'غير محدد',
          explanation: alert.explanation || 'تنبيه من نظام المراجعة المتقدم',
          created_at: alert.detection_time || new Date().toISOString(),
          acknowledged: alert.acknowledged || false,
          origin: 'review_alert'
        };
        alerts.push(a1);
        alertsContext[String(a1.alert_id)] = { origin: 'review_alert', alert: alert };
      }

      // 2. من Anomalies
      var anomalies = (anomaliesData && anomaliesData.anomalies) || [];
      for (var j = 0; j < anomalies.length; j++) {
        var anomaly = anomalies[j];
        var a2 = {
          alert_id: 'anomaly-' + j + '-' + (anomaly.type || 'ANOMALY'),
          alert_type: anomaly.type || 'ANOMALY',
          severity: anomaly.severity || 'MEDIUM',
          region: 'غير محدد',
          explanation: anomaly.explanation || anomaly.message || 'تم اكتشاف شذوذ في البيانات',
          created_at: new Date().toISOString(),
          acknowledged: false,
          origin: 'anomaly'
        };
        alerts.push(a2);
        alertsContext[String(a2.alert_id)] = { origin: 'anomaly', anomaly: anomaly };
      }

      // 3. من Events - إضافة أحداث عالية الخطورة أو غير مؤكدة كتنبيهات
      var events = (eventsData && eventsData.events) || [];
      for (var m = 0; m < Math.min(events.length, 10); m++) {
        var event = events[m];
        
        // تخطي الأحداث بدون معرف
        if (!event.id) continue;
        
        // فقط أضف أحداث بثقة منخفضة أو مصادر متنوعة (قد تكون متناقضة)
        var isHighRisk = event.confidence_score < 0.6 || event.source_count >= 5;
        if (!isHighRisk) continue;
        
        var eventSeverity = 'MEDIUM';
        if (event.confidence_score < 0.4) eventSeverity = 'HIGH';
        if (event.confidence_score >= 0.8) eventSeverity = 'LOW';
        
        alerts.push({
          alert_id: 'event-' + event.id,
          alert_type: 'EVENT_VALIDATION',
          severity: eventSeverity,
          region: event.region || event.location || 'متعدد المناطق',
          explanation: 'حدث: ' + (event.title || 'بدون عنوان') + ' | الثقة: ' + 
                      Math.round(event.confidence_score * 100) + '% | المصادر: ' + event.source_count,
          created_at: event.first_seen || event.created_at || new Date().toISOString(),
          acknowledged: false,
          event_id: event.id,
          origin: 'event_validation'
        });
        alertsContext['event-' + event.id] = { origin: 'event_validation', event: event };
      }

      // ترتيب حسب الخطورة والوقت (CRITICAL > HIGH > MEDIUM > LOW)
      var severityOrder = { 'CRITICAL': 4, 'HIGH': 3, 'MEDIUM': 2, 'LOW': 1 };
      alerts.sort(function (a, b) {
        var aSev = severityOrder[String(a.severity).toUpperCase()] || 0;
        var bSev = severityOrder[String(b.severity).toUpperCase()] || 0;
        if (bSev !== aSev) return bSev - aSev;
        
        // إذا تساوت الخطورة، رتب حسب الوقت (الأحدث أولاً)
        var aTime = new Date(a.created_at || 0).getTime();
        var bTime = new Date(b.created_at || 0).getTime();
        return bTime - aTime;
      });

      // filters (UI)
      var q = searchEl ? normalize(searchEl.value) : '';
      var sev = severityEl ? String(severityEl.value || '') : '';
      var typ = typeEl ? String(typeEl.value || '') : '';
      var hideDismissed = hideDismissedEl ? !!hideDismissedEl.checked : true;

      var beforeCount = alerts.length;
      alerts = alerts.filter(function (a) {
        var id = String(a.alert_id || '');
        if (hideDismissed && isDismissed(id)) return false;
        if (sev && String(a.severity || '').toUpperCase() !== sev) return false;
        if (typ && String(a.alert_type || '') !== typ) return false;
        if (q) {
          var ctx2 = alertsContext[id] || {};
          var t = (ctx2.event && (ctx2.event.title || ctx2.event.summary)) ? String(ctx2.event.title || ctx2.event.summary) : '';
          var blob = normalize([a.alert_type, a.severity, a.region, a.explanation, t].join(' '));
          if (blob.indexOf(q) === -1) return false;
        }
        return true;
      });

      if (alerts.length === 0) {
        listEl.innerHTML = '<p class="empty-msg">لا توجد تنبيهات حالية. النظام يعمل بشكل طبيعي ✓</p>';
        setMeta('لا توجد نتائج · إجمالي: ' + beforeCount);
        window.__lastAlerts = [];
        if (window.setLastUpdateTime) window.setLastUpdateTime();
        return;
      }

      window.__lastAlerts = alerts;
      var html = '';
      for (var k = 0; k < alerts.length; k++) {
        html += renderAlert(alerts[k]);
      }
      listEl.innerHTML = html;
      setMeta('المعروض: ' + alerts.length + ' · إجمالي: ' + beforeCount);

      if (window.setLastUpdateTime) window.setLastUpdateTime();
    }).catch(function (err) {
      if (err && err.status === 401) {
        listEl.innerHTML = '<p class="empty-msg">انتهت صلاحية الجلسة. يرجى تسجيل الدخول.</p>';
        setMeta('—');
        return;
      }
      listEl.innerHTML = '<p class="empty-msg">خطأ: ' + escapeHtml(err.message || 'فشل التحميل') + '</p>';
      setMeta('—');
    });
  };

  window.initAlertsTab = function () {
    if (inited) return;
    inited = true;

    // controls
    function scheduleReload() {
      if (window.loadAlerts) window.loadAlerts();
    }
    if (searchEl) {
      var t;
      searchEl.addEventListener('input', function () {
        clearTimeout(t);
        t = setTimeout(scheduleReload, 250);
      });
    }
    if (severityEl) severityEl.addEventListener('change', scheduleReload);
    if (typeEl) typeEl.addEventListener('change', scheduleReload);
    if (hideDismissedEl) hideDismissedEl.addEventListener('change', scheduleReload);
    if (refreshBtn) refreshBtn.addEventListener('click', function () { scheduleReload(); });

    var exportCsvBtn = document.getElementById('alerts-export-csv');
    if (exportCsvBtn) {
      exportCsvBtn.addEventListener('click', function () {
        var list = window.__lastAlerts || [];
        if (list.length === 0) {
          if (window.showToast) window.showToast('لا توجد تنبيهات للتصدير. حدّث القائمة أولاً.', 'info');
          return;
        }
        var headers = ['id', 'alert_type', 'severity', 'region', 'message', 'explanation', 'created_at'];
        var row = function (a) {
          var ctx = alertsContext[String(a.id)] || {};
          var msg = (a.message || '').replace(/"/g, '""');
          var exp = (a.explanation || '').replace(/"/g, '""');
          return [a.id, a.alert_type || '', a.severity || '', a.region || '', msg, exp, a.created_at || ''].map(function (v) { return '"' + String(v).replace(/"/g, '""') + '"'; }).join(',');
        };
        var csv = '\uFEFF' + headers.join(',') + '\n' + list.map(row).join('\n');
        var blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'alerts_' + new Date().toISOString().slice(0, 10) + '.csv';
        a.click();
        URL.revokeObjectURL(url);
        if (window.showToast) window.showToast('تم تصدير ' + list.length + ' تنبيهاً', 'success');
      });
    }
    
    // Event Delegation: listener واحد لقائمة التنبيهات
    if (listEl && !listEl.__delegationBound) {
      listEl.__delegationBound = true;
      listEl.addEventListener('click', function (e) {
        var btn = e.target.closest('[data-action]');
        if (!btn) return;
        var action = btn.getAttribute('data-action');
        var card = btn.closest('.alert-card');
        if (!card) return;
        var alertId = card.getAttribute('data-alert-id');
        if (!alertId) return;
        var origin = card.getAttribute('data-origin') || '';
        var alertType = card.getAttribute('data-alert-type') || '';
        var ctx = alertsContext[String(alertId)] || {};
        var fallbackExplanationEl = card.querySelector('.alert-explanation');
        var fallbackExplanation = fallbackExplanationEl ? fallbackExplanationEl.textContent : '';
        
        e.stopPropagation();
        
        if (action === 'confirm') {
          // إذا كان تنبيه مراجعة حقيقي، استخدم backend. غير ذلك: اعتبره "معالج" محلياً
          if (origin === 'review_alert') {
            window.apiRequest('/review/alert/' + alertId + '/confirm', { method: 'POST' })
              .then(function () {
                if (window.showToast) window.showToast('تم تأكيد التنبيه', 'success');
                if (window.loadAlerts) window.loadAlerts();
              })
              .catch(function (err) {
                if (window.showToast) window.showToast('خطأ: ' + (err.message || 'فشل التأكيد'), 'error');
              });
          } else {
            setDismissed(alertId, 'confirm');
            if (window.showToast) window.showToast('تمت المعالجة (تأكيد) — تم إخفاؤه', 'success');
            if (window.loadAlerts) window.loadAlerts();
          }
        } else if (action === 'reject') {
          if (origin === 'review_alert') {
            window.apiRequest('/review/alert/' + alertId + '/reject', { method: 'POST' })
              .then(function () {
                if (window.showToast) window.showToast('تم رفض التنبيه', 'success');
                if (window.loadAlerts) window.loadAlerts();
              })
              .catch(function (err) {
                if (window.showToast) window.showToast('خطأ: ' + (err.message || 'فشل الرفض'), 'error');
              });
          } else {
            setDismissed(alertId, 'reject');
            if (window.showToast) window.showToast('تمت المعالجة (رفض) — تم إخفاؤه', 'success');
            if (window.loadAlerts) window.loadAlerts();
          }
        } else if (action === 'view-event') {
          // فتح الحدث الصحيح إن كان موجوداً في context
          if (ctx && ctx.event && window.openEventFromData) {
            window.openEventFromData(ctx.event);
            return;
          }
          // fallback: الانتقال لتبويب الأحداث
          if (window.showTab) window.showTab('events');
        } else if (action === 'escalate') {
          // التصعيد = إضافة إلى Case (أكثر منطقية لأن بعض التنبيهات Synthesized)
          var cases = window.getCases ? window.getCases() : {};
          var caseIds = Object.keys(cases);
          var title = '';
          if (ctx && ctx.event) title = ctx.event.title || 'حدث';
          var message = (alertType ? alertType + ' · ' : '') + (title || ('Alert ' + alertId));

          function add(caseId) {
            if (!window.addToCase) return;
            if (ctx && ctx.event) {
              window.addToCase(caseId, 'event', ctx.event.id, { title: ctx.event.title || 'Event' });
            } else {
              window.addToCase(caseId, 'alert', alertId, { message: message });
            }
          }

          if (caseIds.length === 0) {
            if (confirm('لا توجد Cases. هل تريد إنشاء Case جديد للتصعيد؟')) {
              var ct = prompt('اسم Case:', 'تصعيد — ' + new Date().toLocaleDateString('ar-SA'));
              if (ct && ct.trim() && window.createCase) {
                var newCaseId = window.createCase(ct.trim(), 'تم إنشاؤه من شاشة التنبيهات');
                if (newCaseId) add(newCaseId);
              }
            }
          } else {
            var selected = prompt('اختر Case (اكتب الرقم):\n' + caseIds.map(function (id, i) { return (i + 1) + '. ' + cases[id].title; }).join('\n'));
            var idx = parseInt(selected, 10) - 1;
            if (idx >= 0 && idx < caseIds.length) add(caseIds[idx]);
          }

          setDismissed(alertId, 'escalate');
          if (window.showToast) window.showToast('تم التصعيد (إضافة إلى Case) — تم إخفاؤه', 'success');
          if (window.loadAlerts) window.loadAlerts();
        } else if (action === 'add-to-case') {
          // إضافة إلى Case
          var cases = window.getCases ? window.getCases() : {};
          var caseIds = Object.keys(cases);
          
          if (caseIds.length === 0) {
            if (confirm('لا توجد Cases. هل تريد إنشاء Case جديد؟')) {
              var title = prompt('اسم Case:');
              if (title && title.trim()) {
                var newCaseId = window.createCase ? window.createCase(title.trim()) : null;
                if (newCaseId && window.addToCase) {
                  window.addToCase(newCaseId, 'alert', alertId, { message: fallbackExplanation });
                }
              }
            }
          } else {
            var caseOptions = caseIds.map(function(id) {
              return cases[id].title;
            }).join('\n');
            var selected = prompt('اختر Case (اكتب الرقم):\n' + caseIds.map(function(id, i) {
              return (i + 1) + '. ' + cases[id].title;
            }).join('\n'));
            
            var selectedIndex = parseInt(selected) - 1;
            if (selectedIndex >= 0 && selectedIndex < caseIds.length) {
              var selectedCaseId = caseIds[selectedIndex];
              if (window.addToCase) {
                window.addToCase(selectedCaseId, 'alert', alertId, { message: fallbackExplanation });
              }
            }
          }
        } else if (action === 'trace') {
          // عرض Traceability
          var traceId = alertId;
          if (ctx && ctx.event && ctx.event.id) {
            traceId = ctx.event.id;
            if (window.showTraceability) window.showTraceability('event', traceId);
            return;
          }
          if (window.showTraceability) window.showTraceability('alert', traceId);
        } else if (action === 'ai-explain') {
          // تحميل AI Explanation
          var explanationEl = document.getElementById('ai-explanation-' + alertId);
          var contentEl = document.getElementById('ai-explanation-content-' + alertId);
          var btn = e.target;
          
          if (!explanationEl || !contentEl) return;
          
          // إذا كان مفتوحاً، إغلاقه
          if (explanationEl.style.display !== 'none') {
            explanationEl.style.display = 'none';
            btn.textContent = '🤖 AI تفسير';
            return;
          }
          
          // إظهار loading
          explanationEl.style.display = 'block';
          contentEl.innerHTML = '<div style="color: var(--basir-syr-umber); font-size: 0.9rem;">جاري تحميل التفسير...</div>';
          btn.textContent = '⏳ جاري...';
          
          // لا يوجد endpoint ثابت لـ alerts، لذلك نعرض تفسيراً من context (أفضل من 404)
          if (ctx && ctx.event) {
            var exp = ctx.event.explanation || ctx.event.ai_analysis || null;
            if (exp) {
              renderAIExplanation(exp, contentEl);
              btn.textContent = '🤖 إخفاء التفسير';
              return;
            }
            contentEl.innerHTML = '<div style="color: var(--basir-syr-umber); font-size: 0.9rem;">لا يوجد تفسير AI متاح لهذا العنصر.</div>';
            btn.textContent = '🤖 إخفاء التفسير';
            return;
          }
          if (ctx && ctx.anomaly) {
            renderAIExplanation({ why_now: ctx.anomaly.message, what_changed: [], key_evidence: [], risks: [], next_questions: [] }, contentEl);
            btn.textContent = '🤖 إخفاء التفسير';
            return;
          }
          // fallback: استخدم نص التنبيه الموجود فقط
          contentEl.innerHTML = '<div style="color: var(--basir-syr-umber); font-size: 0.9rem;">' + escapeHtml(card.querySelector('.alert-explanation') ? card.querySelector('.alert-explanation').textContent : '') + '</div>';
          btn.textContent = '🤖 إخفاء التفسير';
        }
      });
    }
  };

  /**
   * عرض AI Explanation
   */
  function renderAIExplanation(explanation, container, explainedAt) {
    if (!explanation || !container) return;
    
    // Badge للـ degraded إذا كان موجوداً
    var degradedBadge = '';
    if (explanation.caveats && explanation.caveats.some(function(c) { 
      return c.indexOf('Fallback') !== -1 || c.indexOf('AI unavailable') !== -1; 
    })) {
      degradedBadge = '<span class="badge badge-warning" style="margin-right: 0.5rem;">Fallback</span>';
    }
    
    var html = '<div style="font-size: 0.9rem; line-height: 1.6;">';
    html += degradedBadge;
    
    if (explanation.why_now) {
      html += '<div style="margin-bottom: 0.5rem;"><strong>لماذا الآن:</strong> ' + escapeHtml(explanation.why_now) + '</div>';
    }
    
    if (explanation.what_changed && explanation.what_changed.length > 0) {
      html += '<div style="margin-bottom: 0.5rem;"><strong>ما الذي تغير:</strong><ul style="margin: 0.25rem 0 0 1.5rem; padding: 0;">';
      for (var i = 0; i < explanation.what_changed.length; i++) {
        html += '<li>' + escapeHtml(explanation.what_changed[i]) + '</li>';
      }
      html += '</ul></div>';
    }
    
    if (explanation.key_evidence && explanation.key_evidence.length > 0) {
      html += '<div style="margin-bottom: 0.5rem;"><strong>الأدلة الرئيسية:</strong><ul style="margin: 0.25rem 0 0 1.5rem; padding: 0;">';
      for (var j = 0; j < explanation.key_evidence.length; j++) {
        html += '<li>' + escapeHtml(explanation.key_evidence[j]) + '</li>';
      }
      html += '</ul></div>';
    }
    
    if (explanation.risks && explanation.risks.length > 0) {
      html += '<div style="margin-bottom: 0.5rem;"><strong>المخاطر:</strong><ul style="margin: 0.25rem 0 0 1.5rem; padding: 0;">';
      for (var k = 0; k < explanation.risks.length; k++) {
        html += '<li>' + escapeHtml(explanation.risks[k]) + '</li>';
      }
      html += '</ul></div>';
    }
    
    if (explanation.next_questions && explanation.next_questions.length > 0) {
      html += '<div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border);"><strong>أسئلة للتحقيق:</strong><ul style="margin: 0.25rem 0 0 1.5rem; padding: 0;">';
      for (var l = 0; l < explanation.next_questions.length; l++) {
        html += '<li>' + escapeHtml(explanation.next_questions[l]) + '</li>';
      }
      html += '</ul></div>';
    }
    
    if (explanation.confidence !== undefined && explanation.confidence !== null) {
      html += '<div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border); font-size: 0.85rem; color: var(--basir-syr-umber);">' +
        'مستوى الثقة: <strong>' + (explanation.confidence || 0) + '%</strong>' +
        (explainedAt ? ' | تاريخ التحليل: ' + new Date(explainedAt).toLocaleString('ar-SA') : '') +
      '</div>';
    }
    
    html += '</div>';
    container.innerHTML = html;
  }
})();

