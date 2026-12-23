(() => {
  "use strict";

  const API = "/api/v1/auth";
  const TOKEN_KEY = "zaptruv_session_token";
  const $ = (selector) => document.querySelector(selector);

  function showMessage(message, isError = false) {
    const node = $("#message");
    if (!node) return;
    node.textContent = message;
    node.style.color = isError ? "#ff9b9b" : "#9dc5ff";
  }

  function setBusy(form, busy) {
    const button = form.querySelector('button[type="submit"]');
    if (!button) return;
    button.disabled = busy;
    if (busy) {
      button.dataset.originalText = button.textContent;
      button.textContent = "Please wait…";
    } else {
      button.textContent = button.dataset.originalText || "Continue";
    }
  }

  async function request(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        ...(options.headers || {}),
      },
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || data.message || "The request could not be completed.");
    }
    return data;
  }

  async function routeToAuthorizedWorkspace() {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (!token) {
      location.replace("/login");
      return;
    }

    const response = await fetch("/api/v1/workspace/destination", {
      headers: { Authorization: `Bearer ${token}` }
    });
    const result = await response.json().catch(() => ({}));

    if (!response.ok || !result.destination) {
      throw new Error(result.detail || "Your workspace could not be identified.");
    }

    location.assign(result.destination);
  }

  function readTokenFromGoogleRedirect() {
    if (!location.hash.includes("access_token=")) return;
    const params = new URLSearchParams(location.hash.slice(1));
    const token = params.get("access_token");
    if (token) {
      sessionStorage.setItem(TOKEN_KEY, token);
      history.replaceState(null, "", location.pathname + location.search);
      routeToAuthorizedWorkspace().catch(error => showMessage(error.message, true));
    }
  }

  readTokenFromGoogleRedirect();

  const form = $("#account-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      showMessage("");
      setBusy(form, true);

      const page = location.pathname;
      const values = new FormData(form);

      try {
        if (page === "/login") {
          const body = new URLSearchParams();
          body.set("username", String(values.get("email") || ""));
          body.set("password", String(values.get("password") || ""));

          const result = await request("/login", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body,
          });

          sessionStorage.setItem(TOKEN_KEY, result.access_token);
          await routeToAuthorizedWorkspace();
          return;
        }

        if (page === "/register") {
          const password = String(values.get("password") || "");
          const confirm = String(values.get("confirm_password") || "");
          if (password !== confirm) throw new Error("Your passwords do not match.");

          const result = await request("/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              full_name: values.get("full_name"),
              email: values.get("email"),
              password,
            }),
          });
          const email = String(values.get("email") || "").trim();
          form.reset();
          form.hidden = true;

          const notice = document.getElementById("message");
          if (notice) notice.hidden = true;

          const screen = document.createElement("section");
          screen.className = "account-result";
          screen.setAttribute("role", "status");
          screen.setAttribute("aria-live", "polite");

          const symbol = document.createElement("div");
          symbol.className = "account-result-icon";
          symbol.textContent = "✉";

          const heading = document.createElement("h2");
          heading.textContent = "Check your email";

          const description = document.createElement("p");
          description.textContent = result.message ||
            "If your account can be registered, verification instructions will be sent.";

          const address = document.createElement("p");
          address.className = "account-result-email";
          address.textContent = email;

          const next = document.createElement("p");
          next.textContent =
            "Open the verification link in your email, then return to sign in.";

          const signin = document.createElement("a");
          signin.href = "/login";
          signin.className = "btn account-result-button";
          signin.textContent = "Continue to sign in";

          const retry = document.createElement("button");
          retry.type = "button";
          retry.className = "account-result-secondary";
          retry.textContent = "Back to registration";
          retry.addEventListener("click", () => {
            screen.remove();
            form.hidden = false;
            if (notice) notice.hidden = false;
          });

          screen.append(symbol, heading, address, description, next, signin, retry);
          form.after(screen);
          return;
        }

        if (page === "/forgot-password") {
          const result = await request("/forgot-password", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: values.get("email") }),
          });
          showMessage(result.message);
          return;
        }

        if (page === "/reset-password") {
          const password = String(values.get("password") || "");
          const confirm = String(values.get("confirm_password") || "");
          if (password !== confirm) throw new Error("Your passwords do not match.");

          const token = new URLSearchParams(location.search).get("token");
          if (!token) throw new Error("The password reset link is missing or invalid.");

          const result = await request("/reset-password", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token, password }),
          });
          showMessage(result.message);
          form.reset();
          return;
        }
      } catch (error) {
        showMessage(error.message || "Something went wrong.", true);
      } finally {
        setBusy(form, false);
      }
    });
  }

  const verifyToken = new URLSearchParams(location.search).get("token");

  if (location.pathname === "/verify-email") {
    const message = document.getElementById("message");

    function verificationFailure() {
      showMessage(
        "This verification link is invalid, expired or has already been used. " +
        "Please return to sign in or contact support.",
        true
      );
      if (message) {
        message.setAttribute("role", "alert");
        message.setAttribute("aria-live", "assertive");
      }
    }

    if (!verifyToken) {
      verificationFailure();
    } else {
      showMessage("Verifying your email address…");

      request(`/verify?token=${encodeURIComponent(verifyToken)}`)
        .then(() => {
          showMessage("Email verified successfully.");
          location.replace("/login?verified=1");
        })
        .catch(verificationFailure);
    }
  }

  if (location.pathname === "/login" &&
      new URLSearchParams(location.search).get("verified") === "1") {
    showMessage("Your email is verified. You can now sign in.");
  }

  const googleButton = $("#google-signin");
  googleButton?.addEventListener("click", () => {
    location.assign(`${API}/google/start`);
  });

  const cookiePanel = $("#cookie-panel");
  const cookieSave = $("#cookie-save");

  function loadCookiePreferences() {
    try {
      return JSON.parse(localStorage.getItem("zaptruv_cookie_preferences") || "null");
    } catch {
      return null;
    }
  }

  const preferences = loadCookiePreferences();
  if (cookiePanel && !preferences) cookiePanel.hidden = false;

  if ($("#analytics")) $("#analytics").checked = preferences?.analytics === true;
  if ($("#marketing")) $("#marketing").checked = preferences?.marketing === true;

  cookieSave?.addEventListener("click", () => {
    localStorage.setItem("zaptruv_cookie_preferences", JSON.stringify({
      necessary: true,
      analytics: $("#analytics")?.checked === true,
      marketing: $("#marketing")?.checked === true,
      updated_at: new Date().toISOString(),
    }));
    if (cookiePanel) cookiePanel.hidden = true;
    showMessage("Your cookie preferences have been saved.");
  });

  $("#cookie-close")?.addEventListener("click", () => {
    if (cookiePanel) cookiePanel.hidden = true;
  });

  const token = sessionStorage.getItem(TOKEN_KEY);

  if (location.pathname === "/dashboard") {
    if (!token) {
      location.replace("/login");
      return;
    }

    fetch(`${API}/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Your session has expired.");
        return response.json();
      })
      .then((account) => {
        const name = $("#account-name");
        const email = $("#account-email");
        if (name) name.textContent = account.full_name;
        if (email) email.textContent = account.email;
      })
      .catch(() => {
        sessionStorage.removeItem(TOKEN_KEY);
        location.replace("/login");
      });
  }

  $("#logout-button")?.addEventListener("click", () => {
    sessionStorage.removeItem(TOKEN_KEY);
    location.assign("/login");
  });

  const onboardingForm = $("#organization-form");
  onboardingForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const sessionToken = sessionStorage.getItem(TOKEN_KEY);
    if (!sessionToken) {
      location.assign("/login");
      return;
    }

    const name = String($("#organization-name")?.value || "").trim();
    const legalName = String($("#legal-name")?.value || "").trim();

    try {
      const response = await fetch("/api/v1/organizations", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${sessionToken}`,
        },
        body: JSON.stringify({
          name,
          legal_name: legalName || null,
        }),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || "Could not create the organization.");

      showMessage("Your organization workspace is ready.");
      location.assign("/dashboard");
    } catch (error) {
      showMessage(error.message, true);
    }
  });
})();
