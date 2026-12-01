(function () {
  'use strict';
  var cp = window.CodePilot;
  cp.backendReviewService = {
    catalog: function () { return cp.api.request('/backend-review-rules'); },
    list: function (query) { return cp.api.request('/backend-reviews' + (query ? '?' + query : '')); },
    get: function (id) { return cp.api.request('/backend-reviews/' + encodeURIComponent(id) + '/report'); },
    create: function (body, key) { return cp.api.request('/backend-reviews', {method:'POST', headers:{'Idempotency-Key':key},body:JSON.stringify(body)}); },
    cancel: function (id) { return cp.api.request('/backend-reviews/' + encodeURIComponent(id) + '/cancel',{method:'POST'}); }
  };
})();
