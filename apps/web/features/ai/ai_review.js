/**
 * AI Review Tab - مراجعة مخرجات AI
 */
(function () {
  'use strict';

  var currentQueue = [];
  var selectedOutputId = null;
  var BADGE_OK_STYLE = ' style="background: var(--basir-status-ok-bg); color: var(--basir-status-ok-fg); border: 1px solid var(--basir-status-ok-border);"';
  var BADGE_WARN_STYLE = ' style="background: var(--basir-status-loading-bg); color: var(--basir-status-loading-fg); border: 1px solid var(--basir-status-loading-border);"';
  var BADGE_ERROR_STYLE = ' style="background: rgba(var(--basir-syr-charcoal-rgb), 0.08); color: var(--basir-status-error-fg); border: 1px solid rgba(var(--basir-syr-charcoal-rgb), 0.22);"';
  var BADGE_INFO_STYLE = ' style="background: rgba(var(--basir-syr-forest-rgb), 0.08); color: var(--basir-syr-forest); border: 1px solid rgba(var(--basir-syr-forest-rgb), 0.26);"';

  /**
   * تحميل قائمة المراجعة
   */
  function loadReviewQueue() {
    var container = document.getElementById('ai-review-queue');
    if (!container) return;

    container.innerHTML = '<div class="loading">جاري التحميل...</div>';

    api.get('/review/ai/queue')
      .then(function (response) {
        if (!response || !response.queue) {
          container.innerHTML = '<div class="empty-state">لا توجد عناصر للمراجعة</div>';
          return;
        }

        currentQueue = response.queue || [];
        renderQueue(applyFilters(currentQueue));
        renderStats(currentQueue, response.summary);
      })
      .catch(function (error) {
        console.error('خطأ في تحميل قائمة المراجعة:', error);
        container.innerHTML = '<div class="error-state">خطأ في تحميل البيانات</div>';
      });
  }

  function getUiFilters() {
    var searchEl = document.getElementById('ai-review-search');
    var statusEl = document.getElementById('ai-review-status');
    var typeEl = document.getElementById('ai-review-object-type');
    var hideLockedEl = document.getElementById('ai-review-hide-locked');
    return {
      q: (searchEl && searchEl.value ? String(searchEl.value).trim().toLowerCase() : ''),
      status: statusEl ? String(statusEl.value || '') : '',
      objectType: typeEl ? String(typeEl.value || '') : '',
      hideLocked: !!(hideLockedEl && hideLockedEl.checked)
    };
  }

  function applyFilters(queue) {
    queue = queue || [];
    var f = getUiFilters();
    return queue.filter(function (item) {
      if (!item) return false;
      if (f.status && String(item.status || '') !== f.status) return false;
      if (f.objectType && String(item.object_type || '') !== f.objectType) return false;
      if (f.hideLocked && item.locked_by) return false;
      if (f.q) {
        var hay = [
          item.task,
          item.model,
          item.provider,
          item.object_type,
          item.output_preview,
          item.object_info && (item.object_info.title || item.object_info.message),
          item.created_by
        ].filter(Boolean).join(' ').toLowerCase();
        if (hay.indexOf(f.q) === -1) return false;
      }
      return true;
    });
  }

  function renderStats(queue, summary) {
    var statsEl = document.getElementById('review-stats');
    if (!statsEl) return;
    queue = queue || [];
    var total = queue.length;
    var active = 0, degraded = 0, failed = 0, locked = 0, needs = 0;
    for (var i = 0; i < queue.length; i++) {
      var s = String(queue[i].status || '');
      if (s === 'active') active++;
      else if (s === 'degraded') degraded++;
      else if (s === 'failed') failed++;
      else if (s === 'needs_revision') needs++;
      if (queue[i].locked_by) locked++;
    }
    statsEl.innerHTML =
      '<span class="doc-chip"><strong>الإجمالي</strong> ' + total + '</span>' +
      '<span class="doc-chip"><strong>Active</strong> ' + active + '</span>' +
      '<span class="doc-chip"><strong>Fallback</strong> ' + degraded + '</span>' +
      '<span class="doc-chip"><strong>Failed</strong> ' + failed + '</span>' +
      (needs ? '<span class="doc-chip"><strong>Needs</strong> ' + needs + '</span>' : '') +
      (locked ? '<span class="doc-chip"><strong>مقفل</strong> ' + locked + '</span>' : '');
  }

  function stripMarkdown(s) {
    if (!s) return '';
    var t = String(s);
    // remove fenced code blocks
    t = t.replace(/```[\s\S]*?```/g, '');
    // remove headings like ## Answer
    t = t.replace(/^\s{0,3}#{1,6}\s+/gm, '');
    // remove emphasis markers
    t = t.replace(/\*\*/g, '').replace(/__/g, '');
    return t.trim();
  }

  function formatTime(ts) {
    if (!ts) return '—';
    try { return new Date(ts).toLocaleString('ar-SA'); } catch (e) { return String(ts); }
  }

  /**
   * عرض قائمة المراجعة
   */
  function renderQueue(queue) {
    var container = document.getElementById('ai-review-queue');
    if (!container) return;

    if (queue.length === 0) {
      container.innerHTML = '<div class="empty-state">لا توجد عناصر للمراجعة</div>';
      return;
    }

    var html = '<div class="ai-review-list">';
    queue.forEach(function (item) {
      var statusBadge = '';
      if (item.status === 'degraded') {
        statusBadge = '<span class="badge badge-warning"' + BADGE_WARN_STYLE + '>Fallback</span>';
      } else if (item.status === 'failed') {
        statusBadge = '<span class="badge badge-error"' + BADGE_ERROR_STYLE + '>Failed</span>';
      } else {
        statusBadge = '<span class="badge badge-success"' + BADGE_OK_STYLE + '>Active</span>';
      }

      var lockedBadge = '';
      if (item.locked_by) {
        lockedBadge = '<span class="badge badge-info"' + BADGE_INFO_STYLE + '>مقفل</span>';
      }

      var confidenceDisplay = item.confidence !== null && item.confidence !== undefined 
        ? item.confidence + '%' 
        : '—';

      var objTitle = (item.object_info && (item.object_info.title || item.object_info.message)) ? String(item.object_info.title || item.object_info.message) : '';
      var preview = stripMarkdown(item.output_preview || '');
      if (preview.length > 900) preview = preview.slice(0, 900) + '…';
      var createdAt = formatTime(item.created_at);
      var lockLine = item.locked_by ? ('<div class="text-muted" style="margin-top:0.35rem;">مقفل بواسطة: ' + escapeHtml(String(item.locked_by)) + (item.locked_until ? (' حتى ' + escapeHtml(formatTime(item.locked_until))) : '') + '</div>') : '';

      html += (
        '<div class="ai-review-item card" data-output-id="' + escapeHtml(String(item.ai_output_id)) + '">' +
          '<div class="ai-review-item-header">' +
            '<div style="min-width:0;">' +
              '<h4 style="margin:0 0 0.25rem;">' + (item.object_type === 'event' ? '📊 حدث' : item.object_type === 'alert' ? '⚠️ تنبيه' : '📄 مستند') + '</h4>' +
              '<div class="text-muted" style="font-size:0.9rem; display:flex; gap:0.5rem; flex-wrap:wrap;">' +
                '<span>' + escapeHtml(String(item.task || '—')) + '</span>' +
                '<span>·</span>' +
                '<span>' + escapeHtml(String(item.model || '—')) + ' (' + escapeHtml(String(item.provider || '—')) + ')</span>' +
                '<span>·</span>' +
                '<span>' + escapeHtml(createdAt) + '</span>' +
              '</div>' +
              (objTitle ? ('<div style="margin-top:0.4rem; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">' + escapeHtml(objTitle) + '</div>') : '') +
              lockLine +
            '</div>' +
            '<div style="flex-shrink:0; display:flex; gap:0.4rem; flex-wrap:wrap; justify-content:flex-end;">' +
              statusBadge +
              lockedBadge +
              '<span class="confidence-badge">' + escapeHtml(String(confidenceDisplay)) + '</span>' +
            '</div>' +
          '</div>' +
          '<div class="ai-review-item-body">' +
            '<div class="output-preview" style="white-space: pre-wrap;">' + escapeHtml(preview || 'لا يوجد معاينة') + '</div>' +
            '<div class="ai-review-item-actions">' +
              '<button type="button" class="btn btn-sm btn-primary" data-action="details" data-output-id="' + escapeHtml(String(item.ai_output_id)) + '">عرض التفاصيل</button>' +
              '<button type="button" class="btn btn-sm" data-action="lock" data-output-id="' + escapeHtml(String(item.ai_output_id)) + '" ' + (item.locked_by ? 'disabled' : '') + '>' + (item.locked_by ? 'مقفل' : 'قفل للمراجعة') + '</button>' +
            '</div>' +
          '</div>' +
        '</div>'
      );
    });
    html += '</div>';

    container.innerHTML = html;
  }

  /**
   * عرض تفاصيل AI Output
   */
  function showDetails(outputId) {
    selectedOutputId = outputId;
    var modal = document.getElementById('ai-review-modal');
    if (!modal) {
      createReviewModal();
      modal = document.getElementById('ai-review-modal');
    }

    modal.style.display = 'flex';
    var body = document.getElementById('ai-review-modal-body');
    body.innerHTML = '<div class="loading">جاري التحميل...</div>';

    api.get('/review/ai/output/' + outputId)
      .then(function (response) {
        if (!response) {
          body.innerHTML = '<div class="error-state">خطأ في تحميل البيانات</div>';
          return;
        }

        renderOutputDetails(response, body);
      })
      .catch(function (error) {
        console.error('خطأ في تحميل تفاصيل AI Output:', error);
        body.innerHTML = '<div class="error-state">خطأ في تحميل البيانات</div>';
      });
  }

  /**
   * عرض تفاصيل AI Output في Modal
   */
  function renderOutputDetails(output, container) {
    var outputJson = output.output_json || {};
    var statusBadge = '';
    if (output.status === 'degraded') {
      statusBadge = '<span class="badge badge-warning"' + BADGE_WARN_STYLE + '>Fallback Mode</span>';
    } else if (output.status === 'failed') {
      statusBadge = '<span class="badge badge-error"' + BADGE_ERROR_STYLE + '>Failed</span>';
    } else {
      statusBadge = '<span class="badge badge-success"' + BADGE_OK_STYLE + '>Active</span>';
    }

    function hostFromUrl(u) {
      if (!u) return '';
      try { return new URL(String(u)).hostname.replace(/^www\./, ''); } catch (e) { return ''; }
    }

    function toLines(s) {
      if (!s) return '';
      return stripMarkdown(String(s));
    }

    function buildEvidenceTable(items) {
      items = items || [];
      if (!items.length) return '<div class="empty-state">لا توجد أدلة</div>';
      var rows = '';
      for (var i = 0; i < items.length; i++) {
        var e = items[i] || {};
        var title = e.title || e.source || e.doc_id || e.id || '—';
        var url = e.url || e.source_url || '';
        var host = hostFromUrl(url);
        var when = e.published_at || e.created_at || '';
        var score = (e.score != null) ? String(e.score) : '—';
        var id = e.id || e.doc_id || '';
        var typ = e.type || (e.doc_id ? 'documents' : '');
        var openBtn = '';
        if (typ === 'documents' && id) {
          openBtn = '<button type="button" class="btn btn-xs btn-primary" data-action="open-doc" data-id="' + escapeHtml(String(id)) + '">فتح</button>';
        } else if (url) {
          openBtn = '<button type="button" class="btn btn-xs btn-ghost" data-action="open-url" data-url="' + escapeHtml(String(url)) + '">↗</button>';
        }
        rows += (
          '<tr>' +
            '<td class="ai-ev-title">' + escapeHtml(String(title)) + '</td>' +
            '<td>' + escapeHtml(host || String(typ || '—')) + '</td>' +
            '<td>' + escapeHtml(when ? formatTime(when) : '—') + '</td>' +
            '<td>' + escapeHtml(score) + '</td>' +
            '<td style="text-align:left;">' + openBtn + '</td>' +
          '</tr>'
        );
      }
      return (
        '<div class="ai-ev-wrap">' +
          '<table class="ai-evidence-table">' +
            '<thead><tr>' +
              '<th>العنوان</th><th>المصدر</th><th>التاريخ</th><th>Score</th><th></th>' +
            '</tr></thead>' +
            '<tbody>' + rows + '</tbody>' +
          '</table>' +
        '</div>'
      );
    }

    function buildClusters(clusters) {
      clusters = clusters || [];
      if (!clusters.length) return '';
      var html = '';
      for (var i = 0; i < clusters.length; i++) {
        var c = clusters[i] || {};
        var title = c.title || ('Cluster ' + (i + 1));
        var sum = toLines(c.summary || '');
        var docsCount = (c.doc_ids && c.doc_ids.length) ? c.doc_ids.length : 0;
        html += (
          '<details class="ai-details">' +
            '<summary><strong>' + escapeHtml(String(title)) + '</strong>' +
              (docsCount ? (' <span class="doc-chip" style="margin-right:0.5rem;"><strong>Docs</strong> ' + docsCount + '</span>') : '') +
            '</summary>' +
            (sum ? ('<div class="ai-output-text">' + escapeHtml(sum) + '</div>') : '') +
          '</details>'
        );
      }
      return html;
    }

    // Extract main answer text from known keys
    var answerText = '';
    try {
      if (typeof outputJson === 'string') answerText = outputJson;
      else if (outputJson && typeof outputJson === 'object') {
        if (outputJson.answer_md) answerText = outputJson.answer_md;
        else if (outputJson.answer) answerText = outputJson.answer;
        else if (outputJson.executive_summary) answerText = outputJson.executive_summary;
        else if (outputJson.what_happened) answerText = outputJson.what_happened;
      }
    } catch (e) { answerText = ''; }
    answerText = toLines(answerText);

    var lockedLine = '';
    if (output.locked_by) {
      lockedLine = '<div class="text-muted" style="margin-top:0.25rem;">مقفل بواسطة: ' + escapeHtml(String(output.locked_by)) + (output.locked_until ? (' حتى ' + escapeHtml(formatTime(output.locked_until))) : '') + '</div>';
    }

    var evidence = (outputJson && typeof outputJson === 'object') ? (outputJson.evidence || []) : [];
    var clusters = (outputJson && typeof outputJson === 'object') ? (outputJson.clusters || []) : [];
    var meta = (outputJson && typeof outputJson === 'object') ? (outputJson.meta || {}) : {};

    var html =
      '<div class="ai-output-details">' +
        '<div class="ai-output-header">' +
          '<div style="min-width:0;">' +
            '<h3 style="margin:0;">' + escapeHtml(String(output.task || '—')) + ' · ' + escapeHtml(String(output.object_type || '—')) + '</h3>' +
            '<div class="text-muted" style="margin-top:0.25rem; display:flex; gap:0.5rem; flex-wrap:wrap;">' +
              '<span>' + escapeHtml(String(output.model || '—')) + ' (' + escapeHtml(String(output.provider || '—')) + ')</span>' +
              '<span>·</span>' +
              '<span>' + escapeHtml(output.created_at ? formatTime(output.created_at) : '—') + '</span>' +
            '</div>' +
            lockedLine +
          '</div>' +
          '<div style="display:flex; gap:0.4rem; flex-wrap:wrap; justify-content:flex-end;">' +
            statusBadge +
            '<span class="confidence-badge">' + escapeHtml(String((output.confidence != null ? output.confidence : 0))) + '%</span>' +
          '</div>' +
        '</div>' +

        '<div class="ai-output-layout">' +
          '<div class="ai-output-main">' +
            '<div class="output-section">' +
              '<h4>الناتج</h4>' +
              '<div class="ai-output-text">' + escapeHtml(answerText || '—') + '</div>' +
            '</div>' +

            (clusters && clusters.length ? (
              '<div class="output-section">' +
                '<h4>المجموعات (Clusters)</h4>' +
                buildClusters(clusters) +
              '</div>'
            ) : '') +

            '<div class="output-section">' +
              '<h4>الأدلة (' + escapeHtml(String(evidence.length || 0)) + ')</h4>' +
              buildEvidenceTable(evidence) +
            '</div>' +

            '<details class="ai-details output-section">' +
              '<summary><strong>JSON الخام</strong></summary>' +
              '<pre class="ai-raw-json">' + escapeHtml(JSON.stringify(outputJson, null, 2)) + '</pre>' +
              '<div style="margin-top:0.5rem; display:flex; gap:0.5rem; flex-wrap:wrap;">' +
                '<button type="button" class="btn btn-sm btn-ghost" data-action="copy-json" data-json="' + escapeHtml(JSON.stringify(outputJson)) + '">📋 نسخ JSON</button>' +
              '</div>' +
            '</details>' +
          '</div>' +

          '<div class="ai-output-side">' +
            '<div class="ai-output-meta">' +
              '<div class="meta-item"><strong>Prompt:</strong> ' + escapeHtml(String(output.prompt_name || '—')) + (output.prompt_version ? (' v' + escapeHtml(String(output.prompt_version))) : '') + '</div>' +
              (output.duration_ms != null ? ('<div class="meta-item"><strong>المدة:</strong> ' + escapeHtml(String(output.duration_ms)) + 'ms</div>') : '') +
              (output.tokens_used != null ? ('<div class="meta-item"><strong>Tokens:</strong> ' + escapeHtml(String(output.tokens_used)) + '</div>') : '') +
              (output.cost_usd != null ? ('<div class="meta-item"><strong>التكلفة:</strong> $' + escapeHtml(String(output.cost_usd.toFixed ? output.cost_usd.toFixed(4) : output.cost_usd)) + '</div>') : '') +
              (meta && meta.used != null ? ('<div class="meta-item"><strong>Evidence used:</strong> ' + escapeHtml(String(meta.used)) + '</div>') : '') +
              (meta && meta.time_range_days != null ? ('<div class="meta-item"><strong>Range:</strong> ' + escapeHtml(String(meta.time_range_days)) + ' يوم</div>') : '') +
              (meta && meta.cached != null ? ('<div class="meta-item"><strong>Cached:</strong> ' + escapeHtml(String(meta.cached)) + '</div>') : '') +
            '</div>' +

            (output.error_type ? (
              '<div class="ai-output-error">' +
                '<h4>خطأ</h4>' +
                '<p><strong>النوع:</strong> ' + escapeHtml(String(output.error_type)) + '</p>' +
                (output.error_message ? ('<p><strong>الرسالة:</strong> ' + escapeHtml(String(output.error_message)) + '</p>') : '') +
              '</div>'
            ) : '') +

            '<div class="ai-review-actions" style="flex-wrap:wrap;">' +
              '<button type="button" class="btn btn-primary" data-action="review" data-output-id="' + escapeHtml(String(output.id)) + '">مراجعة</button>' +
              '<button type="button" class="btn" data-action="regenerate" data-output-id="' + escapeHtml(String(output.id)) + '">إعادة توليد</button>' +
              (output.locked_by ? '<button type="button" class="btn btn-ghost" data-action="unlock" data-output-id="' + escapeHtml(String(output.id)) + '">فك القفل</button>' : '<button type="button" class="btn btn-ghost" data-action="lock" data-output-id="' + escapeHtml(String(output.id)) + '">قفل</button>') +
              '<button type="button" class="btn btn-ghost" data-action="delete" data-output-id="' + escapeHtml(String(output.id)) + '">حذف</button>' +
              '<button type="button" class="btn btn-ghost" data-action="close-modal">إغلاق</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>';

    container.innerHTML = html;
  }

  /**
   * عرض نموذج المراجعة
   */
  function showReviewForm(outputId) {
    var modal = document.getElementById('ai-review-form-modal');
    if (!modal) {
      createReviewFormModal();
      modal = document.getElementById('ai-review-form-modal');
    }

    modal.style.display = 'flex';
    document.getElementById('review-form-output-id').value = outputId;
  }

  /**
   * قفل AI Output للمراجعة
   */
  function lockForReview(outputId) {
    api.post('/review/ai/output/' + outputId + '/lock', { lock_duration_minutes: 30 })
      .then(function (response) {
        showToast('تم قفل AI Output للمراجعة', 'success');
        loadReviewQueue();
      })
      .catch(function (error) {
        console.error('خطأ في قفل AI Output:', error);
        showToast('خطأ في قفل AI Output', 'error');
      });
  }

  /**
   * إعادة توليد AI Output
   */
  function regenerate(outputId) {
    if (!confirm('هل تريد إعادة توليد هذا AI Output؟')) return;

    api.post('/review/ai/output/' + outputId + '/regenerate')
      .then(function (response) {
        showToast('تم إعادة التوليد بنجاح', 'success');
        loadReviewQueue();
        closeModal();
      })
      .catch(function (error) {
        console.error('خطأ في إعادة التوليد:', error);
        showToast('خطأ في إعادة التوليد', 'error');
      });
  }

  /**
   * إغلاق Modal
   */
  function closeModal() {
    var modal = document.getElementById('ai-review-modal');
    if (modal) modal.style.display = 'none';
    var formModal = document.getElementById('ai-review-form-modal');
    if (formModal) formModal.style.display = 'none';
  }

  /**
   * إنشاء Review Modal
   */
  function createReviewModal() {
    var modal = document.createElement('div');
    modal.id = 'ai-review-modal';
    modal.className = 'modal';
    modal.innerHTML = `
      <div class="modal-content modal-large">
        <div class="modal-header">
          <h3>تفاصيل AI Output</h3>
          <button type="button" class="modal-close" data-action="close-modal">×</button>
        </div>
        <div class="modal-body" id="ai-review-modal-body"></div>
      </div>
    `;
    document.body.appendChild(modal);
    bindAiReviewModalDelegation();
  }

  /**
   * إنشاء Review Form Modal
   */
  function createReviewFormModal() {
    var modal = document.createElement('div');
    modal.id = 'ai-review-form-modal';
    modal.className = 'modal';
    modal.innerHTML = `
      <div class="modal-content">
        <div class="modal-header">
          <h3>مراجعة AI Output</h3>
          <button type="button" class="modal-close" data-action="close-modal">×</button>
        </div>
        <div class="modal-body">
          <form id="ai-review-form">
            <input type="hidden" id="review-form-output-id" />
            <div class="form-group">
              <label>تقييم الجودة (1-5):</label>
              <select id="review-quality-score" class="form-control" required>
                <option value="">اختر...</option>
                <option value="5">5 - ممتاز</option>
                <option value="4">4 - جيد</option>
                <option value="3">3 - مقبول</option>
                <option value="2">2 - ضعيف</option>
                <option value="1">1 - غير مقبول</option>
              </select>
            </div>
            <div class="form-group">
              <label>
                <input type="checkbox" id="review-is-accurate" /> دقيق
              </label>
              <label>
                <input type="checkbox" id="review-is-complete" /> كامل
              </label>
              <label>
                <input type="checkbox" id="review-is-relevant" /> ذو صلة
              </label>
            </div>
            <div class="form-group">
              <label>ملاحظات:</label>
              <textarea id="review-feedback-text" class="form-control" rows="4" placeholder="ملاحظاتك حول جودة AI Output..."></textarea>
            </div>
            <div class="form-group">
              <label>تحسينات مقترحة (سطر لكل اقتراح):</label>
              <textarea id="review-suggested-improvements" class="form-control" rows="3" placeholder="اقتراح 1&#10;اقتراح 2"></textarea>
            </div>
            <div class="form-actions">
              <button type="submit" class="btn btn-primary">إرسال المراجعة</button>
              <button type="button" class="btn btn-ghost" data-action="close-modal">إلغاء</button>
            </div>
          </form>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    bindAiReviewModalDelegation();

    // معالج إرسال النموذج
    document.getElementById('ai-review-form').addEventListener('submit', function (e) {
      e.preventDefault();
      submitReview();
    });
  }

  /**
   * إرسال المراجعة
   */
  function submitReview() {
    var outputId = document.getElementById('review-form-output-id').value;
    var qualityScore = parseInt(document.getElementById('review-quality-score').value);
    var isAccurate = document.getElementById('review-is-accurate').checked;
    var isComplete = document.getElementById('review-is-complete').checked;
    var isRelevant = document.getElementById('review-is-relevant').checked;
    var feedbackText = document.getElementById('review-feedback-text').value;
    var suggestedImprovements = document.getElementById('review-suggested-improvements').value
      .split('\n')
      .filter(function (s) { return s.trim(); });

    var feedback = {
      quality_score: qualityScore,
      is_accurate: isAccurate,
      is_complete: isComplete,
      is_relevant: isRelevant,
      feedback_text: feedbackText || null,
      suggested_improvements: suggestedImprovements.length > 0 ? suggestedImprovements : null
    };

    api.post('/review/ai/output/' + outputId + '/review', feedback)
      .then(function (response) {
        showToast('تم إرسال المراجعة بنجاح', 'success');
        closeModal();
        loadReviewQueue();
      })
      .catch(function (error) {
        console.error('خطأ في إرسال المراجعة:', error);
        showToast('خطأ في إرسال المراجعة', 'error');
      });
  }

  /**
   * Escape HTML (Sanitization)
   */
  function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  /**
   * Show Toast
   */
  function showToast(message, type) {
    if (window.showToast) {
      window.showToast(message, type);
    } else {
      console.log('Toast:', message, type);
    }
  }

  /**
   * تهيئة تبويب AI Review
   */
  window.initAiReviewTab = function () {
    // Bind refresh button (no inline onclick)
    var refreshBtn = document.getElementById('ai-review-refresh');
    if (refreshBtn && !refreshBtn.__bound) {
      refreshBtn.__bound = true;
      refreshBtn.addEventListener('click', function () {
        loadReviewQueue();
      });
    }

    // Bind modal delegation once (modals may be created lazily)
    bindAiReviewModalDelegation();

    // Event delegation for queue actions (no inline onclick in generated HTML)
    var queueEl = document.getElementById('ai-review-queue');
    if (queueEl && !queueEl.__bound) {
      queueEl.__bound = true;
      queueEl.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('button[data-action]') : null;
        if (!btn) return;
        var action = btn.getAttribute('data-action');
        var outputId = btn.getAttribute('data-output-id');
        if (!outputId) return;
        if (action === 'details') showDetails(outputId);
        else if (action === 'lock') lockForReview(outputId);
      });
    }

    // Filters
    var searchEl = document.getElementById('ai-review-search');
    var statusEl = document.getElementById('ai-review-status');
    var typeEl = document.getElementById('ai-review-object-type');
    var hideLockedEl = document.getElementById('ai-review-hide-locked');
    function rerender() { renderQueue(applyFilters(currentQueue)); renderStats(currentQueue, null); }
    if (searchEl && !searchEl.__bound) { searchEl.__bound = true; searchEl.addEventListener('input', rerender); }
    if (statusEl && !statusEl.__bound) { statusEl.__bound = true; statusEl.addEventListener('change', rerender); }
    if (typeEl && !typeEl.__bound) { typeEl.__bound = true; typeEl.addEventListener('change', rerender); }
    if (hideLockedEl && !hideLockedEl.__bound) { hideLockedEl.__bound = true; hideLockedEl.addEventListener('change', rerender); }

    loadReviewQueue();
  };

  /**
   * Event delegation for AI Review modals (no inline onclick)
   */
  function bindAiReviewModalDelegation() {
    var modal = document.getElementById('ai-review-modal');
    if (modal && !modal.__bound) {
      modal.__bound = true;
      modal.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('[data-action]') : null;
        if (!btn) return;
        var action = btn.getAttribute('data-action');
        if (action === 'close-modal') {
          closeModal();
          return;
        }
        if (action === 'open-doc') {
          var docId = btn.getAttribute('data-id');
          if (docId && window.openDocumentModal) {
            closeModal();
            setTimeout(function () { window.openDocumentModal(docId); }, 250);
          }
          return;
        }
        if (action === 'open-url') {
          var url = btn.getAttribute('data-url');
          if (url) window.open(url, '_blank', 'noopener');
          return;
        }
        if (action === 'copy-json') {
          var raw = btn.getAttribute('data-json') || '';
          if (window.copyToClipboard) window.copyToClipboard(raw);
          return;
        }
        if (action === 'lock') {
          var oid = btn.getAttribute('data-output-id');
          if (!oid) return;
          api.post('/review/ai/output/' + oid + '/lock', { lock_duration_minutes: 30 })
            .then(function () { showToast('تم القفل', 'success'); showDetails(oid); loadReviewQueue(); })
            .catch(function (e) { showToast('فشل القفل', 'error'); });
          return;
        }
        if (action === 'unlock') {
          var oid2 = btn.getAttribute('data-output-id');
          if (!oid2) return;
          api.post('/review/ai/output/' + oid2 + '/unlock')
            .then(function () { showToast('تم فك القفل', 'success'); showDetails(oid2); loadReviewQueue(); })
            .catch(function () { showToast('فشل فك القفل', 'error'); });
          return;
        }
        if (action === 'delete') {
          var did = btn.getAttribute('data-output-id');
          if (!did) return;
          var ok = window.confirm('هل تريد حذف هذا العنصر من قائمة المراجعة؟ (لن يتم حذف البيانات نهائياً)');
          if (!ok) return;
          api.post('/review/ai/output/' + did + '/delete')
            .then(function () {
              showToast('تم الحذف', 'success');
              closeModal();
              loadReviewQueue();
            })
            .catch(function (e) {
              showToast('فشل الحذف', 'error');
            });
          return;
        }
        if (action === 'review') {
          var outputId = btn.getAttribute('data-output-id');
          if (outputId) showReviewForm(outputId);
          return;
        }
        if (action === 'regenerate') {
          var outputId2 = btn.getAttribute('data-output-id');
          if (outputId2) regenerate(outputId2);
        }
      });
    }

    var formModal = document.getElementById('ai-review-form-modal');
    if (formModal && !formModal.__bound) {
      formModal.__bound = true;
      formModal.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('[data-action]') : null;
        if (!btn) return;
        var action = btn.getAttribute('data-action');
        if (action === 'close-modal') {
          closeModal();
          return;
        }
        if (action === 'review') {
          var outputId = btn.getAttribute('data-output-id');
          if (outputId) showReviewForm(outputId);
          return;
        }
        if (action === 'regenerate') {
          var outputId2 = btn.getAttribute('data-output-id');
          if (outputId2) regenerate(outputId2);
        }
      });
    }
  }

  /**
   * تحميل بيانات تبويب AI Review
   */
  window.loadAiReview = function () {
    // ensure bindings exist (refresh + delegation)
    if (typeof window.initAiReviewTab === 'function') {
      window.initAiReviewTab();
    } else {
      loadReviewQueue();
    }
  };

  // Export API (keep stable keys)
  window.aiReview = {
    loadReviewQueue: loadReviewQueue,
    showDetails: showDetails,
    lockForReview: lockForReview,
    regenerate: regenerate,
    closeModal: closeModal,
    showReviewForm: showReviewForm
  };
})();
