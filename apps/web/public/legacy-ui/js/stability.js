/**
 * Basir-OSINT — لوحة الاستقرار
 */
(function () {
  'use strict';

  var cardsEl = document.getElementById('stability-cards');
  var inited = false;
  var hoursEl = document.getElementById('stability-hours');
  var refreshBtn = document.getElementById('stability-refresh');
  var metaEl = document.getElementById('stability-meta');

  function escapeHtml(s) {
    if (!s) return '';
    var d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
  }

  function num(v) {
    if (v == null) return null;
    var n = typeof v === 'number' ? v : parseFloat(String(v));
    return isNaN(n) ? null : n;
  }

  function pct(v) {
    // بعض المقاييس تأتي 0..1 (مثل avg_quality) وبعضها 0..100 (مثل precision/duplicate_rate)
    var n = num(v);
    if (n == null) return null;
    if (n >= 0 && n <= 1) return n * 100;
    return n;
  }

  function statusForMetric(metricKey, value) {
    // عتبات مناسبة لـ Basir (تشغيل OSINT): حساسة للأعطال، متسامحة مع "قلة بيانات"
    var n = num(value);
    var p = pct(value);
    if (n == null && p == null) return 'ok';

    if (metricKey === 'error_rate') {
      // backend يعطيها كنسبة مئوية 0..100
      if (p >= 5) return 'bad';
      if (p >= 1) return 'warn';
      return 'ok';
    }
    if (metricKey === 'duplicate_rate') {
      // تكرار عالي يعني ضعف dedup أو مصادر مكررة
      if (p >= 15) return 'bad';
      if (p >= 5) return 'warn';
      return 'ok';
    }
    if (metricKey === 'docs_per_hour') {
      // يعتمد على بيئة التشغيل، هذه عتبات "تنبيه مبكر"
      if (n < 0.5) return 'bad';
      if (n < 2) return 'warn';
      return 'ok';
    }
    if (metricKey === 'events_per_100_docs') {
      // 0..100: كلما زادت جداً قد تعني over-splitting، و0 قد تعني أن المحرك لا يعمل
      if (p >= 60) return 'bad';
      if (p >= 35) return 'warn';
      if (p <= 0.5) return 'warn';
      return 'ok';
    }
    if (metricKey === 'avg_evidence_per_event') {
      // أدلة قليلة لكل حدث (عند وجود أحداث) قد تعني clustering غير قوي
      if (n < 1) return 'bad';
      if (n < 1.5) return 'warn';
      return 'ok';
    }
    if (metricKey === 'false_positive_rate') {
      if (p >= 60) return 'bad';
      if (p >= 40) return 'warn';
      return 'ok';
    }
    if (metricKey === 'precision') {
      // backend precision هو % 0..100
      if (p < 50) return 'bad';
      if (p < 70) return 'warn';
      return 'ok';
    }
    if (metricKey === 'avg_quality_pct') {
      if (p < 60) return 'bad';
      if (p < 75) return 'warn';
      return 'ok';
    }
    if (metricKey === 'avg_confidence_pct') {
      if (p < 55) return 'bad';
      if (p < 70) return 'warn';
      return 'ok';
    }
    if (metricKey === 'total_outputs') {
      // إذا 0 طوال الفترة غالباً AI pipeline لا يعمل
      if (n <= 0) return 'warn';
      return 'ok';
    }
    return 'ok';
  }

  function worst(a, b) {
    var order = { ok: 0, warn: 1, bad: 2 };
    return (order[b] > order[a]) ? b : a;
  }

  function renderCard(title, rows, note) {
    rows = rows || [];
    var overall = 'ok';
    for (var i = 0; i < rows.length; i++) {
      if (rows[i] && rows[i].status) overall = worst(overall, rows[i].status);
    }

    var badgeText = overall === 'bad' ? 'حرج' : overall === 'warn' ? 'تحذير' : 'جيد';

    var html = '<div class="stability-card card">';
    html += '<div class="stability-card-head">';
    html += '<h4 class="stability-card-title">' + escapeHtml(title) + '</h4>';
    html += '<span class="stability-status ' + overall + '">' + escapeHtml(badgeText) + '</span>';
    html += '</div>';

    html += '<div class="stability-metrics">';
    for (var j = 0; j < rows.length; j++) {
      var r = rows[j] || {};
      html += '<div class="stability-metric">';
      html += '<div class="k">' + escapeHtml(r.k || '—') + '</div>';
      html += '<div class="v">' + escapeHtml(String(r.v != null ? r.v : '—')) + '</div>';
      html += '</div>';
    }
    html += '</div>';

    if (note) {
      html += '<div class="stability-subnote">' + escapeHtml(note) + '</div>';
    }

    html += '</div>';
    return { html: html, status: overall };
  }

  function setMeta(text) {
    if (!metaEl) return;
    metaEl.textContent = text || '—';
  }

  window.loadStability = function () {
    if (!cardsEl || !window.getAuthToken || !window.getAuthToken()) return;
    cardsEl.innerHTML = '<div class="loading"><span>جاري التحميل…</span></div>';

    var hours = 24;
    try {
      if (hoursEl && hoursEl.value) hours = parseInt(hoursEl.value, 10) || 24;
    } catch (e) {}

    setMeta('جاري التحميل…');

    // جلب جميع المقاييس
    var qs = '?hours=' + encodeURIComponent(String(hours));
    var ingestionPromise = window.apiRequest('/stability/ingestion/health' + qs).catch(function () { return null; });
    var eventsPromise = window.apiRequest('/stability/events/health' + qs).catch(function () { return null; });
    var alertsPromise = window.apiRequest('/stability/alerts/quality' + qs).catch(function () { return null; });
    var aiQualityPromise = window.apiRequest('/stability/ai/quality' + qs).catch(function () { return null; });

    Promise.all([ingestionPromise, eventsPromise, alertsPromise, aiQualityPromise]).then(function (res) {
      var html = '';
      var okCount = 0, warnCount = 0, badCount = 0;
      function tallyCard(status) {
        if (status === 'bad') badCount++;
        else if (status === 'warn') warnCount++;
        else okCount++;
      }
      
      // 1. Ingestion Health
      var ing = res[0];
      if (ing && ing.metrics) {
        var m = ing.metrics;
        var dr = (m.duplicate_rate != null ? (m.duplicate_rate + '%') : '—');
        var er = (m.error_rate != null ? (m.error_rate + '%') : '—');
        var rows1 = [
          { k: 'مستندات', v: m.total_documents != null ? m.total_documents : '—', status: 'ok' },
          { k: 'مستند/ساعة', v: m.docs_per_hour != null ? m.docs_per_hour : '—', status: statusForMetric('docs_per_hour', m.docs_per_hour) },
          { k: 'تكرار', v: dr, status: statusForMetric('duplicate_rate', m.duplicate_rate) },
          { k: 'أخطاء', v: er, status: statusForMetric('error_rate', m.error_rate) }
        ];
        var c1 = renderCard('صحة الاستخراج (Ingestion)', rows1, 'يعكس جودة التجميع والتنقية خلال الفترة المحددة.');
        tallyCard(c1.status);
        html += c1.html;
      }
      
      // 2. Events Health
      var events = res[1];
      if (events && events.metrics) {
        var em = events.metrics;
        var e100 = em.events_per_100_docs != null ? em.events_per_100_docs.toFixed(2) : '—';
        var avgEv = em.avg_evidence_per_event != null ? em.avg_evidence_per_event.toFixed(2) : '—';
        var eventsRateStatus = statusForMetric('events_per_100_docs', em.events_per_100_docs);
        // إذا لا توجد أحداث/تنبيهات مع وجود مستندات كثيرة: نعاملها كتحدي تشغيل (warn)
        if ((em.total_events || 0) === 0 && (ing && ing.metrics && (ing.metrics.total_documents || 0) >= 50)) {
          eventsRateStatus = worst(eventsRateStatus, 'warn');
        }
        var evidenceStatus = 'ok';
        if ((em.total_events || 0) > 0) evidenceStatus = statusForMetric('avg_evidence_per_event', em.avg_evidence_per_event);
        var rows2 = [
          { k: 'إجمالي الأحداث', v: em.total_events != null ? em.total_events : '—', status: 'ok' },
          { k: 'أحداث/100 مستند', v: e100, status: eventsRateStatus },
          { k: 'متوسط الأدلة', v: avgEv, status: evidenceStatus }
        ];
        var c2 = renderCard('صحة الأحداث', rows2, 'ارتفاع/انخفاض “أحداث/100 مستند” قد يعني حساسية عالية أو تجميع منخفض.');
        tallyCard(c2.status);
        html += c2.html;
      }
      
      // 3. Alerts Quality
      var alerts = res[2];
      if (alerts && alerts.metrics) {
        var am = alerts.metrics;
        var prec = am.precision != null ? (am.precision + '%') : '—';
        var fp = am.false_positive_rate != null ? (am.false_positive_rate + '%') : '—';
        var rows3 = [
          { k: 'إجمالي التنبيهات', v: am.total_alerts != null ? am.total_alerts : '—', status: 'ok' },
          { k: 'معدل التأكيد', v: am.confirmation_rate != null ? (am.confirmation_rate + '%') : '—', status: 'ok' },
          { k: 'False Positive', v: fp, status: statusForMetric('false_positive_rate', am.false_positive_rate) },
          { k: 'Precision', v: prec, status: statusForMetric('precision', am.precision) }
        ];
        var c3 = renderCard('جودة التنبيهات', rows3, 'تركيز: Precision (الدقة) أهم مؤشر للضجيج مقابل الإشارة.');
        // إذا لا توجد تنبيهات، لا نعتبرها سلبية تلقائياً (قد تكون فترة هادئة)
        if ((am.total_alerts || 0) === 0) c3.status = c3.status === 'bad' ? 'warn' : c3.status;
        tallyCard(c3.status);
        html += c3.html;
      }
      
      // 4. AI Quality (جديد)
      var aiQuality = res[3];
      if (aiQuality && aiQuality.metrics) {
        var aqm = aiQuality.metrics;
        var avgQpct = aqm.avg_quality != null ? (aqm.avg_quality * 100) : null; // 0..100
        var avgCpct = aqm.avg_confidence != null ? pct(aqm.avg_confidence) : null;
        var qualityScore = avgQpct != null ? avgQpct.toFixed(1) + '%' : '—';
        var confidenceScore = avgCpct != null ? avgCpct.toFixed(1) + '%' : '—';
        var rows4 = [
          { k: 'إجمالي Outputs', v: aqm.total_outputs != null ? aqm.total_outputs : '—', status: statusForMetric('total_outputs', aqm.total_outputs) },
          { k: 'متوسط الجودة', v: qualityScore, status: statusForMetric('avg_quality_pct', avgQpct) },
          { k: 'متوسط الثقة', v: confidenceScore, status: statusForMetric('avg_confidence_pct', avgCpct) }
        ];
        var c4 = renderCard('جودة الذكاء الاصطناعي', rows4, 'متوسط الجودة يعتمد على نتائج/مراجعات النظام خلال الفترة.');
        tallyCard(c4.status);
        html += c4.html;
        
        // إضافة breakdown حسب المهمة
        if (aqm.by_task && Object.keys(aqm.by_task).length > 0) {
          html += '<div class="stability-card card">';
          html += '<div class="stability-card-head">';
          html += '<h4 class="stability-card-title">جودة AI حسب المهمة</h4>';
          html += '<span class="stability-status ok">تفصيل</span>';
          html += '</div>';
          html += '<div class="stability-metrics">';
          for (var task in aqm.by_task) {
            var taskQuality = (aqm.by_task[task] * 100).toFixed(1) + '%';
            html += '<div class="stability-metric"><div class="k">' + escapeHtml(task) + '</div><div class="v">' + escapeHtml(taskQuality) + '</div></div>';
          }
          html += '</div></div>';
        }
      }
      
      cardsEl.innerHTML = html || '<p class="empty-msg">لا توجد بيانات</p>';
      var now = new Date().toLocaleString('ar-SA');
      setMeta('آخر تحديث: ' + now + ' · نطاق: آخر ' + hours + ' ساعة · الحالة: جيد ' + okCount + ' · تحذير ' + warnCount + ' · حرج ' + badCount);
    }).catch(function (err) {
      cardsEl.innerHTML = '<p class="empty-msg">خطأ: ' + escapeHtml(err.message || 'فشل التحميل') + '</p>';
      setMeta('—');
    });
  };

  window.initStabilityTab = function () {
    if (inited) return;
    inited = true;

    if (hoursEl) hoursEl.addEventListener('change', function () { window.loadStability(); });
    if (refreshBtn) refreshBtn.addEventListener('click', function () {
      if (window.clearTabCache) window.clearTabCache('stability');
      window.loadStability();
    });
  };
})();
