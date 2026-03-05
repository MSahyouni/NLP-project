/**
 * Basir-OSINT — Flags UI (P2)
 */
(function () {
  'use strict';

  var inited = false;
  var cache = [];
  var selectedId = null;

  var listEl = document.getElementById('flags-list');
  var refreshBtn = document.getElementById('flags-refresh');
  var newBtn = document.getElementById('flags-new');
  var filterTypeEl = document.getElementById('flags-object-type');
  var filterIdEl = document.getElementById('flags-object-id');
  var filterStatusEl = document.getElementById('flags-status');

  var idEl = document.getElementById('flag-id');
  var statusEl = document.getElementById('flag-status');
  var saveBtn = document.getElementById('flag-save');
  var openBtn = document.getElementById('flag-open-target');
  var deleteBtn = document.getElementById('flag-delete');

  var objTypeEl = document.getElementById('flag-object-type');
  var objIdEl = document.getElementById('flag-object-id');
  var typeEl = document.getElementById('flag-type');
  var sevEl = document.getElementById('flag-severity');
  var stateEl = document.getElementById('flag-state');
  var rationaleEl = document.getElementById('flag-rationale');
  var evidenceEl = document.getElementById('flag-evidence');
  var evidencePreviewEl = document.getElementById('flag-evidence-preview');

  var FLAG_TYPE_AR = {
    misinfo: 'تضليل',
    narrative: 'سردية',
    propaganda: 'دعاية',
    deception: 'خداع',
    other: 'أخرى'
  };
  var STATUS_AR = {
    open: 'مفتوح',
    confirmed: 'مؤكد',
    dismissed: 'مستبعد'
  };
  var OBJ_TYPE_AR = {
    document: 'مستند',
    event: 'حدث',
    source: 'مصدر'
  };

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
    var els = [objTypeEl, objIdEl, typeEl, sevEl, stateEl, rationaleEl, evidenceEl, saveBtn, openBtn];
    for (var i = 0; i < els.length; i++) if (els[i]) els[i].disabled = !enabled;
  }

  function formatFlagType(v) {
    var k = (v || '').trim();
    return (FLAG_TYPE_AR[k] ? (FLAG_TYPE_AR[k] + ' · ' + k) : (k || '—'));
  }

  function formatStatus(v) {
    var k = (v || '').trim();
    return (STATUS_AR[k] ? (STATUS_AR[k] + ' · ' + k) : (k || '—'));
  }

  function formatObjectType(v) {
    var k = (v || '').trim();
    return (OBJ_TYPE_AR[k] ? (OBJ_TYPE_AR[k] + ' · ' + k) : (k || '—'));
  }

  function safeJsonParse(raw) {
    raw = (raw || '').trim();
    if (!raw) return {};
    var obj = JSON.parse(raw);
    if (!obj || typeof obj !== 'object') return {};
    return obj;
  }

  function renderEvidencePreviewFromObject(obj) {
    if (!evidencePreviewEl) return;
    obj = obj && typeof obj === 'object' ? obj : {};

    // common fields we expect from autopilot / narratives
    var source = obj.source || obj.source_type || obj.created_by || null;
    var docTitle = obj.document_title || obj.title || null;
    var matched = obj.matched || obj.matched_keywords || obj.keywords || null;

    var html = '';
    html += '<div style="display:flex; gap: 0.75rem; flex-wrap: wrap;">';
    if (source) html += '<div><strong style="color: var(--text);">المصدر:</strong> ' + escapeHtml(String(source)) + '</div>';
    if (docTitle) html += '<div style="flex:1; min-width: 240px;"><strong style="color: var(--text);">عنوان المستند:</strong> ' + escapeHtml(String(docTitle)) + '</div>';
    html += '</div>';

    if (matched && matched.length) {
      html += '<div style="margin-top: 0.5rem;"><strong style="color: var(--text);">المطابقات:</strong></div>';
      html += '<ul style="margin: 0.35rem 0 0; padding: 0 1.25rem;">';
      for (var i = 0; i < Math.min(8, matched.length); i++) {
        html += '<li>' + escapeHtml(String(matched[i])) + '</li>';
      }
      if (matched.length > 8) html += '<li>…</li>';
      html += '</ul>';
    }

    // fallback: show a compact JSON snippet if nothing extracted
    if (!source && !docTitle && !(matched && matched.length)) {
      try {
        html = '<div style="color: var(--text-muted);">لا توجد حقول دليل معروفة. (يتم عرض JSON أدناه.)</div>';
      } catch (e) {}
    }

    evidencePreviewEl.innerHTML = html || '—';
  }

  function renderEvidencePreviewFromTextarea() {
    if (!evidencePreviewEl) return;
    var raw = evidenceEl ? (evidenceEl.value || '') : '';
    if (!raw.trim()) {
      evidencePreviewEl.textContent = '—';
      return;
    }
    try {
      var obj = safeJsonParse(raw);
      renderEvidencePreviewFromObject(obj);
    } catch (e) {
      evidencePreviewEl.innerHTML = '<div style="color: var(--error);"><strong>تنبيه:</strong> evidence_json غير صالح (JSON).</div>';
    }
  }

  function updateDeleteButton() {
    if (!deleteBtn) return;
    deleteBtn.disabled = !selectedId;
  }

  function clearSelection() {
    selectedId = null;
    if (idEl) idEl.textContent = '—';
    if (objTypeEl) objTypeEl.value = 'document';
    if (objIdEl) objIdEl.value = '';
    if (typeEl) typeEl.value = 'other';
    if (sevEl) sevEl.value = '3';
    if (stateEl) stateEl.value = 'open';
    if (rationaleEl) rationaleEl.value = '';
    if (evidenceEl) evidenceEl.value = '';
    setFormEnabled(false);
    updateDeleteButton();
    setStatus('أنشئ flag جديد أو اختر من القائمة.');
    renderList();
  }

  function buildQuery() {
    var q = [];
    var ot = filterTypeEl ? (filterTypeEl.value || '') : '';
    var oid = filterIdEl ? (filterIdEl.value || '').trim() : '';
    var st = filterStatusEl ? (filterStatusEl.value || '') : '';
    if (ot) q.push('object_type=' + encodeURIComponent(ot));
    if (oid) q.push('object_id=' + encodeURIComponent(oid));
    if (st) q.push('status=' + encodeURIComponent(st));
    q.push('limit=200');
    return '?' + q.join('&');
  }

  function renderList() {
    if (!listEl) return;
    if (!cache.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد flags.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < cache.length; i++) {
      var f = cache[i] || {};
      var active = f.id === selectedId;
      html += '<button type="button" class="btn btn-sm ' + (active ? 'btn-primary' : '') + '" data-flag-id="' + escapeHtml(f.id || '') + '" style="text-align:right; width: 100%;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.5rem; align-items: center;">';
      html += '<span style="flex:1; overflow:hidden;">';
      html += '<span style="display:block; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml((FLAG_TYPE_AR[f.flag_type] || f.flag_type || 'flag') + ' · ' + (OBJ_TYPE_AR[f.object_type] || f.object_type || '') ) + '</span>';
      html += '<span style="display:block; color: var(--text-secondary); font-size: 0.78rem; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(String((f.flag_type || '') + ' · ' + (f.object_type || ''))) + '</span>';
      html += '</span>';
      html += '<span style="color: var(--text-secondary); font-size: 0.85rem;">' + escapeHtml(STATUS_AR[f.status] || String(f.status || 'open')) + '</span>';
      html += '</div>';
      html += '</button>';
    }
    listEl.innerHTML = html;
    var btns = listEl.querySelectorAll('button[data-flag-id]');
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        var id = this.getAttribute('data-flag-id') || '';
        selectFlag(id);
      };
    }
  }

  function fillForm(f) {
    selectedId = f && f.id ? f.id : null;
    if (idEl) idEl.textContent = selectedId || '—';
    if (objTypeEl) objTypeEl.value = f.object_type || 'document';
    if (objIdEl) objIdEl.value = f.object_id || '';
    if (typeEl) typeEl.value = f.flag_type || 'other';
    if (sevEl) sevEl.value = String(f.severity != null ? f.severity : 3);
    if (stateEl) stateEl.value = f.status || 'open';
    if (rationaleEl) rationaleEl.value = f.rationale_text || '';
    if (evidenceEl) evidenceEl.value = JSON.stringify(f.evidence_json || {}, null, 2);
    renderEvidencePreviewFromObject(f.evidence_json || {});
    setFormEnabled(true);
    updateDeleteButton();
    setStatus('جاهز للحفظ/التحديث.');
    renderList();
  }

  function createNew() {
    fillForm({
      id: null,
      object_type: 'document',
      object_id: '',
      flag_type: 'deception',
      severity: 3,
      status: 'open',
      rationale_text: '',
      evidence_json: {}
    });
    if (idEl) idEl.textContent = '— (جديد)';
    selectedId = null;
    updateDeleteButton();
  }

  function openTarget() {
    if (!objTypeEl || !objIdEl) return;
    var t = (objTypeEl.value || '').trim();
    var id = (objIdEl.value || '').trim();
    if (!t || !id) {
      if (window.showToast) window.showToast('object_type/object_id غير متاح', 'warning');
      return;
    }
    if (t === 'document') {
      if (window.openDocumentModal) return window.openDocumentModal(id);
      if (window.showToast) window.showToast('فتح المستند غير متاح', 'warning');
      return;
    }
    if (t === 'event') {
      if (window.showEventModal) return window.showEventModal(null, { id: id });
      if (window.showToast) window.showToast('فتح الحدث غير متاح', 'warning');
      return;
    }
    if (t === 'source') {
      if (window.showTab) window.showTab('sources');
      setTimeout(function () {
        if (window.openSourceProfileById) window.openSourceProfileById(id);
        else if (window.showToast) window.showToast('فتح source profile غير متاح', 'warning');
      }, 200);
      return;
    }
    if (window.showToast) window.showToast('object_type غير مدعوم', 'warning');
  }

  // Allow other tabs (e.g., narratives hits) to prefill the form for a new flag.
  window.prefillFlagFormFromObject = function (objectType, objectId, flagType, extra) {
    if (!objectType || !objectId) return;
    if (window.showTab) window.showTab('flags');
    setTimeout(function () {
      var pre = {
        id: null,
        object_type: objectType,
        object_id: objectId,
        flag_type: flagType || 'other',
        severity: 3,
        status: 'open',
        rationale_text: (extra && extra.rationale_text) ? extra.rationale_text : '',
        evidence_json: (extra && extra.evidence_json) ? extra.evidence_json : {}
      };
      fillForm(pre);
      if (idEl) idEl.textContent = '— (جديد)';
      selectedId = null;
      setStatus('تم تجهيز نموذج Flag. اضغط حفظ/تحديث لإنشاء/تعديل.');
    }, 250);
  };

  function selectFlag(id) {
    if (id && selectedId && id === selectedId) {
      clearSelection();
      return;
    }
    for (var i = 0; i < cache.length; i++) if (cache[i].id === id) return fillForm(cache[i]);
  }

  function loadList() {
    if (!window.apiRequest || !listEl) return;
    listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';
    window.apiRequest('/api/flags' + buildQuery())
      .then(function (items) {
        cache = items || [];
        renderList();
        setStatus('اختر flag أو أنشئ واحدًا جديدًا.');
      })
      .catch(function (err) {
        listEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
      });
  }

  function parseEvidence() {
    var raw = evidenceEl ? (evidenceEl.value || '').trim() : '';
    if (!raw) return {};
    try {
      var obj = JSON.parse(raw);
      if (obj && typeof obj === 'object') return obj;
    } catch (e) {}
    throw new Error('evidence_json يجب أن يكون JSON صحيح');
  }

  function save() {
    if (!window.apiRequest) return;
    if (!objIdEl || !objIdEl.value.trim()) {
      if (window.showToast) window.showToast('object_id مطلوب', 'warning');
      return;
    }

    // Create vs update
    var isUpdate = !!selectedId;
    if (!isUpdate) {
      var body = {
        object_type: objTypeEl ? objTypeEl.value : 'document',
        object_id: objIdEl.value.trim(),
        flag_type: typeEl ? typeEl.value : 'other',
        severity: sevEl ? parseInt(sevEl.value || '3', 10) : 3,
        rationale_text: rationaleEl ? rationaleEl.value : '',
        evidence_json: {}
      };
      try { body.evidence_json = parseEvidence(); } catch (e) {
        if (window.showToast) window.showToast(e.message || 'evidence_json غير صالح', 'error');
        return;
      }

      if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = '⏳ جاري الإنشاء...'; }
      setStatus('جاري الإنشاء…');
      window.apiRequest('/api/flags', { method: 'POST', body: body })
        .then(function () {
          if (window.showToast) window.showToast('تم إنشاء flag', 'success');
          loadList();
          setStatus('تم الإنشاء.', 'success');
        })
        .catch(function (err) {
          setStatus('فشل الإنشاء: ' + (err.message || ''), 'error');
          if (window.showToast) window.showToast('فشل إنشاء flag', 'error');
        })
        .finally(function () {
          if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = 'حفظ/تحديث'; }
        });
      return;
    }

    var upd = {
      status: stateEl ? stateEl.value : undefined,
      severity: sevEl ? parseInt(sevEl.value || '3', 10) : undefined,
      rationale_text: rationaleEl ? rationaleEl.value : undefined,
      evidence_json: undefined
    };
    try { upd.evidence_json = parseEvidence(); } catch (e2) {
      if (window.showToast) window.showToast(e2.message || 'evidence_json غير صالح', 'error');
      return;
    }

    if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = '⏳ جاري التحديث...'; }
    setStatus('جاري التحديث…');
    window.apiRequest('/api/flags/' + encodeURIComponent(selectedId), { method: 'PATCH', body: upd })
      .then(function () {
        if (window.showToast) window.showToast('تم تحديث flag', 'success');
        loadList();
        setStatus('تم التحديث.', 'success');
      })
      .catch(function (err3) {
        setStatus('فشل التحديث: ' + (err3.message || ''), 'error');
        if (window.showToast) window.showToast('فشل تحديث flag', 'error');
      })
      .finally(function () {
        if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = 'حفظ/تحديث'; }
      });
  }

  function deleteFlag() {
    if (!window.apiRequest) return;
    if (!selectedId) return;
    if (!confirm('حذف هذا الـ flag؟')) return;
    if (deleteBtn) {
      deleteBtn.disabled = true;
      deleteBtn.textContent = '⏳ حذف...';
    }
    window.apiRequest('/api/flags/' + encodeURIComponent(selectedId), { method: 'DELETE' })
      .then(function () {
        if (window.showToast) window.showToast('تم حذف flag', 'success');
        clearSelection();
        loadList();
      })
      .catch(function (err) {
        if (window.showToast) window.showToast('فشل حذف flag: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (deleteBtn) {
          deleteBtn.textContent = 'حذف';
          updateDeleteButton();
        }
      });
  }

  window.loadFlags = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    setFormEnabled(false);
    loadList();
  };

  window.initFlagsTab = function () {
    if (inited) return;
    inited = true;
    if (refreshBtn) refreshBtn.onclick = loadList;
    if (newBtn) newBtn.onclick = createNew;
    if (saveBtn) saveBtn.onclick = save;
    if (deleteBtn) deleteBtn.onclick = deleteFlag;
    if (openBtn) openBtn.onclick = openTarget;
    if (filterTypeEl) filterTypeEl.onchange = loadList;
    if (filterStatusEl) filterStatusEl.onchange = loadList;
    if (evidenceEl) {
      evidenceEl.addEventListener('input', function () {
        renderEvidencePreviewFromTextarea();
      });
      evidenceEl.addEventListener('change', function () {
        renderEvidencePreviewFromTextarea();
      });
    }
  };
})();

