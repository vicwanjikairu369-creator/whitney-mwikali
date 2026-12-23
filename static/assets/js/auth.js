(() => {
  const API = "/api/v1/auth";
  const TOKEN_KEY = "zaptruv_session_token";
  const form = document.getElementById("login-form");
  const message = document.getElementById("login-message");
  const button = document.getElementById("login-button");
  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const showMessage = (element, text, isError = false) => {
    if (!element) return;
    element.textContent = text;
    element.classList.toggle("error", isError);
  };

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const email = form.elements.username.value.trim().toLowerCase();
      const password = form.elements.password.value;

      button.disabled = true;
      button.textContent = "Signing in…";
      showMessage(message, "");

      try {
        const body = new URLSearchParams();
        body.set("username", email);
        body.set("password", password);

        const response = await fetch(`${API}/login`, {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body
        });

        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(result.detail || "Sign-in failed. Check your details and account status.");
        }

        if (!result.access_token) throw new Error("The server did not return a session token.");

        sessionStorage.setItem(TOKEN_KEY, result.access_token);
        const destinationResponse = await fetch("/api/v1/workspace/destination", {
          headers: { Authorization: `Bearer ${result.access_token}` }
        });
        const destination = await destinationResponse.json().catch(() => ({}));

        if (!destinationResponse.ok || !destination.destination) {
          throw new Error(destination.detail || "Your workspace could not be identified.");
        }

        window.location.assign(destination.destination);
      } catch (error) {
        showMessage(message, error.message || "Unable to sign in.", true);
        button.disabled = false;
        button.innerHTML = 'Sign in <span>↗</span>';
      }
    });
  }

  const accountName = document.getElementById("account-name");
  if (accountName) {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (!token) {
      window.location.replace("/login");
      return;
    }

    fetch(`${API}/me`, {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(async response => {
        if (!response.ok) throw new Error("Your session has expired. Please sign in again.");
        return response.json();
      })
      .then(user => {
        accountName.textContent = user.full_name || "there";
        document.getElementById("account-email").textContent = user.email || "";
      })
      .catch(error => {
        sessionStorage.removeItem(TOKEN_KEY);
        showMessage(document.getElementById("dashboard-message"), error.message, true);
        window.location.replace("/login");
      });
  }

  const logout = document.getElementById("logout-button");
  if (logout) {
    logout.addEventListener("click", () => {
      sessionStorage.removeItem(TOKEN_KEY);
      window.location.replace("/login");
    });
  }
})();
