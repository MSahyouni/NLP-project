/**
 * Basir-OSINT — Document Compare Mode
 * P3.3: مقارنة مستندين جنبًا إلى جنب
 */
(function () {
  'use strict';

  var compareDocuments = [];  // المستندات المحددة للمقارنة (حد أقصى 2)
  window.compareDocuments = compareDocuments; // share reference with other modules
  var compareModal = null;

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }

  /**
   * P3.3: إضافة مستند للمقارنة
   */
  window.addToCompare = function(docId) {
    if (compareDocuments.length >= 2) {
      if (window.showToast) window.showToast('يمكن مقارنة مستندين فقط', 'warning');
      return;
    }
    
    if (compareDocuments.indexOf(docId) === -1) {
      compareDocuments.push(docId);
      updateCompareButton();
      if (window.showToast) window.showToast('تمت إضافة المستند للمقارنة', 'success');
    } else {
      if (window.showToast) window.showToast('المستند موجود بالفعل', 'info');
    }
  };

  /**
   * P3.3: إزالة مستند من المقارنة
   */
  window.removeFromCompare = function(docId) {
    var index = compareDocuments.indexOf(docId);
    if (index > -1) {
      compareDocuments.splice(index, 1);
      updateCompareButton();
    }
  };

  /**
   * P3.3: إلغاء تحديد جميع المستندات للمقارنة
   */
  window.clearCompareSelection = function() {
    compareDocuments.length = 0; // Clear array
    updateCompareButton();
    // إعادة تحميل المستندات لتحديث حالة الأزرار
    if (window.loadDocuments) window.loadDocuments();
    if (window.showToast) window.showToast('تم إلغاء تحديد جميع المستندات', 'info');
  };

  /**
   * P3.3: تحديث زر المقارنة
   */
  function updateCompareButton() {
    var compareBtn = document.getElementById('doc-compare-btn');
    var clearBtn = document.getElementById('doc-compare-clear-btn');
    if (!compareBtn) return;
    
    if (compareDocuments.length === 2) {
      compareBtn.style.display = 'inline-block';
      compareBtn.disabled = false;
      compareBtn.textContent = '🔍 قارن (' + compareDocuments.length + ')';
      if (clearBtn) clearBtn.style.display = 'inline-block';
    } else if (compareDocuments.length === 1) {
      compareBtn.style.display = 'inline-block';
      compareBtn.disabled = true;
      compareBtn.textContent = '🔍 قارن (اختر مستند آخر)';
      if (clearBtn) clearBtn.style.display = 'inline-block';
    } else {
      compareBtn.style.display = 'none';
      if (clearBtn) clearBtn.style.display = 'none';
    }
  }

  /**
   * P3.3: استخراج الكلمات المشتركة بين نصين
   */
  function findCommonWords(text1, text2) {
    if (!text1 || !text2) return new Set();
    
    // تنظيف النصوص واستخراج الكلمات
    var words1 = text1.toLowerCase()
      .replace(/[^\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFFa-z0-9\s]/g, ' ')
      .split(/\s+/)
      .filter(function(w) { return w.length > 2; });
    
    var words2 = text2.toLowerCase()
      .replace(/[^\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFFa-z0-9\s]/g, ' ')
      .split(/\s+/)
      .filter(function(w) { return w.length > 2; });
    
    // إيجاد الكلمات المشتركة
    var common = new Set();
    var words2Set = new Set(words2);
    
    for (var i = 0; i < words1.length; i++) {
      if (words2Set.has(words1[i])) {
        common.add(words1[i]);
      }
    }
    
    return common;
  }

  /**
   * P3.3: Highlight الكلمات المشتركة في النص
   */
  function highlightCommonWords(text, commonWords) {
    if (!text || commonWords.size === 0) return escapeHtml(text);
    
    var escaped = escapeHtml(text);
    var words = Array.from(commonWords);
    
    // ترتيب الكلمات من الأطول للأقصر لتجنب مشاكل الـ overlapping
    words.sort(function(a, b) { return b.length - a.length; });
    
    for (var i = 0; i < words.length; i++) {
      var word = words[i];
      var regex = new RegExp('\\b' + escapeRegex(word) + '\\b', 'gi');
      escaped = escaped.replace(regex, '<mark class="common-word">$&</mark>');
    }
    
    return escaped;
  }

  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  /**
   * P3.3: فتح modal المقارنة
   */
  window.openCompareModal = function() {
    if (compareDocuments.length !== 2) {
      if (window.showToast) window.showToast('يرجى اختيار مستندين للمقارنة', 'warning');
      return;
    }

    if (!compareModal) {
      createCompareModal();
    }

    var modal = document.getElementById('compare-modal');
    if (!modal) return;

    modal.classList.add('open');
    
    // جلب تفاصيل المستندين
    Promise.all([
      window.apiRequest('/documents/' + compareDocuments[0]),
      window.apiRequest('/documents/' + compareDocuments[1])
    ]).then(function(results) {
      var doc1 = results[0];
      var doc2 = results[1];
      
      renderCompare(doc1, doc2);
    }).catch(function(err) {
      console.error('فشل جلب المستندات للمقارنة:', err);
      if (window.showToast) window.showToast('فشل تحميل المستندات', 'error');
    });
  };

  /**
   * P3.3: إنشاء modal المقارنة
   */
  function createCompareModal() {
    var modal = document.createElement('div');
    modal.id = 'compare-modal';
    modal.className = 'compare-modal';
    modal.innerHTML = `
      <div class="compare-modal-content">
        <div class="compare-modal-header">
          <h3>مقارنة المستندات</h3>
          <button type="button" class="compare-modal-close" id="compare-modal-close">×</button>
        </div>
        <div class="compare-modal-body" id="compare-modal-body">
          <div class="compare-loading">جاري التحميل...</div>
        </div>
      </div>
    `;
    
    document.body.appendChild(modal);
    compareModal = modal;
    
    // Event listeners
    var closeBtn = document.getElementById('compare-modal-close');
    if (closeBtn) {
      closeBtn.onclick = closeCompareModal;
    }
    
    modal.onclick = function(e) {
      if (e.target === modal) closeCompareModal();
    };
    
    document.addEventListener('keydown', function(e) {
      if (e.key === 'Escape' && modal.classList.contains('open')) {
        closeCompareModal();
      }
    });
  }

  /**
   * P3.3: إغلاق modal المقارنة
   */
  function closeCompareModal() {
    var modal = document.getElementById('compare-modal');
    if (modal) {
      modal.classList.remove('open');
    }
  }

  /**
   * P3.3: عرض المقارنة
   */
  function renderCompare(doc1, doc2) {
    var body = document.getElementById('compare-modal-body');
    if (!body) return;
    
    // إيجاد الكلمات المشتركة
    var content1 = doc1.content || doc1.content_preview || '';
    var content2 = doc2.content || doc2.content_preview || '';
    var commonWords = findCommonWords(content1, content2);
    
    // Highlight الكلمات المشتركة
    var highlighted1 = highlightCommonWords(content1, commonWords);
    var highlighted2 = highlightCommonWords(content2, commonWords);
    
    var html = '<div class="compare-split-view">';
    
    // المستند الأول
    html += '<div class="compare-doc compare-doc-left">';
    html += '<div class="compare-doc-header">';
    html += '<h4>' + escapeHtml(doc1.title || '—') + '</h4>';
    html += '<div class="compare-doc-meta">';
    html += '<span>📰 ' + escapeHtml(doc1.source || '—') + '</span>';
    html += '<span>📅 ' + (doc1.published_at ? new Date(doc1.published_at).toLocaleDateString('ar-EG') : '—') + '</span>';
    if (doc1.source_url && isSafeUrl(doc1.source_url)) {
      html += '<a href="' + escapeHtml(doc1.source_url) + '" target="_blank" rel="noopener noreferrer">🔗 رابط</a>';
    }
    html += '</div>';
    html += '</div>';
    html += '<div class="compare-doc-content">' + highlighted1 + '</div>';
    html += '</div>';
    
    // المستند الثاني
    html += '<div class="compare-doc compare-doc-right">';
    html += '<div class="compare-doc-header">';
    html += '<h4>' + escapeHtml(doc2.title || '—') + '</h4>';
    html += '<div class="compare-doc-meta">';
    html += '<span>📰 ' + escapeHtml(doc2.source || '—') + '</span>';
    html += '<span>📅 ' + (doc2.published_at ? new Date(doc2.published_at).toLocaleDateString('ar-EG') : '—') + '</span>';
    if (doc2.source_url && isSafeUrl(doc2.source_url)) {
      html += '<a href="' + escapeHtml(doc2.source_url) + '" target="_blank" rel="noopener noreferrer">🔗 رابط</a>';
    }
    html += '</div>';
    html += '</div>';
    html += '<div class="compare-doc-content">' + highlighted2 + '</div>';
    html += '</div>';
    
    html += '</div>';
    
    // معلومات إحصائية
    html += '<div class="compare-stats">';
    html += '<div class="compare-stat">';
    html += '<strong>الكلمات المشتركة:</strong> ' + commonWords.size;
    html += '</div>';
    html += '<div class="compare-stat">';
    html += '<strong>المستند 1:</strong> ' + (doc1.word_count || 0) + ' كلمة';
    html += '</div>';
    html += '<div class="compare-stat">';
    html += '<strong>المستند 2:</strong> ' + (doc2.word_count || 0) + ' كلمة';
    html += '</div>';
    html += '</div>';
    
    body.innerHTML = html;
  }

  function isSafeUrl(url) {
    if (!url || typeof url !== 'string') return false;
    try {
      var u = new URL(url);
      return u.protocol === 'http:' || u.protocol === 'https:';
    } catch (e) {
      return false;
    }
  }

  // جعل الدوال متاحة عالمياً
  window.updateCompareButton = updateCompareButton;
  window.closeCompareModal = closeCompareModal;
})();
