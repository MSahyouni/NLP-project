/**
 * Basir-OSINT — الملفات الشخصية (Profiles)
 * صفحة قيادية: بطاقات + KPIs + Timeline قابل للنقر
 * Data source: /events/cluster
 */
(function () {
  'use strict';

  var listEl = document.getElementById('profiles-list');
  var toolbar = document.querySelector('.profiles-toolbar');
  var inited = false;

  // UI controls (قد تكون غير موجودة إذا لم يتم تحديث index.html)
  var searchEl = document.getElementById('profiles-search');
  var sortEl = document.getElementById('profiles-sort');
  var limitEl = document.getElementById('profiles-limit');
  var refreshBtn = document.getElementById('profiles-refresh');
  var metaEl = document.getElementById('profiles-meta');

  // state
  var profileType = 'region'; // region | entity | highrisk
  var eventsIndex = {}; // event_id -> event (for click-to-open)

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }

  function normalize(s) {
    return (String(s || '')).toLowerCase().trim();
  }

  function tsOf(e) {
    var t = e && (e.last_updated || e.first_seen || e.created_at);
    var ms = new Date(t || 0).getTime();
    return isNaN(ms) ? 0 : ms;
  }

  function scoreOf(e) {
    if (!e) return 0;
    var sc = e.event_score != null ? e.event_score : (e.trend_score != null ? e.trend_score : 0);
    return typeof sc === 'number' && !isNaN(sc) ? sc : 0;
  }

  function formatTimeShort(isoOrDate) {
    if (!isoOrDate) return '—';
    try {
      var d = new Date(isoOrDate);
      if (isNaN(d.getTime())) return '—';
      return d.toLocaleString('ar-SA', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch (e) {
      return '—';
    }
  }

  function getRegion(e) {
    var locs = e.geographic_locations || [];
    var raw = (locs[0] && (locs[0].name || locs[0].region)) || e.category || e.location || 'غير محدد';
    return window.toArabicLocationName ? window.toArabicLocationName(raw) : raw;
  }

  function getEntities(e) {
    var ent = e.entities || [];
    if (ent.length) return ent;
    if (e.category) return [e.category];
    return [];
  }

  function riskFromScore(score) {
    if (score == null) return 'low';
    var s = typeof score === 'number' ? score : 0;
    if (s >= 0.7) return 'high';
    if (s >= 0.4) return 'medium';
    return 'low';
  }

  function riskLabel(risk) {
    return risk === 'high' ? 'عالي' : risk === 'medium' ? 'متوسط' : 'منخفض';
  }

  function kpi(label, value) {
    return '<span class="profile-kpi"><strong>' + escapeHtml(label) + '</strong> ' + escapeHtml(String(value)) + '</span>';
  }

  function timelineItemsHtml(evs) {
    var h = '';
    for (var i = 0; i < (evs || []).length; i++) {
      var ev = evs[i] || {};
      var eid = ev.id ? String(ev.id) : '';
      if (eid) eventsIndex[eid] = ev;
      var title = ((ev.title || ev.summary || '—') + '').trim();
      if (title.length > 90) title = title.slice(0, 90) + '…';
      var when = formatTimeShort(ev.last_updated || ev.first_seen || ev.created_at);
      h += '<div class="profile-timeline-item" data-action="open-event" data-event-id="' + escapeHtml(eid) + '">' +
        '<span style="min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">' + escapeHtml(title) + '</span>' +
        '<span class="text-muted" style="flex-shrink:0; font-size:0.85rem;">' + escapeHtml(when) + '</span>' +
      '</div>';
    }
    return h || '<div class="text-muted">—</div>';
  }

  function renderRegionCard(name, events) {
    var count = events.length;
    var maxScore = 0;
    for (var i = 0; i < events.length; i++) {
      var sc = scoreOf(events[i]);
      if (sc > maxScore) maxScore = sc;
    }
    var risk = riskFromScore(maxScore);
    var latest = events[0];
    var lastUpdated = latest ? formatTimeShort(latest.last_updated || latest.first_seen || latest.created_at) : '—';
    var trend = latest && (latest.trend_score != null) ? (latest.trend_score > 0.5 ? 'صاعد' : 'هادئ') : '—';
    return '' +
      '<div class="profile-card card">' +
        '<div class="profile-header">' +
          '<h4 class="profile-name">📍 ' + escapeHtml(name) + '</h4>' +
          '<span class="profile-risk ' + risk + '">' + escapeHtml(riskLabel(risk)) + '</span>' +
        '</div>' +
        '<div class="profile-kpis">' +
          kpi('أحداث', count) +
          kpi('اتجاه', trend) +
          kpi('آخر تحديث', lastUpdated) +
        '</div>' +
        '<div class="profile-section">' +
          '<div class="profile-section-title">أحدث الأحداث</div>' +
          '<div class="profile-timeline">' + timelineItemsHtml(events.slice(0, 4)) + '</div>' +
        '</div>' +
      '</div>';
  }

  function renderEntityCard(name, events) {
    var count = events.length;
    var maxScore = 0;
    for (var i = 0; i < events.length; i++) {
      var sc = scoreOf(events[i]);
      if (sc > maxScore) maxScore = sc;
    }
    var risk = riskFromScore(maxScore);
    var latest = events[0];
    var lastUpdated = latest ? formatTimeShort(latest.last_updated || latest.first_seen || latest.created_at) : '—';
    return '' +
      '<div class="profile-card card">' +
        '<div class="profile-header">' +
          '<h4 class="profile-name">👤 ' + escapeHtml(name) + '</h4>' +
          '<span class="profile-risk ' + risk + '">' + escapeHtml(riskLabel(risk)) + '</span>' +
        '</div>' +
        '<div class="profile-kpis">' +
          kpi('أحداث', count) +
          kpi('آخر تحديث', lastUpdated) +
        '</div>' +
        '<div class="profile-section">' +
          '<div class="profile-section-title">آخر النشاط</div>' +
          '<div class="profile-timeline">' + timelineItemsHtml(events.slice(0, 4)) + '</div>' +
        '</div>' +
      '</div>';
  }

  function updateMeta(shown, total) {
    if (!metaEl) return;
    metaEl.textContent = 'المعروض: ' + (shown || 0) + ' · إجمالي الأحداث: ' + (total || 0);
  }

  function maxScoreForEvents(events) {
    var m = 0;
    for (var i = 0; i < (events || []).length; i++) {
      var sc = scoreOf(events[i]);
      if (sc > m) m = sc;
    }
    return m;
  }

  function trendLabelForEvents(events) {
    var latest = (events && events[0]) ? events[0] : null;
    if (!latest) return '—';
    if (latest.trend_score == null) return '—';
    return latest.trend_score > 0.5 ? 'صاعد' : 'هادئ';
  }

  function renderHighRiskCard(kind, name, events, maxScore) {
    // kind: region | entity
    var risk = riskFromScore(maxScore);
    var count = (events || []).length;
    var latest = events && events[0] ? events[0] : null;
    var lastUpdated = latest ? formatTimeShort(latest.last_updated || latest.first_seen || latest.created_at) : '—';
    var icon = kind === 'region' ? '📍' : '👤';
    var kindLabel = kind === 'region' ? 'منطقة' : 'كيان';
    var trend = kind === 'region' ? trendLabelForEvents(events) : null;

    return '' +
      '<div class="profile-card card">' +
        '<div class="profile-header">' +
          '<h4 class="profile-name">' + icon + ' ' + escapeHtml(name) + '</h4>' +
          '<span class="profile-risk ' + risk + '">' + escapeHtml(riskLabel(risk)) + '</span>' +
        '</div>' +
        '<div class="profile-kpis">' +
          kpi('النوع', kindLabel) +
          kpi('أحداث', count) +
          (kind === 'region' ? kpi('اتجاه', trend) : '') +
          kpi('آخر تحديث', lastUpdated) +
          kpi('Score', maxScore.toFixed ? maxScore.toFixed(2) : String(maxScore)) +
        '</div>' +
        '<div class="profile-section">' +
          '<div class="profile-section-title">أحدث الأحداث</div>' +
          '<div class="profile-timeline">' + timelineItemsHtml(events.slice(0, 4)) + '</div>' +
        '</div>' +
      '</div>';
  }

  window.loadProfiles = function () {
    if (!listEl || !window.getAuthToken || !window.getAuthToken() || !window.apiRequest) return;
    listEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';

    window.apiRequest('/events/cluster?page=1&per_page=100').then(function (data) {
      var events = (data && data.events) || [];
      if (!events.length) {
        listEl.innerHTML = '<p class="empty-msg">لا توجد بيانات للملفات.</p>';
        updateMeta(0, 0);
        if (window.setLastUpdateTime) window.setLastUpdateTime();
        return;
      }

      eventsIndex = {};
      var q = searchEl ? normalize(searchEl.value) : '';
      var sortKey = sortEl ? (sortEl.value || 'count') : 'count';
      var limit = limitEl ? parseInt(limitEl.value || '24', 10) : 24;
      if (!limit || isNaN(limit)) limit = 24;

      var html = '';

      if (profileType === 'highrisk') {
        // Combine: High risk regions + entities, sorted by score desc
        var items = [];

        // regions
        var byRegionHR = {};
        for (var iHR = 0; iHR < events.length; iHR++) {
          var rHR = getRegion(events[iHR]);
          if (!byRegionHR[rHR]) byRegionHR[rHR] = [];
          byRegionHR[rHR].push(events[iHR]);
        }
        var regionsHR = Object.keys(byRegionHR);
        if (q) regionsHR = regionsHR.filter(function (nameR) { return normalize(nameR).indexOf(q) !== -1; });
        for (var rr = 0; rr < regionsHR.length; rr++) {
          var evsR = byRegionHR[regionsHR[rr]] || [];
          evsR.sort(function (aR, bR) { return tsOf(bR) - tsOf(aR); });
          var sR = maxScoreForEvents(evsR);
          if (riskFromScore(sR) === 'high') {
            items.push({ kind: 'region', name: regionsHR[rr], events: evsR, score: sR, recent: tsOf(evsR[0]), count: evsR.length });
          }
        }

        // entities
        var byEntityHR = {};
        for (var kHR = 0; kHR < events.length; kHR++) {
          var entsHR = getEntities(events[kHR]);
          for (var nHR = 0; nHR < entsHR.length; nHR++) {
            var enHR = String(entsHR[nHR] || '').trim();
            if (!enHR) continue;
            if (!byEntityHR[enHR]) byEntityHR[enHR] = [];
            byEntityHR[enHR].push(events[kHR]);
          }
        }
        var entitiesHR = Object.keys(byEntityHR);
        if (q) entitiesHR = entitiesHR.filter(function (nameE) { return normalize(nameE).indexOf(q) !== -1; });
        for (var ee = 0; ee < entitiesHR.length; ee++) {
          var evsE = byEntityHR[entitiesHR[ee]] || [];
          evsE.sort(function (aE, bE) { return tsOf(bE) - tsOf(aE); });
          var sE = maxScoreForEvents(evsE);
          if (riskFromScore(sE) === 'high') {
            items.push({ kind: 'entity', name: entitiesHR[ee], events: evsE, score: sE, recent: tsOf(evsE[0]), count: evsE.length });
          }
        }

        // Force sort by highest risk then activity
        items.sort(function (aI, bI) {
          if (bI.score !== aI.score) return bI.score - aI.score;
          if (bI.count !== aI.count) return bI.count - aI.count;
          return bI.recent - aI.recent;
        });

        for (var x = 0; x < Math.min(items.length, limit); x++) {
          html += renderHighRiskCard(items[x].kind, items[x].name, items[x].events, items[x].score);
        }
      } else if (profileType === 'region') {
        var byRegion = {};
        for (var i = 0; i < events.length; i++) {
          var r = getRegion(events[i]);
          if (!byRegion[r]) byRegion[r] = [];
          byRegion[r].push(events[i]);
        }

        var regions = Object.keys(byRegion);
        if (q) regions = regions.filter(function (name) { return normalize(name).indexOf(q) !== -1; });

        regions.sort(function (a, b) {
          var ea = byRegion[a] || [];
          var eb = byRegion[b] || [];
          ea.sort(function (x, y) { return tsOf(y) - tsOf(x); });
          eb.sort(function (x2, y2) { return tsOf(y2) - tsOf(x2); });

          if (sortKey === 'name') return normalize(a) < normalize(b) ? -1 : 1;
          if (sortKey === 'recent') return tsOf(eb[0]) - tsOf(ea[0]);
          if (sortKey === 'risk') {
            var ra = 0, rb = 0;
            for (var i2 = 0; i2 < ea.length; i2++) if (scoreOf(ea[i2]) > ra) ra = scoreOf(ea[i2]);
            for (var j2 = 0; j2 < eb.length; j2++) if (scoreOf(eb[j2]) > rb) rb = scoreOf(eb[j2]);
            return rb - ra;
          }
          return eb.length - ea.length; // count
        });

        for (var j = 0; j < Math.min(regions.length, limit); j++) {
          var evs = byRegion[regions[j]] || [];
          evs.sort(function (a2, b2) { return tsOf(b2) - tsOf(a2); });
          html += renderRegionCard(regions[j], evs);
        }
      } else {
        var byEntity = {};
        for (var k = 0; k < events.length; k++) {
          var ents = getEntities(events[k]);
          for (var n = 0; n < ents.length; n++) {
            var en = String(ents[n] || '').trim();
            if (!en) continue;
            if (!byEntity[en]) byEntity[en] = [];
            byEntity[en].push(events[k]);
          }
        }

        var entities = Object.keys(byEntity);
        if (q) entities = entities.filter(function (name2) { return normalize(name2).indexOf(q) !== -1; });

        entities.sort(function (a3, b3) {
          var ea2 = byEntity[a3] || [];
          var eb2 = byEntity[b3] || [];
          ea2.sort(function (x3, y3) { return tsOf(y3) - tsOf(x3); });
          eb2.sort(function (x4, y4) { return tsOf(y4) - tsOf(x4); });

          if (sortKey === 'name') return normalize(a3) < normalize(b3) ? -1 : 1;
          if (sortKey === 'recent') return tsOf(eb2[0]) - tsOf(ea2[0]);
          if (sortKey === 'risk') {
            var ra2 = 0, rb2 = 0;
            for (var i3 = 0; i3 < ea2.length; i3++) if (scoreOf(ea2[i3]) > ra2) ra2 = scoreOf(ea2[i3]);
            for (var j3 = 0; j3 < eb2.length; j3++) if (scoreOf(eb2[j3]) > rb2) rb2 = scoreOf(eb2[j3]);
            return rb2 - ra2;
          }
          return eb2.length - ea2.length;
        });

        for (var p = 0; p < Math.min(entities.length, limit); p++) {
          var evs2 = byEntity[entities[p]] || [];
          evs2.sort(function (a4, b4) { return tsOf(b4) - tsOf(a4); });
          html += renderEntityCard(entities[p], evs2);
        }
      }

      listEl.innerHTML = html || '<p class="empty-msg">لا توجد بيانات.</p>';
      updateMeta((listEl.querySelectorAll ? listEl.querySelectorAll('.profile-card').length : 0), events.length);
      if (window.setLastUpdateTime) window.setLastUpdateTime();
    }).catch(function (err) {
      listEl.innerHTML = '<p class="empty-msg">خطأ: ' + escapeHtml(err.message || 'فشل التحميل') + '</p>';
      updateMeta(0, 0);
    });
  };

  window.initProfilesTab = function () {
    if (inited) return;
    inited = true;

    if (toolbar) {
      toolbar.addEventListener('click', function (e) {
        var btn = e.target.closest('[data-profile-type]');
        if (!btn) return;
        var type = btn.getAttribute('data-profile-type');
        if (!type || type === profileType) return;
        profileType = type;
        var all = toolbar.querySelectorAll('[data-profile-type]');
        for (var i = 0; i < all.length; i++) all[i].classList.toggle('active', all[i].getAttribute('data-profile-type') === type);
        window.loadProfiles();
      });
    }

    // search debounce
    if (searchEl) {
      var t;
      searchEl.addEventListener('input', function () {
        clearTimeout(t);
        t = setTimeout(function () { window.loadProfiles(); }, 250);
      });
    }
    if (sortEl) sortEl.addEventListener('change', function () { window.loadProfiles(); });
    if (limitEl) limitEl.addEventListener('change', function () { window.loadProfiles(); });
    if (refreshBtn) refreshBtn.addEventListener('click', function () {
      if (window.clearTabCache) window.clearTabCache('profiles');
      window.loadProfiles();
    });

    // click-to-open event modal
    if (listEl && !listEl.__profilesBound) {
      listEl.__profilesBound = true;
      listEl.addEventListener('click', function (ev) {
        var row = ev.target && ev.target.closest ? ev.target.closest('[data-action="open-event"]') : null;
        if (!row) return;
        var eid = row.getAttribute('data-event-id');
        if (!eid) return;
        var eobj = eventsIndex[eid];
        if (!eobj) return;

        if (window.openEventFromData) {
          window.openEventFromData(eobj);
          return;
        }

        if (window.showToast) window.showToast('فتح الحدث غير متاح حالياً', 'error');
      });
    }
  };
})();
