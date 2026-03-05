/**
 * Basir-OSINT — Autopilot (Suggest + Approve)
 */
(function () {
  'use strict';

  var btnOpen = document.getElementById('btn-autopilot');
  var modal = document.getElementById('autopilot-modal');
  var closeBtn = document.getElementById('autopilot-close');
  var runBtn = document.getElementById('autopilot-run');
  var applyBtn = document.getElementById('autopilot-apply');
  var statusEl = document.getElementById('autopilot-status');
  var listEl = document.getElementById('autopilot-list');
  var hoursEl = document.getElementById('autopilot-hours');
  var preferAiOnlyEl = document.getElementById('autopilot-prefer-ai-only');

  var lastProposals = []; // flattened list: {kind,title,rationale,confidence,payload}

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
  }

  function setStatus(msg, type) {
    if (!statusEl) return;
    statusEl.textContent = msg || '—';
    if (type === 'error') statusEl.style.color = 'var(--error)';
    else if (type === 'success') statusEl.style.color = 'var(--success)';
    else statusEl.style.color = 'var(--text-muted)';
  }

  function openModal() {
    if (!modal) return;
    modal.classList.add('open');
    setStatus('جاهز. اضغط "توليد اقتراحات".');
  }

  function closeModal() {
    if (!modal) return;
    modal.classList.remove('open');
  }

  function flattenProposals(res) {
    var out = [];
    var p = (res && res.proposals) ? res.proposals : {};
    function addArr(arr) {
      arr = arr || [];
      for (var i = 0; i < arr.length; i++) out.push(arr[i]);
    }
    addArr(p.flags);
    addArr(p.narratives);
    addArr(p.indicators);
    addArr(p.thresholds);
    addArr(p.sources);
    addArr(p.entities);
    addArr(p.summaries);
    addArr(p.event_links);
    addArr(p.briefs);
    addArr(p.source_updates);
    addArr(p.alerts);
    addArr(p.case_actions);
    return out;
  }

  function renderList(items) {
    if (!listEl) return;
    items = items || [];
    if (!items.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد اقتراحات.</div>';
      return;
    }
    var html = '';
    for (var i = 0; i < items.length; i++) {
      var it = items[i] || {};
      var id = 'ap-item-' + i;
      html += '<div class="card" style="padding: 0.75rem; display:flex; gap: 0.75rem; align-items:flex-start;">';
      html += '<input type="checkbox" class="autopilot-check" data-idx="' + i + '" id="' + id + '" checked />';
      html += '<label for="' + id + '" style="flex:1; cursor:pointer;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap;">';
      html += '<strong>' + escapeHtml(it.title || it.kind || 'اقتراح') + '</strong>';
      html += '<span style="color: var(--text-muted); font-size: 0.85rem;">' + escapeHtml(String(Math.round((it.confidence || 0) * 100))) + '%</span>';
      html += '</div>';
      if (it.rationale) {
        html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.9rem;"><span style="font-weight:600;">سبب الاقتراح:</span> ' + escapeHtml(it.rationale) + '</div>';
      }
      html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.85rem;">' + escapeHtml(it.kind || '') + '</div>';
      html += '</label>';
      html += '</div>';
    }
    listEl.innerHTML = html;
  }

  function runPropose() {
    if (!window.apiRequest) return;
    var hours = hoursEl ? parseInt(hoursEl.value || '24', 10) : 24;
    if (runBtn) {
      runBtn.disabled = true;
      runBtn.textContent = '⏳ توليد...';
    }
    setStatus('جاري توليد الاقتراحات…');
    if (listEl) listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';

    var preferAiOnly = preferAiOnlyEl ? preferAiOnlyEl.checked : false;
    var url = '/api/autopilot/propose?hours=' + encodeURIComponent(String(hours));
    if (preferAiOnly) url += '&prefer_ai_only=true';
    window.apiRequest(url, { method: 'POST', timeout: 90000 })
      .then(function (res) {
        lastProposals = flattenProposals(res);
        renderList(lastProposals);
        var meta = [];
        if (typeof res.documents_considered === 'number') meta.push('docs=' + res.documents_considered);
        if (res.ai_used === true) meta.push('AI=on');
        if (res.ai_used === false) meta.push('AI=off');
        if (res.strictness) meta.push('mode=' + res.strictness);
        if (res.ai_error) meta.push('fallback');
        if (res.prefer_ai_only === true) meta.push('AI فقط');
        setStatus('تم توليد ' + lastProposals.length + ' اقتراحات. ' + (meta.length ? ('(' + meta.join(', ') + ')') : ''), res.ai_error ? 'error' : 'success');
      })
      .catch(function (err) {
        setStatus('فشل توليد الاقتراحات: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (runBtn) {
          runBtn.disabled = false;
          runBtn.textContent = 'توليد اقتراحات';
        }
      });
  }

  function applySelected() {
    if (!window.apiRequest) return;
    if (!lastProposals.length) return;
    var checks = document.querySelectorAll('.autopilot-check[data-idx]');
    var actions = [];
    for (var i = 0; i < checks.length; i++) {
      var c = checks[i];
      if (!c.checked) continue;
      var idx = parseInt(c.getAttribute('data-idx') || '-1', 10);
      if (idx < 0 || idx >= lastProposals.length) continue;
      var it = lastProposals[idx];
      actions.push({ kind: it.kind, payload: it.payload || {} });
    }
    if (!actions.length) {
      setStatus('لم يتم اختيار أي اقتراح.', 'error');
      return;
    }
    if (!confirm('تطبيق ' + actions.length + ' اقتراحات؟')) return;

    if (applyBtn) {
      applyBtn.disabled = true;
      applyBtn.textContent = '⏳ تطبيق...';
    }
    setStatus('جاري التطبيق…');
    // التطبيق قد يشمل تلخيصات AI وربط مستندات وأحداث — مهلة 3 دقائق
    window.apiRequest('/api/autopilot/apply', { method: 'POST', body: { actions: actions }, timeout: 180000 })
      .then(function (res) {
        var n = res.applied || 0;
        if (res.client_actions && res.client_actions.length) {
          res.client_actions.forEach(function (ca) {
            if (ca.kind === 'case.add_documents' && ca.payload && window.addToCase) {
              var caseId = ca.payload.case_id;
              var docIds = ca.payload.document_ids || [];
              docIds.forEach(function (docId) {
                window.addToCase(caseId, 'document', docId, { id: docId });
              });
            }
          });
        }
        if (window.showToast) window.showToast('تم تطبيق: ' + n, 'success');
        setStatus('تم التطبيق: ' + n, 'success');
      })
      .catch(function (err) {
        setStatus('فشل التطبيق: ' + (err.message || ''), 'error');
      })
      .finally(function () {
        if (applyBtn) {
          applyBtn.disabled = false;
          applyBtn.textContent = 'تطبيق المحدد';
        }
      });
  }

  if (btnOpen) btnOpen.addEventListener('click', openModal);
  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  if (runBtn) runBtn.addEventListener('click', runPropose);
  if (applyBtn) applyBtn.addEventListener('click', applySelected);
})();

