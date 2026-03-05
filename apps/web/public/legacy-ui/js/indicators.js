/**
 * Basir-OSINT — Indicators UI (P0-4)
 * Minimal management + hits feed.
 */
(function () {
  'use strict';

  var inited = false;
  var indicatorsCache = [];
  var selectedId = null;

  var listEl = document.getElementById('indicators-list');
  var refreshBtn = document.getElementById('indicators-refresh');
  var runBtn = document.getElementById('indicators-run');
  var newBtn = document.getElementById('indicator-new');

  var formIdEl = document.getElementById('indicator-form-id');
  var saveBtn = document.getElementById('indicator-save');
  var deleteBtn = document.getElementById('indicator-delete');
  var statusEl = document.getElementById('indicator-form-status');

  var nameEl = document.getElementById('indicator-name');
  var descEl = document.getElementById('indicator-description');
  var sevEl = document.getElementById('indicator-severity');
  var winEl = document.getElementById('indicator-window');
  var ruleEl = document.getElementById('indicator-rule');
  var enabledEl = document.getElementById('indicator-enabled');

  var hitsEl = document.getElementById('indicator-hits');
  var hitsRefreshBtn = document.getElementById('indicator-hits-refresh');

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
    var els = [nameEl, descEl, sevEl, winEl, ruleEl, enabledEl, saveBtn];
    for (var i = 0; i < els.length; i++) {
      if (els[i]) els[i].disabled = !enabled;
    }
  }

  function updateDeleteButton() {
    if (!deleteBtn) return;
    // Delete is only valid for existing indicators (selectedId set)
    deleteBtn.disabled = !selectedId;
  }

  function clearSelection() {
    selectedId = null;
    if (formIdEl) formIdEl.textContent = '—';
    if (nameEl) nameEl.value = '';
    if (descEl) descEl.value = '';
    if (sevEl) sevEl.value = '3';
    if (winEl) winEl.value = '24';
    if (ruleEl) ruleEl.value = '';
    if (enabledEl) enabledEl.checked = false;
    setFormEnabled(false);
    updateDeleteButton();
    setStatus('اختر مؤشرًا أو أنشئ واحدًا جديدًا.');
    renderList();
  }

  function renderList() {
    if (!listEl) return;
    if (!indicatorsCache.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد مؤشرات.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < indicatorsCache.length; i++) {
      var it = indicatorsCache[i] || {};
      var active = it.id === selectedId;
      html += '<button type="button" class="btn btn-sm ' + (active ? 'btn-primary' : '') + '" data-indicator-id="' + escapeHtml(it.id || '') + '" style="text-align:right; width: 100%;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.5rem; align-items: center;">';
      html += '<span style="flex:1; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(it.name || '—') + '</span>';
      html += '<span style="color: rgba(255,255,255,0.85); font-size: 0.85rem;">S' + escapeHtml(String(it.severity || 3)) + '</span>';
      html += '</div>';
      html += '</button>';
    }
    listEl.innerHTML = html;
    var btns = listEl.querySelectorAll('button[data-indicator-id]');
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        var id = this.getAttribute('data-indicator-id') || '';
        selectIndicator(id);
      };
    }
  }

  function fillForm(ind) {
    if (!ind) return;
    selectedId = ind.id || null;
    if (formIdEl) formIdEl.textContent = selectedId || '—';
    if (nameEl) nameEl.value = ind.name || '';
    if (descEl) descEl.value = ind.description || '';
    if (sevEl) sevEl.value = String(ind.severity != null ? ind.severity : 3);
    if (winEl) winEl.value = String(ind.time_window_hours != null ? ind.time_window_hours : 24);
    if (ruleEl) ruleEl.value = JSON.stringify(ind.rule_json || {}, null, 2);
    if (enabledEl) enabledEl.checked = !!ind.is_enabled;
    setFormEnabled(true);
    updateDeleteButton();
    setStatus('جاهز للتعديل والحفظ.');
    renderList();
  }

  function selectIndicator(id) {
    // Clicking same selected item toggles selection off
    if (id && selectedId && id === selectedId) {
      clearSelection();
      return;
    }
    var found = null;
    for (var i = 0; i < indicatorsCache.length; i++) {
      if (indicatorsCache[i].id === id) {
        found = indicatorsCache[i];
        break;
      }
    }
    if (found) fillForm(found);
  }

  function createNew() {
    fillForm({
      id: null,
      name: '',
      description: '',
      severity: 3,
      time_window_hours: 24,
      is_enabled: true,
      rule_json: { keywords: [], logic: 'AND', keyword_fields: 'both' }
    });
    if (formIdEl) formIdEl.textContent = '— (جديد)';
    selectedId = null;
    updateDeleteButton();
    // UX: focus name field so user can type immediately
    if (nameEl) {
      try { nameEl.focus(); } catch (e) {}
      try { nameEl.select(); } catch (e2) {}
    }
  }

  function loadIndicatorsList() {
    if (!window.apiRequest || !listEl) return;
    listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    window.apiRequest('/api/indicators')
      .then(function (items) {
        indicatorsCache = items || [];
        renderList();
        setStatus('اختر مؤشرًا أو أنشئ واحدًا جديدًا.');
      })
      .catch(function (err) {
        listEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
      });
  }

  function parseRuleJson() {
    var raw = ruleEl ? (ruleEl.value || '').trim() : '';
    if (!raw) return {};
    try {
      var obj = JSON.parse(raw);
      if (obj && typeof obj === 'object') return obj;
    } catch (e) {}
    throw new Error('rule_json يجب أن يكون JSON صحيح');
  }

  function saveIndicator() {
    if (!window.apiRequest) return;
    if (!nameEl || !nameEl.value.trim()) {
      if (window.showToast) window.showToast('اسم المؤشر مطلوب', 'warning');
      return;
    }
    var body = {
      id: selectedId || undefined,
      name: nameEl.value.trim(),
      description: descEl ? descEl.value : '',
      severity: sevEl ? parseInt(sevEl.value || '3', 10) : 3,
      time_window_hours: winEl ? parseInt(winEl.value || '24', 10) : 24,
      is_enabled: enabledEl ? !!enabledEl.checked : true
    };
    try {
      body.rule_json = parseRuleJson();
    } catch (e) {
      if (window.showToast) window.showToast(e.message || 'rule_json غير صالح', 'error');
      return;
    }

    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = '⏳ جاري الحفظ...';
    }
    setStatus('جاري الحفظ…');
    window.apiRequest('/api/indicators', { method: 'POST', body: body })
      .then(function (saved) {
        if (window.showToast) window.showToast('تم حفظ المؤشر', 'success');
        selectedId = saved.id;
        if (formIdEl) formIdEl.textContent = selectedId;
        loadIndicatorsList();
        setStatus('تم الحفظ.', 'success');
      })
      .catch(function (err) {
        setStatus('فشل الحفظ: ' + (err.message || ''), 'error');
        if (window.showToast) window.showToast('فشل حفظ المؤشر', 'error');
      })
      .finally(function () {
        if (saveBtn) {
          saveBtn.disabled = false;
          saveBtn.textContent = 'حفظ';
        }
      });
  }

  function deleteIndicator() {
    if (!window.apiRequest) return;
    if (!selectedId) return;
    if (!confirm('حذف هذا المؤشر؟ سيتم حذف hits التابعة له أيضاً.')) return;

    if (deleteBtn) {
      deleteBtn.disabled = true;
      deleteBtn.textContent = '⏳ حذف...';
    }
    window.apiRequest('/api/indicators/' + encodeURIComponent(selectedId), { method: 'DELETE' })
      .then(function () {
        if (window.showToast) window.showToast('تم حذف المؤشر', 'success');
        clearSelection();
        loadIndicatorsList();
        loadHits();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل حذف المؤشر: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (deleteBtn) {
          deleteBtn.textContent = 'حذف';
          updateDeleteButton();
        }
      });
  }

  function renderHits(items) {
    if (!hitsEl) return;
    items = items || [];
    if (!items.length) {
      hitsEl.innerHTML = '<div class="empty-msg">لا توجد Hits.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < items.length; i++) {
      var h = items[i] || {};
      var ev = h.evidence_json || {};
      var kws = (ev.matched_keywords || []).slice(0, 5).join('، ');
      html += '<div class="card" style="padding: 0.75rem;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap;">';
      html += '<div style="flex: 1; min-width: 240px;">';
      html += '<div><strong>Indicator:</strong> ' + escapeHtml(h.indicator_id || '') + '</div>';
      html += '<div style="color: var(--text-muted); font-size: 0.9rem;">' + escapeHtml(h.hit_time || '') + '</div>';
      if (h.document_id) {
        html += '<div style="margin-top: 0.25rem;"><strong>Document:</strong> ' + escapeHtml(h.document_id) + '</div>';
      }
      if (kws) {
        html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.9rem;">Keywords: ' + escapeHtml(kws) + '</div>';
      }
      html += '</div>';
      html += '<div style="display:flex; gap: 0.5rem; align-items:center; flex-wrap: wrap;">';
      if (h.document_id && window.openDocumentModal) {
        html += '<button type="button" class="btn btn-sm" data-open-doc="' + escapeHtml(h.document_id) + '">فتح المستند</button>';
      }
      html += '</div>';
      html += '</div>';
      html += '</div>';
    }
    hitsEl.innerHTML = html;
    var openBtns = hitsEl.querySelectorAll('button[data-open-doc]');
    for (var j = 0; j < openBtns.length; j++) {
      openBtns[j].onclick = function () {
        var docId = this.getAttribute('data-open-doc');
        if (docId && window.openDocumentModal) window.openDocumentModal(docId);
      };
    }
  }

  function loadHits() {
    if (!window.apiRequest || !hitsEl) return;
    hitsEl.innerHTML = '<div class="loading"><span>جاري تحميل hits…</span></div>';
    window.apiRequest('/api/indicators/hits?limit=200')
      .then(function (items) { renderHits(items || []); })
      .catch(function (err) {
        hitsEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
      });
  }

  function runEngine() {
    if (!window.apiRequest) return;
    if (!confirm('تشغيل المؤشرات على آخر 24 ساعة؟')) return;
    if (runBtn) {
      runBtn.disabled = true;
      runBtn.textContent = '⏳ جاري التشغيل...';
    }
    window.apiRequest('/api/indicators/run?hours=24', { method: 'POST' })
      .then(function (res) {
        if (window.showToast) window.showToast('اكتمل التشغيل: ' + (res.hits_created || 0) + ' hits', 'success');
        loadHits();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل التشغيل: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (runBtn) {
          runBtn.disabled = false;
          runBtn.textContent = 'تشغيل (آخر 24 ساعة)';
        }
      });
  }

  window.loadIndicators = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    setFormEnabled(false);
    setStatus('جاري التحميل…');
    loadIndicatorsList();
    loadHits();
  };

  function bindHandlers() {
    if (inited) return;
    inited = true;
    if (refreshBtn) refreshBtn.onclick = loadIndicatorsList;
    if (runBtn) runBtn.onclick = runEngine;
    if (newBtn) newBtn.onclick = createNew;
    if (saveBtn) saveBtn.onclick = saveIndicator;
    if (deleteBtn) deleteBtn.onclick = deleteIndicator;
    if (hitsRefreshBtn) hitsRefreshBtn.onclick = loadHits;
  }

  // Called by tabs.js, but also safe to bind immediately so "+ new" works
  // even if tab init wasn't triggered for any reason.
  window.initIndicatorsTab = bindHandlers;
  bindHandlers();
})();

