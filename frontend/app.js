/* ==========================================================================
   NaijaChop Food Ordering Studio & NaijaMart MySQL Inventory Explorer
   Zero-dependency ES6+ application with strict XSS escaping and accessibility
   ========================================================================== */

(() => {
  'use strict';

  /* ------------------------------------------------------------------------
     1. Utilities (XSS escaping, Naira formatting, debounce, error parsing)
     ------------------------------------------------------------------------ */

  const HTML_ESCAPE_MAP = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  };

  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value).replace(/[&<>"']/g, (ch) => HTML_ESCAPE_MAP[ch]);
  }

  function formatNaira(amount) {
    const num = Number(amount);
    if (!Number.isFinite(num)) return '₦0.00';
    return '₦' + num.toLocaleString('en-NG', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  function debounce(fn, delayMs) {
    let timerId = null;
    return (...args) => {
      clearTimeout(timerId);
      timerId = setTimeout(() => fn(...args), delayMs);
    };
  }

  function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(email || '').trim());
  }

  function normalizeBaseUrl(rawUrl) {
    const trimmed = String(rawUrl || '').trim();
    if (!trimmed) return 'http://127.0.0.1:8000';
    return trimmed.replace(/\/+$/, '');
  }

  function extractArrayPayload(payload, preferredKey) {
    if (Array.isArray(payload)) return payload;
    if (payload && typeof payload === 'object') {
      if (preferredKey && Array.isArray(payload[preferredKey])) return payload[preferredKey];
      if (Array.isArray(payload.data)) return payload.data;
      if (Array.isArray(payload.items)) return payload.items;
    }
    return [];
  }

  function formatFastApiError(status, payload, fallbackMessage) {
    if (payload && typeof payload === 'object') {
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        return `(${status}) ${payload.detail}`;
      }
      if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        const parts = payload.detail.map((entry) => {
          const loc = Array.isArray(entry.loc)
            ? entry.loc.filter((seg) => seg !== 'body').join('.')
            : '';
          const msg = entry.msg || 'Invalid value';
          return loc ? `${loc}: ${msg}` : msg;
        });
        return `Validation error (${status}): ${parts.join('; ')}`;
      }
      if (typeof payload.message === 'string' && payload.message.trim()) {
        return `(${status}) ${payload.message}`;
      }
    }
    if (typeof payload === 'string' && payload.trim()) {
      return `(${status}) ${payload.trim()}`;
    }
    return fallbackMessage || `Request failed with HTTP ${status}`;
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const helper = document.createElement('textarea');
    helper.value = text;
    helper.setAttribute('readonly', '');
    helper.style.position = 'fixed';
    helper.style.opacity = '0';
    document.body.appendChild(helper);
    helper.select();
    document.execCommand('copy');
    document.body.removeChild(helper);
  }

  function sqlEscape(value) {
    return String(value === null || value === undefined ? '' : value).replace(/'/g, "''");
  }

  /**
   * Safe SQL syntax highlighter: tokenizes raw SQL and escapes every token
   * individually via escapeHtml() before wrapping in styled spans.
   */
  const SQL_KEYWORDS = new Set([
    'CREATE', 'DATABASE', 'DROP', 'IF', 'NOT', 'EXISTS', 'USE', 'TABLE', 'INT',
    'VARCHAR', 'TEXT', 'DECIMAL', 'TIMESTAMP', 'PRIMARY', 'KEY',
    'AUTO_INCREMENT', 'NULL', 'UNIQUE', 'DEFAULT', 'CURRENT_TIMESTAMP',
    'CHECK', 'INSERT', 'INTO', 'VALUES', 'SELECT', 'FROM', 'WHERE',
    'ORDER', 'BY', 'ASC', 'DESC', 'LIMIT', 'UPDATE', 'SET', 'DELETE',
    'AND', 'OR', 'AS', 'SHOW', 'DESCRIBE',
  ]);

  function highlightSql(sql) {
    const tokenRegex = /(--[^\n]*)|('(?:''|[^'])*')|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
    let out = '';
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(sql)) !== null) {
      if (match.index > lastIndex) {
        out += escapeHtml(sql.slice(lastIndex, match.index));
      }
      const [full, comment, str, num, word] = match;
      if (comment) {
        out += `<span class="sql-cmt">${escapeHtml(comment)}</span>`;
      } else if (str) {
        out += `<span class="sql-str">${escapeHtml(str)}</span>`;
      } else if (num) {
        out += `<span class="sql-num">${escapeHtml(num)}</span>`;
      } else if (word) {
        if (SQL_KEYWORDS.has(word.toUpperCase())) {
          out += `<span class="sql-kw">${escapeHtml(word)}</span>`;
        } else {
          out += escapeHtml(word);
        }
      } else {
        out += escapeHtml(full);
      }
      lastIndex = tokenRegex.lastIndex;
    }

    if (lastIndex < sql.length) {
      out += escapeHtml(sql.slice(lastIndex));
    }
    return out;
  }

  /* ------------------------------------------------------------------------
     2. Application State
     ------------------------------------------------------------------------ */

  const STORAGE_API_KEY = 'naijachop_api_base_url';

  const state = {
    apiBaseUrl: normalizeBaseUrl(localStorage.getItem(STORAGE_API_KEY) || 'http://127.0.0.1:8000'),
    apiOnline: false,
    meals: [],
    allMealsCache: new Map(), // id -> meal object (unfiltered catalog cache + order item names)
    hasLoadedUnfilteredMeals: false,
    orders: [],
    unfilteredOrdersCount: null, // Unfiltered total orders for Hero KPI
    healthMealsCount: null,
    healthOrdersCount: null,
    cart: [], // [{ meal_id, name, price, quantity }]
    mealFilters: {
      search: '',
      category: '',
      is_available: '',
    },
    orderFilters: {
      status: '',
      customer_email: '',
    },
    activeModalId: null,
    lastFocusedElement: null,
    pendingConfirmCallback: null,
  };

  /* ------------------------------------------------------------------------
     3. DOM References
     ------------------------------------------------------------------------ */

  const dom = {
    // Header & API config
    workspaceTabs: document.querySelectorAll('.workspace-tab'),
    workspaceNaijachop: document.getElementById('workspace-naijachop'),
    workspaceNaijamart: document.getElementById('workspace-naijamart'),
    apiConfigForm: document.getElementById('api-config-form'),
    apiBaseUrlInput: document.getElementById('api-base-url'),
    btnReconnect: document.getElementById('btn-reconnect'),
    healthPill: document.getElementById('health-pill'),
    healthPillText: document.getElementById('health-pill-text'),

    // Hero & KPIs
    apiWelcomeBanner: document.getElementById('api-welcome-banner'),
    apiOfflineBanner: document.getElementById('api-offline-banner'),
    offlineApiUrl: document.getElementById('offline-api-url'),
    btnRetryConnection: document.getElementById('btn-retry-connection'),
    kpiTotalMeals: document.getElementById('kpi-total-meals'),
    kpiAvailableMeals: document.getElementById('kpi-available-meals'),
    kpiTotalOrders: document.getElementById('kpi-total-orders'),
    kpiCartTotal: document.getElementById('kpi-cart-total'),

    // Subviews
    subnavTabs: document.querySelectorAll('.subnav-tab'),
    panelMeals: document.getElementById('panel-meals'),
    panelOrders: document.getElementById('panel-orders'),
    badgeMealsCount: document.getElementById('badge-meals-count'),
    badgeOrdersCount: document.getElementById('badge-orders-count'),
    btnJumpCart: document.getElementById('btn-jump-cart'),
    mobileCartCount: document.getElementById('mobile-cart-count'),
    btnOpenAddMeal: document.getElementById('btn-open-add-meal'),

    // Meals filters & grid
    mealSearch: document.getElementById('meal-search'),
    mealCategoryFilter: document.getElementById('meal-category-filter'),
    mealAvailabilityFilter: document.getElementById('meal-availability-filter'),
    btnResetMealFilters: document.getElementById('btn-reset-meal-filters'),
    btnRefreshMeals: document.getElementById('btn-refresh-meals'),
    mealsEndpointPreview: document.getElementById('meals-endpoint-preview'),
    mealsResultSummary: document.getElementById('meals-result-summary'),
    mealsGrid: document.getElementById('meals-grid'),

    // Cart & Checkout
    cartAside: document.getElementById('cart-aside'),
    btnClearCart: document.getElementById('btn-clear-cart'),
    cartItemsContainer: document.getElementById('cart-items-container'),
    cartItemCount: document.getElementById('cart-item-count'),
    cartSubtotal: document.getElementById('cart-subtotal'),
    checkoutForm: document.getElementById('checkout-form'),
    checkoutErrorAlert: document.getElementById('checkout-error-alert'),
    custName: document.getElementById('cust-name'),
    custEmail: document.getElementById('cust-email'),
    custPhone: document.getElementById('cust-phone'),
    addrStreet: document.getElementById('addr-street'),
    addrCity: document.getElementById('addr-city'),
    addrState: document.getElementById('addr-state'),
    paymentMethod: document.getElementById('payment-method'),
    btnPlaceOrder: document.getElementById('btn-place-order'),

    // Orders filters & list
    orderStatusFilter: document.getElementById('order-status-filter'),
    orderEmailFilter: document.getElementById('order-email-filter'),
    btnResetOrderFilters: document.getElementById('btn-reset-order-filters'),
    btnRefreshOrders: document.getElementById('btn-refresh-orders'),
    ordersEndpointPreview: document.getElementById('orders-endpoint-preview'),
    ordersResultSummary: document.getElementById('orders-result-summary'),
    ordersList: document.getElementById('orders-list'),

    // Meal modal
    mealModal: document.getElementById('meal-modal'),
    mealModalTitle: document.getElementById('meal-modal-title'),
    mealForm: document.getElementById('meal-form'),
    mealIdInput: document.getElementById('meal-id-input'),
    mealFormError: document.getElementById('meal-form-error'),
    mealNameInput: document.getElementById('meal-name-input'),
    mealCategoryInput: document.getElementById('meal-category-input'),
    mealPriceInput: document.getElementById('meal-price-input'),
    mealDescriptionInput: document.getElementById('meal-description-input'),
    mealAvailableInput: document.getElementById('meal-available-input'),
    btnSaveMeal: document.getElementById('btn-save-meal'),

    // Order edit modal
    orderModal: document.getElementById('order-modal'),
    orderModalTitle: document.getElementById('order-modal-title'),
    orderEditForm: document.getElementById('order-edit-form'),
    editOrderId: document.getElementById('edit-order-id'),
    orderEditError: document.getElementById('order-edit-error'),
    editOrderStatus: document.getElementById('edit-order-status'),
    editOrderPayment: document.getElementById('edit-order-payment'),
    editCustName: document.getElementById('edit-cust-name'),
    editCustEmail: document.getElementById('edit-cust-email'),
    editCustPhone: document.getElementById('edit-cust-phone'),
    editAddrStreet: document.getElementById('edit-addr-street'),
    editAddrCity: document.getElementById('edit-addr-city'),
    editAddrState: document.getElementById('edit-addr-state'),
    btnSaveOrder: document.getElementById('btn-save-order'),

    // Confirm modal
    confirmModal: document.getElementById('confirm-modal'),
    confirmModalTitle: document.getElementById('confirm-modal-title'),
    confirmModalMessage: document.getElementById('confirm-modal-message'),
    btnConfirmAction: document.getElementById('btn-confirm-action'),

    // Toasts
    toastContainer: document.getElementById('toast-container'),

    // NaijaMart SQL Explorer
    sqlKpiRecords: document.getElementById('sql-kpi-records'),
    sqlKpiLowStock: document.getElementById('sql-kpi-low-stock'),
    sqlKpiTotalValue: document.getElementById('sql-kpi-total-value'),
    schemaTableBody: document.getElementById('schema-table-body'),
    btnCopyDdl: document.getElementById('btn-copy-ddl'),
    sqlCategorySelect: document.getElementById('sql-category-select'),
    btnResetSqlData: document.getElementById('btn-reset-sql-data'),
    sqlQueryGroups: document.getElementById('sql-query-groups'),
    activeQueryBadge: document.getElementById('active-query-badge'),
    activeQueryTitle: document.getElementById('active-query-title'),
    btnRunMutation: document.getElementById('btn-run-mutation'),
    btnCopySql: document.getElementById('btn-copy-sql'),
    sqlCodeDisplay: document.getElementById('sql-code-display'),
    sqlQueryNote: document.getElementById('sql-query-note'),
    sqlExecPill: document.getElementById('sql-exec-pill'),
    sqlResultMeta: document.getElementById('sql-result-meta'),
    sqlResultHead: document.getElementById('sql-result-head'),
    sqlResultBody: document.getElementById('sql-result-body'),
  };

  /* ------------------------------------------------------------------------
     4. Toast Notifications (ARIA live region)
     ------------------------------------------------------------------------ */

  function showToast(title, message, type = 'info', durationMs = 4500) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.setAttribute('role', type === 'error' ? 'alert' : 'status');

    const body = document.createElement('div');
    const heading = document.createElement('strong');
    heading.className = 'toast-title';
    heading.textContent = title;

    const text = document.createElement('span');
    text.textContent = message;

    body.appendChild(heading);
    body.appendChild(text);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'toast-close';
    closeBtn.setAttribute('aria-label', 'Dismiss notification');
    closeBtn.textContent = '×';

    const removeToast = () => {
      if (toast.parentNode) toast.parentNode.removeChild(toast);
    };

    closeBtn.addEventListener('click', removeToast);
    toast.appendChild(body);
    toast.appendChild(closeBtn);
    dom.toastContainer.appendChild(toast);

    if (durationMs > 0) {
      setTimeout(removeToast, durationMs);
    }
  }

  /* ------------------------------------------------------------------------
     5. Modal Management (Keyboard accessible, Escape + Focus Trap + Restore)
     ------------------------------------------------------------------------ */

  const MODAL_FOCUSABLE_SELECTOR = [
    'a[href]',
    'button:not([disabled])',
    'input:not([type="hidden"]):not([disabled])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])',
  ].join(', ');

  function getModalFocusableElements(modalEl) {
    if (!modalEl) return [];
    return Array.from(modalEl.querySelectorAll(MODAL_FOCUSABLE_SELECTOR)).filter(
      (el) => !el.hidden && el.offsetParent !== null
    );
  }

  function openModal(modalEl) {
    state.lastFocusedElement = document.activeElement;
    state.activeModalId = modalEl.id;
    modalEl.hidden = false;
    document.body.style.overflow = 'hidden';

    const focusables = getModalFocusableElements(modalEl);
    if (focusables.length > 0) {
      focusables[0].focus();
    }
  }

  function closeModal(modalId) {
    const modalEl = document.getElementById(modalId);
    if (!modalEl || modalEl.hidden) return;
    modalEl.hidden = true;
    state.activeModalId = null;
    document.body.style.overflow = '';

    if (state.lastFocusedElement && typeof state.lastFocusedElement.focus === 'function') {
      state.lastFocusedElement.focus();
    }
    state.lastFocusedElement = null;
  }

  function openConfirmDialog({ title, message, confirmLabel = 'Confirm', onConfirm }) {
    dom.confirmModalTitle.textContent = title;
    dom.confirmModalMessage.textContent = message;
    dom.btnConfirmAction.textContent = confirmLabel;
    state.pendingConfirmCallback = onConfirm;
    openModal(dom.confirmModal);
  }

  /* ------------------------------------------------------------------------
     6. FastAPI HTTP Client
     ------------------------------------------------------------------------ */

  async function apiRequest(path, options = {}) {
    const url = `${state.apiBaseUrl}${path}`;
    const headers = Object.assign({ Accept: 'application/json' }, options.headers || {});
    if (options.body && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }

    let response;
    try {
      response = await fetch(url, {
        ...options,
        headers,
      });
    } catch (networkErr) {
      const err = new Error(
        `Network error reaching ${url}. Ensure the FastAPI server is running and CORS is enabled.`
      );
      err.isNetworkError = true;
      err.cause = networkErr;
      throw err;
    }

    let payload = null;
    const contentType = response.headers.get('content-type') || '';
    if (response.status !== 204) {
      if (contentType.includes('application/json')) {
        try {
          payload = await response.json();
        } catch {
          payload = null;
        }
      } else {
        try {
          payload = await response.text();
        } catch {
          payload = null;
        }
      }
    }

    if (!response.ok) {
      const err = new Error(formatFastApiError(response.status, payload));
      err.status = response.status;
      err.payload = payload;
      throw err;
    }

    return { status: response.status, data: payload };
  }

  /* ------------------------------------------------------------------------
     7. Health, Welcome Banner & Connection Lifecycle
     ------------------------------------------------------------------------ */

  function setHealthUi(mode, label) {
    dom.healthPill.classList.remove('is-checking', 'is-online', 'is-offline');
    dom.healthPill.classList.add(`is-${mode}`);
    dom.healthPillText.textContent = label;
    dom.offlineApiUrl.textContent = state.apiBaseUrl;
    dom.apiOfflineBanner.hidden = mode !== 'offline';
  }

  async function connectToApi({ silent = false } = {}) {
    setHealthUi('checking', 'Checking…');
    dom.apiWelcomeBanner.textContent = `Connecting to ${state.apiBaseUrl}…`;

    try {
      const [healthRes, rootRes] = await Promise.all([
        apiRequest('/health'),
        apiRequest('/').catch(() => ({ data: null })),
      ]);

      state.apiOnline = true;
      const healthData = healthRes.data && typeof healthRes.data === 'object' ? healthRes.data : {};
      const healthStatus = typeof healthData.status === 'string' ? healthData.status : 'online';
      state.healthMealsCount = Number.isFinite(Number(healthData.meals_count))
        ? Number(healthData.meals_count)
        : null;
      state.healthOrdersCount = Number.isFinite(Number(healthData.orders_count))
        ? Number(healthData.orders_count)
        : null;
      setHealthUi('online', `API ${healthStatus}`);

      if (rootRes.data && typeof rootRes.data === 'object') {
        const msg = rootRes.data.message || rootRes.data.welcome || JSON.stringify(rootRes.data);
        dom.apiWelcomeBanner.textContent = msg;
      } else if (typeof rootRes.data === 'string' && rootRes.data.trim()) {
        dom.apiWelcomeBanner.textContent = rootRes.data;
      } else {
        dom.apiWelcomeBanner.textContent = 'Connected to NaijaChop FastAPI Food Ordering REST API.';
      }

      await Promise.all([fetchMeals(), fetchOrders()]);

      if (!silent) {
        showToast('API Connected', `Connected to NaijaChop FastAPI at ${state.apiBaseUrl}`, 'success');
      }
    } catch (err) {
      state.apiOnline = false;
      setHealthUi('offline', 'API Offline');
      dom.apiWelcomeBanner.textContent =
        'FastAPI backend is currently unreachable. Start NaijaChop locally or switch to the standalone NaijaMart SQL Explorer.';
      renderMealsOfflineState();
      renderOrdersOfflineState();
      if (!silent) {
        showToast('Connection Failed', err.message, 'error', 6000);
      }
    }
  }

  /* ------------------------------------------------------------------------
     8. Meals Management (GET, POST, PUT, DELETE /meals)
     ------------------------------------------------------------------------ */

  function buildMealsQueryPath() {
    const params = new URLSearchParams();
    if (state.mealFilters.search.trim()) {
      params.set('search', state.mealFilters.search.trim());
    }
    if (state.mealFilters.category) {
      params.set('category', state.mealFilters.category);
    }
    if (state.mealFilters.is_available !== '') {
      params.set('is_available', state.mealFilters.is_available);
    }
    const qs = params.toString();
    return qs ? `/meals?${qs}` : '/meals';
  }

  function hasActiveMealFilters() {
    return Boolean(
      state.mealFilters.search.trim() ||
      state.mealFilters.category ||
      state.mealFilters.is_available !== ''
    );
  }

  async function fetchMeals() {
    const path = buildMealsQueryPath();
    dom.mealsEndpointPreview.textContent = path;
    dom.mealsGrid.setAttribute('aria-busy', 'true');

    try {
      const { data } = await apiRequest(path);
      const meals = extractArrayPayload(data, 'meals');
      state.meals = meals;

      // When unfiltered, replace cache completely so KPIs & order lookups mirror exact catalog;
      // when filtered, merge returned entries without discarding cached unfiltered meals.
      if (!hasActiveMealFilters()) {
        state.allMealsCache = new Map();
        state.hasLoadedUnfilteredMeals = true;
      }
      meals.forEach((meal) => {
        if (meal && meal.id !== undefined) {
          state.allMealsCache.set(Number(meal.id), meal);
        }
      });

      syncCartWithMeals(meals);
      renderMeals(meals);
      updateKpis();
    } catch (err) {
      dom.mealsResultSummary.textContent = 'Failed to load meals';
      if (err.isNetworkError) {
        setHealthUi('offline', 'API Offline');
        renderMealsOfflineState();
      } else {
        showToast('Could Not Load Meals', err.message, 'error');
      }
    } finally {
      dom.mealsGrid.setAttribute('aria-busy', 'false');
    }
  }

  function syncCartWithMeals(latestMeals) {
    if (!state.cart.length) return;
    const mealMap = new Map(latestMeals.map((m) => [Number(m.id), m]));
    let changed = false;

    state.cart = state.cart.filter((item) => {
      const fresh = mealMap.get(Number(item.meal_id));
      if (!fresh) return true; // Might simply be filtered out by current view
      if (!fresh.is_available) {
        changed = true;
        showToast(
          'Item Removed from Cart',
          `${fresh.name} is now marked unavailable and was removed from your cart.`,
          'info'
        );
        return false;
      }
      if (item.name !== fresh.name || Number(item.price) !== Number(fresh.price)) {
        item.name = fresh.name;
        item.price = Number(fresh.price);
        changed = true;
      }
      return true;
    });

    if (changed) renderCart();
  }

  function getCategoryPillClass(category) {
    const key = String(category || '').toLowerCase();
    if (key === 'local') return 'pill-cat-local';
    if (key === 'continental') return 'pill-cat-continental';
    if (key === 'snacks') return 'pill-cat-snacks';
    if (key === 'drinks') return 'pill-cat-drinks';
    return 'pill-cat-default';
  }

  function renderMealsOfflineState() {
    dom.mealsResultSummary.textContent = 'Offline';
    dom.mealsGrid.innerHTML = `
      <div class="empty-state">
        <h3>Waiting for NaijaChop FastAPI Server</h3>
        <p>Start the backend server on <code>${escapeHtml(state.apiBaseUrl)}</code> and click Reconnect to browse, filter, and manage live meals.</p>
      </div>
    `;
  }

  function renderMeals(meals) {
    const count = meals.length;
    dom.mealsResultSummary.textContent = `${count} meal${count === 1 ? '' : 's'} shown`;
    dom.badgeMealsCount.textContent = String(count);

    if (!count) {
      const hasFilters = Boolean(
        state.mealFilters.search || state.mealFilters.category || state.mealFilters.is_available !== ''
      );
      dom.mealsGrid.innerHTML = `
        <div class="empty-state">
          <h3>${hasFilters ? 'No meals match your filters' : 'No meals on the menu yet'}</h3>
          <p>${
            hasFilters
              ? 'Try clearing your search or category filter to view all NaijaChop meals.'
              : 'Click “+ Add New Meal” to add your first Nigerian dish to the in-memory menu.'
          }</p>
        </div>
      `;
      return;
    }

    dom.mealsGrid.innerHTML = meals
      .map((meal) => {
        const available = Boolean(meal.is_available);
        const catClass = getCategoryPillClass(meal.category);
        const safeName = escapeHtml(meal.name);
        const safeDesc = escapeHtml(meal.description);
        const safeCat = escapeHtml(meal.category);
        const safeId = escapeHtml(meal.id);

        const cartEntry = state.cart.find((c) => Number(c.meal_id) === Number(meal.id));
        const addLabel = !available
          ? 'Unavailable'
          : cartEntry
            ? `Add Another (${cartEntry.quantity} in tray)`
            : 'Add to Order';

        const disabledAttr = available ? '' : 'disabled';
        const tooltipAttr = available
          ? `title="Add ${safeName} to your order tray"`
          : 'title="This meal is currently unavailable and cannot be ordered"';

        return `
          <article class="meal-card ${available ? '' : 'is-unavailable'}" data-meal-id="${safeId}">
            <div class="meal-card-top">
              <span class="pill ${catClass}">${safeCat}</span>
              <span class="pill ${available ? 'pill-available' : 'pill-unavailable'}">
                ${available ? 'Available' : 'Unavailable'}
              </span>
            </div>
            <div class="meal-card-head">
              <h3 class="meal-title">${safeName}</h3>
              <span class="meal-id">#${safeId}</span>
            </div>
            <div class="meal-price">${escapeHtml(formatNaira(meal.price))}</div>
            <p class="meal-desc">${safeDesc}</p>
            <div class="meal-card-actions">
              <button
                type="button"
                class="btn ${available ? 'btn-spice' : 'btn-outline'} btn-block"
                data-action="add-to-cart"
                data-meal-id="${safeId}"
                ${disabledAttr}
                ${tooltipAttr}
              >
                ${escapeHtml(addLabel)}
              </button>
              <div class="meal-admin-row">
                <button type="button" class="btn btn-sm btn-outline" data-action="edit-meal" data-meal-id="${safeId}">
                  Edit
                </button>
                <button type="button" class="btn btn-sm btn-danger-outline" data-action="delete-meal" data-meal-id="${safeId}">
                  Delete
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join('');
  }

  /* --- Meal Create / Edit Modal --- */

  function clearMealFormErrors() {
    dom.mealFormError.hidden = true;
    dom.mealFormError.textContent = '';
    [
      [dom.mealNameInput, 'err-meal-name'],
      [dom.mealCategoryInput, 'err-meal-category'],
      [dom.mealPriceInput, 'err-meal-price'],
      [dom.mealDescriptionInput, 'err-meal-description'],
    ].forEach(([input, errId]) => {
      input.removeAttribute('aria-invalid');
      const errEl = document.getElementById(errId);
      if (errEl) errEl.textContent = '';
    });
  }

  function setFieldError(inputEl, errId, message) {
    inputEl.setAttribute('aria-invalid', 'true');
    const errEl = document.getElementById(errId);
    if (errEl) errEl.textContent = message;
  }

  function ensureCategoryOption(selectEl, categoryValue) {
    const val = String(categoryValue || '').trim();
    if (!val) return;
    const exists = Array.from(selectEl.options).some((opt) => opt.value === val);
    if (!exists) {
      const opt = document.createElement('option');
      opt.value = val;
      opt.textContent = val;
      selectEl.appendChild(opt);
    }
  }

  function openAddMealModal() {
    clearMealFormErrors();
    dom.mealForm.reset();
    dom.mealIdInput.value = '';
    dom.mealCategoryInput.value = 'local';
    dom.mealAvailableInput.checked = true;
    dom.mealModalTitle.textContent = 'Add New Meal';
    dom.btnSaveMeal.textContent = 'Create Meal';
    openModal(dom.mealModal);
  }

  async function openEditMealModal(mealId) {
    let meal = null;
    try {
      const { data } = await apiRequest(`/meals/${encodeURIComponent(mealId)}`);
      if (data && data.id !== undefined) {
        meal = data;
        state.allMealsCache.set(Number(meal.id), meal);
      }
    } catch (err) {
      if (err.status === 404) {
        showToast('Meal Not Found', err.message, 'error');
        await fetchMeals();
        return;
      }
      meal =
        state.meals.find((m) => Number(m.id) === Number(mealId)) ||
        state.allMealsCache.get(Number(mealId));
      if (meal) {
        showToast('Using Cached Meal', 'Could not refresh meal from server; editing cached values.', 'info');
      } else {
        showToast('Could Not Load Meal', err.message, 'error');
        return;
      }
    }

    if (!meal) return;

    clearMealFormErrors();
    dom.mealIdInput.value = String(meal.id);
    dom.mealNameInput.value = meal.name || '';
    ensureCategoryOption(dom.mealCategoryInput, meal.category);
    dom.mealCategoryInput.value = meal.category || 'local';
    dom.mealPriceInput.value = Number(meal.price).toFixed(2);
    dom.mealDescriptionInput.value = meal.description || '';
    dom.mealAvailableInput.checked = Boolean(meal.is_available);

    dom.mealModalTitle.textContent = `Edit Meal #${meal.id}`;
    dom.btnSaveMeal.textContent = 'Update Meal';
    openModal(dom.mealModal);
  }

  function validateMealForm() {
    clearMealFormErrors();
    let valid = true;

    const name = dom.mealNameInput.value.trim();
    const category = dom.mealCategoryInput.value.trim();
    const price = Number(dom.mealPriceInput.value);
    const description = dom.mealDescriptionInput.value.trim();
    const is_available = Boolean(dom.mealAvailableInput.checked);

    if (name.length < 2) {
      setFieldError(dom.mealNameInput, 'err-meal-name', 'Meal name must contain at least 2 characters.');
      valid = false;
    }
    if (!category) {
      setFieldError(dom.mealCategoryInput, 'err-meal-category', 'Please select a meal category.');
      valid = false;
    }
    if (!Number.isFinite(price) || price <= 0 || Math.round(price * 100) <= 0) {
      setFieldError(
        dom.mealPriceInput,
        'err-meal-price',
        'Price must be at least ₦0.01 (a positive 2-decimal amount).'
      );
      valid = false;
    }
    if (!description) {
      setFieldError(dom.mealDescriptionInput, 'err-meal-description', 'Meal description cannot be empty.');
      valid = false;
    }

    return {
      valid,
      payload: { name, description, price, category, is_available },
    };
  }

  async function handleMealFormSubmit(event) {
    event.preventDefault();
    const { valid, payload } = validateMealForm();
    if (!valid) return;

    const editingId = dom.mealIdInput.value.trim();
    const isEdit = Boolean(editingId);
    dom.btnSaveMeal.disabled = true;
    dom.btnSaveMeal.textContent = isEdit ? 'Updating…' : 'Creating…';

    try {
      const path = isEdit ? `/meals/${encodeURIComponent(editingId)}` : '/meals';
      const method = isEdit ? 'PUT' : 'POST';
      const { data } = await apiRequest(path, {
        method,
        body: JSON.stringify(payload),
      });

      const savedMeal = data && data.id !== undefined
        ? data
        : isEdit
          ? { id: Number(editingId), ...payload }
          : null;

      if (savedMeal && savedMeal.id !== undefined) {
        state.allMealsCache.set(Number(savedMeal.id), savedMeal);
        // Immediately reconcile cart against the updated meal even if an active filter hides it
        syncCartWithMeals([savedMeal]);
      }

      closeModal('meal-modal');
      showToast(
        isEdit ? 'Meal Updated' : 'Meal Created',
        `${(savedMeal && savedMeal.name) || payload.name} saved successfully.`,
        'success'
      );
      await fetchMeals();
    } catch (err) {
      dom.mealFormError.textContent = err.message;
      dom.mealFormError.hidden = false;
      showToast(isEdit ? 'Update Failed' : 'Create Failed', err.message, 'error');
    } finally {
      dom.btnSaveMeal.disabled = false;
      dom.btnSaveMeal.textContent = isEdit ? 'Update Meal' : 'Create Meal';
    }
  }

  function promptDeleteMeal(mealId) {
    const meal = state.meals.find((m) => Number(m.id) === Number(mealId));
    const mealName = meal ? meal.name : `Meal #${mealId}`;

    openConfirmDialog({
      title: 'Delete Meal',
      message: `Permanently delete "${mealName}" (#${mealId}) from the NaijaChop menu?`,
      confirmLabel: 'Delete Meal',
      onConfirm: async () => {
        try {
          await apiRequest(`/meals/${encodeURIComponent(mealId)}`, { method: 'DELETE' });
          state.allMealsCache.delete(Number(mealId));
          state.cart = state.cart.filter((item) => Number(item.meal_id) !== Number(mealId));
          renderCart();
          updateKpis();
          showToast('Meal Deleted', `"${mealName}" has been removed from the menu.`, 'success');
          await fetchMeals();
        } catch (err) {
          showToast('Delete Failed', err.message, 'error');
        }
      },
    });
  }

  /* ------------------------------------------------------------------------
     9. Order Cart & Checkout (POST /orders)
     ------------------------------------------------------------------------ */

  function addMealToCart(mealId) {
    const meal = state.meals.find((m) => Number(m.id) === Number(mealId));
    if (!meal) return;

    if (!meal.is_available) {
      showToast('Meal Unavailable', `${meal.name} is currently unavailable and cannot be ordered.`, 'error');
      return;
    }

    const existing = state.cart.find((item) => Number(item.meal_id) === Number(meal.id));
    if (existing) {
      existing.quantity += 1;
    } else {
      state.cart.push({
        meal_id: Number(meal.id),
        name: meal.name,
        price: Number(meal.price),
        quantity: 1,
      });
    }

    renderCart();
    renderMeals(state.meals);
    showToast('Added to Order Tray', `${meal.name} added to your order.`, 'success', 2400);
  }

  function updateCartQuantity(mealId, delta) {
    const entry = state.cart.find((item) => Number(item.meal_id) === Number(mealId));
    if (!entry) return;
    const nextQty = entry.quantity + delta;
    if (nextQty < 1) {
      removeCartItem(mealId);
      return;
    }
    entry.quantity = nextQty;
    renderCart();
    renderMeals(state.meals);
  }

  function removeCartItem(mealId) {
    state.cart = state.cart.filter((item) => Number(item.meal_id) !== Number(mealId));
    renderCart();
    renderMeals(state.meals);
  }

  function clearCart() {
    state.cart = [];
    renderCart();
    renderMeals(state.meals);
  }

  function computeCartSummary() {
    let totalItems = 0;
    let subtotal = 0;
    state.cart.forEach((item) => {
      totalItems += item.quantity;
      subtotal += Number(item.price) * item.quantity;
    });
    return { totalItems, subtotal };
  }

  function renderCart() {
    const { totalItems, subtotal } = computeCartSummary();
    dom.cartItemCount.textContent = String(totalItems);
    dom.mobileCartCount.textContent = String(totalItems);
    dom.cartSubtotal.textContent = formatNaira(subtotal);
    dom.kpiCartTotal.textContent = formatNaira(subtotal);
    dom.btnClearCart.hidden = state.cart.length === 0;

    if (!state.cart.length) {
      dom.cartItemsContainer.innerHTML = `
        <div class="cart-empty">
          <p class="cart-empty-title">Your order tray is empty</p>
          <p class="cart-empty-copy">Click <strong>Add to Order</strong> on any available meal to begin building an order.</p>
        </div>
      `;
      return;
    }

    dom.cartItemsContainer.innerHTML = state.cart
      .map((item) => {
        const lineTotal = Number(item.price) * item.quantity;
        const safeId = escapeHtml(item.meal_id);
        return `
          <div class="cart-item" data-meal-id="${safeId}">
            <div>
              <div class="cart-item-name">${escapeHtml(item.name)}</div>
              <div class="cart-item-meta">${escapeHtml(formatNaira(item.price))} × ${escapeHtml(item.quantity)} = <strong>${escapeHtml(formatNaira(lineTotal))}</strong></div>
            </div>
            <div class="cart-item-controls">
              <button type="button" class="qty-btn" data-cart-action="dec" data-meal-id="${safeId}" aria-label="Decrease quantity of ${escapeHtml(item.name)}">−</button>
              <span class="qty-value">${escapeHtml(item.quantity)}</span>
              <button type="button" class="qty-btn" data-cart-action="inc" data-meal-id="${safeId}" aria-label="Increase quantity of ${escapeHtml(item.name)}">+</button>
              <button type="button" class="cart-remove-btn" data-cart-action="remove" data-meal-id="${safeId}" aria-label="Remove ${escapeHtml(item.name)} from tray">×</button>
            </div>
          </div>
        `;
      })
      .join('');
  }

  function clearCheckoutErrors() {
    dom.checkoutErrorAlert.hidden = true;
    dom.checkoutErrorAlert.textContent = '';
    [
      [dom.custName, 'err-cust-name'],
      [dom.custEmail, 'err-cust-email'],
      [dom.custPhone, 'err-cust-phone'],
      [dom.addrStreet, 'err-addr-street'],
      [dom.addrCity, 'err-addr-city'],
      [dom.addrState, 'err-addr-state'],
    ].forEach(([input, errId]) => {
      input.removeAttribute('aria-invalid');
      const errEl = document.getElementById(errId);
      if (errEl) errEl.textContent = '';
    });
  }

  function validateCheckoutForm() {
    clearCheckoutErrors();
    let valid = true;

    if (state.cart.length === 0) {
      dom.checkoutErrorAlert.textContent = 'An order must contain at least one available meal.';
      dom.checkoutErrorAlert.hidden = false;
      valid = false;
    }

    const name = dom.custName.value.trim();
    const email = dom.custEmail.value.trim();
    const phone = dom.custPhone.value.trim();
    const street = dom.addrStreet.value.trim();
    const city = dom.addrCity.value.trim();
    const stateVal = dom.addrState.value.trim();
    const payment_method = dom.paymentMethod.value.trim();

    if (!name) {
      setFieldError(dom.custName, 'err-cust-name', 'Customer name cannot be empty.');
      valid = false;
    }
    if (!isValidEmail(email)) {
      setFieldError(dom.custEmail, 'err-cust-email', 'Enter a valid email address.');
      valid = false;
    }
    if (phone.length < 7) {
      setFieldError(dom.custPhone, 'err-cust-phone', 'Enter a valid phone number.');
      valid = false;
    }
    if (!street) {
      setFieldError(dom.addrStreet, 'err-addr-street', 'Street address is required.');
      valid = false;
    }
    if (!city) {
      setFieldError(dom.addrCity, 'err-addr-city', 'City is required.');
      valid = false;
    }
    if (!stateVal) {
      setFieldError(dom.addrState, 'err-addr-state', 'State is required.');
      valid = false;
    }

    const items = state.cart.map((item) => ({
      meal_id: Number(item.meal_id),
      quantity: Math.max(1, Number(item.quantity)),
    }));

    return {
      valid,
      payload: {
        customer: { name, email, phone },
        delivery_address: { street, city, state: stateVal },
        items,
        payment_method,
      },
    };
  }

  async function handleCheckoutSubmit(event) {
    event.preventDefault();
    const { valid, payload } = validateCheckoutForm();
    if (!valid) return;

    dom.btnPlaceOrder.disabled = true;
    dom.btnPlaceOrder.textContent = 'Placing Order…';

    try {
      const { data } = await apiRequest('/orders', {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      const orderId = data && data.order_id !== undefined ? `#${data.order_id}` : 'Confirmed';
      const serverTotal =
        data && data.total_amount !== undefined ? formatNaira(data.total_amount) : formatNaira(computeCartSummary().subtotal);

      state.cart = [];
      dom.checkoutForm.reset();
      clearCheckoutErrors();
      renderCart();
      renderMeals(state.meals);

      if (state.unfilteredOrdersCount !== null) {
        state.unfilteredOrdersCount += 1;
      } else if (state.healthOrdersCount !== null) {
        state.healthOrdersCount += 1;
      }

      showToast(
        `Order ${orderId} Placed!`,
        `Server-calculated total: ${serverTotal} · Status: ${(data && data.status) || 'pending'}`,
        'success',
        6000
      );

      await fetchOrders();
    } catch (err) {
      dom.checkoutErrorAlert.textContent = err.message;
      dom.checkoutErrorAlert.hidden = false;
      showToast('Order Failed', err.message, 'error', 6500);
    } finally {
      dom.btnPlaceOrder.disabled = false;
      dom.btnPlaceOrder.textContent = 'Place Order';
    }
  }

  /* ------------------------------------------------------------------------
     10. Orders Management (GET, PUT, DELETE /orders)
     ------------------------------------------------------------------------ */

  function buildOrdersQueryPath() {
    const params = new URLSearchParams();
    if (state.orderFilters.status) {
      params.set('status', state.orderFilters.status);
    }
    if (state.orderFilters.customer_email.trim()) {
      params.set('customer_email', state.orderFilters.customer_email.trim());
    }
    const qs = params.toString();
    return qs ? `/orders?${qs}` : '/orders';
  }

  function hasActiveOrderFilters() {
    return Boolean(state.orderFilters.status || state.orderFilters.customer_email.trim());
  }

  async function fetchOrders() {
    const path = buildOrdersQueryPath();
    dom.ordersEndpointPreview.textContent = path;
    dom.ordersList.setAttribute('aria-busy', 'true');

    try {
      const { data } = await apiRequest(path);
      const orders = extractArrayPayload(data, 'orders');
      state.orders = orders;
      if (!hasActiveOrderFilters()) {
        state.unfilteredOrdersCount = orders.length;
      }
      renderOrders(orders);
      updateKpis();
    } catch (err) {
      dom.ordersResultSummary.textContent = 'Failed to load orders';
      if (err.isNetworkError) {
        setHealthUi('offline', 'API Offline');
        renderOrdersOfflineState();
      } else {
        showToast('Could Not Load Orders', err.message, 'error');
      }
    } finally {
      dom.ordersList.setAttribute('aria-busy', 'false');
    }
  }

  function renderOrdersOfflineState() {
    dom.ordersResultSummary.textContent = 'Offline';
    dom.ordersList.innerHTML = `
      <div class="empty-state">
        <h3>Orders Unavailable Offline</h3>
        <p>Connect to the NaijaChop FastAPI server at <code>${escapeHtml(state.apiBaseUrl)}</code> to inspect, update, and cancel orders.</p>
      </div>
    `;
  }

  function getStatusBadgeClass(status) {
    const normalized = String(status || 'pending').toLowerCase();
    if (normalized === 'processing') return 'status-processing';
    if (normalized === 'completed') return 'status-completed';
    if (normalized === 'cancelled') return 'status-cancelled';
    return 'status-pending';
  }

  function renderOrders(orders) {
    const count = orders.length;
    dom.ordersResultSummary.textContent = `${count} order${count === 1 ? '' : 's'} shown`;
    dom.badgeOrdersCount.textContent = String(count);

    if (!count) {
      const hasFilters = Boolean(state.orderFilters.status || state.orderFilters.customer_email.trim());
      dom.ordersList.innerHTML = `
        <div class="empty-state">
          <h3>${hasFilters ? 'No orders match your filters' : 'No customer orders yet'}</h3>
          <p>${
            hasFilters
              ? 'Reset the status or customer email filter to see all orders.'
              : 'Switch to Meals & Order Cart to place your first NaijaChop order.'
          }</p>
        </div>
      `;
      return;
    }

    dom.ordersList.innerHTML = orders
      .map((order) => {
        const safeId = escapeHtml(order.order_id);
        const statusVal = String(order.status || 'pending').toLowerCase();
        const isCancelled = statusVal === 'cancelled';
        const isCompleted = statusVal === 'completed';
        const cancelDisabled = isCancelled || isCompleted;
        const cancelTitle = isCancelled
          ? 'Order is already cancelled'
          : isCompleted
            ? 'Completed orders cannot be cancelled'
            : 'Cancel this order';
        const lockedTitle = 'Cancelled orders cannot be modified';
        const customer = order.customer || {};
        const addr = order.delivery_address || {};
        const items = Array.isArray(order.items) ? order.items : [];

        const itemsHtml = items
          .map((item) => {
            const mealId = Number(item.meal_id);
            const cachedMeal = state.allMealsCache.get(mealId);
            const mealLabel = cachedMeal
              ? `${escapeHtml(cachedMeal.name)} (#${escapeHtml(mealId)})`
              : `Meal #${escapeHtml(mealId)}`;
            const lineRight = cachedMeal
              ? `${escapeHtml(item.quantity)} × ${escapeHtml(formatNaira(cachedMeal.price))}`
              : `Qty: ${escapeHtml(item.quantity)}`;
            return `<li><span>${mealLabel}</span><strong>${lineRight}</strong></li>`;
          })
          .join('');

        return `
          <article class="order-card" data-order-id="${safeId}">
            <div class="order-card-header">
              <div>
                <div class="order-id-label">Order #${safeId}</div>
                <span class="status-badge ${getStatusBadgeClass(statusVal)}">${escapeHtml(statusVal)}</span>
              </div>
              <div class="order-total">${escapeHtml(formatNaira(order.total_amount))}</div>
            </div>

            <div class="order-meta-grid">
              <div>
                <span class="meta-block-label">Customer</span>
                <div><strong>${escapeHtml(customer.name || '—')}</strong></div>
                <div>${escapeHtml(customer.email || '—')}</div>
                <div>${escapeHtml(customer.phone || '—')}</div>
              </div>
              <div>
                <span class="meta-block-label">Delivery &amp; Payment</span>
                <div>${escapeHtml(addr.street || '—')}</div>
                <div>${escapeHtml([addr.city, addr.state].filter(Boolean).join(', ') || '—')}</div>
                <div><strong>Pay via:</strong> ${escapeHtml(order.payment_method || '—')}</div>
              </div>
            </div>

            <div class="order-items-box">
              <span class="meta-block-label">Ordered Meals (${escapeHtml(items.length)})</span>
              <ul class="order-items-list">${itemsHtml || '<li><span>No items recorded</span></li>'}</ul>
            </div>

            <div class="order-card-footer">
              <div class="status-update-group">
                <label class="sr-only" for="status-select-${safeId}">Update status for Order #${safeId}</label>
                <select
                  id="status-select-${safeId}"
                  data-role="order-status-select"
                  ${isCancelled ? `disabled title="${lockedTitle}"` : ''}
                >
                  <option value="pending" ${statusVal === 'pending' ? 'selected' : ''}>Pending</option>
                  <option value="processing" ${statusVal === 'processing' ? 'selected' : ''}>Processing</option>
                  <option value="completed" ${statusVal === 'completed' ? 'selected' : ''}>Completed</option>
                  <option value="cancelled" ${statusVal === 'cancelled' ? 'selected' : ''}>Cancelled</option>
                </select>
                <button
                  type="button"
                  class="btn btn-sm btn-primary"
                  data-order-action="update-status"
                  data-order-id="${safeId}"
                  ${isCancelled ? `disabled title="${lockedTitle}"` : ''}
                >
                  Update
                </button>
              </div>
              <button
                type="button"
                class="btn btn-sm btn-outline"
                data-order-action="edit-order"
                data-order-id="${safeId}"
                ${isCancelled ? `disabled title="${lockedTitle}"` : ''}
              >
                Edit Details
              </button>
              <button
                type="button"
                class="btn btn-sm btn-danger-outline"
                data-order-action="cancel-order"
                data-order-id="${safeId}"
                ${cancelDisabled ? `disabled title="${cancelTitle}"` : `title="${cancelTitle}"`}
              >
                ${isCancelled ? 'Cancelled' : 'Cancel Order'}
              </button>
            </div>
          </article>
        `;
      })
      .join('');
  }

  async function updateOrderStatus(orderId, newStatus) {
    const existing = state.orders.find((o) => String(o.order_id) === String(orderId));
    if (existing && String(existing.status || '').toLowerCase() === 'cancelled') {
      showToast('Order Locked', 'Cancelled orders cannot be modified.', 'info');
      return;
    }

    try {
      const { data } = await apiRequest(`/orders/${encodeURIComponent(orderId)}`, {
        method: 'PUT',
        body: JSON.stringify({ status: newStatus }),
      });

      const updatedStatus = (data && data.status) || newStatus;
      showToast('Order Updated', `Order #${orderId} status changed to "${updatedStatus}".`, 'success');
      await fetchOrders();
    } catch (err) {
      showToast('Status Update Failed', err.message, 'error');
    }
  }

  function clearOrderEditErrors() {
    dom.orderEditError.hidden = true;
    dom.orderEditError.textContent = '';
    [
      [dom.editCustName, 'err-edit-cust-name'],
      [dom.editCustEmail, 'err-edit-cust-email'],
      [dom.editCustPhone, 'err-edit-cust-phone'],
      [dom.editAddrStreet, 'err-edit-addr-street'],
      [dom.editAddrCity, 'err-edit-addr-city'],
      [dom.editAddrState, 'err-edit-addr-state'],
    ].forEach(([input, errId]) => {
      input.removeAttribute('aria-invalid');
      const errEl = document.getElementById(errId);
      if (errEl) errEl.textContent = '';
    });
  }

  function validateOrderEditForm() {
    clearOrderEditErrors();
    let valid = true;

    const status = dom.editOrderStatus.value;
    const payment_method = dom.editOrderPayment.value;
    const name = dom.editCustName.value.trim();
    const email = dom.editCustEmail.value.trim();
    const phone = dom.editCustPhone.value.trim();
    const street = dom.editAddrStreet.value.trim();
    const city = dom.editAddrCity.value.trim();
    const stateVal = dom.editAddrState.value.trim();

    if (!name) {
      setFieldError(dom.editCustName, 'err-edit-cust-name', 'Customer name cannot be empty.');
      valid = false;
    }
    if (!isValidEmail(email)) {
      setFieldError(dom.editCustEmail, 'err-edit-cust-email', 'Enter a valid email address.');
      valid = false;
    }
    if (phone.length < 7) {
      setFieldError(dom.editCustPhone, 'err-edit-cust-phone', 'Enter a valid phone number.');
      valid = false;
    }
    if (!street) {
      setFieldError(dom.editAddrStreet, 'err-edit-addr-street', 'Street address is required.');
      valid = false;
    }
    if (!city) {
      setFieldError(dom.editAddrCity, 'err-edit-addr-city', 'City is required.');
      valid = false;
    }
    if (!stateVal) {
      setFieldError(dom.editAddrState, 'err-edit-addr-state', 'State is required.');
      valid = false;
    }

    return {
      valid,
      payload: {
        status,
        payment_method,
        customer: { name, email, phone },
        delivery_address: { street, city, state: stateVal },
      },
    };
  }

  async function openEditOrderModal(orderId) {
    let order = null;
    try {
      const { data } = await apiRequest(`/orders/${encodeURIComponent(orderId)}`);
      if (data && data.order_id !== undefined) {
        order = data;
      }
    } catch (err) {
      if (err.status === 404) {
        showToast('Order Not Found', err.message, 'error');
        await fetchOrders();
        return;
      }
      order = state.orders.find((o) => String(o.order_id) === String(orderId));
      if (order) {
        showToast('Using Cached Order', 'Could not refresh order from server; editing cached values.', 'info');
      } else {
        showToast('Could Not Load Order', err.message, 'error');
        return;
      }
    }

    if (!order) return;
    if (String(order.status || '').toLowerCase() === 'cancelled') {
      showToast('Order Locked', 'Cancelled orders cannot be modified.', 'info');
      await fetchOrders();
      return;
    }

    clearOrderEditErrors();
    dom.editOrderId.value = String(order.order_id);
    dom.orderModalTitle.textContent = `Edit Order #${order.order_id}`;

    dom.editOrderStatus.value = String(order.status || 'pending').toLowerCase();
    ensureCategoryOption(dom.editOrderPayment, order.payment_method);
    dom.editOrderPayment.value = order.payment_method || 'cash';

    const c = order.customer || {};
    dom.editCustName.value = c.name || '';
    dom.editCustEmail.value = c.email || '';
    dom.editCustPhone.value = c.phone || '';

    const a = order.delivery_address || {};
    dom.editAddrStreet.value = a.street || '';
    dom.editAddrCity.value = a.city || '';
    dom.editAddrState.value = a.state || '';

    openModal(dom.orderModal);
  }

  async function handleOrderEditSubmit(event) {
    event.preventDefault();
    const { valid, payload } = validateOrderEditForm();
    if (!valid) {
      dom.orderEditError.textContent = 'Please fix the highlighted fields before saving.';
      dom.orderEditError.hidden = false;
      return;
    }

    const orderId = dom.editOrderId.value.trim();

    dom.btnSaveOrder.disabled = true;
    dom.btnSaveOrder.textContent = 'Saving…';

    try {
      await apiRequest(`/orders/${encodeURIComponent(orderId)}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      closeModal('order-modal');
      showToast('Order Updated', `Order #${orderId} details updated successfully.`, 'success');
      await fetchOrders();
    } catch (err) {
      dom.orderEditError.textContent = err.message;
      dom.orderEditError.hidden = false;
      showToast('Order Update Failed', err.message, 'error');
    } finally {
      dom.btnSaveOrder.disabled = false;
      dom.btnSaveOrder.textContent = 'Save Changes';
    }
  }

  function promptCancelOrder(orderId) {
    openConfirmDialog({
      title: `Cancel Order #${orderId}`,
      message: `This calls DELETE /orders/${orderId} and transitions the order status to "cancelled". Continue?`,
      confirmLabel: 'Cancel Order',
      onConfirm: async () => {
        try {
          const { data } = await apiRequest(`/orders/${encodeURIComponent(orderId)}`, {
            method: 'DELETE',
          });
          // Handle both { message, order } and bare order response shapes
          const cancelledOrder = data && data.order ? data.order : data;
          const finalStatus = (cancelledOrder && cancelledOrder.status) || 'cancelled';
          const serverMsg = data && typeof data.message === 'string'
            ? data.message
            : `Order #${orderId} status is now "${finalStatus}".`;

          showToast('Order Cancelled', serverMsg, 'success');
          await fetchOrders();
        } catch (err) {
          showToast('Cancellation Failed', err.message, 'error');
        }
      },
    });
  }

  function updateKpis() {
    // Always display unfiltered kitchen totals in the Hero KPI cards
    const cachedMeals = Array.from(state.allMealsCache.values());
    const useCache = state.hasLoadedUnfilteredMeals || cachedMeals.length > 0;
    const totalMeals = useCache
      ? cachedMeals.length
      : (state.healthMealsCount !== null ? state.healthMealsCount : state.meals.length);
    const availableMeals = useCache
      ? cachedMeals.filter((m) => Boolean(m.is_available)).length
      : state.meals.filter((m) => Boolean(m.is_available)).length;
    const totalOrders = state.unfilteredOrdersCount !== null
      ? state.unfilteredOrdersCount
      : (state.healthOrdersCount !== null ? state.healthOrdersCount : state.orders.length);

    dom.kpiTotalMeals.textContent = String(totalMeals);
    dom.kpiAvailableMeals.textContent = String(availableMeals);
    dom.kpiTotalOrders.textContent = String(totalOrders);
  }

  /* ------------------------------------------------------------------------
     11. Workspace 2 — NaijaMart Standalone MySQL Inventory Explorer
     ------------------------------------------------------------------------ */

  const NAIJAMART_SCHEMA = [
    {
      column: 'id',
      type: 'INT',
      constraints: ['PRIMARY KEY', 'AUTO_INCREMENT'],
      description: 'Unique product ID automatically incremented by MySQL.',
    },
    {
      column: 'name',
      type: 'VARCHAR(100)',
      constraints: ['NOT NULL', 'UNIQUE'],
      description: 'Unique Nigerian market product name.',
    },
    {
      column: 'description',
      type: 'TEXT',
      constraints: ['NOT NULL'],
      description: 'Detailed product pack size and description.',
    },
    {
      column: 'category',
      type: 'VARCHAR(100)',
      constraints: ['NOT NULL'],
      description: 'Inventory category (Rice & Grains, Noodles, Beverages, Electronics, etc.).',
    },
    {
      column: 'price',
      type: 'DECIMAL(10, 2)',
      constraints: ['NOT NULL', 'CHECK (price > 0)'],
      description: 'Unit retail price in Nigerian Naira (₦).',
    },
    {
      column: 'quantity',
      type: 'INT',
      constraints: ['NOT NULL', 'DEFAULT 0', 'CHECK (quantity >= 0)'],
      description: 'Current available stock count in store.',
    },
    {
      column: 'created_at',
      type: 'TIMESTAMP',
      constraints: ['NOT NULL', 'DEFAULT CURRENT_TIMESTAMP'],
      description: 'Timestamp automatically recorded when product is added.',
    },
  ];

  const CREATE_DDL_SQL = `-- 1.1 Create the naijamart_db database
CREATE DATABASE IF NOT EXISTS naijamart_db;

-- 1.2 Select the naijamart_db database
USE naijamart_db;

-- 2.1 Reset products table for clean re-runs
DROP TABLE IF EXISTS products;

-- 2.2 Create the products table
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL,
    price DECIMAL(10, 2) NOT NULL CHECK (price > 0),
    quantity INT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);`;

  const SEED_PRODUCTS = [
    {
      id: 1,
      name: 'Mama Gold Parboiled Rice (50kg)',
      description: 'Premium Nigerian long-grain parboiled rice in a 50kg family-size bag.',
      category: 'Rice & Grains',
      price: 82500.00,
      quantity: 15,
      created_at: '2026-11-10 09:15:00',
    },
    {
      id: 2,
      name: 'Ofada Local Brown Rice (5kg)',
      description: 'Unpolished aromatic Ogun State Ofada brown rice, stone-free 5kg pack.',
      category: 'Rice & Grains',
      price: 12500.00,
      quantity: 8,
      created_at: '2026-11-10 09:22:00',
    },
    {
      id: 3,
      name: 'Indomie Chicken Noodles (Carton of 40)',
      description: 'Full carton of 40 packs of 70g Indomie Chicken flavour instant noodles.',
      category: 'Noodles',
      price: 9800.00,
      quantity: 35,
      created_at: '2026-11-11 10:05:00',
    },
    {
      id: 4,
      name: 'Peak Evaporated Milk (Pack of 6 Tins)',
      description: 'Half-dozen pack of creamy Peak full-cream evaporated milk 160g tins.',
      category: 'Beverages',
      price: 6500.00,
      quantity: 24,
      created_at: '2026-11-11 11:30:00',
    },
    {
      id: 5,
      name: 'Nestle Milo Chocolate Drink (800g)',
      description: 'Nutritious Activ-Go chocolate malt beverage refill pouch for hot or cold drinks.',
      category: 'Beverages',
      price: 7400.00,
      quantity: 18,
      created_at: '2026-11-12 08:45:00',
    },
    {
      id: 6,
      name: 'Nestle Golden Morn Maize Cereal (900g)',
      description: 'Wholesome Nigerian maize and soya breakfast cereal fortified with iron.',
      category: 'Beverages',
      price: 3600.00,
      quantity: 22,
      created_at: '2026-11-12 09:30:00',
    },
    {
      id: 7,
      name: 'Binatone 16-Inch Standing Fan',
      description: 'Durable 3-speed oscillating standing fan with quiet copper motor and sturdy base.',
      category: 'Electronics',
      price: 38000.00,
      quantity: 6,
      created_at: '2026-11-12 13:10:00',
    },
    {
      id: 8,
      name: 'Qasa Rechargeable LED Lamp',
      description: 'High-brightness rechargeable lantern with USB phone charging port and solar input.',
      category: 'Electronics',
      price: 14500.00,
      quantity: 9,
      created_at: '2026-11-13 14:20:00',
    },
    {
      id: 9,
      name: 'Binatone 1.7L Electric Kettle',
      description: 'Fast-boil cordless stainless steel electric kettle with auto shut-off protection.',
      category: 'Electronics',
      price: 18500.00,
      quantity: 5,
      created_at: '2026-11-13 16:00:00',
    },
    {
      id: 10,
      name: "Devon King's Vegetable Oil (5L)",
      description: 'Cholesterol-free pure refined vegetable cooking oil in a 5-litre jerrycan.',
      category: 'Cooking Oil',
      price: 16200.00,
      quantity: 20,
      created_at: '2026-11-14 09:00:00',
    },
    {
      id: 11,
      name: 'Morning Fresh Dishwashing Liquid (700ml)',
      description: 'Super-concentrated original lemon grease-cutting liquid dishwashing detergent.',
      category: 'Household Items',
      price: 2400.00,
      quantity: 45,
      created_at: '2026-11-14 15:40:00',
    },
    {
      id: 12,
      name: 'Hypo Disinfectant Bleach (3.5L)',
      description: 'Multi-purpose sodium hypochlorite laundry stain remover and surface disinfectant.',
      category: 'Household Items',
      price: 1950.00,
      quantity: 40,
      created_at: '2026-11-15 10:12:00',
    },
    {
      id: 13,
      name: 'Gala Beef Sausage Roll (Pack of 12)',
      description: 'Classic Nigerian savoury beef-filled pastry sausage rolls in a value pack of 12.',
      category: 'Snacks',
      price: 2800.00,
      quantity: 50,
      created_at: '2026-11-15 16:05:00',
    },
    {
      id: 14,
      name: 'Crispy Nigerian Plantain Chips (Pack of 5)',
      description: 'Lightly salted crunchy ripe plantain chips sealed for lasting freshness.',
      category: 'Snacks',
      price: 1500.00,
      quantity: 7,
      created_at: '2026-11-16 11:25:00',
    },
  ];

  const sqlState = {
    products: SEED_PRODUCTS.map((p) => ({ ...p })),
    activeQueryId: 'select-all',
    selectedCategory: 'Beverages',
    highlightedIds: new Set(),
    lastMutationNotice: '',
  };

  const ALL_COLUMNS = ['id', 'name', 'description', 'category', 'price', 'quantity', 'created_at'];

  const SQL_QUERY_DEFINITIONS = [
    // Group 1: DDL & Seed
    {
      id: 'ddl-create',
      group: '1–3. Database, Table & Seed',
      verb: 'DDL',
      verbClass: 'verb-ddl',
      title: 'Create naijamart_db & products table',
      note: 'Sections 1 & 2: Defines all 7 columns with PRIMARY KEY, AUTO_INCREMENT, NOT NULL, UNIQUE, and DEFAULT.',
      getSql: () => CREATE_DDL_SQL,
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: `Schema ready · ${rows.length} products in table`,
        resultMeta: 'Current table rows in naijamart_db.products',
      }),
    },
    {
      id: 'ddl-insert',
      group: '1–3. Database, Table & Seed',
      verb: 'INSERT',
      verbClass: 'verb-ddl',
      title: 'Insert 14 Nigerian market products',
      note: 'Section 3: Seeds 14 realistic Nigerian market products across 7 categories (Rice & Grains, Noodles, Beverages, Electronics, Cooking Oil, Household Items & Snacks).',
      getSql: () => {
        const valueLines = SEED_PRODUCTS.map(
          (p) =>
            `    ('${sqlEscape(p.name)}', '${sqlEscape(p.description)}', '${sqlEscape(p.category)}', ${p.price.toFixed(2)}, ${p.quantity})`
        ).join(',\n');
        return `-- 3.1 Seed 14 realistic Nigerian market products\nINSERT INTO products (name, description, category, price, quantity)\nVALUES\n${valueLines};`;
      },
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: `${rows.length} records stored`,
        resultMeta: 'Seeded Nigerian market inventory records',
      }),
    },

    // Group 2: Section 4 — SELECT (all 5)
    {
      id: 'select-all',
      group: '4. Retrieve Records (SELECT)',
      verb: 'SELECT',
      verbClass: 'verb-select',
      title: '1. Retrieve all products',
      note: 'Section 4.1: Returns every column and row in naijamart_db.products.',
      getSql: () => '-- 4.1 Retrieve all products\nSELECT * FROM products;',
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: `${rows.length} rows returned`,
        resultMeta: 'All 7 columns from products',
      }),
    },
    {
      id: 'select-projection',
      group: '4. Retrieve Records (SELECT)',
      verb: 'SELECT',
      verbClass: 'verb-select',
      title: '2. Names, prices & quantities only',
      note: 'Section 4.2: Projects only the name, price, and quantity columns.',
      getSql: () => '-- 4.2 Retrieve only product names, prices and quantities\nSELECT name, price, quantity\nFROM products;',
      execute: (rows) => ({
        columns: ['name', 'price', 'quantity'],
        rows,
        execSummary: `${rows.length} rows · 3 projected columns`,
        resultMeta: 'Projected columns: name, price, quantity',
      }),
    },
    {
      id: 'select-category',
      group: '4. Retrieve Records (SELECT)',
      verb: 'WHERE',
      verbClass: 'verb-select',
      title: '3. Filter by product category',
      note: 'Section 4.3: Use the category selector above to test any category in WHERE category = ...',
      getSql: () =>
        `-- 4.3 Retrieve products belonging to a particular category (${sqlState.selectedCategory})\nSELECT * FROM products\nWHERE category = '${sqlEscape(sqlState.selectedCategory)}';`,
      execute: (rows) => {
        const filtered = rows.filter((r) => r.category === sqlState.selectedCategory);
        return {
          columns: ALL_COLUMNS,
          rows: filtered,
          execSummary: `${filtered.length} rows in '${sqlState.selectedCategory}'`,
          resultMeta: `Filtered WHERE category = '${sqlState.selectedCategory}'`,
        };
      },
    },
    {
      id: 'select-price-above-5000',
      group: '4. Retrieve Records (SELECT)',
      verb: 'WHERE',
      verbClass: 'verb-select',
      title: '4. Products priced above ₦5,000',
      note: 'Section 4.4: Filters products whose DECIMAL(10,2) price exceeds 5000.00.',
      getSql: () => '-- 4.4 Retrieve products whose prices are above ₦5,000\nSELECT * FROM products\nWHERE price > 5000.00;',
      execute: (rows) => {
        const filtered = rows.filter((r) => Number(r.price) > 5000);
        return {
          columns: ALL_COLUMNS,
          rows: filtered,
          execSummary: `${filtered.length} rows with price > ₦5,000.00`,
          resultMeta: 'Filtered WHERE price > 5000.00',
        };
      },
    },
    {
      id: 'select-low-stock',
      group: '4. Retrieve Records (SELECT)',
      verb: 'WHERE',
      verbClass: 'verb-select',
      title: '5. Low stock (quantity below 10)',
      note: 'Section 4.5: Identifies items needing urgent restocking (quantity < 10).',
      getSql: () => '-- 4.5 Retrieve products with quantities below 10\nSELECT * FROM products\nWHERE quantity < 10;',
      execute: (rows) => {
        const filtered = rows.filter((r) => Number(r.quantity) < 10);
        return {
          columns: ALL_COLUMNS,
          rows: filtered,
          execSummary: `${filtered.length} low-stock rows (quantity < 10)`,
          resultMeta: 'Filtered WHERE quantity < 10',
        };
      },
    },

    // Group 3: Section 5 — ORDER BY & LIMIT (all 4)
    {
      id: 'sort-alpha',
      group: '5. Sorting & Limiting (ORDER BY / LIMIT)',
      verb: 'ORDER',
      verbClass: 'verb-sort',
      title: '1. Alphabetical by name (A–Z)',
      note: 'Section 5.1: Sorts products in ascending alphabetical order by name.',
      getSql: () => '-- 5.1 Display products alphabetically by name\nSELECT * FROM products\nORDER BY name ASC;',
      execute: (rows) => {
        const sorted = [...rows].sort((a, b) => a.name.localeCompare(b.name));
        return {
          columns: ALL_COLUMNS,
          rows: sorted,
          execSummary: `${sorted.length} rows sorted A → Z`,
          resultMeta: 'Sorted by name ASC',
        };
      },
    },
    {
      id: 'sort-expensive',
      group: '5. Sorting & Limiting (ORDER BY / LIMIT)',
      verb: 'ORDER',
      verbClass: 'verb-sort',
      title: '2. Most expensive to cheapest',
      note: 'Section 5.2: Orders inventory from highest price to lowest price.',
      getSql: () => '-- 5.2 Display products from the most expensive to the cheapest\nSELECT * FROM products\nORDER BY price DESC;',
      execute: (rows) => {
        const sorted = [...rows].sort((a, b) => Number(b.price) - Number(a.price));
        return {
          columns: ALL_COLUMNS,
          rows: sorted,
          execSummary: `${sorted.length} rows sorted by price DESC`,
          resultMeta: 'Sorted by price DESC (most expensive first)',
        };
      },
    },
    {
      id: 'limit-cheapest-5',
      group: '5. Sorting & Limiting (ORDER BY / LIMIT)',
      verb: 'LIMIT',
      verbClass: 'verb-sort',
      title: '3. Top 5 cheapest products',
      note: 'Section 5.3: Combines ORDER BY price ASC with LIMIT 5.',
      getSql: () => '-- 5.3 Retrieve the 5 cheapest products\nSELECT * FROM products\nORDER BY price ASC\nLIMIT 5;',
      execute: (rows) => {
        const top5 = [...rows].sort((a, b) => Number(a.price) - Number(b.price)).slice(0, 5);
        return {
          columns: ALL_COLUMNS,
          rows: top5,
          execSummary: `${top5.length} rows returned (LIMIT 5)`,
          resultMeta: '5 cheapest products (ORDER BY price ASC LIMIT 5)',
        };
      },
    },
    {
      id: 'limit-highest-stock-3',
      group: '5. Sorting & Limiting (ORDER BY / LIMIT)',
      verb: 'LIMIT',
      verbClass: 'verb-sort',
      title: '4. Top 3 highest stock quantities',
      note: 'Section 5.4: Combines ORDER BY quantity DESC with LIMIT 3.',
      getSql: () => '-- 5.4 Retrieve the 3 products with the highest stock quantities\nSELECT * FROM products\nORDER BY quantity DESC\nLIMIT 3;',
      execute: (rows) => {
        const top3 = [...rows].sort((a, b) => Number(b.quantity) - Number(a.quantity)).slice(0, 3);
        return {
          columns: ALL_COLUMNS,
          rows: top3,
          execSummary: `${top3.length} rows returned (LIMIT 3)`,
          resultMeta: '3 highest stock items (ORDER BY quantity DESC LIMIT 3)',
        };
      },
    },

    // Group 4: Section 6 — UPDATE (all 3, strictly with WHERE)
    {
      id: 'update-price',
      group: '6. Update Records (UPDATE + WHERE)',
      verb: 'UPDATE',
      verbClass: 'verb-update',
      title: '1. Update price of product #1',
      note: 'Section 6.1: Updates Mama Gold Parboiled Rice (50kg) price from ₦82,500.00 to ₦85,000.00 using WHERE id = 1. Click "Apply Mutation" to preview live!',
      isMutation: true,
      getSql: () =>
        '-- 6.1 Update the price of a particular product (Mama Gold Parboiled Rice 50kg)\nUPDATE products\nSET price = 85000.00\nWHERE id = 1;\n\n-- Verify 6.1 price update\nSELECT id, name, price\nFROM products\nWHERE id = 1;',
      applyMutation: () => {
        const target = sqlState.products.find((p) => p.id === 1);
        if (!target) return '0 rows affected (id = 1 not found)';
        target.price = 85000.00;
        sqlState.highlightedIds = new Set([1]);
        return '1 row updated: id = 1 price → ₦85,000.00';
      },
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: sqlState.lastMutationNotice || 'Ready · Click Apply Mutation to simulate UPDATE',
        resultMeta: 'Target row: id = 1 (Mama Gold Parboiled Rice 50kg)',
      }),
    },
    {
      id: 'update-quantity',
      group: '6. Update Records (UPDATE + WHERE)',
      verb: 'UPDATE',
      verbClass: 'verb-update',
      title: '2. Update stock quantity of product #9',
      note: 'Section 6.2: Restocks Binatone 1.7L Electric Kettle from 5 to 25 using WHERE id = 9.',
      isMutation: true,
      getSql: () =>
        '-- 6.2 Update the quantity of a product (Restock Binatone 1.7L Electric Kettle)\nUPDATE products\nSET quantity = 25\nWHERE id = 9;\n\n-- Verify 6.2 quantity update\nSELECT id, name, quantity\nFROM products\nWHERE id = 9;',
      applyMutation: () => {
        const target = sqlState.products.find((p) => p.id === 9);
        if (!target) return '0 rows affected (id = 9 not found)';
        target.quantity = 25;
        sqlState.highlightedIds = new Set([9]);
        return '1 row updated: id = 9 quantity → 25';
      },
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: sqlState.lastMutationNotice || 'Ready · Click Apply Mutation to simulate UPDATE',
        resultMeta: 'Target row: id = 9 (Binatone 1.7L Electric Kettle)',
      }),
    },
    {
      id: 'update-category',
      group: '6. Update Records (UPDATE + WHERE)',
      verb: 'UPDATE',
      verbClass: 'verb-update',
      title: '3. Change category of product #6',
      note: 'Section 6.3: Reclassifies Nestle Golden Morn Maize Cereal (900g) to Breakfast & Cereals using WHERE id = 6.',
      isMutation: true,
      getSql: () =>
        "-- 6.3 Change the category of a particular product (Nestle Golden Morn Maize Cereal)\nUPDATE products\nSET category = 'Breakfast & Cereals'\nWHERE id = 6;\n\n-- Verify 6.3 category update\nSELECT id, name, category\nFROM products\nWHERE id = 6;",
      applyMutation: () => {
        const target = sqlState.products.find((p) => p.id === 6);
        if (!target) return '0 rows affected (id = 6 not found)';
        target.category = 'Breakfast & Cereals';
        sqlState.highlightedIds = new Set([6]);
        return "1 row updated: id = 6 category → 'Breakfast & Cereals'";
      },
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: sqlState.lastMutationNotice || 'Ready · Click Apply Mutation to simulate UPDATE',
        resultMeta: 'Target row: id = 6 (Nestle Golden Morn Maize Cereal 900g)',
      }),
    },

    // Group 5: Section 7 — DELETE & Verify
    {
      id: 'delete-product',
      group: '7. Delete & Verify (DELETE + WHERE)',
      verb: 'DELETE',
      verbClass: 'verb-delete',
      title: '1. Delete product by ID (id = 14)',
      note: 'Section 7.1: Safely removes a single product using WHERE id = 14 (Crispy Nigerian Plantain Chips).',
      isMutation: true,
      getSql: () =>
        '-- 7.1 Delete a particular product using its ID (Crispy Nigerian Plantain Chips)\nDELETE FROM products\nWHERE id = 14;',
      applyMutation: () => {
        const before = sqlState.products.length;
        sqlState.products = sqlState.products.filter((p) => p.id !== 14);
        sqlState.highlightedIds = new Set();
        const removed = before - sqlState.products.length;
        return removed > 0
          ? '1 row deleted: id = 14 removed from products'
          : '0 rows deleted (id = 14 already removed — click Reset Sandbox Dataset)';
      },
      execute: (rows) => ({
        columns: ALL_COLUMNS,
        rows,
        execSummary: sqlState.lastMutationNotice || 'Ready · Click Apply Mutation to simulate DELETE',
        resultMeta: 'Target row: id = 14 (Crispy Nigerian Plantain Chips Pack of 5)',
      }),
    },
    {
      id: 'delete-verify',
      group: '7. Delete & Verify (DELETE + WHERE)',
      verb: 'VERIFY',
      verbClass: 'verb-select',
      title: '2. Verify deletion (SELECT all)',
      note: 'Section 7.2: Retrieves all remaining products to confirm id = 14 no longer exists in products.',
      getSql: () =>
        '-- 7.2 Retrieve all products to verify that the product has been deleted\nSELECT * FROM products;',
      execute: (rows) => {
        const hasId14 = rows.some((r) => r.id === 14);
        return {
          columns: ALL_COLUMNS,
          rows,
          execSummary: hasId14
            ? `${rows.length} rows (id = 14 still present — run DELETE first)`
            : `${rows.length} rows · Verified: id = 14 deleted`,
          resultMeta: hasId14
            ? 'Run query 7.1 (Apply Mutation) then re-verify here'
            : 'Confirmed: product #14 is no longer in naijamart_db.products',
        };
      },
    },
  ];

  function renderSqlSchema() {
    dom.schemaTableBody.innerHTML = NAIJAMART_SCHEMA.map((col) => {
      const chips = col.constraints
        .map((c) => {
          const isPk = c === 'PRIMARY KEY';
          return `<span class="constraint-chip ${isPk ? 'constraint-chip-pk' : ''}">${escapeHtml(c)}</span>`;
        })
        .join('');
      return `
        <tr>
          <td><code>${escapeHtml(col.column)}</code></td>
          <td><span class="type-badge">${escapeHtml(col.type)}</span></td>
          <td><div class="constraint-list">${chips}</div></td>
          <td>${escapeHtml(col.description)}</td>
        </tr>
      `;
    }).join('');
  }

  function renderSqlKpis() {
    const rows = sqlState.products;
    dom.sqlKpiRecords.textContent = String(rows.length);
    const lowStock = rows.filter((p) => Number(p.quantity) < 10).length;
    dom.sqlKpiLowStock.textContent = String(lowStock);
    const totalVal = rows.reduce((sum, p) => sum + Number(p.price) * Number(p.quantity), 0);
    dom.sqlKpiTotalValue.textContent =
      '₦' + Math.round(totalVal).toLocaleString('en-NG');
  }

  function renderSqlQueryCatalog() {
    const grouped = new Map();
    SQL_QUERY_DEFINITIONS.forEach((q) => {
      if (!grouped.has(q.group)) grouped.set(q.group, []);
      grouped.get(q.group).push(q);
    });

    let html = '';
    grouped.forEach((queries, groupTitle) => {
      html += `
        <div class="query-group">
          <div class="query-group-title">${escapeHtml(groupTitle)}</div>
          <div class="query-btn-list">
            ${queries
              .map((q) => {
                const active = q.id === sqlState.activeQueryId;
                return `
                  <button
                    type="button"
                    class="query-btn ${active ? 'is-active' : ''}"
                    data-sql-query-id="${escapeHtml(q.id)}"
                    aria-pressed="${active ? 'true' : 'false'}"
                  >
                    <span class="sql-verb ${escapeHtml(q.verbClass)}">${escapeHtml(q.verb)}</span>
                    <span>${escapeHtml(q.title)}</span>
                  </button>
                `;
              })
              .join('')}
          </div>
        </div>
      `;
    });

    dom.sqlQueryGroups.innerHTML = html;
  }

  function renderActiveSqlQuery() {
    const queryDef =
      SQL_QUERY_DEFINITIONS.find((q) => q.id === sqlState.activeQueryId) ||
      SQL_QUERY_DEFINITIONS[0];

    const sqlText = queryDef.getSql();
    const result = queryDef.execute(sqlState.products);

    dom.activeQueryBadge.textContent = queryDef.verb;
    dom.activeQueryTitle.textContent = queryDef.title;
    dom.sqlCodeDisplay.innerHTML = highlightSql(sqlText);
    dom.sqlQueryNote.textContent = queryDef.note;
    dom.sqlExecPill.textContent = result.execSummary;
    dom.sqlResultMeta.textContent = result.resultMeta;
    dom.btnRunMutation.hidden = !queryDef.isMutation;

    // Render result table header
    dom.sqlResultHead.innerHTML = `
      <tr>
        ${result.columns.map((col) => `<th scope="col">${escapeHtml(col)}</th>`).join('')}
      </tr>
    `;

    // Render result table rows
    if (!result.rows.length) {
      dom.sqlResultBody.innerHTML = `
        <tr>
          <td colspan="${result.columns.length}" style="text-align:center; padding: 24px; color: var(--ink-500);">
            0 rows matched this query in the current sandbox dataset.
          </td>
        </tr>
      `;
    } else {
      dom.sqlResultBody.innerHTML = result.rows
        .map((row) => {
          const isHighlighted = sqlState.highlightedIds.has(row.id);
          const isLowStock = Number(row.quantity) < 10;
          const rowClasses = [
            isHighlighted ? 'row-highlighted' : '',
            isLowStock ? 'row-low-stock' : '',
          ]
            .filter(Boolean)
            .join(' ');

          const cells = result.columns
            .map((col) => {
              if (col === 'price') {
                return `<td><strong>${escapeHtml(formatNaira(row.price))}</strong></td>`;
              }
              if (col === 'quantity') {
                return `<td class="qty-cell">${escapeHtml(row.quantity)}</td>`;
              }
              if (col === 'id') {
                return `<td><code>#${escapeHtml(row.id)}</code></td>`;
              }
              if (col === 'category') {
                return `<td><span class="pill pill-cat-default">${escapeHtml(row.category)}</span></td>`;
              }
              if (col === 'created_at') {
                return `<td><code>${escapeHtml(row.created_at)}</code></td>`;
              }
              return `<td>${escapeHtml(row[col])}</td>`;
            })
            .join('');

          return `<tr class="${rowClasses}">${cells}</tr>`;
        })
        .join('');
    }

    renderSqlKpis();
  }

  function syncSqlCategoryOptions() {
    const distinctCategories = [];
    const seen = new Set();
    // Prioritize 'Beverages' first if present so default query 4.3 matches naijamart_inventory.sql
    sqlState.products.forEach((p) => {
      if (p.category && !seen.has(p.category)) {
        seen.add(p.category);
        distinctCategories.push(p.category);
      }
    });
    if (seen.has('Beverages')) {
      const idx = distinctCategories.indexOf('Beverages');
      if (idx > 0) {
        distinctCategories.splice(idx, 1);
        distinctCategories.unshift('Beverages');
      }
    }

    const previousSelection = sqlState.selectedCategory;
    dom.sqlCategorySelect.innerHTML = '';
    distinctCategories.forEach((cat) => {
      const opt = document.createElement('option');
      opt.value = cat;
      opt.textContent = cat;
      dom.sqlCategorySelect.appendChild(opt);
    });

    if (seen.has(previousSelection)) {
      sqlState.selectedCategory = previousSelection;
    } else if (distinctCategories.length > 0) {
      sqlState.selectedCategory = distinctCategories[0];
    }
    dom.sqlCategorySelect.value = sqlState.selectedCategory;
  }

  function resetSqlSandbox() {
    sqlState.products = SEED_PRODUCTS.map((p) => ({ ...p }));
    sqlState.highlightedIds = new Set();
    sqlState.lastMutationNotice = '';
    syncSqlCategoryOptions();
    renderActiveSqlQuery();
    showToast('Sandbox Reset', 'NaijaMart preview dataset restored to all 14 original records.', 'info');
  }

  /* ------------------------------------------------------------------------
     12. Navigation & Event Binding
     ------------------------------------------------------------------------ */

  function switchWorkspace(targetWorkspace) {
    const isNaijaChop = targetWorkspace === 'naijachop';
    dom.workspaceNaijachop.hidden = !isNaijaChop;
    dom.workspaceNaijachop.classList.toggle('is-active', isNaijaChop);
    dom.workspaceNaijamart.hidden = isNaijaChop;
    dom.workspaceNaijamart.classList.toggle('is-active', !isNaijaChop);

    dom.workspaceTabs.forEach((tab) => {
      const active = tab.dataset.workspace === targetWorkspace;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
    });
  }

  function switchNaijaChopSubview(targetView) {
    const isMeals = targetView === 'meals';
    dom.panelMeals.hidden = !isMeals;
    dom.panelMeals.classList.toggle('is-active', isMeals);
    dom.panelOrders.hidden = isMeals;
    dom.panelOrders.classList.toggle('is-active', !isMeals);

    dom.subnavTabs.forEach((tab) => {
      const active = tab.dataset.subview === targetView;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
    });

    if (!isMeals && state.apiOnline) {
      fetchOrders();
    }
  }

  function bindEvents() {
    // Workspace tabs
    dom.workspaceTabs.forEach((tab) => {
      tab.addEventListener('click', () => switchWorkspace(tab.dataset.workspace));
    });

    // Subview tabs
    dom.subnavTabs.forEach((tab) => {
      tab.addEventListener('click', () => switchNaijaChopSubview(tab.dataset.subview));
    });

    // Mobile jump to cart
    dom.btnJumpCart.addEventListener('click', () => {
      switchNaijaChopSubview('meals');
      dom.cartAside.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    // API URL configuration & reconnect
    dom.apiConfigForm.addEventListener('submit', (e) => {
      e.preventDefault();
      state.apiBaseUrl = normalizeBaseUrl(dom.apiBaseUrlInput.value);
      dom.apiBaseUrlInput.value = state.apiBaseUrl;
      localStorage.setItem(STORAGE_API_KEY, state.apiBaseUrl);
      connectToApi({ silent: false });
    });

    dom.btnRetryConnection.addEventListener('click', () => connectToApi({ silent: false }));

    // Meals filters (debounced search)
    const debouncedMealSearch = debounce(() => {
      state.mealFilters.search = dom.mealSearch.value;
      fetchMeals();
    }, 300);

    dom.mealSearch.addEventListener('input', debouncedMealSearch);

    dom.mealCategoryFilter.addEventListener('change', () => {
      state.mealFilters.category = dom.mealCategoryFilter.value;
      fetchMeals();
    });

    dom.mealAvailabilityFilter.addEventListener('change', () => {
      state.mealFilters.is_available = dom.mealAvailabilityFilter.value;
      fetchMeals();
    });

    dom.btnResetMealFilters.addEventListener('click', () => {
      dom.mealSearch.value = '';
      dom.mealCategoryFilter.value = '';
      dom.mealAvailabilityFilter.value = '';
      state.mealFilters = { search: '', category: '', is_available: '' };
      fetchMeals();
    });

    dom.btnRefreshMeals.addEventListener('click', () => fetchMeals());
    dom.btnOpenAddMeal.addEventListener('click', openAddMealModal);

    // Event delegation on Meals Grid
    dom.mealsGrid.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn || btn.disabled) return;
      const mealId = btn.dataset.mealId;
      const action = btn.dataset.action;

      if (action === 'add-to-cart') addMealToCart(mealId);
      else if (action === 'edit-meal') openEditMealModal(mealId);
      else if (action === 'delete-meal') promptDeleteMeal(mealId);
    });

    // Event delegation on Cart Items
    dom.cartItemsContainer.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-cart-action]');
      if (!btn) return;
      const mealId = btn.dataset.mealId;
      const action = btn.dataset.cartAction;

      if (action === 'inc') updateCartQuantity(mealId, 1);
      else if (action === 'dec') updateCartQuantity(mealId, -1);
      else if (action === 'remove') removeCartItem(mealId);
    });

    dom.btnClearCart.addEventListener('click', clearCart);

    // Checkout form submit & live error clearing
    dom.checkoutForm.addEventListener('submit', handleCheckoutSubmit);
    dom.checkoutForm.addEventListener('input', (e) => {
      if (e.target.getAttribute('aria-invalid') === 'true') {
        e.target.removeAttribute('aria-invalid');
        const errSpan = e.target.parentElement && e.target.parentElement.querySelector('.field-error');
        if (errSpan) errSpan.textContent = '';
      }
    });

    // Meal modal form submit & live error clearing
    dom.mealForm.addEventListener('submit', handleMealFormSubmit);
    dom.mealForm.addEventListener('input', (e) => {
      if (e.target.getAttribute('aria-invalid') === 'true') {
        e.target.removeAttribute('aria-invalid');
        const errSpan = e.target.parentElement && e.target.parentElement.querySelector('.field-error');
        if (errSpan) errSpan.textContent = '';
      }
    });

    // Order edit modal form submit & live error clearing
    dom.orderEditForm.addEventListener('submit', handleOrderEditSubmit);
    dom.orderEditForm.addEventListener('input', (e) => {
      if (e.target.getAttribute('aria-invalid') === 'true') {
        e.target.removeAttribute('aria-invalid');
        const errSpan = e.target.parentElement && e.target.parentElement.querySelector('.field-error');
        if (errSpan) errSpan.textContent = '';
      }
    });

    // Orders filters
    dom.orderStatusFilter.addEventListener('change', () => {
      state.orderFilters.status = dom.orderStatusFilter.value;
      fetchOrders();
    });

    const debouncedOrderEmail = debounce(() => {
      state.orderFilters.customer_email = dom.orderEmailFilter.value;
      fetchOrders();
    }, 350);

    dom.orderEmailFilter.addEventListener('input', debouncedOrderEmail);

    dom.btnResetOrderFilters.addEventListener('click', () => {
      dom.orderStatusFilter.value = '';
      dom.orderEmailFilter.value = '';
      state.orderFilters = { status: '', customer_email: '' };
      fetchOrders();
    });

    dom.btnRefreshOrders.addEventListener('click', () => fetchOrders());

    // Event delegation on Orders List
    dom.ordersList.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-order-action]');
      if (!btn || btn.disabled) return;
      const orderId = btn.dataset.orderId;
      const action = btn.dataset.orderAction;

      if (action === 'update-status') {
        const card = btn.closest('.order-card');
        const select = card && card.querySelector('select[data-role="order-status-select"]');
        if (select) updateOrderStatus(orderId, select.value);
      } else if (action === 'edit-order') {
        openEditOrderModal(orderId);
      } else if (action === 'cancel-order') {
        promptCancelOrder(orderId);
      }
    });

    // Confirm modal action
    dom.btnConfirmAction.addEventListener('click', async () => {
      const cb = state.pendingConfirmCallback;
      state.pendingConfirmCallback = null;
      closeModal('confirm-modal');
      if (typeof cb === 'function') await cb();
    });

    // Modal close buttons & backdrop clicks
    document.querySelectorAll('[data-close-modal]').forEach((btn) => {
      btn.addEventListener('click', () => closeModal(btn.dataset.closeModal));
    });

    [dom.mealModal, dom.orderModal, dom.confirmModal].forEach((backdrop) => {
      backdrop.addEventListener('click', (e) => {
        if (e.target === backdrop) closeModal(backdrop.id);
      });
    });

    // Keyboard Escape to close active modal + Tab/Shift+Tab focus trap
    document.addEventListener('keydown', (e) => {
      if (!state.activeModalId) return;

      if (e.key === 'Escape') {
        closeModal(state.activeModalId);
        return;
      }

      if (e.key === 'Tab') {
        const modalEl = document.getElementById(state.activeModalId);
        if (!modalEl) return;
        const focusable = Array.from(
          modalEl.querySelectorAll(
            'button:not(:disabled), [href], input:not([type="hidden"]):not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => el.offsetParent !== null);

        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];

        if (e.shiftKey) {
          if (document.activeElement === first || !modalEl.contains(document.activeElement)) {
            e.preventDefault();
            last.focus();
          }
        } else if (document.activeElement === last || !modalEl.contains(document.activeElement)) {
          e.preventDefault();
          first.focus();
        }
      }
    });

    // NaijaMart SQL Explorer events
    dom.sqlQueryGroups.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-sql-query-id]');
      if (!btn) return;
      sqlState.activeQueryId = btn.dataset.sqlQueryId;
      sqlState.lastMutationNotice = '';
      renderSqlQueryCatalog();
      renderActiveSqlQuery();
    });

    dom.sqlCategorySelect.addEventListener('change', () => {
      sqlState.selectedCategory = dom.sqlCategorySelect.value;
      sqlState.activeQueryId = 'select-category';
      sqlState.lastMutationNotice = '';
      renderSqlQueryCatalog();
      renderActiveSqlQuery();
    });

    dom.btnRunMutation.addEventListener('click', () => {
      const queryDef = SQL_QUERY_DEFINITIONS.find((q) => q.id === sqlState.activeQueryId);
      if (!queryDef || typeof queryDef.applyMutation !== 'function') return;
      const summary = queryDef.applyMutation();
      sqlState.lastMutationNotice = summary;
      syncSqlCategoryOptions();
      renderActiveSqlQuery();
      showToast('SQL Sandbox Updated', summary, 'success');
    });

    dom.btnCopySql.addEventListener('click', async () => {
      const queryDef =
        SQL_QUERY_DEFINITIONS.find((q) => q.id === sqlState.activeQueryId) ||
        SQL_QUERY_DEFINITIONS[0];
      try {
        await copyToClipboard(queryDef.getSql());
        const original = dom.btnCopySql.textContent;
        dom.btnCopySql.textContent = 'Copied!';
        showToast('SQL Copied', 'Query copied to clipboard.', 'success', 2400);
        setTimeout(() => {
          dom.btnCopySql.textContent = original;
        }, 1500);
      } catch {
        showToast('Copy Failed', 'Clipboard access was blocked by the browser.', 'error');
      }
    });

    dom.btnCopyDdl.addEventListener('click', async () => {
      try {
        await copyToClipboard(CREATE_DDL_SQL);
        showToast('DDL Copied', 'CREATE DATABASE & CREATE TABLE statements copied.', 'success', 2600);
      } catch {
        showToast('Copy Failed', 'Clipboard access was blocked by the browser.', 'error');
      }
    });

    dom.btnResetSqlData.addEventListener('click', resetSqlSandbox);
  }

  /* ------------------------------------------------------------------------
     13. Initialize App
     ------------------------------------------------------------------------ */

  function init() {
    dom.apiBaseUrlInput.value = state.apiBaseUrl;
    bindEvents();
    renderCart();

    // Initialize standalone NaijaMart SQL Explorer
    renderSqlSchema();
    syncSqlCategoryOptions();
    renderSqlQueryCatalog();
    renderActiveSqlQuery();

    // Connect to live NaijaChop FastAPI backend
    connectToApi({ silent: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
