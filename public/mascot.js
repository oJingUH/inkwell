/* Inky — pixel-squid mascot for Inkwell.
   Exposes window.Inky = { mount(container, opts) }. */
(function () {
  'use strict';

  var FALLBACK_JSON = {
    image: 'assets/inky-sheet.png',
    cell: 32,
    cols: 8,
    nativeScale: 5,
    animations: {
      idle: { frames: [0, 1, 2, 3], fps: 4, loop: true },
      blink: { frames: [4, 5, 4], fps: 14, loop: false },
      groove: { frames: [6, 7, 8, 9], fps: 7, loop: true },
      hot: { frames: [10, 11], fps: 3, loop: true },
      wow: { frames: [12, 13, 14, 15], fps: 7, loop: true },
      sleep: { frames: [16, 17, 18, 19], fps: 2, loop: true },
      boop: { frames: [20, 21, 20], fps: 12, loop: false }
    }
  };

  var LINES = {
    idle: ['Boop me.', 'Inky on watch.', 'All quiet on {host}.', 'Tap me, I squish.', 'Doing squid things.', "Dashboard's warm."],
    groove: ['Good track.', 'Tentacles approved.', 'Bop mode: on.', 'This beat slaps.'],
    hot: ["It's toasty in here.", "GPU's cookin'!", 'Sweating over here.', "PC's running hot — mind the temps."],
    wow: ['A fleet agent is working!', 'Busy busy. On it.', "Fleet's moving!", "Something's cooking on the board."],
    sleep: ['Zzz…', 'Five more minutes…', 'Napping. Wake me if it breaks.'],
    boop: ['Squish!', 'Boop!', 'Hehe.', 'Oof — gentle!', '♥']
  };

  var MOODS = ['idle', 'groove', 'hot', 'wow', 'sleep'];

  var TINTS = {
    phosphor: [[6, 28, 16], [74, 255, 150]],
    cyberdeck: [[4, 24, 12], [60, 255, 140]],
    limewire: [[8, 22, 6], [198, 255, 46]],
    mainframe: [[4, 20, 10], [43, 255, 122]]
  };

  function currentTheme() {
    try {
      var t = document.documentElement.dataset.theme;
      if (TINTS[t]) return t;
    } catch (e) { /* ignore */ }
    return 'ember';
  }

  function greetingLine() {
    var h = new Date().getHours();
    if (h < 5) return 'Still up?';
    if (h < 12) return 'Morning, Squid.';
    if (h < 18) return 'Afternoon, Squid.';
    return 'Evening, Squid.';
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function mount(container, opts) {
    opts = opts || {};
    var host = (typeof opts.host === 'string' && opts.host.trim()) ? opts.host.trim() : 'this PC';
    if (!container) container = document.body;
    var size = Number(opts.size) > 0 ? Number(opts.size) : 160;
    // Snap to whole-integer scaling of the 32px sprite cell so pixel art stays crisp.
    var CELL = 32;
    var scale = Math.max(1, Math.round(size / CELL));
    var spriteSize = scale * CELL;
    try { document.documentElement.style.setProperty('--mascot-size', spriteSize + 'px'); } catch (e) { /* ignore */ }
    var onSpeechToggle = typeof opts.onSpeechToggle === 'function' ? opts.onSpeechToggle : null;

    var speechOn = opts.speech !== false;
    try {
      var savedSpeech = localStorage.getItem('inkwell.mascot.speech');
      if (savedSpeech === 'false') speechOn = false;
      else if (savedSpeech === 'true') speechOn = true;
    } catch (e) { /* ignore */ }

    var wrap = document.createElement('div');
    wrap.className = 'inky-wrap';

    var bubble = document.createElement('div');
    bubble.className = 'inky-bubble';
    bubble.setAttribute('role', 'status');
    bubble.setAttribute('aria-live', 'polite');

    var zzz = document.createElement('div');
    zzz.className = 'inky-zzz';
    zzz.setAttribute('aria-hidden', 'true');
    for (var zi = 0; zi < 3; zi++) {
      var z = document.createElement('span');
      z.textContent = 'z';
      zzz.appendChild(z);
    }

    var canvas = document.createElement('canvas');
    canvas.className = 'inky-canvas';
    canvas.width = 32;
    canvas.height = 32;
    canvas.style.width = spriteSize + 'px';
    canvas.style.height = spriteSize + 'px';
    canvas.style.imageRendering = 'pixelated';
    canvas.setAttribute('aria-label', 'Inky the squid mascot');
    canvas.setAttribute('role', 'img');

    wrap.appendChild(bubble);
    wrap.appendChild(zzz);
    wrap.appendChild(canvas);
    container.appendChild(wrap);

    var ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }

    var cfg = FALLBACK_JSON;
    var img = new Image();
    var imgReady = false;
    var cfgReady = false;
    var tintedCache = {};

    function buildTinted(theme) {
      var tint = TINTS[theme];
      if (!tint || !imgReady) return img;
      try {
        var w = img.naturalWidth, h = img.naturalHeight;
        if (!w || !h) return img;
        var c = document.createElement('canvas');
        c.width = w;
        c.height = h;
        var cx = c.getContext('2d');
        cx.imageSmoothingEnabled = false;
        cx.drawImage(img, 0, 0);
        var data = cx.getImageData(0, 0, w, h);
        var d = data.data;
        var dark = tint[0], bright = tint[1];
        for (var i = 0; i < d.length; i += 4) {
          if (d[i + 3] === 0) continue;
          var lum = ((0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255 - 0.08) * 1.12;
          if (lum < 0) lum = 0; else if (lum > 1) lum = 1;
          d[i] = Math.round(dark[0] + (bright[0] - dark[0]) * lum);
          d[i + 1] = Math.round(dark[1] + (bright[1] - dark[1]) * lum);
          d[i + 2] = Math.round(dark[2] + (bright[2] - dark[2]) * lum);
        }
        cx.putImageData(data, 0, 0);
        return c;
      } catch (e) { return img; }
    }

    function getTinted(theme) {
      if (theme === 'ember') return img;
      if (!tintedCache[theme]) tintedCache[theme] = buildTinted(theme);
      return tintedCache[theme];
    }

    var themeObserver = null;
    try {
      themeObserver = new MutationObserver(function () { /* draw loop reads currentTheme each frame */ });
      themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    } catch (e) { themeObserver = null; }

    img.onload = function () { imgReady = true; tintedCache = {}; };
    img.onerror = function () { imgReady = false; };
    img.src = '/' + (cfg.image || 'assets/inky-sheet.png');

    fetch('/assets/inky.json', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (j && j.animations && j.animations.idle) cfg = j;
      })
      .catch(function () { /* fallback config already loaded */ })
      .then(function () {
        cfgReady = true;
        if (!img.src || img.getAttribute('src').indexOf(cfg.image || 'assets/inky-sheet.png') === -1) {
          img.src = '/' + (cfg.image || 'assets/inky-sheet.png');
        }
      });

    /* ---- state ---- */
    var destroyed = false;
    var desiredMood = 'idle';
    var currentAnim = 'idle';
    var animStart = performance.now();
    var boopActive = false;
    var boopUntil = 0;
    var blinkActive = false;
    var blinkUntil = 0;
    var blinkTimer = null;
    var bubbleTimer = null;
    var idleRemarkTimer = null;
    var rafId = null;
    var lastLine = '';
    var lastAutoSpeech = 0;
    var reducedMotion = false;
    var mq = null;

    try {
      mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      reducedMotion = mq.matches;
    } catch (e) { reducedMotion = false; }

    function onMqChange(ev) {
      reducedMotion = ev.matches;
      if (reducedMotion) stopBlink();
      else scheduleBlink();
    }
    if (mq) {
      if (mq.addEventListener) mq.addEventListener('change', onMqChange);
      else if (mq.addListener) mq.addListener(onMqChange);
    }

    /* ---- speech ---- */
    function pickLine(cat) {
      var arr = LINES[cat] || LINES.idle;
      if (!arr.length) return '';
      var choice = arr[Math.floor(Math.random() * arr.length)];
      if (arr.length > 1 && choice === lastLine) {
        choice = arr[(arr.indexOf(choice) + 1 + Math.floor(Math.random() * (arr.length - 1))) % arr.length];
      }
      choice = String(choice).replace(/\{host\}/g, host);
      lastLine = choice;
      return choice;
    }

    function say(text, force) {
      if (!text || !speechOn) return;
      var now = performance.now();
      if (!force) {
        if (desiredMood === 'sleep') return;
        if (now - lastAutoSpeech < 60000) return;
        lastAutoSpeech = now;
      }
      bubble.textContent = text;
      bubble.classList.add('show');
      if (bubbleTimer) clearTimeout(bubbleTimer);
      bubbleTimer = setTimeout(function () {
        bubble.classList.remove('show');
        bubbleTimer = null;
      }, 4500);
    }

    function hideBubble() {
      bubble.classList.remove('show');
      if (bubbleTimer) { clearTimeout(bubbleTimer); bubbleTimer = null; }
    }

    function setSpeech(on) {
      speechOn = !!on;
      try { localStorage.setItem('inkwell.mascot.speech', speechOn ? 'true' : 'false'); } catch (e) { /* ignore */ }
      if (!speechOn) hideBubble();
      if (onSpeechToggle) {
        try { onSpeechToggle(speechOn); } catch (e) { /* ignore */ }
      }
    }

    function toggleSpeech() {
      setSpeech(!speechOn);
      if (speechOn) {
        bubble.textContent = 'Speech on.';
        bubble.classList.add('show');
        if (bubbleTimer) clearTimeout(bubbleTimer);
        bubbleTimer = setTimeout(function () {
          bubble.classList.remove('show');
          bubbleTimer = null;
        }, 4500);
      }
    }

    /* ---- animation ---- */
    function animDef(name) {
      var anims = cfg.animations || FALLBACK_JSON.animations;
      return anims[name] || anims.idle || FALLBACK_JSON.animations.idle;
    }

    function setAnim(name) {
      if (currentAnim !== name) {
        currentAnim = name;
        animStart = performance.now();
      }
    }

    function stopBlink() {
      blinkActive = false;
      if (blinkTimer) { clearTimeout(blinkTimer); blinkTimer = null; }
    }

    function scheduleBlink() {
      if (blinkTimer) clearTimeout(blinkTimer);
      blinkTimer = null;
      if (destroyed || reducedMotion) return;
      if (desiredMood !== 'idle' && desiredMood !== 'groove' && desiredMood !== 'wow') return;
      var delay = 2500 + Math.random() * 3500;
      blinkTimer = setTimeout(function () {
        blinkTimer = null;
        if (destroyed || reducedMotion) return;
        if (boopActive) { scheduleBlink(); return; }
        if (desiredMood !== 'idle' && desiredMood !== 'groove' && desiredMood !== 'wow') return;
        var def = animDef('blink');
        blinkActive = true;
        blinkUntil = performance.now() + (def.frames.length / (def.fps || 12)) * 1000;
        setAnim('blink');
        scheduleBlink();
      }, delay);
    }

    function draw() {
      if (destroyed) return;
      var now = performance.now();
      if (boopActive && now >= boopUntil) {
        boopActive = false;
      }
      if (blinkActive) {
        if (now >= blinkUntil || boopActive) blinkActive = false;
      }
      var animName = boopActive ? 'boop' : (blinkActive ? 'blink' : desiredMood);
      setAnim(animName);
      var def = animDef(animName);
      var frames = def.frames && def.frames.length ? def.frames : [0];
      var fps = def.fps || 4;
      var idx = 0;
      if (!reducedMotion || animName === 'boop') {
        var elapsed = (now - animStart) / 1000;
        idx = Math.floor(elapsed * fps);
        if (def.loop) idx = idx % frames.length;
        else idx = Math.min(idx, frames.length - 1);
      }
      var frame = frames[idx];
      var cols = cfg.cols || 8;
      var cell = cfg.cell || 32;
      var col = frame % cols;
      var row = Math.floor(frame / cols);
      ctx.imageSmoothingEnabled = false;
      try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }
      ctx.clearRect(0, 0, 32, 32);
      if (imgReady && img.complete && img.naturalWidth > 0) {
        var themeName = currentTheme();
        var srcImg = getTinted(themeName);
        ctx.drawImage(srcImg, col * cell, row * cell, cell, cell, 0, 0, 32, 32);
      }
      if (!reducedMotion && !blinkTimer && (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow')) {
        scheduleBlink();
      }
      rafId = requestAnimationFrame(draw);
    }

    function applySleepingClass() {
      if (desiredMood === 'sleep' && !boopActive) wrap.classList.add('sleeping');
      else wrap.classList.remove('sleeping');
    }

    function setMood(mood) {
      if (destroyed) return;
      if (mood === 'boop') { boop(); return; }
      if (MOODS.indexOf(mood) === -1) mood = 'idle';
      if (mood === desiredMood) return;
      var prev = desiredMood;
      desiredMood = mood;
      if (!boopActive && !blinkActive) {
        setAnim(desiredMood);
        animStart = performance.now();
      }
      applySleepingClass();
      if (reducedMotion) {
        if (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow') stopBlink();
      } else if (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow') {
        scheduleBlink();
      } else {
        stopBlink();
      }
      if (prev !== mood) {
        if (mood === 'sleep') {
          say(pickLine('sleep'), true);
        } else if (mood === 'idle' || mood === 'groove' || mood === 'hot' || mood === 'wow') {
          say(pickLine(mood), false);
        }
      }
    }

    function spawnHeart() {
      var heart = document.createElement('span');
      heart.className = 'inky-heart';
      heart.textContent = '♥';
      heart.setAttribute('aria-hidden', 'true');
      wrap.appendChild(heart);
      setTimeout(function () {
        if (heart.parentNode) heart.parentNode.removeChild(heart);
      }, 620);
    }

    function boop() {
      if (destroyed) return;
      boopActive = true;
      blinkActive = false;
      boopUntil = performance.now() + 320;
      animStart = performance.now();
      setAnim('boop');
      applySleepingClass();
      spawnHeart();
      say(pickLine('boop'), true);
    }

    /* ---- speech timers ---- */
    function scheduleIdleRemark() {
      if (idleRemarkTimer) clearTimeout(idleRemarkTimer);
      idleRemarkTimer = null;
      if (destroyed) return;
      var delay = 120000 + Math.random() * 180000; // 2–5 min
      idleRemarkTimer = setTimeout(function () {
        idleRemarkTimer = null;
        if (destroyed) return;
        if (desiredMood === 'idle' && !boopActive && speechOn) {
          say(pickLine('idle'), false);
        }
        scheduleIdleRemark();
      }, delay);
    }

    /* ---- positioning / drag ---- */
    function viewportClamp(right, bottom) {
      var maxR = Math.max(0, window.innerWidth - spriteSize);
      var maxB = Math.max(0, window.innerHeight - spriteSize);
      return { right: clamp(right, 0, maxR), bottom: clamp(bottom, 0, maxB) };
    }

    function applyPos(right, bottom) {
      var p = viewportClamp(right, bottom);
      wrap.style.right = p.right + 'px';
      wrap.style.bottom = p.bottom + 'px';
      return p;
    }

    function currentPos() {
      var r = wrap.getBoundingClientRect();
      return {
        right: window.innerWidth - r.right,
        bottom: window.innerHeight - r.bottom
      };
    }

    function restorePos() {
      var stored = null;
      try {
        var raw = localStorage.getItem('inkwell.mascot.pos');
        if (raw) stored = JSON.parse(raw);
      } catch (e) { stored = null; }
      if (stored && typeof stored.right === 'number' && typeof stored.bottom === 'number') {
        applyPos(stored.right, stored.bottom);
      }
    }

    function savePos() {
      var p = currentPos();
      try {
        localStorage.setItem('inkwell.mascot.pos', JSON.stringify({
          right: Math.round(p.right),
          bottom: Math.round(p.bottom)
        }));
      } catch (e) { /* ignore */ }
    }

    var dragging = false;
    var pointerDown = false;
    var startX = 0, startY = 0, startRight = 0, startBottom = 0;
    var moved = false;
    var activePointer = null;
    var lastTap = 0;
    var resizeTimer = null;

    function onPointerDown(e) {
      if (e.button !== undefined && e.button !== 0 && e.pointerType === 'mouse') return;
      pointerDown = true;
      moved = false;
      dragging = false;
      activePointer = e.pointerId;
      startX = e.clientX;
      startY = e.clientY;
      var p = currentPos();
      startRight = p.right;
      startBottom = p.bottom;
      try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      e.preventDefault();
    }

    function onPointerMove(e) {
      if (!pointerDown || e.pointerId !== activePointer) return;
      var dx = e.clientX - startX;
      var dy = e.clientY - startY;
      if (!moved && Math.sqrt(dx * dx + dy * dy) > 6) {
        moved = true;
        dragging = true;
        canvas.classList.add('dragging');
      }
      if (dragging) {
        applyPos(startRight - dx, startBottom - dy);
      }
    }

    function onPointerUp(e) {
      if (!pointerDown || e.pointerId !== activePointer) return;
      pointerDown = false;
      try { canvas.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      canvas.classList.remove('dragging');
      var wasDragging = dragging;
      dragging = false;
      activePointer = null;
      if (moved || wasDragging) {
        savePos();
        return;
      }
      var now = Date.now();
      if (now - lastTap < 320) {
        lastTap = 0;
        toggleSpeech();
      } else {
        lastTap = now;
        boop();
      }
    }

    function onPointerCancel() {
      pointerDown = false;
      dragging = false;
      activePointer = null;
      canvas.classList.remove('dragging');
    }

    function onResize() {
      if (resizeTimer) clearTimeout(resizeTimer);
      resizeTimer = setTimeout(function () {
        resizeTimer = null;
        var raw = null;
        try { raw = localStorage.getItem('inkwell.mascot.pos'); } catch (e) { raw = null; }
        if (raw) {
          var p = currentPos();
          applyPos(p.right, p.bottom);
        }
      }, 120);
    }

    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointermove', onPointerMove);
    canvas.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('pointercancel', onPointerCancel);
    window.addEventListener('resize', onResize);

    /* ---- boot ---- */
    restorePos();
    applySleepingClass();
    draw();
    scheduleBlink();
    scheduleIdleRemark();

    // greeting once per page load
    setTimeout(function () {
      if (destroyed || !speechOn) return;
      say(greetingLine(), true);
    }, 500);

    return {
      setMood: setMood,
      boop: boop,
      say: function (text) { say(text, true); },
      setSpeech: setSpeech,
      setHost: function (h) {
        host = (typeof h === 'string' && h.trim()) ? h.trim() : 'this PC';
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        if (rafId) cancelAnimationFrame(rafId);
        if (blinkTimer) clearTimeout(blinkTimer);
        if (bubbleTimer) clearTimeout(bubbleTimer);
        if (idleRemarkTimer) clearTimeout(idleRemarkTimer);
        if (resizeTimer) clearTimeout(resizeTimer);
        canvas.removeEventListener('pointerdown', onPointerDown);
        canvas.removeEventListener('pointermove', onPointerMove);
        canvas.removeEventListener('pointerup', onPointerUp);
        canvas.removeEventListener('pointercancel', onPointerCancel);
        window.removeEventListener('resize', onResize);
        if (mq) {
          if (mq.removeEventListener) mq.removeEventListener('change', onMqChange);
          else if (mq.removeListener) mq.removeListener(onMqChange);
        }
        if (themeObserver) { try { themeObserver.disconnect(); } catch (e) { /* ignore */ } }
        if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
      }
    };
  }

  window.Inky = { mount: mount };
})();
