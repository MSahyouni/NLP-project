/**
 * Basir-OSINT — المصادقة
 */
(function () {
  'use strict';

  var KEY = 'auth_token';
  var AUTH_DISABLED = !!(window.BASIR_CONFIG && window.BASIR_CONFIG.AUTH_DISABLED);

  window.getAuthToken = function () {
    if (AUTH_DISABLED) return 'AUTH_DISABLED';
    return localStorage.getItem(KEY);
  };

  window.setAuthToken = function (token) {
    if (AUTH_DISABLED) return;
    if (token) localStorage.setItem(KEY, token);
    else localStorage.removeItem(KEY);
  };

  window.isAuthenticated = function () {
    if (AUTH_DISABLED) return true;
    return !!localStorage.getItem(KEY);
  };

  window.logout = function () {
    if (AUTH_DISABLED) {
      // In auth-disabled mode, logout just reloads the app state.
      if (window.onLogout) window.onLogout();
      return;
    }
    localStorage.removeItem(KEY);
    if (window.onLogout) window.onLogout();
  };

  window.login = function (username, password) {
    if (AUTH_DISABLED) {
      // No-op: login not required.
      if (window.onLogin) window.onLogin();
      return Promise.resolve({ access_token: 'AUTH_DISABLED', role: 'admin' });
    }
    return window.apiRequest('/auth/login', {
      method: 'POST',
      body: { username: username, password: password }
    }).then(function (data) {
      var t = data && data.access_token;
      if (!t) throw new Error('لا يوجد token');
      window.setAuthToken(t);
      
      // استخراج role من response أو من JWT
      var userRole = data.role || 'viewer';
      if (window.updateUserRole) {
        window.updateUserRole(userRole);
      }
      
      if (window.hideLoginModal) window.hideLoginModal();
      if (window.onLogin) window.onLogin();
      return data;
    });
  };
  
  /**
   * استخراج role من JWT token
   */
  window.getUserRole = function () {
    try {
      if (AUTH_DISABLED) return 'admin';
      var token = window.getAuthToken();
      if (!token) return null;
      
      // Decode JWT (base64)
      var payload = token.split('.')[1];
      if (!payload) return null;
      
      var decoded = JSON.parse(atob(payload));
      return decoded.role || decoded.roles?.[0] || null;
    } catch (e) {
      return null;
    }
  };
})();
