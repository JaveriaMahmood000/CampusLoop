/* CampusLoop front end (vanilla JavaScript).
   The page is a single HTML file. This script switches between views using the
   URL hash (#dashboard, #explore, ...) and talks to the FastAPI backend. */

(function () {
  'use strict';

  // ------------------------------------------------------------------
  // Settings and state
  // ------------------------------------------------------------------
  const ROLE_VIEWS = {
    student: ['dashboard', 'explore', 'report', 'track'],
    faculty: ['dashboard', 'explore', 'report', 'track'],
    admin: ['dashboard', 'explore', 'claims'],
  };

  const TITLES = {
    dashboard: 'Dashboard',
    explore: 'Explore items',
    report: 'Report an item',
    track: 'Track my claims',
    claims: 'Review claims',
  };


  const FIELD_LABELS = {
    title: 'Item name', description: 'Description', category: 'Category',
    location: 'Campus location', report_date: 'Date', contact_name: 'Your name',
    contact_email: 'University email', claimant_name: 'Your name',
    claimant_email: 'University email', explanation: 'Explanation',
    identifying_details: 'Identifying details',
  };

  const state = {
    role: readStorage('campusloop-role') || 'student',
    meta: { categories: [], locations: [] },
    filters: { search: '', category: '', report_type: '', status: '' },
    claimFilter: '',
    reportType: 'Lost',
    itemsById: {},
    claimant: { name: '', email: '' },
    renderId: 0,
  };
  if (!ROLE_VIEWS[state.role]) state.role = 'student';

  const view = document.getElementById('view');

  function readStorage(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }
  function writeStorage(key, value) {
    try { window.localStorage.setItem(key, value); } catch (e) { /* storage unavailable */ }
  }

  // ------------------------------------------------------------------
  // Small helpers
  // ------------------------------------------------------------------
  const ICONS = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    plus: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    pin: '<path d="M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    tag: '<path d="M3 12V4a1 1 0 011-1h8l9 9-9 9z"/><circle cx="8" cy="8" r="1.5"/>',
    box: '<path d="M3 7l9-4 9 4-9 4z"/><path d="M3 7v10l9 4 9-4V7M12 11v10"/>',
    alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    undo: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 010 12h-3"/>',
    inbox: '<path d="M3 13l3-8h12l3 8v6a1 1 0 01-1 1H4a1 1 0 01-1-1z"/><path d="M3 13h5l1 3h6l1-3h5"/>',
  };

  function icon(name) {
    return '<svg viewBox="0 0 24 24" class="icon" aria-hidden="true">' + (ICONS[name] || '') + '</svg>';
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function fmtDate(text) {
    if (!text) return '';
    const d = new Date(String(text).slice(0, 10) + 'T00:00:00');
    return isNaN(d) ? text : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  }

  function todayText() {
    const d = new Date();
    const pad = function (n) { return String(n).padStart(2, '0'); };
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  }

  function toast(message, kind) {
    const box = document.getElementById('toasts');
    const el = document.createElement('div');
    el.className = 'toast' + (kind === 'error' ? ' error' : '');
    el.textContent = message;
    box.appendChild(el);
    setTimeout(function () { el.remove(); }, kind === 'error' ? 6500 : 4500);
  }

  // ------------------------------------------------------------------
  // API access
  // ------------------------------------------------------------------
  class ApiError extends Error {
    constructor(message, fields) {
      super(message);
      this.fields = fields || [];
    }
  }

  function describeValidationError(e) {
    switch (e.type) {
      case 'string_pattern_mismatch': return 'enter a valid email address.';
      case 'string_too_short': return 'must be at least ' + (e.ctx && e.ctx.min_length) + ' characters.';
      case 'string_too_long': return 'must be at most ' + (e.ctx && e.ctx.max_length) + ' characters.';
      case 'missing': return 'is required.';
      case 'date_from_datetime_parsing':
      case 'date_parsing':
      case 'date_type': return 'enter a valid date.';
      default: return String(e.msg || 'is not valid.').replace(/^Value error, /, '');
    }
  }

  async function api(path, options) {
    options = options || {};
    const headers = Object.assign({ 'X-Role': state.role }, options.headers || {});
    if (options.body) headers['Content-Type'] = 'application/json';

    let response;
    try {
      response = await fetch(path, Object.assign({}, options, { headers: headers }));
    } catch (networkError) {
      throw new ApiError('Cannot reach the server. Check that the application is running.');
    }

    let data = null;
    try { data = await response.json(); } catch (e) { /* no JSON body */ }

    if (!response.ok) {
      if (data && Array.isArray(data.detail)) {
        const fields = data.detail.map(function (e) {
          const name = e.loc[e.loc.length - 1];
          return { name: name, message: (FIELD_LABELS[name] || name) + ': ' + describeValidationError(e) };
        });
        throw new ApiError(fields.map(function (f) { return f.message; }).join(' '), fields);
      }
      throw new ApiError((data && data.detail) || 'Request failed (' + response.status + ').');
    }
    return data;
  }

  function post(path, body) {
    return api(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
  }

  function showFormError(box, form, error) {
    box.textContent = error.message;
    box.hidden = false;
    (error.fields || []).forEach(function (f) {
      const input = form.elements[f.name];
      if (input) input.setAttribute('aria-invalid', 'true');
    });
  }

  function clearFormError(box, form) {
    box.hidden = true;
    box.textContent = '';
    Array.prototype.forEach.call(form.elements, function (el) { el.removeAttribute('aria-invalid'); });
  }

  // ------------------------------------------------------------------
  // Reusable markup
  // ------------------------------------------------------------------
  function typeBadge(item) {
    return '<span class="badge badge-' + item.report_type.toLowerCase() + '">' + esc(item.report_type) + '</span>';
  }

  function statusBadge(status) {
    return '<span class="badge badge-' + String(status).toLowerCase() + '">' + esc(status) + '</span>';
  }

  function emptyState(iconName, title, text, actionHtml) {
    return '<div class="card empty">' + icon(iconName) + '<h3>' + esc(title) + '</h3><p>' + esc(text) + '</p>' +
      (actionHtml || '') + '</div>';
  }

  function errorState(error) {
    return emptyState('alert', 'Something went wrong', error.message,
      '<button class="btn btn-secondary" data-action="retry">Try again</button>');
  }

  function itemCard(item) {
    const isFound = item.report_type === 'Found';
    const isAdmin = state.role === 'admin';
    let action = '';

    if (isFound && item.status === 'Open' && !isAdmin) {
      action = '<button class="btn btn-primary btn-sm" data-claim="' + item.id + '">Claim this item</button>';
    } else if (isFound && isAdmin && item.pending_claims > 0) {
      action = '<a class="btn btn-secondary btn-sm" href="#claims">' + item.pending_claims +
        (item.pending_claims === 1 ? ' claim' : ' claims') + ' to review</a>';
    } else if (!isFound && item.contact_email) {
      action = '<a href="mailto:' + esc(item.contact_email) + '">Contact ' + esc(item.contact_name) + '</a>';
    }

    return '<article class="card item-card">' +
      '<div class="item-top">' + '<div class="badges">' + typeBadge(item) + statusBadge(item.status) + '</div></div>' +
      '<h3 class="item-title">' + esc(item.title) + '</h3>' +
      '<p class="item-desc">' + esc(item.description) + '</p>' +
      '<ul class="item-meta">' +
        '<li>' + icon('pin') + esc(item.location) + '</li>' +
        '<li>' + icon('tag') + esc(item.category) + '</li>' +
        '<li>' + icon('calendar') + (isFound ? 'Found ' : 'Lost ') + esc(fmtDate(item.report_date)) + '</li>' +
      '</ul>' +
      '<div class="item-foot"><span>Reported by ' + esc(item.contact_name) + ' (' + esc(item.reported_by) + ')</span>' +
      action + '</div>' +
      '</article>';
  }

  function rememberItems(items) {
    items.forEach(function (item) { state.itemsById[item.id] = item; });
  }

  function optionsHtml(values, selected, firstLabel) {
    let html = firstLabel ? '<option value="">' + esc(firstLabel) + '</option>' : '';
    values.forEach(function (v) {
      html += '<option value="' + esc(v) + '"' + (v === selected ? ' selected' : '') + '>' + esc(v) + '</option>';
    });
    return html;
  }

  // ------------------------------------------------------------------
  // Views
  // ------------------------------------------------------------------
  async function renderDashboard(token) {
    const stats = await api('/api/stats');
    if (token !== state.renderId) return;
    rememberItems(stats.recent_items);

    const cards = [
      ['box', 'navy', stats.total_items, 'Total reported items'],
      ['alert', 'amber', stats.unresolved_lost, 'Unresolved lost items'],
      ['check', 'teal', stats.available_found, 'Found items available'],
      ['undo', 'green', stats.returned, 'Returned to owners'],
      ['clock', 'blue', stats.pending_claims, 'Pending claims'],
    ];

    let html = '<div class="stat-grid">';
    cards.forEach(function (c) {
      html += '<div class="card stat"><div class="stat-icon ' + c[1] + '">' + icon(c[0]) + '</div>' +
        '<div><div class="stat-value">' + c[2] + '</div><div class="stat-label">' + c[3] + '</div></div></div>';
    });
    html += '</div>';

    if (state.role === 'admin') {
      if (stats.pending_claims > 0) {
        html += '<div class="notice"><span><strong>' + stats.pending_claims + '</strong> ' +
          (stats.pending_claims === 1 ? 'claim is' : 'claims are') + ' waiting for review.</span>' +
          '<a class="btn btn-primary btn-sm" href="#claims">Review claims</a></div>';
      }
      if (stats.awaiting_return > 0) {
        html += '<div class="notice"><span><strong>' + stats.awaiting_return + '</strong> approved ' +
          (stats.awaiting_return === 1 ? 'item is' : 'items are') + ' ready to be handed back.</span>' +
          '<a class="btn btn-secondary btn-sm" href="#claims">Open claims</a></div>';
      }
    }

    html += '<div class="section-head"><h2>Recently reported</h2><a href="#explore">View all items</a></div>';
    if (stats.recent_items.length === 0) {
      html += emptyState('inbox', 'No reports yet', 'Reported belongings will appear here.');
    } else {
      html += '<div class="card list">';
      stats.recent_items.forEach(function (item) {
        html += '<div class="list-row"><div class="badges">' + typeBadge(item) + '</div>' +
          '<div class="list-main"><div class="list-title">' + esc(item.title) + '</div>' +
          '<div class="list-sub">' + esc(item.location) + ' &middot; ' + esc(fmtDate(item.report_date)) + '</div></div>' +
          statusBadge(item.status) + '</div>';
      });
      html += '</div>';
    }
    view.innerHTML = html;
  }

  async function renderExplore(token) {
    const f = state.filters;
    view.innerHTML =
      '<p class="lead">Search reported belongings by name, description or campus location, then narrow the list with the filters.</p>' +
      '<form class="card filters" id="filters" role="search">' +
        '<div class="field"><label for="f-search">Search</label>' +
          '<input id="f-search" type="search" placeholder="e.g. calculator, library, black" value="' + esc(f.search) + '"></div>' +
        '<div class="field"><label for="f-category">Category</label><select id="f-category">' +
          optionsHtml(state.meta.categories, f.category, 'All categories') + '</select></div>' +
        '<div class="field"><label for="f-type">Report type</label><select id="f-type">' +
          optionsHtml(['Lost', 'Found'], f.report_type, 'Lost and found') + '</select></div>' +
        '<div class="field"><label for="f-status">Status</label><select id="f-status">' +
          optionsHtml(['Open', 'Claimed', 'Returned'], f.status, 'Any status') + '</select></div>' +
        '<button type="button" class="btn btn-secondary" id="f-reset">Clear</button>' +
      '</form>' +
      '<div id="results"><p class="loading">Loading items…</p></div>';

    const form = document.getElementById('filters');
    form.addEventListener('submit', function (e) { e.preventDefault(); });

    let timer = null;
    document.getElementById('f-search').addEventListener('input', function (e) {
      state.filters.search = e.target.value;
      clearTimeout(timer);
      timer = setTimeout(loadResults, 300);
    });
    [['f-category', 'category'], ['f-type', 'report_type'], ['f-status', 'status']].forEach(function (pair) {
      document.getElementById(pair[0]).addEventListener('change', function (e) {
        state.filters[pair[1]] = e.target.value;
        loadResults();
      });
    });
    document.getElementById('f-reset').addEventListener('click', function () {
      state.filters = { search: '', category: '', report_type: '', status: '' };
      renderCurrent();
    });

    await loadResults();

    async function loadResults() {
      const params = new URLSearchParams();
      Object.keys(state.filters).forEach(function (key) {
        if (state.filters[key].trim()) params.set(key, state.filters[key].trim());
      });
      const box = document.getElementById('results');
      try {
        const items = await api('/api/items' + (params.toString() ? '?' + params : ''));
        if (token !== state.renderId || !document.getElementById('results')) return;
        rememberItems(items);
        const filtered = params.toString() !== '';

        if (items.length === 0) {
          box.innerHTML = filtered
            ? emptyState('search', 'No items match your search', 'Try a different word or clear the filters.',
                '<button class="btn btn-secondary" data-action="clear-filters">Clear filters</button>')
            : emptyState('inbox', 'Nothing has been reported yet', 'Be the first to report a lost or found item.',
                state.role === 'admin' ? '' : '<a class="btn btn-primary" href="#report">Report an item</a>');
          return;
        }
        box.innerHTML = '<p class="result-count" aria-live="polite">' + items.length +
          (items.length === 1 ? ' item' : ' items') + (filtered ? ' match your filters' : ' reported') +
          ', newest first</p><div class="item-grid">' + items.map(itemCard).join('') + '</div>';
      } catch (error) {
        if (token === state.renderId && box) box.innerHTML = errorState(error);
      }
    }
  }

  function renderReport() {
    const lost = state.reportType === 'Lost';
    view.innerHTML =
      '<p class="lead">Tell us what you lost or found. Use your university email so people can reach you.</p>' +
      '<div class="type-toggle" role="group" aria-label="Report type">' +
        '<button type="button" class="type-option" data-type="Lost" aria-pressed="' + lost + '"><strong>I lost something</strong><span>Create a lost item report</span></button>' +
        '<button type="button" class="type-option" data-type="Found" aria-pressed="' + !lost + '"><strong>I found something</strong><span>Help the owner claim it</span></button>' +
      '</div>' +
      '<form class="card form-card" id="report-form" novalidate>' +
        '<div class="form-grid">' +
          '<div class="field full"><label for="r-title">Item name</label>' +
            '<input id="r-title" name="title" type="text" maxlength="100" required placeholder="e.g. Blue backpack"></div>' +
          '<div class="field"><label for="r-category">Category</label><select id="r-category" name="category" required>' +
            optionsHtml(state.meta.categories, '', 'Select a category') + '</select></div>' +
          '<div class="field"><label for="r-location">Campus location</label><select id="r-location" name="location" required>' +
            optionsHtml(state.meta.locations, '', 'Select a location') + '</select></div>' +
          '<div class="field"><label for="r-date" id="r-date-label">' + (lost ? 'Date lost' : 'Date found') + '</label>' +
            '<input id="r-date" name="report_date" type="date" required max="' + todayText() + '" value="' + todayText() + '"></div>' +
          '<div class="field"><label for="r-name">Your name</label>' +
            '<input id="r-name" name="contact_name" type="text" maxlength="80" required autocomplete="name" value="' + esc(state.claimant.name) + '"></div>' +
          '<div class="field full"><label for="r-email">University email</label>' +
            '<input id="r-email" name="contact_email" type="email" maxlength="120" required autocomplete="email" value="' + esc(state.claimant.email) + '">' +
            '<span class="hint" id="r-email-hint">' + (lost
              ? 'Shown on your report so the person who finds it can contact you.'
              : 'Kept private. Only administrators can see it.') + '</span></div>' +
          '<div class="field full"><label for="r-description">Description</label>' +
            '<textarea id="r-description" name="description" rows="4" maxlength="1000" required placeholder="' +
            (lost ? 'Colour, brand, marks, where you last had it…' : 'Colour, brand, condition, where you found it. Leave out details only the owner would know.') +
            '"></textarea></div>' +
        '</div>' +
        '<p class="form-error" id="report-error" role="alert" hidden></p>' +
        '<div class="form-actions"><a class="btn btn-secondary" href="#explore">Cancel</a>' +
        '<button type="submit" class="btn btn-primary" id="report-submit">' + (lost ? 'Submit lost report' : 'Submit found report') + '</button></div>' +
      '</form>';

    const form = document.getElementById('report-form');
    const errorBox = document.getElementById('report-error');
    form.addEventListener('input', function () { clearFormError(errorBox, form); });

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      clearFormError(errorBox, form);
      if (!form.reportValidity()) return;

      const body = Object.fromEntries(new FormData(form).entries());
      body.report_type = state.reportType;
      const button = document.getElementById('report-submit');
      button.disabled = true;
      try {
        await post('/api/items', body);
        state.claimant = { name: body.contact_name, email: body.contact_email };
        state.filters = { search: '', category: '', report_type: '', status: '' };
        toast((body.report_type === 'Lost' ? 'Lost' : 'Found') + ' report submitted.');
        location.hash = '#explore';
      } catch (error) {
        showFormError(errorBox, form, error);
        button.disabled = false;
      }
    });
  }

  async function renderTrack(token) {
    view.innerHTML =
      '<p class="lead">Enter the email address you used on your claim to see its status.</p>' +
      '<form class="card filters" id="track-form" style="grid-template-columns: minmax(220px, 1fr) auto;">' +
        '<div class="field"><label for="t-email">University email</label>' +
          '<input id="t-email" type="email" required value="' + esc(state.claimant.email) + '"></div>' +
        '<button type="submit" class="btn btn-primary">Show my claims</button>' +
      '</form>' +
      '<div id="track-results"></div>';

    const form = document.getElementById('track-form');
    const box = document.getElementById('track-results');

    async function lookup() {
      const email = document.getElementById('t-email').value.trim();
      if (!email) return;
      state.claimant.email = email;
      box.innerHTML = '<p class="loading">Looking up claims…</p>';
      try {
        const claims = await api('/api/claims?email=' + encodeURIComponent(email));
        if (token !== state.renderId) return;
        if (claims.length === 0) {
          box.innerHTML = emptyState('inbox', 'No claims found', 'No claims were submitted with this email address.',
            '<a class="btn btn-primary" href="#explore">Browse found items</a>');
          return;
        }
        box.innerHTML = '<div class="claim-list">' + claims.map(function (c) {
          let note = 'Waiting for an administrator to review your claim.';
          if (c.status === 'Approved') {
            note = c.item_status === 'Returned'
              ? 'Approved. The item has been returned to you.'
              : 'Approved. Visit the administration office to collect the item.';
          } else if (c.status === 'Rejected') {
            note = 'This claim was not approved.';
          }
          return '<article class="card claim-card"><div class="claim-head"><div><h3>' + esc(c.item_title) + '</h3>' +
            '<div class="claim-sub">' + esc(c.item_location) + ' &middot; submitted ' + esc(fmtDate(c.created_at)) + '</div></div>' +
            statusBadge(c.status) + '</div><p>' + esc(note) + '</p></article>';
        }).join('') + '</div>';
      } catch (error) {
        if (token === state.renderId) box.innerHTML = errorState(error);
      }
    }

    form.addEventListener('submit', function (e) { e.preventDefault(); if (form.reportValidity()) lookup(); });
    if (state.claimant.email) lookup();
  }

  async function renderClaims(token) {
    const filters = ['', 'Pending', 'Approved', 'Rejected'];
    const params = state.claimFilter ? '?status=' + state.claimFilter : '';
    const claims = await api('/api/admin/claims' + params);
    if (token !== state.renderId) return;

    let html = '<p class="lead">Read each ownership explanation before deciding. Approving a claim marks the item as claimed and rejects every other pending claim for it.</p>' +
      '<div class="chips" role="group" aria-label="Filter claims by status">';
    filters.forEach(function (name) {
      html += '<button type="button" class="chip" data-claim-filter="' + name + '" aria-pressed="' +
        (state.claimFilter === name) + '">' + (name || 'All claims') + '</button>';
    });
    html += '</div>';

    if (claims.length === 0) {
      html += emptyState('shield', 'No claims here', state.claimFilter
        ? 'There are no ' + state.claimFilter.toLowerCase() + ' claims.'
        : 'Claims will appear here when students or faculty submit them.');
    } else {
      html += '<div class="claim-list">' + claims.map(claimCard).join('') + '</div>';
    }
    view.innerHTML = html;
  }

  function claimCard(c) {
    let actions = '';
    if (c.status === 'Pending') {
      actions = '<button class="btn btn-primary btn-sm" data-action="approve" data-id="' + c.id + '">Approve claim</button>' +
        '<button class="btn btn-danger btn-sm" data-action="reject" data-id="' + c.id + '">Reject claim</button>';
    } else if (c.status === 'Approved' && c.item_status === 'Claimed') {
      actions = '<button class="btn btn-primary btn-sm" data-action="return" data-item="' + c.item_id + '">Mark item as returned</button>';
    } else if (c.status === 'Approved' && c.item_status === 'Returned') {
      actions = '<span class="claim-sub">Item has been returned to the owner.</span>';
    }

    return '<article class="card claim-card">' +
      '<div class="claim-head"><div><h3>' + esc(c.item_title) + '</h3>' +
        '<div class="claim-sub">' + esc(c.item_location) + ' &middot; ' + esc(c.item_category) + ' &middot; item is ' + esc(c.item_status.toLowerCase()) + '</div></div>' +
        statusBadge(c.status) + '</div>' +
      '<div class="claim-body">' +
        '<div><h4>Claimant</h4><p>' + esc(c.claimant_name) + '<br>' + esc(c.claimant_email) + '</p></div>' +
        '<div><h4>Submitted</h4><p>' + esc(fmtDate(c.created_at)) + '</p></div>' +
        '<div><h4>Ownership explanation</h4><p>' + esc(c.explanation) + '</p></div>' +
        '<div><h4>Identifying details</h4><p>' + esc(c.identifying_details) + '</p></div>' +
        '<div><h4>Found by</h4><p>' + esc(c.finder_name) + '<br>' + esc(c.finder_email) + '</p></div>' +
      '</div>' +
      (actions ? '<div class="claim-actions">' + actions + '</div>' : '') +
      '</article>';
  }

  // ------------------------------------------------------------------
  // Routing and rendering
  // ------------------------------------------------------------------
  const RENDERERS = {
    dashboard: renderDashboard,
    explore: renderExplore,
    report: renderReport,
    track: renderTrack,
    claims: renderClaims,
  };

  function currentViewName() {
    const name = location.hash.slice(1) || 'dashboard';
    return ROLE_VIEWS[state.role].indexOf(name) >= 0 ? name : 'dashboard';
  }

  function updateNav(name) {
    document.querySelectorAll('#nav a').forEach(function (link) {
      const allowed = ROLE_VIEWS[state.role].indexOf(link.dataset.view) >= 0;
      link.hidden = !allowed;
      link.classList.toggle('active', link.dataset.view === name);
      if (link.dataset.view === name) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
  }

  async function renderCurrent() {
    const name = currentViewName();
    const token = ++state.renderId;
    updateNav(name);
    document.getElementById('page-title').textContent = TITLES[name];
    document.title = TITLES[name] + ' – CampusLoop';

    if (name !== 'report' && name !== 'explore') {
      view.innerHTML = '<p class="loading">Loading…</p>';
    }
    try {
      await RENDERERS[name](token);
    } catch (error) {
      if (token === state.renderId) view.innerHTML = errorState(error);
    }
  }

  function route() {
    document.body.classList.remove('menu-open');
    if (location.hash.slice(1) && ROLE_VIEWS[state.role].indexOf(location.hash.slice(1)) < 0) {
      history.replaceState(null, '', '#dashboard');
    }
    renderCurrent();
    view.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------------
  // Claim dialog
  // ------------------------------------------------------------------
  const dialog = document.getElementById('claim-dialog');
  const claimForm = document.getElementById('claim-form');
  const claimError = document.getElementById('claim-error');
  let claimItemId = null;

  function openClaimDialog(itemId) {
    const item = state.itemsById[itemId];
    if (!item) return;
    claimItemId = itemId;
    claimForm.reset();
    clearFormError(claimError, claimForm);
    document.getElementById('claim-item-name').textContent = item.title + ' (' + item.location + ')';
    claimForm.elements.claimant_name.value = state.claimant.name;
    claimForm.elements.claimant_email.value = state.claimant.email;
    document.getElementById('claim-submit').disabled = false;
    dialog.showModal();
  }

  function closeClaimDialog() {
    if (dialog.open) dialog.close();
  }

  claimForm.addEventListener('input', function () { clearFormError(claimError, claimForm); });
  document.getElementById('claim-close').addEventListener('click', closeClaimDialog);
  document.getElementById('claim-cancel').addEventListener('click', closeClaimDialog);
  dialog.addEventListener('click', function (e) { if (e.target === dialog) closeClaimDialog(); });

  claimForm.addEventListener('submit', async function (e) {
    e.preventDefault();
    clearFormError(claimError, claimForm);
    if (!claimForm.reportValidity()) return;

    const body = Object.fromEntries(new FormData(claimForm).entries());
    const button = document.getElementById('claim-submit');
    button.disabled = true;
    try {
      await post('/api/items/' + claimItemId + '/claims', body);
      state.claimant = { name: body.claimant_name, email: body.claimant_email };
      closeClaimDialog();
      toast('Claim submitted. Check its status under Track my claims.');
      renderCurrent();
    } catch (error) {
      showFormError(claimError, claimForm, error);
      button.disabled = false;
    }
  });

  // ------------------------------------------------------------------
  // Click handling for buttons inside views
  // ------------------------------------------------------------------
  view.addEventListener('click', async function (e) {
    const target = e.target.closest('button, [data-claim]');
    if (!target) return;

    if (target.dataset.claim) {
      openClaimDialog(Number(target.dataset.claim));
    } else if (target.dataset.type) {
      state.reportType = target.dataset.type;
      renderReport();
    } else if (target.dataset.claimFilter !== undefined) {
      state.claimFilter = target.dataset.claimFilter;
      renderCurrent();
    } else if (target.dataset.action === 'retry') {
      renderCurrent();
    } else if (target.dataset.action === 'clear-filters') {
      state.filters = { search: '', category: '', report_type: '', status: '' };
      renderCurrent();
    } else if (['approve', 'reject', 'return'].indexOf(target.dataset.action) >= 0) {
      await runAdminAction(target);
    }
  });

  async function runAdminAction(button) {
    const action = button.dataset.action;
    const path = action === 'return'
      ? '/api/admin/items/' + button.dataset.item + '/return'
      : '/api/admin/claims/' + button.dataset.id + '/' + action;
    button.disabled = true;
    try {
      const result = await post(path);
      toast(result.message);
      renderCurrent();
    } catch (error) {
      toast(error.message, 'error');
      button.disabled = false;
    }
  }

  // ------------------------------------------------------------------
  // Start-up
  // ------------------------------------------------------------------
  function initNavIcons() {
    document.querySelectorAll('#nav a').forEach(function (link) {
      link.insertAdjacentHTML('afterbegin', icon(link.dataset.icon));
    });
  }

  function initRoleSelector() {
    const select = document.getElementById('role-select');
    select.value = state.role;
    select.addEventListener('change', function () {
      state.role = select.value;
      writeStorage('campusloop-role', state.role);
      state.itemsById = {};
      route();
    });
  }

  function initMenu() {
    document.getElementById('menu-btn').addEventListener('click', function () {
      document.body.classList.toggle('menu-open');
    });
    document.getElementById('scrim').addEventListener('click', function () {
      document.body.classList.remove('menu-open');
    });
  }

  async function start() {
    initNavIcons();
    initRoleSelector();
    initMenu();
    try {
      state.meta = await api('/api/meta');
    } catch (error) {
      toast(error.message, 'error');
    }
    window.addEventListener('hashchange', route);
    route();
  }

  start();
})();
