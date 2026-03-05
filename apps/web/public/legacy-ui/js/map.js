/**
 * Basir-OSINT — الخريطة (Leaflet)
 * واجهة بسيطة ووظيفية: Heatmap + Click لعرض الأحداث
 */
(function () {
  'use strict';

  var map = null;
  var markers = [];
  var heatmapLayer = null;
  var eventsData = [];
  var inited = false;

  /**
   * تهيئة الخريطة
   */
  function initMap() {
    var container = document.getElementById('map-container');
    if (!container) return;

    // إنشاء الخريطة (مركز على الشرق الأوسط)
    map = L.map('map-container', {
      center: [25.0, 45.0], // الشرق الأوسط
      zoom: 5,
      zoomControl: true,
      attributionControl: true
    });

    // إضافة خريطة الأساس (OpenStreetMap)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 18
    }).addTo(map);

    // RTL support للخريطة (فقط للاتجاه، لا display)
    if (document.dir === 'rtl') {
      map.getContainer().setAttribute('dir', 'rtl');
    }

    inited = true;
    loadEvents();
  }

  /**
   * جلب الأحداث من API
   */
  async function loadEvents() {
    try {
      var response;

      try {
        // الخريطة قد تكون أثقل من باقي التبويبات، لذلك نستخدم timeout أطول.
        response = await window.apiRequest('/events/cluster?per_page=100', { method: 'GET', timeout: 90000 });
      } catch (firstErr) {
        // fallback عند المهلة/الضغط: تقليل حجم الصفحة للمحاولة السريعة.
        if (firstErr && (firstErr.timeout || firstErr.status === 408)) {
          response = await window.apiRequest('/events/cluster?per_page=50', { method: 'GET', timeout: 45000 });
        } else {
          throw firstErr;
        }
      }

      if (response && response.events) {
        eventsData = response.events;
        renderMap();
      } else {
        showError('لا توجد أحداث لعرضها');
      }
    } catch (error) {
      console.error('خطأ في جلب الأحداث:', error);
      showError('فشل جلب الأحداث: ' + (error.message || 'خطأ غير معروف'));
    }
  }

  /**
   * خريطة المواقع المعروفة (بدون geocoding)
   */
  /** خريطة المواقع المعروفة (بدون geocoding) — متوافقة مع entities و geographic_locations من API */
  var knownLocations = {
    'سوريا': { lat: 34.8021, lng: 38.9968 },
    'سورية': { lat: 34.8021, lng: 38.9968 },
    'دمشق': { lat: 33.5138, lng: 36.2765 },
    'حلب': { lat: 36.2021, lng: 37.1343 },
    'حمص': { lat: 34.7328, lng: 36.7131 },
    'اللاذقية': { lat: 35.5312, lng: 35.7811 },
    'درعا': { lat: 32.6189, lng: 36.1023 },
    'العراق': { lat: 33.2232, lng: 43.6793 },
    'بغداد': { lat: 33.3152, lng: 44.3661 },
    'لبنان': { lat: 33.8547, lng: 35.8623 },
    'بيروت': { lat: 33.8938, lng: 35.5018 },
    'الأردن': { lat: 30.5852, lng: 36.2384 },
    'عمان': { lat: 31.9539, lng: 35.9106 },
    'مصر': { lat: 26.0975, lng: 31.2357 },
    'القاهرة': { lat: 30.0444, lng: 31.2357 },
    'السعودية': { lat: 23.8859, lng: 45.0792 },
    'الرياض': { lat: 24.7136, lng: 46.6753 },
    'الإمارات': { lat: 24.4539, lng: 54.3773 },
    'أبوظبي': { lat: 24.4539, lng: 54.3773 },
    'دبي': { lat: 25.2048, lng: 55.2708 },
    'قطر': { lat: 25.3548, lng: 51.1839 },
    'الدوحة': { lat: 25.2854, lng: 51.5310 },
    'الكويت': { lat: 29.3117, lng: 47.4818 },
    'البحرين': { lat: 26.0667, lng: 50.5577 },
    'المنامة': { lat: 26.2285, lng: 50.5860 },
    'عُمان': { lat: 21.4735, lng: 55.9754 },
    'مسقط': { lat: 23.5880, lng: 58.3829 },
    'اليمن': { lat: 15.5527, lng: 48.5164 },
    'صنعاء': { lat: 15.3694, lng: 44.1910 },
    'فلسطين': { lat: 31.9522, lng: 35.2332 },
    'غزة': { lat: 31.3547, lng: 34.3088 },
    'القدس': { lat: 31.7683, lng: 35.2137 },
    'رام الله': { lat: 31.9038, lng: 35.2040 },
    'الضفة الغربية': { lat: 31.9522, lng: 35.2332 },
    'إسرائيل': { lat: 31.0461, lng: 34.8516 },
    'إيران': { lat: 32.4279, lng: 53.6880 },
    'طهران': { lat: 35.6892, lng: 51.3890 },
    'تركيا': { lat: 38.9637, lng: 35.2433 },
    'أنقرة': { lat: 39.9334, lng: 32.8597 },
    'إسطنبول': { lat: 41.0082, lng: 28.9784 },
    'روسيا': { lat: 61.5240, lng: 105.3188 },
    'موسكو': { lat: 55.7558, lng: 37.6173 },
    'أوكرانيا': { lat: 48.3794, lng: 31.1656 },
    'كييف': { lat: 50.4501, lng: 30.5234 },
    'الصين': { lat: 35.8617, lng: 104.1954 },
    'بكين': { lat: 39.9042, lng: 116.4074 },
    'الولايات المتحدة': { lat: 37.0902, lng: -95.7129 },
    'أميركا': { lat: 37.0902, lng: -95.7129 },
    'واشنطن': { lat: 38.9072, lng: -77.0369 },
    'بريطانيا': { lat: 55.3781, lng: -3.4360 },
    'لندن': { lat: 51.5074, lng: -0.1278 },
    'فرنسا': { lat: 46.2276, lng: 2.2137 },
    'باريس': { lat: 48.8566, lng: 2.3522 },
    'ألمانيا': { lat: 51.1657, lng: 10.4515 },
    'برلين': { lat: 52.5200, lng: 13.4050 },
    'ليبيا': { lat: 26.3351, lng: 17.2283 },
    'تونس': { lat: 33.8869, lng: 9.5375 },
    'الجزائر': { lat: 28.0339, lng: 1.6596 },
    'المغرب': { lat: 31.7917, lng: -7.0926 },
    'السودان': { lat: 12.8628, lng: 30.2176 }
  };

  /**
   * الحصول على إحداثيات موقع (من المعروف أو من البيانات)
   */
  function getLocationCoords(loc) {
    // إذا كانت هناك إحداثيات مباشرة
    if (loc.latitude && loc.longitude) {
      return { lat: loc.latitude, lng: loc.longitude };
    }

    // البحث في المواقع المعروفة
    var nameRaw = (loc.name || '').trim();
    var name = (window.toArabicLocationName ? window.toArabicLocationName(nameRaw) : nameRaw);
    if (name && knownLocations[name]) {
      return knownLocations[name];
    }

    // محاولة مطابقة جزئية
    for (var knownName in knownLocations) {
      if (name.includes(knownName) || knownName.includes(name)) {
        return knownLocations[knownName];
      }
    }

    return null;
  }

  /**
   * عرض الأحداث على الخريطة
   */
  function renderMap() {
    if (!map || !inited) return;

    // مسح العلامات السابقة
    markers.forEach(function (marker) {
      map.removeLayer(marker);
    });
    markers = [];

    // جمع المواقع الجغرافية
    var locationData = {};
    var heatmapPoints = [];

    eventsData.forEach(function (event) {
      var locations = event.geographic_locations || [];
      
      // إذا لم تكن هناك مواقع، محاولة استخراج من metadata
      if (locations.length === 0) {
        var metadata = event.metadata || {};
        if (metadata.location) {
          locations = [{
            name: metadata.location,
            confidence: 0.5
          }];
        }
      }

      // إذا لم تكن هناك مواقع، محاولة من entities
      if (locations.length === 0) {
        var entities = event.entities || [];
        entities.forEach(function (entity) {
          if (typeof entity === 'string' && knownLocations[entity]) {
            locations.push({
              name: entity,
              confidence: 0.3
            });
          }
        });
      }

      locations.forEach(function (loc) {
        var coords = getLocationCoords(loc);
        if (!coords) {
          return; // تخطي إذا لم نجد إحداثيات
        }

        var lat = coords.lat;
        var lng = coords.lng;
        var rawName = loc.name || 'موقع غير معروف';
        var name = window.toArabicLocationName ? window.toArabicLocationName(rawName) : rawName;

        // تجميع الأحداث حسب الموقع
        var key = lat.toFixed(2) + ',' + lng.toFixed(2); // تقريب لتجميع قريب
        if (!locationData[key]) {
          locationData[key] = {
            lat: lat,
            lng: lng,
            name: name,
            events: [],
            count: 0
          };
        }
        locationData[key].events.push(event);
        locationData[key].count += 1;

        // إضافة نقطة للـ Heatmap
        heatmapPoints.push([lat, lng, 1]);
      });
    });

    // إنشاء Heatmap Layer (بسيط باستخدام Circles)
    if (heatmapLayer) {
      map.removeLayer(heatmapLayer);
    }

    var heatmapGroup = L.layerGroup();
    
    Object.values(locationData).forEach(function (loc) {
      // حجم الدائرة حسب عدد الأحداث
      var radius = Math.min(10 + (loc.count * 5), 50);
      var intensity = Math.min(loc.count / 10, 1.0);

      // لون حسب الكثافة
      var color = intensity > 0.7 ? '#ef4444' : intensity > 0.4 ? '#f59e0b' : '#3b82f6';

      var circle = L.circleMarker([loc.lat, loc.lng], {
        radius: radius,
        fillColor: color,
        color: '#fff',
        weight: 2,
        opacity: 0.8,
        fillOpacity: 0.6
      });

      // Popup مع معلومات الموقع
      var popupContent = '<div class="map-popup">' +
        '<strong>' + escapeHtml(loc.name) + '</strong><br>' +
        '<span>' + loc.count + ' حدث</span>' +
        '</div>';

      circle.bindPopup(popupContent);

      // Click event: عرض قائمة الأحداث
      circle.on('click', function () {
        showEventsList(loc.events, loc.name);
      });

      heatmapGroup.addLayer(circle);
    });

    heatmapLayer = heatmapGroup;
    heatmapLayer.addTo(map);

    // إذا كانت هناك نقاط، ضبط View
    if (Object.keys(locationData).length > 0) {
      var bounds = Object.values(locationData).map(function (loc) {
        return [loc.lat, loc.lng];
      });
      map.fitBounds(bounds, { padding: [50, 50] });
    }
  }

  /**
   * عرض قائمة الأحداث عند Click على منطقة
   */
  function showEventsList(events, locationName) {
    // إنشاء modal بسيط
    var modal = document.createElement('div');
    modal.className = 'map-events-modal';
    modal.innerHTML = '<div class="map-events-modal-content">' +
      '<div class="map-events-modal-header">' +
      '<h3>أحداث في: ' + escapeHtml(locationName) + '</h3>' +
      '<button class="map-events-modal-close" onclick="this.closest(\'.map-events-modal\').remove()">×</button>' +
      '</div>' +
      '<div class="map-events-modal-body" id="map-events-list"></div>' +
      '</div>';

    document.body.appendChild(modal);

    // عرض الأحداث
    var listEl = document.getElementById('map-events-list');
    if (events.length === 0) {
      listEl.innerHTML = '<p class="empty-msg">لا توجد أحداث في هذا الموقع</p>';
      return;
    }

    events.forEach(function (event) {
      var eventCard = document.createElement('div');
      eventCard.className = 'map-event-card';
      
      var statusClass = 'status-' + (event.status || 'emerging');
      var confidence = Math.round((event.confidence_score || 0) * 100);

      var summary = (event.description || event.summary || '').slice(0, 300);
      if (summary.length >= 300) summary += '…';

      eventCard.innerHTML = '<div class="map-event-header">' +
        '<strong>' + escapeHtml(event.title || 'بدون عنوان') + '</strong>' +
        '<span class="map-event-status ' + statusClass + '">' + getStatusText(event.status) + '</span>' +
        '</div>' +
        '<div class="map-event-summary">' + escapeHtml(summary) + '</div>' +
        '<div class="map-event-meta">' +
        '<span>الثقة: ' + confidence + '%</span>' +
        '<span>المصادر: ' + (event.source_count || 0) + '</span>' +
        '</div>';

      // Click على الحدث: فتح modal مع محتوى المستندات
      eventCard.addEventListener('click', function () {
        openEventDocumentsModal(event);
        modal.remove();
      });

      listEl.appendChild(eventCard);
    });

    // إغلاق عند Click خارج Modal
    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        modal.remove();
      }
    });
  }

  /**
   * نص الحالة
   */
  function getStatusText(status) {
    var statusMap = {
      'emerging': 'ناشئ',
      'active': 'نشط',
      'escalating': 'متصاعد',
      'resolved': 'محلول',
      'archived': 'مؤرشف'
    };
    return statusMap[status] || status;
  }

  /**
   * فتح modal مع محتوى المستندات المرتبطة بالحدث
   */
  function openEventDocumentsModal(event) {
    // استخدام نفس modal المستندات
    if (window.openDocumentModal && event.documents && event.documents.length > 0) {
      // فتح أول مستند
      window.openDocumentModal(event.documents[0]);
    } else {
      // إنشاء modal بسيط لعرض محتوى الحدث
      var modal = document.createElement('div');
      modal.className = 'document-modal open';
      modal.innerHTML = '<div class="document-modal-content">' +
        '<div class="document-modal-header">' +
        '<h3>' + escapeHtml(event.title || 'حدث') + '</h3>' +
        '<button class="document-modal-close" onclick="this.closest(\'.document-modal\').classList.remove(\'open\')">×</button>' +
        '</div>' +
        '<div class="document-modal-body">' +
        '<div class="document-meta">' +
        '<span>المصدر: ' + (event.source_count || 0) + ' مصدر</span>' +
        '<span>الثقة: ' + Math.round((event.confidence_score || 0) * 100) + '%</span>' +
        '</div>' +
        '<div class="document-content">' +
        '<p>' + escapeHtml(event.description || event.summary || 'لا يوجد محتوى') + '</p>' +
        '</div>' +
        '</div>' +
        '</div>';

      document.body.appendChild(modal);

      // إغلاق عند click خارج
      modal.addEventListener('click', function (e) {
        if (e.target === modal) {
          modal.classList.remove('open');
          setTimeout(function () { modal.remove(); }, 300);
        }
      });
    }
  }

  /**
   * Escape HTML
   */
  function escapeHtml(text) {
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  /**
   * عرض خطأ
   */
  function showError(message) {
    var container = document.getElementById('map-container');
    if (container) {
      container.innerHTML = '<p class="empty-msg error">' + escapeHtml(message) + '</p>';
    }
  }

  /**
   * تهيئة Tab
   */
  window.initMapTab = function () {
    if (inited) return;
    initMap();
  };

  /**
   * تحديث البيانات (يمكن استدعاؤها من الخارج)
   */
  window.refreshMap = function () {
    if (inited) {
      loadEvents();
    }
  };
})();
