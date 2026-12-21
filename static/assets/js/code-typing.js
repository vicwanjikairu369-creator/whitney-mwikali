(() => {
  "use strict";

  const target = document.querySelector(
    ".hero-visual, .hero-art, .hero-content, .hero"
  );

  if (!target) return;

  const snippets = [
`const ZAPTRUV = {
  discover: "Ideas",
  build: "Software",
  automate: "Workflows",
  connect: "People"
};

ZAPTRUV.launch();`,

`async function automate(task) {
  const workflow = await build(task);
  return workflow.execute();
}

automate("innovation");`,

`class DigitalSolution {
  constructor() {
    this.technology = "Smart";
    this.status = "Building";
  }
}

new DigitalSolution();`
  ];

  const panel = document.createElement("div");
  panel.className = "zap-code";
  panel.setAttribute("aria-hidden", "true");

  panel.innerHTML = `
    <div class="zap-code-header">
      <span class="zap-code-dot"></span>
      <span class="zap-code-dot"></span>
      <span class="zap-code-dot"></span>
      <span class="zap-code-title">zaptruv.js</span>
    </div>
    <pre><code></code><span class="zap-cursor"></span></pre>
  `;

  target.appendChild(panel);

  const code = panel.querySelector("code");
  const motion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  );

  let snippet = 0;
  let character = 0;
  let timer;

  function type() {
    const hero = panel.closest(".zap-hero");

    if (motion.matches) {
      code.textContent = snippets[0];
      return;
    }

    if (hero && hero.classList.contains("zap-paused")) {
      timer = setTimeout(type, 250);
      return;
    }

    const current = snippets[snippet];

    if (character < current.length) {
      character++;
      code.textContent = current.slice(0, character);
      timer = setTimeout(type, 35);
    } else {
      timer = setTimeout(() => {
        snippet = (snippet + 1) % snippets.length;
        character = 0;
        code.textContent = "";
        type();
      }, 3500);
    }
  }

  type();

  motion.addEventListener("change", () => {
    clearTimeout(timer);
    character = 0;
    snippet = 0;
    type();
  });
})();