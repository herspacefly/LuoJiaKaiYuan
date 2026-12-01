/* ── 珞珈开源聊天：像素桌面宠物 ─────────────────────────────────────────────
   从 DSH 主题插件（dsh-claude-style）的 mascot 特性移植过来的三只吉祥物：
   crab（Claude Code 的像素蟹）、deepy（DeepSeek 品牌的小鲸鱼）、whalegirl
   （像素鲸鱼娘）。原始实现是 TypeScript + WAAPI + 宿主的会话信号；这里是
   无框架、无构建、无 ES module 的普通经典脚本，只用 setTimeout 与
   element.style 逐帧改 background-position，把整张 sheet 当成背景来取景。

   用法（static/mascot.css 一起引入）：

     <script src="/chat/static/mascot.js" defer></script>
     var player = LuoJiaMascot.create(document.querySelector('.pet-slot'), {
       pet: 'crab',          // 'crab' | 'deepy' | 'whalegirl'
       static: '/chat/static', // 可选：静态目录前缀，默认按本脚本自己的地址推算
       reducedMotion: false, // 可选：true 强制只画静帧（不动画、不起定时器）
     })
     player.setState('thinking')  // 未知动画名回落 'idle'，不抛错
     player.setPet('deepy')       // 原地换角色
     player.onPoke = function (event) { ... }
     player.pause(); player.resume(); player.destroy()

   帧的几何不是猜的：源 PNG 用 Pillow 实测后反推（报告里有表），并用主题自己的
   构建产物交叉验证过——crab/deepy 每行 8 帧、whalegirl 每行 `columns` 帧（一条
   长条），每帧的裁剪盒就是格子本身（源图没有主题构建期补的 gutter），因此
   cellW/H = box[2]/box[3]，页面按 2 css px 一格绘制。
   ─────────────────────────────────────────────────────────────────────────── */
