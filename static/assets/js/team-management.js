(() => {
  const panel = document.getElementById("team-management-panel");
  if (!panel) return;

  const status = document.getElementById("team-status");
  const content = document.getElementById("team-content");
  const departments = document.getElementById("team-departments");
  const members = document.getElementById("team-members");
  const departmentSelect = document.getElementById("staff-department");

  let currentOrganization = null;

  function token() {
    return sessionStorage.getItem("access_token")
      || localStorage.getItem("access_token");
  }

  function organizationId() {
    const select =
      document.getElementById("organization-select")
      || document.getElementById("organizationSelect")
      || document.querySelector("select[name='organization_id']");

    if (select && select.value) return select.value;

    const params = new URLSearchParams(location.search);
    return params.get("organization_id")
      || sessionStorage.getItem("organization_id")
      || localStorage.getItem("organization_id");
  }

  async function request(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token()}`,
        ...(options.headers || {})
      }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : `Request failed (${response.status})`
      );
    }

    return data;
  }

  function endpoint(id) {
    return `/api/v1/team/organizations/${encodeURIComponent(id)}`;
  }

  function record(parent, heading, description) {
    const item = document.createElement("div");
    item.className = "team-record";

    const title = document.createElement("strong");
    title.textContent = heading;

    const detail = document.createElement("div");
    detail.textContent = description;
    detail.style.color = "#64748b";
    detail.style.marginTop = "4px";

    item.append(title, detail);
    parent.appendChild(item);
  }

  async function load() {
    const id = organizationId();
    currentOrganization = id;
    content.hidden = true;

    if (!id) {
      status.textContent = "Select an organization on the dashboard first.";
      return;
    }

    if (!token()) {
      status.textContent = "Sign in to manage your organization.";
      return;
    }

    status.textContent = "Loading organization team...";

    try {
      const data = await request(endpoint(id));

      if (String(organizationId()) !== String(id)) return;

      departments.replaceChildren();
      members.replaceChildren();
      departmentSelect.replaceChildren(new Option("No department", ""));

      const names = new Map();

      for (const department of data.departments) {
        names.set(department.id, department.name);

        record(
          departments,
          department.name,
          `${department.code} · ${department.status}`
        );

        if (department.status === "active") {
          departmentSelect.add(
            new Option(department.name, department.id)
          );
        }
      }

      for (const member of data.members) {
        record(
          members,
          member.name,
          `${member.email} · ${member.member_type} · `
          + `${names.get(member.department_id) || "No department"}`
          + ` · ${member.status}`
        );
      }

      if (!data.departments.length) {
        departments.textContent = "No departments created yet.";
      }

      if (!data.members.length) {
        members.textContent = "No organization members found.";
      }

      content.hidden = false;
      status.textContent =
        `${data.departments.length} departments · `
        + `${data.members.length} members`;

    } catch (error) {
      status.textContent = error.message;
    }
  }

  async function submit(form, path, payload) {
    if (!currentOrganization) return;

    const button = form.querySelector("button[type=submit]");
    button.disabled = true;

    try {
      await request(endpoint(currentOrganization) + path, {
        method: "POST",
        body: JSON.stringify(payload)
      });

      form.reset();
      await load();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  }

  document.getElementById("department-form")
    .addEventListener("submit", event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);

      submit(form, "/departments", {
        name: data.get("name"),
        code: data.get("code")
      });
    });

  document.getElementById("staff-form")
    .addEventListener("submit", event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);

      submit(form, "/members", {
        email: data.get("email"),
        department_id: data.get("department_id")
          ? Number(data.get("department_id"))
          : null
      });
    });

  document.getElementById("team-refresh")
    .addEventListener("click", load);

  document.addEventListener("change", event => {
    if (event.target.matches(
      "#organization-select, #organizationSelect, "
      + "select[name='organization_id']"
    )) {
      load();
    }
  });

  load();
})();
