(() => {
  "use strict";

  const hero = document.querySelector(
    "#home, .hero, .hero-section"
  );

  if (!hero) return;

  const target = hero.querySelector(
    ".hero-visual, .hero-art"
  ) || hero;

  // Remove the previous typing panel if present.
  hero.querySelectorAll(".zap-code").forEach(
    element => element.remove()
  );

  const snippets = [
`const ZAPTRUV = {
  discover: "Ideas",
  build: "Software",
  automate: "Workflows",
  connect: "People"
};

ZAPTRUV.launch();`,

`async function buildSolution() {
  const project = await initialize();
  await project.develop();
  await project.deploy();
}

buildSolution();`,

`const automation = {
  trigger: "Client request",
  process: "AI workflow",
  action: "Execute",
  status: "Ready"
};

automation.start();`
  ];

  const panel = document.createElement("div");

  panel.className = "zap-console";
  panel.setAttribute("aria-hidden", "true");

  panel.innerHTML = `
    <div class="zap-console-header">
      <span class="zap-console-dot"></span>
      <span class="zap-console-dot"></span>
      <span class="zap-console-dot"></span>
      <span class="zap-console-title">
        zaptruv-engine.js
      </span>
    </div>

    <div class="zap-console-body">
      <div class="zap-line-numbers"></div>
      <pre class="zap-console-code"></pre>
      <span class="zap-console-cursor"></span>
    </div>

    <div class="zap-console-footer">
      <span class="zap-status-light"></span>
      <span class="zap-console-status">
        System ready
      </span>
    </div>
  `;

  target.appendChild(panel);

  const code = panel.querySelector(".zap-console-code");
  const numbers = panel.querySelector(".zap-line-numbers");
  const status = panel.querySelector(".zap-console-status");

  const motion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  );

  let snippetIndex = 0;
  let characterIndex = 0;
  let timer = null;

  function renderCode(source) {
    code.textContent = source;

    const lines = source.split("\n").length;

    numbers.textContent = Array.from(
      { length: lines },
      (_, index) => String(index + 1).padStart(2, "0")
    ).join("\n");

    numbers.style.whiteSpace = "pre";
  }

  function typeCode() {
    const current = snippets[snippetIndex];

    if (motion.matches) {
      renderCode(snippets[0]);
      status.textContent = "System ready";
      return;
    }

    if (
      hero.classList.contains("zap-paused") ||
      document.hidden
    ) {
      timer = setTimeout(typeCode, 300);
      return;
    }

    if (characterIndex < current.length) {
      characterIndex++;

      renderCode(
        current.slice(0, characterIndex)
      );

      status.textContent = "Writing code...";

      timer = setTimeout(typeCode, 35);

    } else {
      status.textContent = "Execution complete";

      timer = setTimeout(() => {
        snippetIndex =
          (snippetIndex + 1) % snippets.length;

        characterIndex = 0;

        renderCode("");
        typeCode();

      }, 3500);
    }
  }

  motion.addEventListener("change", () => {
    clearTimeout(timer);

    snippetIndex = 0;
    characterIndex = 0;

    typeCode();
  });

  typeCode();
})();