(function (global) {
  'use strict'

  /* ── 图纸表 ───────────────────────────────────────────────────────────────
     逐条抄自主题 packages/client/src/features/mascot/sheets.ts：
       frames 该动画的帧数；
       box    [x, y, w, h]，单位是“格”（crab 1 格 = 1 源 px，deepy 1 格 =
              sheet 里的 5 设备 px，whalegirl 1 格 = 1 源 px）；x/y 同时是
              sprite 窗口在舞台里的落位，w/h 同时是单帧的尺寸；
       still  偏好减少动态时固定显示的那一帧；
       columns（仅 whalegirl）每行的帧数；durs（仅 whalegirl）每帧自己的时长。
     crab 与 deepy 每帧固定 CRAB_FRAME_MS / DEEPY_FRAME_MS。 */

  /** 1 格画成 2 css px：三只角色在主题里都是 2px 一格（整数倍，pixelated 才方）。 */
  var CELL_PX = 2

  var CRAB = {
    name: 'crab',
    frameMs: 80,
    // 空闲时的花样，主题 crab.ts 的 extras。
    extras: ['idle-look', 'idle-wave', 'idle-laptop'],
    sheets: {
      'idle': { frames: 24, box: [24, 20, 24, 16], still: 0 },
      'idle-look': { frames: 31, box: [24, 20, 24, 16], still: 0 },
      'idle-wave': { frames: 12, box: [24, 15, 24, 21], still: 0 },
      'idle-laptop': { frames: 43, box: [14, 13, 34, 23], still: 0 },
      'thinking': { frames: 48, box: [20, 0, 30, 36], still: 24 },
      'typing': { frames: 6, box: [15, 22, 28, 14], still: 0 },
      'music': { frames: 16, box: [19, 9, 31, 27], still: 0 },
      'conducting': { frames: 24, box: [20, 12, 29, 24], still: 0 },
      'building': { frames: 6, box: [15, 19, 28, 17], still: 0 },
      'error': { frames: 24, box: [23, 11, 26, 25], still: 4 },
      'happy': { frames: 32, box: [18, 6, 34, 30], still: 3 },
      'notification': { frames: 16, box: [24, 8, 24, 28], still: 0 },
      'compacting': { frames: 20, box: [21, 20, 30, 16], still: 3 },
      'sleeping': { frames: 32, box: [18, 1, 31, 35], still: 0 },
      'waking': { frames: 12, box: [24, 4, 24, 32], still: 11 },
      'poke-left': { frames: 10, box: [24, 20, 27, 16], still: 0 },
      'poke-right': { frames: 10, box: [21, 20, 27, 16], still: 0 },
      'tickle': { frames: 16, box: [23, 18, 26, 18], still: 0 },
      'drag': { frames: 8, box: [23, 12, 26, 22], still: 0 }
    }
  }

  var DEEPY = {
    name: 'deepy',
    frameMs: 50,
    extras: ['idle-look', 'idle-spout'],
    sheets: {
      'idle': { frames: 48, box: [12, 26, 36, 24], still: 0 },
      'idle-look': { frames: 68, box: [11, 11, 37, 39], still: 0 },
      'idle-spout': { frames: 64, box: [8, 17, 39, 33], still: 0 },
      'thinking': { frames: 48, box: [0, 6, 47, 44], still: 20 },
      'typing': { frames: 48, box: [0, 17, 52, 33], still: 16 },
      'music': { frames: 32, box: [2, 10, 48, 40], still: 0 },
      'conducting': { frames: 48, box: [1, 0, 51, 50], still: 6 },
      'building': { frames: 48, box: [2, 0, 50, 50], still: 0 },
      'error': { frames: 48, box: [4, 17, 45, 33], still: 24 },
      'happy': { frames: 52, box: [0, 5, 52, 45], still: 44 },
      'notification': { frames: 32, box: [3, 7, 47, 43], still: 12 },
      'compacting': { frames: 56, box: [2, 14, 46, 36], still: 20 },
      'sleeping': { frames: 64, box: [2, 2, 44, 48], still: 10 },
      'waking': { frames: 30, box: [8, 4, 44, 46], still: 29 },
      'poke-left': { frames: 40, box: [1, 16, 50, 34], still: 0 },
      'poke-right': { frames: 40, box: [8, 16, 44, 34], still: 0 },
      'tickle': { frames: 48, box: [9, 17, 43, 33], still: 0 },
      'drag': { frames: 24, box: [10, 4, 41, 46], still: 0 }
    }
  }

  // whalegirl 的 22 条单行长条：69×66 一格，每帧时长各不相同（她的节奏）。
  var WHALEGIRL = {
    name: 'whalegirl',
    frameMs: 100,
    extras: ['idle-look', 'idle-spout'],
    sheets: {
      'idle': {
        frames: 21, box: [0, 0, 69, 66], still: 0, columns: 21,
        durs: [700, 280, 280, 240, 360, 60, 90, 60, 650, 280, 280, 240, 420, 60, 80, 60, 140, 60, 80, 60, 800]
      },
      'idle-look': {
        frames: 13, box: [0, 0, 69, 66], still: 0, columns: 13,
        durs: [500, 420, 70, 80, 70, 380, 420, 110, 420, 140, 140, 140, 400]
      },
      'idle-spout': {
        frames: 11, box: [0, 0, 69, 66], still: 0, columns: 11,
        durs: [450, 260, 110, 110, 130, 150, 170, 170, 170, 350, 400]
      },
      'thinking': {
        frames: 17, box: [0, 0, 69, 66], still: 0, columns: 17,
        durs: [220, 220, 260, 260, 260, 300, 170, 170, 170, 170, 170, 170, 90, 110, 200, 200, 260]
      },
      'typing': {
        frames: 14, box: [0, 0, 69, 66], still: 0, columns: 14,
        durs: [150, 170, 150, 170, 150, 170, 210, 150, 170, 150, 170, 150, 170, 210]
      },
      'music': {
        frames: 8, box: [0, 0, 69, 66], still: 0, columns: 8,
        durs: [150, 150, 150, 150, 150, 150, 150, 150]
      },
      'conducting': {
        frames: 12, box: [0, 0, 69, 66], still: 0, columns: 12,
        durs: [150, 150, 150, 150, 150, 150, 150, 150, 150, 150, 150, 150]
      },
      'building': {
        frames: 24, box: [0, 0, 69, 66], still: 0, columns: 24,
        durs: [130, 100, 80, 90, 100, 120, 90, 130, 130, 100, 80, 90, 100, 120, 90, 130,
          130, 100, 80, 90, 100, 120, 90, 130]
      },
      'error': {
        frames: 10, box: [0, 0, 69, 66], still: 0, columns: 10,
        durs: [90, 80, 80, 80, 90, 200, 200, 160, 200, 300]
      },
      'happy': {
        frames: 11, box: [0, 0, 69, 66], still: 0, columns: 11,
        durs: [200, 90, 90, 100, 100, 100, 100, 110, 110, 120, 400]
      },
      'notification': {
        frames: 8, box: [0, 0, 69, 66], still: 0, columns: 8,
        durs: [110, 110, 110, 110, 110, 110, 110, 110]
      },
      'compacting': {
        frames: 10, box: [0, 0, 69, 66], still: 0, columns: 10,
        durs: [300, 130, 130, 130, 130, 200, 100, 160, 220, 240]
      },
      'carrying': {
        frames: 8, box: [0, 0, 69, 66], still: 0, columns: 8,
        durs: [140, 140, 140, 140, 140, 140, 140, 140]
      },
      'sleeping': {
        frames: 6, box: [0, 0, 69, 66], still: 0, columns: 6,
        durs: [330, 330, 330, 330, 330, 330]
      },
      'waking': {
        frames: 11, box: [0, 0, 69, 66], still: 0, columns: 11,
        durs: [420, 110, 120, 100, 100, 110, 200, 70, 80, 70, 500]
      },
      'poke-left': {
        frames: 11, box: [0, 0, 69, 66], still: 0, columns: 11,
        durs: [300, 110, 90, 90, 200, 140, 140, 240, 200, 200, 400]
      },
      'poke-right': {
        frames: 11, box: [0, 0, 69, 66], still: 0, columns: 11,
        durs: [300, 110, 90, 90, 200, 140, 140, 240, 200, 200, 400]
      },
      'tickle': {
        frames: 14, box: [0, 0, 69, 66], still: 0, columns: 14,
        durs: [90, 90, 90, 90, 90, 90, 90, 90, 90, 90, 90, 90, 200, 400]
      },
      'drag': {
        frames: 10, box: [0, 0, 69, 66], still: 0, columns: 10,
        durs: [90, 90, 90, 90, 90, 90, 90, 90, 90, 90]
      },
      'swim': {
        frames: 8, box: [0, 0, 69, 66], still: 0, columns: 8,
        durs: [150, 150, 150, 150, 150, 150, 150, 150]
      },
      'smile-hearts': {
        frames: 16, box: [0, 0, 69, 66], still: 0, columns: 16,
        durs: [100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100]
      },
      'thumbs-up': {
        frames: 14, box: [0, 0, 69, 66], still: 0, columns: 14,
        durs: [160, 120, 90, 80, 80, 100, 110, 110, 90, 110, 320, 100, 100, 400]
      }
    }
  }

  var CHARACTERS = { crab: CRAB, deepy: DEEPY, whalegirl: WHALEGIRL }
  var PETS = ['crab', 'deepy', 'whalegirl']

  /* ── 状态机的表（mascot-stage.ts / mascot-signals.ts）─────────────────── */

  /** 一个状态刚上台时，同优先级或更低的状态在这么久之内抢不走它。 */
  var MIN_SHOW_MS = 1000
  /** 安静这么久就睡着。 */
  var SLEEP_AFTER_MS = 60000
  /** 两次空闲小花样之间的间隔下限与随机跨度。 */
  var EXTRA_MIN_MS = 20000
  var EXTRA_SPAN_MS = 20000
  /** 伸手逗它（点击/戳）的优先级，压过一切状态。 */
  var REACTION_PRIORITY = 10
  /** 一次工作收尾的“瞬间”：按住动画演两轮再让位（Clawd 的 auto-return）。 */
  var MOMENTS = {
    error: { state: 'error', animation: 'error', priority: 8, holdMs: 4800 },
    attention: { state: 'attention', animation: 'happy', priority: 5, holdMs: 5200 }
  }
  /** 应用侧 setState(name) 的优先级，与 mascot-signals.ts 的状态表一致。 */
  var LEVEL_PRIORITY = {
    idle: 1, sleeping: 1,
    thinking: 2,
    typing: 3, music: 3, building: 3,
    conducting: 4, carrying: 4, swim: 4,
    happy: 5, 'smile-hearts': 5, 'thumbs-up': 5,
    compacting: 6,
    notification: 7,
    error: 8
  }
  /** 这些名字是被动反应，不是“状态”：setState 时按各自的方式播一次/一直播。 */
  var REACTION_MODE = { 'poke-left': 'once', 'poke-right': 'once', 'tickle': 'once', 'drag': 'loop' }

  /** 连点多近算同一次“挠痒痒”。 */
  var TICKLE_GAP_MS = 450
  var TICKLE_CLICKS = 4
  /** 按住拖动多远才算“拎起来”。 */
  var LIFT_PX = 4

  /* ── 启动期的一次性准备 ─────────────────────────────────────────────── */

  /** 本脚本自己的地址：默认用它所在的目录当静态资源前缀（static 选项可覆盖）。 */
  var scriptUrl = null
  if (typeof document !== 'undefined' && document !== null) {
    var running = document.currentScript
    if (running !== null && running !== undefined && running.src) {
      scriptUrl = running.src
    } else if (typeof document.getElementsByTagName === 'function') {
      var tags = document.getElementsByTagName('script')
      for (var i = 0; i < tags.length; i++) {
        if (/mascot\.js(\?|#|$)/.test(tags[i].src || '')) {
          scriptUrl = tags[i].src
          break
        }
      }
    }
  }

  /** 把相对地址按文档基址补全，失败就原样返回。 */
  function absoluteUrl(url) {
    if (typeof URL === 'function' && typeof document !== 'undefined' && document !== null && document.baseURI) {
      try {
        return new URL(url, document.baseURI).href
      } catch (error) {
        return url
      }
    }
    return url
  }

  /** 地址所在的目录（去掉文件名与查询串）。 */
  function directoryOf(url) {
    return url.replace(/[?#].*$/, '').replace(/[^/]*$/, '')
  }

  /** 一张 sheet 派生出来的东西：每行帧数、行数、每帧起始时刻、整轮时长。 */
  function prepareSheet(sheet, frameMs) {
    if (sheet.columns === undefined) sheet.columns = 8
    sheet.rows = Math.ceil(sheet.frames / sheet.columns)
    sheet.frameStarts = []
    var at = 0
    for (var frame = 0; frame < sheet.frames; frame++) {
      sheet.frameStarts.push(at)
      at += sheet.durs === undefined ? frameMs : sheet.durs[frame]
    }
    sheet.durationMs = at
    return sheet
  }

  for (var readyPet in CHARACTERS) {
    if (!Object.prototype.hasOwnProperty.call(CHARACTERS, readyPet)) continue
    var readyCharacter = CHARACTERS[readyPet]
    readyCharacter.loaded = {}
    for (var readyKey in readyCharacter.sheets) {
      if (Object.prototype.hasOwnProperty.call(readyCharacter.sheets, readyKey)) {
        prepareSheet(readyCharacter.sheets[readyKey], readyCharacter.frameMs)
      }
    }
  }

  /** 动画在 elapsed 毫秒时该显示第几帧；循环的自动绕回。 */
  function frameAt(sheet, elapsed, mode) {
    var at = mode === 'loop' ? elapsed % sheet.durationMs : Math.min(elapsed, sheet.durationMs)
    var starts = sheet.frameStarts
    for (var frame = starts.length - 1; frame >= 0; frame--) {
      if (at >= starts[frame]) return frame
    }
    return 0
  }

  /**
   * 距离下一帧还有多少毫秒；已经停在自己的最后一帧（一次性动画播完）时返回 null。
   * 帧序号是从时间算出来的，不靠累加，所以标签页被节流也不会走形。
   */
  function nextFrameDelay(sheet, elapsed, mode) {
    var position = mode === 'loop' ? elapsed % sheet.durationMs : Math.min(elapsed, sheet.durationMs)
    var index = frameAt(sheet, elapsed, mode)
    if (index + 1 < sheet.frames) return sheet.frameStarts[index + 1] - position
    if (mode === 'once') return null
    return sheet.durationMs - position
  }

  /* ── 一只宠物 ─────────────────────────────────────────────────────────── */

  /**
   * 在 host 里放一只宠物。
   * @param {Element} host 精灵会被 append 进这个元素。
   * @param {{pet?: string, static?: string, reducedMotion?: boolean}} [options]
   */
  function create(host, options) {
    if (host === null || host === undefined || typeof host.appendChild !== 'function') {
      throw new TypeError('LuoJiaMascot.create(host, options): host 必须是一个可 append 的元素')
    }
    options = options || {}

    /** 角色和它的图纸表；setPet 会整体换掉。 */
    var character = Object.prototype.hasOwnProperty.call(CHARACTERS, options.pet) ? CHARACTERS[options.pet] : CRAB
    var petName = character.name

    /** sheet 的地址前缀：显式 static，否则本脚本所在目录。 */
    var base = ''
    if (typeof options.static === 'string' && options.static !== '') {
      base = options.static.charAt(options.static.length - 1) === '/' ? options.static : options.static + '/'
    } else if (scriptUrl !== null) {
      base = directoryOf(absoluteUrl(scriptUrl))
    }

    /** 强制静帧（options.reducedMotion === true 时不看系统设置）。 */
    var forcedStill = options.reducedMotion === true
    var motionQuery = null
    var onMotionChange = null

    var paused = false
    var destroyed = false
    /** 暂停时动画演到哪儿了，恢复时把起点挪回去，接着演。 */
    var pausedElapsed = 0
    var frameTimer = null
    /** 已经画在 sprite 上的帧，避免无谓的 style 赋值。 */
    var drawnKey = null
    var drawnFrame = -1

    var root = null
    var sprite = null
    var hit = null

    /** “舞台”上正在发生的一切（mascot-stage.ts 的 MascotStage）。 */
    var level = { state: 'idle', animation: 'idle', priority: 1 }
    var moment = null
    var queued = null
    var reaction = null
    var extra = null
    var waking = false
    var asleep = false
    var quietSince = time()
    var nextExtraAt = 0
    /** 屏幕上的动画：{ key, mode, priority, start, done }。 */
    var current = null
    /** 一次按压：{ id, x, y, lifted }。 */
    var press = null
    var clicks = []

    /** 玩家对象，先建好，热回调里要用。 */
    var player = {
      setState: setState,
      setPet: setPet,
      destroy: destroy,
      pause: pause,
      resume: resume,
      /** 点在宠物身上时调用（参数是那次 pointerup 事件）。 */
      onPoke: null
    }
    Object.defineProperty(player, 'pet', {
      enumerable: true,
      get: function () { return petName }
    })

    function time() {
      return Date.now()
    }

    function sheets() {
      return character.sheets
    }

    /** 这只宠物有没有这支动画（不能用 `in`：'toString' 之类会被误认）。 */
    function hasSheet(key) {
      return Object.prototype.hasOwnProperty.call(character.sheets, key)
    }

    /* ── 图纸的加载 ──────────────────────────────────────────────────── */

    function sheetUrl(key) {
      return base + 'pets/' + petName + '/' + key + '.png'
    }

    /**
     * 这张 sheet 能播了吗？第一次问就顺手开始加载（同主题的懒加载：deepy 的
     * sheet 单张能到 2000×1500，不值得开局全下）。
     */
    function sheetReady(key) {
      var loaded = character.loaded
      if (loaded[key] === 'ready') return true
      if (loaded[key] !== undefined) return false
      loaded[key] = 'loading'
      var image = new global.Image()
      image.onload = function () { settleSheet(key, true) }
      image.onerror = function () { settleSheet(key, false) }
      image.src = sheetUrl(key)
      return false
    }

    function sheetFailed(key) {
      return character.loaded[key] === 'failed'
    }

    function settleSheet(key, ok) {
      var loaded = character.loaded
      if (loaded[key] !== 'loading') return
      loaded[key] = ok ? 'ready' : 'failed'
      if (!ok && global.console && global.console.warn) {
        global.console.warn('[luojia-mascot] ' + petName + ' 的 "' + key + '" sheet 没加载出来：' + sheetUrl(key))
      }
      step()
    }

    /* ── 画帧 ────────────────────────────────────────────────────────── */

    /** 换动画时定好取景框与整张 sheet 的缩放，逐帧只改 background-position。 */
    function paintSheet(key) {
      var sheet = sheets()[key]
      var style = sprite.style
      style.left = (sheet.box[0] * CELL_PX) + 'px'
      style.top = (sheet.box[1] * CELL_PX) + 'px'
      style.width = (sheet.box[2] * CELL_PX) + 'px'
      style.height = (sheet.box[3] * CELL_PX) + 'px'
      style.backgroundImage = 'url("' + sheetUrl(key) + '")'
      style.backgroundSize = (sheet.columns * sheet.box[2] * CELL_PX) + 'px ' +
        (sheet.rows * sheet.box[3] * CELL_PX) + 'px'
      drawnKey = key
      drawnFrame = -1
    }

    /** 把一帧挪进取景框：第 i 帧在 sheet 的第 i%columns 列、floor(i/columns) 行。 */
    function drawFrame(key, frame) {
      if (drawnKey !== key) paintSheet(key)
      if (drawnFrame === frame) return
      var sheet = sheets()[key]
      var column = frame % sheet.columns
      var row = (frame - column) / sheet.columns
      sprite.style.backgroundPosition = (-column * sheet.box[2] * CELL_PX) + 'px ' +
        (-row * sheet.box[3] * CELL_PX) + 'px'
      drawnFrame = frame
    }

    /** 现在该画哪一帧：减少动态时固定 still，否则按动画的时钟算。 */
    function paint(at) {
      if (current === null) return
      var sheet = sheets()[current.key]
      if (reduced()) {
        drawFrame(current.key, sheet.still)
        return
      }
      drawFrame(current.key, frameAt(sheet, at - current.start, current.mode))
    }

    /* ── 偏好与可见性 ────────────────────────────────────────────────── */

    function reduced() {
      if (forcedStill) return true
      return motionQuery !== null && motionQuery.matches === true
    }

    /** 只有不静、不暂停、页面可见时才起空闲小花样（同主题的 extrasAllowed）。 */
    function extrasAllowed() {
      if (reduced() || paused) return false
      if (typeof document !== 'undefined' && document !== null && document.hidden === true) return false
      return true
    }

    /* ── 状态机（mascot-stage.ts 的移植）─────────────────────────────── */

    function startMoment(name, at) {
      var next = MOMENTS[name]
      moment = { state: next.state, animation: next.animation, priority: next.priority, until: at + next.holdMs }
    }

    /**
     * 一个“瞬间”发生了：比屏幕上的那个大（或同级）就地接管，小的排队等它结束
     * ——工具刚失败完，等它抖完再庆祝。
     * @returns {boolean} 是否立刻上台。
     */
    function takeMoment(name, at) {
      if (moment !== null && at < moment.until && moment.priority > MOMENTS[name].priority) {
        queued = name
        return false
      }
      startMoment(name, at)
      return true
    }

    /** 现在该演什么（decideStage）。 */
    function decide(at) {
      if (moment !== null && at >= moment.until) {
        moment = null
        if (queued !== null) startMoment(queued, at)
        queued = null
      }
      if (reaction !== null) return { key: reaction.key, mode: reaction.mode, priority: REACTION_PRIORITY }
      var held = moment
      var pick = held !== null && held.priority >= level.priority ? held : level
      if (pick.state !== 'idle') {
        asleep = false
        waking = false
        extra = null
        nextExtraAt = 0
        // 屏幕上有活儿就不算“安静”：睡意从那件事结束才开始计。
        quietSince = at
        return { key: pick.animation, mode: 'loop', priority: pick.priority }
      }
      if (!asleep && at - quietSince >= SLEEP_AFTER_MS) {
        asleep = true
        extra = null
      }
      if (asleep) return { key: 'sleeping', mode: 'loop', priority: 1 }
      if (waking) return { key: 'waking', mode: 'once', priority: 1 }
      if (extra === null && extrasAllowed()) {
        if (nextExtraAt === 0) nextExtraAt = at + EXTRA_MIN_MS + Math.random() * EXTRA_SPAN_MS
        else if (at >= nextExtraAt) extra = character.extras[Math.floor(Math.random() * character.extras.length)]
      }
      if (extra !== null) return { key: extra, mode: 'once', priority: 1 }
      return { key: 'idle', mode: 'loop', priority: 1 }
    }

    /** 一次性动画播完了：放它走的人各自收尾（finishStage）。 */
    function finish(key, at) {
      // 刚按下还没演出来的新反应，不该被上一支曲子的收尾清掉。
      if (reaction !== null && reaction.key === key && !reaction.fresh) reaction = null
      if (extra === key) {
        extra = null
        nextExtraAt = at + EXTRA_MIN_MS + Math.random() * EXTRA_SPAN_MS
      }
      if (key === 'waking') waking = false
    }

    /** 屏幕上的动画现在能不能让位给 next（switchSettles）。 */
    function settles(next, at) {
      return current === null || current.mode !== 'loop' || current.priority === REACTION_PRIORITY ||
        next.priority > current.priority || at - current.start >= MIN_SHOW_MS
    }

    /**
     * 下一个“按时间会翻转”的时刻（nextDecisionAt）：瞬间的按住到期、一次性动画
     * 的兜底截止、安静到睡着的那一分钟、下一次空闲小花样。
     */
    function nextDecisionAt(at) {
      var next = Infinity
      if (moment !== null) next = Math.min(next, moment.until)
      if (current !== null && current.mode === 'once' && !current.done) {
        next = Math.min(next, current.start + sheets()[current.key].durationMs)
      }
      if (!asleep && level.state === 'idle') next = Math.min(next, quietSince + SLEEP_AFTER_MS)
      if (extra === null && nextExtraAt > at) next = Math.min(next, nextExtraAt)
      return next
    }

    /* ── 计时器：只有一个，醒来时把该做的事都做一遍 ──────────────────── */

    function clearTimer() {
      if (frameTimer !== null) {
        global.clearTimeout(frameTimer)
        frameTimer = null
      }
    }

    /** 把定时器上到“下一帧”和“下一个状态截止”里更早的那个。 */
    function arm() {
      clearTimer()
      if (destroyed || paused || reduced() || root === null) return
      var at = time()
      var due = Infinity
      if (current !== null) {
        var sheet = sheets()[current.key]
        var delay = nextFrameDelay(sheet, at - current.start, current.mode)
        if (delay !== null) due = Math.min(due, at + delay)
      }
      var decision = nextDecisionAt(at)
      if (decision !== Infinity) due = Math.min(due, decision)
      if (due === Infinity) return
      frameTimer = global.setTimeout(onTimer, Math.max(due - at, 0))
    }

    function onTimer() {
      frameTimer = null
      if (destroyed) return
      step()
    }

    /* ── 一步：结算、决定、上台、画帧、上表 ──────────────────────────── */

    function step() {
      if (destroyed || root === null) return
      var at = time()
      // 一次性动画演完一轮就放手；定时器被节流时这里是兜底。
      if (current !== null && current.mode === 'once' && !current.done) {
        var sheet = sheets()[current.key]
        if (at - current.start >= sheet.durationMs) {
          current.done = true
          finish(current.key, at)
        }
      }
      var next = decide(at)
      var switching = current === null || next.key !== current.key || (reaction !== null && reaction.fresh)
      if (switching && settles(next, at)) {
        if (sheetReady(next.key)) {
          show(next, at)
        } else if (next.mode === 'once' && sheetFailed(next.key)) {
          // sheet 永远来不了：一次性动画就当它演过，别让它永远等着。
          if (reaction !== null) reaction.fresh = false
          finish(next.key, at)
        }
      }
      paint(at)
      arm()
    }

    /** 把一支动画放上台：换取景框、记下起点、露出宠物。 */
    function show(next, at) {
      current = { key: next.key, mode: next.mode, priority: next.priority, start: at, done: false }
      if (reaction !== null && reaction.key === next.key) reaction.fresh = false
      paintSheet(next.key)
      // 台上有哪支动画，宿主的 CSS/调试都能直接看到（同主题的 data-animation）。
      if (root.getAttribute('data-animation') !== next.key) root.setAttribute('data-animation', next.key)
      if (!root.hasAttribute('data-ready')) root.setAttribute('data-ready', '')
      paint(at)
    }

    /** 内部反应：总是从第一帧开始演（fresh，直到它真的上台）。 */
    function react(key, mode) {
      if (!hasSheet(key)) return
      reaction = { key: key, mode: mode, fresh: true }
      step()
    }

    /* ── 外部接口 ────────────────────────────────────────────────────── */

    /**
     * 切换动画（也就是状态）。
     *   - 状态名（idle / thinking / typing / music / building / conducting /
     *     compacting / notification / sleeping …）一直演到下次调用；
     *   - 'error' / 'happy' 是主题里的“瞬间”，按住 4.8s / 5.2s 后回到原状态；
     *   - poke-left / poke-right / tickle / drag 是被动反应（前三者一次，
     *     drag 循环到下一次调用）；
     *   - 空闲小花样（idle-look 等）插入一次后自动回到 idle；
     *   - 不认识的动画名回落 'idle'，不抛错。
     */
    function setState(name) {
      if (destroyed) return
      var key = typeof name === 'string' && hasSheet(name) ? name : 'idle'
      var at = time()
      if (key === 'error' || key === 'happy') {
        takeMoment(key === 'error' ? 'error' : 'attention', at)
      } else if (REACTION_MODE[key] !== undefined) {
        react(key, REACTION_MODE[key])
        return
      } else if (key === 'waking') {
        asleep = false
        waking = true
      } else if (character.extras.indexOf(key) !== -1) {
        extra = key
      } else {
        level = { state: key, animation: key, priority: LEVEL_PRIORITY[key] || 1 }
      }
      step()
    }

    /** 原地换角色：同一块地儿、同一套状态，换张皮。 */
    function setPet(name) {
      if (destroyed || name === petName) return
      if (!Object.prototype.hasOwnProperty.call(CHARACTERS, name)) {
        if (global.console && global.console.warn) {
          global.console.warn('[luojia-mascot] 不认识的宠物 "' + name + '"，继续用 ' + petName)
        }
        return
      }
      clearTimer()
      character = CHARACTERS[name]
      petName = character.name
      // 上一只的动画、反应、小花样都作废；状态本身留着。
      current = null
      reaction = null
      extra = null
      press = null
      clicks = []
      drawnKey = null
      drawnFrame = -1
      root.setAttribute('data-pet', petName)
      sprite.style.backgroundImage = 'none'
      step()
    }

    function pause() {
      if (destroyed || paused) return
      paused = true
      if (current !== null) pausedElapsed = time() - current.start
      clearTimer()
    }

    function resume() {
      if (destroyed || !paused) return
      paused = false
      if (current !== null) current.start = time() - pausedElapsed
      step()
    }

    function destroy() {
      if (destroyed) return
      destroyed = true
      clearTimer()
      if (motionQuery !== null && onMotionChange !== null) {
        if (typeof motionQuery.removeEventListener === 'function') {
          motionQuery.removeEventListener('change', onMotionChange)
        } else if (typeof motionQuery.removeListener === 'function') {
          motionQuery.removeListener(onMotionChange)
        }
      }
      motionQuery = null
      onMotionChange = null
      detachPointer()
      if (root !== null && root.parentNode !== null) root.parentNode.removeChild(root)
      root = null
      sprite = null
      hit = null
    }

    /* ── 指针：点一下戳它，连点四下挠痒，按住拖算拎起来（mascot-player.ts）── */

    var pointerAttached = false
    var pointerMode = typeof global.PointerEvent === 'function'

    function attachPointer() {
      if (pointerAttached) return
      pointerAttached = true
      if (pointerMode) {
        hit.addEventListener('pointerdown', onPressStart)
        hit.addEventListener('pointermove', onPressMove)
        hit.addEventListener('pointerup', onPressEnd)
        hit.addEventListener('pointercancel', onPressCancel)
        hit.addEventListener('click', onClick)
      } else {
        // 没有 Pointer Events：只保住“点一下 = 戳一下”。
        hit.addEventListener('click', onClick)
      }
    }

    function detachPointer() {
      if (!pointerAttached || hit === null) return
      pointerAttached = false
      if (pointerMode) {
        hit.removeEventListener('pointerdown', onPressStart)
        hit.removeEventListener('pointermove', onPressMove)
        hit.removeEventListener('pointerup', onPressEnd)
        hit.removeEventListener('pointercancel', onPressCancel)
      }
      hit.removeEventListener('click', onClick)
    }

    /** 点在宠物身上的点击不要冒泡到宿主的卡片/按钮上去。 */
    function onClick(event) {
      if (typeof event.stopPropagation === 'function') event.stopPropagation()
      if (!pointerMode) poke(event)
    }

    /** 有人碰它就算“有人在场”：睡意清零，睡着的话醒来（同主题的 onActivity）。 */
    function activity() {
      quietSince = time()
      if (!asleep) return
      asleep = false
      waking = !reduced()
    }

    function onPressStart(event) {
      if (event.button !== undefined && event.button !== 0) return
      activity()
      press = { id: event.pointerId, x: event.clientX, y: event.clientY, lifted: false }
      if (typeof hit.setPointerCapture === 'function') {
        try {
          hit.setPointerCapture(event.pointerId)
        } catch (error) {
          /* 某些环境不允许捕获：不影响后面的 poke。 */
        }
      }
    }

    function onPressMove(event) {
      if (press === null || press.lifted || event.pointerId !== press.id) return
      var dx = event.clientX - press.x
      var dy = event.clientY - press.y
      if (Math.sqrt(dx * dx + dy * dy) < LIFT_PX) return
      press.lifted = true
      clicks = []
      react('drag', 'loop')
    }

    /** 追踪中的那次按压结束了；@returns 是否“拎起来过”，不是这次按压则 null。 */
    function endPress(event) {
      if (press === null || event.pointerId !== press.id) return null
      var lifted = press.lifted
      press = null
      if (lifted) {
        reaction = null
        step()
      }
      return lifted
    }

    function onPressEnd(event) {
      if (endPress(event) !== false) return
      poke(event)
    }

    function onPressCancel(event) {
      endPress(event)
    }

    /** 没被拎起来就松手 = 戳一下：按落在热区左右哪半边选 poke-left / poke-right。 */
    function poke(event) {
      if (destroyed) return
      var at = time()
      if (clicks.length > 0 && at - clicks[clicks.length - 1] > TICKLE_GAP_MS) clicks = []
      clicks.push(at)
      if (typeof player.onPoke === 'function') player.onPoke(event)
      if (clicks.length >= TICKLE_CLICKS) {
        clicks = []
        react('tickle', 'once')
        return
      }
      var box = hit.getBoundingClientRect()
      var left = typeof box.left === 'number' ? box.left : 0
      var width = typeof box.width === 'number' ? box.width : 0
      var x = typeof event.clientX === 'number' ? event.clientX : left
      react(x < left + width / 2 ? 'poke-left' : 'poke-right', 'once')
    }

    /* ── 组装 ────────────────────────────────────────────────────────── */

    root = global.document.createElement('span')
    root.className = 'mascot-layer'
    root.setAttribute('aria-hidden', 'true')
    root.setAttribute('data-pet', petName)

    sprite = global.document.createElement('span')
    sprite.className = 'mascot-sprite'
    root.appendChild(sprite)

    hit = global.document.createElement('span')
    hit.className = 'mascot-hit'
    hit.setAttribute('aria-hidden', 'true')
    root.appendChild(hit)

    if (typeof global.matchMedia === 'function') {
      motionQuery = global.matchMedia('(prefers-reduced-motion: reduce)')
      onMotionChange = function () {
        // 偏好翻转时让当前动画从头来，免得用冻结期间攒下的时间跳帧。
        if (current !== null) current.start = time()
        step()
      }
      if (motionQuery !== null && motionQuery !== undefined) {
        if (typeof motionQuery.addEventListener === 'function') {
          motionQuery.addEventListener('change', onMotionChange)
        } else if (typeof motionQuery.addListener === 'function') {
          motionQuery.addListener(onMotionChange)
        }
      }
    }

    attachPointer()
    host.appendChild(root)
    step()

    return player
  }

  global.LuoJiaMascot = {
    PETS: PETS,
    create: create
  }
})(typeof window !== 'undefined' ? window : this)
