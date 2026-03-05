/**
 * Basir-OSINT — اختصارات لوحة المفاتيح
 * Keyboard-first UX
 */
(function () {
  'use strict';

  var inited = false;

  function initShortcuts() {
    if (inited) return;
    inited = true;

    // / للبحث
    document.addEventListener('keydown', function (e) {
      // تجاهل إذا كان المستخدم يكتب في input/textarea
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) {
        return;
      }

      // ? نافذة المساعدة (اختصارات) — مفتاح ? أو Shift+/
      if (e.key === '?' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        if (window.showShortcutsHelp) window.showShortcutsHelp();
        return;
      }

      // / للبحث
      if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        e.preventDefault();
        var searchInput = document.querySelector('#doc-search, #event-search, input[type="search"]');
        if (searchInput) {
          searchInput.focus();
          searchInput.select();
        }
      }

      // g d → Documents
      if (e.key === 'd' && (e.ctrlKey || e.metaKey) && !e.altKey) {
        e.preventDefault();
        if (window.showTab) window.showTab('documents');
      }

      // g a → Alerts
      if (e.key === 'a' && (e.ctrlKey || e.metaKey) && !e.altKey) {
        e.preventDefault();
        if (window.showTab) window.showTab('alerts');
      }

      // g h → Dashboard (Home)
      if (e.key === 'h' && (e.ctrlKey || e.metaKey) && !e.altKey) {
        e.preventDefault();
        if (window.showTab) window.showTab('dashboard');
      }

      // J/K للتنقل في القوائم (Vim-style)
      if ((e.key === 'j' || e.key === 'k') && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
        var currentTab = window.getCurrentTab ? window.getCurrentTab() : null;
        if (currentTab === 'alerts' || currentTab === 'events' || currentTab === 'documents') {
          e.preventDefault();
          var listItems = document.querySelectorAll('.alert-card, .event-card, .document-card');
          if (listItems.length === 0) return;
          
          var currentIndex = -1;
          for (var i = 0; i < listItems.length; i++) {
            if (listItems[i].classList.contains('keyboard-focused')) {
              currentIndex = i;
              listItems[i].classList.remove('keyboard-focused');
              break;
            }
          }
          
          if (e.key === 'j') {
            // التالي
            currentIndex = (currentIndex + 1) % listItems.length;
          } else {
            // السابق
            currentIndex = currentIndex <= 0 ? listItems.length - 1 : currentIndex - 1;
          }
          
          listItems[currentIndex].classList.add('keyboard-focused');
          listItems[currentIndex].scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }
      
      // Enter → فتح العنصر المحدد
      if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var focused = document.querySelector('.keyboard-focused');
        if (focused) {
          e.preventDefault();
          var card = focused.closest('.alert-card, .event-card, .document-card');
          if (card) {
            var alertId = card.getAttribute('data-alert-id') || card.getAttribute('data-id');
            var eventId = card.getAttribute('data-id');
            var docId = card.getAttribute('data-id');
            
            if (alertId && window.showTraceability) {
              window.showTraceability('alert', alertId);
            } else if (eventId && window.showEventModal) {
              window.showEventModal(null, { id: eventId });
            } else if (docId && window.openDocumentModal) {
              window.openDocumentModal(docId);
            }
          }
        }
      }
      
      // A/R في AI Review (Approve/Reject)
      if ((e.key === 'a' || e.key === 'r') && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var currentTab = window.getCurrentTab ? window.getCurrentTab() : null;
        if (currentTab === 'ai-review') {
          e.preventDefault();
          var focused = document.querySelector('.ai-review-item.keyboard-focused');
          if (focused) {
            var outputId = focused.getAttribute('data-output-id');
            if (outputId) {
              if (e.key === 'a') {
                // Approve
                if (window.aiReview && window.aiReview.showReviewForm) {
                  window.aiReview.showReviewForm(outputId);
                  // تعبئة تلقائية
                  setTimeout(function() {
                    var qualitySelect = document.getElementById('review-quality-score');
                    var accurateCheck = document.getElementById('review-is-accurate');
                    var completeCheck = document.getElementById('review-is-complete');
                    var relevantCheck = document.getElementById('review-is-relevant');
                    if (qualitySelect) qualitySelect.value = '5';
                    if (accurateCheck) accurateCheck.checked = true;
                    if (completeCheck) completeCheck.checked = true;
                    if (relevantCheck) relevantCheck.checked = true;
                  }, 100);
                }
              } else {
                // Reject
                if (window.aiReview && window.aiReview.showReviewForm) {
                  window.aiReview.showReviewForm(outputId);
                  setTimeout(function() {
                    var qualitySelect = document.getElementById('review-quality-score');
                    if (qualitySelect) qualitySelect.value = '1';
                  }, 100);
                }
              }
            }
          }
        }
      }
      
      // Esc → إغلاق Modal أو مسح البحث
      if (e.key === 'Escape') {
        var modal = document.querySelector('.document-modal.open, .login-modal.open, .modal[style*="flex"]');
        if (modal) {
          if (modal.classList.contains('document-modal')) {
            if (window.closeDocumentModal) window.closeDocumentModal();
          } else if (modal.classList.contains('login-modal')) {
            modal.classList.remove('open');
          } else {
            // إغلاق أي modal آخر
            modal.style.display = 'none';
            if (modal.id === 'traceability-modal' && window.closeTraceabilityModal) {
              window.closeTraceabilityModal();
            } else if (modal.id === 'annotation-form-modal' && window.closeAnnotationForm) {
              window.closeAnnotationForm();
            }
          }
        } else {
          // مسح البحث
          var searchInput = document.querySelector('#doc-search:focus, #event-search:focus, input[type="search"]:focus');
          if (searchInput) {
            searchInput.value = '';
            searchInput.blur();
            // إعادة تحميل البيانات
            var currentTab = window.getCurrentTab ? window.getCurrentTab() : null;
            if (currentTab && window.loadTabData) {
              window.clearTabCache(currentTab);
              window.loadTabData(currentTab, { forceRefresh: true });
            }
          }
        }
      }
    });
  }

  window.showShortcutsHelp = function () {
    var modal = document.getElementById('shortcuts-help-modal');
    if (modal) {
      modal.style.display = 'flex';
      return;
    }
    modal = document.createElement('div');
    modal.id = 'shortcuts-help-modal';
    modal.className = 'modal';
    modal.style.display = 'flex';
    modal.setAttribute('aria-label', 'اختصارات لوحة المفاتيح');
    var rows = [
      { keys: '?', desc: 'فتح هذه النافذة' },
      { keys: '/', desc: 'التركيز على البحث' },
      { keys: 'Ctrl+G ثم D', desc: 'الانتقال إلى المستندات' },
      { keys: 'Ctrl+G ثم A', desc: 'الانتقال إلى التنبيهات' },
      { keys: 'Ctrl+G ثم H', desc: 'الانتقال إلى لوحة التحكم' },
      { keys: 'J / K', desc: 'التنقل في القائمة (التالي / السابق)' },
      { keys: 'Enter', desc: 'فتح العنصر المحدد' },
      { keys: 'A / R (في مراجعة AI)', desc: 'موافقة / رفض' },
      { keys: 'Escape', desc: 'إغلاق النافذة أو مسح البحث' },
    ];
    var html = '<div class="modal-content" style="max-width: 420px;">';
    html += '<div class="modal-header"><h3>⌨️ اختصارات لوحة المفاتيح</h3>';
    html += '<button type="button" class="modal-close" onclick="document.getElementById(\'shortcuts-help-modal\').style.display=\'none\'">×</button></div>';
    html += '<div class="modal-body"><table style="width:100%; border-collapse:collapse;">';
    for (var i = 0; i < rows.length; i++) {
      html += '<tr><td style="padding:0.35rem 0.5rem; font-family:monospace; color:var(--accent);">' + rows[i].keys + '</td>';
      html += '<td style="padding:0.35rem 0.5rem; color:var(--text-secondary);">' + rows[i].desc + '</td></tr>';
    }
    html += '</table></div></div>';
    modal.innerHTML = html;
    modal.addEventListener('click', function (ev) {
      if (ev.target === modal) modal.style.display = 'none';
    });
    document.body.appendChild(modal);
  };

  window.initShortcuts = initShortcuts;
  
  // تهيئة تلقائية عند تحميل الصفحة
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initShortcuts);
  } else {
    initShortcuts();
  }

  // ربط زر المساعدة
  document.addEventListener('DOMContentLoaded', function () {
    var btn = document.getElementById('btn-shortcuts-help');
    if (btn) btn.addEventListener('click', function () { if (window.showShortcutsHelp) window.showShortcutsHelp(); });
  });
})();
