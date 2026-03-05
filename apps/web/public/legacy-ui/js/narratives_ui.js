/**
 * Basir-OSINT — Narratives UI (P2)
 */
(function () {
  'use strict';

  var inited = false;
  var rulesCache = [];
  var selectedId = null;
  var AUTO_FLAG_KEY = 'basir_narratives_auto_flag';
  var AUTO_FLAG_DONE_KEY = 'basir_narratives_auto_flag_done'; // map hit_id -> true

  var rulesListEl = document.getElementById('narratives-rules-list');
  var rulesRefreshBtn = document.getElementById('narratives-rules-refresh');
  var newBtn = document.getElementById('narratives-new');
  var runBtn = document.getElementById('narratives-run');
  var autoFlagEl = document.getElementById('narratives-auto-flag');

  var idEl = document.getElementById('narratives-rule-id');
  var saveBtn = document.getElementById('narratives-save');
  var deleteBtn = document.getElementById('narratives-delete');
  var statusEl = document.getElementById('narratives-status');

  var nameEl = document.getElementById('narratives-name');
  var descEl = document.getElementById('narratives-description');
  var windowEl = document.getElementById('narratives-window');
  var enabledEl = document.getElementById('narratives-enabled');
  var ruleEl = document.getElementById('narratives-rule');

  var hitsEl = document.getElementById('narratives-hits');
  var hitsRefreshBtn = document.getElementById('narratives-hits-refresh');

  function getAutoFlagEnabled() {
    try { return localStorage.getItem(AUTO_FLAG_KEY) === '1'; } catch (e) { return false; }
  }

  function setAutoFlagEnabled(v) {
    try { localStorage.setItem(AUTO_FLAG_KEY, v ? '1' : '0'); } catch (e) {}
  }

  function loadAutoFlagDone() {
    try {
      var raw = localStorage.getItem(AUTO_FLAG_DONE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (e) {
      return {};
    }
  }

  function saveAutoFlagDone(mapObj) {
    try { localStorage.setItem(AUTO_FLAG_DONE_KEY, JSON.stringify(mapObj || {})); } catch (e) {}
  }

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
    var els = [nameEl, descEl, windowEl, enabledEl, ruleEl, saveBtn];
    for (var i = 0; i < els.length; i++) if (els[i]) els[i].disabled = !enabled;
  }

  function updateDeleteButton() {
    if (!deleteBtn) return;
    deleteBtn.disabled = !selectedId;
  }

  function clearSelection() {
    selectedId = null;
    if (idEl) idEl.textContent = '—';
    if (nameEl) nameEl.value = '';
    if (descEl) descEl.value = '';
    if (windowEl) windowEl.value = '24';
    if (enabledEl) enabledEl.checked = false;
    if (ruleEl) ruleEl.value = '';
    setFormEnabled(false);
    updateDeleteButton();
    setStatus('اختر قاعدة أو أنشئ واحدة جديدة.');
    renderRules();
  }

  function renderRules() {
    if (!rulesListEl) return;
    if (!rulesCache.length) {
      rulesListEl.innerHTML = '<div class="empty-msg">لا توجد قواعد.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < rulesCache.length; i++) {
      var r = rulesCache[i] || {};
      var active = r.id === selectedId;
      html += '<button type="button" class="btn btn-sm ' + (active ? 'btn-primary' : '') + '" data-rule-id="' + escapeHtml(r.id || '') + '" style="text-align:right; width: 100%;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.5rem; align-items: center;">';
      html += '<span style="flex:1; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(r.name || '—') + '</span>';
      html += '<span style="color: rgba(255,255,255,0.85); font-size: 0.85rem;">' + (r.is_enabled ? 'ON' : 'OFF') + '</span>';
      html += '</div>';
      html += '</button>';
    }
    rulesListEl.innerHTML = html;
    var btns = rulesListEl.querySelectorAll('button[data-rule-id]');
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        var id = this.getAttribute('data-rule-id') || '';
        selectRule(id);
      };
    }
  }

  function fillForm(r) {
    selectedId = r && r.id ? r.id : null;
    if (idEl) idEl.textContent = selectedId || '—';
    if (nameEl) nameEl.value = r.name || '';
    if (descEl) descEl.value = r.description || '';
    if (windowEl) windowEl.value = String(r.time_window_hours != null ? r.time_window_hours : 24);
    if (enabledEl) enabledEl.checked = (r.is_enabled !== false);
    if (ruleEl) ruleEl.value = JSON.stringify(r.rule_json || {}, null, 2);
    setFormEnabled(true);
    updateDeleteButton();
    setStatus('جاهز للحفظ.');
    renderRules();
  }

  function createNew() {
    fillForm({ id: null, name: '', description: '', time_window_hours: 24, is_enabled: true, rule_json: { keywords: [], logic: 'OR', keyword_fields: 'both' } });
    if (idEl) idEl.textContent = '— (جديد)';
    selectedId = null;
    updateDeleteButton();
  }

  function selectRule(id) {
    if (id && selectedId && id === selectedId) {
      clearSelection();
      return;
    }
    for (var i = 0; i < rulesCache.length; i++) if (rulesCache[i].id === id) return fillForm(rulesCache[i]);
  }

  function loadRules() {
    if (!window.apiRequest || !rulesListEl) return;
    rulesListEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    window.apiRequest('/api/narratives/rules')
      .then(function (items) {
        rulesCache = items || [];
        renderRules();
        setStatus('اختر قاعدة أو أنشئ واحدة جديدة.');
      })
      .catch(function (err) {
        rulesListEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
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

  function saveRule() {
    if (!window.apiRequest) return;
    if (!nameEl || !nameEl.value.trim()) {
      if (window.showToast) window.showToast('اسم القاعدة مطلوب', 'warning');
      return;
    }
    var body = {
      id: selectedId || undefined,
      name: nameEl.value.trim(),
      description: descEl ? descEl.value : '',
      time_window_hours: windowEl ? parseInt(windowEl.value || '24', 10) : 24,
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
    window.apiRequest('/api/narratives/rules', { method: 'POST', body: body })
      .then(function () {
        if (window.showToast) window.showToast('تم حفظ القاعدة', 'success');
        loadRules();
        setStatus('تم الحفظ.', 'success');
      })
      .catch(function (err) {
        setStatus('فشل الحفظ: ' + (err.message || ''), 'error');
        if (window.showToast) window.showToast('فشل حفظ القاعدة', 'error');
      })
      .finally(function () {
        if (saveBtn) {
          saveBtn.disabled = false;
          saveBtn.textContent = 'حفظ القاعدة';
        }
      });
  }

  function deleteRule() {
    if (!window.apiRequest) return;
    if (!selectedId) return;
    if (!confirm('حذف هذه القاعدة؟ سيتم حذف hits التابعة لها أيضاً.')) return;

    if (deleteBtn) {
      deleteBtn.disabled = true;
      deleteBtn.textContent = '⏳ حذف...';
    }
    window.apiRequest('/api/narratives/rules/' + encodeURIComponent(selectedId), { method: 'DELETE' })
      .then(function () {
        if (window.showToast) window.showToast('تم حذف القاعدة', 'success');
        clearSelection();
        loadRules();
        // Refresh hits panel too
        if (window.loadNarratives) window.loadNarratives();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل حذف القاعدة: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (deleteBtn) {
          deleteBtn.textContent = 'حذف';
          updateDeleteButton();
        }
      });
  }

  function buildFlagBody(docId, ruleId, score, matchedKeywords, hitId) {
    return {
      object_type: 'document',
      object_id: docId,
      flag_type: 'narrative',
      severity: 3,
      rationale_text: 'Narrative hit detected (rule=' + ruleId + ', score=' + score + ')',
      evidence_json: {
        source: 'narratives_ui',
        rule_id: ruleId,
        score: score,
        hit_id: hitId || null,
        matched_keywords: matchedKeywords || []
      }
    };
  }

  function markAutoFlagDone(hitId) {
    if (!hitId) return;
    var done = loadAutoFlagDone();
    done[hitId] = true;
    try {
      var keys = Object.keys(done);
      if (keys.length > 2000) {
        for (var i = 0; i < 500; i++) delete done[keys[i]];
      }
    } catch (e) {}
    saveAutoFlagDone(done);
  }

  function pickOrCreateCaseId() {
    var cases = window.getCases ? window.getCases() : {};
    var caseIds = Object.keys(cases || {});
    if (caseIds.length === 0) {
      if (confirm('لا توجد Cases. هل تريد إنشاء Case جديد؟')) {
        var title = prompt('اسم Case:');
        if (title && title.trim()) {
          return window.createCase ? window.createCase(title.trim()) : null;
        }
      }
      return null;
    }
    var selected = prompt('اختر Case (اكتب الرقم):\n' + caseIds.map(function (id, i) {
      return (i + 1) + '. ' + (cases[id] && cases[id].title ? cases[id].title : id);
    }).join('\n'));
    var selectedIndex = parseInt(selected, 10) - 1;
    if (selectedIndex >= 0 && selectedIndex < caseIds.length) return caseIds[selectedIndex];
    return null;
  }

  function queueAutoFlag(items) {
    if (!window.apiRequest) return;
    items = items || [];
    var done = loadAutoFlagDone();
    var pending = items.filter(function (h) {
      return h && h.id && !done[h.id] && h.document_id;
    }).slice(0, 25);
    if (!pending.length) return;

    var idx = 0;
    function next() {
      if (idx >= pending.length) return;
      var h = pending[idx++];
      var ev = h.evidence_json || {};
      var matched = (ev.matched_keywords || []);
      var body = buildFlagBody(h.document_id, h.rule_id || '', parseFloat(h.score || 0) || 0, matched, h.id);
      window.apiRequest('/api/flags', { method: 'POST', body: body })
        .then(function () { markAutoFlagDone(h.id); })
        .catch(function () {})
        .finally(function () { setTimeout(next, 150); });
    }
    next();
  }

  function renderHits(items) {
    if (!hitsEl) return;
    items = items || [];
    if (!items.length) {
      hitsEl.innerHTML = '<div class="empty-msg">لا توجد hits.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < items.length; i++) {
      var h = items[i] || {};
      var ev = h.evidence_json || {};
      var matched = (ev.matched_keywords || []);
      var kws = matched.slice(0, 6).join('، ');
      var kwsJson = '';
      try { kwsJson = JSON.stringify(matched); } catch (e) { kwsJson = '[]'; }
      html += '<div class="card" style="padding: 0.75rem;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap;">';
      html += '<div style="flex: 1; min-width: 240px;">';
      html += '<div><strong>Score:</strong> ' + escapeHtml(String(h.score || 0)) + '</div>';
      html += '<div style="color: var(--text-muted); font-size: 0.9rem;">Rule: ' + escapeHtml(h.rule_id || '') + '</div>';
      html += '<div style="margin-top: 0.25rem;"><strong>Document:</strong> ' + escapeHtml(h.document_id || '') + '</div>';
      if (kws) html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.9rem;">Keywords: ' + escapeHtml(kws) + '</div>';
      html += '</div>';
      html += '<div style="display:flex; gap: 0.5rem; align-items:center; flex-wrap: wrap;">';
      html += '<button type="button" class="btn btn-sm" data-open-doc="' + escapeHtml(h.document_id || '') + '">فتح المستند</button>';
      html += '<button type="button" class="btn btn-sm btn-primary" data-create-flag="1" data-hit-id="' + escapeHtml(h.id || '') + '" data-doc-id="' + escapeHtml(h.document_id || '') + '" data-rule-id="' + escapeHtml(h.rule_id || '') + '" data-score="' + escapeHtml(String(h.score || 0)) + '" data-kws=\'' + escapeHtml(kwsJson) + '\'>إنشاء Flag</button>';
      html += '<button type="button" class="btn btn-sm" data-add-case="1" data-hit-id="' + escapeHtml(h.id || '') + '" data-doc-id="' + escapeHtml(h.document_id || '') + '" data-rule-id="' + escapeHtml(h.rule_id || '') + '" data-score="' + escapeHtml(String(h.score || 0)) + '\'>حوّل إلى Case</button>';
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

    var flagBtns = hitsEl.querySelectorAll('button[data-create-flag]');
    for (var k = 0; k < flagBtns.length; k++) {
      flagBtns[k].onclick = function () {
        if (!window.apiRequest) return;
        var hitId = this.getAttribute('data-hit-id') || '';
        var docId2 = this.getAttribute('data-doc-id') || '';
        var ruleId2 = this.getAttribute('data-rule-id') || '';
        var score2 = parseFloat(this.getAttribute('data-score') || '0') || 0;
        var kwsRaw = this.getAttribute('data-kws') || '[]';
        var kws2 = [];
        try { kws2 = JSON.parse(kwsRaw) || []; } catch (e) { kws2 = []; }

        if (!docId2) {
          if (window.showToast) window.showToast('document_id غير متاح', 'warning');
          return;
        }

        var body = buildFlagBody(docId2, ruleId2, score2, kws2, hitId);

        var btn = this;
        btn.disabled = true;
        var oldText = btn.textContent;
        btn.textContent = '⏳...';
        window.apiRequest('/api/flags', { method: 'POST', body: body })
          .then(function () {
            markAutoFlagDone(hitId);
            if (window.showToast) window.showToast('تم إنشاء Flag', 'success');
            if (window.showTab) window.showTab('flags');
            if (window.clearTabCache) window.clearTabCache('flags');
            setTimeout(function () {
              if (window.loadFlags) window.loadFlags({ forceRefresh: true });
              if (window.prefillFlagFormFromObject) {
                window.prefillFlagFormFromObject('document', docId2, 'narrative', body);
              }
            }, 250);
          })
          .catch(function (err) {
            if (window.showToast) window.showToast('فشل إنشاء Flag: ' + (err.message || ''), 'error');
          })
          .finally(function () {
            btn.disabled = false;
            btn.textContent = oldText;
          });
      };
    }

    var caseBtns = hitsEl.querySelectorAll('button[data-add-case]');
    for (var m = 0; m < caseBtns.length; m++) {
      caseBtns[m].onclick = function () {
        var docId3 = this.getAttribute('data-doc-id') || '';
        var hitId3 = this.getAttribute('data-hit-id') || '';
        var ruleId3 = this.getAttribute('data-rule-id') || '';
        var score3 = parseFloat(this.getAttribute('data-score') || '0') || 0;
        if (!docId3) {
          if (window.showToast) window.showToast('document_id غير متاح', 'warning');
          return;
        }
        var caseId = pickOrCreateCaseId();
        if (!caseId) return;
        if (window.addToCase) {
          window.addToCase(caseId, 'note', null, {
            text: 'Narrative hit → document=' + docId3 + ' rule=' + ruleId3 + ' score=' + score3 + ' hit=' + hitId3,
            object_type: 'document',
            object_id: docId3,
            meta: { rule_id: ruleId3, score: score3, hit_id: hitId3 }
          });
        }
      };
    }

    if (getAutoFlagEnabled()) {
      queueAutoFlag(items);
    }
  }

  function loadHits() {
    if (!window.apiRequest || !hitsEl) return;
    hitsEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    window.apiRequest('/api/narratives/hits?limit=200')
      .then(function (items) { renderHits(items || []); })
      .catch(function (err) {
        hitsEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
      });
  }

  function runScan() {
    if (!window.apiRequest) return;
    if (runBtn) {
      runBtn.disabled = true;
      runBtn.textContent = '⏳ جاري التشغيل...';
    }

    function resetRunButton() {
      if (runBtn) {
        runBtn.disabled = false;
        runBtn.textContent = 'تشغيل المسح (آخر 24 ساعة)';
      }
    }

    function pollRunStatus(jobId, attempt) {
      var maxAttempts = 120; // ~6 minutes at 3s interval
      if (attempt > maxAttempts) {
        resetRunButton();
        if (window.showToast) window.showToast('انتهت مهلة المتابعة. افحص النتائج يدويًا.', 'warning');
        return;
      }

      if (runBtn) runBtn.textContent = '⏳ جاري المسح... (' + attempt + ')';

      window.apiRequest('/api/narratives/run/status?job_id=' + encodeURIComponent(jobId))
        .then(function (st) {
          if (!st || st.status === 'running' || st.status === 'started') {
            return setTimeout(function () { pollRunStatus(jobId, attempt + 1); }, 3000);
          }

          if (st.status === 'completed') {
            var hits = ((st.result || {}).hits_created) || 0;
            if (window.showToast) window.showToast('اكتمل المسح: ' + hits + ' hits', 'success');
            loadHits();
            resetRunButton();
            return;
          }

          if (st.status === 'failed') {
            if (window.showToast) window.showToast('فشل التشغيل: ' + (st.error || 'unknown error'), 'error');
            resetRunButton();
            return;
          }

          if (st.status === 'idle' || st.status === 'unknown') {
            if (window.showToast) window.showToast('لا توجد مهمة نشطة حالياً.', 'info');
            resetRunButton();
            return;
          }

          return setTimeout(function () { pollRunStatus(jobId, attempt + 1); }, 3000);
        })
        .catch(function (err) {
          if (attempt >= maxAttempts) {
            if (window.showToast) window.showToast('تعذر متابعة حالة المسح: ' + (err.message || ''), 'error');
            resetRunButton();
            return;
          }
          setTimeout(function () { pollRunStatus(jobId, attempt + 1); }, 3000);
        });
    }

    window.apiRequest('/api/narratives/run?hours=24&wait=0', { method: 'POST', timeout: 20000 })
      .then(function (res) {
        if (res && (res.status === 'started' || res.status === 'running') && res.job_id) {
          if (window.showToast) window.showToast('تم بدء المسح في الخلفية.', 'info');
          pollRunStatus(res.job_id, 1);
          return;
        }

        if (window.showToast) window.showToast('اكتمل المسح: ' + ((res && res.hits_created) || 0) + ' hits', 'success');
        loadHits();
        resetRunButton();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل التشغيل: ' + (err.message || ''), 'error');
        resetRunButton();
      });
  }

  window.loadNarratives = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    setFormEnabled(false);
    loadRules();
    loadHits();
  };

  window.initNarrativesTab = function () {
    if (inited) return;
    inited = true;
    if (rulesRefreshBtn) rulesRefreshBtn.onclick = loadRules;
    if (hitsRefreshBtn) hitsRefreshBtn.onclick = loadHits;
    if (newBtn) newBtn.onclick = createNew;
    if (saveBtn) saveBtn.onclick = saveRule;
    if (deleteBtn) deleteBtn.onclick = deleteRule;
    if (runBtn) runBtn.onclick = runScan;
    if (autoFlagEl) {
      autoFlagEl.checked = getAutoFlagEnabled();
      autoFlagEl.onchange = function () {
        setAutoFlagEnabled(!!autoFlagEl.checked);
        if (window.showToast) window.showToast('Auto-flag: ' + (autoFlagEl.checked ? 'ON' : 'OFF'), 'info');
      };
    }
  };
})();

