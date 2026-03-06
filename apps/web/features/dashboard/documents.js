/**
 * Basir-OSINT — المستندات
 * بحث متقدم، فلاتر، جلب أخبار (RSS)، حفظ تفضيلات
 */
(function () {
  'use strict';

  // Default page size for Documents list (مطلوب: 25 عنصر لكل صفحة)
  var limit = 25;
  var offset = 0;
  var totalCount = 0;
  var search = '';
  var source = '';
  var category = '';
  var dateFrom = '';
  var dateTo = '';
  var language = '';
  var loading = false;
  var refreshLoading = false;
  var inited = false;
  var currentSearchTerm = '';  // للـ highlight
  var selectedDocuments = new Set();  // P3.2: Bulk Actions - المستندات المحددة
  
  // P3.6: Power Search UX
  var SEARCH_HISTORY_KEY = 'basir_doc_search_history';
  var MAX_HISTORY = 10;
  var availableSources = [];  // للمصادر المتاحة (Autocomplete)
  
  // Modal state (لتفادي تسريب listeners)
  var modalOpen = false;
  
  function closeDocumentModal() {
    var modal = document.getElementById('document-modal');
    if (!modal) return;
    modal.classList.remove('open');
    modalOpen = false;
    document.removeEventListener('keydown', escModalHandler);
  }
  
  function escModalHandler(e) {
    if (e.key === 'Escape' && modalOpen) {
      closeDocumentModal();
    }
  }

  var listEl = document.getElementById('documents-list');
  var paginationInfo = document.getElementById('pagination-info');
  var paginationBtns = document.getElementById('pagination-btns');
  var docSearch = document.getElementById('doc-search');
  var docSource = document.getElementById('doc-source');
  var docCategory = document.getElementById('doc-category');
  var docDateFrom = document.getElementById('doc-date-from');
  var docDateTo = document.getElementById('doc-date-to');
  var docRefresh = document.getElementById('doc-refresh');
  var docSearchBtn = document.getElementById('doc-search-btn');

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }
  
  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  function formatDateShort(dateStr) {
    if (!dateStr) return '—';
    try {
      var d = new Date(dateStr);
      return d.toLocaleDateString('ar-SA', { year: 'numeric', month: 'short', day: 'numeric' });
    } catch (e) {
      return String(dateStr);
    }
  }

  function formatDateTime(dateStr) {
    if (!dateStr) return '—';
    try {
      var d = new Date(dateStr);
      return d.toLocaleString('ar-SA', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch (e) {
      return String(dateStr);
    }
  }
  
  /**
   * Security: التحقق من أن URL آمن (http/https فقط)
   * P0.1 - Critical Security Fix
   */
  function isSafeUrl(url) {
    if (!url || typeof url !== 'string') return false;
    try {
      var u = new URL(url);
      return u.protocol === 'http:' || u.protocol === 'https:';
    } catch (e) {
      return false;
    }
  }
  
  /**
   * نسخ إلى Clipboard
   */
  window.copyToClipboard = function (text) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        if (window.showToast) window.showToast('تم النسخ إلى الحافظة', 'success');
      }).catch(function (err) {
        console.error('Failed to copy:', err);
        if (window.showToast) window.showToast('فشل النسخ', 'error');
      });
    } else {
      // Fallback للـ browsers القديمة
      var textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.style.position = 'fixed';
      textarea.style.opacity = '0';
      document.body.appendChild(textarea);
      textarea.select();
      try {
        document.execCommand('copy');
        if (window.showToast) window.showToast('تم النسخ إلى الحافظة', 'success');
      } catch (err) {
        if (window.showToast) window.showToast('فشل النسخ', 'error');
      }
      document.body.removeChild(textarea);
    }
  };

  var sort = 'newest';  // افتراضي: الأحدث حسب تاريخ النشر

  function filters() {
    var sortValue = document.getElementById('doc-sort') ? document.getElementById('doc-sort').value : 'newest';
    return { 
      search: search, 
      source: source, 
      category: category, 
      date_from: dateFrom, 
      date_to: dateTo,
      language: language,
      sort: sortValue  // P3.1
    };
  }

  function applyFiltersFromDom() {
    if (docSearch) search = (docSearch.value || '').trim();
    if (docSource) source = (docSource.value || '').trim();
    if (docCategory) category = (docCategory.value || '').trim();
    var docLanguage = document.getElementById('doc-language');
    if (docLanguage) language = (docLanguage.value || '').trim();
    if (docDateFrom) dateFrom = (docDateFrom.value || '').trim();
    if (docDateTo) dateTo = (docDateTo.value || '').trim();
    // P3.1: تطبيق sort من DOM
    var docSort = document.getElementById('doc-sort');
    if (docSort) sort = docSort.value || 'newest';
  }

  // P3.1: Saved Searches + Deep Link
  var SAVED_VIEWS_KEY = 'basir_doc_saved_views';
  
  function getSavedViews() {
    try {
      var saved = localStorage.getItem(SAVED_VIEWS_KEY);
      return saved ? JSON.parse(saved) : {};
    } catch (e) {
      return {};
    }
  }
  
  function saveSavedViews(views) {
    try {
      localStorage.setItem(SAVED_VIEWS_KEY, JSON.stringify(views));
    } catch (e) {
      console.error('Failed to save views:', e);
    }
  }
  
  // P3.1: حفظ البحث مع sort و created_at و last_used
  function saveCurrentView() {
    var name = prompt('اسم البحث المحفوظ:');
    if (!name || !name.trim()) return;
    
    applyFiltersFromDom();
    var views = getSavedViews();
    var now = new Date().toISOString();
    views[name] = {
      ...filters(),
      created_at: now,
      last_used: now
    };
    saveSavedViews(views);
    updateSavedViewsDropdown();
    if (window.showToast) window.showToast('تم حفظ البحث: ' + name, 'success');
  }
  
  // P3.1: تحميل البحث المحفوظ مع sort
  function loadSavedView(name) {
    var views = getSavedViews();
    if (!views[name]) return;
    
    var f = views[name];
    search = f.search || '';
    source = f.source || '';
    category = f.category || '';
    dateFrom = f.date_from || '';
    dateTo = f.date_to || '';
    language = f.language || '';
    sort = f.sort || 'newest';
    
    if (docSearch) docSearch.value = search;
    if (docSource) docSource.value = source;
    if (docCategory) docCategory.value = category;
    var docLanguage = document.getElementById('doc-language');
    if (docLanguage) docLanguage.value = language;
    if (docDateFrom) docDateFrom.value = dateFrom;
    if (docDateTo) docDateTo.value = dateTo;
    var docSort = document.getElementById('doc-sort');
    if (docSort) docSort.value = sort;
    
    // تحديث last_used
    f.last_used = new Date().toISOString();
    views[name] = f;
    saveSavedViews(views);
    updateSavedViewsDropdown();
    
    applyFiltersFromDom();
    offset = 0;
    loadDocuments();
  }
  
  function deleteSavedView(name) {
    if (!confirm('هل تريد حذف البحث المحفوظ "' + name + '"؟')) return;
    
    var views = getSavedViews();
    delete views[name];
    saveSavedViews(views);
    updateSavedViewsDropdown();
    if (window.showToast) window.showToast('تم حذف البحث', 'success');
  }
  
  // P3.1: تحديث القائمة مع تاريخ الإنشاء/الاستخدام
  function updateSavedViewsDropdown() {
    var dropdown = document.getElementById('doc-load-view');
    if (!dropdown) return;
    
    var views = getSavedViews();
    var html = '<option value="">تحميل بحث...</option>';
    var sortedNames = Object.keys(views).sort(function(a, b) {
      var aTime = views[a].last_used || views[a].created_at || '';
      var bTime = views[b].last_used || views[b].created_at || '';
      return bTime.localeCompare(aTime);  // الأحدث أولاً
    });
    
    for (var i = 0; i < sortedNames.length; i++) {
      var name = sortedNames[i];
      var view = views[name];
      var lastUsed = view.last_used ? new Date(view.last_used).toLocaleDateString('ar-EG') : '—';
      html += '<option value="' + escapeHtml(name) + '">' + escapeHtml(name) + ' (' + lastUsed + ')</option>';
    }
    dropdown.innerHTML = html;
  }
  
  // P3.1: نسخ رابط البحث (Deep Link)
  function copySearchLink() {
    applyFiltersFromDom();
    var params = [];
    if (search) params.push('search=' + encodeURIComponent(search));
    if (source) params.push('source=' + encodeURIComponent(source));
    if (category) params.push('category=' + encodeURIComponent(category));
    if (dateFrom) params.push('date_from=' + encodeURIComponent(dateFrom));
    if (dateTo) params.push('date_to=' + encodeURIComponent(dateTo));
    var sortValue = document.getElementById('doc-sort') ? document.getElementById('doc-sort').value : 'newest';
    if (sortValue && sortValue !== 'newest') params.push('sort=' + encodeURIComponent(sortValue));
    
    var hash = '#documents';
    if (params.length > 0) {
      hash += '?' + params.join('&');
    }
    var fullUrl = window.location.origin + window.location.pathname + hash;
    
    if (window.copyToClipboard) {
      window.copyToClipboard(fullUrl);
      if (window.showToast) window.showToast('تم نسخ رابط البحث', 'success');
    }
  }
  
  // P3.1: تحليل hash من URL وتطبيق الفلاتر
  function parseHashParams() {
    var hash = window.location.hash;
    if (!hash || !hash.startsWith('#documents')) return false;
    
    // معالجة #documents?id=... (deep link لمستند)
    if (hash.includes('?id=')) {
      var match = hash.match(/[?&]id=([^&]+)/);
      if (match) {
        var docId = decodeURIComponent(match[1]);
        setTimeout(function() {
          if (window.openDocumentModal) window.openDocumentModal(docId);
        }, 500);
        return true;
      }
    }
    
    // معالجة #documents?search=...&source=... (فلاتر)
    var queryString = hash.split('?')[1];
    if (!queryString) return false;
    
    var params = new URLSearchParams(queryString);
    if (params.has('search')) {
      search = params.get('search') || '';
      if (docSearch) docSearch.value = search;
    }
    if (params.has('source')) {
      source = params.get('source') || '';
      if (docSource) docSource.value = source;
    }
    if (params.has('category')) {
      category = params.get('category') || '';
      if (docCategory) docCategory.value = category;
    }
    if (params.has('date_from')) {
      dateFrom = params.get('date_from') || '';
      if (docDateFrom) docDateFrom.value = dateFrom;
    }
    if (params.has('date_to')) {
      dateTo = params.get('date_to') || '';
      if (docDateTo) docDateTo.value = dateTo;
    }
    if (params.has('sort')) {
      sort = params.get('sort') || 'newest';
      var docSort = document.getElementById('doc-sort');
      if (docSort) docSort.value = sort;
    }
    
    applyFiltersFromDom();
    offset = 0;
    loadDocuments();
    return true;
  }

  function savePrefs() {
    if (window.prefsSaveFilters && window.prefsSaveFilters()) {
      if (window.setDocFilters) window.setDocFilters(filters());
    }
  }

  function loadPrefs() {
    if (!window.getDocFilters) return;
    var f = window.getDocFilters();
    search = f.search || '';
    source = f.source || '';
    category = f.category || '';
    dateFrom = f.date_from || '';
    dateTo = f.date_to || '';
    language = f.language || '';
    if (docSearch) docSearch.value = search;
    if (docSource) docSource.value = source;
    if (docCategory) docCategory.value = category;
    var docLanguage = document.getElementById('doc-language');
    if (docLanguage) docLanguage.value = language;
    if (docDateFrom) docDateFrom.value = dateFrom;
    if (docDateTo) docDateTo.value = dateTo;
  }

  function buildQuery() {
    // P3.1: استخدام sort من المتغير (أو من DOM كـ fallback)
    var sortValue = sort || (document.getElementById('doc-sort') ? document.getElementById('doc-sort').value : 'newest');
    var q = '?limit=' + limit + '&offset=' + offset + '&sort=' + sortValue;
    if (search) q += '&search=' + encodeURIComponent(search);
    if (source) q += '&source=' + encodeURIComponent(source);
    if (category) q += '&category=' + encodeURIComponent(category);
    if (language) q += '&language=' + encodeURIComponent(language);
    if (dateFrom) q += '&date_from=' + encodeURIComponent(dateFrom);
    if (dateTo) q += '&date_to=' + encodeURIComponent(dateTo);
    return q;
  }

  function renderList(data) {
    if (!listEl) return;
    var docs = (data && data.documents) || (data && Array.isArray(data.items) ? data.items : []);
    totalCount = data ? (data.total_count != null ? data.total_count : (data.total != null ? data.total : 0)) : 0;

    if (docs.length === 0) {
      listEl.innerHTML = '<p class="empty-msg">لا توجد مستندات.</p><p class="empty-msg" style="margin-top: 0.5rem; font-size: 0.9rem; color: var(--basir-syr-umber);">استخدم زر «جلب أخبار» أعلاه لجلب مستندات من RSS.</p>';
      return;
    }

    var html = '';
    for (var i = 0; i < docs.length; i++) {
      var d = docs[i];
      var title = (d.title || '').slice(0, 120);
      var src = d.source || '—';
      var published = formatDateShort(d.published_at);
      var lang = d.language || '';
      var cat = d.category || '';
      var srcUrl = d.source_url || '';
      
      // استخدام content_preview من API (أو content كـ fallback)
      // Security: التأكد من أن content_preview نص فقط (من الباك اند)
      var contentPreview = '';
      if (d.content_preview) contentPreview = escapeHtml(String(d.content_preview));
      else if (d.content) contentPreview = escapeHtml(String(d.content).slice(0, 300));
      if (d.content_preview && d.content_length && d.content_length > 600) {
        contentPreview += '…';
      } else if (d.content && d.content.length > 300) {
        contentPreview += '…';
      }
      
      // Highlight search terms (P2) - بعد escapeHtml (آمن)
      if (search && search.trim() && contentPreview) {
        var searchTerm = search.trim();
        // Security: escapeRegex يمنع XSS في regex
        var regex = new RegExp('(' + escapeRegex(searchTerm) + ')', 'gi');
        contentPreview = contentPreview.replace(regex, '<mark>$1</mark>');
      }
      
      // P3.2: Bulk Actions - إضافة checkbox
      var docId = String(d.id || '');
      var isSelected = selectedDocuments.has(docId);
      var isInCompare = window.compareDocuments && window.compareDocuments.indexOf(docId) > -1;
      html += '<article class="document-card card clickable" data-id="' + escapeHtml(docId) + '">';
      html += '<div class="doc-card-row">';
      html += '<input type="checkbox" class="doc-checkbox" data-doc-id="' + escapeHtml(docId) + '" ' + (isSelected ? 'checked' : '') + ' aria-label="تحديد المستند" onclick="event.stopPropagation();" />';
      html += '<div class="doc-card-main">';
      html += '<div class="doc-card-head">';
      html += '<h4 class="doc-card-title">' + escapeHtml(title) + '</h4>';
      html += '<div class="doc-card-actions">';
      // P3.3: زر المقارنة
      html += '<button type="button" class="btn btn-xs btn-ghost doc-compare" data-doc-id="' + escapeHtml(docId) + '" title="إضافة/إزالة من المقارنة" onclick="event.stopPropagation(); window.addToCompare(\'' + escapeHtml(docId) + '\');">' + (isInCompare ? '✓ قارن' : '+ قارن') + '</button>';
      // زر فتح المصدر إن وجد
      if (srcUrl) {
        html += '<button type="button" class="btn btn-xs doc-open-source" data-url="' + escapeHtml(String(srcUrl)) + '" title="فتح المصدر" onclick="event.stopPropagation();">↗ المصدر</button>';
      }
      html += '</div>';
      html += '</div>';
      html += '<div class="doc-card-meta">';
      html += '<span class="doc-chip"><strong>المصدر</strong> ' + escapeHtml(src) + '</span>';
      html += '<span class="doc-chip"><strong>النشر</strong> ' + escapeHtml(published) + '</span>';
      if (cat) html += '<span class="doc-chip"><strong>الفئة</strong> ' + escapeHtml(String(cat)) + '</span>';
      if (lang) html += '<span class="doc-chip"><strong>اللغة</strong> ' + escapeHtml(String(lang).toUpperCase()) + '</span>';
      var qScore = d.quality_score != null ? Math.round(Number(d.quality_score) * 100) : null;
      var extConf = d.extraction_confidence != null ? Math.round(Number(d.extraction_confidence) * 100) : null;
      if (qScore != null) html += '<span class="doc-chip" title="درجة الجودة"><strong>جودة</strong> ' + qScore + '%</span>';
      if (extConf != null) html += '<span class="doc-chip" title="ثقة الاستخراج"><strong>ثقة</strong> ' + extConf + '%</span>';
      html += '</div>';
      if (contentPreview) {
        html += '<div class="document-content-preview">' + contentPreview + '</div>';
      }
      if (d.content_length || d.word_count) {
        html += '<div class="doc-card-stats">';
        if (d.content_length) {
          html += '📄 ' + d.content_length + ' حرف';
        }
        if (d.word_count) {
          if (d.content_length) html += ' | ';
          html += '📝 ' + d.word_count + ' كلمة';
        }
        html += '</div>';
      }
      html += '</div>';  // doc-card-main
      html += '</div>';  // doc-card-row
      html += '</article>';
    }
    listEl.innerHTML = html;
    
    // P3.2: ربط event listeners للـ checkboxes
    var checkboxes = listEl.querySelectorAll('.doc-checkbox');
    for (var j = 0; j < checkboxes.length; j++) {
      checkboxes[j].addEventListener('change', function(e) {
        var docId = this.getAttribute('data-doc-id');
        if (this.checked) {
          selectedDocuments.add(docId);
        } else {
          selectedDocuments.delete(docId);
        }
        updateBulkActionsBar();
        e.stopPropagation();
      });
    }
    
    // P3.2: تحديث شريط الإجراءات الدفعية
    updateBulkActionsBar();

    // فتح المصدر (آمن) بدون كسر click على البطاقة
    var openSourceBtns = listEl.querySelectorAll('.doc-open-source');
    for (var k = 0; k < openSourceBtns.length; k++) {
      openSourceBtns[k].addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        var url = this.getAttribute('data-url') || '';
        if (!url) return;
        if (!isSafeUrl(url)) {
          if (window.showToast) window.showToast('الرابط غير آمن (تم المنع)', 'warning');
          return;
        }
        window.open(url, '_blank', 'noopener');
      });
    }
    
    // P3.3: تحديث زر المقارنة بعد render
    if (window.updateCompareButton) {
      window.updateCompareButton();
    }

    // تحديث pagination
    renderPagination();
  }

  // P3.2: Bulk Actions Functions
  function updateBulkActionsBar() {
    var bar = document.getElementById('bulk-actions-bar');
    var countEl = document.getElementById('bulk-selected-count');
    if (!bar || !countEl) return;
    
    var count = selectedDocuments.size;
    if (count > 0) {
      bar.style.display = 'flex';
      countEl.textContent = count;
    } else {
      bar.style.display = 'none';
    }
  }
  
  function selectAll() {
    var checkboxes = listEl.querySelectorAll('.doc-checkbox');
    for (var i = 0; i < checkboxes.length; i++) {
      var docId = checkboxes[i].getAttribute('data-doc-id');
      selectedDocuments.add(docId);
      checkboxes[i].checked = true;
    }
    updateBulkActionsBar();
  }
  
  function clearSelection() {
    selectedDocuments.clear();
    var checkboxes = listEl.querySelectorAll('.doc-checkbox');
    for (var i = 0; i < checkboxes.length; i++) {
      checkboxes[i].checked = false;
    }
    updateBulkActionsBar();
  }
  
  function bulkSummarize() {
    var selected = Array.from(selectedDocuments);
    if (selected.length === 0) {
      if (window.showToast) window.showToast('يرجى تحديد مستندات أولاً', 'warning');
      return;
    }
    
    if (!confirm('هل تريد تلخيص ' + selected.length + ' مستند؟ سيتم التنفيذ عبر طلب واحد.')) return;

    if (window.showToast) window.showToast('بدء التلخيص الدفعي...', 'info');
    window.apiRequest('/api/v1/documents/bulk/summarize', {
      method: 'POST',
      body: {
        document_ids: selected,
        summary_type: 'intel',
        language: 'ar'
      }
    }).then(function(result) {
      var generated = result.generated || 0;
      var cached = result.cached || 0;
      if (window.showToast) {
        window.showToast('اكتمل التلخيص: ' + generated + ' جديد، ' + cached + ' من الكاش', 'success');
      }
    }).catch(function(err) {
      if (window.showToast) window.showToast('فشل التلخيص الدفعي: ' + (err.message || ''), 'error');
    });
  }
  
  function bulkTag() {
    var selected = Array.from(selectedDocuments);
    if (selected.length === 0) {
      if (window.showToast) window.showToast('يرجى تحديد مستندات أولاً', 'warning');
      return;
    }
    
    var tag = prompt('أدخل الوسم:');
    if (!tag || !tag.trim()) return;
    
    var trimmedTag = tag.trim();
    var requests = selected.map(function(docId) {
      return fetchLatestAnnotation(docId).then(function(current) {
        var tags = current.tags || [];
        if (tags.indexOf(trimmedTag) === -1) tags.push(trimmedTag);
        return createAnnotation(docId, current.note || '', tags);
      }).catch(function() {
        return createAnnotation(docId, '', [trimmedTag]);
      });
    });

    Promise.all(requests).then(function() {
      if (window.showToast) window.showToast('تم إضافة الوسم "' + trimmedTag + '" إلى ' + selected.length + ' مستند', 'success');
    }).catch(function() {
      if (window.showToast) window.showToast('فشل حفظ الوسم', 'error');
    });
  }
  
  function bulkCopyLinks() {
    var selected = Array.from(selectedDocuments);
    if (selected.length === 0) {
      if (window.showToast) window.showToast('يرجى تحديد مستندات أولاً', 'warning');
      return;
    }
    
    // جلب تفاصيل المستندات المحددة
    var links = [];
    var promises = selected.map(function(docId) {
      return window.apiRequest('/documents/' + docId).then(function(doc) {
        if (doc && doc.source_url && isSafeUrl(doc.source_url)) {
          links.push(doc.source_url);
        }
      }).catch(function() {
        // تجاهل الأخطاء
      });
    });
    
    Promise.all(promises).then(function() {
      if (links.length > 0) {
        var text = links.join('\n');
        if (window.copyToClipboard) {
          window.copyToClipboard(text);
          if (window.showToast) window.showToast('تم نسخ ' + links.length + ' رابط', 'success');
        }
      } else {
        if (window.showToast) window.showToast('لا توجد روابط صالحة', 'warning');
      }
    });
  }
  
  // P3.5: Export (سيتم ربطه بـ export.js لاحقاً)
  function bulkExport() {
    var selected = Array.from(selectedDocuments);
    if (selected.length === 0) {
      if (window.showToast) window.showToast('يرجى تحديد مستندات أولاً', 'warning');
      return;
    }
    
    // سيتم استدعاء window.exportDocuments من export.js
    if (window.exportDocuments) {
      window.exportDocuments(selected, 'csv');
    } else {
      if (window.showToast) window.showToast('ميزة التصدير قيد التطوير', 'info');
    }
  }

  function openDocumentModal(docIdOrDoc) {
    var modal = document.getElementById('document-modal');
    var modalTitle = document.getElementById('document-modal-title');
    var modalMeta = document.getElementById('document-modal-meta');
    var modalContent = document.getElementById('document-modal-content');
    var modalClose = document.getElementById('document-modal-close');
    var aiResult = document.getElementById('document-ai-result');
    var aiSummarizeBtn = document.getElementById('document-ai-summarize');

    if (!modal || !docIdOrDoc) return;
    
    // التعامل مع ID أو كائن المستند
    var docId = (typeof docIdOrDoc === 'object' && docIdOrDoc.id) ? docIdOrDoc.id : docIdOrDoc;

    // إغلاق Modal
    if (modalClose) {
      modalClose.onclick = function () { closeDocumentModal(); };
    }
    modal.onclick = function (e) {
      if (e.target === modal) closeDocumentModal();
    };
    document.removeEventListener('keydown', escModalHandler);
    document.addEventListener('keydown', escModalHandler);

    // جلب تفاصيل المستند
    modal.classList.add('open');
    modal.dataset.docId = docId;  // P3.5: حفظ docId في dataset للتصدير
    modalOpen = true;
    if (modalTitle) modalTitle.textContent = 'جاري التحميل…';
    if (modalContent) modalContent.textContent = '';
    if (modalMeta) modalMeta.textContent = '';
    if (aiResult) {
      aiResult.innerHTML = '';
      aiResult.className = 'document-ai-result';
    }

    // P3.5: Export buttons event listeners
    var exportCsvBtn = document.getElementById('doc-export-csv');
    var exportJsonBtn = document.getElementById('doc-export-json');
    var exportBriefBtn = document.getElementById('doc-export-brief');
    
    if (exportCsvBtn) {
      exportCsvBtn.onclick = function() {
        if (window.exportSingleDocument) window.exportSingleDocument(docId, 'csv');
      };
    }
    if (exportJsonBtn) {
      exportJsonBtn.onclick = function() {
        if (window.exportSingleDocument) window.exportSingleDocument(docId, 'json');
      };
    }
    if (exportBriefBtn) {
      exportBriefBtn.onclick = function() {
        if (window.exportSingleDocument) window.exportSingleDocument(docId, 'brief');
      };
    }
    
    // P3.4: Notes + Tags event listeners
    var notesSaveBtn = document.getElementById('doc-notes-save');
    var notesExportBtn = document.getElementById('doc-notes-export');
    var tagAddBtn = document.getElementById('doc-tag-add');
    var tagInput = document.getElementById('doc-tag-input');
    var createEventBtn = document.getElementById('doc-create-event');
    var linkEventBtn = document.getElementById('doc-link-event');
    var linkEventInput = document.getElementById('doc-link-event-id');
    var linkTypeSelect = document.getElementById('doc-link-type');
    var refreshSuggestedBtn = document.getElementById('doc-refresh-suggested');
    var extractEntitiesBtn = document.getElementById('doc-extract-entities');
    var refreshEntitiesBtn = document.getElementById('doc-refresh-entities');
    var docEntitiesList = document.getElementById('doc-entities-list');
    
    if (notesSaveBtn) {
      notesSaveBtn.onclick = function() {
        saveNotes(docId);
      };
    }
    if (notesExportBtn) {
      notesExportBtn.onclick = exportNotes;
    }
    if (tagAddBtn && tagInput) {
      tagAddBtn.onclick = function() {
        var tag = tagInput.value.trim();
        if (tag) {
          addTag(docId, tag);
        }
      };
      tagInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var tag = tagInput.value.trim();
          if (tag) {
            addTag(docId, tag);
          }
        }
      });
    }
    
    var suggestedContainer = document.getElementById('doc-suggested-events');
    if (suggestedContainer && suggestedContainer.dataset) {
      suggestedContainer.dataset.loaded = 'false';
    }

    // P3.4: تحميل الملاحظات والوسوم
    loadNotesAndTags(docId);
    loadSuggestedEvents(docId);

    // P0-1: تحميل الكيانات المستخرجة للمستند
    function renderDocEntities(items) {
      if (!docEntitiesList) return;
      items = items || [];
      if (!items.length) {
        docEntitiesList.innerHTML = '<div class="empty-msg">لا توجد كيانات محفوظة لهذا المستند. اضغط "استخراج".</div>';
        return;
      }
      var html = '';
      for (var i = 0; i < items.length; i++) {
        var it = items[i] || {};
        var ent = it.entity || {};
        var name = ent.canonical_name || '—';
        var t = ent.type || ent.entity_type || '';
        var conf = it.confidence != null ? Math.round((it.confidence || 0) * 100) : null;
        var confText = conf != null ? (conf + '%') : '—';
        html += '<div class="card" style="padding: 0.75rem;">';
        html += '<div style="display: flex; justify-content: space-between; gap: 0.75rem; align-items: flex-start; flex-wrap: wrap;">';
        html += '<div style="flex: 1; min-width: 220px;">';
        html += '<div><strong>' + escapeHtml(name) + '</strong> <span style="color: var(--basir-syr-umber); font-size: 0.85rem;">' + escapeHtml(t) + '</span></div>';
        html += '<div style="margin-top: 0.25rem; color: var(--basir-syr-umber); font-size: 0.9rem;">';
        html += 'Mention: <span style="color: var(--text);">' + escapeHtml(it.span_text || '') + '</span>';
        html += ' <span style="margin-right: 0.5rem;">(' + escapeHtml(String(it.start_offset || 0)) + '-' + escapeHtml(String(it.end_offset || 0)) + ')</span>';
        html += '</div>';
        html += '</div>';
        html += '<div style="display: flex; gap: 0.5rem; align-items: center;">';
        html += '<span class="badge badge-info" style="font-size: 0.8rem;">' + escapeHtml(confText) + '</span>';
        html += '<button type="button" class="btn btn-sm" data-entity-name="' + escapeHtml(String(name)).replace(/"/g, '&quot;') + '">فتح في الكيانات</button>';
        html += '</div>';
        html += '</div>';
        html += '</div>';
      }
      docEntitiesList.innerHTML = html;

      // Delegate: زر "فتح في الكيانات"
      var buttons = docEntitiesList.querySelectorAll('button[data-entity-name]');
      for (var j = 0; j < buttons.length; j++) {
        buttons[j].onclick = function () {
          var term = this.getAttribute('data-entity-name') || '';
          if (window.showTab) window.showTab('entities');
          if (window.entitiesSearchAndRender) {
            window.entitiesSearchAndRender(term);
          } else {
            var input = document.getElementById('entities-search');
            if (input) input.value = term;
          }
        };
      }
    }

    function loadDocEntities() {
      if (!docEntitiesList || !window.apiRequest) return;
      docEntitiesList.innerHTML = '<div class="loading"><span>جاري تحميل الكيانات…</span></div>';
      window.apiRequest('/api/entities/mentions?document_id=' + encodeURIComponent(docId) + '&limit=200')
        .then(function (items) {
          renderDocEntities(items || []);
        })
        .catch(function (err) {
          docEntitiesList.innerHTML = '<div class="empty-msg">تعذر تحميل الكيانات: ' + escapeHtml(err.message || '') + '</div>';
        });
    }

    function extractAndReloadEntities() {
      if (!window.apiRequest) return;
      if (extractEntitiesBtn) {
        extractEntitiesBtn.disabled = true;
        extractEntitiesBtn.textContent = '⏳ جاري الاستخراج...';
      }
      if (docEntitiesList) {
        docEntitiesList.innerHTML = '<div class="loading"><span>جاري الاستخراج…</span></div>';
      }
      window.apiRequest('/api/entities/extract?document_id=' + encodeURIComponent(docId) + '&max_mentions=50', { method: 'POST' })
        .then(function (res) {
          if (window.showToast) window.showToast('تم استخراج الكيانات: ' + (res.created_mentions || 0) + ' mention', 'success');
          loadDocEntities();
        })
        .catch(function (err) {
          if (window.showToast) window.showToast('فشل استخراج الكيانات: ' + (err.message || ''), 'error');
          if (docEntitiesList) docEntitiesList.innerHTML = '<div class="empty-msg">فشل الاستخراج.</div>';
        })
        .finally(function () {
          if (extractEntitiesBtn) {
            extractEntitiesBtn.disabled = false;
            extractEntitiesBtn.textContent = '🧩 استخراج';
          }
        });
    }

    if (extractEntitiesBtn) extractEntitiesBtn.onclick = extractAndReloadEntities;
    if (refreshEntitiesBtn) refreshEntitiesBtn.onclick = loadDocEntities;
    loadDocEntities();

    if (createEventBtn) {
      createEventBtn.onclick = function() {
        createEventFromDocument(docId);
      };
    }

    if (linkEventBtn && linkEventInput) {
      linkEventBtn.onclick = function() {
        var eventId = (linkEventInput.value || '').trim();
        var linkType = linkTypeSelect ? linkTypeSelect.value : 'supporting';
        if (!eventId) {
          if (window.showToast) window.showToast('يرجى إدخال Event ID', 'warning');
          return;
        }
        linkDocumentToEvent(docId, eventId, linkType);
      };
    }

    if (refreshSuggestedBtn) {
      refreshSuggestedBtn.onclick = function() {
        loadSuggestedEvents(docId, true);
      };
    }
    
    window.apiRequest('/documents/' + docId).then(function (doc) {
      if (!doc) {
        if (modalTitle) modalTitle.textContent = 'خطأ';
        if (modalContent) modalContent.textContent = 'المستند غير موجود';
        return;
      }

      // عرض العنوان (textContent لا يحتاج escape)
      if (modalTitle) modalTitle.textContent = doc.title || '—';

      // عرض Meta
      var metaHtml = '';
      var safeSourceUrl = (doc.source_url && typeof doc.source_url === 'string') ? doc.source_url.trim() : '';
      var canOpenSource = safeSourceUrl && isSafeUrl(safeSourceUrl);

      metaHtml += '<div class="doc-modal-kpis">';
      if (doc.source) metaHtml += '<span class="doc-chip"><strong>المصدر</strong> ' + escapeHtml(doc.source) + '</span>';
      if (doc.published_at) metaHtml += '<span class="doc-chip"><strong>النشر</strong> ' + escapeHtml(formatDateTime(doc.published_at)) + '</span>';
      if (doc.category) metaHtml += '<span class="doc-chip"><strong>الفئة</strong> ' + escapeHtml(doc.category) + '</span>';
      if (doc.language) metaHtml += '<span class="doc-chip"><strong>اللغة</strong> ' + escapeHtml(String(doc.language).toUpperCase()) + '</span>';
      metaHtml += '</div>';
      
      // إحصائيات المحتوى (من API - دقة أعلى)
      var content = doc.content || '';
      var wordCount = doc.word_count || (content.trim() ? content.trim().split(/\s+/).length : 0);
      var charCount = doc.content_length || content.length;
      if (charCount > 0 || wordCount > 0) {
        metaHtml += '<div class="doc-modal-stats">';
        metaHtml += '<span class="doc-chip"><strong>📝 كلمات</strong> ' + wordCount + '</span>';
        metaHtml += '<span class="doc-chip"><strong>📄 أحرف</strong> ' + charCount + '</span>';
        metaHtml += '</div>';
      }
      
      // عرض extraction_method (RSS Full-text extraction)
      if (doc.extraction_method) {
        var methodLabel = {
          'trafilatura': 'Trafilatura (استخراج متقدم)',
          'bs4': 'BeautifulSoup (استخراج أساسي)',
          'rss': 'RSS Feed (مقتطف فقط)'
        }[doc.extraction_method] || doc.extraction_method;
        metaHtml += '<div class="doc-modal-method"><span class="doc-chip"><strong>الاستخراج</strong> ' + escapeHtml(methodLabel) + '</span></div>';
      }

      // Actions
      metaHtml += '<div class="doc-modal-actions">';
      if (canOpenSource) {
        metaHtml += '<a class="btn btn-sm btn-primary" href="' + escapeHtml(safeSourceUrl) + '" target="_blank" rel="noopener noreferrer">↗ فتح المصدر</a>';
        metaHtml += '<button type="button" class="btn btn-sm" onclick="copyToClipboard(' + JSON.stringify(safeSourceUrl) + ')">📋 نسخ رابط المصدر</button>';
      } else if (safeSourceUrl) {
        metaHtml += '<span class="doc-chip"><strong>الرابط</strong> ' + escapeHtml(safeSourceUrl) + '</span>';
      }
      if (content) {
        metaHtml += '<button type="button" class="btn btn-sm btn-ghost" onclick="copyToClipboard(' + JSON.stringify(content) + ')">📋 نسخ المحتوى</button>';
      }
      try {
        var deep = (window.location && window.location.origin ? window.location.origin : '') + '/#documents?id=' + docId;
        metaHtml += '<button type="button" class="btn btn-sm btn-ghost" onclick="copyToClipboard(' + JSON.stringify(deep) + ')">🔗 نسخ رابط مباشر</button>';
      } catch (e) {}
      metaHtml += '</div>';
      
      if (modalMeta) modalMeta.innerHTML = metaHtml;

      // عرض المحتوى
      if (modalContent) {
        var content = doc.content || doc.text || '—';
        modalContent.innerHTML = '<div class="doc-modal-text">' + escapeHtml(content) + '</div>';
      }

      // إضافة وظيفة AI
      if (aiSummarizeBtn) {
        aiSummarizeBtn.onclick = function () {
          if (!doc.content && !doc.text) {
            if (aiResult) {
              aiResult.className = 'document-ai-result error';
              aiResult.textContent = 'لا يوجد محتوى للتلخيص';
            }
            return;
          }

          var textToSummarize = doc.content || doc.text || '';
          if (!textToSummarize.trim()) {
            if (aiResult) {
              aiResult.className = 'document-ai-result error';
              aiResult.textContent = 'النص فارغ';
            }
            return;
          }

          if (aiResult) {
            aiResult.className = 'document-ai-result loading';
            aiResult.innerHTML = '<span>جاري التلخيص باستخدام الذكاء الاصطناعي…</span>';
          }
          if (aiSummarizeBtn) {
            aiSummarizeBtn.disabled = true;
            aiSummarizeBtn.textContent = 'جاري التلخيص…';
          }

          // التحقق من Cache أولاً
          window.apiRequest('/documents/summarize', {
            method: 'POST',
            body: {
              document_id: docId,
              summary_type: 'medium',
              // input language (document language). output language is forced by server settings.
              language: (doc.language || 'ar')
            }
          }).then(function (result) {
            if (aiResult) {
              aiResult.className = 'document-ai-result success';
              var cachedBadge = result.cached ? '<span class="badge badge-info" style="font-size: 0.75rem; margin-right: 0.5rem;">Cached</span>' : '';
              var traceabilityHtml = '';
              if (result.traceability) {
                traceabilityHtml = '<div style="font-size: 0.75rem; color: var(--basir-syr-umber); margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid var(--basir-border);">';
                traceabilityHtml += '<strong>Traceability:</strong> ';
                traceabilityHtml += 'Model: ' + escapeHtml(result.traceability.model || '—') + ' | ';
                if (result.traceability.prompt_name) {
                  traceabilityHtml += 'Prompt: ' + escapeHtml(result.traceability.prompt_name) + ' ';
                  if (result.traceability.prompt_version) {
                    traceabilityHtml += 'v' + escapeHtml(result.traceability.prompt_version) + ' | ';
                  }
                }
                traceabilityHtml += 'Input: ' + (result.traceability.input_length || 0) + ' chars';
                traceabilityHtml += '</div>';
              }
              aiResult.innerHTML = cachedBadge + '<div style="line-height: 1.6;">' + escapeHtml(result.summary || 'لا يوجد ملخص') + '</div>' + traceabilityHtml;
            }
            if (aiSummarizeBtn) {
              aiSummarizeBtn.disabled = false;
              aiSummarizeBtn.textContent = '🤖 تلخيص AI';
            }
          }).catch(function (err) {
            // Fallback: استخدام /ai/summarize القديم
            return window.apiRequest('/ai/summarize', {
              method: 'POST',
              body: {
                text: textToSummarize,
                summary_type: 'medium',
                language: 'ar',
                max_length: 300
              }
            }).then(function (aiData) {
              if (aiResult) {
                aiResult.className = 'document-ai-result';
                var summaryHtml = '';

                // التحقق من fallback
                if (aiData.fallback) {
                  summaryHtml += '<div style="padding: 0.5rem; background: var(--basir-status-loading-bg); border: 1px solid var(--basir-status-loading-border); border-radius: 4px; margin-bottom: 0.5rem; font-size: 0.85rem; color: var(--basir-status-loading-fg);">⚠️ تم استخدام ملخص تلقائي (الذكاء الاصطناعي غير متاح)</div>';
                }

                if (aiData.summary) {
                  summaryHtml += '<div class="ai-summary"><strong>الملخص:</strong><p>' + escapeHtml(aiData.summary) + '</p></div>';
                }
                if (aiData.explanation) {
                  summaryHtml += '<div class="ai-explanation"><strong>التفسير:</strong><p>' + escapeHtml(aiData.explanation) + '</p></div>';
                }
                if (aiData.confidence != null) {
                  var conf = Math.round((typeof aiData.confidence === 'number' ? aiData.confidence : 0) * 100);
                  summaryHtml += '<div style="margin-top: 0.5rem; font-size: 0.9rem; color: var(--basir-syr-umber);">نسبة الثقة: ' + conf + '%</div>';
                }
                aiResult.innerHTML = summaryHtml || '<p>لا توجد نتائج</p>';
              }
              if (aiSummarizeBtn) {
                aiSummarizeBtn.disabled = false;
                aiSummarizeBtn.textContent = 'تلخيص';
              }
            }).catch(function (err2) {
              if (aiResult) {
                aiResult.className = 'document-ai-result error';
                var errorMsg = 'فشل التلخيص';

                // محاولة قراءة رسالة الخطأ من الـ response
                if (err2.data && err2.data.detail) {
                  errorMsg = err2.data.detail;
                } else if (err2.message) {
                  errorMsg = err2.message;
                } else if (err2.status === 503) {
                  errorMsg = 'خدمة الذكاء الاصطناعي غير متاحة حالياً. يرجى المحاولة لاحقاً.';
                } else if (err2.status === 500) {
                  errorMsg = 'حدث خطأ في الخادم. يرجى المحاولة لاحقاً.';
                }

                aiResult.innerHTML = '<div style="color: var(--basir-status-error-fg);"><strong>خطأ:</strong><p>' + escapeHtml(errorMsg) + '</p></div>';
              }
              if (aiSummarizeBtn) {
                aiSummarizeBtn.disabled = false;
                aiSummarizeBtn.textContent = 'تلخيص';
              }
              if (window.showToast) window.showToast('فشل التلخيص: ' + errorMsg);

              // طباعة الخطأ في console للمساعدة في التشخيص
              console.error('AI Summarize Error:', err2);
            });
          });
        };
      }
    }).catch(function (err) {
      if (modalTitle) modalTitle.textContent = 'خطأ';
      if (modalContent) modalContent.textContent = 'فشل تحميل المستند: ' + escapeHtml(err.message || 'خطأ غير معروف');
    });
  }

  // P3.4: Analyst Notes + Tags Functions (API-backed)
  var annotationCache = {};

  function setAnnotationCache(docId, note, tags) {
    annotationCache[docId] = {
      note: note || '',
      tags: Array.isArray(tags) ? tags : []
    };
  }

  function getAnnotationCache(docId) {
    return annotationCache[docId] || { note: '', tags: [] };
  }

  function fetchLatestAnnotation(docId) {
    return window.apiRequest('/api/annotations/document/' + docId).then(function(data) {
      var latest = data && data.annotations && data.annotations.length ? data.annotations[0] : null;
      var note = latest ? (latest.note || '') : '';
      var tags = latest ? (latest.tags || []) : [];
      setAnnotationCache(docId, note, tags);
      return { note: note, tags: tags };
    });
  }

  function createAnnotation(docId, note, tags) {
    return window.apiRequest('/api/annotations/document/' + docId, {
      method: 'POST',
      body: {
        note: note || '',
        tags: tags || []
      }
    }).then(function(res) {
      setAnnotationCache(docId, res.note || note || '', res.tags || tags || []);
      return res;
    });
  }

  function loadNotesAndTags(docId) {
    var notesTextarea = document.getElementById('doc-notes-textarea');
    fetchLatestAnnotation(docId).then(function(data) {
      if (notesTextarea) notesTextarea.value = data.note || '';
      renderTags(docId);
    }).catch(function() {
      if (notesTextarea) notesTextarea.value = '';
      renderTags(docId);
    });
  }

  function saveNotes(docId) {
    var notesTextarea = document.getElementById('doc-notes-textarea');
    if (!notesTextarea) return;

    var current = getAnnotationCache(docId);
    var newNote = notesTextarea.value.trim();
    createAnnotation(docId, newNote, current.tags || []).then(function() {
      if (window.showToast) window.showToast('تم حفظ الملاحظات', 'success');
    }).catch(function() {
      if (window.showToast) window.showToast('فشل حفظ الملاحظات', 'error');
    });
  }

  function renderTags(docId) {
    var container = document.getElementById('doc-tags-container');
    if (!container) return;

    var current = getAnnotationCache(docId);
    var docTags = current.tags || [];

    container.innerHTML = '';
    for (var i = 0; i < docTags.length; i++) {
      var tag = docTags[i];
      var chip = document.createElement('span');
      chip.className = 'tag-chip';
      chip.style.cssText = 'display: inline-flex; align-items: center; gap: 0.25rem; padding: 0.25rem 0.5rem; background: rgba(var(--basir-syr-wheat-rgb), 0.14); border-radius: 12px; font-size: 0.85rem;';
      chip.innerHTML = '<span>' + escapeHtml(tag) + '</span>';
      var removeBtn = document.createElement('button');
      removeBtn.textContent = '×';
      removeBtn.style.cssText = 'background: none; border: none; cursor: pointer; font-size: 1.2em; color: var(--basir-syr-umber); padding: 0; margin-right: 0.25rem;';
      removeBtn.onclick = function(t) {
        return function() {
          removeTag(docId, t);
        };
      }(tag);
      chip.appendChild(removeBtn);
      container.appendChild(chip);
    }
  }

  function addTag(docId, tag) {
    if (!tag || !tag.trim()) return;
    tag = tag.trim();

    var current = getAnnotationCache(docId);
    var tags = current.tags ? current.tags.slice() : [];
    if (tags.indexOf(tag) === -1) {
      tags.push(tag);
      createAnnotation(docId, current.note || '', tags).then(function() {
        renderTags(docId);
        var tagInput = document.getElementById('doc-tag-input');
        if (tagInput) tagInput.value = '';
        if (window.showToast) window.showToast('تم إضافة الوسم: ' + tag, 'success');
      }).catch(function() {
        if (window.showToast) window.showToast('فشل إضافة الوسم', 'error');
      });
    } else {
      if (window.showToast) window.showToast('الوسم موجود بالفعل', 'warning');
    }
  }

  function removeTag(docId, tag) {
    var current = getAnnotationCache(docId);
    var tags = current.tags ? current.tags.slice() : [];
    var index = tags.indexOf(tag);
    if (index > -1) {
      tags.splice(index, 1);
      createAnnotation(docId, current.note || '', tags).then(function() {
        renderTags(docId);
        if (window.showToast) window.showToast('تم إزالة الوسم', 'success');
      }).catch(function() {
        if (window.showToast) window.showToast('فشل إزالة الوسم', 'error');
      });
    }
  }

  function exportNotes() {
    var modal = document.getElementById('document-modal');
    var docId = modal && modal.dataset ? modal.dataset.docId : null;
    if (!docId) {
      if (window.showToast) window.showToast('لا يوجد مستند للتصدير', 'warning');
      return;
    }

    window.apiRequest('/api/annotations/document/' + docId).then(function(data) {
      var exportData = {
        exported_at: new Date().toISOString(),
        document_id: docId,
        annotations: data.annotations || []
      };
      var blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
      var link = document.createElement('a');
      var url = URL.createObjectURL(blob);
      link.href = url;
      link.download = 'basir-annotations-' + docId + '-' + new Date().toISOString().slice(0, 10) + '.json';
      link.click();
      URL.revokeObjectURL(url);
      if (window.showToast) window.showToast('تم تصدير الملاحظات والوسوم', 'success');
    }).catch(function() {
      if (window.showToast) window.showToast('فشل تصدير الملاحظات', 'error');
    });
  }

  function createEventFromDocument(docId) {
    if (!docId) return;
    window.apiRequest('/api/v1/events/from-document', {
      method: 'POST',
      body: {
        document_id: docId,
        link_type: 'primary',
        auto_extract: true
      }
    }).then(function(res) {
      if (window.showToast) window.showToast('تم إنشاء الحدث وربط المستند', 'success');
      loadSuggestedEvents(docId, true);
      var linkInput = document.getElementById('doc-link-event-id');
      if (linkInput && res && res.event_id) linkInput.value = res.event_id;
    }).catch(function(err) {
      if (window.showToast) window.showToast('فشل إنشاء الحدث: ' + (err.message || ''), 'error');
    });
  }

  function linkDocumentToEvent(docId, eventId, linkType) {
    if (!docId || !eventId) return;
    window.apiRequest('/api/v1/events/' + eventId + '/documents', {
      method: 'POST',
      body: {
        document_id: docId,
        link_type: linkType || 'supporting'
      }
    }).then(function() {
      if (window.showToast) window.showToast('تم ربط المستند بالحدث', 'success');
      loadSuggestedEvents(docId, true);
    }).catch(function(err) {
      if (window.showToast) window.showToast('فشل ربط المستند: ' + (err.message || ''), 'error');
    });
  }

  function loadSuggestedEvents(docId, forceRefresh) {
    var container = document.getElementById('doc-suggested-events');
    if (!container) return;
    if (!forceRefresh && container.dataset && container.dataset.loaded === 'true') return;

    container.innerHTML = '<div class="loading"><span>جاري تحميل الاقتراحات…</span></div>';
    window.apiRequest('/api/v1/documents/' + docId + '/suggest-events?limit=5').then(function(res) {
      var suggestions = res && res.suggestions ? res.suggestions : [];
      renderSuggestedEvents(suggestions);
      if (container.dataset) container.dataset.loaded = 'true';
    }).catch(function() {
      container.innerHTML = '<div class="empty-msg">تعذر تحميل الاقتراحات.</div>';
    });
  }

  function renderSuggestedEvents(suggestions) {
    var container = document.getElementById('doc-suggested-events');
    if (!container) return;
    if (!suggestions || suggestions.length === 0) {
      container.innerHTML = '<div class="empty-msg">لا توجد اقتراحات حالياً.</div>';
      return;
    }

    var html = '';
    for (var i = 0; i < suggestions.length; i++) {
      var item = suggestions[i];
      html += '<div class="suggested-event-item">';
      html += '<div>';
      html += '<div><strong>' + escapeHtml(item.title || 'حدث') + '</strong></div>';
      if (item.description) {
        html += '<div style="color: var(--basir-syr-umber); font-size: 0.85rem;">' + escapeHtml(item.description.slice(0, 80)) + '</div>';
      }
      html += '</div>';
      html += '<button type="button" class="btn btn-sm" data-event-id="' + escapeHtml(item.id || '') + '">ربط</button>';
      html += '</div>';
    }
    container.innerHTML = html;

    container.querySelectorAll('button[data-event-id]').forEach(function(btn) {
      btn.addEventListener('click', function() {
        var eventId = btn.getAttribute('data-event-id');
        var linkTypeSelect = document.getElementById('doc-link-type');
        var linkType = linkTypeSelect ? linkTypeSelect.value : 'supporting';
        if (eventId) {
          linkDocumentToEvent(
            document.getElementById('document-modal').dataset.docId,
            eventId,
            linkType
          );
        }
      });
    });
  }

  function renderPagination() {
    if (!paginationInfo) return;
    var from = offset + 1;
    var to = Math.min(offset + limit, totalCount);
    paginationInfo.textContent = totalCount === 0
      ? 'لا توجد نتائج'
      : 'عرض ' + from + '–' + to + ' من ' + totalCount;

    if (!paginationBtns) return;
    paginationBtns.innerHTML = '';
    var prev = document.createElement('button');
    prev.type = 'button';
    prev.className = 'btn';
    prev.textContent = 'السابق';
    prev.disabled = offset === 0;
    prev.addEventListener('click', function () {
      if (offset > 0) { offset -= limit; loadDocuments(); }
    });
    paginationBtns.appendChild(prev);

    var next = document.createElement('button');
    next.type = 'button';
    next.className = 'btn';
    next.textContent = 'التالي';
    next.disabled = offset + limit >= totalCount;
    next.addEventListener('click', function () {
      if (offset + limit < totalCount) { offset += limit; loadDocuments(); }
    });
    paginationBtns.appendChild(next);
  }

  function getDocumentsSkeletonHtml() {
    var n = 6;
    var html = '';
    for (var i = 0; i < n; i++) {
      html += '<article class="skeleton-doc-card card">';
      html += '<div class="skeleton skeleton-line title"></div>';
      html += '<div class="skeleton skeleton-line" style="width: 100%;"></div>';
      html += '<div class="skeleton skeleton-line" style="width: 95%;"></div>';
      html += '<div class="skeleton skeleton-line meta"></div>';
      html += '</article>';
    }
    return html;
  }

  function getDocumentsErrorHtml(errMessage) {
    var msg = escapeHtml(errMessage || 'فشل تحميل المستندات.');
    return '<div class="list-error-box">' +
      '<p class="list-error-msg">' + msg + '</p>' +
      '<button type="button" class="btn btn-retry">إعادة المحاولة</button>' +
      '</div>';
  }

  window.loadDocuments = function () {
    applyFiltersFromDom();
    savePrefs();
    if (search && search.trim()) addToSearchHistory(search);

    // عدم وجود توكن: عرض رسالة واضحة بدل ترك القائمة فارغة
    if (!window.getAuthToken || !window.getAuthToken()) {
      if (listEl) listEl.innerHTML = '<p class="empty-msg">يرجى تسجيل الدخول لعرض المستندات.</p>';
      totalCount = 0;
      renderPagination();
      return;
    }
    if (loading) return;
    loading = true;

    if (listEl) listEl.innerHTML = getDocumentsSkeletonHtml();

    window.apiRequest('/api/v1/documents/' + buildQuery()).then(function (data) {
      renderList(data);
      renderPagination();
    }).catch(function (err) {
      var errMsg = (err && err.message) ? err.message : 'فشل التحميل';
      if (listEl) {
        listEl.innerHTML = getDocumentsErrorHtml(errMsg);
        var btn = listEl.querySelector('.btn-retry');
        if (btn) btn.addEventListener('click', function () { loadDocuments(); });
      }
      totalCount = 0;
      renderPagination();
    }).finally(function () {
      loading = false;
    });
  };

  var refreshPollInterval = null;

  function stopRefreshPolling() {
    if (refreshPollInterval) {
      clearInterval(refreshPollInterval);
      refreshPollInterval = null;
    }
  }

  function showRefreshResult(inserted, totalFetched, skipped, errMsg) {
    if (docRefresh) docRefresh.textContent = 'جلب أخبار';
    offset = 0;
    sort = 'newest';
    var docSortEl = document.getElementById('doc-sort');
    if (docSortEl) docSortEl.value = 'newest';
    loadDocuments();
    if (window.showToast) {
      if (errMsg) {
        try { window.showToast('فشل الجلب: ' + errMsg, 'error'); } catch (e) { window.showToast('فشل الجلب', 'error'); }
      } else if (inserted > 0) {
        try { window.showToast('تمت إضافة ' + inserted + ' خبر جديد إلى الداتا. ستظهر في المستندات والأحداث.', 'success'); }
        catch (e) { window.showToast('تمت إضافة ' + inserted + ' خبر جديد', 'success'); }
      } else if (totalFetched > 0) {
        var msg = 'تم التحقق من ' + totalFetched + ' خبر؛ جميع الروابط موجودة مسبقاً في الداتا (لا إضافات). جرّب لاحقاً عند نشر أخبار جديدة.';
        if (skipped > 0) { msg = 'تم جلب ' + totalFetched + ' خبر، ' + skipped + ' مكرر (موجود مسبقاً). لا أخبار جديدة للإدراج.'; }
        try { window.showToast(msg, 'info'); } catch (e) { window.showToast('لا أخبار جديدة للإدراج. جرّب لاحقاً.', 'info'); }
      } else {
        try { window.showToast('لم يُجلب أي خبر من المصادر. تحقق من الاتصال وروابط RSS في الإعدادات.', 'warning'); }
        catch (e) { window.showToast('لم يُجلب أي خبر من المصادر.'); }
      }
    }
  }

  function fetchNews() {
    if (refreshLoading) return;
    if (!window.getAuthToken || !window.getAuthToken()) {
      if (window.showToast) window.showToast('يرجى تسجيل الدخول لجلب الأخبار');
      if (window.showLoginModal) window.showLoginModal();
      return;
    }
    refreshLoading = true;
    if (docRefresh) {
      docRefresh.disabled = true;
      docRefresh.textContent = 'جاري الجلب…';
      docRefresh.title = 'قد يستغرق حتى 30 دقيقة مع 38 مصدراً';
    }

    // POST بدون wait: الخادم يرد 202 ويشغّل التحديث في الخلفية
    window.apiRequest('/documents/refresh', { method: 'POST', timeout: 20000 }).then(function (data) {
      var status = (data && data.status) ? data.status : '';
      if (status === 'started' || status === 'running') {
        if (docRefresh) docRefresh.textContent = 'جاري التحديث في الخلفية…';
        var pollInterval = 5000;
        refreshPollInterval = setInterval(function () {
          window.apiRequest('/documents/refresh/status', { timeout: 10000 }).then(function (st) {
            if (!st || st.running !== true) {
              stopRefreshPolling();
              refreshLoading = false;
              if (docRefresh) docRefresh.disabled = false;
              var inserted = (st && st.inserted_so_far != null) ? st.inserted_so_far : 0;
              var totalFetched = (st && st.total_fetched != null) ? st.total_fetched : 0;
              var skipped = (st && st.skipped != null) ? st.skipped : (totalFetched - inserted);
              showRefreshResult(inserted, totalFetched, skipped, st && st.error ? st.error : null);
            } else {
              if (docRefresh) {
                var phase = (st && st.phase) ? st.phase : '';
                var soFar = (st && st.inserted_so_far != null) ? st.inserted_so_far : 0;
                docRefresh.textContent = phase === 'inserting' ? 'جاري الإدراج… (' + soFar + ')' : 'جاري الجلب…';
              }
            }
          }).catch(function () {
            stopRefreshPolling();
            refreshLoading = false;
            if (docRefresh) docRefresh.disabled = false;
            if (docRefresh) docRefresh.textContent = 'جلب أخبار';
            if (window.showToast) window.showToast('فشل التحقق من حالة التحديث. حدّث الصفحة للتحقق من المستندات.', 'warning');
          });
        }, pollInterval);
        return;
      }
      // استجابة 200 (توافق: wait=1 من عميل آخر)
      var inserted = (data && data.fetched) != null ? data.fetched : 0;
      var totalFetched = (data && data.total_fetched) != null ? data.total_fetched : 0;
      var skipped = (data && data.skipped_duplicate) != null ? data.skipped_duplicate : (totalFetched - inserted);
      refreshLoading = false;
      if (docRefresh) docRefresh.disabled = false;
      showRefreshResult(inserted, totalFetched, skipped, null);
    }).catch(function (err) {
      stopRefreshPolling();
      if (docRefresh) docRefresh.textContent = 'جلب أخبار';
      refreshLoading = false;
      if (docRefresh) docRefresh.disabled = false;
      var isTimeout = (err && (err.name === 'AbortError' || (err.message && err.message.toLowerCase().indexOf('abort') !== -1)));
      if (window.showToast) {
        if (isTimeout) {
          try { window.showToast('انتهت مهلة الاتصال. التحديث قد يكون قيد التشغيل في الخلفية. استخدم "جلب أخبار" مرة أخرى للتحقق من الحالة.', 'warning'); }
          catch (e) { window.showToast('انتهت المهلة. حدّث الصفحة لاحقاً.', 'warning'); }
        } else {
          try { window.showToast('فشل الجلب: ' + (err && err.message ? err.message : 'خطأ في الاتصال'), 'error'); }
          catch (e) { window.showToast('فشل الجلب', 'error'); }
        }
      }
    }).finally(function () {
      if (!refreshPollInterval) {
        refreshLoading = false;
        if (docRefresh) docRefresh.disabled = false;
      }
    });
  }

  // P3.6: Power Search UX Functions
  function getSearchHistory() {
    try {
      var saved = localStorage.getItem(SEARCH_HISTORY_KEY);
      return saved ? JSON.parse(saved) : [];
    } catch (e) {
      return [];
    }
  }
  
  function saveSearchHistory(history) {
    try {
      localStorage.setItem(SEARCH_HISTORY_KEY, JSON.stringify(history));
    } catch (e) {
      console.error('Failed to save search history:', e);
    }
  }
  
  function addToSearchHistory(term) {
    if (!term || !term.trim()) return;
    term = term.trim();
    var history = getSearchHistory();
    var index = history.indexOf(term);
    if (index > -1) {
      history.splice(index, 1);
    }
    history.unshift(term);
    if (history.length > MAX_HISTORY) {
      history = history.slice(0, MAX_HISTORY);
    }
    saveSearchHistory(history);
  }
  
  function showRecentSearches() {
    var suggestions = document.getElementById('search-suggestions');
    if (!suggestions) return;
    
    var history = getSearchHistory();
    if (history.length === 0) {
      suggestions.style.display = 'none';
      return;
    }
    
    var html = '<div class="suggestions-header" style="padding: 0.5rem; font-size: 0.85rem; color: var(--basir-syr-umber); border-bottom: 1px solid var(--basir-border);">البحوث الأخيرة</div>';
    for (var i = 0; i < history.length; i++) {
      html += '<div class="suggestion-item" data-kind="recent" data-value="' + escapeHtml(history[i]) + '" style="padding: 0.75rem; cursor: pointer; border-bottom: 1px solid var(--basir-border);">';
      html += '<span style="margin-left: 0.5rem;">🕐</span> ' + escapeHtml(history[i]);
      html += '</div>';
    }
    
    suggestions.innerHTML = html;
    suggestions.style.display = 'block';
  }
  
  function showSearchSuggestions(query) {
    var suggestions = document.getElementById('search-suggestions');
    if (!suggestions || !query || query.length < 2) {
      if (suggestions) suggestions.style.display = 'none';
      return;
    }
    
    var html = '';
    var history = getSearchHistory();
    var matching = history.filter(function(h) {
      return h.toLowerCase().indexOf(query.toLowerCase()) > -1;
    });
    
    if (matching.length > 0) {
      html += '<div class="suggestions-header" style="padding: 0.5rem; font-size: 0.85rem; color: var(--basir-syr-umber); border-bottom: 1px solid var(--basir-border);">اقتراحات</div>';
      for (var i = 0; i < Math.min(matching.length, 5); i++) {
        html += '<div class="suggestion-item" data-kind="suggestion" data-value="' + escapeHtml(matching[i]) + '" style="padding: 0.75rem; cursor: pointer; border-bottom: 1px solid var(--basir-border);">';
        html += '<span style="margin-left: 0.5rem;">🔍</span> ' + escapeHtml(matching[i]);
        html += '</div>';
      }
    }
    
    // Autocomplete للمصادر
    if (availableSources.length > 0) {
      var sourceMatches = availableSources.filter(function(s) {
        return s.toLowerCase().indexOf(query.toLowerCase()) > -1;
      });
      if (sourceMatches.length > 0) {
        if (html) html += '<div class="suggestions-header" style="padding: 0.5rem; font-size: 0.85rem; color: var(--basir-syr-umber); border-bottom: 1px solid var(--basir-border); margin-top: 0.5rem;">المصادر</div>';
        for (var j = 0; j < Math.min(sourceMatches.length, 3); j++) {
          var srcVal = escapeHtml(sourceMatches[j]).replace(/"/g, '&quot;');
          html += '<div class="suggestion-item" data-kind="source" data-value="' + srcVal + '" style="padding: 0.75rem; cursor: pointer; border-bottom: 1px solid var(--basir-border);">';
          html += '<span style="margin-left: 0.5rem;">📰</span> ' + escapeHtml(sourceMatches[j]);
          html += '</div>';
        }
      }
    }
    
    if (html) {
      suggestions.innerHTML = html;
      suggestions.style.display = 'block';
    } else {
      suggestions.style.display = 'none';
    }
  }
  
  function renderQuickFilters() {
    var container = document.getElementById('quick-filters');
    if (!container) return;
    
    var html = '<div style="display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; width: 100%;">';
    html += '<span style="font-size: 0.85rem; color: var(--basir-syr-umber);">فلتر سريع:</span>';
    
    var yesterday = new Date();
    yesterday.setDate(yesterday.getDate() - 1);
    var yesterdayStr = yesterday.toISOString().split('T')[0];
    html += '<button type="button" class="btn btn-xs quick-filter-btn" data-date-from="' + yesterdayStr + '" style="font-size: 0.75rem; padding: 0.25rem 0.5rem;">آخر 24 ساعة</button>';
    
    var weekAgo = new Date();
    weekAgo.setDate(weekAgo.getDate() - 7);
    var weekAgoStr = weekAgo.toISOString().split('T')[0];
    html += '<button type="button" class="btn btn-xs quick-filter-btn" data-date-from="' + weekAgoStr + '" style="font-size: 0.75rem; padding: 0.25rem 0.5rem;">آخر 7 أيام</button>';
    
    var monthAgo = new Date();
    monthAgo.setDate(monthAgo.getDate() - 30);
    var monthAgoStr = monthAgo.toISOString().split('T')[0];
    html += '<button type="button" class="btn btn-xs quick-filter-btn" data-date-from="' + monthAgoStr + '" style="font-size: 0.75rem; padding: 0.25rem 0.5rem;">آخر 30 يوم</button>';
    
    html += '</div>';
    container.innerHTML = html;
  }

  function populateFilters() {
    Promise.all([
      window.apiRequest('/documents/stats').catch(function () { return null; }),
      window.apiRequest('/documents/categories').catch(function () { return { categories: [] }; })
    ]).then(function (res) {
      var stats = res[0];
      var catRes = res[1];
      var sources = (stats && stats.by_source) ? Object.keys(stats.by_source) : [];
      var cats = (catRes && catRes.categories) || [];
      
      // P3.6: حفظ المصادر المتاحة للـ Autocomplete
      availableSources = sources;

      if (docSource) {
        var sel = docSource;
        var v = sel.value;
        sel.innerHTML = '<option value="">كل المصادر</option>';
        for (var i = 0; i < sources.length; i++) {
          var o = document.createElement('option');
          o.value = sources[i];
          o.textContent = sources[i];
          sel.appendChild(o);
        }
        sel.value = v || '';
      }
      if (docCategory) {
        var sel2 = docCategory;
        var v2 = sel2.value;
        sel2.innerHTML = '<option value="">كل الفئات</option>';
        for (var j = 0; j < cats.length; j++) {
          var c = cats[j];
          var o2 = document.createElement('option');
          o2.value = c.code || '';
          o2.textContent = c.name || c.code || '';
          sel2.appendChild(o2);
        }
        sel2.value = v2 || '';
      }
      
      // P3.6: عرض Quick Filters
      renderQuickFilters();
    });
  }

  window.initDocumentsTab = function () {
    if (inited) return;
    inited = true;
    
    // P3.1: تحليل hash من URL أولاً (قبل loadPrefs)
    var hashApplied = parseHashParams();
    if (!hashApplied) {
      loadPrefs();
    }
    
    populateFilters();
    updateSavedViewsDropdown();  // P3.1: تحديث قائمة البحوث المحفوظة

    // Event Delegation: listener واحد لقائمة المستندات (بدل إنشاء listener لكل بطاقة عند كل render)
    if (listEl && !listEl.__delegationBound) {
      listEl.__delegationBound = true;
      listEl.addEventListener('click', function (e) {
        var card = e.target.closest ? e.target.closest('.document-card') : null;
        if (!card) return;
        var docId = card.getAttribute('data-id');
        if (docId) openDocumentModal(docId);
      });
    }

    if (docSearch) {
      // P3.6: Power Search UX - Recent searches + Autocomplete
      docSearch.addEventListener('input', function () { 
        search = (docSearch.value || '').trim();
        currentSearchTerm = search;  // للـ highlight
        showSearchSuggestions(search);
      });
      
      docSearch.addEventListener('focus', function() {
        if (!search) {
          showRecentSearches();
        } else {
          showSearchSuggestions(search);
        }
      });
      
      docSearch.addEventListener('blur', function() {
        // تأخير لإتاحة الوقت للنقر على الاقتراحات
        setTimeout(function() {
          var suggestions = document.getElementById('search-suggestions');
          if (suggestions) suggestions.style.display = 'none';
        }, 200);
      });
      
      docSearch.addEventListener('keydown', function(e) {
        // P3.6: Keyboard navigation في الاقتراحات
        var suggestions = document.getElementById('search-suggestions');
        if (suggestions && suggestions.style.display !== 'none') {
          var items = suggestions.querySelectorAll('.suggestion-item');
          var current = suggestions.querySelector('.suggestion-item.highlighted');
          var index = -1;
          
          if (current) {
            for (var i = 0; i < items.length; i++) {
              if (items[i] === current) {
                index = i;
                break;
              }
            }
          }
          
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (current) current.classList.remove('highlighted');
            index = (index + 1) % items.length;
            items[index].classList.add('highlighted');
            items[index].scrollIntoView({ block: 'nearest' });
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            if (current) current.classList.remove('highlighted');
            index = index <= 0 ? items.length - 1 : index - 1;
            items[index].classList.add('highlighted');
            items[index].scrollIntoView({ block: 'nearest' });
          } else if (e.key === 'Enter' && current) {
            e.preventDefault();
            current.click();
          }
        }
      });
      docSearch.addEventListener('keydown', function (e) { 
        if (e.key === 'Enter') { 
          e.preventDefault(); 
          offset = 0; 
          loadDocuments(); 
        }
        // Keyboard navigation (P2)
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          var cards = document.querySelectorAll('.document-card');
          if (cards.length === 0) return;
          
          var currentIndex = -1;
          for (var i = 0; i < cards.length; i++) {
            if (cards[i].classList.contains('keyboard-focused')) {
              currentIndex = i;
              cards[i].classList.remove('keyboard-focused');
              break;
            }
          }
          
          if (e.key === 'ArrowDown') {
            currentIndex = (currentIndex + 1) % cards.length;
          } else {
            currentIndex = currentIndex <= 0 ? cards.length - 1 : currentIndex - 1;
          }
          
          cards[currentIndex].classList.add('keyboard-focused');
          cards[currentIndex].scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      });
    }
    
    // Keyboard navigation: Enter لفتح المستند المحدد
    document.addEventListener('keydown', function(e) {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
      
      if (e.key === 'Enter') {
        var focused = document.querySelector('.document-card.keyboard-focused');
        if (focused) {
          var docId = focused.getAttribute('data-id');
          if (docId) {
            openDocumentModal(docId);
          }
        }
      }
    });
    if (docSearchBtn) docSearchBtn.addEventListener('click', function () { offset = 0; loadDocuments(); });
    if (docRefresh) docRefresh.addEventListener('click', fetchNews);
    if (docSource) docSource.addEventListener('change', function () { source = docSource.value || ''; offset = 0; });
    if (docCategory) docCategory.addEventListener('change', function () { category = docCategory.value || ''; offset = 0; });
    var docLanguage = document.getElementById('doc-language');
    if (docLanguage) docLanguage.addEventListener('change', function () { language = docLanguage.value || ''; offset = 0; loadDocuments(); });
    var docSort = document.getElementById('doc-sort');
    if (docSort) docSort.addEventListener('change', function () { offset = 0; loadDocuments(); });
    if (docDateFrom) docDateFrom.addEventListener('change', function () { dateFrom = docDateFrom.value || ''; offset = 0; });
    if (docDateTo) docDateTo.addEventListener('change', function () { dateTo = docDateTo.value || ''; offset = 0; });
    
    // P3.1: Saved Searches + Deep Link
    var saveViewBtn = document.getElementById('doc-save-view');
    var loadViewSelect = document.getElementById('doc-load-view');
    var deleteViewBtn = document.getElementById('doc-delete-view');
    var copyLinkBtn = document.getElementById('doc-copy-link');
    
    if (saveViewBtn) {
      saveViewBtn.addEventListener('click', function() {
        applyFiltersFromDom();
        saveCurrentView();
      });
    }
    
    if (loadViewSelect) {
      loadViewSelect.addEventListener('change', function() {
        var viewName = loadViewSelect.value;
        if (viewName) {
          loadSavedView(viewName);
        }
      });
    }
    
    // P3.1: زر نسخ رابط البحث
    if (copyLinkBtn) {
      copyLinkBtn.addEventListener('click', copySearchLink);
    }
    
    if (deleteViewBtn) {
      deleteViewBtn.addEventListener('click', function() {
        var viewName = loadViewSelect ? loadViewSelect.value : '';
        if (viewName) {
          deleteSavedView(viewName);
        } else {
          if (window.showToast) window.showToast('يرجى اختيار بحث محفوظ للحذف', 'warning');
        }
      });
    }
    
    // تحديث dropdown عند التهيئة
    updateSavedViewsDropdown();
    
    // P3.3: Compare Mode - زر المقارنة
    var compareBtn = document.getElementById('doc-compare-btn');
    if (compareBtn) {
      compareBtn.addEventListener('click', function() {
        if (window.openCompareModal) window.openCompareModal();
      });
    }
    
    // P3.3: زر إلغاء تحديد المستندات
    var clearBtn = document.getElementById('doc-compare-clear-btn');
    if (clearBtn) {
      clearBtn.addEventListener('click', function() {
        if (window.clearCompareSelection) window.clearCompareSelection();
      });
    }
    
    // P3.3: تحديث زر المقارنة عند تغيير القائمة
    if (window.updateCompareButton) {
      window.updateCompareButton();
    }
    
    // P3.6: عرض Quick Filters عند التهيئة
    renderQuickFilters();

    // P3.6: Power Search UX - Event Delegation (avoid inline onclick + keep state variables inside module)
    var suggestionsEl = document.getElementById('search-suggestions');
    if (suggestionsEl && !suggestionsEl.__delegationBound) {
      suggestionsEl.__delegationBound = true;
      suggestionsEl.addEventListener('click', function (e) {
        var item = e.target && e.target.closest ? e.target.closest('.suggestion-item') : null;
        if (!item) return;

        var value = item.getAttribute('data-value') || '';
        if (!value) return;

        var kind = item.getAttribute('data-kind');
        if (kind === 'source') {
          if (docSource) docSource.value = value;
          source = value;
          offset = 0;
          loadDocuments();
        } else {
          if (docSearch) {
            docSearch.value = value;
            docSearch.focus();
          }
          search = (value || '').trim();
          currentSearchTerm = search;
          offset = 0;
          addToSearchHistory(search);
          loadDocuments();
        }
        suggestionsEl.style.display = 'none';
      });
    }

    var quickFiltersEl = document.getElementById('quick-filters');
    if (quickFiltersEl && !quickFiltersEl.__delegationBound) {
      quickFiltersEl.__delegationBound = true;
      quickFiltersEl.addEventListener('click', function (e) {
        var btn = e.target && e.target.closest ? e.target.closest('.quick-filter-btn') : null;
        if (!btn) return;

        var df = btn.getAttribute('data-date-from') || '';
        if (!df) return;

        if (docDateFrom) docDateFrom.value = df;
        dateFrom = df;
        offset = 0;
        loadDocuments();
      });
    }

    // P3.2: Bulk Actions Event Listeners
    var bulkBar = document.getElementById('bulk-actions-bar');
    var bulkSelectAll = document.getElementById('bulk-select-all');
    var bulkClear = document.getElementById('bulk-clear');
    var bulkSummarizeBtn = document.getElementById('bulk-summarize');
    var bulkExportBtn = document.getElementById('bulk-export');
    var bulkTagBtn = document.getElementById('bulk-tag');
    var bulkCopyLinksBtn = document.getElementById('bulk-copy-links');
    
    if (bulkSelectAll) {
      bulkSelectAll.addEventListener('click', selectAll);
    }
    if (bulkClear) {
      bulkClear.addEventListener('click', clearSelection);
    }
    if (bulkSummarizeBtn) {
      bulkSummarizeBtn.addEventListener('click', bulkSummarize);
    }
    if (bulkExportBtn) {
      bulkExportBtn.addEventListener('click', bulkExport);
    }
    if (bulkTagBtn) {
      bulkTagBtn.addEventListener('click', bulkTag);
    }
    if (bulkCopyLinksBtn) {
      bulkCopyLinksBtn.addEventListener('click', bulkCopyLinks);
    }
  };
  
  // جعل openDocumentModal متاحة عالمياً للاستخدام من events.js و map.js
  window.openDocumentModal = openDocumentModal;
})();

