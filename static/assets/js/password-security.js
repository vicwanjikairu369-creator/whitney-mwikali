(() => {
  "use strict";

  const form = document.getElementById("account-form");
  if (!form) return;

  const password = form.querySelector('[name="password"]');
  const confirm = form.querySelector('[name="confirm_password"]');

  if (!password) return;

  const encoder = new TextEncoder();

  function addVisibilityToggle(input) {
    if (!input) return;

    input.autocomplete = "new-password";

    const wrapper = document.createElement("div");
    wrapper.className = "password-input-wrap";

    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "password-toggle";
    toggle.textContent = "Show";
    toggle.setAttribute("aria-label", "Show password");
    toggle.setAttribute("aria-pressed", "false");

    toggle.addEventListener("click", () => {
      const visible = input.type === "password";
      input.type = visible ? "text" : "password";
      toggle.textContent = visible ? "Hide" : "Show";
      toggle.setAttribute("aria-pressed", String(visible));
      toggle.setAttribute(
        "aria-label",
        visible ? "Hide password" : "Show password"
      );
    });

    wrapper.appendChild(toggle);
  }

  addVisibilityToggle(password);
  addVisibilityToggle(confirm);

  const meter = document.createElement("div");
  meter.className = "password-strength";
  meter.innerHTML = `
    <div class="strength-heading">
      <span>Password strength</span>
      <strong id="strength-label">Not entered</strong>
    </div>
    <div class="strength-track">
      <div id="strength-fill"></div>
    </div>
    <ul class="password-rules">
      <li id="rule-length">At least 12 characters</li>
      <li id="rule-limit">Within the 72-byte security limit</li>
      <li id="rule-mixed">Mix uppercase and lowercase letters</li>
      <li id="rule-number">Include a number</li>
      <li id="rule-symbol">Include a special character</li>
    </ul>
    <p id="password-tip" class="password-tip"></p>
  `;

  password.closest(".field").insertAdjacentElement("afterend", meter);

  const match = document.createElement("p");
  match.className = "password-match";
  match.setAttribute("aria-live", "polite");

  if (confirm) {
    confirm.closest(".field").insertAdjacentElement("afterend", match);
  }

  function updateRule(id, passed) {
    const item = document.getElementById(id);
    item.classList.toggle("passed", passed);
  }

  function updateStrength() {
    const value = password.value;
    const bytes = encoder.encode(value).length;

    const rules = {
      length: value.length >= 12,
      limit: bytes <= 72,
      mixed: /[a-z]/.test(value) && /[A-Z]/.test(value),
      number: /[0-9]/.test(value),
      symbol: /[^a-zA-Z0-9\s]/.test(value)
    };

    Object.entries(rules).forEach(([key, passed]) => {
      updateRule(`rule-${key}`, Boolean(value) && passed);
    });

    const score = [
      rules.length,
      rules.mixed,
      rules.number,
      rules.symbol,
      value.length >= 16
    ].filter(Boolean).length;

    let label = "Not entered";
    let color = "#64748b";
    let width = "0%";
    let tip = "Use a long, unique password or passphrase.";

    if (value) {
      if (!rules.length || score <= 1) {
        label = "Weak";
        color = "#ef4444";
        width = "25%";
        tip = "Make it longer. Try several unrelated words.";
      } else if (score <= 2) {
        label = "Fair";
        color = "#f59e0b";
        width = "50%";
        tip = "Consider adding more length, numbers or symbols.";
      } else if (score <= 4) {
        label = "Good";
        color = "#3b82f6";
        width = "75%";
        tip = "A longer, unique passphrase can improve security.";
      } else {
        label = "Strong";
        color = "#16a34a";
        width = "100%";
        tip = "Looks strong. Do not reuse it on other websites.";
      }

      if (!rules.limit) {
        label = "Too long";
        color = "#ef4444";
        tip = "Use no more than 72 UTF-8 bytes.";
      }
    }

    const strengthLabel = document.getElementById("strength-label");
    const fill = document.getElementById("strength-fill");

    strengthLabel.textContent = label;
    strengthLabel.style.color = color;
    fill.style.width = width;
    fill.style.backgroundColor = color;
    document.getElementById("password-tip").textContent = tip;

    password.setCustomValidity(
      !rules.limit
        ? "Password must not exceed 72 UTF-8 bytes."
        : !rules.length && value
          ? "Password must contain at least 12 characters."
          : ""
    );

    updateMatch();
  }

  function updateMatch() {
    if (!confirm) return;

    if (!confirm.value) {
      match.textContent = "";
      confirm.setCustomValidity("");
      return;
    }

    const matches = password.value === confirm.value;

    match.textContent = matches
      ? "✓ Passwords match"
      : "Passwords do not match";

    match.style.color = matches ? "#4ade80" : "#f87171";

    confirm.setCustomValidity(
      matches ? "" : "Passwords do not match."
    );
  }

  password.addEventListener("input", updateStrength);
  confirm?.addEventListener("input", updateMatch);

  updateStrength();
})();
