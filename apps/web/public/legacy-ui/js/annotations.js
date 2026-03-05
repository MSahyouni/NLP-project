/**
 * Analyst Annotations - ملاحظات بشرية
 * ملاحظات غير AI على Events/Alerts/AI Outputs
 */
(function () {
  'use strict';

  var annotationsCache = {};

  /**
   * تحميل Annotations لكائن
   */
  function loadAnnotations(objectType, objectId, container) {
    if (!objectId || !container) return;
    
    container.innerHTML = '<div class="loading">جاري التحميل...</div>';
    
    window.apiRequest('/api/annotations/' + objectType + '/' + objectId)
      .then(function (response) {
        if (response && response.annotations) {
          renderAnnotations(response.annotations, container, objectType, objectId);
        } else {
          container.innerHTML = '<div class="empty-state">لا توجد ملاحظات</div>';
        }
      })
      .catch(function (err) {
        if (err.status === 404) {
          container.innerHTML = '<div class="empty-state">لا توجد ملاحظات</div>';
        } else {
          container.innerHTML = '<div class="error-state">خطأ في تحميل الملاحظات</div>';
        }
      });
  }

  /**
   * عرض Annotations
   */
  function renderAnnotations(annotations, container, objectType, objectId) {
    if (!annotations || annotations.length === 0) {
      container.innerHTML = '<div class="empty-state">لا توجد ملاحظات</div>';
      return;
    }
    
    var html = '<div class="annotations-list">';
    annotations.forEach(function (ann) {
      var userBadge = '<span class="badge badge-info" style="font-size: 0.75rem;">' + escapeHtml(ann.created_by || '—') + '</span>';
      var tagBadges = '';
      if (ann.tags && ann.tags.length > 0) {
        ann.tags.forEach(function (tag) {
          tagBadges += '<span class="badge badge-ghost" style="font-size: 0.7rem; margin-right: 0.25rem;">' + escapeHtml(tag) + '</span>';
        });
      }
      
      html += '<div class="annotation-item">';
      html += '<div class="annotation-header">';
      html += userBadge;
      html += tagBadges;
      html += '<span style="font-size: 0.75rem; color: var(--text-muted);">' + 
        (ann.created_at ? new Date(ann.created_at).toLocaleString('ar-SA') : '—') + 
      '</span>';
      html += '</div>';
      html += '<div class="annotation-body">' + escapeHtml(ann.note || '—') + '</div>';
      html += '</div>';
    });
    html += '</div>';
    
    // زر إضافة ملاحظة
    html += '<div style="margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border);">';
    html += '<button type="button" class="btn btn-sm btn-primary" onclick="showAddAnnotationForm(\'' + objectType + '\', \'' + objectId + '\')">+ إضافة ملاحظة</button>';
    html += '</div>';
    
    container.innerHTML = html;
  }

  /**
   * عرض نموذج إضافة Annotation
   */
  window.showAddAnnotationForm = function (objectType, objectId) {
    var modal = document.createElement('div');
    modal.className = 'modal';
    modal.id = 'annotation-form-modal';
    modal.style.display = 'flex';
    modal.innerHTML = `
      <div class="modal-content">
        <div class="modal-header">
          <h3>إضافة ملاحظة</h3>
          <button type="button" class="modal-close" onclick="closeAnnotationForm()">×</button>
        </div>
        <div class="modal-body">
          <form id="annotation-form">
            <input type="hidden" id="annotation-object-type" value="${escapeHtml(objectType)}" />
            <input type="hidden" id="annotation-object-id" value="${escapeHtml(objectId)}" />
            <div class="form-group">
              <label>الملاحظة:</label>
              <textarea id="annotation-note" class="form-control" rows="5" required placeholder="اكتب ملاحظتك هنا..."></textarea>
            </div>
            <div class="form-group">
              <label>Tags (مفصولة بفواصل):</label>
              <input type="text" id="annotation-tags" class="form-control" placeholder="مثال: مهم, متابعة, تحقق" />
            </div>
            <div class="form-actions">
              <button type="submit" class="btn btn-primary">حفظ</button>
              <button type="button" class="btn btn-ghost" onclick="closeAnnotationForm()">إلغاء</button>
            </div>
          </form>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    
    // معالج الإرسال
    document.getElementById('annotation-form').addEventListener('submit', function (e) {
      e.preventDefault();
      submitAnnotation();
    });
    
    // إغلاق عند النقر خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        closeAnnotationForm();
      }
    });
  };

  function closeAnnotationForm() {
    var modal = document.getElementById('annotation-form-modal');
    if (modal) {
      modal.style.display = 'none';
      setTimeout(function () {
        if (modal.parentNode) {
          modal.parentNode.removeChild(modal);
        }
      }, 300);
    }
  }

  function submitAnnotation() {
    var objectType = document.getElementById('annotation-object-type').value;
    var objectId = document.getElementById('annotation-object-id').value;
    var note = document.getElementById('annotation-note').value;
    var tagsStr = document.getElementById('annotation-tags').value;
    
    var tags = tagsStr.split(',').map(function (t) { return t.trim(); }).filter(Boolean);
    
    var annotation = {
      note: note,
      tags: tags.length > 0 ? tags : null
    };
    
    window.apiRequest('/api/annotations/' + objectType + '/' + objectId, {
      method: 'POST',
      body: annotation
    })
    .then(function (response) {
      if (window.showToast) window.showToast('تم حفظ الملاحظة بنجاح', 'success');
      closeAnnotationForm();
      // إعادة تحميل Annotations إذا كان هناك container مفتوح
      if (window.refreshAnnotations) {
        window.refreshAnnotations(objectType, objectId);
      }
    })
    .catch(function (err) {
      console.error('Failed to save annotation:', err);
      if (window.showToast) window.showToast('خطأ في حفظ الملاحظة', 'error');
    });
  }

  /**
   * Export API
   */
  window.loadAnnotations = loadAnnotations;
  window.refreshAnnotations = function (objectType, objectId) {
    // يمكن استدعاؤه من Event/Alert modal
    var container = document.getElementById('annotations-container-' + objectId);
    if (container) {
      loadAnnotations(objectType, objectId, container);
    }
  };

  function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
})();
