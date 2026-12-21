(() => {
  "use strict";

  const hero = document.querySelector(
    ".hero, #home, .hero-section"
  );

  if (!hero) return;

  const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  );

  hero.classList.add("zap-hero");

  const layer = document.createElement("div");
  layer.id = "zap-effects";
  layer.setAttribute("aria-hidden", "true");

  layer.innerHTML = `
    <div class="zap-grid"></div>
    <canvas></canvas>
  `;

  hero.prepend(layer);

  const canvas = layer.querySelector("canvas");
  const ctx = canvas.getContext("2d");

  let width = 0;
  let height = 0;
  let particles = [];
  let paused = reducedMotion.matches;
  let frameId = null;

  function resize() {
    width = hero.clientWidth;
    height = hero.clientHeight;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    canvas.width = width * dpr;
    canvas.height = height * dpr;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const count = width < 768 ? 25 : 55;

    particles = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.35,
      vy: (Math.random() - 0.5) * 0.35,
      radius: Math.random() * 1.7 + 0.5
    }));

    draw();
  }

  function draw() {
    ctx.clearRect(0, 0, width, height);

    particles.forEach((p, i) => {
      if (!paused) {
        p.x += p.vx;
        p.y += p.vy;

        if (p.x < 0 || p.x > width) p.vx *= -1;
        if (p.y < 0 || p.y > height) p.vy *= -1;
      }

      ctx.beginPath();
      ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(80, 160, 255, 0.7)";
      ctx.fill();

      for (let j = i + 1; j < particles.length; j++) {
        const q = particles[j];
        const distance = Math.hypot(p.x - q.x, p.y - q.y);

        if (distance < 110) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(q.x, q.y);
          ctx.strokeStyle =
            `rgba(65, 135, 255, ${0.2 * (1 - distance / 110)})`;
          ctx.stroke();
        }
      }
    });
  }

  function animate() {
    if (paused || document.hidden) {
      frameId = null;
      return;
    }

    draw();
    frameId = requestAnimationFrame(animate);
  }

  function start() {
    if (frameId === null && !paused && !document.hidden) {
      frameId = requestAnimationFrame(animate);
    }
  }

  const toggle = document.createElement("button");
  toggle.className = "zap-motion-toggle";
  toggle.type = "button";

  function updateMotion() {
    hero.classList.toggle("zap-paused", paused);
    toggle.textContent = paused
      ? "▶ Play effects"
      : "Ⅱ Pause effects";

    toggle.setAttribute("aria-pressed", String(paused));

    if (paused) {
      if (frameId !== null) cancelAnimationFrame(frameId);
      frameId = null;
    } else {
      start();
    }
  }

  toggle.addEventListener("click", () => {
    paused = !paused;
    updateMotion();
  });

  hero.appendChild(toggle);

  new ResizeObserver(resize).observe(hero);

  document.addEventListener("visibilitychange", () => {
    if (document.hidden && frameId !== null) {
      cancelAnimationFrame(frameId);
      frameId = null;
    } else {
      start();
    }
  });

  reducedMotion.addEventListener("change", (event) => {
    paused = event.matches;
    updateMotion();
  });

  resize();
  updateMotion();
})();