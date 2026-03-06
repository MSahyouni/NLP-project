/**
 * AI Briefing Tab - Q&A over stored documents/news (retrieval + summarize)
 */
(function () {
  'use strict';

  var btnSubmit = null;
  var inputQuery = null;
  var selRange = null;
  var selDetail = null;
  var statusEl = null;
  var answerEl = null;
  var evidenceEl = null;

  var lastResponse = null;

  function setLoading(isLoading) {
    if (btnSubmit) btnSubmit.disabled = !!isLoading;
    if (btnSubmit) btnSubmit.textContent = isLoading ? 'جاري التحليل…' : 'تحليل';
  }

  function renderMarkdownAsSafeHtml(md) {
    // Lightweight markdown-like rendering (no external deps), with sanitization:
    // - headings: ## / ###
    // - unordered lists: "- "
    // - paragraphs
    var lines = String(md || '').split(/\r?\n/);
    var out = [];
    var inList = false;

    function closeList() {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
    }

    for (var i = 0; i < lines.length; i++) {
      var raw = lines[i] || '';
      var line = raw.trimRight();
      var t = line.trim();

      if (!t) {
        closeList();
        continue;
      }

      if (t.indexOf('### ') === 0) {
        closeList();
        out.push('<h3>' + window.escapeHtml(t.substring(4)) + '</h3>');
        continue;
      }
      if (t.indexOf('## ') === 0) {
        closeList();
        out.push('<h2>' + window.escapeHtml(t.substring(3)) + '</h2>');
        continue;
      }

      if (t.indexOf('- ') === 0 || t.indexOf('* ') === 0) {
        if (!inList) {
          out.push('<ul>');
          inList = true;
        }
        out.push('<li>' + window.escapeHtml(t.substring(2)) + '</li>');
        continue;
      }

      closeList();
      out.push('<p>' + window.escapeHtml(t) + '</p>');
    }

    closeList();
    return '<div class="ai-brief-md">' + out.join('') + '</div>';
  }

  function renderEvidence(items) {
    if (!evidenceEl) return;
    evidenceEl.innerHTML = '';
    if (!items || !items.length) {
      var empty = document.createElement('div');
      empty.className = 'empty-state';
      empty.textContent = 'لا توجد أدلة';
      evidenceEl.appendChild(empty);
      return;
    }

    for (var i = 0; i < items.length; i++) {
      var e = items[i] || {};
      var id = String(e.id || '');
      var title = String(e.title || '—');
      var score = (e.score !== null && e.score !== undefined) ? Number(e.score) : 0;
      var type = String(e.type || 'documents');
      var url = e.url ? String(e.url) : '';
      var published = e.published_at ? window.formatDate(e.published_at) : '—';

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-sm';
      btn.setAttribute('data-action', 'open-evidence');
      btn.style.textAlign = 'right';
      btn.style.padding = '0.75rem';
      btn.style.display = 'flex';
      btn.style.flexDirection = 'column';
      btn.style.gap = '0.35rem';

      // Use dataset to keep UUID intact (no HTML escaping needed)
      btn.dataset.evidenceId = id;
      btn.dataset.evidenceType = type;
      btn.dataset.evidenceUrl = url;

      var top = document.createElement('div');
      top.style.display = 'flex';
      top.style.justifyContent = 'space-between';
      top.style.gap = '0.75rem';
      top.style.alignItems = 'baseline';

      var strong = document.createElement('strong');
      strong.style.flex = '1';
      strong.textContent = title;
      top.appendChild(strong);

      var badge = document.createElement('span');
      badge.className = 'badge badge-ghost';
      badge.style.fontSize = '0.75rem';
      badge.textContent = type;
      top.appendChild(badge);

      var meta = document.createElement('div');
      meta.style.display = 'flex';
      meta.style.justifyContent = 'space-between';
      meta.style.gap = '0.75rem';
      meta.style.color = 'var(--basir-syr-umber)';
      meta.style.fontSize = '0.85rem';

      var dateSpan = document.createElement('span');
      dateSpan.textContent = published;
      meta.appendChild(dateSpan);

      var scoreSpan = document.createElement('span');
      scoreSpan.textContent = 'score: ' + score.toFixed(4);
      meta.appendChild(scoreSpan);

      btn.appendChild(top);
      btn.appendChild(meta);
      evidenceEl.appendChild(btn);
    }
  }

  function renderResponse(data) {
    lastResponse = data || null;
    if (statusEl) {
      var meta = (data && data.meta) ? data.meta : {};
      var used = meta.used || 0;
      var days = meta.time_range_days || '—';
      var model = meta.model || '—';
      var cached = meta.cached ? ' (cached)' : '';
      statusEl.textContent = 'Used: ' + used + ' | Range: ' + days + 'd | Model: ' + model + cached;
      statusEl.style.color = 'var(--basir-syr-umber)';
    }
    if (answerEl) {
      var md = data && data.answer_md ? data.answer_md : '—';
      md = String(md || '')
        .replace(/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/g, '')
        .replace(/\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*[^\s\)\],;]+/gi, '')
        .replace(/\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*/gi, '')
        .replace(/\(\s*\)/g, '')
        .replace(/\n{3,}/g, '\n\n');
      window.setSafeHtml(answerEl, renderMarkdownAsSafeHtml(md));
    }
    renderEvidence(data && data.evidence ? data.evidence : []);
  }

  function submitBrief() {
    if (!window.apiRequest) {
      if (window.showToast) window.showToast('API غير متاح', 'error');
      return;
    }

    var q = inputQuery ? String(inputQuery.value || '').trim() : '';
    if (!q || q.length < 2) {
      if (window.showToast) window.showToast('اكتب سؤالاً قصيراً أولاً', 'warning');
      return;
    }

    var days = selRange ? parseInt(selRange.value || '7', 10) : 7;
    if (!days || isNaN(days)) days = 7;
    var detail = selDetail ? String(selDetail.value || 'short') : 'short';

    setLoading(true);
    if (statusEl) {
      statusEl.textContent = '⏳ جاري التحليل...';
      statusEl.style.color = 'var(--basir-status-loading-fg)';
    }
    if (answerEl) answerEl.innerHTML = '';
    if (evidenceEl) evidenceEl.innerHTML = '';

    return window.apiRequest('/api/v1/ai/brief', {
      method: 'POST',
      body: {
        query: q,
        time_range_days: days,
        types: ['news', 'documents'],
        limit: 80,
        detail_level: detail
      },
      timeout: 600000
    }).then(function (data) {
      renderResponse(data);
      if (window.showToast) window.showToast('تم إنشاء الملخص', 'success');
    }).catch(function (err) {
      var msg = (err && err.message) ? err.message : 'فشل التحليل';
      if (statusEl) {
        statusEl.textContent = 'خطأ: ' + msg;
        statusEl.style.color = 'var(--basir-status-error-fg)';
      }
      if (window.showToast) window.showToast(msg, 'error');
    }).finally(function () {
      setLoading(false);
    });
  }

  function bindEvents() {
    if (btnSubmit && !btnSubmit.__bound) {
      btnSubmit.__bound = true;
      btnSubmit.addEventListener('click', function () { submitBrief(); });
    }

    if (evidenceEl && !evidenceEl.__bound) {
      evidenceEl.__bound = true;
      evidenceEl.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('button[data-action="open-evidence"]') : null;
        if (!btn) return;
        var id = (btn.dataset && btn.dataset.evidenceId) ? btn.dataset.evidenceId : '';
        var url = (btn.dataset && btn.dataset.evidenceUrl) ? btn.dataset.evidenceUrl : '';

        // UUID string is passed as-is
        if (window.openDocumentModal && id) {
          window.openDocumentModal(id);
          return;
        }
        if (url) {
          window.open(url, '_blank', 'noopener,noreferrer');
          return;
        }
        if (window.showToast) window.showToast('لا يمكن فتح الدليل', 'warning');
      });
    }
  }

  window.initAiBriefingTab = function () {
    btnSubmit = document.getElementById('ai-brief-submit');
    inputQuery = document.getElementById('ai-brief-query');
    selRange = document.getElementById('ai-brief-range');
    selDetail = document.getElementById('ai-brief-detail');
    statusEl = document.getElementById('ai-brief-status');
    answerEl = document.getElementById('ai-brief-answer');
    evidenceEl = document.getElementById('ai-brief-evidence');

    bindEvents();

    if (statusEl) statusEl.textContent = '—';
  };

  window.loadAiBriefing = function () {
    // No auto-fetch; user-driven via submit.
    if (!btnSubmit) window.initAiBriefingTab();
  };
})();

