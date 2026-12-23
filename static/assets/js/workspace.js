(() => {
  "use strict";

  const TOKEN_KEY = "zaptruv_session_token";
  const token = sessionStorage.getItem(TOKEN_KEY);
  const $ = (id) => document.getElementById(id);

  if (!token) {
    location.replace("/login");
    return;
  }

  async function api(path) {
    const response = await fetch(path, {
      headers: { Authorization: `Bearer ${token}` }
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.detail || "Unable to load this workspace.");
    }
    return result;
  }

  function showError(error) {
    const node = $("workspace-message");
    if (node) {
      node.textContent = error.message;
      node.className = "error";
    }
  }

  function renderRecords(target, records, emptyMessage) {
    if (!target) return;
    if (!records.length) {
      target.innerHTML = `<p class="muted">${emptyMessage}</p>`;
      return;
    }

    target.replaceChildren();
    records.forEach((record) => {
      const item = document.createElement("div");
      item.className = "item";
      const heading = document.createElement("strong");
      heading.textContent = record.subject || record.name || "Assigned record";
      const detail = document.createElement("p");
      detail.className = "muted";
      detail.textContent = `Status: ${record.status || "pending"}`;
      item.append(heading, detail);
      target.append(item);
    });
  }

  async function loadCustomer() {
    const data = await api("/api/v1/workspace/customer/summary");
    $("customer-name").textContent = data.customer.name || "there";
    $("customer-company").textContent =
      data.customer.company || "Your ZAPTRUV customer account";
    renderRecords($("inquiries"), data.inquiries, "No inquiries have been recorded yet.");
  }

  async function loadStaff() {
    const data = await api("/api/v1/workspace/staff/summary");
    renderRecords($("staff-inquiries"), data.assigned_inquiries,
      "You have no assigned inquiries at the moment.");
    renderRecords($("staff-leads"), data.assigned_leads,
      "You have no assigned leads at the moment.");
  }

  if (location.pathname === "/portal") {
    loadCustomer().catch(showError);
  } else if (location.pathname === "/staff") {
    loadStaff().catch(showError);
  }

  $("logout-button")?.addEventListener("click", () => {
    sessionStorage.removeItem(TOKEN_KEY);
    location.replace("/login");
  });
})();
