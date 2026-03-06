/**
 * Basir-OSINT — الأحداث
 * القلب الحقيقي: Summary, Location, Confidence, Evidence count, Status
 */
(function () {
  'use strict';

  var listEl = document.getElementById('events-list');
  var sortSelect = document.getElementById('events-sort');
  var btnEnrichLocations = document.getElementById('events-enrich-locations');
  var paginationInfo = document.getElementById('events-pagination-info');
  var paginationBtns = document.getElementById('events-pagination-btns');
  var inited = false;
  
  // Pagination variables
  var eventsPage = 1;
  var eventsPerPage = 20;
  var eventsTotal = 0;

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }

  // تعريب/تطبيع أسماء مواقع شائعة (Fallback إذا لم يكن لدينا قاموس شامل)
  function toArabicLocationSoft(name) {
    var s = String(name || '').trim();
    if (!s) return '';

    // أولاً: استخدم المعرّف العام إن توفر
    try {
      if (window.toArabicLocationName) {
        var ar = window.toArabicLocationName(s);
        if (ar && String(ar).trim()) return String(ar).trim();
      }
    } catch (e) {}

    // Fallback minimal map (قابل للتوسعة لاحقاً)
    var map = {
      'Texas': 'تكساس',
      'Minnesota': 'مينيسوتا',
      'Minneapolis': 'مينيابوليس',
      'Ecuador': 'الإكوادور'
    };
    if (map[s]) return map[s];

    return s;
  }

  function uniqueLocations(list) {
    var seen = {};
    var out = [];
    for (var i = 0; i < (list || []).length; i++) {
      var v = String(list[i] || '').trim();
      if (!v) continue;
      var key = v.toLowerCase();
      if (seen[key]) continue;
      seen[key] = true;
      out.push(v);
    }
    return out;
  }

  function classifyLocationType(name) {
    var s = String(name || '').trim();
    if (!s) return 'unknown';
    // Minimal heuristics; we only need "good enough" for display
    var usStates = {
      'texas': true, 'minnesota': true, 'california': true, 'new york': true, 'florida': true, 'washington': true,
      'virginia': true, 'arizona': true, 'massachusetts': true, 'illinois': true, 'michigan': true, 'georgia': true
    };
    var countries = {
      'ecuador': true, 'united states': true, 'usa': true, 'iran': true, 'iraq': true, 'syria': true, 'lebanon': true,
      'egypt': true, 'saudi arabia': true, 'turkey': true, 'russia': true, 'ukraine': true, 'china': true
    };
    var k = s.toLowerCase();
    if (usStates[k]) return 'state';
    if (countries[k]) return 'country';
    // If two words and ends with common country suffix? (keep unknown)
    return 'city';
  }

  function formatLocationsExecutive(rawLocs) {
    rawLocs = uniqueLocations(rawLocs || []);
    if (!rawLocs.length) {
      return { primary: 'غير محدد', secondary: [], all: ['غير محدد'] };
    }

    // choose primary: prefer state > city > country (pragmatic for many OSINT items)
    var primary = rawLocs[0];
    var bestRank = -1;
    for (var i = 0; i < rawLocs.length; i++) {
      var t = classifyLocationType(rawLocs[i]);
      var rank = (t === 'state') ? 3 : (t === 'city') ? 2 : (t === 'country') ? 1 : 0;
      if (rank > bestRank) {
        bestRank = rank;
        primary = rawLocs[i];
      }
    }
    var secondary = rawLocs.filter(function (x) { return String(x) !== String(primary); });

    // arabize
    var primaryAr = toArabicLocationSoft(primary);
    var secondaryAr = secondary.map(toArabicLocationSoft);
    var allAr = rawLocs.map(toArabicLocationSoft);

    return { primary: primaryAr || 'غير محدد', secondary: secondaryAr, all: allAr };
  }

  function formatTime(dateStr) {
    if (!dateStr) return '—';
    try {
      var d = new Date(dateStr);
      return d.toLocaleString('ar-SA', { 
        year: 'numeric', 
        month: 'short', 
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch (e) {
      return dateStr;
    }
  }

  function getStatusClass(status) {
    if (!status) return 'emerging';
    var s = String(status).toLowerCase();
    if (s.indexOf('escalating') !== -1) return 'escalating';
    if (s.indexOf('resolved') !== -1) return 'resolved';
    return 'emerging';
  }

  function getStatusText(status) {
    if (!status) return 'ناشئ';
    var s = String(status).toLowerCase();
    if (s.indexOf('escalating') !== -1) return 'يتصاعد';
    if (s.indexOf('resolved') !== -1) return 'تم الحل';
    return 'ناشئ';
  }

  function normalizeLinkType(linkType) {
    var t = String(linkType || '').toLowerCase();
    if (t === 'primary' || t === 'supporting' || t === 'duplicate' || t === 'context') {
      return t;
    }
    return 'supporting';
  }

  function renderEvent(event) {
    var title = event.title || event.summary || '—';
    var locs = event.geographic_locations || [];
    var locationRaw = (locs[0] && (locs[0].name || locs[0].region)) || event.location || event.region || 'غير محدد';
    var location = window.toArabicLocationName ? window.toArabicLocationName(locationRaw) : locationRaw;
    var rawConf = event.confidence_score != null ? event.confidence_score : event.confidence;
    var confidence = rawConf != null ? Math.round((typeof rawConf === 'number' ? rawConf : 0) * 100) : null;
    var confDisplay = confidence != null ? confidence + '%' : '—';
    var evidenceCount = event.source_count != null ? event.source_count : (event.documents && event.documents.length) || event.evidence_count || 0;
    var summary = (event.description || event.summary || '—').slice(0, 200);
    if (summary.length >= 200) summary += '…';
    var status = event.status || 'emerging';
    var statusClass = getStatusClass(status);
    var statusText = getStatusText(status);
    var time = formatTime(event.first_seen || event.last_updated || event.created_at);

    var eventId = event.id || '';
    return '<div class="event-card card clickable" data-id="' + escapeHtml(eventId) + '">' +
      '<div class="event-header">' +
        '<h4 class="event-title">' + escapeHtml(title) + '</h4>' +
        '<span class="event-confidence">' + escapeHtml(confDisplay) + '</span>' +
      '</div>' +
      '<div class="event-location">📍 ' + escapeHtml(String(location)) + '</div>' +
      '<div class="event-summary">' + escapeHtml(summary) + '</div>' +
      '<div class="event-meta">' +
        '<span>أدلة: ' + escapeHtml(String(evidenceCount)) + '</span>' +
        '<span>' + escapeHtml(time) + '</span>' +
        '<span class="event-status ' + statusClass + '">' + escapeHtml(statusText) + '</span>' +
      '</div>' +
    '</div>';
  }

  function sortEvents(events, sortBy) {
    if (!events || events.length === 0) return events;
    var sorted = events.slice();

    if (sortBy === 'severity') {
      // ترتيب حسب الخطورة (مبسط - يمكن تحسينه)
      sorted.sort(function (a, b) {
        var aSev = (a.severity || 'MEDIUM').toUpperCase();
        var bSev = (b.severity || 'MEDIUM').toUpperCase();
        var order = { 'CRITICAL': 4, 'HIGH': 3, 'MEDIUM': 2, 'LOW': 1 };
        return (order[bSev] || 0) - (order[aSev] || 0);
      });
    } else if (sortBy === 'confidence') {
      sorted.sort(function (a, b) {
        var aConf = a.confidence_score != null ? a.confidence_score : (a.confidence || 0);
        var bConf = b.confidence_score != null ? b.confidence_score : (b.confidence || 0);
        return bConf - aConf;
      });
    } else if (sortBy === 'recent') {
      sorted.sort(function (a, b) {
        var aTime = new Date(a.first_seen || a.last_updated || a.created_at || 0).getTime();
        var bTime = new Date(b.first_seen || b.last_updated || b.created_at || 0).getTime();
        return bTime - aTime;
      });
    }

    return sorted;
  }

  function renderEventsPagination() {
    if (!paginationInfo || !paginationBtns) return;
    
    var from = (eventsPage - 1) * eventsPerPage + 1;
    var to = Math.min(eventsPage * eventsPerPage, eventsTotal);
    
    paginationInfo.textContent = eventsTotal === 0
      ? 'لا توجد نتائج'
      : 'عرض ' + from + '–' + to + ' من ' + eventsTotal;

    paginationBtns.innerHTML = '';
    
    var prev = document.createElement('button');
    prev.type = 'button';
    prev.className = 'btn';
    prev.textContent = 'السابق';
    prev.disabled = eventsPage === 1;
    prev.addEventListener('click', function () {
      if (eventsPage > 1) {
        eventsPage--;
        window.loadEvents();
      }
    });
    paginationBtns.appendChild(prev);

    var next = document.createElement('button');
    next.type = 'button';
    next.className = 'btn';
    next.textContent = 'التالي';
    next.disabled = eventsPage * eventsPerPage >= eventsTotal;
    next.addEventListener('click', function () {
      if (eventsPage * eventsPerPage < eventsTotal) {
        eventsPage++;
        window.loadEvents();
      }
    });
    paginationBtns.appendChild(next);
  }

  function ensureEventsClickDelegation() {
    // Safety: sometimes initEventsTab isn't called due to script load order.
    // Bind click delegation here as well so event cards always open a modal.
    if (!listEl || listEl.__delegationBound) return;
    listEl.__delegationBound = true;
    listEl.addEventListener('click', function (e) {
      var card = e.target.closest ? e.target.closest('.event-card') : null;
      if (!card) return;
      var eventId = card.getAttribute('data-id');
      if (eventId && listEl.__eventsData) {
        openEventDocumentsModal(eventId, listEl.__eventsData);
      }
    });
  }

  function getEventsSkeletonHtml() {
    var n = 6;
    var html = '';
    for (var i = 0; i < n; i++) {
      html += '<div class="skeleton-event-card card">';
      html += '<div class="skeleton skeleton-line title"></div>';
      html += '<div class="skeleton skeleton-line" style="width: 50%;"></div>';
      html += '<div class="skeleton skeleton-line summary"></div>';
      html += '<div class="skeleton skeleton-line" style="width: 60%; margin-top: 0.5rem;"></div>';
      html += '</div>';
    }
    return html;
  }

  function getEventsErrorHtml(errMessage) {
    var msg = escapeHtml(errMessage || 'فشل تحميل الأحداث.');
    return '<div class="list-error-box">' +
      '<p class="list-error-msg">' + msg + '</p>' +
      '<button type="button" class="btn btn-retry">إعادة المحاولة</button>' +
      '</div>';
  }

  window.loadEvents = function () {
    if (!listEl || !window.getAuthToken || !window.getAuthToken()) return;
    ensureEventsClickDelegation();
    listEl.innerHTML = getEventsSkeletonHtml();

    var sortBy = sortSelect ? sortSelect.value : 'recent';
    var query = '/events/cluster?page=' + eventsPage + '&per_page=' + eventsPerPage;

    window.apiRequest(query, { method: 'GET' }).then(function (data) {
      var events = (data && data.events) || [];
      eventsTotal = data.total || data.total_count || events.length;
      
      if (events.length === 0) {
        listEl.innerHTML = '<p class="empty-msg">لا توجد أحداث.</p>';
        renderEventsPagination();
        if (window.setLastUpdateTime) window.setLastUpdateTime();
        return;
      }
      
      events = sortEvents(events, sortBy);
      var html = '';
      for (var i = 0; i < events.length; i++) html += renderEvent(events[i]);
      listEl.innerHTML = html;
      
      // حفظ events للوصول إليها في Event Delegation وتصدير CSV
      if (listEl) listEl.__eventsData = events;
      ensureEventsClickDelegation();
      
      renderEventsPagination();
      if (window.setLastUpdateTime) window.setLastUpdateTime();
    }).catch(function (err) {
      var errMsg = (err && err.message) ? err.message : 'فشل التحميل';
      listEl.innerHTML = getEventsErrorHtml(errMsg);
      var btn = listEl.querySelector('.btn-retry');
      if (btn) btn.addEventListener('click', function () { loadEvents(); });
      eventsTotal = 0;
      renderEventsPagination();
    });
  };

  /**
   * فتح modal مع محتوى المستندات المرتبطة بالحدث
   * نفس السلوك في map.js: فتح أول مستند مباشرة
   */
  function openEventDocumentsModal(eventId, eventsList) {
    // البحث عن الحدث
    var event = null;
    if (eventsList) {
      for (var i = 0; i < eventsList.length; i++) {
        if (eventsList[i].id === eventId) {
          event = eventsList[i];
          break;
        }
      }
    }
    
    if (!event) {
      // إذا لم يكن الحدث في القائمة، جلب تفاصيله من API
      if (eventId && window.apiRequest) {
        window.apiRequest('/events/' + eventId).then(function (eventData) {
          handleEventDocuments(eventData);
        }).catch(function (err) {
          if (window.showToast) window.showToast('خطأ: ' + (err.message || 'فشل جلب الحدث'));
        });
        return;
      }
      if (window.showToast) window.showToast('الحدث غير موجود');
      return;
    }

    // معالجة المستندات المرتبطة بالحدث
    handleEventDocuments(event);
  }
  
  /**
   * معالجة المستندات المرتبطة بالحدث - عرض modal مع قائمة الأخبار
   */
  function handleEventDocuments(event) {
    if (!event) return;

    // أحداث /events/cluster لا تملك id في قاعدة البيانات (نولد id مؤقتاً مثل cluster_xxx)
    // لذلك لا نحاول جلب /api/v1/events/{id}/documents (سيفشل 404). نعرض الأدلة مباشرة من event.documents.
    if (event.id && String(event.id).indexOf('cluster_') === 0) {
      showEventNewsModal(event, event.documents || []);
      return;
    }

    if (event.id && window.apiRequest) {
      fetchEventDocuments(event.id).then(function (docs) {
        if (docs.length > 0) {
          showEventNewsModal(event, docs);
          return;
        }
        showEventModal(event, null);
      }).catch(function () {
        showEventModal(event, null);
      });
      return;
    }

    showEventModal(event, null);
  }

  function fetchEventDocuments(eventId) {
    return window.apiRequest('/api/v1/events/' + eventId + '/documents?limit=50').then(function(res) {
      return (res && res.documents) ? res.documents : [];
    });
  }
  
  /**
   * عرض modal مع قائمة الأخبار (المستندات) المرتبطة بالحدث
   */
  function showEventNewsModal(event, documents) {
    if (!event) return;
    documents = documents || event.documents || [];
    if (documents.length === 0) {
      showEventModal(event, null);
      return;
    }
    
    // إنشاء modal للأخبار
    var modal = document.createElement('div');
    modal.className = 'document-modal open';
    modal.id = 'event-news-modal';
    
    var eventTitle = event.title || event.summary || 'حدث';
    // Locations: leadership-friendly (primary + secondary)
    var rawLocs = [];
    if (event.geographic_locations && event.geographic_locations.length > 0) {
      rawLocs = event.geographic_locations
        .map(function (l) { return l && (l.name || l.region) ? (l.name || l.region) : ''; })
        .filter(Boolean);
    }
    if (!rawLocs.length) {
      var fallback = event.location || event.region || 'غير محدد';
      rawLocs = [fallback];
    }
    var locFmt = formatLocationsExecutive(rawLocs);
    var locTitle = locFmt.all.join('، ');
    var secondaryPreview = '';
    if (locFmt.secondary && locFmt.secondary.length) {
      var shown = locFmt.secondary.slice(0, 2);
      var more = locFmt.secondary.length - shown.length;
      secondaryPreview = shown.join('، ') + (more > 0 ? (' (+' + more + ')') : '');
    }
    
    var rawConf = event.confidence_score != null ? event.confidence_score : event.confidence;
    var confidence = rawConf != null ? Math.round((typeof rawConf === 'number' ? rawConf : 0) * 100) : null;
    var statusClass = getStatusClass(event.status || 'emerging');
    var statusText = getStatusText(event.status || 'emerging');
    var timeText = formatTime(event.first_seen || event.last_updated || event.created_at);
    var sourceCount = event.source_count || documents.length;
    
    // بناء قائمة الأخبار
    var newsListHtml = '';
    for (var i = 0; i < documents.length; i++) {
      var doc = documents[i];
      var docId = (typeof doc === 'object' && doc.id) ? doc.id : doc;
      var shortId = String(docId || '').slice(0, 8);
      var docTitle = (typeof doc === 'object' && doc.title) ? doc.title : ('مستند ' + (shortId ? ('(' + shortId + '…)') : (i + 1)));
      var docSource = (typeof doc === 'object' && doc.source) ? doc.source : '—';
      var docSourceUrl = (typeof doc === 'object' && doc.source_url) ? doc.source_url : '';
      var docDate = '';
      if (typeof doc === 'object' && doc.published_at) {
        try {
          var pubDate = new Date(doc.published_at);
          docDate = pubDate.toLocaleDateString('ar-SA', { 
            year: 'numeric', 
            month: 'short', 
            day: 'numeric' 
          });
        } catch (e) {
          docDate = '';
        }
      }
      
      newsListHtml += '<div class="event-news-item card clickable" data-doc-id="' + escapeHtml(String(docId)) + '">';
      newsListHtml += '<h4 class="news-title">' + escapeHtml(docTitle) + '</h4>';
      newsListHtml += '<div class="news-meta">';
      newsListHtml += '<span class="news-source">' + escapeHtml(docSource) + '</span>';
      if (doc.link_type) {
        var linkType = normalizeLinkType(doc.link_type);
        newsListHtml += '<span class="event-link-badge ' + linkType + '" style="margin-right: 0.5rem;">' + escapeHtml(linkType) + '</span>';
      }
      if (docDate) {
        newsListHtml += '<span class="news-date"> · ' + escapeHtml(docDate) + '</span>';
      }
      newsListHtml += '</div>';
      newsListHtml += '<div class="news-actions">';
      newsListHtml += '<button type="button" class="btn btn-sm btn-primary" data-action="open-doc" data-doc-id="' + escapeHtml(String(docId)) + '">فتح المستند</button>';
      if (docSourceUrl) {
        newsListHtml += '<a class="btn btn-sm btn-ghost" href="' + escapeHtml(String(docSourceUrl)) + '" target="_blank" rel="noopener noreferrer">المصدر</a>';
      }
      newsListHtml += '</div>';
      newsListHtml += '</div>';
    }
    
    modal.innerHTML = '<div class="document-modal-content event-modal-content">' +
      '<div class="document-modal-header">' +
      '<div style="flex: 1; min-width: 0;">' +
        '<h3>' + escapeHtml(eventTitle) + '</h3>' +
        '<div class="event-modal-subtitle">' +
          '<span class="event-status ' + statusClass + '">' + escapeHtml(statusText) + '</span>' +
          '<span class="event-kpi" title="' + escapeHtml(locTitle) + '"><strong>📍</strong> الرئيسي: ' + escapeHtml(locFmt.primary) + '</span>' +
          (secondaryPreview ? ('<span class="event-kpi" title="' + escapeHtml(locTitle) + '"><strong>📌</strong> ثانوي: ' + escapeHtml(secondaryPreview) + '</span>') : '') +
          '<span class="event-kpi"><strong>🕒</strong> ' + escapeHtml(timeText) + '</span>' +
        '</div>' +
      '</div>' +
      '<button class="document-modal-close" id="event-news-modal-close">×</button>' +
      '</div>' +
      '<div class="document-modal-body">' +
      '<div class="event-modal-grid">' +
        '<div class="event-panel">' +
          '<div class="event-kpis">' +
            '<span class="event-kpi"><strong>الثقة</strong> ' + (confidence != null ? (confidence + '%') : '—') + '</span>' +
            '<span class="event-kpi"><strong>الأدلة</strong> ' + escapeHtml(String(documents.length)) + '</span>' +
            '<span class="event-kpi"><strong>المصادر</strong> ' + escapeHtml(String(sourceCount)) + '</span>' +
          '</div>' +
          '<h4 class="event-panel-title">ملخص الحدث</h4>' +
          '<div class="event-summary-box">' + escapeHtml(event.description || event.summary || '—') + '</div>' +
        '</div>' +
        '<div class="event-panel">' +
          '<div class="event-evidence-head">' +
            '<h4 class="event-panel-title" style="margin:0;">الأدلة</h4>' +
            '<span class="muted">(' + escapeHtml(String(documents.length)) + ')</span>' +
          '</div>' +
          '<div class="event-evidence-list">' +
            newsListHtml +
          '</div>' +
        '</div>' +
      '</div>' +
      '</div>' +
      '</div>';
    
    document.body.appendChild(modal);
    
    // إغلاق Modal
    var closeBtn = modal.querySelector('#event-news-modal-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', function () {
        closeEventNewsModal(modal);
      });
    }
    
    // إغلاق عند النقر خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeEventNewsModal(modal);
      }
    });
    
    // إغلاق عند الضغط على ESC
    var escHandler = function (e) {
      if (e.key === 'Escape' && modal.classList.contains('open')) {
        closeEventNewsModal(modal);
        document.removeEventListener('keydown', escHandler);
      }
    };
    document.addEventListener('keydown', escHandler);
    
    // Event Delegation: النقر على خبر لفتحه
    modal.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('[data-action="open-doc"]') : null;
      if (btn) {
        e.preventDefault();
        e.stopPropagation();
        var docIdBtn = btn.getAttribute('data-doc-id');
        if (docIdBtn && window.openDocumentModal) {
          closeEventNewsModal(modal);
          setTimeout(function () {
            window.openDocumentModal(docIdBtn);
          }, 250);
        }
        return;
      }
      var newsItem = e.target.closest('.event-news-item');
      if (newsItem) {
        var docId = newsItem.getAttribute('data-doc-id');
        if (docId && window.openDocumentModal) {
          closeEventNewsModal(modal);
          setTimeout(function () {
            window.openDocumentModal(docId);
          }, 300);
        }
      }
    });

    // تحسين تجربة cluster events: تحميل تفاصيل أول عدد محدود من المستندات (اختياري) لعرض العنوان/المصدر
    // (يحافظ على معدل الطلبات لأن /documents/{id} محدود)
    try {
      var rawDocsAreIds = false;
      for (var k = 0; k < documents.length; k++) {
        if (typeof documents[k] !== 'object') { rawDocsAreIds = true; break; }
      }
      if (rawDocsAreIds && window.apiRequest) {
        var ids = documents.slice(0, 6).map(function (d) { return String(d); }).filter(Boolean);
        // علامة حياة للمودال كي لا نحدّث DOM بعد الإغلاق
        modal.__alive = true;
        var oldClose = closeEventNewsModal;
        // ensure __alive false on close via our close function usage
        // (closeEventNewsModal removes node after 300ms)
        var hydrateOne = function (docId) {
          if (!modal.__alive) return Promise.resolve();
          return window.apiRequest('/documents/' + docId, { method: 'GET' }).then(function (doc) {
            if (!modal.__alive) return;
            var item = modal.querySelector('.event-news-item[data-doc-id="' + CSS.escape(docId) + '"]');
            if (!item) return;
            var titleEl = item.querySelector('.news-title');
            var sourceEl = item.querySelector('.news-source');
            var dateEl = item.querySelector('.news-date');
            if (titleEl && doc && doc.title) titleEl.textContent = doc.title;
            if (sourceEl && doc && doc.source) sourceEl.textContent = doc.source;
            if (dateEl && doc && doc.published_at) {
              try {
                var pd = new Date(doc.published_at);
                dateEl.textContent = ' · ' + pd.toLocaleDateString('ar-SA', { year: 'numeric', month: 'short', day: 'numeric' });
              } catch (e) {}
            }
            // إضافة زر المصدر إن توفر
            if (doc && doc.source_url) {
              var actions = item.querySelector('.news-actions');
              if (actions && !actions.querySelector('a[href]')) {
                var a = document.createElement('a');
                a.className = 'btn btn-sm btn-ghost';
                a.href = doc.source_url;
                a.target = '_blank';
                a.rel = 'noopener noreferrer';
                a.textContent = 'المصدر';
                actions.appendChild(a);
              }
            }
          }).catch(function () { /* ignore */ });
        };
        // sequential (gentle) hydration
        var p = Promise.resolve();
        ids.forEach(function (id) {
          p = p.then(function () { return hydrateOne(id); }).then(function () {
            return new Promise(function (r) { setTimeout(r, 120); });
          });
        });
        // mark dead on DOM removal
        modal.addEventListener('transitionend', function () {
          if (!document.body.contains(modal)) modal.__alive = false;
        });
        // also set false on close click path
        var closeBtn2 = modal.querySelector('#event-news-modal-close');
        if (closeBtn2) {
          closeBtn2.addEventListener('click', function () { modal.__alive = false; });
        }
        modal.addEventListener('click', function (e) {
          if (e.target === modal) modal.__alive = false;
        });
      }
    } catch (e) {}
  }
  
  /**
   * إغلاق modal الأخبار
   */
  function closeEventNewsModal(modal) {
    if (!modal) return;
    modal.classList.remove('open');
    setTimeout(function () {
      if (modal.parentNode) {
        modal.parentNode.removeChild(modal);
      }
    }, 300);
  }
  
  function showEventModal(event, eventData) {

    // استخدام eventData إذا كان متاحاً
    var eventToShow = eventData || event;
    var eventId = eventToShow.id || event.id;
    
    // إنشاء modal لعرض محتوى الحدث
    var modal = document.createElement('div');
    modal.className = 'document-modal open';
    
    var description = eventToShow.description || eventToShow.summary || 'لا يوجد محتوى';
    var fullContent = description;
    
    // إضافة معلومات إضافية
    if (eventToShow.geographic_locations && eventToShow.geographic_locations.length > 0) {
      var locs = eventToShow.geographic_locations
        .map(function(l) { return l && (l.name || l.region) ? (l.name || l.region) : ''; })
        .filter(Boolean)
        .map(function (x) { return window.toArabicLocationName ? window.toArabicLocationName(x) : x; });
      if (locs.length > 0) {
        fullContent += '\n\n📍 المواقع: ' + locs.join(', ');
      }
    }
    
    // إضافة قائمة المستندات المرتبطة
    var documentsHtml = '<div style="margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--basir-border);">';
    documentsHtml += '<h4 style="margin-bottom: 0.5rem;">المستندات المرتبطة</h4>';
    documentsHtml += '<div id="event-related-docs-' + escapeHtml(eventId) + '" style="display: flex; flex-direction: column; gap: 0.5rem;">';
    documentsHtml += '<div class="loading">جاري التحميل…</div>';
    documentsHtml += '</div></div>';
    
    // Traceability Button
    var traceabilityBtn = '<div style="margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--basir-border);">' +
      '<button type="button" class="btn btn-sm btn-ghost" onclick="showTraceability(\'event\', \'' + eventId + '\')" style="display: flex; align-items: center; gap: 0.5rem;">' +
        '<span>🔍</span>' +
        '<span>Trace AI Decision</span>' +
      '</button>' +
    '</div>';
    
    // AI Summary Section (قابل للطي)
    var aiSummaryHtml = '<div class="ai-summary-section collapsible" style="margin-top: 1.5rem; padding-top: 1rem; border-top: 2px solid var(--basir-syr-forest);">' +
      '<div class="ai-summary-header collapsible-header" onclick="window.toggleCollapsible && window.toggleCollapsible(this)" style="cursor: pointer; display: flex; justify-content: space-between; align-items: center; padding: 0.5rem 0;">' +
        '<h4 style="margin: 0; color: var(--basir-syr-forest);">🤖 ملخص AI</h4>' +
        '<span class="collapsible-icon">▼</span>' +
      '</div>' +
      '<div class="ai-summary-content collapsible-content" id="ai-summary-' + eventId + '" style="display: none; margin-top: 0.75rem;">' +
        '<div class="loading">جاري التحميل...</div>' +
      '</div>' +
    '</div>';

    // P2: Scenario generation section (deterministic)
    var scenariosHtml = '<div class="scenarios-section collapsible" style="margin-top: 1.5rem; padding-top: 1rem; border-top: 1px solid var(--basir-border);">' +
      '<div class="collapsible-header" onclick="window.toggleCollapsible && window.toggleCollapsible(this)" style="cursor: pointer; display: flex; justify-content: space-between; align-items: center;">' +
        '<strong style="font-size: 0.95rem;">🧠 سيناريوهات</strong>' +
        '<span class="collapsible-icon">▼</span>' +
      '</div>' +
      '<div class="collapsible-content" id="event-scenarios-' + eventId + '" style="display: none; margin-top: 0.75rem;">' +
        '<div style="display:flex; gap:0.5rem; flex-wrap: wrap; align-items:center; margin-bottom: 0.75rem;">' +
          '<button type="button" class="btn btn-sm btn-primary" id="btn-generate-scenarios-' + eventId + '">توليد سيناريوهات</button>' +
          '<span style="color: var(--basir-syr-umber); font-size: 0.85rem;">Deterministic v1</span>' +
        '</div>' +
        '<div id="event-scenarios-body-' + eventId + '"><div class="empty-msg">—</div></div>' +
      '</div>' +
    '</div>';
    
    // تحميل AI Summary بعد إضافة Modal
    setTimeout(function() {
      loadEventAISummary(eventId, 'ai-summary-' + eventId);
      // تحميل Annotations
      if (window.loadAnnotations) {
        var annotationsContainer = document.getElementById('annotations-container-' + eventId);
        if (annotationsContainer) {
          window.loadAnnotations('event', eventId, annotationsContainer);
        }
      }
      loadEventRelatedDocuments(eventId);
    }, 100);

    modal.innerHTML = '<div class="document-modal-content">' +
      '<div class="document-modal-header">' +
      '<h3>' + escapeHtml(eventToShow.title || 'حدث') + '</h3>' +
      '<button class="document-modal-close" onclick="this.closest(\'.document-modal\').classList.remove(\'open\'); setTimeout(function() { this.closest(\'.document-modal\').remove(); }.bind(this), 300);">×</button>' +
      '</div>' +
      '<div class="document-modal-body">' +
      '<div class="document-meta">' +
      '<span>المصدر: ' + (eventToShow.source_count || 0) + ' مصدر</span>' +
      '<span>الثقة: ' + Math.round((eventToShow.confidence_score || 0) * 100) + '%</span>' +
      '<span>الحالة: ' + getStatusText(eventToShow.status) + '</span>' +
      '</div>' +
      '<div class="document-content">' +
      '<p style="white-space: pre-wrap; line-height: 1.6;">' + escapeHtml(fullContent) + '</p>' +
      documentsHtml +
      traceabilityBtn +
      '<div style="margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--basir-border);">' +
        '<button type="button" class="btn btn-sm" onclick="window.addToCase && window.addToCase(null, \'event\', \'' + eventId + '\', {title: \'' + escapeHtml(eventToShow.title || 'Event') + '\'})">+ إضافة إلى Case</button>' +
      '</div>' +
      aiSummaryHtml +
      scenariosHtml +
      '<div class="annotations-section" style="margin-top: 1.5rem; padding-top: 1rem; border-top: 1px solid var(--basir-border);">' +
        '<h4 style="margin: 0 0 0.75rem 0;">📌 ملاحظات المحلل</h4>' +
        '<div id="annotations-container-' + eventId + '"></div>' +
      '</div>' +
      '</div>' +
      '</div>' +
      '</div>';

    document.body.appendChild(modal);

    // Bind scenario generation
    setTimeout(function () {
      var btn = document.getElementById('btn-generate-scenarios-' + eventId);
      var body = document.getElementById('event-scenarios-body-' + eventId);
      if (!btn || !body || !window.apiRequest) return;
      btn.onclick = function () {
        btn.disabled = true;
        btn.textContent = '⏳ جاري التوليد...';
        body.innerHTML = '<div class="loading"><span>جاري توليد السيناريوهات…</span></div>';
        window.apiRequest('/api/v1/events/' + eventId + '/scenarios', { method: 'POST' })
          .then(function (res) {
            var proj = res && res.scenario_projection ? res.scenario_projection : null;
            var scenarios = proj && proj.scenarios ? proj.scenarios : [];
            if (!scenarios.length) {
              body.innerHTML = '<div class="empty-msg">لا توجد سيناريوهات.</div>';
              return;
            }
            var html = '';
            scenarios.forEach(function (s) {
              html += '<div class="card" style="padding: 0.75rem; margin-bottom: 0.5rem;">';
              html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap;">';
              html += '<div><strong>' + escapeHtml(s.name || 'Scenario') + '</strong></div>';
              html += '<div class="badge badge-info">' + escapeHtml(String(s.likelihood || 0)) + '%</div>';
              html += '</div>';
              if (s.where) html += '<div style="margin-top:0.25rem; color: var(--basir-syr-umber);">📍 ' + escapeHtml(s.where) + '</div>';
              if (s.assumptions && s.assumptions.length) {
                html += '<div style="margin-top:0.5rem;"><strong>Assumptions:</strong> ' + escapeHtml(s.assumptions.join('، ')) + '</div>';
              }
              if (s.indicators && s.indicators.length) {
                html += '<div style="margin-top:0.25rem;"><strong>Indicators:</strong> ' + escapeHtml(s.indicators.join('، ')) + '</div>';
              }
              if (s.recommended_actions && s.recommended_actions.length) {
                html += '<div style="margin-top:0.25rem;"><strong>Actions:</strong> ' + escapeHtml(s.recommended_actions.join('، ')) + '</div>';
              }
              html += '</div>';
            });
            body.innerHTML = html;
          })
          .catch(function (err) {
            body.innerHTML = '<div class="empty-msg">خطأ: ' + escapeHtml(err.message || '') + '</div>';
          })
          .finally(function () {
            btn.disabled = false;
            btn.textContent = 'توليد سيناريوهات';
          });
      };
    }, 150);
    
    // تحميل AI Summary (سيتم استدعاؤه من loadEventAISummary)

    // إضافة Event Delegation للمستندات في Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        modal.classList.remove('open');
        setTimeout(function () { modal.remove(); }, 300);
        return;
      }
      var docBtn = e.target.closest('[data-doc-id]');
      if (docBtn && window.openDocumentModal) {
        var docId = docBtn.getAttribute('data-doc-id');
        modal.classList.remove('open');
        setTimeout(function () {
          modal.remove();
          window.openDocumentModal(docId);
        }, 300);
      }
    });
  }

  function loadEventRelatedDocuments(eventId) {
    var container = document.getElementById('event-related-docs-' + eventId);
    if (!container) return;
    fetchEventDocuments(eventId).then(function(docs) {
      if (!docs || docs.length === 0) {
        container.innerHTML = '<div class="empty-msg">لا توجد مستندات مرتبطة.</div>';
        return;
      }
      var html = '';
      for (var i = 0; i < docs.length; i++) {
        var doc = docs[i];
        var label = doc.title || ('مستند ' + (i + 1));
        html += '<div style="display: flex; gap: 0.5rem; align-items: center;">';
        html += '<button type="button" class="btn btn-sm" style="text-align: right;" data-doc-id="' + escapeHtml(String(doc.id)) + '">' + escapeHtml(label) + '</button>';
        if (doc.link_type) {
          var linkType = normalizeLinkType(doc.link_type);
          html += '<span class="event-link-badge ' + linkType + '">' + escapeHtml(linkType) + '</span>';
        }
        if (doc.relevance_score != null) {
          html += '<span style="color: var(--basir-syr-umber); font-size: 0.8rem;">' + Math.round(doc.relevance_score * 100) + '%</span>';
        }
        html += '</div>';
      }
      container.innerHTML = html;
    }).catch(function() {
      container.innerHTML = '<div class="empty-msg">تعذر تحميل المستندات.</div>';
    });
  }

  /**
   * تحميل AI Summary للحدث
   */
  function loadEventAISummary(eventId, containerId) {
    if (!eventId || !window.apiRequest) return;
    
    var container = document.getElementById(containerId);
    if (!container) return;
    
    // محاولة جلب AI Summary من Event مباشرة
    window.apiRequest('/events/' + eventId)
      .then(function (event) {
        if (event.ai_summary) {
          try {
            var summary = typeof event.ai_summary === 'string' ? JSON.parse(event.ai_summary) : event.ai_summary;
            renderAISummary(summary, container, event.ai_analyzed_at);
            return;
          } catch (e) {
            console.warn('Failed to parse AI summary:', e);
          }
        }
        
        // إذا لم يكن موجوداً، جرب API endpoint
        return window.apiRequest('/api/events/' + eventId + '/summary')
          .then(function (summary) {
            renderAISummary(summary, container);
          })
          .catch(function (err) {
            if (err.status === 404) {
              container.innerHTML = '<div class="empty-state" style="padding: 1rem; text-align: center; color: var(--basir-syr-umber);">لا يوجد ملخص AI. <button type="button" class="btn btn-sm" onclick="generateEventSummary(\'' + eventId + '\')">توليد</button></div>';
            } else {
              container.innerHTML = '<div class="error-state" style="padding: 1rem; text-align: center; color: var(--basir-status-error-fg);">خطأ في تحميل الملخص</div>';
            }
          });
      })
      .catch(function (err) {
        container.innerHTML = '<div class="error-state" style="padding: 1rem; text-align: center; color: var(--basir-syr-umber);">غير متوفر</div>';
      });
  }

  /**
   * عرض AI Summary
   */
  function renderAISummary(summary, container, analyzedAt) {
    if (!summary || !container) return;
    
    var statusBadge = '';
    if (summary.caveats && summary.caveats.some(function(c) { return c.indexOf('Fallback') !== -1 || c.indexOf('AI unavailable') !== -1; })) {
      statusBadge = '<span class="badge badge-warning" style="margin-right: 0.5rem;">Fallback</span>';
    }
    
    var html = '';
    
    if (summary.what_happened) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem;"><strong>ماذا حدث:</strong><p style="margin: 0.5rem 0 0 0; line-height: 1.6;">' + escapeHtml(summary.what_happened) + '</p></div>';
    }
    
    if (summary.where) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem;"><strong>📍 المكان:</strong> ' + escapeHtml(summary.where) + '</div>';
    }
    
    if (summary.who && summary.who.length > 0) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem;"><strong>👥 الجهات المعنية:</strong><ul style="margin: 0.5rem 0 0 1.5rem; padding: 0;">';
      summary.who.forEach(function(w) {
        html += '<li>' + escapeHtml(w) + '</li>';
      });
      html += '</ul></div>';
    }
    
    if (summary.why_it_matters) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem;"><strong>⚡ سبب الأهمية:</strong><p style="margin: 0.5rem 0 0 0; line-height: 1.6;">' + escapeHtml(summary.why_it_matters) + '</p></div>';
    }
    
    if (summary.evidence && summary.evidence.length > 0) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem;"><strong>📎 الأدلة (' + summary.evidence.length + '):</strong><ul style="margin: 0.5rem 0 0 1.5rem; padding: 0; font-size: 0.9rem;">';
      summary.evidence.slice(0, 5).forEach(function(e) {
        html += '<li>' + (e.source ? escapeHtml(e.source) : 'Doc: ' + (e.doc_id || '—')) + '</li>';
      });
      if (summary.evidence.length > 5) {
        html += '<li style="color: var(--basir-syr-umber);">... و ' + (summary.evidence.length - 5) + ' أدلة أخرى</li>';
      }
      html += '</ul></div>';
    }
    
    if (summary.caveats && summary.caveats.length > 0) {
      html += '<div class="ai-summary-item" style="margin-bottom: 1rem; padding: 0.75rem; background: var(--basir-status-loading-bg); border: 1px solid var(--basir-status-loading-border); border-radius: 4px;"><strong>⚠️ تحذيرات:</strong><ul style="margin: 0.5rem 0 0 1.5rem; padding: 0;">';
      summary.caveats.forEach(function(c) {
        html += '<li>' + escapeHtml(c) + '</li>';
      });
      html += '</ul></div>';
    }
    
    html += '<div class="ai-summary-meta" style="margin-top: 1rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border); display: flex; justify-content: space-between; align-items: center; font-size: 0.85rem; color: var(--basir-syr-umber);">' +
      statusBadge +
      '<span>مستوى الثقة: <strong>' + (summary.confidence || 0) + '%</strong></span>' +
      (analyzedAt ? '<span>تاريخ التحليل: ' + new Date(analyzedAt).toLocaleString('ar-SA') + '</span>' : '') +
    '</div>';
    
    // Confidence Decomposition (قابل للطي)
    html += '<div class="confidence-decomposition" style="margin-top: 1rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border);">' +
      '<div class="collapsible-header" onclick="window.toggleCollapsible && window.toggleCollapsible(this)" style="cursor: pointer; display: flex; justify-content: space-between; align-items: center;">' +
        '<strong style="font-size: 0.9rem;">تفكيك الثقة</strong>' +
        '<span class="collapsible-icon">▼</span>' +
      '</div>' +
      '<div class="collapsible-content" id="confidence-decomp-' + (summary.event_id || 'unknown') + '" style="display: none; margin-top: 0.5rem;">' +
        '<div class="loading">جاري التحميل...</div>' +
      '</div>' +
    '</div>';
    
    container.innerHTML = html;
    
    // تحميل Confidence Decomposition
    if (summary.event_id || summary.object_id) {
      var objId = summary.event_id || summary.object_id;
      var objType = summary.object_type || 'event';
      setTimeout(function() {
        loadConfidenceDecomposition(objType, objId, 'confidence-decomp-' + (summary.event_id || 'unknown'));
      }, 200);
    }
  }
  
  /**
   * تحميل Confidence Decomposition
   */
  function loadConfidenceDecomposition(objectType, objectId, containerId) {
    if (!objectId || !window.apiRequest) return;
    
    var container = document.getElementById(containerId);
    if (!container) return;
    
    window.apiRequest('/api/confidence/' + objectType + '/' + objectId)
      .then(function (decomp) {
        renderConfidenceDecomposition(decomp, container);
      })
      .catch(function (err) {
        container.innerHTML = '<div class="empty-state" style="padding: 0.5rem; font-size: 0.85rem; color: var(--basir-syr-umber);">غير متوفر</div>';
      });
  }
  
  /**
   * عرض Confidence Decomposition
   */
  function renderConfidenceDecomposition(decomp, container) {
    if (!decomp || !container) return;
    
    var html = '<div class="confidence-components">';
    
    if (decomp.components) {
      for (var key in decomp.components) {
        var comp = decomp.components[key];
        var compName = '';
        if (key === 'source_diversity') compName = 'تنوع المصادر';
        else if (key === 'evidence_count') compName = 'عدد الأدلة';
        else if (key === 'consistency') compName = 'الاتساق';
        else if (key === 'recency') compName = 'الحداثة';
        else compName = key;
        
        var percentage = comp.percentage || 0;
        var barColor = percentage >= 75 ? 'var(--basir-status-ok-fg)' : percentage >= 50 ? 'var(--basir-severity-elevated)' : 'var(--basir-status-error-fg)';
        
        html += '<div class="confidence-component" style="margin-bottom: 0.75rem;">';
        html += '<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.25rem;">';
        html += '<span style="font-size: 0.9rem;"><strong>' + compName + ':</strong></span>';
        html += '<span style="font-size: 0.85rem; color: var(--basir-syr-umber);">' + comp.score + '/' + comp.max + ' (' + percentage + '%)</span>';
        html += '</div>';
        html += '<div style="height: 6px; background: rgba(var(--basir-syr-wheat-rgb), 0.14); border-radius: 3px; overflow: hidden;">';
        html += '<div style="height: 100%; width: ' + percentage + '%; background: ' + barColor + '; transition: width 0.3s;"></div>';
        html += '</div>';
        if (comp.details) {
          html += '<div style="font-size: 0.75rem; color: var(--basir-syr-umber); margin-top: 0.25rem;">';
          for (var detailKey in comp.details) {
            html += '<span>' + detailKey + ': ' + comp.details[detailKey] + '</span> ';
          }
          html += '</div>';
        }
        html += '</div>';
      }
    }
    
    html += '<div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--basir-border); text-align: center;">';
    html += '<strong style="font-size: 1.1rem;">إجمالي الثقة: ' + (decomp.total_confidence || 0) + '%</strong>';
    html += '</div>';
    
    html += '</div>';
    container.innerHTML = html;
  }

  /**
   * Toggle Collapsible
   */
  window.toggleCollapsible = function (header) {
    var content = header.nextElementSibling;
    var icon = header.querySelector('.collapsible-icon');
    if (content) {
      var isOpen = content.style.display !== 'none';
      content.style.display = isOpen ? 'none' : 'block';
      if (icon) icon.textContent = isOpen ? '▼' : '▲';
    }
  };

  // Saved Views (مبسط)
  var EVENTS_SAVED_VIEWS_KEY = 'basir_events_saved_views';
  
  function getEventsSavedViews() {
    try {
      var saved = localStorage.getItem(EVENTS_SAVED_VIEWS_KEY);
      return saved ? JSON.parse(saved) : {};
    } catch (e) {
      return {};
    }
  }
  
  function saveEventsSavedViews(views) {
    try {
      localStorage.setItem(EVENTS_SAVED_VIEWS_KEY, JSON.stringify(views));
    } catch (e) {
      console.error('Failed to save events views:', e);
    }
  }
  
  function saveCurrentEventsView() {
    var name = prompt('اسم الفلاتر المحفوظة:');
    if (!name || !name.trim()) return;
    
    var views = getEventsSavedViews();
    var sortValue = sortSelect ? sortSelect.value : 'severity';
    views[name] = { sort: sortValue };
    saveEventsSavedViews(views);
    updateEventsSavedViewsDropdown();
    if (window.showToast) window.showToast('تم حفظ الفلاتر: ' + name, 'success');
  }
  
  function loadEventsSavedView(name) {
    var views = getEventsSavedViews();
    if (!views[name]) return;
    
    var f = views[name];
    if (f.sort && sortSelect) {
      sortSelect.value = f.sort;
      loadEvents();
    }
  }
  
  function updateEventsSavedViewsDropdown() {
    var dropdown = document.getElementById('events-load-view');
    if (!dropdown) return;
    
    var views = getEventsSavedViews();
    var html = '<option value="">تحميل فلاتر...</option>';
    for (var name in views) {
      html += '<option value="' + escapeHtml(name) + '">' + escapeHtml(name) + '</option>';
    }
    dropdown.innerHTML = html;
  }

  /**
   * عرض Traceability View
   */
  window.showTraceability = function (objectType, objectId) {
    var modal = document.createElement('div');
    modal.className = 'modal';
    modal.id = 'traceability-modal';
    modal.style.display = 'flex';
    modal.innerHTML = `
      <div class="modal-content modal-large">
        <div class="modal-header">
          <h3>🔍 Trace AI Decision</h3>
          <button type="button" class="modal-close" onclick="closeTraceabilityModal()">×</button>
        </div>
        <div class="modal-body" id="traceability-content">
          <div class="loading loading-long">جاري تحميل Trace… قد يستغرق حتى دقيقة للأحداث المجمّعة.</div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    
    // جلب Traceability
    // قد يكون بناء Trace للأحداث المجمعة/الإنذار المبكر أبطأ، لذا نزيد timeout هنا فقط
    window.apiRequest('/api/ai/trace/' + objectType + '/' + objectId, { timeout: 180000 })
      .then(function (trace) {
        renderTraceability(trace, document.getElementById('traceability-content'));
      })
      .catch(function (err) {
        var content = document.getElementById('traceability-content');
        if (content) {
          content.innerHTML = '<div class="error-state">خطأ: ' + escapeHtml(err.message || 'فشل تحميل البيانات') + '</div>';
        }
      });
    
    // إغلاق عند النقر خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeTraceabilityModal();
      }
    });
  };
  
  function closeTraceabilityModal() {
    var modal = document.getElementById('traceability-modal');
    if (modal) {
      modal.style.display = 'none';
      setTimeout(function () {
        if (modal.parentNode) {
          modal.parentNode.removeChild(modal);
        }
      }, 300);
    }
  }
  
  function renderTraceability(trace, container) {
    if (!trace || !container) return;

    if (trace._fallback_message) {
      container.innerHTML = '<div class="traceability-view"><div class="info-state" style="padding: 1rem; color: var(--basir-syr-umber);">' +
        escapeHtml(trace._fallback_message) + '</div></div>';
      return;
    }
    
    var html = '<div class="traceability-view">';
    
    // 1. Documents (Evidence)
    if (trace.documents && trace.documents.length > 0) {
      html += '<div class="trace-section">';
      html += '<h4>📄 المستندات (Evidence) - ' + trace.documents.length + '</h4>';
      html += '<div class="trace-list">';
      trace.documents.forEach(function (doc, i) {
        var primaryBadge = doc.is_primary_evidence ? '<span class="badge badge-info">Primary</span>' : '';
        html += '<div class="trace-item">';
        html += '<div class="trace-item-header">';
        html += '<strong>' + (i + 1) + '. ' + escapeHtml(doc.title || 'مستند') + '</strong>';
        html += primaryBadge;
        html += '</div>';
        html += '<div class="trace-item-meta">';
        html += '<span>Source: ' + escapeHtml(doc.source || '—') + '</span>';
        html += '<span>Relevance: ' + (doc.relevance_score ? (doc.relevance_score * 100).toFixed(1) + '%' : '—') + '</span>';
        if (doc.published_at) {
          html += '<span>Date: ' + new Date(doc.published_at).toLocaleDateString('ar-SA') + '</span>';
        }
        html += '</div>';
        html += '</div>';
      });
      html += '</div></div>';
    }
    
    // 2. Event
    if (trace.event) {
      html += '<div class="trace-section">';
      html += '<h4>📊 الحدث (Event Aggregation)</h4>';
      html += '<div class="trace-item">';
      html += '<div class="trace-item-header">';
      html += '<strong>' + escapeHtml(trace.event.title || 'حدث') + '</strong>';
      html += '<span class="badge badge-success">' + (trace.event.status || 'active') + '</span>';
      html += '</div>';
      html += '<div class="trace-item-meta">';
      html += '<span>Confidence: ' + (trace.event.confidence_score ? (trace.event.confidence_score * 100).toFixed(1) + '%' : '—') + '</span>';
      html += '<span>Sources: ' + (trace.event.source_count || 0) + '</span>';
      if (trace.event.first_seen) {
        html += '<span>First Seen: ' + new Date(trace.event.first_seen).toLocaleString('ar-SA') + '</span>';
      }
      html += '</div>';
      if (trace.event.description) {
        html += '<div class="trace-item-body">' + escapeHtml(trace.event.description.substring(0, 200)) + '...</div>';
      }
      html += '</div></div>';
    }
    
    // 3. Alerts
    if (trace.alerts && trace.alerts.length > 0) {
      html += '<div class="trace-section">';
      html += '<h4>⚠️ التنبيهات (Alert Trigger) - ' + trace.alerts.length + '</h4>';
      html += '<div class="trace-list">';
      trace.alerts.forEach(function (alert) {
        var severityClass = alert.severity === 'CRITICAL' || alert.severity === 'HIGH' ? 'badge-error' : 
                          alert.severity === 'MEDIUM' ? 'badge-warning' : 'badge-info';
        html += '<div class="trace-item">';
        html += '<div class="trace-item-header">';
        html += '<strong>' + escapeHtml(alert.alert_type || 'تنبيه') + '</strong>';
        html += '<span class="badge ' + severityClass + '">' + escapeHtml(alert.severity || 'MEDIUM') + '</span>';
        html += '</div>';
        html += '<div class="trace-item-body">' + escapeHtml(alert.message || '—') + '</div>';
        if (alert.explanation) {
          html += '<div class="trace-item-body" style="margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid var(--basir-border);">';
          html += '<strong>لماذا ظهر هذا التنبيه؟</strong><br>';
          html += '<div style="white-space: pre-wrap;">' + escapeHtml(String(alert.explanation)) + '</div>';
          html += '</div>';
        }
        if (alert.created_at) {
          html += '<div class="trace-item-meta">';
          html += '<span>Created: ' + new Date(alert.created_at).toLocaleString('ar-SA') + '</span>';
          html += '</div>';
        }
        html += '</div>';
      });
      html += '</div></div>';
    }
    
    // 4. AI Outputs
    if (trace.ai_outputs && trace.ai_outputs.length > 0) {
      html += '<div class="trace-section">';
      html += '<h4>🤖 AI Outputs - ' + trace.ai_outputs.length + '</h4>';
      html += '<div class="trace-list">';
      trace.ai_outputs.forEach(function (output) {
        var statusBadge = output.status === 'degraded' ? 'badge-warning' : 
                         output.status === 'failed' ? 'badge-error' : 'badge-success';
        html += '<div class="trace-item">';
        html += '<div class="trace-item-header">';
        html += '<strong>' + escapeHtml(output.task || 'AI Task') + '</strong>';
        html += '<span class="badge ' + statusBadge + '">' + escapeHtml(output.status || 'active') + '</span>';
        html += '</div>';
        html += '<div class="trace-item-meta">';
        html += '<span>Model: ' + escapeHtml(output.model || '—') + ' (' + escapeHtml(output.provider || '—') + ')</span>';
        html += '<span>Confidence: ' + (output.confidence || 0) + '%</span>';
        if (output.prompt_name) {
          html += '<span>Prompt: ' + escapeHtml(output.prompt_name) + ' v' + (output.prompt_version || 'N/A') + '</span>';
        }
        if (output.created_at) {
          html += '<span>Created: ' + new Date(output.created_at).toLocaleString('ar-SA') + '</span>';
        }
        html += '</div>';
        html += '</div>';
      });
      html += '</div></div>';
    }
    
    // 5. Human Reviews
    if (trace.reviews && trace.reviews.length > 0) {
      html += '<div class="trace-section">';
      html += '<h4>👤 Human Reviews - ' + trace.reviews.length + '</h4>';
      html += '<div class="trace-list">';
      trace.reviews.forEach(function (review) {
        var decisionClass = review.decision === 'approve' ? 'badge-success' : 
                           review.decision === 'reject' ? 'badge-error' : 'badge-warning';
        html += '<div class="trace-item">';
        html += '<div class="trace-item-header">';
        html += '<strong>Reviewer: ' + escapeHtml(review.reviewer_id || '—') + '</strong>';
        html += '<span class="badge ' + decisionClass + '">' + escapeHtml(review.decision || '—') + '</span>';
        html += '</div>';
        html += '<div class="trace-item-meta">';
        html += '<span>Quality Score: ' + (review.quality_score || '—') + '/5</span>';
        if (review.created_at) {
          html += '<span>Date: ' + new Date(review.created_at).toLocaleString('ar-SA') + '</span>';
        }
        html += '</div>';
        html += '</div>';
      });
      html += '</div></div>';
    }
    
    html += '</div>';
    container.innerHTML = html;
  }

  window.initEventsTab = function () {
    if (inited) return;
    inited = true;
    
    // Saved Views
    var saveViewBtn = document.getElementById('events-save-view');
    var loadViewSelect = document.getElementById('events-load-view');

    // Improve location accuracy (enrichment)
    if (btnEnrichLocations && !btnEnrichLocations.__bound) {
      btnEnrichLocations.__bound = true;
      btnEnrichLocations.addEventListener('click', function () {
        if (!window.getAuthToken || !window.getAuthToken()) return;
        if (!window.apiRequest) return;
        if (!confirm('تحسين دقة المواقع للأخبار الأخيرة؟ قد يستغرق ذلك دقيقة أو أكثر.')) return;

        btnEnrichLocations.disabled = true;
        var oldText = btnEnrichLocations.textContent;
        btnEnrichLocations.textContent = '⏳ جاري التحسين...';
        if (window.showToast) window.showToast('جاري تحسين المواقع… قد يستغرق حتى 3 دقائق.', 'info');
        if (window.showLoadingOverlay) window.showLoadingOverlay('جاري تحسين المواقع… قد يستغرق حتى 3 دقائق.');

        // قد تستغرق أكثر من 30 ثانية — نزيد timeout لهذا الطلب فقط
        window.apiRequest('/documents/enrich/locations?limit=80', { method: 'POST', timeout: 300000 })
          .then(function (res) {
            if (window.showToast) {
              window.showToast(
                'تم تحسين المواقع: ' + (res.updated || 0) + ' (AI calls: ' + (res.ai_calls || 0) + ')',
                'success'
              );
            }
            if (window.loadEvents) window.loadEvents();
          })
          .catch(function (err) {
            if (window.showToast) window.showToast('فشل تحسين المواقع: ' + (err.message || ''), 'error');
          })
          .finally(function () {
            if (window.hideLoadingOverlay) window.hideLoadingOverlay();
            btnEnrichLocations.disabled = false;
            btnEnrichLocations.textContent = oldText;
          });
      });
    }
    
    if (saveViewBtn) {
      saveViewBtn.addEventListener('click', saveCurrentEventsView);
    }
    
    if (loadViewSelect) {
      loadViewSelect.addEventListener('change', function() {
        var viewName = loadViewSelect.value;
        if (viewName) {
          loadEventsSavedView(viewName);
        }
      });
    }

    var exportCsvBtn = document.getElementById('events-export-csv');
    if (exportCsvBtn) {
      exportCsvBtn.addEventListener('click', function () {
        var events = (listEl && listEl.__eventsData) || [];
        if (events.length === 0) {
          if (window.showToast) window.showToast('لا توجد أحداث للتصدير. حمّل القائمة أولاً.', 'info');
          return;
        }
        var headers = ['id', 'title', 'description', 'status', 'confidence_score', 'first_seen', 'source_count'];
        var row = function (ev) {
          var vals = [
            ev.id || '',
            (ev.title || '').replace(/"/g, '""'),
            (ev.description || '').replace(/"/g, '""'),
            ev.status || '',
            ev.confidence_score != null ? ev.confidence_score : '',
            ev.first_seen || '',
            ev.source_count != null ? ev.source_count : ''
          ];
          return vals.map(function (v) { return '"' + String(v).replace(/"/g, '""') + '"'; }).join(',');
        };
        var csv = '\uFEFF' + headers.join(',') + '\n' + events.map(row).join('\n');
        var blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'events_' + new Date().toISOString().slice(0, 10) + '.csv';
        a.click();
        URL.revokeObjectURL(url);
        if (window.showToast) window.showToast('تم تصدير ' + events.length + ' حدثاً', 'success');
      });
    }
    
    updateEventsSavedViewsDropdown();
    
    // Event Delegation: listener واحد لقائمة الأحداث
    ensureEventsClickDelegation();
    
    // إعادة تعيين pagination عند تغيير التبويب
    eventsPage = 1;
    
    if (sortSelect) {
      sortSelect.addEventListener('change', function () {
        eventsPage = 1; // إعادة تعيين للصفحة الأولى عند تغيير الترتيب
        window.loadEvents();
      });
    }
  };

  // مساعد لاستخدام نفس مودال الأحداث من تبويبات أخرى (مثل Profiles)
  // يقبل event object كما يأتي من /events/cluster أو من قائمة الأحداث.
  window.openEventFromData = function (event) {
    try {
      handleEventDocuments(event);
    } catch (e) {
      try {
        // fallback: فتح مودال بسيط إن فشل
        showEventModal(event, null);
      } catch (_) {}
    }
  };
})();

