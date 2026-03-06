/**
 * Basir-OSINT — لوحة التحكم التنفيذية
 * لوحة مدير (افتراضي): KPIs + Top Flags + Top Events
 */
(function () {
  'use strict';

  var dashboardEl = document.getElementById('executive-dashboard');
  var hoursEl = document.getElementById('dashboard-hours');
  var metaEl = document.getElementById('dashboard-meta');
  var topFlagsEl = document.getElementById('dashboard-top-flags');
  var topEventsEl = document.getElementById('dashboard-top-events');
  var inited = false;

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
  }

  function renderKpis(kpis) {
    if (!dashboardEl) return;

    var docs = (kpis && typeof kpis.documents === 'number') ? kpis.documents : 0;
    var events = (kpis && typeof kpis.active_events === 'number') ? kpis.active_events : 0;
    var alerts = (kpis && typeof kpis.high_alerts === 'number') ? kpis.high_alerts : 0;
    var flags = (kpis && typeof kpis.open_flags === 'number') ? kpis.open_flags : 0;
    var sources = (kpis && typeof kpis.enabled_sources === 'number') ? kpis.enabled_sources : 0;
    var delta = (kpis && typeof kpis.docs_delta === 'number') ? kpis.docs_delta : 0;

    var deltaText = (delta === 0) ? '—' : ((delta > 0 ? '+' : '') + String(delta));
    var deltaClass = (delta > 0) ? 'up' : (delta < 0 ? 'down' : 'neutral');

    dashboardEl.innerHTML =
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="documents">' +
        '<div class="exec-label">أخبار جديدة</div>' +
        '<div class="exec-value">' + escapeHtml(docs) + '</div>' +
        '<div class="exec-sub">فتح المستندات</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="events">' +
        '<div class="exec-label">أحداث نشطة</div>' +
        '<div class="exec-value">' + escapeHtml(events) + '</div>' +
        '<div class="exec-sub">فتح الأحداث</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="alerts">' +
        '<div class="exec-label">تنبيهات عالية (غير مؤكدة)</div>' +
        '<div class="exec-value">' + escapeHtml(alerts) + '</div>' +
        '<div class="exec-sub">فتح التنبيهات</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="flags">' +
        '<div class="exec-label">Flags مفتوحة</div>' +
        '<div class="exec-value">' + escapeHtml(flags) + '</div>' +
        '<div class="exec-sub">فتح الوسوم</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="sources">' +
        '<div class="exec-label">مصادر مفعّلة</div>' +
        '<div class="exec-value">' + escapeHtml(sources) + '</div>' +
        '<div class="exec-sub">فتح المصادر</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="open-cases" title="Cases">' +
        '<div class="exec-label">Cases</div>' +
        '<div class="exec-value">🗂️</div>' +
        '<div class="exec-sub">فتح Cases</div>' +
      '</div>' +
      '<div class="exec-card" role="button" tabindex="0" data-action="go" data-tab="documents">' +
        '<div class="exec-label">تغير حجم الأخبار</div>' +
        '<div class="exec-value"><span class="trend-arrow ' + deltaClass + '">' + escapeHtml(deltaText) + '</span></div>' +
        '<div class="exec-sub">مقارنة مع الفترة السابقة</div>' +
      '</div>';
  }

  function renderTopFlags(flags) {
    if (!topFlagsEl) return;
    flags = flags || [];
    if (!flags.length) {
      topFlagsEl.innerHTML = '<div class="empty-msg">لا توجد Flags مفتوحة.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < flags.length; i++) {
      var f = flags[i] || {};
      var sev = (typeof f.severity === 'number') ? f.severity : 0;
      html += '<div class="card" style="padding: 0.65rem 0.75rem;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; align-items: baseline;">';
      html += '<strong>' + escapeHtml(f.flag_type || 'flag') + '</strong>';
      html += '<span style="color: var(--basir-syr-umber); font-size: 0.85rem;">شدة: ' + escapeHtml(sev) + '</span>';
      html += '</div>';
      if (f.rationale) {
        html += '<div style="margin-top: 0.25rem; color: var(--basir-syr-umber); font-size: 0.9rem;">' + escapeHtml(f.rationale) + '</div>';
      }
      html += '<div style="margin-top: 0.25rem; color: var(--basir-syr-umber); font-size: 0.85rem;">' +
        escapeHtml((f.object_type || '') + ' / ' + (f.object_id || '')) +
      '</div>';
      html += '<div style="margin-top: 0.5rem; display:flex; gap:0.5rem; flex-wrap:wrap;">';
      if (f.object_type === 'document' && f.object_id) {
        html += '<button type="button" class="btn btn-xs btn-primary" data-action="open-doc" data-doc-id="' + escapeHtml(f.object_id) + '">فتح المستند</button>';
      }
      html += '<button type="button" class="btn btn-xs btn-ghost" data-action="go" data-tab="flags">فتح صفحة Flags</button>';
      html += '</div>';
      html += '</div>';
    }
    topFlagsEl.innerHTML = html;
  }

  function renderTopEvents(events) {
    if (!topEventsEl) return;
    events = events || [];
    if (!events.length) {
      topEventsEl.innerHTML = '<div class="empty-msg">لا توجد أحداث بعد.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < events.length; i++) {
      var e = events[i] || {};
      var title = e.title || '—';
      var status = e.status || '—';
      var locsArr = (e.locations && e.locations.length) ? e.locations.slice(0, 2) : [];
      if (window.toArabicLocationName && locsArr.length) {
        locsArr = locsArr.map(function (x) { return window.toArabicLocationName(x); });
      }
      var locs = locsArr.length ? locsArr.join('، ') : '—';
      html += '<div class="card" style="padding: 0.65rem 0.75rem;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; align-items: baseline;">';
      html += '<strong>' + escapeHtml(title) + '</strong>';
      html += '<span style="color: var(--basir-syr-umber); font-size: 0.85rem;">' + escapeHtml(status) + '</span>';
      html += '</div>';
      html += '<div style="margin-top: 0.25rem; color: var(--basir-syr-umber); font-size: 0.9rem;">مواقع: ' + escapeHtml(locs) + '</div>';
      if (e.id) {
        html += '<div style="margin-top:0.5rem;">' +
          '<button type="button" class="btn btn-xs btn-primary" data-action="open-event" data-event-id="' + escapeHtml(e.id) + '">عرض</button>' +
        '</div>';
      }
      html += '</div>';
    }
    topEventsEl.innerHTML = html;
  }

  function setMeta(text) {
    if (!metaEl) return;
    metaEl.textContent = text || '—';
  }

  window.loadDashboard = function () {
    if (!dashboardEl) return;
    dashboardEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';

    if (topFlagsEl) topFlagsEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    if (topEventsEl) topEventsEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';

    var hours = hoursEl ? parseInt(hoursEl.value || '24', 10) : 24;
    setMeta('—');

    window.apiRequest('/api/dashboard/manager?hours=' + encodeURIComponent(String(hours)))
      .then(function (res) {
        renderKpis(res.kpis || {});
        renderTopFlags(res.top_flags || []);
        var topEvents = res.top_events || [];
        if (!topEvents.length && window.apiRequest) {
          // Fallback: إذا جدول Events فارغ، اعرض أفضل 5 أحداث من /events/cluster (تجميع فوري)
          window.apiRequest('/events/cluster?page=1&per_page=5')
            .then(function (evRes) {
              var evs = (evRes && evRes.events) ? evRes.events : [];
              // تحويل بسيط لشكل renderTopEvents
              var mapped = evs.map(function (e) {
                return {
                  id: e.id,
                  title: e.title,
                  status: e.status || 'emerging',
                  locations: (e.geographic_locations || []).map(function (x) { return x && (x.name || x.region) ? (x.name || x.region) : ''; }).filter(Boolean)
                };
              });
              if (mapped.length) {
                topEventsEl.innerHTML = '<div class="text-muted" style="margin-bottom:0.5rem;">(أحداث من التجميع)</div>';
                renderTopEvents(mapped);
              } else {
                renderTopEvents([]);
              }
            })
            .catch(function () {
              renderTopEvents([]);
            });
        } else {
          renderTopEvents(topEvents);
        }
        setMeta('آخر تحديث: ' + (res.generated_at ? res.generated_at.replace('T', ' ').slice(0, 19) : '—'));
        if (window.setLastUpdateTime) window.setLastUpdateTime();
      })
      .catch(function (err) {
        console.error('Dashboard error:', err);
        renderKpis({ documents: 0, active_events: 0, high_alerts: 0, open_flags: 0, enabled_sources: 0, docs_delta: 0 });
        renderTopFlags([]);
        renderTopEvents([]);
        setMeta('فشل التحميل');
      });
  };

  window.initDashboardTab = function () {
    if (inited) return;
    inited = true;

    if (hoursEl && !hoursEl.__bound) {
      hoursEl.__bound = true;
      hoursEl.addEventListener('change', function () {
        if (window.loadDashboard) window.loadDashboard({ forceRefresh: true });
      });
    }
    
    // زر توليد AI Brief
    var btnBrief = document.getElementById('btn-generate-brief');
    var btnExport = document.getElementById('btn-export-brief');
    
    if (btnExport && !btnExport.__bound) {
      btnExport.__bound = true;
      btnExport.addEventListener('click', function () {
        if (window.currentBrief && window.exportBrief) {
          var choice = prompt('اختر التصدير: json أو txt أو pdf', 'pdf');
          if (choice === null) return;
          var format = (String(choice).toLowerCase() || 'pdf').trim();
          if (format !== 'json' && format !== 'txt') format = 'pdf';
          window.exportBrief(window.currentBrief, format);
        } else {
          if (window.showToast) window.showToast('لا يوجد تقرير للتصدير. يرجى توليد تقرير أولاً', 'warning');
        }
      });
    }
    
    if (btnBrief && !btnBrief.__bound) {
      btnBrief.__bound = true;
      btnBrief.addEventListener('click', function () {
        if (!window.getAuthToken || !window.getAuthToken()) {
          if (window.showLoginModal) window.showLoginModal();
          return;
        }
        
        btnBrief.disabled = true;
        btnBrief.textContent = '⏳ جاري التوليد...';
        var hours = hoursEl ? parseInt(hoursEl.value || '24', 10) : 24;
        if (window.showToast) window.showToast('جاري توليد التقرير… قد يستغرق حتى دقيقتين.', 'info');
        if (window.showLoadingOverlay) window.showLoadingOverlay('جاري توليد التقرير الموجز… قد يستغرق حتى دقيقتين.');
        
        // Brief للقيادة يجب أن يتبع نطاق لوحة التحكم
        window.apiRequest('/api/briefs/custom?hours=' + encodeURIComponent(String(hours)), { method: 'POST', timeout: 180000 })
          .then(function (brief) {
            // حفظ Brief للتصدير (مع الفترة لعرضها في PDF)
            window.currentBrief = brief;
            window.currentBrief.period_hours = hours;
            window.currentBrief.period = 'آخر ' + hours + ' ساعة';
            
            // إظهار زر التصدير
            var exportBtn = document.getElementById('btn-export-brief');
            if (exportBtn) {
              exportBtn.style.display = 'inline-block';
            }
            
            // عرض التقرير في modal
            showBriefModal(brief, hours);
            btnBrief.disabled = false;
            btnBrief.textContent = '📊 تقرير موجز';
          })
          .catch(function (err) {
            if (window.showToast) {
              window.showToast('خطأ: ' + (err.message || 'فشل توليد التقرير'));
            }
            btnBrief.disabled = false;
            btnBrief.textContent = '📊 تقرير موجز';
          })
          .finally(function () {
            if (window.hideLoadingOverlay) window.hideLoadingOverlay();
          });
      });
    }

    // Click delegation: KPIs + dashboard quick actions
    var dash = document.getElementById('dashboard-section');
    if (dash && !dash.__dashBound) {
      dash.__dashBound = true;
      dash.addEventListener('click', function (e) {
        var btn = e.target && e.target.closest ? e.target.closest('[data-action]') : null;
        if (!btn) return;
        var action = btn.getAttribute('data-action');
        if (action === 'go') {
          var tab = btn.getAttribute('data-tab');
          if (tab && window.showTab) window.showTab(tab);
          return;
        }
        if (action === 'open-cases') {
          document.dispatchEvent(new CustomEvent('basir-open-cases'));
          return;
        }
        if (action === 'open-doc') {
          var id = btn.getAttribute('data-doc-id');
          if (id && window.openDocumentModal) window.openDocumentModal(id);
          return;
        }
        if (action === 'open-event') {
          var eid = btn.getAttribute('data-event-id');
          if (eid && window.apiRequest && window.openEventFromData) {
            window.apiRequest('/events/cluster?page=1&per_page=80').then(function (data) {
              var evs = (data && data.events) || [];
              for (var i = 0; i < evs.length; i++) {
                if (String(evs[i].id) === String(eid)) {
                  window.openEventFromData(evs[i]);
                  return;
                }
              }
              if (window.showTab) window.showTab('events');
            }).catch(function () {
              if (window.showTab) window.showTab('events');
            });
          } else if (window.showTab) {
            window.showTab('events');
          }
          return;
        }
      });
    }
  };
  
  function showBriefModal(brief, hours) {
    // إنشاء modal للتقرير
    var modal = document.createElement('div');
    modal.className = 'document-modal open';
    modal.id = 'brief-modal';
    
    var html = '<div class="document-modal-content" style="max-width: 900px;">';
    html += '<div class="document-modal-header">';
    html += '<h3>📊 تقرير موجز AI <span style="color: var(--basir-syr-umber); font-size: 0.9rem;">(آخر ' + escapeHtml(String(hours || 24)) + ' ساعة)</span></h3>';
    html += '<button class="document-modal-close" id="brief-modal-close">×</button>';
    html += '</div>';
    html += '<div class="document-modal-body">';
    
    // Executive Summary
    html += '<div style="margin-bottom: 1.5rem; padding: 1rem; background: rgba(var(--basir-syr-wheat-rgb), 0.14); border-radius: 6px; border-left: 4px solid var(--basir-syr-forest);">';
    html += '<h4 style="margin: 0 0 0.5rem 0; color: var(--basir-syr-forest);">ملخص تنفيذي</h4>';
    html += '<p style="margin: 0; line-height: 1.6;">' + escapeHtml(brief.executive_summary || '—') + '</p>';
    html += '</div>';
    
    // Top Alerts
    if (brief.top_alerts && brief.top_alerts.length > 0) {
      html += '<div style="margin-bottom: 1.5rem;">';
      html += '<h4 style="margin: 0 0 0.75rem 0;">أهم التنبيهات</h4>';
      for (var i = 0; i < brief.top_alerts.length; i++) {
        var alert = brief.top_alerts[i];
        var severity = (alert.severity || 'medium').toUpperCase();
        var severityColor = 'var(--basir-syr-charcoal)';
        if (severity === 'CRITICAL') severityColor = 'var(--basir-severity-critical)';
        else if (severity === 'HIGH') severityColor = 'var(--basir-severity-high)';
        else if (severity === 'MEDIUM') severityColor = 'var(--basir-severity-elevated)';
        else if (severity === 'LOW') severityColor = 'var(--basir-severity-normal)';
        html += '<div class="brief-alert-item" style="padding: 0.75rem; margin-bottom: 0.5rem; background: var(--basir-bg-card); border: 1px solid var(--basir-border); border-radius: 6px; border-left: 4px solid ' + severityColor + ';">';
        html += '<div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 0.5rem;">';
        html += '<strong>' + escapeHtml(alert.severity || '—') + '</strong>';
        html += '<span style="font-size: 0.85rem; color: var(--basir-syr-umber);">ID: ' + escapeHtml(alert.id || '—') + '</span>';
        html += '</div>';
        html += '<div style="margin-bottom: 0.5rem;">' + escapeHtml(alert.summary || '—') + '</div>';
        html += '<div style="font-size: 0.9rem; color: var(--basir-syr-forest);"><strong>التوصية:</strong> ' + escapeHtml(alert.recommendation || '—') + '</div>';
        html += '<div style="margin-top: 0.5rem; display:flex; gap:0.5rem; flex-wrap:wrap;">';
        if (alert.id) {
          html += '<button type="button" class="btn btn-xs btn-ghost" data-action="brief-trace-alert" data-alert-id="' + escapeHtml(alert.id) + '">🔍 Trace</button>';
        }
        html += '<button type="button" class="btn btn-xs btn-ghost" data-action="brief-go" data-tab="alerts">فتح التنبيهات</button>';
        html += '</div>';
        html += '</div>';
      }
      html += '</div>';
    }
    
    // Top Events
    if (brief.top_events && brief.top_events.length > 0) {
      html += '<div style="margin-bottom: 1.5rem;">';
      html += '<h4 style="margin: 0 0 0.75rem 0;">أهم الأحداث</h4>';
      for (var j = 0; j < brief.top_events.length; j++) {
        var event = brief.top_events[j];
        html += '<div class="brief-event-item" style="padding: 0.75rem; margin-bottom: 0.5rem; background: var(--basir-bg-card); border: 1px solid var(--basir-border); border-radius: 6px;">';
        html += '<div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 0.5rem;">';
        html += '<strong>' + escapeHtml(event.title || '—') + '</strong>';
        html += '<span style="font-size: 0.85rem; color: var(--basir-syr-umber);">الثقة: ' + (event.confidence || 0) + '%</span>';
        html += '</div>';
        html += '<div>' + escapeHtml(event.summary || '—') + '</div>';
        html += '<div style="margin-top: 0.5rem; display:flex; gap:0.5rem; flex-wrap:wrap;">';
        if (event.id) {
          html += '<button type="button" class="btn btn-xs btn-primary" data-action="brief-open-event" data-event-id="' + escapeHtml(event.id) + '">عرض الحدث</button>';
        }
        html += '<button type="button" class="btn btn-xs btn-ghost" data-action="brief-go" data-tab="events">فتح الأحداث</button>';
        html += '</div>';
        html += '</div>';
      }
      html += '</div>';
    }
    
    // Recommended Actions
    if (brief.recommended_actions && brief.recommended_actions.length > 0) {
      html += '<div style="margin-bottom: 1.5rem; padding: 1rem; background: rgba(var(--basir-syr-wheat-rgb), 0.14); border-radius: 6px;">';
      html += '<h4 style="margin: 0 0 0.75rem 0;">الإجراءات الموصى بها</h4>';
      html += '<ul style="margin: 0; padding-right: 1.5rem;">';
      for (var k = 0; k < brief.recommended_actions.length; k++) {
        html += '<li style="margin-bottom: 0.5rem;">' + escapeHtml(brief.recommended_actions[k]) + '</li>';
      }
      html += '</ul>';
      html += '</div>';
    }
    
    // Confidence Assessment
    html += '<div style="padding: 0.75rem; background: rgba(var(--basir-syr-wheat-rgb), 0.14); border-radius: 6px; font-size: 0.9rem;">';
    html += '<strong>تقييم الثقة:</strong> ' + escapeHtml(brief.confidence_assessment || '—');
    html += '</div>';
    
    html += '</div>';
    html += '</div>';
    
    modal.innerHTML = html;
    document.body.appendChild(modal);

    // Actions inside brief modal
    modal.addEventListener('click', function (e) {
      var btn = e.target && e.target.closest ? e.target.closest('[data-action]') : null;
      if (!btn) return;
      var action = btn.getAttribute('data-action');
      if (action === 'brief-go') {
        var tab = btn.getAttribute('data-tab');
        if (tab && window.showTab) {
          closeBriefModal(modal);
          setTimeout(function () { window.showTab(tab); }, 200);
        }
        return;
      }
      if (action === 'brief-trace-alert') {
        var alertId = btn.getAttribute('data-alert-id');
        if (!alertId) return;
        if (window.showTraceability) {
          window.showTraceability('alert', alertId);
          return;
        }
        // fallback: jump to alerts and search by id
        if (window.showTab) {
          closeBriefModal(modal);
          setTimeout(function () {
            window.showTab('alerts');
            var s = document.getElementById('alerts-search');
            if (s) s.value = String(alertId);
            if (window.loadAlerts) window.loadAlerts();
          }, 250);
        }
        return;
      }
      if (action === 'brief-open-event') {
        var eventId = btn.getAttribute('data-event-id');
        if (!eventId) return;
        closeBriefModal(modal);
        // Open event modal from cluster data (works even when Event table is empty)
        if (window.apiRequest && window.openEventFromData) {
          window.apiRequest('/events/cluster?page=1&per_page=120').then(function (data) {
            var evs = (data && data.events) || [];
            for (var i = 0; i < evs.length; i++) {
              if (String(evs[i].id) === String(eventId)) {
                window.openEventFromData(evs[i]);
                return;
              }
            }
            if (window.showTab) window.showTab('events');
          }).catch(function () {
            if (window.showTab) window.showTab('events');
          });
        } else if (window.showTab) {
          window.showTab('events');
        }
      }
    });
    
    // إغلاق Modal
    var closeBtn = modal.querySelector('#brief-modal-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', function () {
        closeBriefModal(modal);
      });
    }
    
    // إغلاق عند النقر خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeBriefModal(modal);
      }
    });
    
    // إغلاق عند الضغط على ESC
    var escHandler = function (e) {
      if (e.key === 'Escape' && modal.classList.contains('open')) {
        closeBriefModal(modal);
        document.removeEventListener('keydown', escHandler);
      }
    };
    document.addEventListener('keydown', escHandler);
  }
  
  function closeBriefModal(modal) {
    if (!modal) return;
    modal.classList.remove('open');
    setTimeout(function () {
      if (modal.parentNode) {
        modal.parentNode.removeChild(modal);
      }
    }, 300);
  }
})();

