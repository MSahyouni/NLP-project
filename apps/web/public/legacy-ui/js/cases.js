/**
 * Case Builder - ملفات استخبارات
 * جمع Events/Alerts/AI outputs/Notes في ملف واحد
 */
(function () {
  'use strict';

  var CASES_KEY = 'basir_cases';
  
  window.getCases = function () {
    try {
      var saved = localStorage.getItem(CASES_KEY);
      return saved ? JSON.parse(saved) : {};
    } catch (e) {
      return {};
    }
  };
  
  function getCases() {
    return window.getCases();
  }
  
  function saveCases(cases) {
    try {
      localStorage.setItem(CASES_KEY, JSON.stringify(cases));
    } catch (e) {
      console.error('Failed to save cases:', e);
    }
  }
  
  /**
   * إنشاء Case جديد
   */
  window.createCase = function (title, description) {
    var caseId = 'case_' + Date.now();
    var cases = getCases();
    
    cases[caseId] = {
      id: caseId,
      title: title || 'Case ' + new Date().toLocaleDateString('ar-SA'),
      description: description || '',
      events: [],
      alerts: [],
      ai_outputs: [],
      documents: [],
      notes: [],
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    };
    
    saveCases(cases);
    if (window.showToast) window.showToast('تم إنشاء Case بنجاح', 'success');
    return caseId;
  };
  
  /**
   * إضافة عنصر إلى Case
   */
  window.addToCase = function (caseId, type, itemId, itemData) {
    var cases = getCases();
    if (!cases[caseId]) {
      if (window.showToast) window.showToast('Case غير موجود', 'error');
      return false;
    }
    
    var caseObj = cases[caseId];
    var exists = false;
    
    if (type === 'event') {
      exists = caseObj.events.some(function(e) { return e.id === itemId; });
      if (!exists) {
        caseObj.events.push({
          id: itemId,
          title: itemData.title || 'Event',
          added_at: new Date().toISOString()
        });
      }
    } else if (type === 'alert') {
      exists = caseObj.alerts.some(function(a) { return a.id === itemId; });
      if (!exists) {
        caseObj.alerts.push({
          id: itemId,
          message: itemData.message || 'Alert',
          added_at: new Date().toISOString()
        });
      }
    } else if (type === 'ai_output') {
      exists = caseObj.ai_outputs.some(function(o) { return o.id === itemId; });
      if (!exists) {
        caseObj.ai_outputs.push({
          id: itemId,
          task: itemData.task || 'AI Task',
          added_at: new Date().toISOString()
        });
      }
    } else if (type === 'document') {
      if (!caseObj.documents) caseObj.documents = [];
      exists = caseObj.documents.some(function(d) { return d.id === itemId; });
      if (!exists) {
        caseObj.documents.push({
          id: itemId,
          title: (itemData && itemData.title) || 'Document',
          added_at: new Date().toISOString()
        });
      }
    } else if (type === 'note') {
      // Allow attaching a deep-link target to notes (document/event/source)
      var objType = itemData && itemData.object_type ? String(itemData.object_type) : null;
      var objId = itemData && itemData.object_id ? String(itemData.object_id) : null;
      var meta = (itemData && itemData.meta && typeof itemData.meta === 'object') ? itemData.meta : null;
      caseObj.notes.push({
        id: 'note_' + Date.now(),
        text: itemData.text || '',
        created_at: new Date().toISOString(),
        object_type: objType,
        object_id: objId,
        meta: meta
      });
    }
    
    caseObj.updated_at = new Date().toISOString();
    saveCases(cases);
    
    if (!exists || type === 'note') {
      if (window.showToast) window.showToast('تمت الإضافة إلى Case', 'success');
    } else {
      if (window.showToast) window.showToast('العنصر موجود بالفعل في Case', 'warning');
    }
    
    return true;
  };
  
  /**
   * عرض Case
   */
  window.showCase = function (caseId) {
    var cases = getCases();
    var caseObj = cases[caseId];
    if (!caseObj) {
      if (window.showToast) window.showToast('Case غير موجود', 'error');
      return;
    }
    
    var modal = document.createElement('div');
    modal.className = 'modal';
    modal.id = 'case-modal';
    modal.style.display = 'flex';
    
    var html = '<div class="modal-content modal-large">';
    html += '<div class="modal-header">';
    html += '<h3>🗂️ ' + escapeHtml(caseObj.title) + '</h3>';
    html += '<button type="button" class="modal-close" onclick="closeCaseModal()">×</button>';
    html += '</div>';
    html += '<div class="modal-body">';
    
    if (caseObj.description) {
      html += '<div style="margin-bottom: 1.5rem; padding: 1rem; background: var(--bg-secondary); border-radius: 4px;">';
      html += '<p>' + escapeHtml(caseObj.description) + '</p>';
      html += '</div>';
    }
    
    // Events
    html += '<div class="case-section">';
    html += '<h4>📊 الأحداث (' + caseObj.events.length + ')</h4>';
    if (caseObj.events.length > 0) {
      html += '<div class="case-items">';
      caseObj.events.forEach(function(event) {
        html += '<div class="case-item">';
        html += '<strong>' + escapeHtml(event.title || 'Event') + '</strong>';
        html += '<button type="button" class="btn btn-sm" onclick="window.showEventModal && window.showEventModal(null, {id: \'' + event.id + '\'})">عرض</button>';
        html += '</div>';
      });
      html += '</div>';
    } else {
      html += '<p class="empty-state">لا توجد أحداث</p>';
    }
    html += '</div>';
    
    // Alerts
    html += '<div class="case-section">';
    html += '<h4>⚠️ التنبيهات (' + caseObj.alerts.length + ')</h4>';
    if (caseObj.alerts.length > 0) {
      html += '<div class="case-items">';
      caseObj.alerts.forEach(function(alert) {
        html += '<div class="case-item">';
        html += '<span>' + escapeHtml(alert.message || 'Alert') + '</span>';
        html += '</div>';
      });
      html += '</div>';
    } else {
      html += '<p class="empty-state">لا توجد تنبيهات</p>';
    }
    html += '</div>';
    
    // AI Outputs
    html += '<div class="case-section">';
    html += '<h4>🤖 AI Outputs (' + caseObj.ai_outputs.length + ')</h4>';
    if (caseObj.ai_outputs.length > 0) {
      html += '<div class="case-items">';
      caseObj.ai_outputs.forEach(function(output) {
        html += '<div class="case-item">';
        html += '<span>' + escapeHtml(output.task || 'AI Task') + '</span>';
        html += '</div>';
      });
      html += '</div>';
    } else {
      html += '<p class="empty-state">لا توجد AI Outputs</p>';
    }
    html += '</div>';
    
    // Notes
    html += '<div class="case-section">';
    html += '<h4>📌 ملاحظات (' + caseObj.notes.length + ')</h4>';
    html += '<div class="case-notes">';
    caseObj.notes.forEach(function(note) {
      var objType = note.object_type || '';
      var objId = note.object_id || '';
      var noteId = note.id || '';
      var hasFlag = !!note.flag_id;
      // Backward-compatible parsing from note text (legacy notes)
      if (!objType || !objId) {
        try {
          var t = String(note.text || '');
          // patterns like: document=<id>  event=<id>  source=<id>
          var m = t.match(/\b(document|event|source)\s*=\s*([A-Za-z0-9\-_:.]+)/i);
          if (m && m[1] && m[2]) {
            objType = String(m[1]).toLowerCase();
            objId = String(m[2]);
          } else {
            // patterns like: document_id=<id>
            var m2 = t.match(/\b(document_id|event_id|source_id)\s*=\s*([A-Za-z0-9\-_:.]+)/i);
            if (m2 && m2[1] && m2[2]) {
              objType = String(m2[1]).toLowerCase().replace('_id', '');
              objId = String(m2[2]);
            }
          }
        } catch (e) {}
      }
      html += '<div class="case-note">';
      html += '<div style="display:flex; justify-content: space-between; gap: 0.75rem; align-items: flex-start; flex-wrap: wrap;">';
      html += '<div style="flex: 1; min-width: 240px;">';
      html += '<p style="margin: 0 0 0.25rem 0;">' + escapeHtml(note.text) + '</p>';
      html += '<span style="font-size: 0.75rem; color: var(--text-muted);">' + 
        new Date(note.created_at).toLocaleString('ar-SA') + 
      '</span>';
      html += '</div>';
      if (objType && objId) {
        html += '<div style="display:flex; gap: 0.5rem; align-items:center;">';
        html += '<button type="button" class="btn btn-sm" data-open-note-target="1" data-obj-type="' + escapeHtml(objType) + '" data-obj-id="' + escapeHtml(objId) + '">فتح</button>';
        if (objType === 'document') {
          if (hasFlag) {
            html += '<span class="badge badge-success" style="margin-inline-start: 0.25rem;">Flag ✓</span>';
          } else {
            html += '<div style="display:flex; gap: 0.35rem; align-items:center; flex-wrap: wrap;">';
            html += '<select class="filter-select" data-flag-type style="min-width: 120px;">';
            html += '<option value="propaganda">propaganda</option>';
            html += '<option value="deception">deception</option>';
            html += '<option value="misinfo">misinfo</option>';
            html += '<option value="narrative">narrative</option>';
            html += '<option value="other" selected>other</option>';
            html += '</select>';
            html += '<select class="filter-select" data-flag-severity style="min-width: 80px;">';
            html += '<option value="1">1</option>';
            html += '<option value="2">2</option>';
            html += '<option value="3" selected>3</option>';
            html += '<option value="4">4</option>';
            html += '<option value="5">5</option>';
            html += '</select>';
            html += '<button type="button" class="btn btn-sm btn-primary" data-note-to-flag="1" data-case-id="' + escapeHtml(caseId) + '" data-note-id="' + escapeHtml(noteId) + '">حوّل إلى Flag</button>';
            html += '</div>';
          }
        }
        html += '</div>';
      }
      html += '</div>';
      html += '</div>';
    });
    html += '</div>';
    html += '<button type="button" class="btn btn-sm btn-primary" onclick="addNoteToCase(\'' + caseId + '\')">+ إضافة ملاحظة</button>';
    html += '</div>';
    
    html += '</div></div>';
    modal.innerHTML = html;
    document.body.appendChild(modal);
    
    // إغلاق عند النقر خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeCaseModal();
      }
    });

    // Delegation for note deep-links + convert to flag
    modal.addEventListener('click', function (e) {
      var btnFlag = e.target.closest('[data-note-to-flag]');
      if (btnFlag) {
        if (!window.apiRequest) {
          if (window.showToast) window.showToast('apiRequest غير متاح', 'error');
          return;
        }
        var cId = btnFlag.getAttribute('data-case-id') || '';
        var nId = btnFlag.getAttribute('data-note-id') || '';
        if (!cId || !nId) return;

        // Read inline form values (no prompts)
        var noteEl = btnFlag.closest('.case-note');
        var flagType = 'other';
        var sev = 3;
        try {
          var ftEl = noteEl ? noteEl.querySelector('[data-flag-type]') : null;
          var fsEl = noteEl ? noteEl.querySelector('[data-flag-severity]') : null;
          if (ftEl && ftEl.value) flagType = String(ftEl.value).trim() || 'other';
          if (fsEl && fsEl.value) {
            var sev2 = parseInt(fsEl.value, 10);
            if (sev2 >= 1 && sev2 <= 5) sev = sev2;
          }
        } catch (e0) {}

        // Load current note from storage
        var casesNow = getCases();
        var c = casesNow[cId];
        if (!c || !c.notes) return;
        var noteObj = null;
        for (var i = 0; i < c.notes.length; i++) {
          if (c.notes[i] && c.notes[i].id === nId) { noteObj = c.notes[i]; break; }
        }
        if (!noteObj) return;

        var objType2 = noteObj.object_type || 'document';
        var objId2 = noteObj.object_id || '';
        if (objType2 !== 'document' || !objId2) {
          if (window.showToast) window.showToast('الملاحظة غير مرتبطة بمستند', 'warning');
          return;
        }

        var body = {
          object_type: 'document',
          object_id: objId2,
          flag_type: flagType,
          severity: sev,
          rationale_text: noteObj.text || '',
          evidence_json: {
            source: 'case_note',
            case_id: cId,
            note_id: nId,
            meta: (noteObj.meta && typeof noteObj.meta === 'object') ? noteObj.meta : {}
          }
        };

        btnFlag.disabled = true;
        var oldText = btnFlag.textContent;
        btnFlag.textContent = '⏳...';
        window.apiRequest('/api/flags', { method: 'POST', body: body })
          .then(function (res) {
            var flagId = res && res.id ? String(res.id) : null;
            // Persist link to flag in case note
            try {
              var cases2 = getCases();
              var c2 = cases2[cId];
              if (c2 && c2.notes) {
                for (var j = 0; j < c2.notes.length; j++) {
                  if (c2.notes[j] && c2.notes[j].id === nId) {
                    c2.notes[j].flag_id = flagId || true;
                    c2.notes[j].flag_created_at = new Date().toISOString();
                  }
                }
                saveCases(cases2);
              }
            } catch (e2) {}

            if (window.showToast) window.showToast('تم إنشاء Flag', 'success');
            if (window.showTab) window.showTab('flags');
            if (window.clearTabCache) window.clearTabCache('flags');
            setTimeout(function () {
              if (window.loadFlags) window.loadFlags({ forceRefresh: true });
            }, 250);
            // Refresh the case modal to show badge
            closeCaseModal();
            setTimeout(function () { window.showCase(cId); }, 250);
          })
          .catch(function (err) {
            if (window.showToast) window.showToast('فشل إنشاء Flag: ' + (err.message || ''), 'error');
          })
          .finally(function () {
            btnFlag.disabled = false;
            btnFlag.textContent = oldText;
          });
        return;
      }

      var btn = e.target.closest('[data-open-note-target]');
      if (!btn) return;
      var t = btn.getAttribute('data-obj-type') || '';
      var id = btn.getAttribute('data-obj-id') || '';
      if (!t || !id) return;
      if (t === 'document') {
        if (window.openDocumentModal) window.openDocumentModal(id);
        return;
      }
      if (t === 'event') {
        if (window.showEventModal) window.showEventModal(null, { id: id });
        return;
      }
      if (t === 'source') {
        if (window.openSourceProfileById) window.openSourceProfileById(id);
        return;
      }
    });
  };
  
  function closeCaseModal() {
    var modal = document.getElementById('case-modal');
    if (modal) {
      modal.style.display = 'none';
      setTimeout(function () {
        if (modal.parentNode) {
          modal.parentNode.removeChild(modal);
        }
      }, 300);
    }
  }
  
  function addNoteToCase(caseId) {
    var text = prompt('اكتب ملاحظة:');
    if (text && text.trim()) {
      window.addToCase(caseId, 'note', null, { text: text.trim() });
      // إعادة فتح Case
      closeCaseModal();
      setTimeout(function() {
        window.showCase(caseId);
      }, 300);
    }
  }
  
  /**
   * قائمة Cases
   */
  window.showCasesList = function () {
    var cases = getCases();
    var caseIds = Object.keys(cases);

    var modal = document.createElement('div');
    modal.className = 'modal';
    modal.id = 'cases-list-modal';
    modal.style.display = 'flex';
    
    var html = '<div class="modal-content">';
    html += '<div class="modal-header">';
    html += '<h3>🗂️ Cases</h3>';
    html += '<button type="button" class="modal-close" onclick="closeCasesListModal()">×</button>';
    html += '</div>';
    html += '<div class="modal-body">';
    html += '<div class="cases-list">';

    if (caseIds.length === 0) {
      html += '<div class="empty-state">لا توجد Cases بعد. أنشئ Case جديد لتجميع أحداث/تنبيهات/ملاحظات.</div>';
    } else {
      caseIds.forEach(function(caseId) {
        var caseObj = cases[caseId];
        html += '<div class="case-list-item" style="display:flex; justify-content: space-between; gap: 0.75rem; align-items: center; flex-wrap: wrap;">';
        html += '<div style="min-width: 240px;">';
        html += '<strong>' + escapeHtml(caseObj.title) + '</strong>';
        html += '<div style="font-size: 0.85rem; color: var(--text-muted); margin-top: 0.25rem;">';
        html += 'أحداث: ' + (caseObj.events ? caseObj.events.length : 0) + ' · ';
        html += 'تنبيهات: ' + (caseObj.alerts ? caseObj.alerts.length : 0) + ' · ';
        html += 'AI: ' + (caseObj.ai_outputs ? caseObj.ai_outputs.length : 0) + ' · ';
        html += 'ملاحظات: ' + (caseObj.notes ? caseObj.notes.length : 0);
        html += '</div>';
        html += '</div>';
        html += '<div style="display:flex; gap:0.5rem; align-items:center;">';
        html += '<button type="button" class="btn btn-sm btn-primary" onclick="window.showCase(\'' + caseId + '\'); closeCasesListModal();">فتح</button>';
        html += '<button type="button" class="btn btn-sm btn-ghost" onclick="deleteCaseById(\'' + caseId + '\')">حذف</button>';
        html += '</div>';
        html += '</div>';
      });
    }
    
    html += '</div>';
    html += '<div style="margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border);">';
    html += '<button type="button" class="btn btn-primary" onclick="createNewCase()">+ Case جديد</button>';
    html += '</div>';
    html += '</div></div>';
    
    modal.innerHTML = html;
    document.body.appendChild(modal);
    
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeCasesListModal();
      }
    });
  };

  function deleteCaseById(caseId) {
    if (!caseId) return;
    if (!confirm('حذف هذا الـ Case؟ سيتم حذف العناصر المخزنة محلياً فقط.')) return;
    var cases = getCases();
    if (!cases[caseId]) return;
    delete cases[caseId];
    saveCases(cases);
    if (window.showToast) window.showToast('تم حذف الـ Case', 'success');
    closeCasesListModal();
    setTimeout(function () { window.showCasesList(); }, 150);
  }
  
  function closeCasesListModal() {
    var modal = document.getElementById('cases-list-modal');
    if (modal) {
      modal.style.display = 'none';
      setTimeout(function () {
        if (modal.parentNode) {
          modal.parentNode.removeChild(modal);
        }
      }, 300);
    }
  }
  
  function createNewCase() {
    var title = prompt('اسم Case:');
    if (!title || !title.trim()) return;
    
    var description = prompt('وصف (اختياري):');
    var caseId = window.createCase(title.trim(), description ? description.trim() : '');
    closeCasesListModal();
    setTimeout(function() {
      window.showCase(caseId);
    }, 300);
  }
  
  window.createNewCase = createNewCase;
  window.deleteCaseById = deleteCaseById;
  window.closeCaseModal = closeCaseModal;
  window.closeCasesListModal = closeCasesListModal;

  // فتح قائمة Cases من أي مكان (لوحة التحكم، الهيدر، إلخ) عبر حدث موحّد
  document.addEventListener('basir-open-cases', function () {
    if (typeof window.showCasesList === 'function') {
      window.showCasesList();
    }
  });

  function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
})();
