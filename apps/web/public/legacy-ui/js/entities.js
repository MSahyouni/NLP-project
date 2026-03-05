/**
 * Basir-OSINT — Entities (P0-1)
 * UI for:
 * - search canonical entities
 * - suggest duplicates
 * - merge entities
 * - used by document modal via window.entitiesSearchAndRender
 */
(function () {
  'use strict';

  var inited = false;

  var searchInput = document.getElementById('entities-search');
  var searchBtn = document.getElementById('entities-search-btn');
  var dupBtn = document.getElementById('entities-duplicates-btn');
  var minSimSelect = document.getElementById('entities-min-similarity');
  var resultsEl = document.getElementById('entities-results');
  var statsEl = document.getElementById('entities-stats');
  var statsStatusEl = document.getElementById('entities-stats-status');

  var primarySelect = document.getElementById('entities-primary');
  var secondarySelect = document.getElementById('entities-secondary');
  var mergeReason = document.getElementById('entities-merge-reason');
  var mergeBtn = document.getElementById('entities-merge-btn');

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
  }

  function setResultsLoading(text) {
    if (!resultsEl) return;
    resultsEl.innerHTML = '<div class="loading"><span>' + escapeHtml(text || 'جاري التحميل…') + '</span></div>';
  }

  function setResultsEmpty(text) {
    if (!resultsEl) return;
    resultsEl.innerHTML = '<div class="empty-msg">' + escapeHtml(text || 'لا توجد نتائج.') + '</div>';
  }

  function setStatsStatus(text) {
    if (!statsStatusEl) return;
    statsStatusEl.textContent = text || '—';
  }

  function renderStats(stats) {
    if (!statsEl) return;
    stats = stats || {};
    var entitiesN = stats.canonical_entities != null ? stats.canonical_entities : 0;
    var mentionsN = stats.mentions != null ? stats.mentions : 0;
    var lastEnt = stats.last_entity_created_at || null;
    var lastMention = stats.last_mention_created_at || null;

    var html = '';
    html += '<span><strong style="color: var(--text);">عدد الكيانات:</strong> ' + escapeHtml(String(entitiesN)) + '</span>';
    html += '<span><strong style="color: var(--text);">عدد الـ mentions:</strong> ' + escapeHtml(String(mentionsN)) + '</span>';
    html += '<span><strong style="color: var(--text);">آخر كيان:</strong> ' + escapeHtml(lastEnt ? String(lastEnt) : '—') + '</span>';
    html += '<span><strong style="color: var(--text);">آخر mention:</strong> ' + escapeHtml(lastMention ? String(lastMention) : '—') + '</span>';
    statsEl.innerHTML = html;

    // Leadership hint: why no suggestions
    if (entitiesN === 0 || mentionsN === 0) {
      setStatsStatus('لا توجد كيانات/mentions كافية—استخرج كيانات من بعض المستندات أولاً.');
    } else {
      setStatsStatus('جاهز.');
    }
  }

  function refreshStats() {
    if (!window.apiRequest) return;
    if (statsEl) statsEl.innerHTML = '—';
    setStatsStatus('جاري التحديث…');
    window.apiRequest('/api/entities/stats')
      .then(function (stats) {
        renderStats(stats || {});
      })
      .catch(function (err) {
        setStatsStatus('تعذّر جلب الإحصاءات.');
        if (statsEl) statsEl.innerHTML = '<span style="color: var(--text-muted);">—</span>';
      });
  }

  function optionHtml(id, label) {
    return '<option value="' + escapeHtml(String(id)) + '">' + escapeHtml(String(label || id)) + '</option>';
  }

  function fillMergeSelects(entities) {
    if (!primarySelect || !secondarySelect) return;
    entities = entities || [];
    var baseA = '<option value="">الكيان الأساسي (يبقى)</option>';
    var baseB = '<option value="">الكيان الثانوي (يُدمج)</option>';
    var htmlA = baseA;
    var htmlB = baseB;
    for (var i = 0; i < entities.length; i++) {
      var e = entities[i] || {};
      var label = (e.canonical_name || '—') + (e.type ? (' · ' + e.type) : '');
      htmlA += optionHtml(e.id, label);
      htmlB += optionHtml(e.id, label);
    }
    primarySelect.innerHTML = htmlA;
    secondarySelect.innerHTML = htmlB;
  }

  function renderEntitiesList(entities) {
    if (!resultsEl) return;
    entities = entities || [];
    if (!entities.length) {
      setResultsEmpty('لا توجد نتائج.');
      fillMergeSelects([]);
      return;
    }

    fillMergeSelects(entities);

    var html = '';
    for (var i = 0; i < entities.length; i++) {
      var e = entities[i] || {};
      var aliases = e.aliases || [];
      html += '<div class="card" style="padding: 0.75rem;">';
      html += '<div style="display: flex; justify-content: space-between; gap: 0.75rem; align-items: flex-start; flex-wrap: wrap;">';
      html += '<div style="flex: 1; min-width: 220px;">';
      html += '<div><strong>' + escapeHtml(e.canonical_name || '—') + '</strong> <span style="color: var(--text-muted); font-size: 0.85rem;">' + escapeHtml(e.type || '') + '</span></div>';
      if (aliases && aliases.length) {
        html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.85rem;">Aliases: ' + escapeHtml(aliases.slice(0, 6).join('، ')) + (aliases.length > 6 ? '…' : '') + '</div>';
      }
      html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.85rem;">ID: ' + escapeHtml(e.id || '') + '</div>';
      html += '</div>';
      html += '<div style="display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap;">';
      var conf = e.confidence != null ? Math.round((e.confidence || 0) * 100) : null;
      html += '<span class="badge badge-info" style="font-size: 0.8rem;">' + escapeHtml(conf != null ? (conf + '%') : '—') + '</span>';
      html += '<button type="button" class="btn btn-sm" data-pick-primary="' + escapeHtml(e.id || '') + '">اجعله أساسي</button>';
      html += '<button type="button" class="btn btn-sm" data-pick-secondary="' + escapeHtml(e.id || '') + '">اجعله ثانوي</button>';
      html += '</div>';
      html += '</div>';
      html += '</div>';
    }
    resultsEl.innerHTML = html;

    // Bind pick buttons
    var pickA = resultsEl.querySelectorAll('button[data-pick-primary]');
    for (var j = 0; j < pickA.length; j++) {
      pickA[j].onclick = function () {
        var id = this.getAttribute('data-pick-primary');
        if (primarySelect) primarySelect.value = id;
      };
    }
    var pickB = resultsEl.querySelectorAll('button[data-pick-secondary]');
    for (var k = 0; k < pickB.length; k++) {
      pickB[k].onclick = function () {
        var id = this.getAttribute('data-pick-secondary');
        if (secondarySelect) secondarySelect.value = id;
      };
    }
  }

  function renderDuplicateSuggestions(items) {
    if (!resultsEl) return;
    items = items || [];
    if (!items.length) {
      setResultsEmpty('لا توجد اقتراحات دمج حالياً.');
      fillMergeSelects([]);
      return;
    }

    // Build entity list for merge selects from suggestions
    var uniq = {};
    for (var i = 0; i < items.length; i++) {
      var a = items[i].a || {};
      var b = items[i].b || {};
      if (a.id) uniq[a.id] = { id: a.id, canonical_name: a.canonical_name, type: a.type, aliases: a.aliases || [], confidence: a.confidence };
      if (b.id) uniq[b.id] = { id: b.id, canonical_name: b.canonical_name, type: b.type, aliases: b.aliases || [], confidence: b.confidence };
    }
    var entities = Object.keys(uniq).map(function (id) { return uniq[id]; });
    fillMergeSelects(entities);

    var html = '';
    for (var j = 0; j < items.length; j++) {
      var it = items[j] || {};
      var sim = it.similarity != null ? it.similarity : 0;
      var simPct = Math.round(sim * 100);
      var a2 = it.a || {};
      var b2 = it.b || {};
      html += '<div class="card" style="padding: 0.75rem;">';
      html += '<div style="display: flex; justify-content: space-between; gap: 0.75rem; align-items: flex-start; flex-wrap: wrap;">';
      html += '<div style="flex: 1; min-width: 240px;">';
      html += '<div><strong>تشابه:</strong> ' + simPct + '%</div>';
      html += '<div style="margin-top: 0.25rem; color: var(--text-muted); font-size: 0.9rem;">' + escapeHtml(it.entity_type || '') + '</div>';
      html += '<div style="margin-top: 0.5rem;">';
      html += '<div> A: <strong>' + escapeHtml(a2.canonical_name || '—') + '</strong> <span style="color: var(--text-muted); font-size: 0.85rem;">(' + escapeHtml(a2.id || '') + ')</span></div>';
      html += '<div> B: <strong>' + escapeHtml(b2.canonical_name || '—') + '</strong> <span style="color: var(--text-muted); font-size: 0.85rem;">(' + escapeHtml(b2.id || '') + ')</span></div>';
      html += '</div>';
      html += '</div>';
      html += '<div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">';
      html += '<button type="button" class="btn btn-sm" data-merge-primary="' + escapeHtml(a2.id || '') + '" data-merge-secondary="' + escapeHtml(b2.id || '') + '">دمج (A أساسي)</button>';
      html += '<button type="button" class="btn btn-sm" data-merge-primary="' + escapeHtml(b2.id || '') + '" data-merge-secondary="' + escapeHtml(a2.id || '') + '">دمج (B أساسي)</button>';
      html += '</div>';
      html += '</div>';
      html += '</div>';
    }
    resultsEl.innerHTML = html;

    var mergeBtns = resultsEl.querySelectorAll('button[data-merge-primary][data-merge-secondary]');
    for (var x = 0; x < mergeBtns.length; x++) {
      mergeBtns[x].onclick = function () {
        var p = this.getAttribute('data-merge-primary');
        var s = this.getAttribute('data-merge-secondary');
        if (primarySelect) primarySelect.value = p;
        if (secondarySelect) secondarySelect.value = s;
        if (window.showToast) window.showToast('تم ملء حقول الدمج. اضغط "دمج" للتنفيذ.', 'info');
      };
    }
  }

  function doSearch(term) {
    term = (term || '').trim();
    if (!term) {
      setResultsEmpty('اكتب نص بحث.');
      fillMergeSelects([]);
      return;
    }
    if (!window.apiRequest) return;
    setResultsLoading('جاري البحث…');
    window.apiRequest('/api/entities/search?q=' + encodeURIComponent(term) + '&limit=50')
      .then(function (entities) {
        refreshStats();
        renderEntitiesList(entities || []);
      })
      .catch(function (err) {
        setResultsEmpty('خطأ: ' + (err.message || 'فشل البحث'));
      });
  }

  function loadDuplicates() {
    if (!window.apiRequest) return;
    var ms = minSimSelect ? (minSimSelect.value || '0.85') : '0.85';
    setResultsLoading('جاري جلب اقتراحات الدمج…');
    window.apiRequest('/api/entities/suggest-duplicates?limit=50&min_similarity=' + encodeURIComponent(ms))
      .then(function (items) {
        refreshStats();
        renderDuplicateSuggestions(items || []);
      })
      .catch(function (err) {
        setResultsEmpty('خطأ: ' + (err.message || 'فشل جلب الاقتراحات'));
      });
  }

  function doMerge() {
    if (!window.apiRequest) return;
    var p = primarySelect ? (primarySelect.value || '') : '';
    var s = secondarySelect ? (secondarySelect.value || '') : '';
    if (!p || !s) {
      if (window.showToast) window.showToast('اختر الكيان الأساسي والثانوي', 'warning');
      return;
    }
    if (p === s) {
      if (window.showToast) window.showToast('لا يمكن دمج نفس الكيان', 'warning');
      return;
    }
    if (!confirm('هل تريد دمج الكيان الثانوي داخل الأساسي؟')) return;

    if (mergeBtn) {
      mergeBtn.disabled = true;
      mergeBtn.textContent = '⏳ جاري الدمج...';
    }
    var reason = mergeReason ? (mergeReason.value || '').trim() : '';
    window.apiRequest('/api/entities/merge', {
      method: 'POST',
      body: { primary_id: p, secondary_id: s, reason: reason || null }
    }).then(function () {
      if (window.showToast) window.showToast('تم الدمج بنجاح', 'success');
      // reload suggestions or search
      if (searchInput && searchInput.value && searchInput.value.trim()) doSearch(searchInput.value);
      else loadDuplicates();
    }).catch(function (err) {
      if (window.showToast) window.showToast('فشل الدمج: ' + (err.message || ''), 'error');
    }).finally(function () {
      if (mergeBtn) {
        mergeBtn.disabled = false;
        mergeBtn.textContent = 'دمج';
      }
    });
  }

  window.loadEntities = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    // default view: duplicates suggestions
    refreshStats();
    loadDuplicates();
  };

  window.entitiesSearchAndRender = function (term) {
    if (searchInput) searchInput.value = term || '';
    if (window.showTab) window.showTab('entities');
    doSearch(term || '');
  };

  window.initEntitiesTab = function () {
    if (inited) return;
    inited = true;

    if (searchBtn) {
      searchBtn.onclick = function () {
        doSearch(searchInput ? searchInput.value : '');
      };
    }
    if (searchInput) {
      searchInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          doSearch(searchInput.value);
        }
      });
    }
    if (dupBtn) dupBtn.onclick = loadDuplicates;
    if (mergeBtn) mergeBtn.onclick = doMerge;
  };
})();

