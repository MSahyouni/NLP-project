/**
 * Basir-OSINT — Early Warning Thresholds UI (P2)
 */
(function () {
  'use strict';

  var inited = false;
  var cache = [];
  var selectedId = null;

  // قيادة-friendly labels + short explanations (keep keys stable for API/DB)
  var METRIC_I18N = {
    anomaly_deviation_threshold: {
      label: 'حدّ الانحراف (كشف الشذوذ)',
      desc: 'الحد الأدنى للانحراف عن النمط الطبيعي الذي عنده يُطلق النظام تنبيه شذوذ.'
    },
    spike_zscore_threshold: {
      label: 'حدّ القفزة المفاجئة',
      desc: 'قيمة العتبة التي تحدد متى تُعد الزيادة المفاجئة كبيرة بما يكفي لإطلاق تنبيه.'
    },
    spike_time_window_hours: {
      label: 'نافذة القفزة (ساعات)',
      desc: 'الفترة الزمنية (بالساعات) المستخدمة لحساب القفزة المفاجئة.'
    },
    trend_window_hours: {
      label: 'نافذة الاتجاه (ساعات)',
      desc: 'الفترة الزمنية (بالساعات) المستخدمة لحساب الاتجاه العام (ارتفاع/انخفاض تدريجي).'
    },
    min_docs_for_detection: {
      label: 'الحد الأدنى للأخبار للتنبيه',
      desc: 'أقل عدد من الأخبار/الوثائق المطلوبة قبل تشغيل الكشف وتفعيل التنبيه.'
    },
    geo_spread_min_regions: {
      label: 'الحد الأدنى للانتشار الجغرافي',
      desc: 'أقل عدد مناطق/أقاليم مختلفة يجب أن يظهر فيها النمط قبل اعتباره واسع الانتشار.'
    },
    key_actor_min_mentions: {
      label: 'الحد الأدنى لذكر الجهات/الأشخاص المهمين',
      desc: 'أقل عدد مرات ذكر جهة/شخص مهم قبل اعتباره عاملًا مؤثرًا في التنبيه.'
    }
  };

  var listEl = document.getElementById('ew-thresholds-list');
  var refreshBtn = document.getElementById('ew-thresholds-refresh');
  var newBtn = document.getElementById('ew-thresholds-new');
  var runBtn = document.getElementById('ew-run');

  var idEl = document.getElementById('ew-threshold-id');
  var statusEl = document.getElementById('ew-threshold-status');
  var saveBtn = document.getElementById('ew-threshold-save');
  var deleteBtn = document.getElementById('ew-threshold-delete');

  var scopeEl = document.getElementById('ew-threshold-scope');
  var scopeValueEl = document.getElementById('ew-threshold-scope-value');
  var metricEl = document.getElementById('ew-threshold-metric');
  var metricCustomEl = document.getElementById('ew-threshold-metric-custom');
  var valueEl = document.getElementById('ew-threshold-value');
  var enabledEl = document.getElementById('ew-threshold-enabled');
  var metricHelpEl = document.getElementById('ew-threshold-metric-help');

  var alertsEl = document.getElementById('ew-alerts');
  var alertsClearBtn = document.getElementById('ew-alerts-clear');

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
  }

  function setStatus(text, type) {
    if (!statusEl) return;
    statusEl.textContent = text || '—';
    if (type === 'error') statusEl.style.color = 'var(--error)';
    else if (type === 'success') statusEl.style.color = 'var(--success)';
    else statusEl.style.color = 'var(--text-muted)';
  }

  function setFormEnabled(enabled) {
    var els = [scopeEl, scopeValueEl, metricEl, metricCustomEl, valueEl, enabledEl, saveBtn];
    for (var i = 0; i < els.length; i++) if (els[i]) els[i].disabled = !enabled;
  }

  function getMetricInfo(metricKey) {
    if (!metricKey) return null;
    var key = String(metricKey).trim();
    return METRIC_I18N[key] || null;
  }

  function getSelectedMetricKey() {
    if (!metricEl) return '';
    var v = String(metricEl.value || '').trim();
    if (v === '__custom__') {
      return String((metricCustomEl && metricCustomEl.value) || '').trim();
    }
    return v;
  }

  function syncMetricCustomVisibility() {
    if (!metricEl || !metricCustomEl) return;
    var isCustom = String(metricEl.value || '') === '__custom__';
    metricCustomEl.style.display = isCustom ? '' : 'none';
    metricCustomEl.disabled = !isCustom || metricEl.disabled;
    if (!isCustom) metricCustomEl.value = '';
  }

  function renderMetricHelp(metricKey) {
    if (!metricHelpEl) return;
    var info = getMetricInfo(metricKey);
    if (!metricKey) {
      metricHelpEl.textContent = '—';
      return;
    }
    if (!info) {
      metricHelpEl.innerHTML =
        '<strong>مخصص</strong>' +
        '<div style="margin-top: 0.25rem;">استخدم هذا الخيار فقط إذا أضفت معيارًا جديدًا في النظام وتعرف مفتاحه التقني.</div>';
      return;
    }
    metricHelpEl.innerHTML =
      '<strong>' + escapeHtml(info.label) + '</strong>' +
      '<div style="margin-top: 0.25rem;">' + escapeHtml(info.desc) + '</div>';
  }

  function updateDeleteButton() {
    if (!deleteBtn) return;
    deleteBtn.disabled = !selectedId;
  }

  function clearSelection() {
    selectedId = null;
    if (idEl) idEl.textContent = '—';
    if (scopeEl) scopeEl.value = 'global';
    if (scopeValueEl) scopeValueEl.value = '';
    if (metricEl) metricEl.value = '';
    if (metricCustomEl) metricCustomEl.value = '';
    syncMetricCustomVisibility();
    if (valueEl) valueEl.value = '';
    if (enabledEl) enabledEl.checked = false;
    setFormEnabled(false);
    updateDeleteButton();
    setStatus('اختر عتبة أو أنشئ واحدة جديدة.');
    renderList();
  }

  function renderList() {
    if (!listEl) return;
    if (!cache.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد عتبات.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < cache.length; i++) {
      var t = cache[i] || {};
      var active = t.id === selectedId;
      var info = getMetricInfo(t.metric);
      var label = info ? info.label : (t.metric || '—');
      var desc = info ? info.desc : '';
      html += '<button type="button" class="btn btn-sm ' + (active ? 'btn-primary' : '') + '" data-th-id="' + escapeHtml(t.id || '') + '" style="text-align:right; width: 100%;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.5rem; align-items: center;">';
      html += '<span style="flex:1; overflow:hidden;">';
      html += '<span title="' + escapeHtml(desc) + '" style="display:block; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(label) + '</span>';
      if (t.metric) {
        // Use theme token for contrast (light + dark)
        html += '<span style="display:block; color: var(--text-secondary); font-size: 0.78rem; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(String(t.metric)) + '</span>';
      }
      html += '</span>';
      html += '<span style="color: rgba(255,255,255,0.85); font-size: 0.85rem;">' + escapeHtml(String(t.value)) + '</span>';
      html += '</div>';
      html += '</button>';
    }
    listEl.innerHTML = html;
    var btns = listEl.querySelectorAll('button[data-th-id]');
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        var id = this.getAttribute('data-th-id') || '';
        selectThreshold(id);
      };
    }
  }

  function fillForm(t) {
    selectedId = t && t.id ? t.id : null;
    if (idEl) idEl.textContent = selectedId || '—';
    if (scopeEl) scopeEl.value = t.scope || 'global';
    if (scopeValueEl) scopeValueEl.value = t.scope_value || '';
    if (metricEl) {
      var mk = (t.metric || '').trim();
      if (mk && !getMetricInfo(mk)) {
        metricEl.value = '__custom__';
        if (metricCustomEl) metricCustomEl.value = mk;
      } else {
        metricEl.value = mk;
        if (metricCustomEl) metricCustomEl.value = '';
      }
      syncMetricCustomVisibility();
    }
    if (valueEl) valueEl.value = (t.value != null) ? String(t.value) : '';
    if (enabledEl) enabledEl.checked = (t.is_enabled !== false);
    renderMetricHelp(getSelectedMetricKey());
    setFormEnabled(true);
    updateDeleteButton();
    setStatus('جاهز للحفظ.');
    renderList();
  }

  function selectThreshold(id) {
    if (id && selectedId && id === selectedId) {
      clearSelection();
      return;
    }
    for (var i = 0; i < cache.length; i++) {
      if (cache[i].id === id) return fillForm(cache[i]);
    }
  }

  function createNew() {
    fillForm({ id: null, scope: 'global', scope_value: '', metric: '', value: 0, is_enabled: true });
    if (idEl) idEl.textContent = '— (جديد)';
    selectedId = null;
    updateDeleteButton();
  }

  function loadList() {
    if (!window.apiRequest || !listEl) return;
    listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    window.apiRequest('/api/early-warning/thresholds?scope=global')
      .then(function (items) {
        cache = items || [];
        renderList();
        setStatus('اختر عتبة أو أنشئ واحدة جديدة.');
      })
      .catch(function (err) {
        listEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
      });
  }

  function save() {
    if (!window.apiRequest) return;
    var metricKey = getSelectedMetricKey();
    if (!metricKey) {
      if (window.showToast) window.showToast('metric مطلوب', 'warning');
      return;
    }
    var body = {
      id: selectedId || undefined,
      scope: scopeEl ? scopeEl.value : 'global',
      scope_value: scopeValueEl ? (scopeValueEl.value || '') : '',
      metric: metricKey,
      value: valueEl ? parseFloat(valueEl.value || '0') : 0,
      is_enabled: enabledEl ? !!enabledEl.checked : true
    };
    if (body.scope_value === '') body.scope_value = null;

    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = '⏳ جاري الحفظ...';
    }
    setStatus('جاري الحفظ…');
    window.apiRequest('/api/early-warning/thresholds', { method: 'POST', body: body })
      .then(function () {
        if (window.showToast) window.showToast('تم حفظ العتبة', 'success');
        loadList();
        setStatus('تم الحفظ.', 'success');
      })
      .catch(function (err) {
        setStatus('فشل الحفظ: ' + (err.message || ''), 'error');
        if (window.showToast) window.showToast('فشل حفظ العتبة', 'error');
      })
      .finally(function () {
        if (saveBtn) {
          saveBtn.disabled = false;
          saveBtn.textContent = 'حفظ';
        }
      });
  }

  function deleteThreshold() {
    if (!window.apiRequest) return;
    if (!selectedId) return;
    if (!confirm('حذف هذه العتبة؟')) return;
    if (deleteBtn) {
      deleteBtn.disabled = true;
      deleteBtn.textContent = '⏳ حذف...';
    }
    window.apiRequest('/api/early-warning/thresholds/' + encodeURIComponent(selectedId), { method: 'DELETE' })
      .then(function () {
        if (window.showToast) window.showToast('تم حذف العتبة', 'success');
        clearSelection();
        loadList();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل حذف العتبة: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (deleteBtn) {
          deleteBtn.textContent = 'حذف';
          updateDeleteButton();
        }
      });
  }

  function renderAlerts(res) {
    if (!alertsEl) return;
    var alerts = (res && res.alerts) ? res.alerts : [];

    // Render a run summary even if there are no alerts.
    var summary = (res && res.run_summary) ? res.run_summary : null;
    var summaryHtml = '';
    if (summary) {
      var hours = summary.hours != null ? summary.hours : 24;
      var docsN = summary.documents_considered != null ? summary.documents_considered : (res.documents_considered || 0);
      var alertsN = summary.alerts_count != null ? summary.alerts_count : (alerts.length || 0);
      var dedupAware = summary.dedup_aware === true ? 'نعم' : 'لا';
      var thrN = summary.thresholds_enabled_count != null ? summary.thresholds_enabled_count : (res.thresholds ? Object.keys(res.thresholds).length : 0);
      var ms = summary.execution_time_ms != null ? summary.execution_time_ms : null;
      var dups = summary.duplicates_in_window != null ? summary.duplicates_in_window : null;
      var since = summary.since || null;
      var until = summary.until || null;

      summaryHtml += '<div class="card" style="padding: 0.75rem; margin-bottom: 0.75rem;">';
      summaryHtml += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap; align-items: baseline;">';
      summaryHtml += '<div><strong>ملخص التشغيل</strong> <span style="color: var(--text-secondary); font-size: 0.9rem;">(آخر ' + escapeHtml(String(hours)) + ' ساعة)</span></div>';
      summaryHtml += '<div style="color: var(--text-muted); font-size: 0.9rem;">' + (ms != null ? ('مدة التنفيذ: ' + escapeHtml(String(ms)) + ' ms') : '') + '</div>';
      summaryHtml += '</div>';
      summaryHtml += '<div style="margin-top: 0.5rem; display:flex; gap: 0.75rem; flex-wrap: wrap; color: var(--text-secondary);">';
      summaryHtml += '<span><strong style="color: var(--text);">الأخبار المفحوصة:</strong> ' + escapeHtml(String(docsN)) + '</span>';
      if (dups != null) summaryHtml += '<span><strong style="color: var(--text);">المكررات:</strong> ' + escapeHtml(String(dups)) + '</span>';
      summaryHtml += '<span><strong style="color: var(--text);">التنبيهات:</strong> ' + escapeHtml(String(alertsN)) + '</span>';
      summaryHtml += '<span><strong style="color: var(--text);">Dedup-aware:</strong> ' + dedupAware + '</span>';
      summaryHtml += '<span><strong style="color: var(--text);">العتبات المفعّلة:</strong> ' + escapeHtml(String(thrN)) + '</span>';
      summaryHtml += '</div>';
      if (since || until) {
        summaryHtml += '<div style="margin-top: 0.35rem; color: var(--text-muted); font-size: 0.85rem;">';
        summaryHtml += '<strong>النطاق الزمني:</strong> ';
        summaryHtml += (since ? escapeHtml(String(since)) : '—') + ' → ' + (until ? escapeHtml(String(until)) : '—');
        summaryHtml += '</div>';
      }
      summaryHtml += '</div>';
    }

    if (!alerts.length) {
      alertsEl.innerHTML = summaryHtml + '<div class="empty-msg">لا توجد تنبيهات.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < alerts.length; i++) {
      var a = alerts[i] || {};
      var meta = a.metadata || {};
      var docIds = meta.document_ids || meta.documents || null;
      html += '<div class="card" style="padding: 0.75rem;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap;">';
      html += '<div style="flex:1; min-width: 240px;">';
      html += '<div><strong>' + escapeHtml(a.alert_type || 'ALERT') + '</strong> · ' + escapeHtml(a.severity || '') + ' · ' + escapeHtml(a.level || '') + '</div>';
      html += '<div style="margin-top: 0.25rem;">' + escapeHtml(a.message || '') + '</div>';
      if (a.explanation) {
        html += '<div style="margin-top: 0.5rem; color: var(--text-muted); font-size: 0.9rem; white-space: pre-wrap;">' + escapeHtml(a.explanation) + '</div>';
      }
      // show compact metadata
      try {
        var metaKeys = Object.keys(meta || {}).slice(0, 8);
        if (metaKeys.length) {
          html += '<div style="margin-top: 0.5rem; font-size: 0.85rem; color: var(--text-muted);">';
          html += '<strong>metadata:</strong> ';
          html += escapeHtml(JSON.stringify(meta, null, 0).slice(0, 240));
          html += '</div>';
        }
      } catch (e) {}
      html += '</div>';
      html += '</div>';
      if (docIds && docIds.length) {
        html += '<div style="margin-top: 0.5rem; display:flex; gap: 0.5rem; flex-wrap: wrap;">';
        for (var j = 0; j < Math.min(6, docIds.length); j++) {
          html += '<button type="button" class="btn btn-sm" data-open-doc="' + escapeHtml(String(docIds[j])) + '">فتح مستند</button>';
        }
        html += '</div>';
      }
      html += '</div>';
    }
    alertsEl.innerHTML = summaryHtml + html;

    var openBtns = alertsEl.querySelectorAll('button[data-open-doc]');
    for (var k = 0; k < openBtns.length; k++) {
      openBtns[k].onclick = function () {
        var docId = this.getAttribute('data-open-doc');
        if (docId && window.openDocumentModal) window.openDocumentModal(docId);
      };
    }
  }

  function run() {
    if (!window.apiRequest) return;
    if (runBtn) {
      runBtn.disabled = true;
      runBtn.textContent = '⏳ جاري التشغيل...';
    }
    if (alertsEl) alertsEl.innerHTML = '<div class="loading"><span>جاري التشغيل…</span></div>';
    window.apiRequest('/api/early-warning/run?hours=24', { method: 'POST' })
      .then(function (res) {
        renderAlerts(res);
        if (window.showToast) window.showToast('اكتمل التشغيل', 'success');
      })
      .catch(function (err) {
        if (alertsEl) alertsEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
        if (window.showToast) window.showToast('فشل تشغيل الإنذار', 'error');
      })
      .finally(function () {
        if (runBtn) {
          runBtn.disabled = false;
          runBtn.textContent = 'تشغيل الإنذار (آخر 24 ساعة)';
        }
      });
  }

  window.loadEarlyWarningThresholds = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    setFormEnabled(false);
    loadList();
    if (alertsEl) alertsEl.innerHTML = '<div class="empty-msg">—</div>';
  };

  window.initThresholdsTab = function () {
    if (inited) return;
    inited = true;
    if (refreshBtn) refreshBtn.onclick = loadList;
    if (newBtn) newBtn.onclick = createNew;
    if (saveBtn) saveBtn.onclick = save;
    if (deleteBtn) deleteBtn.onclick = deleteThreshold;
    if (runBtn) runBtn.onclick = run;
    if (alertsClearBtn) alertsClearBtn.onclick = function () { if (alertsEl) alertsEl.innerHTML = '<div class="empty-msg">—</div>'; };
    if (metricEl) {
      metricEl.onchange = function () {
        syncMetricCustomVisibility();
        renderMetricHelp(getSelectedMetricKey());
        if (metricEl.value === '__custom__' && metricCustomEl) metricCustomEl.focus();
      };
      metricEl.oninput = function () { renderMetricHelp(getSelectedMetricKey()); };
      syncMetricCustomVisibility();
      renderMetricHelp(getSelectedMetricKey());
    }
    if (metricCustomEl) {
      metricCustomEl.oninput = function () { renderMetricHelp(getSelectedMetricKey()); };
    }
  };
})();

