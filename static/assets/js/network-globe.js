(() => {
  "use strict";

  const hero = document.querySelector(
    "#home, .hero, .hero-section"
  );

  if (!hero) return;

  const layer = document.createElement("div");
  layer.className = "zap-network-globe";
  layer.setAttribute("aria-hidden", "true");

  const canvas = document.createElement("canvas");
  layer.appendChild(canvas);

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  hero.classList.add("zap-network-hero");
  hero.prepend(layer);

  const motion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  );

  let width = 0;
  let height = 0;
  let radius = 0;
  let angle = 0.4;
  let frame = null;
  let lastTime = 0;
  let visible = true;

  const tilt = -0.22;
  const nodes = Array.from({ length: 24 }, (_, i) => ({
    lat: -1.1 + ((i * 37) % 100) / 100 * 2.2,
    lon: i * 2.39996
  }));

  function project(lat, lon) {
    const x = Math.cos(lat) * Math.sin(lon + angle);
    const y = Math.sin(lat);
    const z = Math.cos(lat) * Math.cos(lon + angle);

    const tiltedY = y * Math.cos(tilt) - z * Math.sin(tilt);
    const depth = y * Math.sin(tilt) + z * Math.cos(tilt);

    return {
      x: width * 0.53 + x * radius,
      y: height * 0.50 - tiltedY * radius,
      z: depth
    };
  }

  function drawLine(points) {
    ctx.beginPath();
    let drawing = false;

    for (const p of points) {
      if (p.z < 0) {
        drawing = false;
        continue;
      }

      if (drawing) ctx.lineTo(p.x, p.y);
      else ctx.moveTo(p.x, p.y);

      drawing = true;
    }

    ctx.stroke();
  }

  function draw() {
    ctx.clearRect(0, 0, width, height);

    const cx = width * 0.53;
    const cy = height * 0.50;

    const glow = ctx.createRadialGradient(
      cx, cy, radius * 0.2, cx, cy, radius * 1.3
    );

    glow.addColorStop(0, "rgba(20, 95, 255, 0.16)");
    glow.addColorStop(1, "rgba(20, 95, 255, 0)");

    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, width, height);

    ctx.strokeStyle = "rgba(65, 145, 255, 0.42)";
    ctx.lineWidth = 1;

    // Latitude lines
    for (let lat = -1.2; lat <= 1.2; lat += 0.2) {
      const points = [];
      for (let i = 0; i <= 120; i++) {
        points.push(project(lat, i / 120 * Math.PI * 2));
      }
      drawLine(points);
    }

    // Longitude lines
    for (let lon = 0; lon < Math.PI * 2; lon += 0.3) {
      const points = [];
      for (let i = 0; i <= 60; i++) {
        points.push(project(
          -Math.PI / 2 + i / 60 * Math.PI, lon
        ));
      }
      drawLine(points);
    }

    // Connected network nodes
    const projected = nodes.map(n => project(n.lat, n.lon));

    for (let i = 0; i < projected.length; i++) {
      const a = projected[i];
      if (a.z <= 0) continue;

      for (let j = i + 1; j < projected.length; j++) {
        const b = projected[j];
        if (b.z <= 0) continue;

        const distance = Math.hypot(a.x - b.x, a.y - b.y);
        if (distance > radius * 0.55) continue;

        ctx.strokeStyle = "rgba(90, 190, 255, 0.6)";
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }

      ctx.beginPath();
      ctx.arc(a.x, a.y, 2.5, 0, Math.PI * 2);
      ctx.fillStyle = "#8ddcff";
      ctx.fill();
    }
  }

  function resize() {
    width = layer.clientWidth;
    height = layer.clientHeight;

    if (!width || !height) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    radius = Math.min(width * 0.43, height * 0.42);
    draw();
  }

  function tick(time) {
    frame = null;
    if (motion.matches || document.hidden || !visible) return;

    if (lastTime) {
      angle += Math.min(time - lastTime, 50) * 0.00012;
    }

    lastTime = time;
    draw();
    frame = requestAnimationFrame(tick);
  }

  function update() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    lastTime = 0;

    if (!motion.matches && !document.hidden && visible) {
      frame = requestAnimationFrame(tick);
    } else {
      draw();
    }
  }

  new ResizeObserver(resize).observe(layer);

  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(hero);

  motion.addEventListener("change", update);
  document.addEventListener("visibilitychange", update);

  resize();
  update();
})();