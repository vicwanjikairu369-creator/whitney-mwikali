(() => {
  "use strict";

  const TOKEN_KEY = "zaptruv_session_token";
  const token = sessionStorage.getItem(TOKEN_KEY);
  const $ = (id) => document.getElementById(id);
  const state = { data: null, view: "overview", organizationId: null, toastTimer: null };

  if (!token) {
    window.location.replace("/login");
    return;
  }

  const escapeHTML = (value) => String(value ?? "")
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

  const number = (value) => new Intl.NumberFormat().format(Number(value || 0));
  const money = (value, currency = "KES") => {
    const amount = Number(value || 0);
    return new Intl.NumberFormat("en-KE", {
      style: "currency", currency, maximumFractionDigits: 0
    }).format(amount);
  };
  const shortDate = (value) => {
    if (!value) return "—";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? "—"
      : parsed.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  };
  const initials = (value) => String(value || "Z").trim().split(/\s+/).slice(0, 2)
    .map(part => part[0] || "").join("").toUpperCase();

  function toast(message) {
    const element = $("toast");
    element.textContent = message;
    element.classList.add("show");
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => element.classList.remove("show"), 3200);
  }

  async function api(path) {
    const response = await fetch(path, {
      headers: { Authorization: `Bearer ${token}`, Accept: "application/json" }
    });

    if (response.status === 401) {
      sessionStorage.removeItem(TOKEN_KEY);
      window.location.replace("/login");
      throw new Error("Your session has expired.");
    }

    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
    return body;
  }

  function showView(name) {
    const valid = ["overview", "crm", "sales", "projects", "organizations", "services"];
    if (!valid.includes(name)) return;

    state.view = name;
    document.querySelectorAll(".view-section").forEach(section => {
      section.classList.toggle("active", section.id === `view-${name}`);
    });
    document.querySelectorAll("[data-view]").forEach(button => {
      button.classList.toggle("active", button.dataset.view === name);
    });

    const titles = {
      overview: "Overview", crm: "CRM", sales: "Sales & quotations",
      projects: "Projects", organizations: "Organizations", services: "Services"
    };
    $("breadcrumb-current").textContent = titles[name];
    $("sidebar").classList.remove("open");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderActivity(items) {
    const host = $("activity-chart");
    if (!items || !items.length || items.every(item => !item.total)) {
      host.innerHTML = '<div class="chart-empty">No activity recorded in the last six months yet.</div>';
      return;
    }

    const max = Math.max(1, ...items.map(item => Number(item.total || 0)));
    host.innerHTML = items.map(item => {
      const total = Number(item.total || 0);
      const height = total ? Math.max(5, total / max * 100) : 2;
      return `<div class="chart-column" title="${escapeHTML(item.month)}: ${number(total)} records">
        <div class="chart-bar-track"><div class="chart-bar" style="height:${height}%"></div></div>
        <span class="chart-month">${escapeHTML(item.month)}</span>
      </div>`;
    }).join("");
  }

  function renderStages(items, total) {
    const host = $("opportunity-chart");
    $("opportunity-total").textContent = number(total);

    if (!items || !items.length) {
      host.innerHTML = '<div class="chart-empty">No opportunity stages to display yet.</div>';
      return;
    }

    const max = Math.max(1, ...items.map(item => Number(item.total || 0)));
    host.innerHTML = items.map(item => {
      const value = Number(item.total || 0);
      const width = Math.max(2, value / max * 100);
      return `<div class="stage-row">
        <span class="stage-name" title="${escapeHTML(item.label)}">${escapeHTML(item.label)}</span>
        <div class="stage-track"><div class="stage-fill" style="width:${width}%"></div></div>
        <span class="stage-value">${number(value)}</span>
      </div>`;
    }).join("");
  }

  function renderRecent(hostId, records, type) {
    const host = $(hostId);
    if (!records || !records.length) {
      host.innerHTML = '<div class="chart-empty">No records yet. Your new records will appear here.</div>';
      return;
    }

    host.innerHTML = records.map(record => {
      let title = "";
      let subtitle = "";
      let status = "";

      if (type === "lead") {
        title = `${record.first_name || ""} ${record.last_name || ""}`.trim() || "Unnamed lead";
        subtitle = record.company_name || record.email || "Lead record";
        status = record.status || "new";
      } else {
        title = record.title || "Untitled project";
        subtitle = record.project_code || "Project record";
        status = record.status || "unknown";
      }

      return `<div class="record-row">
        <div class="record-avatar">${escapeHTML(initials(title))}</div>
        <div class="record-copy"><strong>${escapeHTML(title)}</strong><small>${escapeHTML(subtitle)}</small></div>
        <span class="record-tag">${escapeHTML(status)}</span>
      </div>`;
    }).join("");
  }

  function emptyRow(columns, message) {
    return `<tr><td colspan="${columns}" class="empty-row">${escapeHTML(message)}</td></tr>`;
  }

  function renderLeads(records) {
    $("crm-table").innerHTML = records.length ? records.map(record => `
      <tr>
        <td class="table-primary">${escapeHTML(`${record.first_name || ""} ${record.last_name || ""}`.trim() || "Unnamed lead")}</td>
        <td>${escapeHTML(record.company_name || "—")}</td>
        <td>${escapeHTML(record.email || "—")}</td>
        <td><span class="status-pill">${escapeHTML(record.status || "new")}</span></td>
        <td>${shortDate(record.created_at)}</td>
      </tr>`).join("") : emptyRow(5, "No lead records found in this workspace.");
  }

  function renderClients(records) {
    $("clients-table").innerHTML = records.length ? records.map(record => `
      <tr>
        <td class="table-primary">${escapeHTML(`${record.first_name || ""} ${record.last_name || ""}`.trim() || "Unnamed client")}</td>
        <td>${escapeHTML(record.company_name || "—")}</td>
        <td>${escapeHTML(record.email || "—")}</td>
        <td><span class="status-pill">${escapeHTML(record.status || "active")}</span></td>
        <td>${escapeHTML(record.phone || "—")}</td>
      </tr>`).join("") : emptyRow(5, "No client records found in this workspace.");
  }

  function renderOpportunities(records, currency) {
    $("sales-table").innerHTML = records.length ? records.map(record => `
      <tr>
        <td class="table-primary">${escapeHTML(record.title || "Untitled opportunity")}</td>
        <td><span class="status-pill">${escapeHTML(record.stage || "—")}</span></td>
        <td>${money(record.estimated_value, record.currency || currency)}</td>
        <td>${number(record.probability)}%</td>
        <td>${shortDate(record.expected_close_date)}</td>
      </tr>`).join("") : emptyRow(5, "No sales opportunities found in this workspace.");
  }

  function renderProjects(records, currency) {
    $("projects-table").innerHTML = records.length ? records.map(record => `
      <tr>
        <td class="table-primary">${escapeHTML(record.title || "Untitled project")}</td>
        <td>${escapeHTML(record.project_code || "—")}</td>
        <td><span class="status-pill">${escapeHTML(record.status || "—")}</span></td>
        <td>${record.budget_amount == null ? "—" : money(record.budget_amount, record.currency || currency)}</td>
        <td>${shortDate(record.target_end_date)}</td>
      </tr>`).join("") : emptyRow(5, "No projects found in this workspace.");
  }

  function renderOrganizations(records) {
    $("organization-cards").innerHTML = records.length ? records.map(item => `
      <article class="organization-card">
        <div class="organization-symbol">⌂</div>
        <h3>${escapeHTML(item.name)}</h3>
        <p>${escapeHTML(item.slug || "Organization workspace")}</p>
        <span class="member-type">${escapeHTML(item.member_type || "member")}</span>
      </article>`).join("") : '<div class="chart-empty">No active organization memberships found.</div>';
  }

  function render(data) {
    state.data = data;
    const metrics = data.metrics || {};
    const recent = data.recent || {};
    const charts = data.charts || {};
    const currency = metrics.currency || "KES";

    $("user-name").textContent = data.user?.name || "Workspace user";
    $("user-email").textContent = data.user?.email || "";
    $("user-avatar").textContent = initials(data.user?.name);
    $("greeting-title").textContent = `Good day, ${(data.user?.name || "there").split(" ")[0]}.`;

    const now = new Date();
    $("today-date").textContent = now.toLocaleDateString(undefined, {
      weekday: "long", day: "numeric", month: "long", year: "numeric"
    });

    const select = $("organization-select");
    const selected = String(data.organization?.id || "");
    select.innerHTML = (data.organizations || []).map(org =>
      `<option value="${escapeHTML(org.id)}" ${String(org.id) === selected ? "selected" : ""}>${escapeHTML(org.name)}</option>`
    ).join("") || '<option value="">No active organization</option>';
    state.organizationId = selected || null;

    $("workspace-notice").hidden = !data.message;
    if (data.message) $("workspace-notice-text").textContent = data.message;

    $("metric-leads").textContent = number(metrics.leads);
    $("metric-clients").textContent = number(metrics.clients);
    $("metric-pipeline").textContent = money(metrics.pipeline_value, currency);
    $("metric-projects").textContent = number(metrics.active_projects);
    $("metric-project-total").textContent = number(metrics.projects);

    $("crm-lead-count").textContent = number(metrics.leads);
    $("crm-client-count").textContent = number(metrics.clients);
    $("crm-inquiry-count").textContent = number(metrics.inquiries);
    $("sales-opportunity-count").textContent = number(metrics.opportunities);
    $("sales-pipeline-value").textContent = money(metrics.pipeline_value, currency);
    $("sales-quotation-count").textContent = number(metrics.quotations);
    $("sales-quoted-value").textContent = money(metrics.quoted_value, currency);
    $("project-total-count").textContent = number(metrics.projects);
    $("project-active-count").textContent = number(metrics.active_projects);
    $("service-count").textContent = number(metrics.active_services);

    renderActivity(charts.activity || []);
    renderStages(charts.opportunities || [], metrics.opportunities);
    renderRecent("recent-leads", recent.leads || [], "lead");
    renderRecent("recent-projects", recent.projects || [], "project");
    renderLeads(recent.leads || []);
    renderClients(recent.clients || []);
    renderOpportunities(recent.opportunities || [], currency);
    renderProjects(recent.projects || [], currency);
    renderOrganizations(data.organizations || []);

    $("last-updated").textContent = `UPDATED ${new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}`;
  }

  async function loadDashboard(organizationId = null) {
    $("refresh-button").textContent = "…";
    try {
      const query = organizationId ? `?organization_id=${encodeURIComponent(organizationId)}` : "";
      const data = await api(`/api/v1/dashboard/summary${query}`);
      render(data);
    } catch (error) {
      toast(error.message || "Unable to load dashboard data.");
      if (!state.data) {
        $("greeting-subtitle").textContent = "We could not load your workspace data. Refresh to try again.";
      }
    } finally {
      $("refresh-button").textContent = "↻";
    }
  }

  function filterTable(inputId, tableId) {
    const input = $(inputId);
    if (!input) return;
    input.addEventListener("input", () => {
      const query = input.value.toLowerCase();
      $(tableId).querySelectorAll("tr").forEach(row => {
        row.hidden = !row.textContent.toLowerCase().includes(query);
      });
    });
  }

  document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  document.querySelectorAll("[data-open-view]").forEach(button => {
    button.addEventListener("click", () => showView(button.dataset.openView));
  });

  $("organization-select").addEventListener("change", event => {
    const id = event.target.value;
    if (id) loadDashboard(id);
  });

  $("refresh-button").addEventListener("click", () => {
    loadDashboard(state.organizationId);
  });

  $("logout-button").addEventListener("click", () => {
    sessionStorage.removeItem(TOKEN_KEY);
    window.location.replace("/login");
  });

  $("menu-button").addEventListener("click", () => {
    $("sidebar").classList.toggle("open");
  });

  $("theme-button").addEventListener("click", () => {
    document.body.classList.toggle("light-theme");
    localStorage.setItem(
      "zaptruv_dashboard_theme",
      document.body.classList.contains("light-theme") ? "light" : "dark"
    );
  });

  if (localStorage.getItem("zaptruv_dashboard_theme") === "light") {
    document.body.classList.add("light-theme");
  }

  filterTable("crm-search", "crm-table");
  filterTable("sales-search", "sales-table");
  filterTable("project-search", "projects-table");

  loadDashboard();
})();
