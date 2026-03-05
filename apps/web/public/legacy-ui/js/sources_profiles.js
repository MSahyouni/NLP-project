/**
 * Basir-OSINT — Sources Profiles (P0-2)
 * UI for:
 * - list sources
 * - load /sources/{id}/profile
 * - save /sources/{id}/evaluate
 */
(function () {
  'use strict';

  var inited = false;
  var sourcesCache = [];
  var selectedSourceId = null;

  var listEl = document.getElementById('sources-list');
  var filterEl = document.getElementById('sources-filter');
  var refreshBtn = document.getElementById('sources-refresh');

  var profileIdEl = document.getElementById('source-profile-id');
  var profileStatusEl = document.getElementById('source-profile-status');
  var loadBtn = document.getElementById('source-profile-load');
  var saveBtn = document.getElementById('source-profile-save');

  var profileTypeEl = document.getElementById('source-profile-type');
  var gradeEl = document.getElementById('source-reliability-grade');
  var histEl = document.getElementById('source-historical-accuracy');
  var trustEl = document.getElementById('source-trust-score');
  var biasEl = document.getElementById('source-bias-vector');
  var notesEl = document.getElementById('source-notes');
  var effEl = document.getElementById('source-effective-trust');
  var compGradeEl = document.getElementById('source-computed-grade');

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
  }

  function setDisabled(disabled) {
    var els = [profileTypeEl, gradeEl, histEl, trustEl, biasEl, notesEl, loadBtn, saveBtn];
    for (var i = 0; i < els.length; i++) {
      if (els[i]) els[i].disabled = !!disabled;
    }
  }

  function setStatus(text, type) {
    if (!profileStatusEl) return;
    profileStatusEl.textContent = text || '—';
    if (type === 'error') profileStatusEl.style.color = 'var(--error)';
    else if (type === 'success') profileStatusEl.style.color = 'var(--success)';
    else profileStatusEl.style.color = 'var(--text-muted)';
  }

  function renderSourcesList(items) {
    if (!listEl) return;
    items = items || [];
    if (!items.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد مصادر.</div>';
      return;
    }
    var q = (filterEl && filterEl.value) ? filterEl.value.trim().toLowerCase() : '';
    var filtered = items.filter(function (s) {
      if (!q) return true;
      var name = (s.name || '').toLowerCase();
      var url = (s.url || '').toLowerCase();
      return name.indexOf(q) !== -1 || url.indexOf(q) !== -1;
    });

    if (!filtered.length) {
      listEl.innerHTML = '<div class="empty-msg">لا توجد نتائج لهذا البحث.</div>';
      return;
    }

    var html = '';
    for (var i = 0; i < filtered.length; i++) {
      var s2 = filtered[i] || {};
      var id = s2.id || '';
      var active = id === selectedSourceId;
      html += '<button type="button" class="btn btn-sm ' + (active ? 'btn-primary' : '') + '" data-source-id="' + escapeHtml(id) + '" style="text-align: right; width: 100%;">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.5rem; align-items: center;">';
      html += '<span style="flex:1; overflow:hidden; text-overflow: ellipsis; white-space: nowrap;">' + escapeHtml(s2.name || '—') + '</span>';
      html += '<span style="color: rgba(255,255,255,0.85); font-size: 0.85rem;">' + escapeHtml(String(Math.round((s2.trust_score || 0) * 100))) + '%</span>';
      html += '</div>';
      html += '</button>';
    }
    listEl.innerHTML = html;

    var btns = listEl.querySelectorAll('button[data-source-id]');
    for (var j = 0; j < btns.length; j++) {
      btns[j].onclick = function () {
        var id2 = this.getAttribute('data-source-id') || '';
        selectSource(id2);
      };
    }
  }

  function selectSource(sourceId) {
    selectedSourceId = sourceId || null;
    if (profileIdEl) profileIdEl.textContent = selectedSourceId || '—';
    if (!selectedSourceId) {
      setDisabled(true);
      setStatus('اختر مصدرًا من القائمة.');
      return;
    }
    setDisabled(false);
    setStatus('جاهز. اضغط "تحميل" لقراءة Profile.');
    renderSourcesList(sourcesCache);
  }

  // Deep link helper: open a source profile by ID
  window.openSourceProfileById = function (sourceId) {
    if (!sourceId) return;
    if (window.showTab) window.showTab('sources');
    setTimeout(function () {
      selectedSourceId = String(sourceId);
      selectSource(selectedSourceId);
      // auto-load profile for convenience
      loadProfile();
    }, 250);
  };

  function loadSourcesList() {
    if (!window.apiRequest) return;
    if (!listEl) return;
    listEl.innerHTML = '<div class="loading"><span>جاري تحميل المصادر…</span></div>';
    // keep compatibility: existing sources list endpoint
    window.apiRequest('/sources/?enabled_only=true&min_trust_score=0.0')
      .then(function (items) {
        sourcesCache = items || [];
        renderSourcesList(sourcesCache);
      })
      .catch(function (err) {
        listEl.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || 'فشل تحميل المصادر') + '</div>';
      });
  }

  function fillProfileForm(p) {
    if (!p) return;
    if (profileTypeEl) profileTypeEl.value = p.profile_type || '';
    if (gradeEl) gradeEl.value = p.reliability_grade || '';
    if (histEl) histEl.value = (p.historical_accuracy != null) ? String(p.historical_accuracy) : '';
    if (trustEl) trustEl.value = (p.trust_score != null) ? String(p.trust_score) : '';
    if (biasEl) {
      if (p.bias_vector) biasEl.value = JSON.stringify(p.bias_vector, null, 2);
      else biasEl.value = '';
    }
    if (notesEl) notesEl.value = p.notes || '';
    if (effEl) effEl.textContent = (p.effective_trust_score != null) ? String(p.effective_trust_score) : '—';
    if (compGradeEl) compGradeEl.textContent = p.computed_grade || '—';
  }

  function loadProfile() {
    if (!window.apiRequest) return;
    if (!selectedSourceId) {
      if (window.showToast) window.showToast('اختر مصدرًا أولاً', 'warning');
      return;
    }
    setStatus('جاري تحميل Profile…');
    window.apiRequest('/sources/' + encodeURIComponent(selectedSourceId) + '/profile')
      .then(function (p) {
        fillProfileForm(p);
        setStatus('تم التحميل.', 'success');
      })
      .catch(function (err) {
        setStatus('فشل تحميل Profile: ' + (err.message || ''), 'error');
      });
  }

  function parseBiasVector() {
    var raw = biasEl ? (biasEl.value || '').trim() : '';
    if (!raw) return null;
    try {
      var obj = JSON.parse(raw);
      if (obj && typeof obj === 'object') return obj;
    } catch (e) {}
    throw new Error('bias_vector يجب أن يكون JSON صحيح');
  }

  function saveProfile() {
    if (!window.apiRequest) return;
    if (!selectedSourceId) {
      if (window.showToast) window.showToast('اختر مصدرًا أولاً', 'warning');
      return;
    }
    var body = {};
    if (profileTypeEl && profileTypeEl.value) body.profile_type = profileTypeEl.value;
    if (gradeEl && gradeEl.value) body.reliability_grade = gradeEl.value;
    if (histEl && histEl.value !== '') body.historical_accuracy = parseInt(histEl.value, 10);
    if (notesEl && notesEl.value !== '') body.notes = notesEl.value;

    // trust_score optional: allow empty to let backend sync from grade
    if (trustEl && trustEl.value !== '') body.trust_score = parseFloat(trustEl.value);

    try {
      var bias = parseBiasVector();
      if (bias !== null) body.bias_vector = bias;
    } catch (e) {
      if (window.showToast) window.showToast(e.message || 'bias_vector غير صالح', 'error');
      return;
    }

    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = '⏳ جاري الحفظ...';
    }
    setStatus('جاري الحفظ…');
    window.apiRequest('/sources/' + encodeURIComponent(selectedSourceId) + '/evaluate', {
      method: 'POST',
      body: body
    }).then(function (p) {
      fillProfileForm(p);
      setStatus('تم الحفظ.', 'success');
      if (window.showToast) window.showToast('تم حفظ تقييم المصدر', 'success');
      // refresh list (trust_score shown)
      loadSourcesList();
    }).catch(function (err) {
      setStatus('فشل الحفظ: ' + (err.message || ''), 'error');
      if (window.showToast) window.showToast('فشل حفظ التقييم', 'error');
    }).finally(function () {
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.textContent = 'حفظ التقييم';
      }
    });
  }

  window.loadSourcesProfiles = function () {
    if (!window.getAuthToken || !window.getAuthToken()) return;
    setDisabled(true);
    setStatus('جاري تحميل قائمة المصادر…');
    loadSourcesList();
  };

  window.initSourcesTab = function () {
    if (inited) return;
    inited = true;

    if (refreshBtn) refreshBtn.onclick = loadSourcesList;
    if (filterEl) filterEl.addEventListener('input', function () { renderSourcesList(sourcesCache); });
    if (loadBtn) loadBtn.onclick = loadProfile;
    if (saveBtn) saveBtn.onclick = saveProfile;
  };
})();

