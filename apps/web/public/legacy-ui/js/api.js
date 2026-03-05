/**
 * Basir-OSINT — عميل API
 * مع Timeout, Retry, و 401 handling محسّن
 */
(function () {
  'use strict';

  var BASE = (window.BASIR_CONFIG && window.BASIR_CONFIG.API_BASE) || '';
  var DEFAULT_TIMEOUT = 30000; // 30 ثانية
  var MAX_RETRIES = 2; // للطلبات idempotent فقط

  function getAuthToken() {
    return window.getAuthToken ? window.getAuthToken() : null;
  }

  function isIdempotent(method) {
    return method === 'GET' || method === 'HEAD' || method === 'OPTIONS';
  }

  function apiRequestWithRetry(path, opts, retryCount) {
    retryCount = retryCount || 0;
    opts = opts || {};
    var method = (opts.method || 'GET').toUpperCase();
    var headers = opts.headers || {};
    var body = opts.body;
    var timeout = opts.timeout || DEFAULT_TIMEOUT;
    
    if (typeof body === 'object' && !(body instanceof FormData) && !(body instanceof URLSearchParams)) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(body);
    }
    var token = getAuthToken();
    if (token) headers['Authorization'] = 'Bearer ' + token;

    var url = path.startsWith('http') ? path : BASE + path;
    
    // إنشاء AbortController للـ timeout
    var controller = new AbortController();
    var timeoutId = setTimeout(function () {
      controller.abort();
    }, timeout);

    return fetch(url, {
      method: method,
      headers: headers,
      body: body,
      signal: controller.signal
    }).then(function (res) {
      clearTimeout(timeoutId);
      
      if (!res.ok) {
        // معالجة 401 Unauthorized - إعادة توجيه لتسجيل الدخول
        if (res.status === 401) {
          // Auth disabled mode: do not show login UI
          if (window.BASIR_CONFIG && window.BASIR_CONFIG.AUTH_DISABLED) {
            var err0 = new Error('Unauthorized');
            err0.status = 401;
            throw err0;
          }
          // مسح الـ token المنتهي
          if (window.setAuthToken) window.setAuthToken(null);
          // إطلاق حدث logout أولاً لمسح البيانات
          if (window.onLogout) window.onLogout();
          // إظهار نافذة تسجيل الدخول مع رسالة خطأ
          if (window.showLoginModal) {
            window.showLoginModal('انتهت صلاحية الجلسة. يرجى تسجيل الدخول مرة أخرى.');
          }
          // إرجاع خطأ واضح
          var err = new Error('انتهت صلاحية الجلسة. يرجى تسجيل الدخول مرة أخرى.');
          err.status = 401;
          err.unauthorized = true;
          throw err;
        }
        
        // معالجة 403 Forbidden
        if (res.status === 403) {
          var err = new Error('ليس لديك صلاحية للوصول إلى هذا المورد.');
          err.status = 403;
          err.forbidden = true;
          throw err;
        }
        
        // معالجة 429 Too Many Requests (Rate limiting)
        if (res.status === 429) {
          var retryAfter = null;
          try { retryAfter = res.headers.get('Retry-After'); } catch (e) {}
          var msg = 'تم تجاوز حد الطلبات. يرجى المحاولة لاحقاً.';
          if (retryAfter) {
            msg += ' (Retry-After: ' + retryAfter + 's)';
          }
          var err = new Error(msg);
          err.status = 429;
          err.rateLimit = true;
          // إظهار Toast للمستخدم
          if (window.showToast) {
            window.showToast('⚠️ ' + msg, 'warning');
          }
          throw err;
        }
        
        // معالجة 503 Service Unavailable (AI Unavailable)
        if (res.status === 503) {
          var err = new Error('خدمة AI غير متاحة حالياً. سيتم استخدام Fallback Mode.');
          err.status = 503;
          err.serviceUnavailable = true;
          // إظهار Toast للمستخدم
          if (window.showToast) {
            window.showToast('⚠️ خدمة AI غير متاحة. سيتم استخدام Fallback Mode.', 'warning');
          }
          throw err;
        }
        
        // Retry للطلبات idempotent في حالة أخطاء 5xx أو network errors
        if (isIdempotent(method) && retryCount < MAX_RETRIES && (res.status >= 500 || res.status === 0)) {
          return new Promise(function (resolve, reject) {
            setTimeout(function () {
              apiRequestWithRetry(path, opts, retryCount + 1).then(resolve).catch(reject);
            }, 1000 * (retryCount + 1)); // Exponential backoff
          });
        }
        
        // نسخ الـ response clone قبل قراءته
        var responseClone = res.clone();
        // محاولة قراءة رسالة الخطأ من الـ response
        return res.json().then(function (errorData) {
          var err = new Error(errorData.detail || errorData.message || 'HTTP ' + res.status);
          err.status = res.status;
          err.response = responseClone;
          err.data = errorData;
          throw err;
        }).catch(function (jsonError) {
          // إذا فشل parsing JSON، نستخدم النص من الـ clone
          return responseClone.text().then(function (text) {
            var err = new Error(text || 'HTTP ' + res.status);
            err.status = res.status;
            err.response = responseClone;
            throw err;
          });
        });
      }
      var ct = res.headers.get('Content-Type') || '';
      if (ct.indexOf('application/json') !== -1) return res.json();
      return res.text();
    }).catch(function (error) {
      clearTimeout(timeoutId);
      
      // معالجة timeout
      if (error.name === 'AbortError') {
        var msg = 'انتهت مهلة الطلب. يرجى المحاولة مرة أخرى.';
        if (String(path || '').indexOf('/api/ai/trace/') !== -1) {
          msg = 'عرض Trace قد يستغرق وقتاً (خصوصاً للأحداث المجمّعة/الإنذار المبكر). انتظر قليلاً ثم أعد المحاولة.';
        }
        if (String(path || '').indexOf('/api/autopilot/apply') !== -1) {
          msg = 'تطبيق الاقتراحات قد يستغرق وقتاً (تلخيص، ربط مستندات…). قلّل عدد المحدد أو أعد المحاولة.';
        }
        var timeoutErr = new Error(msg);
        timeoutErr.status = 408;
        timeoutErr.timeout = true;
        throw timeoutErr;
      }
      
      // Retry للطلبات idempotent في حالة network errors
      if (isIdempotent(method) && retryCount < MAX_RETRIES) {
        return new Promise(function (resolve, reject) {
          setTimeout(function () {
            apiRequestWithRetry(path, opts, retryCount + 1).then(resolve).catch(reject);
          }, 1000 * (retryCount + 1)); // Exponential backoff
        });
      }
      
      throw error;
    });
  }

  window.apiRequest = function apiRequest(path, opts) {
    return apiRequestWithRetry(path, opts, 0);
  };

  // Helper: GET request
  window.api = window.api || {};
  window.api.get = function (path, opts) {
    opts = opts || {};
    opts.method = 'GET';
    return window.apiRequest(path, opts);
  };

  // Helper: POST request
  window.api.post = function (path, body, opts) {
    opts = opts || {};
    opts.method = 'POST';
    opts.body = body;
    return window.apiRequest(path, opts);
  };
})();
