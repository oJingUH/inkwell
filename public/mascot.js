/* Inky — pixel companions for Inkwell.
   One engine, five characters. Exposes:
     window.Inky = { CHARACTERS, mount(container, opts), drawPreview(canvas, id) }. */
(function () {
  'use strict';

  var CHARACTERS = [
    { id: 'inky', name: 'Inky', tagline: 'the squid' },
    { id: 'mochi', name: 'Mochi', tagline: 'the ginger cat' },
    { id: 'bloop', name: 'Bloop', tagline: 'the slime' },
    { id: 'watt', name: 'Watt', tagline: 'the little robot' },
    { id: 'pip', name: 'Pip', tagline: 'the owl' }
  ];

  var FALLBACK_ANIMS = {
    idle: { frames: [0, 1, 2, 3], fps: 4, loop: true },
    blink: { frames: [4, 5, 4], fps: 14, loop: false },
    groove: { frames: [6, 7, 8, 9], fps: 7, loop: true },
    hot: { frames: [10, 11], fps: 3, loop: true },
    wow: { frames: [12, 13, 14, 15], fps: 7, loop: true },
    sleep: { frames: [16, 17, 18, 19], fps: 2, loop: true },
    boop: { frames: [20, 21, 20], fps: 12, loop: false },
    jump: { frames: [24, 25, 26, 27], fps: 10, loop: false },
    spin: { frames: [28, 29, 30, 31], fps: 11, loop: true },
    wave: { frames: [32, 33, 34, 35], fps: 8, loop: true },
    yawn: { frames: [36, 37, 38, 39], fps: 5, loop: false },
    sneeze: { frames: [40, 41, 42, 43], fps: 8, loop: false },
    laugh: { frames: [44, 45, 46, 47], fps: 8, loop: true },
    stretch: { frames: [48, 49, 50, 51], fps: 6, loop: false },
    munch: { frames: [52, 53, 54, 55], fps: 6, loop: true },
    dizzy: { frames: [56, 57, 58, 59], fps: 6, loop: true },
    heart: { frames: [60, 61, 62, 63], fps: 7, loop: true }
  };

  // The ten companion animations added in v1.17.6 (4 cells each, sheet rows 4..8).
  var NEW_ANIMS = ['jump', 'spin', 'wave', 'yawn', 'sneeze', 'laugh', 'stretch', 'munch', 'dizzy', 'heart'];

  var FALLBACK_LINES = {
    idle: ['Boop me.', 'Inky on watch.', 'All quiet on {host}.', 'Tap me, I squish.', 'Doing squid things.', "Dashboard's warm."],
    groove: ['Good track.', 'Tentacles approved.', 'Bop mode: on.', 'This beat slaps.'],
    hot: ["It's toasty in here.", "GPU's cookin'!", 'Sweating over here.', "PC's running hot — mind the temps."],
    wow: ['A fleet agent is working!', 'Busy busy. On it.', "Fleet's moving!", "Something's cooking on the board."],
    sleep: ['Zzz…', 'Five more minutes…', 'Napping. Wake me if it breaks.'],
    boop: ['Squish!', 'Boop!', 'Hehe.', 'Oof — gentle!', '♥'],
    pet: ['Tentacle scratches… nice.', 'Pet = squish. Good.', "Squid purr. Yes, that's a thing.", 'More boops, please.'],
    greet: ['Morning, Squid.', 'Afternoon, Squid.', 'Evening, Squid.', 'Still up?'],
    done: ['All done, Squid!', "Reply's in!"],
    hooray: ['Best friends! ♥', 'Lots of boops — thank you!', 'Squid squad, forever.'],
    play: ['Ball! Mine now.', 'Ink splash incoming.', 'Throw it again!', 'Got it. Booped it.'],
    treat: ['Nom nom nom.', 'A cookie? For me?', 'Squid snack. Delicious.', 'Crunch crunch.'],
    roam: ["Wanderin'…", 'Stretching the tentacles.', 'Just patrolling the tank.'],
    // v1.17.6 animation lines (used when the pet idles into one of the new anims;
    // manifest `lines` win whenever a key is present there).
    jump: ['Boing!', 'Hup!', 'Jump for joy.'],
    spin: ['Wheee!', 'Spin cycle engaged.', 'Round and round.'],
    wave: ['Hi there!', 'Over here!', 'Wave hello.'],
    yawn: ['*yawn*…', 'Big stretch…', 'All the oxygen, please.'],
    sneeze: ['Achoo!', 'Sniff… achoo!', 'Bless me.'],
    laugh: ['Hehehe!', 'That tickled.', 'Ha! Good one.'],
    stretch: ['Streeetch…', 'Oh, that feels good.', 'Unfolding the limbs.'],
    munch: ['Nom nom nom.', 'Snack time!', 'Munching away.'],
    dizzy: ['Whoa, spinning…', 'Seeing stars…', 'The room is wobbling.'],
    heart: ['♥ you!', 'Feeling the love.', 'Happy little buddy.']
  };

  var MOOD_LINES = {
    happy: ['Good mood today.', 'Feeling cozy.', 'Nice to see you, {host}.', 'Happy little buddy.', 'Content and comfy.'],
    neutral: ['Boop me.', 'Standing by.', 'All quiet on {host}.', 'Just keeping watch.', 'Dashboard duty.'],
    sleepy: ['Zzz… five more minutes…', '*yawn*', 'Sleepy little squish…', 'Wake me when it matters.', 'Dozing on {host}.'],
    excited: ['Play? Play! Play!', "Let's do ALL the things!", 'Zoomies incoming!', 'So much energy today!', 'Best day ever!']
  };

  // Welcome-back lines (2+ days away). Manifest `lines.welcomeBack` wins when present.
  var WELCOME_LINES = [
    'Welcome back, {name}! I kept your seat warm.',
    "Hey {name} — good to see you! I napped and I'm ready.",
    'Welcome back! Fresh start — {name} held the fort.'
  ];

  var FALLBACK_JSON = {
    id: 'inky',
    name: 'Inky',
    tagline: 'the squid',
    image: 'assets/inky-sheet.png',
    cell: 32,
    cols: 8,
    rows: 8,
    nativeScale: 5,
    animations: FALLBACK_ANIMS,
    lines: FALLBACK_LINES
  };

  var MOODS = ['idle', 'groove', 'hot', 'wow', 'sleep'];
  var PETS_KEY = 'inkwell.mascot.pets';
  var SOUND_KEY = 'inkwell.mascot.sound';
  var NAME_KEY = 'inkwell.mascot.name';

  function cleanPetName(v) {
    if (typeof v !== 'string') return '';
    return v.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 20);
  }

  function storedPetName() {
    try { return cleanPetName(localStorage.getItem(NAME_KEY) || ''); } catch (e) { return ''; }
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function charMeta(id) {
    var key = String(id == null ? '' : id).toLowerCase();
    for (var i = 0; i < CHARACTERS.length; i++) {
      if (CHARACTERS[i].id === key) return CHARACTERS[i];
    }
    return CHARACTERS[0];
  }

  function hasCharacter(id) {
    var key = String(id == null ? '' : id).toLowerCase();
    for (var i = 0; i < CHARACTERS.length; i++) {
      if (CHARACTERS[i].id === key) return true;
    }
    return false;
  }

  function fallbackManifest() {
    return {
      id: FALLBACK_JSON.id,
      name: FALLBACK_JSON.name,
      tagline: FALLBACK_JSON.tagline,
      image: FALLBACK_JSON.image,
      cell: FALLBACK_JSON.cell,
      cols: FALLBACK_JSON.cols,
      rows: FALLBACK_JSON.rows,
      nativeScale: FALLBACK_JSON.nativeScale,
      animations: FALLBACK_ANIMS,
      lines: FALLBACK_LINES
    };
  }

  function fetchManifest(id) {
    return fetch('/assets/characters/' + encodeURIComponent(id) + '.json', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { return (j && j.animations && j.animations.idle) ? j : null; })
      .catch(function () { return null; });
  }

  /* ---- accessory variants + frame-bbox attachment ---- */
  // Accessories are per-pet sprites (catalog entry: {id, name, at, variants:{pet:{image, rect}}}).
  // They are drawn on the pet's 32x32 cell following the pet's opaque bbox each frame, so a hat
  // rides the bounce, squashes with the boop and stays on the head through groove/hot/wow/sleep.
  var ACC_RECT_DEFAULT = [0, 0, 32, 32];

  function accRect(raw) {
    if (!Array.isArray(raw) || raw.length !== 4) return null;
    var r = [];
    for (var i = 0; i < 4; i++) {
      var n = Number(raw[i]);
      if (!isFinite(n)) return null;
      r.push(n);
    }
    if (r[0] < 0 || r[1] < 0 || r[2] < 1 || r[3] < 1 || r[0] + r[2] > 32 || r[1] + r[3] > 32) return null;
    return r;
  }

  function normalizeAccEntry(u) {
    if (!u || !u.id) return null;
    var variants = {};
    var any = false;
    if (u.variants && typeof u.variants === 'object') {
      for (var pet in u.variants) {
        if (!Object.prototype.hasOwnProperty.call(u.variants, pet)) continue;
        var v = u.variants[pet];
        if (!v || !v.image) continue;
        var vr = accRect(v.rect) || ACC_RECT_DEFAULT;
        variants[String(pet).toLowerCase()] = { image: String(v.image), rect: vr };
        any = true;
      }
    }
    if (!any) {
      // Legacy single-sprite entry: same image/rect for every pet.
      if (!u.image) return null;
      var lr = accRect(u.rect) || ACC_RECT_DEFAULT;
      for (var ci = 0; ci < CHARACTERS.length; ci++) {
        variants[CHARACTERS[ci].id] = { image: String(u.image), rect: lr };
      }
    }
    var at = Number(u.at);
    return {
      id: String(u.id),
      name: String(u.name || u.id),
      at: isFinite(at) && at > 0 ? at : 0,
      variants: variants
    };
  }

  function accVariantFor(entry, cid) {
    if (!entry || !entry.variants) return null;
    var key = String(cid == null ? '' : cid).toLowerCase();
    if (entry.variants[key]) return entry.variants[key];
    if (entry.variants.inky) return entry.variants.inky;
    for (var k in entry.variants) {
      if (Object.prototype.hasOwnProperty.call(entry.variants, k)) return entry.variants[k];
    }
    return null;
  }

  var measureCv = null;
  var measureCtx = null;

  // Sheet grid comes from the manifest (cell / cols / rows), never a hardcoded row count.
  // Rows default to image height / cell and everything is clamped to what the sheet holds.
  function sheetGrid(manifest, img) {
    var cell = Number(manifest && manifest.cell);
    if (!(cell > 0)) cell = 32;
    cell = Math.floor(cell);
    var iw = (img && img.naturalWidth) || 0;
    var ih = (img && img.naturalHeight) || 0;
    var cols = Number(manifest && manifest.cols);
    cols = (cols > 0) ? Math.floor(cols) : (iw > 0 ? Math.floor(iw / cell) : 8);
    var rows = Number(manifest && manifest.rows);
    rows = (rows > 0) ? Math.floor(rows) : (ih > 0 ? Math.floor(ih / cell) : 1);
    if (iw > 0 && ih > 0) {
      var fitCols = Math.floor(iw / cell);
      var fitRows = Math.floor(ih / cell);
      if (fitCols > 0 && cols > fitCols) cols = fitCols;
      if (fitRows > 0 && rows > fitRows) rows = fitRows;
    }
    if (cols < 1) cols = 1;
    if (rows < 1) rows = 1;
    return { cell: cell, cols: cols, rows: rows };
  }

  // Resolve a frame index to its row-major cell in the sheet. Out-of-sheet frames fall back to 0.
  function frameCell(frame, manifest, img) {
    var g = sheetGrid(manifest, img);
    var f = Number(frame);
    if (!isFinite(f) || f < 0) f = 0;
    f = Math.floor(f);
    if (f >= g.cols * g.rows) f = 0;
    var col = f % g.cols;
    var row = Math.floor(f / g.cols);
    return {
      frame: f, col: col, row: row,
      x: col * g.cell, y: row * g.cell,
      cell: g.cell, cols: g.cols, rows: g.rows
    };
  }

  // Opaque bbox of one 32x32 cell, in cell coordinates (alpha >= 16, nearest-scaled to 32x32).
  function measureFrameBox(img, manifest, frame) {
    if (!img || !img.naturalWidth || !img.naturalHeight) return null;
    try {
      if (!measureCv) {
        measureCv = document.createElement('canvas');
        measureCv.width = 32;
        measureCv.height = 32;
        measureCtx = measureCv.getContext('2d', { willReadFrequently: true });
      }
      if (!measureCtx) return null;
      var fc = frameCell(frame, manifest, img);
      var sz = fc.cell;
      var sx0 = fc.x;
      var sy0 = fc.y;
      if (sx0 + sz > img.naturalWidth || sy0 + sz > img.naturalHeight) return null;
      measureCtx.clearRect(0, 0, 32, 32);
      measureCtx.imageSmoothingEnabled = false;
      measureCtx.drawImage(img, sx0, sy0, sz, sz, 0, 0, 32, 32);
      var data = measureCtx.getImageData(0, 0, 32, 32).data;
      var minX = 32, minY = 32, maxX = -1, maxY = -1;
      for (var y = 0; y < 32; y++) {
        for (var x = 0; x < 32; x++) {
          if (data[(y * 32 + x) * 4 + 3] >= 16) {
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }
        }
      }
      if (maxX < minX || maxY < minY) return null;
      var w = maxX - minX + 1;
      var h = maxY - minY + 1;
      return { cx: (minX + maxX + 1) / 2, top: minY, bot: maxY + 1, w: w, h: h };
    } catch (e) { return null; }
  }

  // Fit the accessory to the current frame's bbox relative to the rest (idle frame 0) bbox,
  // anchored on the pet's bottom-centre so scale (boop squash) and offset (bounce/lean) ride along.
  function accBoxTransform(rest, cur) {
    if (!rest || !cur || !(rest.w > 0) || !(rest.h > 0) || !(cur.w > 0) || !(cur.h > 0)) return null;
    var sx = cur.w / rest.w;
    var sy = cur.h / rest.h;
    if (!isFinite(sx) || !isFinite(sy)) return null;
    sx = Math.max(0.5, Math.min(2, sx));
    sy = Math.max(0.5, Math.min(2, sy));
    return { sx: sx, sy: sy, dx: cur.cx - rest.cx * sx, dy: cur.bot - rest.bot * sy };
  }

  function drawAccSprite(ctx, rec, rect, tr) {
    if (!rec || !rec.ready || !rec.img || !rec.img.naturalWidth) return;
    var r = rect || ACC_RECT_DEFAULT;
    ctx.save();
    try {
      if (tr) {
        ctx.drawImage(rec.img, r[0], r[1], r[2], r[3],
          r[0] * tr.sx + tr.dx, r[1] * tr.sy + tr.dy, r[2] * tr.sx, r[3] * tr.sy);
      } else {
        ctx.drawImage(rec.img, r[0], r[1], r[2], r[3], r[0], r[1], r[2], r[3]);
      }
    } catch (e) { /* ignore */ }
    ctx.restore();
  }

  /* ---- previews (Settings tiles) ---- */
  var previewState = {};   // id -> { promise }

  function loadPreview(id) {
    if (previewState[id]) return previewState[id].promise;
    var st = {};
    st.promise = fetchManifest(id).then(function (m) {
      if (!m) return null;
      if (!m.image) return null;
      return new Promise(function (resolve) {
        var img = new Image();
        img.onload = function () {
          if (!img.naturalWidth || !img.naturalHeight) { resolve(null); return; }
          resolve({ img: img, manifest: m });
        };
        img.onerror = function () { resolve(null); };
        img.src = '/' + m.image;
      });
    }).catch(function () { return null; });
    previewState[id] = st;
    return st.promise;
  }


  function drawPreview(canvas, id) {
    if (!canvas) return Promise.resolve(false);
    var meta = charMeta(id);
    return loadPreview(meta.id).then(function (rec) {
      var ctx = null;
      try { ctx = canvas.getContext('2d'); } catch (e) { ctx = null; }
      if (!ctx) return false;
      if (!rec || !rec.manifest) {
        try { ctx.clearRect(0, 0, canvas.width, canvas.height); } catch (e) { /* ignore */ }
        return false;
      }
      // Companions always keep their own artwork colours in every theme.
      var sheet = rec.img;
      var cell = rec.manifest.cell || 32;
      var rect = null;
      try { rect = canvas.getBoundingClientRect(); } catch (e) { rect = null; }
      var cw = (rect && rect.width > 0) ? Math.round(rect.width) : (canvas.width || 64);
      var ch = (rect && rect.height > 0) ? Math.round(rect.height) : (canvas.height || 64);
      if (canvas.width !== cw) canvas.width = cw;
      if (canvas.height !== ch) canvas.height = ch;
      ctx.imageSmoothingEnabled = false;
      try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }
      ctx.clearRect(0, 0, cw, ch);
      ctx.drawImage(sheet, 0, 0, cell, cell, 0, 0, cw, ch);
      return true;
    }).catch(function () { return false; });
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
    var onInteract = typeof opts.onInteract === 'function' ? opts.onInteract : null;
    var getLastActivity = typeof opts.getLastActivity === 'function' ? opts.getLastActivity : null;
    var lastActivityOverride = null;

    var speechOn = opts.speech !== false;
    try {
      var savedSpeech = localStorage.getItem('inkwell.mascot.speech');
      if (savedSpeech === 'false') speechOn = false;
      else if (savedSpeech === 'true') speechOn = true;
    } catch (e) { /* ignore */ }

    var soundOn = true;
    try {
      if (localStorage.getItem(SOUND_KEY) === 'false') soundOn = false;
    } catch (e) { /* default on */ }

    var requestedId = hasCharacter(opts.character) ? String(opts.character).toLowerCase() : 'inky';
    var currentId = requestedId;
    var loadedId = null;
    var cfg = fallbackManifest();
    var customName = storedPetName();
    var petName = charMeta(currentId).name;

    function resolveVars(text) {
      return String(text).replace(/\{host\}/g, host).replace(/\{name\}/g, petName);
    }

    function refreshPetName() {
      petName = customName || (cfg && cfg.name) || charMeta(currentId).name;
      try { canvas.setAttribute('aria-label', petName + ' the pet'); } catch (e) { /* ignore */ }
    }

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
    canvas.setAttribute('aria-label', charMeta(currentId).name + ' the pet');
    canvas.setAttribute('role', 'img');

    var petEl = document.createElement('div');
    petEl.className = 'inky-pet';
    petEl.appendChild(canvas);

    wrap.appendChild(bubble);
    wrap.appendChild(zzz);
    wrap.appendChild(petEl);
    container.appendChild(wrap);

    var ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }

    var img = new Image();
    var imgReady = false;

    function applyManifest(m, id) {
      var meta = charMeta(id || m.id);
      cfg = m;
      if (!cfg.lines || typeof cfg.lines !== 'object') cfg.lines = FALLBACK_LINES;
      if (!cfg.animations || !cfg.animations.idle || !cfg.animations.idle.frames) cfg.animations = FALLBACK_ANIMS;
      currentId = meta.id;
      loadedId = meta.id;
      imgReady = false;
      currentAnim = '';
      animStart = performance.now();
      accFrameBoxes = {};
      accRestBox = null;
      var idleFrames = (cfg.animations && cfg.animations.idle && cfg.animations.idle.frames) || [0];
      accRestFrame = idleFrames[0] || 0;
      refreshPetName();
      try { wrap.dataset.character = meta.id; } catch (e) { /* ignore */ }
      img.onload = function () { imgReady = true; };
      img.onerror = function () { imgReady = false; };
      img.src = '/' + (cfg.image || 'assets/inky-sheet.png');
    }

    /* ---- state ---- */
    var destroyed = false;
    var desiredMood = 'idle';
    var currentAnim = '';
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
    // Allow the first automatic mood remark right away; throttle later ones to 60 s.
    var lastAutoSpeech = -60000;
    var reducedMotion = false;
    var mq = null;

    var boopChainCount = 0;
    var boopChainLast = 0;
    var boopChainTimer = null;
    var wowBurstStart = 0;
    var wowBurstUntil = 0;
    var fidgetActive = false;
    var fidgetUntil = 0;
    var fidgetTimer = null;

    var petting = false;
    var petHeartTimer = null;
    var petSayTimer = null;
    var longPressTimer = null;

    var noteTimer = null;
    var sparkTimer = null;

    var acting = false;
    var petOffset = 0;
    var actTimers = [];
    var roamTimer = null;
    var roamCount = 0;
    var roamActive = false;
    var napActive = false;
    var napTimer = null;
    var holdAnim = '';
    var holdUntil = 0;
    var boostTimer = null;
    var lastActivityFallback = Date.now();

    // idle wander across the dashboard (autonomous movement of the wrap position)
    var WANDER_IDLE_MS = 20000;
    var WANDER_PAD = 8;
    var wanderIdleTimer = null;
    var wanderStepTimer = null;
    var wanderPauseTimer = null;
    var wandering = false;
    var wanderPhase = '';
    var wanderTarget = null;
    var wanderHoldOwned = false;
    var lastUserTouch = performance.now();

    var leanX = 0, leanY = 0;
    var accCatalog = [];
    var activeAccessories = [];   // [{id, name, at, variants:{pet:{image,rect}}}] worn for this pet
    var accImages = {};           // image path -> { img, ready }
    var accFrameBoxes = {};       // frame index -> bbox (cached per loaded sheet)
    var accRestBox = null;        // idle frame 0 bbox for the loaded sheet
    var accRestFrame = 0;
    var lastFrame = 0;            // sheet frame index drawn on the last paint (tests/preview state)
    var lastCell = { frame: 0, col: 0, row: 0 };

    try {
      mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      reducedMotion = mq.matches;
    } catch (e) { reducedMotion = false; }

    function onMqChange(ev) {
      reducedMotion = ev.matches;
      if (reducedMotion) {
        stopBlink();
        stopFidget();
        stopNoteParticles();
        stopSparkParticles();
        fidgetActive = false;
        clearLean();
        cancelPlay();
        resetRoam(false, false);
        cancelWander(false);
      } else {
        scheduleBlink();
        scheduleFidget();
        scheduleRoam();
        scheduleWander();
        applyParticleMood(desiredMood, '');
      }
    }
    if (mq) {
      if (mq.addEventListener) mq.addEventListener('change', onMqChange);
      else if (mq.addListener) mq.addListener(onMqChange);
    }

    /* ---- speech ---- */
    function storedMascotMood() {
      try {
        var raw = localStorage.getItem('inkwell.mascot.mood');
        if (!raw) return 'neutral';
        var o = JSON.parse(raw);
        var m = o && o.mood;
        if (m === 'happy' || m === 'neutral' || m === 'sleepy' || m === 'excited') return m;
      } catch (e) { /* ignore */ }
      return 'neutral';
    }

    function notifyInteract(kind) {
      if (!onInteract) return;
      try { onInteract(kind); } catch (e) { /* ignore */ }
    }

    function pickLine(cat) {
      var lines = cfg.lines || FALLBACK_LINES;
      var arr = lines[cat];
      if (!cat || cat === 'idle') {
        var mm = storedMascotMood();
        var moodArr = (lines.mood && lines.mood[mm]) || MOOD_LINES[mm];
        if (moodArr && moodArr.length) arr = moodArr;
      }
      // Per-key fallback: the manifest lines win; animation categories that the
      // manifest does not carry yet fall back to the built-in lines for that key.
      if ((!arr || !arr.length) && cat && FALLBACK_LINES[cat] && FALLBACK_LINES[cat].length) {
        arr = FALLBACK_LINES[cat];
      }
      if (!arr || !arr.length) arr = lines.idle || FALLBACK_LINES.idle;
      if (!arr || !arr.length) return '';
      var choice = arr[Math.floor(Math.random() * arr.length)];
      if (arr.length > 1 && choice === lastLine) {
        choice = arr[(arr.indexOf(choice) + 1 + Math.floor(Math.random() * (arr.length - 1))) % arr.length];
      }
      choice = resolveVars(choice);
      lastLine = choice;
      return choice;
    }

    function greetingLine() {
      var greet = (cfg.lines && cfg.lines.greet) || FALLBACK_LINES.greet;
      if (!greet || !greet.length) return '';
      var h = new Date().getHours();
      var idx;
      if (h < 5) idx = greet.length - 1;
      else if (h < 12) idx = 0;
      else if (h < 18) idx = 1;
      else idx = 2;
      if (idx >= greet.length) idx = greet.length - 1;
      var tpl = String(greet[idx]);
      var hadNameToken = /\{name\}/.test(tpl);
      var line = resolveVars(tpl);
      // Greeting carries the pet's (renameable) name unless the manifest line already does.
      if (line && !hadNameToken && petName && line.indexOf(petName) === -1) {
        line += ' ' + petName + ' here.';
      }
      return line;
    }

    function say(text, force, ms, always) {
      if (!text || (!speechOn && !always)) return;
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
      }, ms || 4500);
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

    /* ---- sounds (lazy WebAudio) ---- */
    var audioCtx = null;

    function ensureAudio() {
      if (!soundOn) return null;
      try {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        if (!audioCtx) audioCtx = new AC();
        if (audioCtx.state === 'suspended') {
          try {
            var p = audioCtx.resume();
            if (p && typeof p.catch === 'function') p.catch(function () {});
          } catch (e) { /* ignore */ }
        }
        return audioCtx;
      } catch (e) { return null; }
    }

    function blip(ac, type, f0, f1, start, dur, gain, vibRate, vibDepth) {
      try {
        var osc = ac.createOscillator();
        var g = ac.createGain();
        osc.type = type;
        osc.frequency.setValueAtTime(f0, start);
        if (f1 !== f0) osc.frequency.linearRampToValueAtTime(f1, start + dur);
        if (vibRate && vibDepth) {
          var lfo = ac.createOscillator();
          var lg = ac.createGain();
          lfo.type = 'sine';
          lfo.frequency.setValueAtTime(vibRate, start);
          lg.gain.setValueAtTime(vibDepth, start);
          lfo.connect(lg);
          lg.connect(osc.frequency);
          lfo.start(start);
          lfo.stop(start + dur);
        }
        g.gain.setValueAtTime(0.0001, start);
        g.gain.linearRampToValueAtTime(gain, start + 0.012);
        g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
        osc.connect(g);
        g.connect(ac.destination);
        osc.start(start);
        osc.stop(start + dur);
      } catch (e) { /* silent */ }
    }

    function playVoice(kind) {
      if (!soundOn || destroyed) return;
      var ac = ensureAudio();
      if (!ac) return;
      var t = ac.currentTime + 0.005;
      var VOICE_PITCH = {
        hooray: 1.25, laugh: 1.15, heart: 1.1, wave: 1.05, jump: 1.15, spin: 1.2,
        sneeze: 1.3, yawn: 0.78, stretch: 0.85, munch: 0.92, dizzy: 0.85, sleep: 0.7, pet: 0.95
      };
      var gain = kind === 'pet' ? 0.035 : 0.05;
      var pitch = VOICE_PITCH[kind] || 1;
      try {
        switch (currentId) {
          case 'mochi':
            blip(ac, 'sine', 620 * pitch, 820 * pitch, t, 0.06, gain, 0, 0);
            blip(ac, 'sine', 620 * pitch, 820 * pitch, t + 0.07, 0.06, gain, 0, 0);
            break;
          case 'bloop':
            blip(ac, 'sine', 240 * pitch, 330 * pitch, t, 0.12, gain, 26, 18);
            break;
          case 'watt':
            blip(ac, 'square', 880 * pitch, 880 * pitch, t, 0.06, gain, 0, 0);
            blip(ac, 'square', 1175 * pitch, 1175 * pitch, t + 0.07, 0.06, gain, 0, 0);
            break;
          case 'pip':
            blip(ac, 'triangle', 430 * pitch, 370 * pitch, t, 0.14, gain, 0, 0);
            break;
          default:
            blip(ac, 'sine', 520 * pitch, 660 * pitch, t, 0.09, gain, 0, 0);
        }
      } catch (e) { /* silent */ }
    }

    function setSound(on) {
      soundOn = !!on;
      try { localStorage.setItem(SOUND_KEY, soundOn ? 'true' : 'false'); } catch (e) { /* ignore */ }
      if (audioCtx) {
        try {
          if (!soundOn && audioCtx.state === 'running' && typeof audioCtx.suspend === 'function') audioCtx.suspend();
        } catch (e) { /* ignore */ }
      }
    }

    /* ---- animation ---- */
    function animDef(name) {
      var anims = cfg.animations || FALLBACK_ANIMS;
      if (anims[name]) return anims[name];
      if (name === 'hooray' && anims.wow) return anims.wow;
      return anims.idle || FALLBACK_ANIMS.idle;
    }

    function setAnim(name, holdMs) {
      if (holdMs !== undefined && holdMs !== null) {
        holdAnim = name;
        holdUntil = performance.now() + holdMs;
        // Explicit hold (wander pause / reaction): always restart the frame clock
        // so replaying the same animation replays it instead of sticking on its last frame.
        currentAnim = name;
        animStart = performance.now();
        return;
      }
      if (currentAnim !== name) {
        currentAnim = name;
        animStart = performance.now();
      }
    }

    // Natural playback length of a manifest animation (ms).
    function animDurationMs(def, loops) {
      var frames = (def && def.frames && def.frames.length) || 1;
      var fps = (def && def.fps) || 4;
      var ms = Math.max(400, Math.round((frames / fps) * 1000));
      if (loops) ms = Math.round(ms * loops);
      return ms;
    }

    // Public setAnim/play: any animation named in the manifest (the 10 new ones
    // included) plays for its natural length, or holdMs when given.
    function playAnim(name, holdMs) {
      if (destroyed) return false;
      var anims = cfg.animations || FALLBACK_ANIMS;
      var n = String(name == null ? '' : name).trim();
      if (!n) return false;
      if (!anims[n]) {
        if (n === 'hooray' && anims.wow) n = 'wow';
        else return false;
      }
      // Sleep / focus rule: a sleeping companion stays asleep unless asked for 'sleep'.
      if (desiredMood === 'sleep' && n !== 'sleep') return false;
      var ms = Number(holdMs);
      if (!isFinite(ms) || ms <= 0) {
        var d = anims[n];
        ms = animDurationMs(d, d.loop === false ? 1 : 2);
      }
      holdAnim = n;
      holdUntil = performance.now() + ms;
      currentAnim = n;
      animStart = performance.now();
      return true;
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
        if (boopActive || petting || dragging || acting || roamActive || napActive) { scheduleBlink(); return; }
        // Never blink over a held animation (new companion anims / reactions / wander pause):
        // a blink would reset currentAnim and restart the hold's frame clock mid-flight.
        if (holdAnim && holdUntil > performance.now()) { scheduleBlink(); return; }
        if (desiredMood !== 'idle' && desiredMood !== 'groove' && desiredMood !== 'wow') return;
        var def = animDef('blink');
        blinkActive = true;
        blinkUntil = performance.now() + (def.frames.length / (def.fps || 12)) * 1000;
        setAnim('blink');
        scheduleBlink();
      }, delay);
    }

    function frameFrom(def, frames, fps, baseStart, now, loop) {
      var idx = 0;
      if (!reducedMotion || def === animDef('boop') || def === animDef('wow')) {
        var elapsed = baseStart ? (now - baseStart) / 1000 : 0;
        idx = Math.floor(elapsed * fps);
        if (idx < 0) idx = 0;
        if (loop) idx = idx % frames.length;
        else idx = Math.min(idx, frames.length - 1);
      }
      return frames[idx];
    }

    function syncSleepingClass() {
      var activeNow = boopActive || fidgetActive || petting || wowBurstUntil > performance.now();
      var should = desiredMood === 'sleep' && !activeNow;
      if (should) {
        if (!wrap.classList.contains('sleeping')) wrap.classList.add('sleeping');
      } else if (wrap.classList.contains('sleeping')) {
        wrap.classList.remove('sleeping');
      }
    }

    function draw() {
      if (destroyed) return;
      var now = performance.now();
      if (boopActive && now >= boopUntil) boopActive = false;
      if (fidgetActive && now >= fidgetUntil) fidgetActive = false;
      if (blinkActive && (now >= blinkUntil || boopActive)) blinkActive = false;

      var def, frames, fps, baseStart, loop;
      if (holdAnim && now >= holdUntil) { holdAnim = ''; holdUntil = 0; }
      if (petting) {
        if (currentAnim !== 'boop') { currentAnim = 'boop'; animStart = now; }
        def = animDef('boop');
        frames = def.frames && def.frames.length ? def.frames : [20, 21, 20];
        fps = 8;
        baseStart = animStart;
        loop = true;
      } else if (wowBurstUntil > now) {
        if (currentAnim !== 'wow' || animStart < wowBurstStart) { currentAnim = 'wow'; animStart = wowBurstStart; }
        def = animDef('wow');
        frames = def.frames && def.frames.length ? def.frames : [12, 13, 14, 15];
        fps = def.fps || 7;
        baseStart = animStart;
        loop = true;
      } else if (holdAnim && now < holdUntil) {
        if (currentAnim !== holdAnim) { currentAnim = holdAnim; animStart = now; }
        def = animDef(holdAnim);
        frames = def.frames && def.frames.length ? def.frames : [0];
        fps = def.fps || 4;
        baseStart = animStart;
        loop = !!def.loop;
      } else {
        var animName = (boopActive || fidgetActive) ? 'boop' : (blinkActive ? 'blink' : desiredMood);
        if (currentAnim !== animName) { currentAnim = animName; animStart = now; }
        def = animDef(animName);
        frames = def.frames && def.frames.length ? def.frames : [0];
        fps = def.fps || 4;
        baseStart = animStart;
        loop = !!def.loop;
      }
      var frame = frameFrom(def, frames, fps, baseStart, now, loop);
      if (frame === undefined) frame = frames[0];
      var fc = frameCell(frame, cfg, img);
      frame = fc.frame;
      lastFrame = frame;
      lastCell = { frame: fc.frame, col: fc.col, row: fc.row };
      ctx.imageSmoothingEnabled = false;
      try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }
      ctx.clearRect(0, 0, 32, 32);
      if (imgReady && img.complete && img.naturalWidth > 0) {
        // Draw the source sheet untinted so the companion keeps its own colours in every theme.
        ctx.drawImage(img, fc.x, fc.y, fc.cell, fc.cell, 0, 0, 32, 32);
        // Accessory overlays (art lane sprites): per-pet variant, fitted to this frame's bbox.
        var restBox = null;
        var curBox = null;
        if (activeAccessories.length) {
          if (!accRestBox) {
            if (!Object.prototype.hasOwnProperty.call(accFrameBoxes, accRestFrame)) {
              accFrameBoxes[accRestFrame] = measureFrameBox(img, cfg, accRestFrame);
            }
            accRestBox = accFrameBoxes[accRestFrame];
          }
          if (!Object.prototype.hasOwnProperty.call(accFrameBoxes, frame)) {
            accFrameBoxes[frame] = measureFrameBox(img, cfg, frame);
          }
          restBox = accRestBox;
          curBox = accFrameBoxes[frame];
        }
        var accTr = accBoxTransform(restBox, curBox);
        for (var ai = 0; ai < activeAccessories.length; ai++) {
          var acc = activeAccessories[ai];
          var variant = accVariantFor(acc, currentId);
          if (!variant) continue;
          var rec = accImages[variant.image];
          drawAccSprite(ctx, rec, variant.rect, accTr);
        }
      }
      syncSleepingClass();
      if (!reducedMotion && !blinkTimer && (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow')) {
        scheduleBlink();
      }
      rafId = requestAnimationFrame(draw);
    }

    function applySleepingClass() {
      syncSleepingClass();
    }

    /* ---- particles ---- */
    function spawnHeart(randomX) {
      if (destroyed) return;
      var heart = document.createElement('span');
      heart.className = 'inky-heart';
      heart.textContent = '♥';
      heart.setAttribute('aria-hidden', 'true');
      if (randomX) heart.style.right = Math.round(16 + Math.random() * 68) + '%';
      wrap.appendChild(heart);
      setTimeout(function () {
        if (heart.parentNode) heart.parentNode.removeChild(heart);
      }, 640);
    }

    function spawnSpark() {
      if (destroyed || reducedMotion) return;
      if (wrap.querySelectorAll('.inky-spark').length >= 3) return;
      var s = document.createElement('span');
      s.className = 'inky-spark';
      s.textContent = '✦';
      s.setAttribute('aria-hidden', 'true');
      s.style.right = Math.round(16 + Math.random() * 68) + '%';
      s.style.setProperty('--dur', (0.9 + Math.random() * 0.45).toFixed(2) + 's');
      s.style.setProperty('--rise', '-' + Math.round(28 + Math.random() * 12) + 'px');
      s.style.setProperty('--sway', (Math.random() < 0.5 ? -1 : 1) * Math.round(4 + Math.random() * 8) + 'px');
      wrap.appendChild(s);
      setTimeout(function () {
        if (s.parentNode) s.parentNode.removeChild(s);
      }, 1450);
    }

    function spawnNote() {
      if (destroyed || reducedMotion) return;
      if (wrap.querySelectorAll('.inky-note').length >= 4) return;
      var n = document.createElement('span');
      n.className = 'inky-note';
      n.textContent = Math.random() < 0.5 ? '♪' : '♫';
      n.setAttribute('aria-hidden', 'true');
      n.style.right = Math.round(16 + Math.random() * 68) + '%';
      n.style.setProperty('--dur', (0.9 + Math.random() * 0.5).toFixed(2) + 's');
      n.style.setProperty('--rise', '-' + Math.round(28 + Math.random() * 12) + 'px');
      n.style.setProperty('--sway', (Math.random() < 0.5 ? -1 : 1) * Math.round(4 + Math.random() * 8) + 'px');
      wrap.appendChild(n);
      setTimeout(function () {
        if (n.parentNode) n.parentNode.removeChild(n);
      }, 1500);
    }

    function stopNoteParticles() {
      if (noteTimer) { clearInterval(noteTimer); noteTimer = null; }
    }

    function startNoteParticles() {
      stopNoteParticles();
      if (reducedMotion || destroyed) return;
      spawnNote();
      noteTimer = setInterval(function () {
        if (destroyed || reducedMotion || desiredMood !== 'groove') { stopNoteParticles(); return; }
        spawnNote();
      }, 1800);
    }

    function stopSparkParticles() {
      if (sparkTimer) { clearInterval(sparkTimer); sparkTimer = null; }
    }

    function startSparkParticles() {
      stopSparkParticles();
      if (reducedMotion || destroyed) return;
      spawnSpark();
      spawnSpark();
      sparkTimer = setInterval(function () {
        if (destroyed || reducedMotion || desiredMood !== 'wow') { stopSparkParticles(); return; }
        spawnSpark();
      }, 2500);
    }

    function applyParticleMood(mood, prev) {
      if (mood !== 'groove') stopNoteParticles();
      else if (prev !== 'groove') startNoteParticles();
      if (mood !== 'wow') stopSparkParticles();
      else if (prev !== 'wow') startSparkParticles();
    }

    /* ---- fidget ---- */
    function stopFidget() {
      if (fidgetTimer) { clearTimeout(fidgetTimer); fidgetTimer = null; }
    }

    /* ---- idle boost: dashboard quiet > 10 min -> fidget/roam more often ---- */
    function currentLastActivity() {
      if (lastActivityOverride !== null) return lastActivityOverride;
      if (getLastActivity) {
        try {
          var t = Number(getLastActivity());
          if (isFinite(t) && t > 0) return t;
        } catch (e) { /* ignore */ }
      }
      return lastActivityFallback;
    }

    function idleBoostActive() {
      return Date.now() - currentLastActivity() > 600000;
    }

    function scheduleBoostWatch() {
      if (boostTimer) { clearTimeout(boostTimer); boostTimer = null; }
      if (destroyed) return;
      var wait = (currentLastActivity() + 600000) - Date.now();
      if (wait <= 0) return;
      boostTimer = setTimeout(function () {
        boostTimer = null;
        if (destroyed) return;
        if (idleBoostActive()) {
          scheduleFidget();
          scheduleRoam();
        } else {
          scheduleBoostWatch();
        }
      }, Math.min(wait + 50, 600000));
    }

    function setLastActivity(ts) {
      var t = Number(ts);
      lastActivityOverride = (isFinite(t) && t > 0) ? t : Date.now();
      if (idleBoostActive()) {
        scheduleFidget();
        scheduleRoam();
      } else {
        scheduleBoostWatch();
      }
    }

    function scheduleFidget() {
      stopFidget();
      if (destroyed || reducedMotion) return;
      var boost = idleBoostActive();
      var delay = boost ? (6000 + Math.random() * 8000) : (18000 + Math.random() * 22000);
      fidgetTimer = setTimeout(function () {
        fidgetTimer = null;
        if (destroyed || reducedMotion) return;
        var boostNow = idleBoostActive();
        var sleepBoost = boostNow && desiredMood === 'sleep';
        if ((desiredMood === 'idle' || sleepBoost) && !boopActive && !dragging && !petting && !pointerDown && !acting && !roamActive
            && !wandering && (!napActive || sleepBoost) && wowBurstUntil <= performance.now()
            && !(holdAnim && holdUntil > performance.now())) {
          fidgetActive = true;
          currentAnim = 'boop';
          animStart = performance.now();
          fidgetUntil = animStart + 320;
        }
        scheduleFidget();
      }, delay);
    }

    /* ---- toys, treats & free-roam ---- */
    function removeProps() {
      var els = wrap.querySelectorAll('.inky-toy, .inky-treat');
      for (var i = 0; i < els.length; i++) {
        if (els[i].parentNode) els[i].parentNode.removeChild(els[i]);
      }
    }

    function clearActTimers() {
      for (var i = 0; i < actTimers.length; i++) clearTimeout(actTimers[i]);
      actTimers = [];
    }

    function addActTimer(fn, ms) {
      var id = setTimeout(function () {
        var i = actTimers.indexOf(id);
        if (i !== -1) actTimers.splice(i, 1);
        if (!destroyed) fn();
      }, ms);
      actTimers.push(id);
      return id;
    }

    function petHomeInstant() {
      petOffset = 0;
      petEl.style.transition = 'none';
      petEl.style.transform = 'translateX(0)';
      requestAnimationFrame(function () {
        if (destroyed) return;
        petEl.style.transition = '';
      });
    }

    function cancelPlay() {
      if (!acting && !wrap.querySelector('.inky-toy, .inky-treat')) return;
      clearActTimers();
      removeProps();
      wrap.classList.remove('walking');
      acting = false;
      holdAnim = '';
      holdUntil = 0;
      petHomeInstant();
      scheduleRoam();
    }

    function scheduleRoam() {
      if (destroyed) return;
      if (roamTimer) { clearTimeout(roamTimer); roamTimer = null; }
      var boost = idleBoostActive();
      var delay = boost ? (12000 + Math.random() * 16000) : (45000 + Math.random() * 65000);
      roamTimer = setTimeout(function () {
        roamTimer = null;
        if (destroyed) return;
        tryRoam();
        scheduleRoam();
      }, delay);
    }

    function railContainsPet() {
      var railEl = document.querySelector('.rail');
      if (!railEl) return false;
      var rr = railEl.getBoundingClientRect();
      var wr = wrap.getBoundingClientRect();
      if (rr.width <= 0 || wr.width <= 0) return false;
      var sb = Math.max(0, window.innerWidth - document.documentElement.clientWidth);
      var tol = 4 + Math.ceil(sb / 2);
      var wrapCx = wr.left + wr.width / 2;
      var railCx = rr.left + rr.width / 2;
      return Math.abs(wrapCx - railCx) <= tol;
    }

    function startNap() {
      if (destroyed || acting || petting || dragging || reducedMotion || wandering) return;
      if (desiredMood !== 'idle' || document.visibilityState !== 'visible') return;
      var dur = 18000 + Math.random() * 12000;
      napActive = true;
      setAnim('sleep', dur);
      if (napTimer) clearTimeout(napTimer);
      napTimer = setTimeout(function () {
        napTimer = null;
        napActive = false;
        if (holdAnim === 'sleep') { holdAnim = ''; holdUntil = 0; }
      }, dur);
    }

    function resetRoam(instant, reschedule) {
      if (acting) return;
      if (roamTimer) { clearTimeout(roamTimer); roamTimer = null; }
      if (napTimer) { clearTimeout(napTimer); napTimer = null; }
      var had = roamActive || napActive || holdAnim === 'sleep' || petOffset !== 0 || wrap.classList.contains('walking');
      napActive = false;
      if (holdAnim === 'sleep') { holdAnim = ''; holdUntil = 0; }
      if (had) {
        clearActTimers();
        roamActive = false;
        wrap.classList.remove('walking');
        if (instant) {
          petHomeInstant();
        } else {
          petOffset = 0;
          petEl.style.transition = '';
          petEl.style.transform = 'translateX(0px)';
        }
      }
      if (reschedule !== false) scheduleRoam();
    }

    function tryRoam() {
      if (destroyed || acting || petting || dragging || boopActive || reducedMotion || wandering) return;
      var boost = idleBoostActive();
      var sleepBoost = desiredMood === 'sleep' && boost;
      if (roamActive) return;
      if (napActive && !sleepBoost) return;
      if (desiredMood !== 'idle' && !sleepBoost) return;
      if (document.visibilityState !== 'visible') return;
      if (!sleepBoost && holdAnim && holdUntil > performance.now()) return;
      if (!railContainsPet()) return;
      roamActive = true;
      roamCount++;
      var off = petOffset;
      for (var i = 0; i < 12; i++) {
        var cand = Math.round(-26 + Math.random() * 52);
        if (Math.abs(cand - petOffset) >= 6) { off = cand; break; }
      }
      if (Math.abs(off - petOffset) < 6) off = petOffset <= 0 ? 26 : -26;
      var dur = 1.4 + Math.random() * 1.0;
      var steps = Math.max(4, Math.round(dur * 4));
      var durMs = Math.round(dur * 1000);
      if (sleepBoost) {
        napActive = false;
        if (napTimer) { clearTimeout(napTimer); napTimer = null; }
        setAnim('idle', durMs + 150);
      }
      wrap.classList.add('walking');
      petOffset = off;
      petEl.style.transition = 'transform ' + dur.toFixed(2) + 's steps(' + steps + ')';
      petEl.style.transform = 'translateX(' + off + 'px)';
      if (Math.random() < 0.6) {
        addActTimer(function () {
          if (!destroyed && roamActive) say(pickLine('roam'), false);
        }, Math.round(durMs * 0.5));
      }
      addActTimer(function () {
        if (destroyed) return;
        wrap.classList.remove('walking');
        petEl.style.transition = '';
        roamActive = false;
        if (roamCount % 4 === 0) startNap();
      }, durMs);
    }

    function playToy() {
      if (destroyed || petting || dragging || acting) return false;
      noteUserTouch();
      resetRoam(true, false);
      acting = true;
      notifyInteract('play');
      var dir = Math.random() < 0.5 ? -1 : 1;
      var destX = dir * (22 + Math.random() * 14);
      var toy = document.createElement('img');
      toy.className = 'inky-toy';
      toy.src = '/assets/habitat/toy-ball.png';
      toy.alt = '';
      toy.setAttribute('aria-hidden', 'true');
      toy.style.transform = 'translateX(' + destX.toFixed(1) + 'px)';
      wrap.appendChild(toy);

      if (reducedMotion) {
        setAnim('wow', 450);
        say(pickLine('play'), true);
        playVoice('boop');
        addActTimer(function () {
          setAnim('hooray', 500);
          playVoice('hooray');
        }, 450);
        addActTimer(function () {
          removeProps();
          acting = false;
          holdAnim = '';
          holdUntil = 0;
          scheduleRoam();
        }, 1300);
        return true;
      }

      addActTimer(function () {
        say(pickLine('play'), true);
        setAnim('wow', 900);
        playVoice('boop');
        wrap.classList.add('walking');
        petOffset = destX;
        petEl.style.transition = 'transform .9s steps(4)';
        petEl.style.transform = 'translateX(' + destX.toFixed(1) + 'px)';
      }, 350);

      addActTimer(function () {
        toy.classList.add('batted');
        spawnSpark();
        spawnSpark();
        spawnSpark();
        setAnim('hooray', 900);
        playVoice('hooray');
      }, 1250);

      addActTimer(function () {
        if (toy.parentNode) toy.parentNode.removeChild(toy);
        petOffset = 0;
        petEl.style.transition = 'transform .8s steps(4)';
        petEl.style.transform = 'translateX(0px)';
      }, 2650);

      addActTimer(function () {
        wrap.classList.remove('walking');
        petEl.style.transition = '';
        petOffset = 0;
        acting = false;
        holdAnim = '';
        holdUntil = 0;
        scheduleRoam();
      }, 3450);
      return true;
    }

    function giveTreat() {
      if (destroyed || petting || dragging || acting) return false;
      noteUserTouch();
      resetRoam(true, false);
      acting = true;
      notifyInteract('treat');
      var side = Math.random() < 0.5 ? -1 : 1;
      var off = side * (14 + Math.random() * 16);
      var treat = document.createElement('img');
      treat.className = 'inky-treat';
      treat.src = '/assets/habitat/treat.png';
      treat.alt = '';
      treat.setAttribute('aria-hidden', 'true');
      treat.style.transform = 'translateX(' + off.toFixed(1) + 'px)';
      wrap.appendChild(treat);
      var hearts = 2 + (Math.random() < 0.5 ? 1 : 0);

      addActTimer(function () {
        say(pickLine('treat'), true);
        setAnim('boop', 300);
        playVoice('pet');
        for (var i = 0; i < hearts; i++) spawnHeart(i > 0);
      }, 250);

      addActTimer(function () {
        setAnim('boop', 300);
        spawnHeart(true);
      }, 560);

      addActTimer(function () {
        setAnim('groove', 600);
      }, 870);

      addActTimer(function () {
        if (treat.parentNode) treat.parentNode.removeChild(treat);
      }, 1200);

      addActTimer(function () {
        acting = false;
        holdAnim = '';
        holdUntil = 0;
        scheduleRoam();
      }, 1500);
      return true;
    }

    /* ---- boop / combo ---- */
    function resetBoopChain() {
      boopChainCount = 0;
      if (boopChainTimer) { clearTimeout(boopChainTimer); boopChainTimer = null; }
    }

    function boopBurst() {
      var now = performance.now();
      boopActive = false;
      blinkActive = false;
      wowBurstStart = now;
      wowBurstUntil = now + 700;
      currentAnim = 'wow';
      animStart = now;
      spawnHeart(false);
      spawnHeart(true);
      spawnHeart(true);
      spawnSpark();
      spawnSpark();
      say(pickLine('hooray'), true);
      playVoice('hooray');
      syncSleepingClass();
    }

    function boop() {
      if (destroyed) return;
      noteUserTouch();
      notifyInteract('boop');
      var now = performance.now();
      if (now - boopChainLast > 3000) boopChainCount = 0;
      boopChainCount++;
      boopChainLast = now;
      if (boopChainTimer) clearTimeout(boopChainTimer);
      boopChainTimer = setTimeout(function () { boopChainTimer = null; boopChainCount = 0; }, 3000);
      if (boopChainCount >= 3) {
        resetBoopChain();
        boopBurst();
        return;
      }
      boopActive = true;
      blinkActive = false;
      boopUntil = now + 320;
      animStart = now;
      setAnim('boop');
      syncSleepingClass();
      spawnHeart(false);
      say(pickLine('boop'), true);
      playVoice('boop');
    }

    /* ---- accessories (art lane sprites; absent art = no-op) ---- */
    function ensureAccImage(variant) {
      if (!variant || !variant.image) return null;
      var key = String(variant.image);
      if (accImages[key]) return accImages[key];
      var im = new Image();
      var rec = { img: im, ready: false };
      accImages[key] = rec;
      im.onload = function () { if (im.naturalWidth > 0) rec.ready = true; };
      im.onerror = function () { rec.ready = false; };
      im.src = '/' + key.replace(/^\/+/, '');
      return rec;
    }

    function setAccessoryCatalog(catalog) {
      if (destroyed) return;
      var ups = (catalog && Array.isArray(catalog.unlocks)) ? catalog.unlocks : (Array.isArray(catalog) ? catalog : []);
      accCatalog = [];
      for (var i = 0; i < ups.length; i++) {
        var e = normalizeAccEntry(ups[i]);
        if (e) accCatalog.push(e);
      }
    }

    // Accepts an array of ids or catalog-shaped entries; renders only entries known to the catalog.
    function setAccessories(list) {
      if (destroyed) return;
      var src = Array.isArray(list) ? list : (list && Array.isArray(list.unlocks) ? list.unlocks : []);
      var next = [];
      for (var i = 0; i < src.length; i++) {
        var raw = src[i];
        var id = (raw && typeof raw === 'object') ? String(raw.id || '') : String(raw || '');
        if (!id) continue;
        var entry = null;
        for (var j = 0; j < accCatalog.length; j++) if (accCatalog[j].id === id) { entry = accCatalog[j]; break; }
        if (!entry && raw && typeof raw === 'object') entry = normalizeAccEntry(raw);
        if (!entry) continue;
        var dup = false;
        for (var k = 0; k < next.length; k++) if (next[k].id === entry.id) { dup = true; break; }
        if (dup) continue;
        next.push(entry);
        for (var pet in entry.variants) {
          if (Object.prototype.hasOwnProperty.call(entry.variants, pet)) ensureAccImage(entry.variants[pet]);
        }
      }
      activeAccessories = next;
    }

    /* ---- pets ---- */
    function readPets() {
      try {
        var raw = localStorage.getItem(PETS_KEY);
        if (!raw) return {};
        var o = JSON.parse(raw);
        return (o && typeof o === 'object') ? o : {};
      } catch (e) { return {}; }
    }

    function petCount(id) {
      var cid = id ? charMeta(id).id : currentId;
      var n = Number(readPets()[cid]);
      return (isFinite(n) && n > 0) ? Math.floor(n) : 0;
    }

    function bumpPet(cid) {
      var o = readPets();
      var n = (Number(o[cid]) || 0) + 1;
      o[cid] = n;
      try { localStorage.setItem(PETS_KEY, JSON.stringify(o)); } catch (e) { /* ignore */ }
      return n;
    }

    function beginPet() {
      if (destroyed || petting || dragging) return;
      noteUserTouch();
      longPressTimer = null;
      resetBoopChain();
      lastTap = 0;
      petting = true;
      currentAnim = 'boop';
      animStart = performance.now();
      boopActive = false;
      spawnHeart(true);
      petHeartTimer = setInterval(function () {
        if (petting) spawnHeart(true);
      }, 320);
      petSayTimer = setInterval(function () {
        if (petting) say(pickLine('pet'), true);
      }, 2200);
      say(pickLine('pet'), true);
      playVoice('pet');
      syncSleepingClass();
    }

    function stopPet(countIt, keepBubble) {
      if (!petting) return;
      petting = false;
      if (petHeartTimer) { clearInterval(petHeartTimer); petHeartTimer = null; }
      if (petSayTimer) { clearInterval(petSayTimer); petSayTimer = null; }
      if (!keepBubble) hideBubble();
      syncSleepingClass();
      if (!countIt) return;
      var n = bumpPet(currentId);
      notifyInteract('pet');
      playVoice('pet');
    }

    /* ---- one-shot pet (Pet tab action) ---- */
    function petOnce() {
      if (destroyed || petting || dragging) return false;
      noteUserTouch();
      resetRoam(true, false);
      resetBoopChain();
      var now = performance.now();
      currentAnim = 'boop';
      animStart = now;
      boopActive = true;
      boopUntil = now + 420;
      blinkActive = false;
      for (var hi = 0; hi < 3; hi++) spawnHeart(hi > 0);
      say(pickLine('pet'), true);
      playVoice('pet');
      syncSleepingClass();
      var n = bumpPet(currentId);
      notifyInteract('pet');
      return true;
    }

    /* ---- mood ---- */
    function setMood(mood) {
      if (destroyed) return;
      if (mood === 'boop') { boop(); return; }
      if (MOODS.indexOf(mood) === -1) mood = 'idle';
      if (mood === desiredMood) return;
      resetRoam(false, true);
      var prev = desiredMood;
      desiredMood = mood;
      if (mood === 'sleep') cancelWander(true);
      else scheduleWander();
      // Don't clobber a one-shot hold (wander pause / reaction / play) mid-flight:
      // a 5s mood recompute must not restart the held animation's frame clock.
      if (!boopActive && !blinkActive && !petting && !(holdAnim && holdUntil > performance.now())) {
        setAnim(desiredMood);
        animStart = performance.now();
      }
      syncSleepingClass();
      if (reducedMotion) {
        if (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow') stopBlink();
      } else if (desiredMood === 'idle' || desiredMood === 'groove' || desiredMood === 'wow') {
        scheduleBlink();
      } else {
        stopBlink();
      }
      applyParticleMood(mood, prev);
      if (prev !== mood) {
        if (mood === 'sleep') {
          say(pickLine('sleep'), true);
        } else if (mood === 'idle' || mood === 'groove' || mood === 'hot' || mood === 'wow') {
          say(pickLine(mood), false);
        }
      }
    }

    /* ---- characters ---- */
    function setCharacter(id) {
      if (destroyed) return Promise.resolve(false);
      var key = String(id == null ? '' : id).toLowerCase();
      if (!hasCharacter(key)) return Promise.resolve(false);
      if (key === loadedId) {
        greetAs(key);
        return Promise.resolve(true);
      }
      return fetchManifest(key).then(function (m) {
        if (destroyed) return false;
        if (!m) {
          if (key !== 'inky') return false;
          m = fallbackManifest();
        }
        m.id = key;
        if (petting) stopPet(false, true);
        applyManifest(m, key);
        greetAs(key);
        return true;
      }).catch(function () { return false; });
    }

    function greetAs(key) {
      resetBoopChain();
      if (petting) stopPet(false, true);
      var now = performance.now();
      boopActive = true;
      blinkActive = false;
      boopUntil = now + 320;
      wowBurstUntil = 0;
      currentAnim = 'boop';
      animStart = now;
      spawnHeart(false);
      spawnHeart(true);
      playVoice('switch');
      var line = greetingLine() || pickLine('greet');
      say(line, true);
      syncSleepingClass();
    }

    function welcomeBack(days) {
      if (destroyed) return '';
      var lines = (cfg.lines && Array.isArray(cfg.lines.welcomeBack) && cfg.lines.welcomeBack.length)
        ? cfg.lines.welcomeBack : WELCOME_LINES;
      var tpl = lines[Math.floor(Math.random() * lines.length)];
      var line = resolveVars(tpl);
      lastLine = line;
      say(line, true, 5600, true);
      return line;
    }

    function setName(v) {
      customName = cleanPetName(v);
      try {
        if (customName) localStorage.setItem(NAME_KEY, customName);
        else localStorage.removeItem(NAME_KEY);
      } catch (e) { /* ignore */ }
      refreshPetName();
      return petName;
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

    /* ---- idle wander (autonomous roaming of the wrap position) ---- */
    // Same storage key/shape as drag (inkwell.mascot.pos) and the same applyPos
    // source of truth: wander never touches canvas transform or petEl offset.
    function wanderBlocked() {
      return destroyed || reducedMotion || desiredMood === 'sleep' ||
        document.visibilityState === 'hidden';
    }

    function wanderBounds() {
      var w = wrap.offsetWidth || 0;
      if (!(w > 0) || !(spriteSize > 0)) return null;
      // The sprite canvas is horizontally centred in the wrap and flush to its
      // bottom edge (wrap has no padding/border; bubble sits above in flow).
      var offR = Math.max(0, (w - spriteSize) / 2);
      var offB = 0;
      var iw = window.innerWidth;
      var ih = window.innerHeight;
      var topH = 0;
      var botTop = ih;
      var tb = document.querySelector('.topbar');
      if (tb) {
        var tr = tb.getBoundingClientRect();
        if (tr.height > 0 && tr.bottom > 0) topH = Math.min(tr.bottom, ih);
      }
      var nav = document.querySelector('.tabbar');
      if (nav) {
        var nr = nav.getBoundingClientRect();
        if (nr.height > 0 && nr.top > 0) botTop = Math.min(botTop, nr.top);
      }
      var pad = WANDER_PAD;
      // canvas right edge = iw - right - offR; canvas left edge = that - spriteSize
      var minR = Math.max(0, pad - offR);
      var maxR = Math.min(iw - pad - spriteSize - offR, Math.max(0, iw - spriteSize));
      // canvas bottom edge = ih - bottom; canvas top edge = that - spriteSize
      var minB = Math.max(0, ih - botTop + pad - offB);
      var maxB = Math.min(ih - topH - spriteSize - pad - offB, Math.max(0, ih - spriteSize));
      if (maxR < minR || maxB < minB) return null;
      return { minR: minR, maxR: maxR, minB: minB, maxB: maxB };
    }

    function wanderPickTarget() {
      var b = wanderBounds();
      if (!b) return null;
      var cur = currentPos();
      var best = null;
      var bestD = -1;
      for (var i = 0; i < 8; i++) {
        var r = b.minR + Math.random() * (b.maxR - b.minR);
        var bt = b.minB + Math.random() * (b.maxB - b.minB);
        var d = Math.sqrt((r - cur.right) * (r - cur.right) + (bt - cur.bottom) * (bt - cur.bottom));
        if (d >= 60 && d <= 700) { best = { right: r, bottom: bt }; bestD = d; break; }
        if (d > bestD) { bestD = d; best = { right: r, bottom: bt }; }
      }
      if (!best) return null;
      if (bestD < 24) {
        // current spot sits where sampling keeps landing: flip to the far side
        best.right = cur.right <= (b.minR + b.maxR) / 2 ? b.maxR : b.minR;
        best.bottom = cur.bottom <= (b.minB + b.maxB) / 2 ? b.maxB : b.minB;
      }
      return { right: Math.round(best.right), bottom: Math.round(best.bottom) };
    }

    function clearWanderHold() {
      if (!wanderHoldOwned) return;
      wanderHoldOwned = false;
      if (holdAnim) { holdAnim = ''; holdUntil = 0; }
    }

    function clearWanderTimers() {
      if (wanderStepTimer) { clearTimeout(wanderStepTimer); wanderStepTimer = null; }
      if (wanderPauseTimer) { clearTimeout(wanderPauseTimer); wanderPauseTimer = null; }
    }

    function cancelWander(save) {
      if (wanderIdleTimer) { clearTimeout(wanderIdleTimer); wanderIdleTimer = null; }
      clearWanderTimers();
      var was = wandering;
      wandering = false;
      wanderPhase = '';
      wanderTarget = null;
      clearWanderHold();
      if (was) {
        wrap.classList.remove('walking');
        if (save !== false) savePos();
        if (save !== false && !destroyed && !reducedMotion && document.visibilityState !== 'hidden') scheduleRoam();
      }
    }

    function noteUserTouch() {
      lastUserTouch = performance.now();
      cancelWander(true);
      scheduleWander();
    }

    function scheduleWander(delay) {
      if (wanderIdleTimer) { clearTimeout(wanderIdleTimer); wanderIdleTimer = null; }
      if (destroyed || reducedMotion || wandering) return;
      if (desiredMood === 'sleep' || document.visibilityState === 'hidden') return;
      var wait = (delay !== undefined && delay !== null)
        ? delay
        : (WANDER_IDLE_MS - (performance.now() - lastUserTouch));
      if (wait < 0) wait = 0;
      wanderIdleTimer = setTimeout(function () {
        wanderIdleTimer = null;
        if (wanderBlocked() || wandering) return;
        if (dragging || pointerDown || petting || acting) { scheduleWander(2000); return; }
        beginWander();
      }, wait);
    }

    function beginWander() {
      if (wanderBlocked() || wandering) return;
      if (dragging || pointerDown || petting || acting) { scheduleWander(2000); return; }
      resetRoam(true, false);
      wandering = true;
      wanderPhase = 'walk';
      wanderStartLeg();
    }

    function wanderStartLeg() {
      if (!wandering || destroyed) return;
      clearWanderTimers();
      clearWanderHold();
      wrap.classList.remove('walking');
      wanderPhase = 'walk';
      var target = wanderPickTarget();
      if (!target) { wanderSchedulePause(); return; }
      wanderTarget = target;
      var cur = currentPos();
      var fromR = cur.right;
      var fromB = cur.bottom;
      var dist = Math.sqrt((target.right - fromR) * (target.right - fromR) +
        (target.bottom - fromB) * (target.bottom - fromB));
      var speed = 40 + Math.random() * 30; // px/s
      var dur = Math.max(250, (dist / speed) * 1000);
      var t0 = performance.now();
      wrap.classList.add('walking');
      function tick() {
        wanderStepTimer = null;
        if (!wandering || destroyed) return;
        if (wanderBlocked()) { cancelWander(true); return; }
        var k = Math.min(1, (performance.now() - t0) / dur);
        if (k >= 1) {
          applyPos(target.right, target.bottom);
          savePos();
          wrap.classList.remove('walking');
          wanderPhase = 'pause';
          wanderSchedulePause();
          return;
        }
        // ~30 ms cadence -> 1-2 px discrete steps at 40-70 px/s; integer
        // coordinates keep the pixel art crisp and stay inside the clamp.
        applyPos(
          Math.round(fromR + (target.right - fromR) * k),
          Math.round(fromB + (target.bottom - fromB) * k)
        );
        wanderStepTimer = setTimeout(tick, 30);
      }
      tick();
    }

    function catHasLines(cat) {
      if (!cat) return false;
      if (cfg.lines && cfg.lines[cat] && cfg.lines[cat].length) return true;
      return !!(FALLBACK_LINES[cat] && FALLBACK_LINES[cat].length);
    }

    // Idle animation pool for wander pauses: the classic mood anims plus the ten
    // v1.17.6 animations (weighted 2x), filtered to what the manifest actually has.
    function wanderAnimPool() {
      var anims = cfg.animations || FALLBACK_ANIMS;
      var pool = [];
      var base = ['groove', 'wow', 'hot', 'sleep'];
      var i;
      for (i = 0; i < base.length; i++) if (anims[base[i]]) pool.push(base[i]);
      for (i = 0; i < NEW_ANIMS.length; i++) {
        if (!anims[NEW_ANIMS[i]]) continue;
        pool.push(NEW_ANIMS[i]);
        pool.push(NEW_ANIMS[i]);
      }
      if (!pool.length) pool.push('idle');
      return pool;
    }

    function wanderSchedulePause() {
      if (!wandering || destroyed) return;
      clearWanderTimers();
      wanderPhase = 'pause';
      var pauseMs = Math.round(3000 + Math.random() * 7000);
      // Mostly the walk bob; otherwise a random idle animation (classic moods + the
      // new companion animations), held for the pause (one-shots: their own length).
      if (Math.random() < 0.5) {
        wrap.classList.add('walking'); // walk bob in place
      } else {
        var picks = wanderAnimPool();
        var name = picks[Math.floor(Math.random() * picks.length)];
        wrap.classList.remove('walking');
        var def = animDef(name);
        var hold = pauseMs;
        if (def && def.loop === false) hold = Math.min(pauseMs, Math.max(700, animDurationMs(def, 1) + 250));
        setAnim(name, hold);
        wanderHoldOwned = true;
        if (Math.random() < 0.5) playVoice(name);
        if (catHasLines(name)) say(pickLine(name), false);
      }
      wanderPauseTimer = setTimeout(function () {
        wanderPauseTimer = null;
        if (!wandering || destroyed) return;
        clearWanderHold();
        wrap.classList.remove('walking');
        if (wanderBlocked() || dragging || pointerDown || petting || acting) {
          cancelWander(true);
          if (!wanderBlocked() && !destroyed) scheduleWander();
          return;
        }
        wanderStartLeg();
      }, pauseMs);
    }

    function onVisibilityChange() {
      if (destroyed) return;
      if (document.visibilityState === 'hidden') cancelWander(true);
      else scheduleWander();
    }

    /* ---- pointer gestures ---- */
    var dragging = false;
    var pointerDown = false;
    var startX = 0, startY = 0, startRight = 0, startBottom = 0;
    var moved = false;
    var activePointer = null;
    var lastTap = 0;
    var resizeTimer = null;

    function clearLean() {
      leanX = 0;
      leanY = 0;
      if (canvas.style.transform) canvas.style.transform = 'translate(0px, 0px)';
      if (canvas.classList.contains('leaning')) canvas.classList.remove('leaning');
    }

    function onPointerDown(e) {
      if (e.button !== undefined && e.button !== 0 && e.pointerType === 'mouse') return;
      if (e.pointerType === 'mouse' || e.pointerType === 'pen') ensureAudio();
      cancelPlay();
      cancelWander(true);
      lastUserTouch = performance.now();
      resetRoam(true, true);
      pointerDown = true;
      moved = false;
      dragging = false;
      activePointer = e.pointerId;
      startX = e.clientX;
      startY = e.clientY;
      var p = currentPos();
      startRight = p.right;
      startBottom = p.bottom;
      clearLean();
      try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      e.preventDefault();
      if (longPressTimer) clearTimeout(longPressTimer);
      longPressTimer = setTimeout(function () {
        longPressTimer = null;
        if (!pointerDown || moved || dragging || destroyed) return;
        beginPet();
      }, 500);
    }

    function onPointerMove(e) {
      if (!pointerDown || e.pointerId !== activePointer) return;
      var dx = e.clientX - startX;
      var dy = e.clientY - startY;
      if (!moved && Math.sqrt(dx * dx + dy * dy) > 6) {
        moved = true;
        if (longPressTimer) { clearTimeout(longPressTimer); longPressTimer = null; }
        resetBoopChain();
        lastTap = 0;
        if (petting) stopPet(false, false);
        dragging = true;
        canvas.classList.add('dragging');
        clearLean();
      }
      if (dragging) {
        applyPos(startRight - dx, startBottom - dy);
      }
    }

    function onPointerUp(e) {
      if (!pointerDown || e.pointerId !== activePointer) return;
      pointerDown = false;
      if (longPressTimer) { clearTimeout(longPressTimer); longPressTimer = null; }
      try { canvas.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      canvas.classList.remove('dragging');
      var wasDragging = dragging;
      dragging = false;
      activePointer = null;
      if (petting) {
        var over = false;
        try {
          var r = canvas.getBoundingClientRect();
          over = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
        } catch (err) { over = true; }
        lastTap = 0;
        stopPet(true, over);
        return;
      }
      if (moved || wasDragging) {
        lastTap = 0;
        resetBoopChain();
        savePos();
        lastUserTouch = performance.now();
        scheduleWander();
        return;
      }
      var now = Date.now();
      if (now - lastTap < 320) {
        lastTap = 0;
        resetBoopChain();
        toggleSpeech();
        lastUserTouch = performance.now();
        scheduleWander();
      } else {
        lastTap = now;
        boop();
      }
    }

    function onPointerCancel(e) {
      if (longPressTimer) { clearTimeout(longPressTimer); longPressTimer = null; }
      pointerDown = false;
      dragging = false;
      activePointer = null;
      canvas.classList.remove('dragging');
      if (petting) stopPet(false, false);
      lastUserTouch = performance.now();
      scheduleWander();
    }

    /* ---- pointer lean (mouse / pen only) ---- */
    function onWindowPointerMove(e) {
      if (destroyed) return;
      if (reducedMotion) { if (leanX || leanY || canvas.classList.contains('leaning')) clearLean(); return; }
      var pt = e.pointerType;
      if (pt !== 'mouse' && pt !== 'pen') {
        if (canvas.classList.contains('leaning')) clearLean();
        return;
      }
      if (dragging || pointerDown || petting) return;
      var r = canvas.getBoundingClientRect();
      var cx = r.left + r.width / 2 - leanX;
      var cy = r.top + r.height / 2 - leanY;
      var dx = e.clientX - cx;
      var dy = e.clientY - cy;
      var dist = Math.sqrt(dx * dx + dy * dy);
      if (dist > 220 || dist === 0) {
        if (leanX || leanY || canvas.classList.contains('leaning')) clearLean();
        return;
      }
      var k = 3 * (1 - dist / 220);
      var tx = (dx / dist) * k;
      var ty = (dy / dist) * k;
      leanX = tx;
      leanY = ty;
      canvas.classList.add('leaning');
      canvas.style.transform = 'translate(' + tx.toFixed(2) + 'px, ' + ty.toFixed(2) + 'px)';
    }

    function onWindowPointerLeave() {
      if (leanX || leanY || canvas.classList.contains('leaning')) clearLean();
    }

    function onDocMouseOut(e) {
      if (!e.relatedTarget) onWindowPointerLeave();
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
        if (wandering) {
          var b = wanderBounds();
          if (b) {
            var cp = currentPos();
            applyPos(clamp(cp.right, b.minR, b.maxR), clamp(cp.bottom, b.minB, b.maxB));
          }
          clearWanderTimers();
          clearWanderHold();
          wanderStartLeg();
        } else {
          resetRoam(false, true);
          scheduleWander();
        }
      }, 120);
    }

    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointermove', onPointerMove);
    canvas.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('pointercancel', onPointerCancel);
    window.addEventListener('pointermove', onWindowPointerMove, { passive: true });
    document.addEventListener('mouseout', onDocMouseOut);
    document.addEventListener('visibilitychange', onVisibilityChange);
    window.addEventListener('blur', onWindowPointerLeave);
    window.addEventListener('resize', onResize);

    /* ---- boot ---- */
    restorePos();
    applySleepingClass();
    draw();
    scheduleBlink();
    scheduleIdleRemark();
    scheduleFidget();
    scheduleRoam();
    scheduleWander();
    scheduleBoostWatch();

    fetchManifest(requestedId).then(function (m) {
      if (destroyed) return;
      if (!m) m = fallbackManifest();
      applyManifest(m, m.id || 'inky');
      if (m.id && m.id !== currentId) currentId = charMeta(m.id).id;
    }).catch(function () {
      if (destroyed) return;
      applyManifest(fallbackManifest(), 'inky');
    });

    // greeting once per page load
    setTimeout(function () {
      if (destroyed || !speechOn) return;
      var line = greetingLine();
      if (line) say(line, true);
    }, 500);

    return {
      setMood: setMood,
      boop: boop,
      say: function (text, durMs) { say(text, true, durMs); },
      alert: function (text, durMs) { say(text, true, durMs, true); },
      sayKind: function (kind) { say(pickLine(kind), true); },
      pickLine: function (kind) { return pickLine(kind); },
      setSpeech: setSpeech,
      setSound: setSound,
      setCharacter: setCharacter,
      character: function () {
        var m = charMeta(currentId);
        return { id: m.id, name: m.name, tagline: m.tagline };
      },
      petCount: petCount,
      petOnce: petOnce,
      playToy: playToy,
      giveTreat: giveTreat,
      play: playAnim,
      setAnim: playAnim,
      anims: function () {
        var anims = cfg.animations || FALLBACK_ANIMS;
        var out = [];
        for (var k in anims) {
          if (Object.prototype.hasOwnProperty.call(anims, k)) out.push(k);
        }
        return out;
      },
      setLastActivity: setLastActivity,
      setName: setName,
      name: function () { return petName; },
      welcomeBack: welcomeBack,
      setAccessoryCatalog: setAccessoryCatalog,
      setAccessories: setAccessories,
      _state: function () {
        return {
          mood: desiredMood,
          roamActive: roamActive,
          fidgetActive: fidgetActive,
          boost: idleBoostActive(),
          offset: petOffset,
          wandering: wandering,
          wanderPhase: wanderPhase,
          wanderTarget: wanderTarget,
          anim: holdAnim || currentAnim,
          frame: lastFrame,
          cell: { frame: lastCell.frame, col: lastCell.col, row: lastCell.row },
          anims: (function () {
            var a = cfg.animations || FALLBACK_ANIMS;
            var out = [];
            for (var k in a) if (Object.prototype.hasOwnProperty.call(a, k)) out.push(k);
            return out;
          })(),
          rows: sheetGrid(cfg, img).rows,
          cols: sheetGrid(cfg, img).cols,
          wanderPool: wanderAnimPool(),
          walking: wrap.classList.contains('walking'),
          reducedMotion: reducedMotion,
          name: petName,
          accessories: activeAccessories.map(function (a) { return a.id; }),
          accessoriesReady: activeAccessories.filter(function (a) {
            var v = accVariantFor(a, currentId);
            var r = v ? accImages[v.image] : null;
            return !!(r && r.ready);
          }).map(function (a) { return a.id; })
        };
      },
      setHost: function (h) {
        host = (typeof h === 'string' && h.trim()) ? h.trim() : 'this PC';
      },
      destroy: function () {
        if (destroyed) return;
        cancelWander(false);
        destroyed = true;
        if (rafId) cancelAnimationFrame(rafId);
        if (blinkTimer) clearTimeout(blinkTimer);
        if (bubbleTimer) clearTimeout(bubbleTimer);
        if (idleRemarkTimer) clearTimeout(idleRemarkTimer);
        if (resizeTimer) clearTimeout(resizeTimer);
        if (boopChainTimer) clearTimeout(boopChainTimer);
        if (fidgetTimer) clearTimeout(fidgetTimer);
        if (longPressTimer) clearTimeout(longPressTimer);
        if (petHeartTimer) clearInterval(petHeartTimer);
        if (petSayTimer) clearInterval(petSayTimer);
        if (noteTimer) clearInterval(noteTimer);
        if (sparkTimer) clearInterval(sparkTimer);
        accImages = {};
        activeAccessories = [];
        clearActTimers();
        if (roamTimer) { clearTimeout(roamTimer); roamTimer = null; }
        if (napTimer) { clearTimeout(napTimer); napTimer = null; }
        if (boostTimer) { clearTimeout(boostTimer); boostTimer = null; }
        canvas.removeEventListener('pointerdown', onPointerDown);
        canvas.removeEventListener('pointermove', onPointerMove);
        canvas.removeEventListener('pointerup', onPointerUp);
        canvas.removeEventListener('pointercancel', onPointerCancel);
        window.removeEventListener('pointermove', onWindowPointerMove);
        document.removeEventListener('mouseout', onDocMouseOut);
        document.removeEventListener('visibilitychange', onVisibilityChange);
        window.removeEventListener('blur', onWindowPointerLeave);
        window.removeEventListener('resize', onResize);
        if (mq) {
          if (mq.removeEventListener) mq.removeEventListener('change', onMqChange);
          else if (mq.removeListener) mq.removeListener(onMqChange);
        }
        if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
      }
    };
  }

  /* ---- animated stage preview (Pet tab) — lightweight, no gestures, no position ---- */
  function mountPreview(canvas, opts) {
    opts = opts || {};
    if (!canvas) return null;
    var ctx = null;
    try { ctx = canvas.getContext('2d'); } catch (e) { ctx = null; }
    if (!ctx) return null;

    var destroyed = false;
    var active = opts.active !== false;
    var rafId = null;
    var curId = hasCharacter(opts.character) ? String(opts.character).toLowerCase() : 'inky';
    var manifest = null;
    var img = null;
    var ready = false;
    var animName = 'idle';
    var holdAnim = '';
    var holdUntil = 0;
    var animStart = performance.now();
    var accList = [];             // [{id, variants:{pet:{image,rect}}}]
    var accImgs = {};             // image path -> { img, ready }
    var accFrameBoxes = {};       // frame index -> bbox (cached per loaded sheet)
    var accRestBox = null;        // idle frame 0 bbox
    var accRestFrame = 0;
    var lastFrame = 0;
    var lastCell = { frame: 0, col: 0, row: 0 };
    var reduced = false;
    try {
      var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      if (mq) reduced = mq.matches;
    } catch (e) { reduced = false; }

    function animDefFor(name) {
      var anims = (manifest && manifest.animations) || FALLBACK_ANIMS;
      if (anims[name]) return anims[name];
      if (name === 'hooray' && anims.wow) return anims.wow;
      return anims.idle || FALLBACK_ANIMS.idle;
    }

    function draw() {
      if (destroyed) return;
      var now = performance.now();
      if (holdAnim && now >= holdUntil) { holdAnim = ''; holdUntil = 0; }
      var name = holdAnim || animName;
      var def = animDefFor(name);
      var frames = (def && def.frames && def.frames.length) ? def.frames : [0];
      var fps = (def && def.fps) || 4;
      var idx = 0;
      if (!reduced || name === 'boop' || name === 'wow') {
        idx = Math.floor(((now - animStart) / 1000) * fps);
        if (idx < 0) idx = 0;
        if (def && def.loop === false) idx = Math.min(idx, frames.length - 1);
        else idx = idx % frames.length;
      }
      var frame = frames[idx];
      if (frame === undefined) frame = frames[0];
      var fc = frameCell(frame, manifest, img);
      frame = fc.frame;
      lastFrame = frame;
      lastCell = { frame: fc.frame, col: fc.col, row: fc.row };
      ctx.imageSmoothingEnabled = false;
      try { ctx.imageSmoothingQuality = 'low'; } catch (e) { /* ignore */ }
      ctx.clearRect(0, 0, 32, 32);
      if (ready && img && img.complete && img.naturalWidth > 0) {
        ctx.drawImage(img, fc.x, fc.y, fc.cell, fc.cell, 0, 0, 32, 32);
        var restBox = null;
        var curBox = null;
        if (accList.length) {
          if (!accRestBox) {
            if (!Object.prototype.hasOwnProperty.call(accFrameBoxes, accRestFrame)) {
              accFrameBoxes[accRestFrame] = measureFrameBox(img, manifest, accRestFrame);
            }
            accRestBox = accFrameBoxes[accRestFrame];
          }
          if (!Object.prototype.hasOwnProperty.call(accFrameBoxes, frame)) {
            accFrameBoxes[frame] = measureFrameBox(img, manifest, frame);
          }
          restBox = accRestBox;
          curBox = accFrameBoxes[frame];
        }
        var accTr = accBoxTransform(restBox, curBox);
        for (var i = 0; i < accList.length; i++) {
          var a = accList[i];
          var variant = accVariantFor(a, curId);
          if (!variant) continue;
          drawAccSprite(ctx, previewAccImage(variant), variant.rect, accTr);
        }
      }
      rafId = active ? requestAnimationFrame(draw) : null;
    }

    function previewAccImage(variant) {
      if (!variant || !variant.image) return null;
      var key = String(variant.image);
      if (accImgs[key]) return accImgs[key];
      var im = new Image();
      var rec = { img: im, ready: false };
      accImgs[key] = rec;
      im.onload = function () { if (!destroyed && im.naturalWidth > 0) rec.ready = true; };
      im.onerror = function () { rec.ready = false; };
      im.src = '/' + key.replace(/^\/+/, '');
      return rec;
    }

    function load(id) {
      var key = hasCharacter(id) ? String(id).toLowerCase() : 'inky';
      curId = key;
      ready = false;
      img = null;
      manifest = null;
      accFrameBoxes = {};
      accRestBox = null;
      accRestFrame = 0;
      return fetchManifest(key).then(function (m) {
        if (destroyed) return false;
        if (!m || m.id !== key) m = fallbackManifest();
        m.id = key;
        manifest = m;
        var idleFrames = (m.animations && m.animations.idle && m.animations.idle.frames) || [0];
        accRestFrame = idleFrames[0] || 0;
        var im = new Image();
        img = im;
        im.onload = function () { if (!destroyed && im.naturalWidth > 0) ready = true; };
        im.onerror = function () { ready = false; };
        im.src = '/' + (m.image || 'assets/inky-sheet.png');
        animStart = performance.now();
        return true;
      }).catch(function () { return false; });
    }

    // Accepts catalog-shaped entries ({id, variants:{pet:{image,rect}}}) or legacy single-sprite entries.
    function setAccessories(list) {
      if (destroyed) return;
      var src = Array.isArray(list) ? list : [];
      accList = [];
      for (var i = 0; i < src.length; i++) {
        var e = normalizeAccEntry(src[i]);
        if (!e) continue;
        var dup = false;
        for (var j = 0; j < accList.length; j++) if (accList[j].id === e.id) { dup = true; break; }
        if (dup) continue;
        accList.push(e);
      }
    }

    function setCharacter(id) {
      if (destroyed) return Promise.resolve(false);
      var key = hasCharacter(id) ? String(id).toLowerCase() : 'inky';
      if (key === curId && manifest) return Promise.resolve(true);
      return load(key);
    }

    // setAnim(name, ms): ms -> temp hold; no ms -> persistent base animation (Pet tab sleep/idle).
    // play(name, ms): one-shot playback, ms defaults to the animation's natural length.
    function setAnim(name, holdMs) {
      if (destroyed) return false;
      var n = String(name == null ? '' : name).trim() || 'idle';
      var anims = (manifest && manifest.animations) || FALLBACK_ANIMS;
      if (!anims[n]) {
        if (n === 'hooray' && anims.wow) n = 'wow';
        else return false;
      }
      var ms = Number(holdMs);
      if (holdMs !== undefined && holdMs !== null && isFinite(ms) && ms > 0) {
        holdAnim = n;
        holdUntil = performance.now() + ms;
        animStart = performance.now();
      } else if (n === 'sleep') {
        // Napping wins over a playing one-shot.
        holdAnim = '';
        holdUntil = 0;
        animName = n;
        animStart = performance.now();
      } else {
        // Base animation update (Pet-tab sync calls setAnim('idle') on renders):
        // keep an in-flight hold/it playing, it falls back to this base when it ends.
        animName = n;
        if (!(holdAnim && holdUntil > performance.now())) {
          holdAnim = '';
          holdUntil = 0;
          animStart = performance.now();
        }
      }
      return true;
    }

    function playAnim(name, holdMs) {
      if (destroyed) return false;
      var n = String(name == null ? '' : name).trim();
      var anims = (manifest && manifest.animations) || FALLBACK_ANIMS;
      if (!anims[n]) {
        if (n === 'hooray' && anims.wow) n = 'wow';
        else return false;
      }
      var ms = Number(holdMs);
      if (!isFinite(ms) || ms <= 0) {
        var d = anims[n];
        var frames = (d.frames && d.frames.length) || 1;
        var fps = d.fps || 4;
        ms = Math.max(400, Math.round((frames / fps) * 1000));
        if (d.loop !== false) ms = ms * 2;
      }
      return setAnim(n, ms);
    }

    function currentAnimName() { return holdAnim || animName; }

    function setActive(on) {
      active = !!on;
      if (active && !rafId && !destroyed) draw();
      else if (!active && rafId) { cancelAnimationFrame(rafId); rafId = null; }
    }

    load(curId);
    if (active) draw();

    return {
      setCharacter: setCharacter,
      setAccessories: setAccessories,
      setAnim: setAnim,
      play: playAnim,
      anims: function () {
        var a = (manifest && manifest.animations) || FALLBACK_ANIMS;
        var out = [];
        for (var k in a) if (Object.prototype.hasOwnProperty.call(a, k)) out.push(k);
        return out;
      },
      setActive: setActive,
      state: function () {
        var g = sheetGrid(manifest, img);
        return {
          character: curId,
          anim: holdAnim || animName,
          frame: lastFrame,
          cell: { frame: lastCell.frame, col: lastCell.col, row: lastCell.row },
          cols: g.cols,
          rows: g.rows,
          anims: (function () {
            var a = (manifest && manifest.animations) || FALLBACK_ANIMS;
            var out = [];
            for (var k in a) if (Object.prototype.hasOwnProperty.call(a, k)) out.push(k);
            return out;
          })(),
          accessories: accList.map(function (a) { return a.id; }),
          active: active,
          ready: ready,
          asset: manifest ? manifest.image : null
        };
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        if (rafId) cancelAnimationFrame(rafId);
        rafId = null;
        accList = [];
        accImgs = {};
      }
    };
  }

  window.Inky = {
    CHARACTERS: CHARACTERS,
    MOOD_LINES: MOOD_LINES,
    mount: mount,
    mountPreview: mountPreview,
    drawPreview: drawPreview
  };
})();
