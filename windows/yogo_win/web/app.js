/* YOGO 75 PRO — Windows web console.
 * Zero-dependency, offline-friendly single page controller.
 * Talks only to the same-origin local hub (http://127.0.0.1:17575/).
 * All DOM is built with createElement/textContent; innerHTML is used only by the
 * icon() helper for trusted, constant SVG icon markup defined in this file.
 */
(function () {
  'use strict';

  /* ============================================================
   * 1. Built-in catalog: names (zh/en) and 6x6 masks
   * ============================================================ */

  const TABS = ['overview', 'lighting', 'sources', 'keys', 'setup'];
  const STATE_IDS = ['thinking', 'running', 'confirm', 'error', 'success', 'idle'];

  const STATES = [
    { id: 'thinking', zh: '思考', en: 'Thinking' },
    { id: 'running', zh: '运行', en: 'Running' },
    { id: 'confirm', zh: '待确认', en: 'Confirm' },
    { id: 'error', zh: '报错', en: 'Error' },
    { id: 'success', zh: '完成', en: 'Success' },
    { id: 'idle', zh: '空闲', en: 'Idle' }
  ];

  const EFFECTS = [
    { id: 'ai_gemini_star', zh: 'Gemini 星芒', en: 'Gemini Star' },
    { id: 'ai_openai_knot', zh: 'ChatGPT 花结', en: 'ChatGPT Knot' },
    { id: 'ai_claude_sun', zh: 'Claude 暖阳', en: 'Claude Sunburst' },
    { id: 'ai_deepseek_whale', zh: 'DeepSeek 蓝鲸', en: 'DeepSeek Whale' },
    { id: 'ai_codex_code', zh: 'Codex 代码', en: 'Codex </>' },
    { id: 'ai_antigravity_a', zh: 'Antigravity A', en: 'Antigravity Lift' },
    { id: 'ai_kimi_moon', zh: 'Kimi 新月', en: 'Kimi Moon' },
    { id: 'ai_grok_slash', zh: 'Grok 斜环', en: 'Grok Slash' },
    { id: 'ai_perplexity_prism', zh: 'Perplexity 棱镜', en: 'Perplexity Prism' },
    { id: 'ai_doubao_pulse', zh: '豆包气泡', en: 'Doubao Pulse' },
    { id: 'thinking_wave', zh: '思考脑波', en: 'Thinking Wave' },
    { id: 'orbit_dots', zh: '双星轨道', en: 'Dual Orbit' },
    { id: 'spinner_ring', zh: '极光加载环', en: 'Aurora Spinner' },
    { id: 'question_pulse', zh: '问号脉冲 ?', en: 'Question Pulse' },
    { id: 'cross_flash', zh: '红叉警示 ×', en: 'Cross Flash' },
    { id: 'check_pulse', zh: '对勾呼吸 ✓', en: 'Check Pulse' },
    { id: 'solid_breath', zh: '柔光呼吸', en: 'Soft Breath' },
    { id: 'matrix_rain', zh: '黑客矩阵雨', en: 'Matrix Rain' },
    { id: 'audio_eq', zh: 'AI 语音律动', en: 'Voice EQ' },
    { id: 'radar_sweep', zh: '雷达扫描波', en: 'Radar Sweep' }
  ];

  const CATEGORIES = [
    { id: 'all', zh: '全部 40', en: 'All 40' },
    { id: 'ai', zh: 'AI Logo 12', en: 'AI Logo 12' },
    { id: 'tech', zh: '科技图标 8', en: 'Tech icons 8' },
    { id: 'pixel', zh: '像素趣玩 10', en: 'Pixel fun 10' },
    { id: 'mood', zh: '心情自然 10', en: 'Mood & nature 10' }
  ];

  const STATICS = [
    { id: 'logo_gemini', zh: 'Gemini 星芒', en: 'Gemini Star', cat: 'ai' },
    { id: 'logo_openai', zh: 'ChatGPT 花结', en: 'ChatGPT Knot', cat: 'ai' },
    { id: 'logo_claude', zh: 'Claude 太阳', en: 'Claude Sun', cat: 'ai' },
    { id: 'logo_deepseek', zh: 'DeepSeek 蓝鲸', en: 'DeepSeek Whale', cat: 'ai' },
    { id: 'logo_codex', zh: 'Codex <>', en: 'Codex Brackets', cat: 'ai' },
    { id: 'logo_antigravity', zh: 'Antigravity A', en: 'Antigravity A', cat: 'ai' },
    { id: 'logo_kimi', zh: 'Kimi 新月', en: 'Kimi Crescent', cat: 'ai' },
    { id: 'logo_grok', zh: 'Grok 斜环', en: 'Grok Slash', cat: 'ai' },
    { id: 'logo_perplexity', zh: 'Perplexity 棱镜', en: 'Perplexity Prism', cat: 'ai' },
    { id: 'logo_ai_chip', zh: 'AI 芯片核心', en: 'AI Core Chip', cat: 'ai' },
    { id: 'icon_doubao', zh: '豆包气泡', en: 'Doubao Bubble', cat: 'ai' },
    { id: 'icon_qwen', zh: '通义千问', en: 'Qwen Lotus', cat: 'ai' },
    { id: 'icon_terminal', zh: '终端 >_', en: 'Terminal', cat: 'tech' },
    { id: 'icon_robot', zh: 'AI 机器人', en: 'Robot', cat: 'tech' },
    { id: 'icon_rocket', zh: '火箭升空', en: 'Rocket', cat: 'tech' },
    { id: 'icon_bolt', zh: '闪电算力', en: 'Lightning', cat: 'tech' },
    { id: 'icon_wifi', zh: '无线信号', en: 'Signal', cat: 'tech' },
    { id: 'icon_bug', zh: '调试甲虫', en: 'Debug Bug', cat: 'tech' },
    { id: 'icon_shield', zh: '安全护盾', en: 'Shield', cat: 'tech' },
    { id: 'icon_hourglass', zh: '沙漏计时', en: 'Hourglass', cat: 'tech' },
    { id: 'pixel_heart', zh: '像素爱心', en: 'Heart', cat: 'pixel' },
    { id: 'pixel_smile', zh: '开心笑脸', en: 'Smile', cat: 'pixel' },
    { id: 'pixel_cat', zh: '像素小猫', en: 'Pixel Cat', cat: 'pixel' },
    { id: 'pixel_ghost', zh: '街机幽灵', en: 'Ghost', cat: 'pixel' },
    { id: 'pixel_invader', zh: '像素外星人', en: 'Invader', cat: 'pixel' },
    { id: 'pixel_crown', zh: '王者皇冠', en: 'Crown', cat: 'pixel' },
    { id: 'pixel_diamond', zh: '璀璨钻石', en: 'Diamond', cat: 'pixel' },
    { id: 'pixel_music', zh: '音符律动', en: 'Music Note', cat: 'pixel' },
    { id: 'pixel_sword', zh: '像素光剑', en: 'Sword', cat: 'pixel' },
    { id: 'pixel_gamepad', zh: '游戏手柄', en: 'Gamepad', cat: 'pixel' },
    { id: 'mood_coffee', zh: '续命咖啡', en: 'Coffee', cat: 'mood' },
    { id: 'mood_fire', zh: '能量火焰', en: 'Flame', cat: 'mood' },
    { id: 'mood_sun', zh: '晴空暖阳', en: 'Sunny', cat: 'mood' },
    { id: 'mood_cloud', zh: '云朵漂浮', en: 'Cloud', cat: 'mood' },
    { id: 'mood_rain', zh: '蓝雨滴', en: 'Raindrop', cat: 'mood' },
    { id: 'mood_snow', zh: '雪花结晶', en: 'Snowflake', cat: 'mood' },
    { id: 'mood_leaf', zh: '青翠嫩叶', en: 'Leaf', cat: 'mood' },
    { id: 'mood_flower', zh: '樱花绽放', en: 'Blossom', cat: 'mood' },
    { id: 'mood_paw', zh: '小爪印', en: 'Paw Print', cat: 'mood' },
    { id: 'mood_star', zh: '幸运星', en: 'Lucky Star', cat: 'mood' }
  ];

  // 6x6 glyph masks: '.' blank, '+' dim, '#' mid, 'W' bright. Mirrors the Swift client catalog.
  const STATIC_ROWS = {
    logo_gemini: ['..+...', '..##..', '.#WW#+', '+#WW#.', '..##..', '...+..'],
    logo_openai: ['..##+.', '+#+.##', 'W#..+#', '#+..#W', '##.+#+', '.+##..'],
    logo_claude: ['#.+..#', '.##.#.', '++WW#+', '.#WW++', '..#.##', '#.+..#'],
    logo_deepseek: ['....#+', '.###.#', '#W####', '#####.', '.#++..', '......'],
    logo_codex: ['...+..', '.#.+#.', '#..+.#', '#.+..#', '.#+.#.', '..+...'],
    logo_antigravity: ['..WW..', '..##..', '.#..#.', '.#++#.', '#....#', '#+..+#'],
    logo_kimi: ['..#+..', '.##..W', '##....', '##+...', '+#W..+', '.+###.'],
    logo_grok: ['..##.W', '.#..W#', '#..W.#', '#.W..#', '.W..#.', 'W.##..'],
    logo_perplexity: ['..WW..', '.#++#.', '#+..+#', '#+##+#', '.#++#.', '..WW..'],
    logo_ai_chip: ['..++..', '.####.', '+#WW#+', '+#WW#+', '.####.', '..++..'],
    icon_doubao: ['.####.', '#WW++#', '#+..+#', '#....#', '.####.', '.#+...'],
    icon_qwen: ['..W...', '.#W+#.', '#+WW+#', '#.++.#', '.#++#.', '..##..'],
    icon_terminal: ['W++++#', '#....#', '.#....', '..W...', '.#....', '#..+++'],
    icon_robot: ['..+W..', '.####.', '#W##W#', '+####+', '.#++#.', '.####.'],
    icon_rocket: ['....+#', '...#W#', '..#W+#', '.####.', '+##+..', 'W+....'],
    icon_bolt: ['...+W.', '..+#..', '.+###.', '...##.', '..+#..', '.W....'],
    icon_wifi: ['.####.', '#....#', '.++++.', '+....+', '..WW..', '..WW..'],
    icon_bug: ['.+..+.', '..WW..', '#.##.#', '.#++#.', '##++##', '.####.'],
    icon_shield: ['##WW##', '#++++#', '#+..+#', '.#++#.', '.#WW#.', '..##..'],
    icon_hourglass: ['######', '.#WW#.', '..++..', '..+#..', '.#++#.', '##WW##'],
    pixel_heart: ['.##.##', '#W####', '#W+++#', '.#++#.', '..##..', '...#..'],
    pixel_smile: ['.++++.', '+W##W+', '##..##', '#.##.#', '.#..#.', '..++..'],
    pixel_cat: ['#....#', '##..##', '#++++#', '#W##W#', '.#+W#.', '..##..'],
    pixel_ghost: ['..##..', '.#++#.', '#W##W#', '#++++#', '######', '#.##.#'],
    pixel_invader: ['.+..+.', '#.##.#', '#W##W#', '.####.', '.#..#.', '+....+'],
    pixel_crown: ['W....W', '#.++.#', '##WW##', '.####.', '.#++#.', '.####.'],
    pixel_diamond: ['.####.', '#+WW+#', '##++##', '.#++#.', '..##..', '...+..'],
    pixel_music: ['..#++W', '..#..#', '..#..#', '.##.##', '#W#+W#', '.#..#.'],
    pixel_sword: ['.....W', '....W#', '...W#.', '#.+#..', '.##...', '+..#..'],
    pixel_gamepad: ['......', '.####.', '##++##', '#W+W+#', '###.##', '#....#'],
    mood_coffee: ['.+.W..', '..+...', '#####+', '#WW#.+', '#####+', '.##...'],
    mood_fire: ['...#..', '..##..', '.#+#.#', '#++###', '#+WW+#', '.####.'],
    mood_sun: ['+..+..', '..##.+', '.#WW#.', '+#WW#.', '..##..', '+..+.+'],
    mood_cloud: ['......', '..##..', '.#WW#.', '#W+++#', '#++++#', '.####.'],
    mood_rain: ['...+..', '..+#..', '.+W##.', '#WW###', '#++###', '.####.'],
    mood_snow: ['#.+..#', '.#+.#.', '++WW++', '++WW++', '.#.++.', '#..+.#'],
    mood_leaf: ['...+W#', '..#+##', '.#+###', '#+###.', '#W##..', '+.....'],
    mood_flower: ['.##.#.', '#++###', '.+WW+.', '#+WW+#', '##++##', '.#..#.'],
    mood_paw: ['.W..W.', '.+..+.', '#.##.#', '..++..', '.#++#.', '.####.'],
    mood_star: ['..W...', '..W+..', '##++##', '.#++#.', '.#..#.', '#....#']
  };

  // Lightweight client-side motifs for effect thumbnails / illustrative previews.
  const EFFECT_MASKS = {
    ai_gemini_star: STATIC_ROWS.logo_gemini,
    ai_openai_knot: STATIC_ROWS.logo_openai,
    ai_claude_sun: STATIC_ROWS.logo_claude,
    ai_deepseek_whale: STATIC_ROWS.logo_deepseek,
    ai_codex_code: STATIC_ROWS.logo_codex,
    ai_antigravity_a: STATIC_ROWS.logo_antigravity,
    ai_kimi_moon: STATIC_ROWS.logo_kimi,
    ai_grok_slash: STATIC_ROWS.logo_grok,
    ai_perplexity_prism: STATIC_ROWS.logo_perplexity,
    ai_doubao_pulse: STATIC_ROWS.icon_doubao,
    question_pulse: ['.####.', '#....#', '....#.', '...#..', '......', '...#..'],
    cross_flash: ['#....#', '.#..#.', '..##..', '..##..', '.#..#.', '#....#'],
    check_pulse: ['......', '.....#', '....#.', '#..#..', '.##...', '......'],
    solid_breath: ['..##..', '.####.', '######', '######', '.####.', '..##..']
  };

  const MOTIONS = [
    { id: 'normal', zh: '原速常亮', en: 'Normal' },
    { id: 'breathe', zh: '柔光呼吸', en: 'Breathe' },
    { id: 'pulse', zh: '双拍心跳', en: 'Heartbeat' },
    { id: 'sparkle', zh: '星尘闪烁', en: 'Sparkle' },
    { id: 'wave', zh: '对角扫光', en: 'Diagonal Scan' },
    { id: 'strobe', zh: '双闪警示', en: 'Double Strobe' },
    { id: 'ripple_out', zh: '中心扩散波', en: 'Ripple Out' },
    { id: 'ripple_in', zh: '向心聚能波', en: 'Ripple In' },
    { id: 'sweep_h', zh: '横向流光', en: 'Horizontal Sweep' },
    { id: 'sweep_v', zh: '纵向瀑布', en: 'Vertical Cascade' },
    { id: 'radar', zh: '雷达旋扫', en: 'Radar Fade' },
    { id: 'checker', zh: '棋盘交替', en: 'Checker Pulse' },
    { id: 'scroll_left', zh: '向左滚动', en: 'Scroll Left' },
    { id: 'scroll_up', zh: '向上滚动', en: 'Scroll Up' },
    { id: 'bounce_v', zh: '弹性跳动', en: 'Vertical Bounce' },
    { id: 'shake', zh: '能量微震', en: 'Energy Jitter' },
    { id: 'flicker', zh: '火焰摇曳', en: 'Flame Flicker' },
    { id: 'aurora_tint', zh: '极光变幻', en: 'Aurora Shift' },
    { id: 'curtain_open', zh: '中心帷幕', en: 'Curtain Reveal' },
    { id: 'glitch', zh: '赛博故障', en: 'Cyber Glitch' }
  ];

  const DIRECTIONS = [
    { id: 'forward', zh: '正向', en: 'Forward' },
    { id: 'reverse', zh: '反向', en: 'Reverse' },
    { id: 'pingpong', zh: '往返', en: 'Ping-pong' }
  ];
  const ROTATIONS = [0, 90, 180, 270];

  const KINDS = [
    { id: 'effect', icon: 'sparkles', zh: '动态灯效', en: 'Animated effect', subZh: '20 选 1', subEn: '20 choices' },
    { id: 'static', icon: 'grid', zh: '静态图案', en: 'Static pattern', subZh: '40 选 1', subEn: '40 choices' },
    { id: 'random', icon: 'shuffle', zh: '随机轮换', en: 'Random rotation', subZh: '按池抽取', subEn: 'Pool rotation' },
    { id: 'preset', icon: 'cpu', zh: '板载预设', en: 'Onboard preset', subZh: '固件渲染', subEn: 'Firmware' },
    { id: 'custom', icon: 'image', zh: '自定义像素画', en: 'Custom pixel art', subZh: '6×6 · 1–4 帧', subEn: '6×6 · 1–4 frames' }
  ];

  const COLOR_MODES = [
    { id: 'signature', zh: '招牌多色', en: 'Signature' },
    { id: 'rainbow', zh: '彩虹流光', en: 'Rainbow' },
    { id: 'neon', zh: '赛博霓虹', en: 'Neon' },
    { id: 'custom', zh: '自选双色', en: 'Custom dual-tone' }
  ];

  const RANDOM_POOLS = [
    { id: 'all30', zh: '全部 60 种（动态 + 静态）', en: 'All 60 (dynamic + static)' },
    { id: 'ai_logos', zh: '仅 AI Logo（20 种）', en: 'AI logos only (20)' },
    { id: 'dynamic20', zh: '仅动态灯效（20 种）', en: 'Dynamic effects only (20)' },
    { id: 'static10', zh: '仅静态图案（40 种）', en: 'Static patterns only (40)' }
  ];

  const PRESETS_FALLBACK = [
    { mode: 0, zh: '熄屏', en: 'Display off' },
    { mode: 1, zh: '幽灵', en: 'Ghost' },
    { mode: 2, zh: '扫描', en: 'Scan' },
    { mode: 3, zh: '预设 3', en: 'Preset 3' },
    { mode: 4, zh: '预设 4', en: 'Preset 4' },
    { mode: 5, zh: '终端', en: 'Terminal' },
    { mode: 6, zh: '板载原图', en: 'Original artwork' },
    { mode: 10, zh: '今日心情', en: 'Today’s mood' }
  ];

  const LINKAGE_MODES = [
    { id: 'smart', icon: 'sparkles', labelKey: 'mode.smart', descKey: 'mode.desc.smart' },
    { id: 'desktop_only', icon: 'monitor', labelKey: 'mode.desktop_only', descKey: 'mode.desc.desktop_only' },
    { id: 'web_only', icon: 'globe', labelKey: 'mode.web_only', descKey: 'mode.desc.web_only' },
    { id: 'all_recent', icon: 'clock', labelKey: 'mode.all_recent', descKey: 'mode.desc.all_recent' },
    { id: 'paused', icon: 'pause', labelKey: 'mode.paused', descKey: 'mode.desc.paused' }
  ];

  const DESKTOP_SOURCES = [
    { id: 'antigravity', zh: 'Antigravity 反重力', en: 'Antigravity' },
    { id: 'codex', zh: 'Codex', en: 'Codex' },
    { id: 'claude-code', zh: 'Claude Code', en: 'Claude Code' },
    { id: 'desktop-ai', zh: '通用桌面 AI', en: 'Desktop AI' }
  ];

  const WEB_SOURCES = [
    { id: 'gemini', zh: 'Gemini', en: 'Gemini' },
    { id: 'glic', zh: 'Glic 侧边栏', en: 'Glic sidebar' },
    { id: 'chatgpt', zh: 'ChatGPT', en: 'ChatGPT' },
    { id: 'claude', zh: 'Claude', en: 'Claude' },
    { id: 'deepseek', zh: 'DeepSeek', en: 'DeepSeek' },
    { id: 'kimi', zh: 'Kimi', en: 'Kimi' },
    { id: 'doubao', zh: '豆包', en: 'Doubao' },
    { id: 'perplexity', zh: 'Perplexity', en: 'Perplexity' },
    { id: 'grok', zh: 'Grok', en: 'Grok' },
    { id: 'aistudio', zh: 'AI Studio', en: 'AI Studio' },
    { id: 'qianwen', zh: '通义千问', en: 'Qianwen' },
    { id: 'yuanbao', zh: '腾讯元宝', en: 'Yuanbao' }
  ];

  // Mirrors the Swift client's default styles (the hub catalog can override these).
  const BUILTIN_STYLE_OVERRIDES = {
    thinking: { effect: 'thinking_wave', primaryHex: '#8A5CFF', secondaryHex: '#38BDF8', brightness: 90 },
    running: {},
    confirm: { effect: 'question_pulse', primaryHex: '#FFC800', secondaryHex: '#FF8C00' },
    error: { effect: 'cross_flash', primaryHex: '#FF1E1E', secondaryHex: '#FF6B6B', brightness: 100 },
    success: { kind: 'preset', presetMode: 10, effect: 'check_pulse', primaryHex: '#00E65A', secondaryHex: '#89FFAF', brightness: 90 },
    idle: { kind: 'preset', presetMode: 6, effect: 'solid_breath', brightness: 90 }
  };

  const ICON_PATHS = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    sparkles: '<path d="M11 3l1.7 4.8L17.5 9.5l-4.8 1.7L11 16l-1.7-4.8L4.5 9.5l4.8-1.7L11 3z"/><path d="M18.5 14l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z"/>',
    antenna: '<circle cx="12" cy="12" r="2"/><path d="M7.8 7.8a6 6 0 000 8.4M16.2 7.8a6 6 0 010 8.4M4.9 4.9a10 10 0 000 14.2M19.1 4.9a10 10 0 010 14.2"/>',
    keyboard: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>',
    book: '<path d="M4 19.5A2.5 2.5 0 016.5 17H20V4H6.5A2.5 2.5 0 004 6.5v13z"/><path d="M4 19.5A2.5 2.5 0 006.5 22H20v-5"/>',
    refresh: '<path d="M21 12a9 9 0 11-2.6-6.4M21 3v6h-6"/>',
    save: '<path d="M19 21H5a2 2 0 01-2-2V5a2 2 0 012-2h11l5 5v11a2 2 0 01-2 2z"/><path d="M7 3v6h8V3M7 21v-7h10v7"/>',
    play: '<path d="M7 4l13 8-13 8V4z" fill="currentColor" stroke="none"/>',
    shuffle: '<path d="M16 3h5v5M4 20L21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/>',
    undo: '<path d="M3 7v6h6"/><path d="M3.5 13a9 9 0 102.1-9.4L3 7"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 012-2h10"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    alert: '<path d="M10.3 3.9L2.2 18a2 2 0 001.7 3h16.2a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/><path d="M12 9v5M12 17.5h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
    x: '<path d="M18 6L6 18M6 6l12 12"/>',
    folder: '<path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z"/>',
    monitor: '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    power: '<path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1011.4 0"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    palette: '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1.2"/><circle cx="12" cy="7.5" r="1.2"/><circle cx="16" cy="10" r="1.2"/><circle cx="15" cy="15" r="1.2"/>',
    wave: '<path d="M2 12h3l2.5-6 4 12 3-9 2 3H22"/>',
    eraser: '<path d="M20 20H8l-5-5a1.5 1.5 0 010-2l8-8a1.5 1.5 0 012 0l7 7a1.5 1.5 0 010 2l-8 8"/><path d="M8.5 10.5l5 5"/>',
    image: '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 010 18M12 3a15 15 0 000 18"/>',
    pause: '<rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/>',
    sliders: '<path d="M4 6h8M16 6h4M4 12h2M10 12h10M4 18h10M18 18h2"/><circle cx="14" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
    swap: '<path d="M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
    link: '<path d="M10 13a5 5 0 007.1 0l2.4-2.4a5 5 0 00-7.1-7.1L11 4.9"/><path d="M14 11a5 5 0 00-7.1 0L4.5 13.4a5 5 0 007.1 7.1L13 19.1"/>'
  };

  /* ============================================================
   * 2. i18n
   * ============================================================ */

  const I18N = {
    zh: {
      'meta.title': 'YOGO 75 PRO · AI 控制台',
      'brand.sub': 'AI 控制台',
      'skip': '跳到主要内容',
      'nav.label': '主导航',
      'nav.overview': '总览',
      'nav.lighting': '灯效与自定义',
      'nav.sources': 'AI 来源',
      'nav.keys': '按键联动',
      'nav.setup': '使用与集成',
      'lang.label': '界面语言',
      'conn.checking': '连接中…',
      'conn.online': '总线在线',
      'conn.offline': '总线离线',
      'conn.title': '本地 hub：http://127.0.0.1:17575/',
      'loading.initial': '正在连接本地 hub…',
      'footer.local': '本地运行 · 无外部请求 · 配置保存在本机',
      'footer.rev': 'LED 配置版本 {n}',
      'a11y.dismiss': '关闭提示',
      'error.network': '网络请求失败，请检查本地 hub 是否在运行',
      'error.timeout': '请求超时',
      'error.badResponse': '本地 hub 返回了无法识别的响应',
      'val.online': '在线',
      'val.offline': '离线',
      'val.running': '运行中',
      'val.stopped': '未运行',
      'val.unknown': '未知',
      'val.notConnected': '未连接',
      'val.detecting': '检测中',
      'state.thinking': '思考',
      'state.running': '运行',
      'state.confirm': '待确认',
      'state.error': '报错',
      'state.success': '完成',
      'state.idle': '空闲',
      'ago.justNow': '刚刚',
      'ago.sec': '{n} 秒前',
      'ago.min': '{n} 分钟前',
      'ago.hour': '{n} 小时前',
      'ago.day': '{n} 天前',
      'source.manual': '手动测试',
      'source.webPrefix': '网页 · ',
      'out.unconfirmed': '输出待确认',
      'out.onboard': '板载原图',
      'out.preview': '试灯中',
      'transport.wired': '有线',
      'transport.24g': '2.4G',
      'transport.usb': 'USB',
      'toast.hubOffline': '无法连接本地 hub（http://127.0.0.1:17575），请确认 hub 已启动。页面会自动重试。',
      'toast.hubBack': '本地 hub 已重新连接',
      'toast.hubCfgSaved': '已保存到 hub',
      'toast.hubCfgFail': '保存来源设置失败：',
      'toast.linkageSaved': '联动模式已切换为「{mode}」',
      'ov.title': '总览',
      'ov.sub': 'YOGO 75 PRO 的实时状态、联动模式与来源',
      'ov.refresh': '刷新',
      'ov.refreshed': '状态已刷新',
      'ov.offlineTitle': '本地 hub 未连接',
      'ov.offlineBody': '无法连接 http://127.0.0.1:17575。请确认 hub 已启动，页面会自动重试。',
      'ov.checkingTitle': '正在连接本地 hub…',
      'ov.checkingBody': '首次连接后此处会显示键盘、状态机与来源的实时信息。',
      'metric.hub': '本地总线',
      'metric.keyboard': '键盘连接',
      'metric.ai': '当前 AI 状态',
      'metric.output': '键盘输出',
      'metric.daemon': 'LED 守护进程',
      'ov.winner': 'winner：{v}',
      'ov.noWinner': '暂无活动来源',
      'ov.heroLive': '实时灯阵',
      'ov.heroHint': '示意动画，实机效果以键盘为准',
      'ov.testTitle': '状态测试',
      'ov.testHint': '手动触发一次状态机测试；仍受联动模式与来源开关影响（仅网页 / 暂挂模式下不会生效）。',
      'ov.release': '交还固件',
      'ov.releaseTitle': '把键盘交还板载固件（Fn+右 Shift 可查电量）',
      'ov.releasedToast': '已交还固件，键盘由板载控制',
      'ov.forceOk': '已发送测试：{state}',
      'ov.forceIgnored': '已发送，但当前联动模式为「{mode}」，手动状态不会生效',
      'ov.forceFail': '状态测试失败：',
      'ov.releaseFail': '交还固件失败：',
      'ov.linkTitle': '联动模式',
      'ov.linkSub': '选择 AI 状态如何驱动键盘灯效',
      'ov.sourcesTitle': '来源实时状态',
      'ov.sourcesEmpty': '暂无活动来源。触发任一 AI 任务后，这里会显示状态、详情与时间。',
      'ov.focusTitle': '网页焦点',
      'ov.focusActive': '活跃',
      'ov.focusInactive': '未激活',
      'ov.focusNone': '当前没有 AI 网页标签处于聚焦状态。',
      'ov.focusSite': '站点',
      'ov.focusBrowser': '浏览器',
      'ov.focusTime': '更新时间',
      'ov.pid': 'PID 0x{pid}',
      'ov.outputSub': 'lastEmitted: {v} · output: {o}',
      'ov.rev': 'rev {n}',
      'ov.hardwareError': 'hardware.error：{e}',
      'ov.hubAddr': '127.0.0.1:17575',
      'mode.smart': '智能联动',
      'mode.desktop_only': '仅联动桌面',
      'mode.web_only': '仅联动网页',
      'mode.all_recent': '全联动最近优先',
      'mode.paused': '暂挂恢复原图',
      'mode.desc.smart': '桌面任务忙碌时优先，否则按状态优先级联动。',
      'mode.desc.desktop_only': '只跟随已启用的桌面 AI。',
      'mode.desc.web_only': '只跟随已启用的网页 AI。',
      'mode.desc.all_recent': '跟随最近更新的来源。',
      'mode.desc.paused': '暂停联动并归还键盘（Fn+右 Shift 可查电量）。',
      'lt.title': '灯效与自定义',
      'lt.sub': '为每个 AI 状态选择灯效、配色与动效，保存后写入 hub 并立即生效。',
      'lt.loading': '正在读取灯效配置…',
      'lt.loadFail': '读取灯效配置失败',
      'toast.ledLoadFail': '读取灯效配置失败：',
      'lt.retry': '重试',
      'lt.catalogWarn': '未能读取后端灯效目录，已使用内置目录与默认样式。',
      'lt.state': '状态',
      'lt.unsaved': '有未保存的更改',
      'lt.saved': '已保存',
      'lt.reset': '恢复默认',
      'lt.resetToast': '已将「{state}」恢复为默认样式（尚未保存）',
      'lt.previewTitle': '像素预览',
      'lt.previewNote': '示意动画，实机效果以键盘为准',
      'lt.duration': '试灯时长',
      'lt.sec': '{n} 秒',
      'lt.preview': '实机预览',
      'lt.save': '保存并生效',
      'lt.random': '随机选一个',
      'lt.previewOk': '已发送实机预览（{n} 秒）',
      'lt.previewFail': '实机预览失败：',
      'lt.saveOk': '已保存「{state}」灯效并生效',
      'lt.saveFail': '保存灯效失败：',
      'lt.conflict': '配置版本冲突（409）：灯效已在其他地方更新，已重新载入最新配置。请重新编辑后再保存。',
      'lt.kindTitle': '类型',
      'lt.kind.effect': '动态灯效',
      'lt.kind.effectSub': '20 选 1',
      'lt.kind.static': '静态图案',
      'lt.kind.staticSub': '40 选 1',
      'lt.kind.random': '随机轮换',
      'lt.kind.randomSub': '按池抽取',
      'lt.kind.preset': '板载预设',
      'lt.kind.presetSub': '固件渲染',
      'lt.kind.custom': '自定义像素画',
      'lt.kind.customSub': '6×6 · 1–4 帧',
      'lt.patternTitle': '选择图案',
      'lt.category': '图案分类',
      'lt.cat.all': '全部 40',
      'lt.cat.ai': 'AI Logo 12',
      'lt.cat.tech': '科技图标 8',
      'lt.cat.pixel': '像素趣玩 10',
      'lt.cat.mood': '心情自然 10',
      'lt.presetTitle': '板载预设',
      'lt.presetSpeed': '板载速度',
      'lt.presetHint': '由键盘固件渲染，此处仅为示意；速度档位 1–5。',
      'lt.presetOff': '已选「熄屏」：该状态下点阵屏将关闭。',
      'lt.presetN': '预设 {n}',
      'lt.randomTitle': '随机池与轮换',
      'lt.randomInterval': '轮换间隔',
      'lt.randomOnce': '0 秒 = 仅触发时随机一次',
      'lt.randomEvery': '每 {n} 秒自动切换',
      'lt.randomHint': '「随机选一个」会从当前随机池抽取一款并应用为固定样式。',
      'lt.pool.all30': '全部 60 种（动态 + 静态）',
      'lt.pool.ai_logos': '仅 AI Logo（20 种）',
      'lt.pool.dynamic20': '仅动态灯效（20 种）',
      'lt.pool.static10': '仅静态图案（40 种）',
      'lt.colorTitle': '配色',
      'lt.color.signature': '招牌多色',
      'lt.color.rainbow': '彩虹流光',
      'lt.color.neon': '赛博霓虹',
      'lt.color.custom': '自选双色',
      'lt.primary': '主色',
      'lt.secondary': '辅色',
      'lt.swap': '互换主辅色',
      'lt.presetColor': '板载主色',
      'lt.presetColorHint': '固件动画将使用此颜色',
      'lt.customColorHint': '自定义像素画使用画笔颜色，不使用配色模式。',
      'lt.motionTitle': '动效与方向',
      'lt.motion': '动效',
      'lt.direction': '方向',
      'lt.dir.forward': '正向',
      'lt.dir.reverse': '反向',
      'lt.dir.pingpong': '往返',
      'lt.rotation': '旋转',
      'lt.playTitle': '播放参数',
      'lt.brightness': '亮度',
      'lt.period': '基础周期',
      'lt.speedScale': '速度倍率',
      'lt.periodValue': '{n} 秒',
      'lt.speedValue': '{n}×',
      'lt.randomStage': '{pool} 随机轮换',
      'lt.customStage': '自定义像素画',
      'lt.customPalette': '画笔配色',
      'lt.firmwareBadge': '固件渲染',
      'lt.frames': '帧',
      'lt.frameN': '帧 {n}',
      'lt.addFrame': '新增帧',
      'lt.dupFrame': '复制帧',
      'lt.delFrame': '删除帧',
      'lt.clearFrame': '清空当前帧',
      'lt.brushColor': '画笔颜色',
      'lt.eraser': '橡皮擦',
      'lt.template': '模板',
      'lt.templatePick': '从静态图案填入…',
      'lt.editorHint': '1–4 帧。点击或拖动上色；多帧会按基础周期轮播。',
      'lt.picked': '已抽取：{name}',
      'src.title': 'AI 来源',
      'src.sub': '选择哪些桌面应用与网页可以把状态写入本地总线。',
      'src.toggleHint': '开关更改即时保存到 hub',
      'src.desktopTitle': '桌面 AI 来源',
      'src.webTitle': '网页 AI 来源',
      'src.flagsTitle': '探针与侧键',
      'src.webSideKeys': '网页侧键联动',
      'src.webSideKeysHint': '在启用的 AI 网页标签中接管侧键（语音 / 发送或停止）；网页中旋钮保持系统音量。',
      'src.axProbe': 'AX 侧边栏探针',
      'src.axBadge': 'macOS 可用，Windows 暂不支持',
      'src.axProbeHint': '该开关仍会保存，但 Windows 版暂不读取 AX 辅助功能。',
      'src.online': '有活动',
      'src.idle': '暂无活动',
      'src.noConfig': '尚未读取到 hub 配置。请确认 hub 在线后重试。',
      'src.customTitle': '自定义网页域名',
      'src.customHint': '添加扩展需要支持的额外 AI 站点主机名（不含协议、端口和路径）。',
      'src.domainPlaceholder': 'ai.example.com',
      'src.add': '添加',
      'src.remove': '删除',
      'src.empty': '尚未添加自定义域名。',
      'src.badDomain': '请输入完整域名，如 ai.example.com',
      'src.domainExists': '该域名已在列表中',
      'src.integrationTitle': '集成说明',
      'src.integrationSub': '让各 AI 来源把状态送进 hub；下面给出可直接复制的 Hook 配置。',
      'src.copy': '复制',
      'src.copied': '已复制到剪贴板',
      'src.copyFail': '复制失败，请手动选择文本复制',
      'src.setupMissing': 'setup-info 尚未加载，下面代码里的路径为占位符；加载后会被替换为实际路径。',
      'src.mergeInto': '合并到',
      'src.claudeTitle': 'Claude Code',
      'src.claudeHint': '把下面的 hooks 合并到 %USERPROFILE%\\.claude\\settings.json，保留已有设置与其他 hooks。',
      'src.claudeEvents': '事件：UserPromptSubmit → 思考；PreToolUse → 运行；Notification（权限）→ 待确认；PostToolUse / PostToolUseFailure → 报错或运行；Stop / SubagentStop → 完成（回复以问句结尾时为待确认）。',
      'src.antiTitle': 'Antigravity',
      'src.antiHint': '把下面的 hooks 合并到 %USERPROFILE%\\.gemini\\config\\hooks.json，保留已有事件配置。',
      'src.antiEvents': '事件：SessionStart / PreInvocation → 思考；PreToolUse → 运行；PostToolUse → 报错或待确认；Stop → 完成 / 待确认 / 报错。',
      'src.codexTitle': 'Codex',
      'src.codexHint': '无需配置。hub 会自动增量读取 %USERPROFILE%\\.codex\\sessions 下的 JSONL 会话文件；只要在桌面来源中启用 Codex 即可。',
      'src.extTitle': '浏览器扩展（Chrome / Edge）',
      'src.extHint': '在 Chrome 或 Edge 中加载仓库的 browser-extension 目录，用来上报网页 AI 状态并支持网页侧键。',
      'src.extDir': '扩展目录',
      'src.openExt': '打开扩展目录',
      'src.extStepsTitle': '加载步骤',
      'src.extStep1': '打开 chrome://extensions（Edge 为 edge://extensions）。',
      'src.extStep2': '打开右上角「开发者模式」。',
      'src.extStep3': '点击「加载已解压的扩展程序」，选择上面的扩展目录。',
      'src.extStep4': '确认扩展已启用；为自定义域名打开扩展弹窗并授予站点访问权限。',
      'keys.title': '按键联动',
      'keys.sub': 'Windows 下由按键桥接接管旋钮与侧键，只在目标 AI 窗口或启用的 AI 网页标签内生效。',
      'keys.howTitle': '工作方式',
      'keys.atkTitle': 'ATK HUB 设置',
      'keys.atkTop': '上侧键',
      'keys.atkTopVal': '显示桌面',
      'keys.atkBottom': '下侧键',
      'keys.atkBottomVal': 'PRTSC',
      'keys.atkKnob': '旋钮',
      'keys.atkKnobVal': '保持默认音量',
      'keys.atkHint': '按此在 ATK HUB 中配置后保存，随后可以关闭 ATK HUB；桥接会在非目标窗口瞬间还原默认行为。',
      'keys.scopeTitle': '接管范围',
      'keys.scope1': '仅在 Antigravity / Codex 窗口或启用的 AI 网页标签聚焦时接管。',
      'keys.scope2': '旋钮默认保留系统音量与静音。Windows 版没有可验证的推理等级步进快捷键，如需接管请在 rules.json 的 windows 段配置 knobUpKeys / knobDownKeys（发送序列，默认空 = 不接管）；网页中旋钮始终是音量。',
      'keys.scope3': '开启「网页侧键联动」后，上侧键尝试语音输入，下侧键尝试发送或停止（取决于网页控件）。',
      'keys.scope4': '切出目标窗口后立即恢复显示桌面 / PRTSC 等原有行为。',
      'keys.tableTitle': '映射一览',
      'keys.colControl': '控件',
      'keys.colAi': 'AI 窗口',
      'keys.colWeb': 'AI 网页（已启用）',
      'keys.colOther': '其他应用',
      'keys.rowKnobTurn': '旋转旋钮',
      'keys.rowKnobPress': '按下旋钮',
      'keys.rowTop': '上侧键',
      'keys.rowBottom': '下侧键',
      'keys.cellKnobTurnAi': '音量（可配置接管）',
      'keys.cellKnobTurn': '音量',
      'keys.cellKnobPressAi': '静音（可配置接管）',
      'keys.cellKnobPress': '静音',
      'keys.cellTopAi': '语音输入',
      'keys.cellTopWeb': '语音输入（开启网页侧键时）',
      'keys.cellTopOther': '显示桌面',
      'keys.cellBottomAi': '发送或停止',
      'keys.cellBottomWeb': '发送或停止（开启网页侧键时）',
      'keys.cellBottomOther': 'PRTSC',
      'keys.webFootnote': '网页列仅在开启「网页侧键联动」且该站点已启用时接管；旋钮与按下在网页中始终是系统音量 / 静音，其他应用保持默认。',
      'keys.rulesTitle': 'rules.json 规则',
      'keys.rulesHint': '按键桥接读取的完整规则 JSON；保存前会校验格式，顶层必须是 JSON 对象。',
      'keys.rulesSave': '保存规则',
      'keys.rulesReload': '重新载入',
      'keys.rulesFormat': '格式化',
      'keys.rulesValid': 'JSON 有效',
      'keys.rulesInvalid': 'JSON 格式错误：',
      'keys.rulesNotObject': '顶层必须是 JSON 对象（{…}），不能是数组或其他类型',
      'keys.rulesSaved': '规则已保存',
      'keys.rulesSaveFail': '保存规则失败：',
      'keys.rulesLoadFail': '读取规则失败：',
      'keys.rulesLoading': '正在读取 rules.json…',
      'keys.rulesDirty': '有未保存的修改',
      'keys.rulesClean': '与已保存内容一致',
      'keys.rulesNote': '规则包含窗口/进程匹配、侧键动作、旋钮映射、各目标快捷键与轮询设置；Windows 桥接读取 windows 段及兼容字段，macOS AX 专属项会被忽略。',
      'keys.reloadConfirm': '放弃未保存的修改并重新读取 rules.json？',
      'setup.title': '使用与集成',
      'setup.sub': '路径与版本、健康检查、开机自启和常见问题。',
      'setup.pathsTitle': '路径与版本',
      'setup.pathsHint': '点击复制路径；可在资源管理器中打开对应文件夹。',
      'setup.copy': '复制',
      'setup.open': '打开文件夹',
      'setup.openFail': '打开文件夹失败：',
      'setup.opened': '已在资源管理器中打开',
      'setup.infoMissing': '尚未获取到 setup-info。',
      'setup.installDir': '安装目录',
      'setup.dataDir': '数据目录',
      'setup.hooksDir': 'Hooks 目录',
      'setup.claudeHook': 'Claude Code Hook 脚本',
      'setup.antiHook': 'Antigravity Hook 脚本',
      'setup.extDir': '浏览器扩展目录',
      'setup.pythonExe': 'Python 可执行文件',
      'setup.logsDir': '日志',
      'setup.logsValue': '使用「打开文件夹」查看日志目录',
      'setup.version': '版本',
      'setup.platform': '平台',
      'setup.healthTitle': '健康检查',
      'setup.healthHint': '来自 GET /health 的原始数据，每 2 秒刷新。',
      'setup.refresh': '立即刷新',
      'setup.copyJson': '复制 JSON',
      'setup.lastCheck': '上次检查',
      'setup.never': '尚未检查',
      'setup.healthOffline': '本地 hub 离线，暂无健康检查数据。',
      'setup.checkingShort': '正在检查…',
      'setup.autostartTitle': '开机自启',
      'setup.autostart1': '推荐用「任务计划程序」创建登录触发任务：触发器选「登录时」，操作选择 hub 的启动脚本（安装脚本通常会注册；可在任务计划程序中确认或手动添加）。',
      'setup.autostart2': '也可按 Win+R 输入 shell:startup，把 hub 启动脚本的快捷方式放进启动文件夹。',
      'setup.autostart3': '自启只需要 hub 与按键桥接；这个控制台页面不必常驻，需要时打开 http://127.0.0.1:17575/ 即可。',
      'setup.faqTitle': '常见问题',
      'setup.faq1q': '键盘未连接（hardware.connected 不为 true）怎么办？',
      'setup.faq1a1': '确认键盘已通过 USB 线或 2.4G 接收器连到电脑；换一个 USB 口或数据线再试，并确认键盘电量。',
      'setup.faq1a2': '关闭可能占用原始 HID 接口的程序（如 ATK HUB、其他改键/灯效工具），重新插拔键盘后再刷新本页，并查看 hardware.error 的内容。',
      'setup.faq1a3': '键盘未连接只影响按键联动与实机灯效输出；配置仍可编辑保存，等键盘连接后生效。',
      'setup.faq2q': '为什么没有收到 AI 状态？',
      'setup.faq2a1': '确认本地总线在线，并在「AI 来源」启用了对应来源。联动模式不能是「暂挂」；「仅网页」会忽略桌面状态，「仅联动桌面」会忽略网页状态。',
      'setup.faq2a2': '先在总览点状态测试按钮验证灯效链路。再检查 Claude Code / Antigravity 的 hooks 是否已合并、命令路径是否正确；Codex 是否有新的会话 JSONL；网页来源是否已加载扩展并允许站点访问。',
      'setup.faq2a3': '来源列表会显示最新状态、detail 与时间；长时间没有更新时状态会按超时自动过期。',
      'setup.faq3q': '实机预览或保存后没有变化？',
      'setup.faq3a1': '先确认键盘已连接且 hub 在线；保存后看「键盘输出」与 LED 配置版本是否更新。',
      'setup.faq3a2': '实机预览会在所选时长结束后恢复当前状态；板载预设（kind=preset）由固件渲染，本页只是示意。',
      'setup.faq3a3': '若保存时提示 409 冲突，说明灯效在别处被修改：页面已重新载入最新配置，请重新编辑后再保存。',
      'setup.faq4q': '如何设置开机自启？',
      'setup.faq4a1': '按上方「开机自启」步骤创建任务计划程序任务或启动文件夹快捷方式；自启只针对 hub 与按键桥接，本页面无需常驻。',
      'setup.faq5q': '配置保存在哪里？如何备份？',
      'setup.faq5a1': '所有配置都是本地 JSON 文件，位于数据目录（见上方路径），通常包含 hub-config.json、led-config.json、rules.json 等。复制整个数据目录即可备份。'
    },
    en: {
      'meta.title': 'YOGO 75 PRO · AI Control Center',
      'brand.sub': 'AI Control Center',
      'skip': 'Skip to main content',
      'nav.label': 'Main navigation',
      'nav.overview': 'Overview',
      'nav.lighting': 'Lighting & Custom',
      'nav.sources': 'AI Sources',
      'nav.keys': 'Key Linkage',
      'nav.setup': 'Setup & Integration',
      'lang.label': 'Interface language',
      'conn.checking': 'Connecting…',
      'conn.online': 'Hub online',
      'conn.offline': 'Hub offline',
      'conn.title': 'Local hub: http://127.0.0.1:17575/',
      'loading.initial': 'Connecting to the local hub…',
      'footer.local': 'Runs locally · no external requests · configs stay on this PC',
      'footer.rev': 'LED config rev {n}',
      'a11y.dismiss': 'Dismiss notification',
      'error.network': 'Network request failed — check that the local hub is running',
      'error.timeout': 'Request timed out',
      'error.badResponse': 'The local hub returned an unexpected response',
      'val.online': 'Online',
      'val.offline': 'Offline',
      'val.running': 'Running',
      'val.stopped': 'Stopped',
      'val.unknown': 'Unknown',
      'val.notConnected': 'Not connected',
      'val.detecting': 'Detecting',
      'state.thinking': 'Thinking',
      'state.running': 'Running',
      'state.confirm': 'Confirm',
      'state.error': 'Error',
      'state.success': 'Success',
      'state.idle': 'Idle',
      'ago.justNow': 'just now',
      'ago.sec': '{n}s ago',
      'ago.min': '{n}m ago',
      'ago.hour': '{n}h ago',
      'ago.day': '{n}d ago',
      'source.manual': 'Manual test',
      'source.webPrefix': 'Web · ',
      'out.unconfirmed': 'Output unconfirmed',
      'out.onboard': 'Onboard artwork',
      'out.preview': 'Previewing',
      'transport.wired': 'Wired',
      'transport.24g': '2.4G',
      'transport.usb': 'USB',
      'toast.hubOffline': 'Cannot reach the local hub (http://127.0.0.1:17575). Make sure it is running; this page keeps retrying.',
      'toast.hubBack': 'Local hub reconnected',
      'toast.hubCfgSaved': 'Saved to hub',
      'toast.hubCfgFail': 'Failed to save source settings: ',
      'toast.linkageSaved': 'Linkage mode switched to “{mode}”',
      'ov.title': 'Overview',
      'ov.sub': 'Live status, linkage mode and sources for your YOGO 75 PRO',
      'ov.refresh': 'Refresh',
      'ov.refreshed': 'Status refreshed',
      'ov.offlineTitle': 'Local hub unreachable',
      'ov.offlineBody': 'Could not reach http://127.0.0.1:17575. Make sure the hub is running; this page retries automatically.',
      'ov.checkingTitle': 'Connecting to the local hub…',
      'ov.checkingBody': 'Keyboard, state machine and source details will appear here after the first successful poll.',
      'metric.hub': 'Local hub',
      'metric.keyboard': 'Keyboard',
      'metric.ai': 'Current AI state',
      'metric.output': 'Keyboard output',
      'metric.daemon': 'LED daemon',
      'ov.winner': 'winner: {v}',
      'ov.noWinner': 'No active source',
      'ov.heroLive': 'Live matrix',
      'ov.heroHint': 'Illustrative animation; the keyboard shows the real effect',
      'ov.testTitle': 'State test',
      'ov.testHint': 'Triggers the state machine once. Linkage mode and source switches still apply (ignored in Web only / Paused).',
      'ov.release': 'Release to firmware',
      'ov.releaseTitle': 'Return keyboard control to onboard firmware (Fn+Right Shift checks the battery)',
      'ov.releasedToast': 'Released — the keyboard is under onboard control',
      'ov.forceOk': 'Test state sent: {state}',
      'ov.forceIgnored': 'Sent, but linkage mode is “{mode}”, so manual states are ignored',
      'ov.forceFail': 'State test failed: ',
      'ov.releaseFail': 'Release failed: ',
      'ov.linkTitle': 'Linkage mode',
      'ov.linkSub': 'Choose how AI states drive the keyboard lighting',
      'ov.sourcesTitle': 'Live sources',
      'ov.sourcesEmpty': 'No active sources yet. Start a task in any AI app and its state, detail and time will appear here.',
      'ov.focusTitle': 'Web focus',
      'ov.focusActive': 'Active',
      'ov.focusInactive': 'Inactive',
      'ov.focusNone': 'No AI web tab is focused right now.',
      'ov.focusSite': 'Site',
      'ov.focusBrowser': 'Browser',
      'ov.focusTime': 'Updated',
      'ov.pid': 'PID 0x{pid}',
      'ov.outputSub': 'lastEmitted: {v} · output: {o}',
      'ov.rev': 'rev {n}',
      'ov.hardwareError': 'hardware.error: {e}',
      'ov.hubAddr': '127.0.0.1:17575',
      'mode.smart': 'Smart',
      'mode.desktop_only': 'Desktop only',
      'mode.web_only': 'Web only',
      'mode.all_recent': 'Most recent first',
      'mode.paused': 'Paused',
      'mode.desc.smart': 'Prioritize busy desktop tasks, then rank by state.',
      'mode.desc.desktop_only': 'Follow enabled desktop AI sources.',
      'mode.desc.web_only': 'Follow enabled web AI sources.',
      'mode.desc.all_recent': 'Follow the most recent source update.',
      'mode.desc.paused': 'Pause linkage and release the keyboard (Fn+Right Shift checks the battery).',
      'lt.title': 'Lighting & Custom',
      'lt.sub': 'Pick an effect, palette and motion for each AI state; saving writes to the hub and applies right away.',
      'lt.loading': 'Loading lighting config…',
      'lt.loadFail': 'Could not load lighting config',
      'toast.ledLoadFail': 'Failed to load lighting config: ',
      'lt.retry': 'Retry',
      'lt.catalogWarn': 'Could not load the backend catalog; using built-in names and default styles.',
      'lt.state': 'State',
      'lt.unsaved': 'Unsaved changes',
      'lt.saved': 'Saved',
      'lt.reset': 'Reset to default',
      'lt.resetToast': '“{state}” restored to its default style (not saved yet)',
      'lt.previewTitle': 'Matrix preview',
      'lt.previewNote': 'Illustrative animation; the keyboard shows the real effect',
      'lt.duration': 'Preview duration',
      'lt.sec': '{n}s',
      'lt.preview': 'Preview on keyboard',
      'lt.save': 'Save & apply',
      'lt.random': 'Pick random',
      'lt.previewOk': 'Preview sent to the keyboard ({n}s)',
      'lt.previewFail': 'Preview failed: ',
      'lt.saveOk': '“{state}” lighting saved and applied',
      'lt.saveFail': 'Failed to save lighting: ',
      'lt.conflict': 'Revision conflict (409): the lighting was changed elsewhere, so the latest config has been reloaded. Please reapply your edits and save again.',
      'lt.kindTitle': 'Mode',
      'lt.kind.effect': 'Animated effect',
      'lt.kind.effectSub': '20 choices',
      'lt.kind.static': 'Static pattern',
      'lt.kind.staticSub': '40 choices',
      'lt.kind.random': 'Random rotation',
      'lt.kind.randomSub': 'Pool rotation',
      'lt.kind.preset': 'Onboard preset',
      'lt.kind.presetSub': 'Firmware',
      'lt.kind.custom': 'Custom pixel art',
      'lt.kind.customSub': '6×6 · 1–4 frames',
      'lt.patternTitle': 'Pick a pattern',
      'lt.category': 'Pattern category',
      'lt.cat.all': 'All 40',
      'lt.cat.ai': 'AI Logo 12',
      'lt.cat.tech': 'Tech icons 8',
      'lt.cat.pixel': 'Pixel fun 10',
      'lt.cat.mood': 'Mood & nature 10',
      'lt.presetTitle': 'Onboard presets',
      'lt.presetSpeed': 'Onboard speed',
      'lt.presetHint': 'Rendered by the keyboard firmware; this preview is illustrative only. Speed levels 1–5.',
      'lt.presetOff': '“Display off” is selected: the matrix screen turns off in this state.',
      'lt.presetN': 'Preset {n}',
      'lt.randomTitle': 'Random pool & rotation',
      'lt.randomInterval': 'Rotation interval',
      'lt.randomOnce': '0s = pick once per trigger',
      'lt.randomEvery': 'Switch every {n}s',
      'lt.randomHint': '“Pick random” draws one item from the current pool and applies it as a fixed style.',
      'lt.pool.all30': 'All 60 (dynamic + static)',
      'lt.pool.ai_logos': 'AI logos only (20)',
      'lt.pool.dynamic20': 'Dynamic effects only (20)',
      'lt.pool.static10': 'Static patterns only (40)',
      'lt.colorTitle': 'Palette',
      'lt.color.signature': 'Signature',
      'lt.color.rainbow': 'Rainbow',
      'lt.color.neon': 'Neon',
      'lt.color.custom': 'Custom dual-tone',
      'lt.primary': 'Primary',
      'lt.secondary': 'Secondary',
      'lt.swap': 'Swap primary and secondary',
      'lt.presetColor': 'Onboard color',
      'lt.presetColorHint': 'Firmware animation uses this color',
      'lt.customColorHint': 'Custom pixel art uses brush colors instead of a palette mode.',
      'lt.motionTitle': 'Motion & direction',
      'lt.motion': 'Motion',
      'lt.direction': 'Direction',
      'lt.dir.forward': 'Forward',
      'lt.dir.reverse': 'Reverse',
      'lt.dir.pingpong': 'Ping-pong',
      'lt.rotation': 'Rotation',
      'lt.playTitle': 'Playback',
      'lt.brightness': 'Brightness',
      'lt.period': 'Base period',
      'lt.speedScale': 'Speed scale',
      'lt.periodValue': '{n}s',
      'lt.speedValue': '{n}×',
      'lt.randomStage': 'Random · {pool}',
      'lt.customStage': 'Custom pixel art',
      'lt.customPalette': 'Brush colors',
      'lt.firmwareBadge': 'Firmware rendered',
      'lt.frames': 'Frames',
      'lt.frameN': 'Frame {n}',
      'lt.addFrame': 'Add frame',
      'lt.dupFrame': 'Duplicate',
      'lt.delFrame': 'Delete',
      'lt.clearFrame': 'Clear frame',
      'lt.brushColor': 'Brush color',
      'lt.eraser': 'Eraser',
      'lt.template': 'Template',
      'lt.templatePick': 'Load a static pattern…',
      'lt.editorHint': '1–4 frames. Click or drag to paint; multiple frames cycle at the base period.',
      'lt.picked': 'Picked: {name}',
      'src.title': 'AI Sources',
      'src.sub': 'Choose which desktop apps and web tabs may report states to the local hub.',
      'src.toggleHint': 'Changes save to the hub immediately',
      'src.desktopTitle': 'Desktop AI sources',
      'src.webTitle': 'Web AI sources',
      'src.flagsTitle': 'Probes & side keys',
      'src.webSideKeys': 'Web side keys',
      'src.webSideKeysHint': 'Take over side keys (voice / send or stop) in enabled AI web tabs; the knob still controls system volume on the web.',
      'src.axProbe': 'AX sidebar probe',
      'src.axBadge': 'Available on macOS, not supported on Windows yet',
      'src.axProbeHint': 'This switch is still saved, but the Windows build does not read accessibility (AX) data yet.',
      'src.online': 'Active',
      'src.idle': 'Quiet',
      'src.noConfig': 'Hub config is not available yet. Make sure the hub is online and try again.',
      'src.customTitle': 'Custom web domains',
      'src.customHint': 'Add extra AI site hostnames for the extension (no scheme, port or path).',
      'src.domainPlaceholder': 'ai.example.com',
      'src.add': 'Add',
      'src.remove': 'Remove',
      'src.empty': 'No custom domains yet.',
      'src.badDomain': 'Enter a hostname such as ai.example.com',
      'src.domainExists': 'That domain is already listed',
      'src.integrationTitle': 'Integration guides',
      'src.integrationSub': 'Connect each AI source to the hub; copy the hook configs below as-is.',
      'src.copy': 'Copy',
      'src.copied': 'Copied to clipboard',
      'src.copyFail': 'Copy failed — select the text and copy it manually',
      'src.setupMissing': 'setup-info is not loaded yet, so the paths in the code below are placeholders. They are replaced with real paths once it loads.',
      'src.mergeInto': 'Merge into',
      'src.claudeTitle': 'Claude Code',
      'src.claudeHint': 'Merge the hooks below into %USERPROFILE%\\.claude\\settings.json, keeping your existing settings and other hooks.',
      'src.claudeEvents': 'Events: UserPromptSubmit → Thinking; PreToolUse → Running; Notification (permission) → Confirm; PostToolUse / PostToolUseFailure → Error or Running; Stop / SubagentStop → Success (Confirm when the reply ends with a question).',
      'src.antiTitle': 'Antigravity',
      'src.antiHint': 'Merge the hooks below into %USERPROFILE%\\.gemini\\config\\hooks.json, keeping existing event entries.',
      'src.antiEvents': 'Events: SessionStart / PreInvocation → Thinking; PreToolUse → Running; PostToolUse → Error or Confirm; Stop → Success / Confirm / Error.',
      'src.codexTitle': 'Codex',
      'src.codexHint': 'No setup needed. The hub incrementally tails JSONL session files under %USERPROFILE%\\.codex\\sessions; just enable Codex under desktop sources.',
      'src.extTitle': 'Browser extension (Chrome / Edge)',
      'src.extHint': 'Load the repository’s browser-extension folder in Chrome or Edge to report web AI states and support web side keys.',
      'src.extDir': 'Extension folder',
      'src.openExt': 'Open extension folder',
      'src.extStepsTitle': 'How to load',
      'src.extStep1': 'Open chrome://extensions (or edge://extensions in Edge).',
      'src.extStep2': 'Turn on Developer mode (top right).',
      'src.extStep3': 'Click “Load unpacked” and select the extension folder above.',
      'src.extStep4': 'Make sure the extension is enabled; open its popup on any custom domain and grant site access.',
      'keys.title': 'Key Linkage',
      'keys.sub': 'On Windows the key bridge takes over the knob and side keys only inside target AI windows or enabled AI web tabs.',
      'keys.howTitle': 'How it works',
      'keys.atkTitle': 'ATK HUB settings',
      'keys.atkTop': 'Top side key',
      'keys.atkTopVal': 'Show desktop',
      'keys.atkBottom': 'Bottom side key',
      'keys.atkBottomVal': 'PRTSC',
      'keys.atkKnob': 'Knob',
      'keys.atkKnobVal': 'Keep default volume',
      'keys.atkHint': 'Configure this in ATK HUB and save; you can then close ATK HUB. The bridge restores default behavior instantly outside target windows.',
      'keys.scopeTitle': 'Where it takes over',
      'keys.scope1': 'Only while an Antigravity / Codex window or an enabled AI web tab is focused.',
      'keys.scope2': 'The knob keeps system volume/mute by default on Windows; no verified reasoning-level shortcut exists, so stepping must be configured via windows.knobUpKeys / knobDownKeys in rules.json. On the web the knob always controls volume.',
      'keys.scope3': 'With Web side keys on, the top key tries voice input and the bottom key tries send or stop (depends on the site’s controls).',
      'keys.scope4': 'Leaving the target restores the original behavior such as Show desktop / PRTSC.',
      'keys.tableTitle': 'Mapping overview',
      'keys.colControl': 'Control',
      'keys.colAi': 'AI window',
      'keys.colWeb': 'AI web (enabled)',
      'keys.colOther': 'Other apps',
      'keys.rowKnobTurn': 'Turn knob',
      'keys.rowKnobPress': 'Press knob',
      'keys.rowTop': 'Top side key',
      'keys.rowBottom': 'Bottom side key',
      'keys.cellKnobTurnAi': 'Volume (configurable)',
      'keys.cellKnobTurn': 'Volume',
      'keys.cellKnobPressAi': 'Mute (configurable)',
      'keys.cellKnobPress': 'Mute',
      'keys.cellTopAi': 'Voice input',
      'keys.cellTopWeb': 'Voice input (web side keys on)',
      'keys.cellTopOther': 'Show desktop',
      'keys.cellBottomAi': 'Send or stop',
      'keys.cellBottomWeb': 'Send or stop (web side keys on)',
      'keys.cellBottomOther': 'PRTSC',
      'keys.webFootnote': 'The Web column applies only when Web side keys is on and the site is enabled; the knob and press always stay system volume / mute on the web, and other apps keep defaults.',
      'keys.rulesTitle': 'rules.json rules',
      'keys.rulesHint': 'Full rules JSON read by the key bridge. Format is validated before saving; the top level must be a JSON object.',
      'keys.rulesSave': 'Save rules',
      'keys.rulesReload': 'Reload',
      'keys.rulesFormat': 'Format',
      'keys.rulesValid': 'Valid JSON',
      'keys.rulesInvalid': 'Invalid JSON: ',
      'keys.rulesNotObject': 'The top level must be a JSON object ({…}), not an array or another type',
      'keys.rulesSaved': 'Rules saved',
      'keys.rulesSaveFail': 'Failed to save rules: ',
      'keys.rulesLoadFail': 'Failed to load rules: ',
      'keys.rulesLoading': 'Loading rules.json…',
      'keys.rulesDirty': 'Unsaved changes',
      'keys.rulesClean': 'Matches saved content',
      'keys.rulesNote': 'Rules cover window/process matching, side-key actions, knob mapping, per-target shortcuts and polling; the Windows bridge reads the windows section and compatible fields, ignoring macOS AX-only entries.',
      'keys.reloadConfirm': 'Discard unsaved changes and reload rules.json?',
      'setup.title': 'Setup & Integration',
      'setup.sub': 'Paths and versions, health check, auto-start and FAQ.',
      'setup.pathsTitle': 'Paths & version',
      'setup.pathsHint': 'Click to copy a path; open the matching folder in Explorer.',
      'setup.copy': 'Copy',
      'setup.open': 'Open folder',
      'setup.openFail': 'Failed to open folder: ',
      'setup.opened': 'Opened in Explorer',
      'setup.infoMissing': 'setup-info is not available yet.',
      'setup.installDir': 'Install folder',
      'setup.dataDir': 'Data folder',
      'setup.hooksDir': 'Hooks folder',
      'setup.claudeHook': 'Claude Code hook script',
      'setup.antiHook': 'Antigravity hook script',
      'setup.extDir': 'Browser extension folder',
      'setup.pythonExe': 'Python executable',
      'setup.logsDir': 'Logs',
      'setup.logsValue': 'Use “Open folder” to view the logs folder',
      'setup.version': 'Version',
      'setup.platform': 'Platform',
      'setup.healthTitle': 'Health check',
      'setup.healthHint': 'Raw data from GET /health, refreshed every 2 seconds.',
      'setup.refresh': 'Refresh now',
      'setup.copyJson': 'Copy JSON',
      'setup.lastCheck': 'Last checked',
      'setup.never': 'Not checked yet',
      'setup.healthOffline': 'Local hub is offline; no health data yet.',
      'setup.checkingShort': 'Checking…',
      'setup.autostartTitle': 'Start with Windows',
      'setup.autostart1': 'Recommended: create a sign-in task in Task Scheduler whose action runs the hub startup script (the installer usually registers one; confirm it in Task Scheduler or add it manually).',
      'setup.autostart2': 'Alternatively press Win+R, enter shell:startup and put a shortcut to the hub startup script in the Startup folder.',
      'setup.autostart3': 'Only the hub and key bridge need to start automatically; this console page does not. Open http://127.0.0.1:17575/ whenever you need it.',
      'setup.faqTitle': 'FAQ',
      'setup.faq1q': 'The keyboard is not connected (hardware.connected is not true).',
      'setup.faq1a1': 'Make sure the keyboard is connected via USB or its 2.4G receiver; try another USB port or cable and check the battery level.',
      'setup.faq1a2': 'Close programs that may hold the raw HID interface (ATK HUB, other remapping or lighting tools), replug the keyboard, refresh this page and check hardware.error.',
      'setup.faq1a3': 'A missing keyboard only affects key linkage and real keyboard output; you can still edit and save configurations, which apply once the keyboard is connected.',
      'setup.faq2q': 'Why do no AI states arrive?',
      'setup.faq2a1': 'Make sure the hub is online and the source is enabled under AI Sources. Linkage mode must not be Paused; Web only ignores desktop states and Desktop only ignores web states.',
      'setup.faq2a2': 'Use the state test buttons on Overview to verify the lighting path first. Then check that the Claude Code / Antigravity hooks are merged with correct command paths, that Codex has new session JSONL files, and that the extension is loaded with site access for web sources.',
      'setup.faq2a3': 'The source list shows the latest state, detail and time; states expire automatically after their timeout without updates.',
      'setup.faq3q': 'Preview or saving has no visible effect.',
      'setup.faq3a1': 'Make sure the keyboard is connected and the hub is online; after saving, check whether Keyboard output and the LED config revision changed.',
      'setup.faq3a2': 'A real-keyboard preview restores the current state after the chosen duration; onboard presets (kind=preset) are rendered by firmware, so the preview here is illustrative only.',
      'setup.faq3a3': 'If saving reports a 409 conflict, the lighting was changed elsewhere: the page has reloaded the latest config — edit again and save once more.',
      'setup.faq4q': 'How do I start it with Windows?',
      'setup.faq4a1': 'Follow the Start with Windows steps above to create a Task Scheduler task or a Startup folder shortcut; only the hub and key bridge need to auto-start.',
      'setup.faq5q': 'Where are configs stored, and how do I back them up?',
      'setup.faq5a1': 'All configs are local JSON files in the data folder (shown above), typically hub-config.json, led-config.json, rules.json and others. Copy the whole data folder to back them up.'
    }
  };

  /* ============================================================
   * 3. State
   * ============================================================ */

  const state = {
    lang: 'zh',
    tab: 'overview',
    booted: false,
    // connectivity
    health: null,
    healthAt: 0,
    hubReachable: null, // null = unknown, true = online, false = offline
    hubConfig: null,
    hubConfigJson: '',
    catalog: null,
    catalogError: '',
    catalogLoading: false,
    setupInfo: null,
    setupError: '',
    setupLoading: false,
    // lighting
    ledLoaded: false,
    ledLoading: false,
    ledError: '',
    ledRevision: 0,
    ledStates: {},
    ledBase: {},
    lightingState: 'thinking',
    lightingCategory: 'all',
    previewDuration: 6,
    editorFrame: 0,
    brushColor: '#8A5CFF',
    eraser: false,
    // rules / keys
    rulesLoaded: false,
    rulesLoading: false,
    rulesError: '',
    rulesText: '',
    rulesBaseText: '',
    // sources
    domainInput: '',
    // bookkeeping
    pendingHubSaves: 0,
    healthSig: ''
  };

  const busy = new Set();
  let healthInFlight = false;
  let pollTimer = null;
  let pageCleanup = [];
  let healthPanel = null;
  let lastOverviewSig = '';
  let lastToast = { msg: '', at: 0 };

  const LANG_KEY = 'yogo75.lang';

  /* ============================================================
   * 4. Small utilities
   * ============================================================ */

  function t(key, vars) {
    const dict = I18N[state.lang] || I18N.zh;
    let s = dict[key];
    if (s === undefined) s = I18N.zh[key];
    if (s === undefined) return key;
    if (vars) {
      for (const k of Object.keys(vars)) s = s.split('{' + k + '}').join(String(vars[k]));
    }
    return s;
  }

  function nm(choice) {
    return state.lang === 'zh' ? choice.zh : choice.en;
  }

  function kindOf(kindId) {
    return KINDS.find(function (k) { return k.id === kindId; }) || KINDS[0];
  }

  function stateName(id) {
    const c = STATES.find(function (s) { return s.id === id; });
    return c ? nm(c) : String(id);
  }

  function modeName(id) {
    const m = LINKAGE_MODES.find(function (x) { return x.id === id; });
    return m ? t(m.labelKey) : String(id);
  }

  function findName(list, id) {
    const c = list.find(function (x) { return x.id === id; });
    return c ? nm(c) : String(id);
  }

  function sourceLabel(key) {
    if (key === 'manual') return t('source.manual');
    if (key.indexOf('web-') === 0) {
      const id = key.slice(4);
      const c = WEB_SOURCES.find(function (s) { return s.id === id; });
      return t('source.webPrefix') + (c ? nm(c) : id);
    }
    const d = DESKTOP_SOURCES.find(function (s) { return s.id === key; });
    return d ? nm(d) : String(key);
  }

  function clampNum(v, lo, hi) {
    const n = Number(v);
    if (!isFinite(n)) return lo;
    return Math.min(hi, Math.max(lo, n));
  }

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function hexOk(hex) {
    return typeof hex === 'string' && /^#[0-9a-fA-F]{6}$/.test(hex);
  }

  function loadLang() {
    try {
      const v = localStorage.getItem(LANG_KEY);
      if (v === 'zh' || v === 'en') return v;
    } catch (e) { /* storage unavailable */ }
    return 'zh';
  }

  function saveLang(lang) {
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) { /* ignore */ }
  }

  function fmtClock(ms) {
    const d = new Date(ms);
    const p = function (n) { return String(n).padStart(2, '0'); };
    return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
  }

  function fmtAgo(ts) {
    const n = Number(ts);
    if (!isFinite(n) || n <= 0) return '—';
    const sec = n > 1e12 ? n / 1000 : n;
    let diff = Date.now() / 1000 - sec;
    if (diff < 0) diff = 0;
    if (diff < 3) return t('ago.justNow');
    if (diff < 60) return t('ago.sec', { n: Math.floor(diff) });
    if (diff < 3600) return t('ago.min', { n: Math.floor(diff / 60) });
    if (diff < 86400) return t('ago.hour', { n: Math.floor(diff / 3600) });
    return t('ago.day', { n: Math.floor(diff / 86400) });
  }

  function outputLabel(value) {
    if (value === undefined || value === null || value === '') return t('out.unconfirmed');
    if (value === 'onboard') return t('out.onboard');
    if (value === 'preview') return t('out.preview');
    if (STATE_IDS.indexOf(value) >= 0) return stateName(value);
    return String(value);
  }

  function transportLabel(transport) {
    const tr = String(transport || '').toLowerCase();
    if (tr === 'wired') return t('transport.wired');
    if (tr === '2.4g') return t('transport.24g');
    if (tr === 'usb') return t('transport.usb');
    return '';
  }

  function isOnline() {
    return state.hubReachable === true && !!state.health;
  }

  function errMsg(e) {
    if (!e) return t('error.badResponse');
    return e.message ? e.message : String(e);
  }

  function hashStr(s) {
    let h = 2166136261;
    const str = String(s);
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  /* ============================================================
   * 5. DOM helpers (all text goes through textContent)
   * ============================================================ */

  function append(el, items) {
    for (const item of items) {
      if (item === null || item === undefined || item === false || item === '') continue;
      if (Array.isArray(item)) append(el, item);
      else if (item instanceof Node) el.appendChild(item);
      else el.appendChild(document.createTextNode(String(item)));
    }
  }

  function h(tag, attrs) {
    const el = document.createElement(tag);
    if (attrs) {
      const keys = Object.keys(attrs);
      for (const key of keys) {
        const val = attrs[key];
        if (val === null || val === undefined || val === false) continue;
        if (key === 'class') el.className = val;
        else if (key === 'text') el.textContent = val;
        else if (key === 'style' && typeof val === 'object') {
          for (const sk of Object.keys(val)) {
            if (sk.indexOf('--') === 0) el.style.setProperty(sk, val[sk]);
            else el.style[sk] = val[sk];
          }
        } else if (key === 'dataset' && typeof val === 'object') {
          for (const dk of Object.keys(val)) el.dataset[dk] = val[dk];
        } else if (key.indexOf('on') === 0 && typeof val === 'function') {
          el.addEventListener(key.slice(2).toLowerCase(), val);
        } else if (key === 'for') {
          el.htmlFor = val;
        } else if (key === 'aria-label' || key.indexOf('aria-') === 0 || key.indexOf('data-') === 0 || key === 'role') {
          el.setAttribute(key, val === true ? '' : String(val));
        } else if (key in el) {
          el[key] = val;
        } else {
          el.setAttribute(key, val === true ? '' : String(val));
        }
      }
    }
    const children = Array.prototype.slice.call(arguments, 2);
    append(el, children);
    if (tag === 'select' && attrs && attrs.value !== undefined && attrs.value !== null) {
      el.value = String(attrs.value);
    }
    return el;
  }

  function icon(name, cls) {
    const span = document.createElement('span');
    span.className = 'ico' + (cls ? ' ' + cls : '');
    span.setAttribute('aria-hidden', 'true');
    span.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" focusable="false">' + (ICON_PATHS[name] || '') + '</svg>';
    return span;
  }

  function pageHead(title, sub, actions) {
    return h('div', { class: 'page-head' },
      h('div', null,
        h('h1', { class: 'page-title', text: title }),
        sub ? h('p', { class: 'page-sub', text: sub }) : null),
      actions && actions.length ? h('div', { class: 'page-actions' }, actions) : null);
  }

  function cardHead(title, hint, extra) {
    return h('div', { class: 'card-head' },
      h('div', { class: 'card-head-text' },
        h('h3', { class: 'card-title', text: title }),
        hint ? h('span', { class: 'card-hint', text: hint }) : null),
      extra || null);
  }

  function sectionHead(title, sub) {
    return h('div', { class: 'section-head' },
      h('h2', { class: 'section-title', text: title }),
      sub ? h('span', { class: 'section-sub', text: sub }) : null);
  }

  function makeButton(label, opts) {
    opts = opts || {};
    const b = h('button', {
      type: 'button',
      class: 'btn ' + (opts.cls || ''),
      title: opts.title || null,
      disabled: !!opts.disabled,
      'aria-label': opts.ariaLabel || null
    },
      opts.iconName ? icon(opts.iconName) : null,
      label ? h('span', { text: label }) : null);
    if (opts.onClick) b.addEventListener('click', opts.onClick);
    return b;
  }

  function iconButton(iconName, label, onClick, opts) {
    opts = opts || {};
    const b = h('button', {
      type: 'button',
      class: 'icon-btn ' + (opts.cls || ''),
      title: label,
      'aria-label': label,
      disabled: !!opts.disabled
    }, icon(iconName));
    if (onClick) b.addEventListener('click', onClick);
    return b;
  }

  function segmented(items, current, onSelect, ariaLabel) {
    return h('div', { class: 'segmented', role: 'group', 'aria-label': ariaLabel || null },
      items.map(function (it) {
        const active = String(it.value) === String(current);
        return h('button', {
          type: 'button',
          class: 'seg-btn' + (active ? ' active' : ''),
          'aria-pressed': active ? 'true' : 'false',
          onClick: function (ev) { onSelect(it.value, ev.currentTarget); }
        }, it.label);
      }));
  }

  async function busyRun(key, btn, fn) {
    if (busy.has(key)) return undefined;
    busy.add(key);
    if (btn) {
      btn.classList.add('is-busy');
      btn.setAttribute('aria-busy', 'true');
    }
    try {
      return await fn();
    } finally {
      busy.delete(key);
      if (btn) {
        btn.classList.remove('is-busy');
        btn.removeAttribute('aria-busy');
      }
    }
  }

  /* ============================================================
   * 6. API, toasts, clipboard
   * ============================================================ */

  async function api(path, opts) {
    opts = opts || {};
    const controller = new AbortController();
    const timeout = opts.timeout || 8000;
    const timer = setTimeout(function () { controller.abort(); }, timeout);
    const init = {
      method: opts.method || 'GET',
      cache: 'no-store',
      signal: controller.signal,
      headers: { 'Accept': 'application/json' }
    };
    if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch (e) {
      if (e && e.name === 'AbortError') throw new Error(t('error.timeout'));
      throw new Error(t('error.network'));
    } finally {
      clearTimeout(timer);
    }
    let text = '';
    try { text = await res.text(); } catch (e) { text = ''; }
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch (e) { data = null; }
    }
    if (!res.ok) {
      let msg = (data && (data.error || data.message)) ? String(data.error || data.message) : ('HTTP ' + res.status);
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    if (data === null) {
      if (text) throw new Error(t('error.badResponse'));
      data = {};
    }
    return data;
  }

  function toast(message, type, opts) {
    opts = opts || {};
    const now = Date.now();
    if (message === lastToast.msg && now - lastToast.at < 800) return;
    lastToast = { msg: message, at: now };
    const container = document.getElementById('toasts');
    if (!container) return;
    while (container.children.length >= 4) container.firstElementChild.remove();
    const kind = type || 'info';
    const el = h('div', { class: 'toast ' + kind, role: kind === 'error' || kind === 'warn' ? 'alert' : 'status' },
      icon(kind === 'error' || kind === 'warn' ? 'alert' : kind === 'success' ? 'check' : 'info'),
      h('div', { class: 'toast-msg', text: message }),
      h('button', { type: 'button', class: 'toast-x', 'aria-label': t('a11y.dismiss'), text: '×' }));
    const remove = function () {
      if (!el.isConnected) return;
      el.classList.add('toast-out');
      setTimeout(function () { el.remove(); }, 220);
    };
    el.querySelector('.toast-x').addEventListener('click', remove);
    container.appendChild(el);
    setTimeout(remove, opts.duration || (kind === 'error' ? 6500 : kind === 'warn' ? 5200 : 3600));
  }

  async function copyText(text) {
    const value = String(text === undefined || text === null ? '' : text);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(value);
        return true;
      }
    } catch (e) { /* fall through to legacy copy */ }
    try {
      const ta = document.createElement('textarea');
      ta.value = value;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      ta.style.left = '-1000px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, value.length);
      const ok = document.execCommand('copy');
      ta.remove();
      return !!ok;
    } catch (e) {
      return false;
    }
  }

  async function copyWithToast(text, btn, key, okMsg) {
    await busyRun('copy:' + key, btn, async function () {
      const ok = await copyText(text);
      if (ok) toast(okMsg || t('src.copied'), 'success', { duration: 1700 });
      else toast(t('src.copyFail'), 'error');
    });
  }

  /* ============================================================
   * 7. Color + matrix rendering (illustrative client-side preview)
   * ============================================================ */

  function hexToRgb(hex) {
    if (!hexOk(hex)) return [0, 0, 0];
    return [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];
  }

  function mixRgb(a, b, k) {
    const kk = clampNum(k, 0, 1);
    return [
      Math.round(a[0] + (b[0] - a[0]) * kk),
      Math.round(a[1] + (b[1] - a[1]) * kk),
      Math.round(a[2] + (b[2] - a[2]) * kk)
    ];
  }

  function hslToRgb(h, s, l) {
    const hh = (((h % 360) + 360) % 360) / 360;
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
    const p = 2 * l - q;
    const f = function (tt) {
      let x = tt;
      if (x < 0) x += 1;
      if (x > 1) x -= 1;
      if (x < 1 / 6) return p + (q - p) * 6 * x;
      if (x < 0.5) return q;
      if (x < 2 / 3) return p + (q - p) * (2 / 3 - x) * 6;
      return p;
    };
    return [Math.round(f(hh + 1 / 3) * 255), Math.round(f(hh) * 255), Math.round(f(hh - 1 / 3) * 255)];
  }

  function effectivePeriod(style) {
    return clampNum((Number(style.periodSec) || 2) / (Number(style.speedScale) || 1), 0.3, 30);
  }

  function phaseTime(style, t, p) {
    const dir = style.direction || 'forward';
    if (dir === 'pingpong') return 2 * Math.asin(Math.sin((2 * Math.PI * t) / p));
    const sign = dir === 'reverse' ? -1 : 1;
    return (sign * 2 * Math.PI * t) / p;
  }

  function colorForStyle(style, t, row, col) {
    const p = effectivePeriod(style);
    const primary = hexToRgb(style.primaryHex);
    const secondary = hexToRgb(style.secondaryHex);
    const mode = style.colorMode || 'signature';
    if (mode === 'rainbow') {
      const hue = (t / p) * 120 + (row + col) * 24;
      return hslToRgb(hue, 0.95, 0.62);
    }
    if (mode === 'neon') {
      const cycle = [[255, 28, 247], [0, 245, 255], [138, 43, 226], [57, 255, 20]];
      const idx = (Math.floor((t / p) * 3) + row + col * 2) % cycle.length;
      return cycle[idx];
    }
    if (mode === 'custom') {
      return mixRgb(primary, secondary, (row + col) / 10);
    }
    const g = 0.5 + 0.5 * Math.sin(row * 0.8 + col * 0.55 + (t / p) * 0.8);
    return mixRgb(primary, secondary, g);
  }

  function staticRows() {
    const ext = state.catalog && state.catalog.staticRows;
    if (ext && typeof ext === 'object') return Object.assign({}, STATIC_ROWS, ext);
    return STATIC_ROWS;
  }

  function maskRowsForPattern(id) {
    const all = staticRows();
    const rows = all[id] || STATIC_ROWS[id];
    return Array.isArray(rows) ? rows : null;
  }

  function maskValue(rows, row, col) {
    if (!Array.isArray(rows)) return 0;
    const line = rows[row];
    if (typeof line !== 'string') return 0;
    const ch = line.charAt(col);
    if (ch === 'W') return 1;
    if (ch === '#') return 0.74;
    if (ch === '+') return 0.38;
    return 0;
  }

  function hashMask(seed) {
    const rows = [];
    for (let r = 0; r < 6; r++) {
      let line = '';
      for (let c = 0; c < 6; c++) {
        const v = hashStr(seed + ':' + r + ':' + c) % 5;
        line += v === 0 ? '.' : (v < 3 ? '+' : (v === 4 ? '#' : 'W'));
      }
      rows.push(line);
    }
    return rows;
  }

  function presetRows(mode) {
    const n = Number(mode) || 0;
    if (n === 0) return null;
    // Illustrative only: real preset artwork is rendered by the keyboard firmware.
    const map = { 1: 'pixel_ghost', 5: 'icon_terminal', 10: 'mood_sun' };
    if (n === 2) return ['#.....', '.#....', '..#...', '...#..', '....#.', '.....+'];
    if (n === 6) return STATIC_ROWS.logo_gemini;
    if (map[n] && STATIC_ROWS[map[n]]) return STATIC_ROWS[map[n]];
    return hashMask('preset:' + n);
  }

  function motionMod(style, t, row, col, w) {
    const m = style.motionStyle || 'normal';
    if (m === 'normal') return 1;
    const dist = Math.sqrt((row - 2.5) * (row - 2.5) + (col - 2.5) * (col - 2.5));
    switch (m) {
      case 'breathe': return 0.74 + 0.26 * Math.sin(w);
      case 'pulse': return 0.68 + 0.32 * Math.abs(Math.sin(w));
      case 'sparkle': return 0.72 + 0.28 * Math.sin(w * 3 + row * 2.1 + col * 1.7);
      case 'wave': return 0.62 + 0.38 * Math.sin(w + (row + col) * 0.55);
      case 'strobe': return Math.sin(w * 2) > 0 ? 1 : 0.35;
      case 'ripple_out': return 0.58 + 0.42 * Math.sin(w - dist * 1.15);
      case 'ripple_in': return 0.58 + 0.42 * Math.sin(w + dist * 1.15);
      case 'sweep_h': return 0.55 + 0.45 * Math.pow(0.5 + 0.5 * Math.sin(w - col * 0.95), 3);
      case 'sweep_v': return 0.55 + 0.45 * Math.pow(0.5 + 0.5 * Math.sin(w - row * 0.95), 3);
      case 'radar': return 0.5 + 0.5 * Math.pow(0.5 + 0.5 * Math.sin(w + Math.atan2(row - 2.5, col - 2.5) * 2), 2);
      case 'checker': return ((row + col + Math.floor(w / Math.PI)) % 2 + 2) % 2 === 0 ? 1 : 0.45;
      case 'scroll_left': return 0.55 + 0.45 * (0.5 + 0.5 * Math.sin(w - col - row * 0.15));
      case 'scroll_up': return 0.55 + 0.45 * (0.5 + 0.5 * Math.sin(w - row - col * 0.15));
      case 'bounce_v': return 0.5 + 0.5 * Math.abs(Math.sin(w)) * (0.4 + 0.6 * (row / 5));
      case 'shake': return 0.72 + 0.28 * Math.sin(w * 5 + row * 3 + col);
      case 'flicker': return 0.72 + 0.28 * Math.sin(w * 4 + ((row * 3 + col) % 5) * 1.3) * Math.sin(w * 2.3 + row);
      case 'aurora_tint': return 0.7 + 0.3 * Math.sin(w + row * 0.6 + col * 0.4);
      case 'curtain_open': return Math.abs(Math.sin(w)) > Math.abs(col - 2.5) / 3 ? 1 : 0.3;
      case 'glitch': return Math.sin(w * 7 + row * 5) > 0.6 ? 0.28 : 0.86 + 0.14 * Math.sin(w * 3 + col);
      default: return 1;
    }
  }

  function effectIntensity(id, style, t, row, col, w) {
    const p = effectivePeriod(style);
    const cx = col - 2.5;
    const cy = row - 2.5;
    const mask = EFFECT_MASKS[id];
    const base = mask ? maskValue(mask, row, col) : 0;

    switch (id) {
      case 'thinking_wave':
        return 0.18 + 0.82 * (0.5 + 0.5 * Math.sin(w + col * 1.05)) * (0.6 + 0.4 * Math.sin(w * 0.5 + row * 0.8));
      case 'orbit_dots': {
        const r = Math.sqrt(cx * cx + cy * cy);
        const ring = Math.abs(r - 2.15) < 0.55 ? 0.22 : 0;
        const d1 = Math.sqrt((cx - 2.15 * Math.cos(w)) * (cx - 2.15 * Math.cos(w)) + (cy - 2.15 * Math.sin(w)) * (cy - 2.15 * Math.sin(w)));
        const d2 = Math.sqrt((cx + 2.15 * Math.cos(w)) * (cx + 2.15 * Math.cos(w)) + (cy + 2.15 * Math.sin(w)) * (cy + 2.15 * Math.sin(w)));
        const dot = Math.max(clampNum(1 - d1 / 0.9, 0, 1), clampNum(1 - d2 / 0.9, 0, 1));
        return Math.max(ring, dot);
      }
      case 'spinner_ring': {
        const r = Math.sqrt(cx * cx + cy * cy);
        if (Math.abs(r - 2.1) > 0.95) return 0.05;
        const a = Math.atan2(cy, cx);
        return 0.25 + 0.75 * Math.pow(0.5 + 0.5 * Math.sin(a * 2 - w * 2), 2);
      }
      case 'matrix_rain': {
        const speed = 3.2 / p;
        const head = (t * speed * 3 + col * 1.7) % 7;
        const dist = head - row;
        if (dist >= 0 && dist < 1.2) return 1;
        if (dist >= 1.2 && dist < 4) return Math.max(0.05, 0.55 - (dist - 1.2) * 0.14);
        return 0.05;
      }
      case 'audio_eq': {
        const level = 2.6 + 2.2 * Math.sin(w * 1.7 + col * 0.9);
        return row >= 6 - Math.round(level) ? 0.95 : 0.07;
      }
      case 'radar_sweep': {
        const r = Math.sqrt(cx * cx + cy * cy);
        if (r > 3.1) return 0.03;
        const a = Math.atan2(cy, cx);
        const sweep = ((w % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
        let d = (sweep - a) % (2 * Math.PI);
        if (d < 0) d += 2 * Math.PI;
        return 0.1 + 0.9 * Math.exp(-d * 1.6) * (0.5 + 0.5 * Math.cos(r * 0.9));
      }
      default: {
        if (mask) {
          const pulse = 0.55 + 0.45 * (0.5 + 0.5 * Math.sin(w + (row + col) * 0.35));
          return base * pulse;
        }
        const hh = hashStr(id);
        return 0.15 + 0.85 * (0.5 + 0.5 * Math.sin(w + row * (0.8 + (hh % 5) * 0.1) + col * (0.5 + ((hh >> 3) % 4) * 0.1)));
      }
    }
  }

  function blankFrame() {
    return new Array(36).fill('#000000');
  }

  function normalizeFrames(frames) {
    if (!Array.isArray(frames) || !frames.length) return [blankFrame()];
    return frames.slice(0, 4).map(function (frame) {
      const out = [];
      const arr = Array.isArray(frame) ? frame : [];
      for (let i = 0; i < 36; i++) out.push(hexOk(arr[i]) ? arr[i].toUpperCase() : '#000000');
      return out;
    });
  }

  function templateFrame(patternId, primary, secondary) {
    const rows = STATIC_ROWS[patternId] || STATIC_ROWS.logo_gemini;
    const out = [];
    for (let r = 0; r < 6; r++) {
      for (let c = 0; c < 6; c++) {
        const ch = (rows[r] || '......').charAt(c);
        if (ch === 'W') out.push('#FFFFFF');
        else if (ch === '#') out.push(hexOk(primary) ? primary.toUpperCase() : '#8A5CFF');
        else if (ch === '+') out.push(hexOk(secondary) ? secondary.toUpperCase() : '#38BDF8');
        else out.push('#000000');
      }
    }
    return out;
  }

  function frameColorAt(frames, fi, cellIdx) {
    const frame = frames[fi];
    const v = Array.isArray(frame) ? frame[cellIdx] : null;
    return hexOk(v) ? v : '#000000';
  }

  function paintMatrix(cells, style, t, override) {
    const rawKind = override ? override.kind : style.kind;
    const kind = rawKind === 'random' || !rawKind ? 'effect' : rawKind;
    const brightness = clampNum(style.brightness, 0, 100) / 100;
    const p = effectivePeriod(style);
    const w = phaseTime(style, t, p);
    let customFrames = null;
    if (kind === 'custom') {
      customFrames = (Array.isArray(style.customFrames) && style.customFrames.length) ? style.customFrames : [blankFrame()];
    }
    for (let i = 0; i < 36; i++) {
      const row = Math.floor(i / 6);
      const col = i % 6;
      let rgb;
      let k;
      if (kind === 'custom') {
        const fi = customFrames.length > 1 ? Math.floor(t / p) % customFrames.length : 0;
        rgb = hexToRgb(frameColorAt(customFrames, fi, i));
        k = brightness * clampNum(motionMod(style, t, row, col, w), 0.25, 1);
      } else if (kind === 'preset') {
        const rows = presetRows(Number(style.presetMode) || 0);
        const base = rows ? maskValue(rows, row, col) : 0;
        const breath = base > 0 ? 0.72 + 0.28 * Math.sin(w) : 0;
        rgb = mixRgb(hexToRgb(style.primaryHex), hexToRgb(style.secondaryHex), (row + col) / 10);
        if (base >= 1) rgb = mixRgb(rgb, [255, 255, 255], 0.35);
        k = brightness * base * breath;
      } else {
        let inten;
        if (kind === 'static') {
          const id = override ? override.id : style.staticPattern;
          const rows = maskRowsForPattern(id) || hashMask('static:' + id);
          inten = maskValue(rows, row, col);
          if (inten === 0) inten = 0.025;
          else inten = clampNum(inten * motionMod(style, t, row, col, w), 0, 1);
        } else {
          const id = override ? override.id : style.effect;
          inten = effectIntensity(id, style, t, row, col, w);
          inten = clampNum(inten * clampNum(motionMod(style, t, row, col, w), 0.25, 1), 0, 1);
        }
        rgb = colorForStyle(style, t, row, col);
        k = brightness * inten;
      }
      const kk = clampNum(k, 0, 1);
      const r = Math.round(7 + (rgb[0] - 7) * kk);
      const g = Math.round(10 + (rgb[1] - 10) * kk);
      const b = Math.round(19 + (rgb[2] - 19) * kk);
      const css = 'rgb(' + r + ',' + g + ',' + b + ')';
      const cell = cells[i];
      if (cell && cell._bg !== css) {
        cell.style.backgroundColor = css;
        cell._bg = css;
        cell.style.boxShadow = kk > 0.55 ? '0 0 10px rgba(' + r + ',' + g + ',' + b + ',0.5)' : 'none';
      }
    }
  }

  function createMatrixEl() {
    const el = h('div', { class: 'mx', 'aria-hidden': 'true' });
    const cells = [];
    for (let i = 0; i < 36; i++) {
      const c = h('div', { class: 'mx-cell' });
      cells.push(c);
      el.appendChild(c);
    }
    return { el: el, cells: cells };
  }

  function poolCandidates(poolName) {
    const effects = EFFECTS.map(function (e) { return { kind: 'effect', id: e.id }; });
    const statics = STATICS.map(function (s) { return { kind: 'static', id: s.id }; });
    if (poolName === 'dynamic20') return effects;
    if (poolName === 'static10') return statics;
    if (poolName === 'ai_logos') {
      return effects.filter(function (e) { return e.id.indexOf('ai_') === 0; })
        .concat(statics.filter(function (s) { return s.id.indexOf('logo_') === 0; }));
    }
    return effects.concat(statics);
  }

  function startMatrixPlayer(gridEl, getStyle) {
    const cells = Array.prototype.slice.call(gridEl.children);
    let stopped = false;
    let raf = 0;
    let lastPaint = 0;
    const startTime = performance.now();
    let randomPick = null;
    let randomNext = Infinity;

    function pickFrom(pool) {
      const list = poolCandidates(pool);
      if (!list.length) return { kind: 'effect', id: 'ai_gemini_star' };
      return list[Math.floor(Math.random() * list.length)];
    }

    function frame(now) {
      if (stopped) return;
      raf = requestAnimationFrame(frame);
      if (now - lastPaint < 70) return;
      lastPaint = now;
      const style = getStyle();
      if (!style) return;
      const t2 = (now - startTime) / 1000;
      let override = null;
      if (style.kind === 'random') {
        const pool = style.randomPool || 'all30';
        const sec = clampNum(style.randomSwitchSec, 0, 60);
        if (!randomPick || randomPick.pool !== pool) {
          const first = pickFrom(pool);
          randomPick = { kind: first.kind, id: first.id, pool: pool };
          randomNext = sec > 0 ? t2 + sec : Infinity;
        }
        if (sec > 0 && randomNext === Infinity) randomNext = t2 + sec;
        if (sec > 0 && t2 >= randomNext) {
          let next = pickFrom(pool);
          for (let attempt = 0; attempt < 4 && next.kind === randomPick.kind && next.id === randomPick.id; attempt++) next = pickFrom(pool);
          randomPick.kind = next.kind;
          randomPick.id = next.id;
          randomNext = t2 + sec;
        }
        override = { kind: randomPick.kind, id: randomPick.id };
      } else {
        randomPick = null;
        randomNext = Infinity;
      }
      paintMatrix(cells, style, t2, override);
    }
    raf = requestAnimationFrame(frame);
    return function stop() {
      stopped = true;
      cancelAnimationFrame(raf);
    };
  }

  function makeThumb(rows, style) {
    const el = h('div', { class: 'thumb', 'aria-hidden': 'true' });
    const mask = Array.isArray(rows) ? rows : [];
    for (let i = 0; i < 36; i++) {
      const row = Math.floor(i / 6);
      const col = i % 6;
      const ch = (mask[row] || '......').charAt(col);
      const inten = maskValue(mask, row, col);
      if (inten <= 0) {
        el.appendChild(h('span', { class: 'thumb-cell' }));
        continue;
      }
      let rgb = colorForStyle(style, 0.4, row, col);
      if (ch === 'W') rgb = mixRgb(rgb, [255, 255, 255], 0.6);
      else if (ch === '#') rgb = mixRgb(rgb, [255, 255, 255], 0.16);
      else if (ch === '+') rgb = mixRgb(rgb, [0, 0, 0], 0.25);
      const alpha = (0.35 + inten * 0.65).toFixed(2);
      el.appendChild(h('span', {
        class: 'thumb-cell',
        style: { backgroundColor: 'rgba(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ',' + alpha + ')' }
      }));
    }
    return el;
  }

  function effectThumbRows(effectId) {
    return EFFECT_MASKS[effectId] || hashMask('effect:' + effectId);
  }

  function presetOptions() {
    const map = new Map();
    PRESETS_FALLBACK.forEach(function (p) {
      map.set(Number(p.mode), { mode: Number(p.mode), zh: p.zh, en: p.en });
    });
    const cat = state.catalog && Array.isArray(state.catalog.presets) ? state.catalog.presets : [];
    cat.forEach(function (p) {
      const mode = Number(p && p.mode);
      if (!isFinite(mode)) return;
      const prev = map.get(mode) || { zh: t('lt.presetN', { n: mode }), en: t('lt.presetN', { n: mode }) };
      map.set(mode, {
        mode: mode,
        zh: (p && p.nameZh) ? String(p.nameZh) : prev.zh,
        en: (p && p.nameEn) ? String(p.nameEn) : prev.en
      });
    });
    return Array.from(map.values()).sort(function (a, b) { return a.mode - b.mode; });
  }

  function presetName(mode) {
    const n = Number(mode);
    const found = presetOptions().find(function (p) { return p.mode === n; });
    if (!found) return t('lt.presetN', { n: n });
    return nm(found);
  }

  /* ============================================================
   * 8. LED style model + loaders
   * ============================================================ */

  function baseStyle() {
    return {
      kind: 'effect', effect: 'ai_gemini_star', staticPattern: 'logo_gemini', randomPool: 'all30',
      randomSwitchSec: 12, colorMode: 'signature', primaryHex: '#0078FF', secondaryHex: '#5AD2FF',
      brightness: 95, periodSec: 2, motionStyle: 'normal', direction: 'forward', speedScale: 1,
      rotation: 0, presetMode: 1, speed: 2, customFrames: [blankFrame()]
    };
  }

  // Returns a complete, sanitized style that only contains fields the backend knows.
  function normalizeStyle(raw) {
    const base = baseStyle();
    const src = raw && typeof raw === 'object' ? raw : {};
    const out = base;
    out.kind = ['effect', 'static', 'random', 'preset', 'custom'].indexOf(src.kind) >= 0 ? src.kind : base.kind;
    let effect = typeof src.effect === 'string' ? src.effect : base.effect;
    if (effect === 'star_breath') effect = 'ai_gemini_star';
    out.effect = EFFECTS.some(function (e) { return e.id === effect; }) ? effect : base.effect;
    out.staticPattern = STATICS.some(function (s) { return s.id === src.staticPattern; }) ? src.staticPattern : base.staticPattern;
    out.randomPool = RANDOM_POOLS.some(function (p) { return p.id === src.randomPool; }) ? src.randomPool : base.randomPool;
    out.randomSwitchSec = Math.round(clampNum(src.randomSwitchSec !== undefined ? src.randomSwitchSec : base.randomSwitchSec, 0, 60));
    out.colorMode = COLOR_MODES.some(function (c) { return c.id === src.colorMode; }) ? src.colorMode : base.colorMode;
    out.primaryHex = hexOk(src.primaryHex) ? src.primaryHex.toUpperCase() : base.primaryHex;
    out.secondaryHex = hexOk(src.secondaryHex) ? src.secondaryHex.toUpperCase() : base.secondaryHex;
    out.brightness = Math.round(clampNum(src.brightness !== undefined ? src.brightness : base.brightness, 0, 100));
    out.periodSec = Math.round(clampNum(src.periodSec !== undefined ? src.periodSec : base.periodSec, 0.5, 12) * 10) / 10;
    out.motionStyle = MOTIONS.some(function (m) { return m.id === src.motionStyle; }) ? src.motionStyle : base.motionStyle;
    out.direction = DIRECTIONS.some(function (d) { return d.id === src.direction; }) ? src.direction : base.direction;
    out.speedScale = Math.round(clampNum(src.speedScale !== undefined ? src.speedScale : base.speedScale, 0.15, 3.5) * 100) / 100;
    const deg = src.rotation !== undefined ? Number(src.rotation) : 0;
    out.rotation = isFinite(deg) ? (((Math.round(deg / 90) * 90) % 360) + 360) % 360 : 0;
    out.presetMode = Math.round(clampNum(src.presetMode !== undefined ? src.presetMode : base.presetMode, 0, 255));
    out.speed = Math.round(clampNum(src.speed !== undefined ? src.speed : base.speed, 1, 5));
    out.customFrames = normalizeFrames(src.customFrames);
    return out;
  }

  function defaultStyleFor(sid) {
    let raw = baseStyle();
    if (BUILTIN_STYLE_OVERRIDES[sid]) raw = Object.assign(raw, BUILTIN_STYLE_OVERRIDES[sid]);
    const cat = state.catalog && state.catalog.defaultStyles && state.catalog.defaultStyles[sid];
    if (cat && typeof cat === 'object') raw = Object.assign(raw, cat);
    return normalizeStyle(raw);
  }

  function currentStyle() {
    if (!state.ledStates[state.lightingState]) {
      state.ledStates[state.lightingState] = defaultStyleFor(state.lightingState);
    }
    return state.ledStates[state.lightingState];
  }

  function ledDirtyStates() {
    const dirty = new Set();
    for (const sid of STATE_IDS) {
      const a = state.ledStates[sid];
      const b = state.ledBase[sid];
      if (!a || !b) continue;
      if (JSON.stringify(a) !== JSON.stringify(b)) dirty.add(sid);
    }
    return dirty;
  }

  function applyLedConfig(data) {
    const srcStates = data && data.states && typeof data.states === 'object' ? data.states : {};
    const out = {};
    for (const sid of STATE_IDS) {
      const d = defaultStyleFor(sid);
      const remote = srcStates[sid] && typeof srcStates[sid] === 'object' ? srcStates[sid] : {};
      out[sid] = normalizeStyle(Object.assign({}, d, remote));
    }
    state.ledStates = out;
    state.ledBase = clone(out);
    const rev = data && data._revision;
    if (typeof rev === 'number' && isFinite(rev)) state.ledRevision = Math.floor(rev);
  }

  async function loadCatalog() {
    if (state.catalog || state.catalogLoading) return;
    state.catalogLoading = true;
    try {
      const data = await api('/catalog', { timeout: 6000 });
      if (data && typeof data === 'object' && !Array.isArray(data)) {
        state.catalog = data;
        state.catalogError = '';
      } else {
        state.catalogError = t('error.badResponse');
      }
    } catch (e) {
      state.catalogError = errMsg(e);
    } finally {
      state.catalogLoading = false;
    }
  }

  async function loadSetupInfo() {
    if (state.setupLoading) return;
    state.setupLoading = true;
    state.setupError = '';
    try {
      const data = await api('/setup-info', { timeout: 6000 });
      if (!data || typeof data !== 'object') throw new Error(t('error.badResponse'));
      state.setupInfo = data;
      state.setupError = '';
    } catch (e) {
      state.setupError = errMsg(e);
    } finally {
      state.setupLoading = false;
    }
  }

  async function loadHubConfig() {
    try {
      const data = await api('/hub-config');
      if (data && typeof data === 'object' && !Array.isArray(data)) {
        state.hubConfig = data;
        state.hubConfigJson = JSON.stringify(data);
      }
    } catch (e) { /* /health carries hubConfig as well */ }
  }

  async function postHubConfig(patch) {
    state.pendingHubSaves++;
    try {
      const res = await api('/hub-config', { method: 'POST', body: patch });
      if (!res || typeof res !== 'object' || Array.isArray(res)) throw new Error(t('error.badResponse'));
      state.hubConfig = res;
      state.hubConfigJson = JSON.stringify(res);
      if (state.health) state.health = Object.assign({}, state.health, { hubConfig: res });
      return res;
    } finally {
      state.pendingHubSaves = Math.max(0, state.pendingHubSaves - 1);
    }
  }

  async function loadLed(opts) {
    opts = opts || {};
    if (state.ledLoading) return;
    state.ledLoading = true;
    if (!opts.silent) {
      state.ledError = '';
      if (state.tab === 'lighting' && state.booted) renderPage();
    }
    try {
      if (!state.catalog) await loadCatalog();
      const data = await api('/led-config');
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error(t('error.badResponse'));
      applyLedConfig(data);
      state.ledLoaded = true;
      state.ledError = '';
    } catch (e) {
      state.ledError = errMsg(e);
      if (!opts.silent) toast(t('toast.ledLoadFail') + state.ledError, 'error');
    } finally {
      state.ledLoading = false;
      if (state.tab === 'lighting' && state.booted) renderPage();
    }
  }

  async function loadRules() {
    if (state.rulesLoading) return;
    state.rulesLoading = true;
    state.rulesError = '';
    if (state.tab === 'keys' && state.booted) renderPage();
    try {
      const data = await api('/rules');
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error(t('error.badResponse'));
      state.rulesLoaded = true;
      state.rulesText = JSON.stringify(data, null, 2);
      state.rulesBaseText = state.rulesText;
      state.rulesError = '';
    } catch (e) {
      state.rulesError = errMsg(e);
    } finally {
      state.rulesLoading = false;
      if (state.tab === 'keys' && state.booted) renderPage();
    }
  }

  async function pollHealth() {
    if (healthInFlight) return;
    healthInFlight = true;
    try {
      const data = await api('/health', { timeout: 3200 });
      if (!data || typeof data !== 'object' || data.ok === false) throw new Error(t('error.badResponse'));
      const prevReach = state.hubReachable;
      state.hubReachable = true;
      state.health = data;
      state.healthAt = Date.now();
      let cfgChanged = false;
      if (data.hubConfig && state.pendingHubSaves === 0 && typeof data.hubConfig === 'object') {
        const nextJson = JSON.stringify(data.hubConfig);
        if (nextJson !== state.hubConfigJson) cfgChanged = true;
        state.hubConfig = data.hubConfig;
        state.hubConfigJson = nextJson;
      }
      if (prevReach === false) toast(t('toast.hubBack'), 'success');
      onHealthUpdated(cfgChanged);
    } catch (e) {
      const prevReach = state.hubReachable;
      state.hubReachable = false;
      state.health = null;
      state.healthAt = Date.now();
      if (prevReach !== false) toast(t('toast.hubOffline'), 'error');
      onHealthUpdated(false);
    } finally {
      healthInFlight = false;
    }
  }

  function onHealthUpdated(cfgChanged) {
    updateHeader();
    if (!state.booted) return;
    if (state.tab === 'overview') refreshOverview(false);
    else if (state.tab === 'setup') updateSetupHealthPanel();
    else if (state.tab === 'sources' && cfgChanged) renderPage();
  }

  function overviewSig() {
    return JSON.stringify(state.health) + '|' + Math.floor(Date.now() / 10000) + '|' + state.lang;
  }

  function refreshOverview(force) {
    if (state.tab !== 'overview' || !state.booted) return;
    const sig = overviewSig();
    if (!force && sig === lastOverviewSig) return;
    lastOverviewSig = sig;
    renderPage();
  }

  /* ============================================================
   * 9. Shell: static texts, header, navigation, teardown
   * ============================================================ */

  function applyStaticTexts() {
    document.documentElement.lang = state.lang === 'zh' ? 'zh-CN' : 'en';
    document.title = t('meta.title');
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      el.textContent = t(el.getAttribute('data-i18n'));
    });
    document.querySelectorAll('[data-i18n-aria]').forEach(function (el) {
      el.setAttribute('aria-label', t(el.getAttribute('data-i18n-aria')));
    });
    document.querySelectorAll('[data-i18n-title]').forEach(function (el) {
      el.setAttribute('title', t(el.getAttribute('data-i18n-title')));
    });
    document.querySelectorAll('.lang-btn').forEach(function (b) {
      const on = b.getAttribute('data-lang') === state.lang;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  function updateHeader() {
    const pill = document.getElementById('connPill');
    const text = document.getElementById('connText');
    const online = isOnline();
    const offline = state.hubReachable === false;
    if (pill) {
      pill.classList.toggle('online', online);
      pill.classList.toggle('offline', offline);
      pill.classList.toggle('checking', !online && !offline);
    }
    if (text) text.textContent = online ? t('conn.online') : (offline ? t('conn.offline') : t('conn.checking'));
    document.querySelectorAll('.nav-btn').forEach(function (b) {
      const on = b.getAttribute('data-tab') === state.tab;
      b.classList.toggle('active', on);
      if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
    const rev = document.getElementById('footerRev');
    if (rev) {
      const r = state.health && state.health.ledRevision;
      rev.textContent = (r === undefined || r === null) ? '' : t('footer.rev', { n: r });
    }
  }

  function teardownPage() {
    if (pageCleanup.length) {
      const fns = pageCleanup;
      pageCleanup = [];
      for (const fn of fns) {
        try { fn(); } catch (e) { /* ignore */ }
      }
    }
    healthPanel = null;
  }

  function onPageCleanup(fn) {
    if (typeof fn === 'function') pageCleanup.push(fn);
  }

  function renderPage() {
    teardownPage();
    const view = document.getElementById('view');
    if (!view) return;
    view.textContent = '';
    switch (state.tab) {
      case 'overview': renderOverview(view); break;
      case 'lighting': renderLighting(view); break;
      case 'sources': renderSources(view); break;
      case 'keys': renderKeys(view); break;
      case 'setup': renderSetup(view); break;
      default: renderOverview(view);
    }
  }

  function onEnterTab(tab) {
    if (tab === 'lighting') {
      if (!state.ledLoaded && !state.ledLoading) {
        loadLed();
      } else if (state.ledLoaded && state.health && typeof state.health.ledRevision === 'number' &&
                 state.health.ledRevision > state.ledRevision && ledDirtyStates().size === 0) {
        loadLed({ silent: true });
      }
    } else if (tab === 'keys') {
      if (!state.rulesLoaded && !state.rulesLoading && !state.rulesError) loadRules();
    } else if (tab === 'sources') {
      if (!state.setupInfo && !state.setupLoading) {
        loadSetupInfo().then(function () { if (state.tab === 'sources') renderPage(); });
      }
      if (!state.hubConfig) {
        loadHubConfig().then(function () { if (state.tab === 'sources' && state.hubConfig) renderPage(); });
      }
    }
  }

  function go(tab, opts) {
    opts = opts || {};
    if (TABS.indexOf(tab) < 0) tab = 'overview';
    if (state.tab === tab && !opts.force) return;
    const changed = state.tab !== tab;
    state.tab = tab;
    if (!opts.fromHash) {
      try {
        if (location.hash !== '#' + tab) history.replaceState(null, '', '#' + tab);
      } catch (e) { /* restricted context */ }
    }
    updateHeader();
    renderPage();
    if (changed && state.booted) window.scrollTo(0, 0);
    if (changed || opts.enter) onEnterTab(tab);
  }

  function setLang(lang) {
    if (lang !== 'zh' && lang !== 'en') return;
    if (lang === state.lang) return;
    state.lang = lang;
    saveLang(lang);
    applyStaticTexts();
    updateHeader();
    lastOverviewSig = '';
    if (state.booted) renderPage();
  }

  function bindShell() {
    document.querySelectorAll('.nav-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { go(btn.getAttribute('data-tab')); });
    });
    document.querySelectorAll('.lang-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { setLang(btn.getAttribute('data-lang')); });
    });
    const skip = document.querySelector('.skip-link');
    if (skip) {
      skip.addEventListener('click', function (ev) {
        ev.preventDefault();
        const v = document.getElementById('view');
        if (v) v.focus();
      });
    }
    window.addEventListener('hashchange', function () {
      const tab = location.hash.replace(/^#/, '');
      if (TABS.indexOf(tab) >= 0 && tab !== state.tab) go(tab, { fromHash: true });
    });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && state.booted) pollHealth();
    });
  }

  /* ============================================================
   * 10. Overview page
   * ============================================================ */

  function metricCard(iconName, label, value, sub, stateKind) {
    return h('div', { class: 'metric' },
      h('div', { class: 'metric-top' },
        icon(iconName),
        h('span', { text: label }),
        h('span', { class: 'metric-dot ' + (stateKind || 'idle'), 'aria-hidden': 'true' })),
      h('div', { class: 'metric-value', text: value }),
      sub ? h('div', { class: 'metric-sub', text: sub }) : null);
  }

  function stateBadgeClass(st) {
    if (st === 'thinking' || st === 'running') return ' badge-accent';
    if (st === 'confirm') return ' badge-warn';
    if (st === 'error') return ' badge-bad';
    if (st === 'success') return ' badge-ok';
    return '';
  }

  function savedStyleForResolved(resolved) {
    const id = STATE_IDS.indexOf(resolved) >= 0 ? resolved : 'idle';
    if (state.ledLoaded && state.ledBase[id]) return clone(state.ledBase[id]);
    return defaultStyleFor(id);
  }

  function renderOverview(view) {
    const wrap = h('div', { class: 'page-inner' });
    const checking = state.hubReachable === null && !state.health;
    const offline = state.hubReachable === false;
    const health = state.health;
    const online = isOnline();
    const cfg = (health && health.hubConfig) || state.hubConfig || {};
    const mode = cfg.linkageMode || 'smart';
    const hw = (health && health.hardware) || {};

    const refreshBtn = makeButton(t('ov.refresh'), {
      cls: 'btn-ghost btn-sm', iconName: 'refresh',
      onClick: function (ev) {
        busyRun('ov:refresh', ev.currentTarget, async function () {
          await pollHealth();
          if (isOnline()) toast(t('ov.refreshed'), 'success', { duration: 1600 });
        });
      }
    });
    wrap.appendChild(pageHead(t('ov.title'), t('ov.sub'), [refreshBtn]));

    if (checking) {
      wrap.appendChild(h('div', { class: 'card' },
        h('div', { class: 'loading-card' }, h('div', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: t('ov.checkingTitle') })),
        h('p', { class: 'hint', style: { textAlign: 'center', marginTop: '-8px' }, text: t('ov.checkingBody') })));
      lastOverviewSig = overviewSig();
      view.appendChild(wrap);
      return;
    }

    if (offline) {
      wrap.appendChild(h('div', { class: 'notice notice-bad' }, icon('alert'),
        h('div', null, h('strong', { text: t('ov.offlineTitle') }), h('div', { class: 'muted', text: t('ov.offlineBody') }))));
    }

    const connected = hw.connected === true;
    let keyboardValue;
    if (connected) {
      keyboardValue = transportLabel(hw.transport) || t('transport.usb');
      if (hw.pid !== undefined && hw.pid !== null && isFinite(Number(hw.pid))) {
        keyboardValue += ' · ' + t('ov.pid', { pid: Number(hw.pid).toString(16).toUpperCase().padStart(4, '0') });
      }
    } else if (hw.connected === false) {
      keyboardValue = t('val.notConnected');
    } else {
      keyboardValue = online ? t('val.detecting') : t('val.unknown');
    }
    const hwSub = connected ? '' : (hw.error ? t('ov.hardwareError', { e: String(hw.error) }) : '');

    const winner = health && health.winner ? String(health.winner) : '';
    const resolved = health && health.resolved ? String(health.resolved) : 'idle';
    const lastEmitted = health && health.lastEmitted !== undefined && health.lastEmitted !== null ? String(health.lastEmitted) : '';
    const output = health && health.output !== undefined && health.output !== null ? String(health.output) : '';

    wrap.appendChild(h('div', { class: 'metric-grid' },
      metricCard('antenna', t('metric.hub'), online ? t('val.online') : (offline ? t('val.offline') : t('val.detecting')), t('ov.hubAddr'), online ? 'ok' : (offline ? 'bad' : 'idle')),
      metricCard('keyboard', t('metric.keyboard'), keyboardValue, hwSub, hw.connected === true ? 'ok' : (hw.connected === false ? 'bad' : 'idle')),
      metricCard('sparkles', t('metric.ai'), online ? stateName(resolved) : '—', winner ? t('ov.winner', { v: sourceLabel(winner) }) : t('ov.noWinner'), online ? 'ok' : 'idle'),
      metricCard('monitor', t('metric.output'), outputLabel(lastEmitted), t('ov.outputSub', { v: lastEmitted || '—', o: output || '—' }), online ? 'ok' : 'idle'),
      metricCard('cpu', t('metric.daemon'), online ? (health.daemonAlive ? t('val.running') : t('val.stopped')) : '—',
        (health && health.ledRevision !== undefined && health.ledRevision !== null) ? t('ov.rev', { n: health.ledRevision }) : '',
        online ? (health.daemonAlive ? 'ok' : 'bad') : 'idle')));

    /* ----- hero ----- */
    const heroStyle = output === 'onboard' ? defaultStyleFor('idle') : savedStyleForResolved(resolved);
    const matrix = createMatrixEl();
    if (online) {
      const stop = startMatrixPlayer(matrix.el, function () { return heroStyle; });
      onPageCleanup(stop);
    }
    const heroActiveChip = online && output !== 'onboard' && output !== 'preview';
    const heroActions = h('div', { class: 'hero-actions' },
      makeButton(t('ov.release'), {
        cls: 'btn-sm', iconName: 'power', title: t('ov.releaseTitle'), disabled: !online,
        onClick: function (ev) { releaseToFirmware(ev.currentTarget); }
      }),
      h('span', { class: 'divider-v', 'aria-hidden': 'true' }),
      STATE_IDS.map(function (sid) {
        const active = heroActiveChip && resolved === sid;
        return h('button', {
          type: 'button', class: 'chip-btn' + (active ? ' active' : ''), disabled: !online,
          'aria-pressed': active ? 'true' : 'false',
          onClick: function (ev) { forceState(sid, ev.currentTarget); }
        }, stateName(sid));
      }));
    wrap.appendChild(h('div', { class: 'card hero' },
      h('div', { class: 'hero-visual' },
        h('div', { class: 'mx-rot', style: { transform: 'rotate(' + heroStyle.rotation + 'deg)' } }, matrix.el)),
      h('div', { class: 'hero-body' },
        h('div', { class: 'eyebrow', text: t('ov.heroLive') }),
        h('div', { class: 'hero-state', text: online ? stateName(resolved) : '—' }),
        h('div', { class: 'badge-row' },
          online ? h('span', { class: 'badge badge-accent' }, icon('antenna'), winner ? sourceLabel(winner) : t('ov.noWinner')) : null,
          online ? h('span', { class: 'badge' }, icon('monitor'), outputLabel(output || lastEmitted)) : null),
        h('div', { class: 'hero-hint', text: t('ov.heroHint') }),
        heroActions)));

    /* ----- linkage modes ----- */
    wrap.appendChild(sectionHead(t('ov.linkTitle'), t('ov.linkSub')));
    wrap.appendChild(h('div', { class: 'mode-grid' }, LINKAGE_MODES.map(function (m) {
      const active = mode === m.id;
      return h('button', {
        type: 'button', class: 'mode-card' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false',
        disabled: !online || !cfg.linkageMode,
        onClick: function (ev) { setLinkageMode(m.id, ev.currentTarget); }
      },
        h('span', { class: 'mode-card-top' },
          h('span', { class: 'mode-name' }, icon(m.icon), h('span', { text: t(m.labelKey) })),
          h('span', { class: 'mode-check', 'aria-hidden': 'true' }, icon('check'))),
        h('span', { class: 'mode-desc', text: t(m.descKey) }));
    })));

    /* ----- sources + web focus ----- */
    const srcEntries = (health && health.sources && typeof health.sources === 'object')
      ? Object.keys(health.sources).map(function (k) { return Object.assign({ key: k }, health.sources[k] || {}); })
      : [];
    srcEntries.sort(function (a, b) {
      const aw = winner && a.key === winner ? 1 : 0;
      const bw = winner && b.key === winner ? 1 : 0;
      if (aw !== bw) return bw - aw;
      return (Number(b.ts) || 0) - (Number(a.ts) || 0);
    });
    const srcCard = h('div', { class: 'card' });
    srcCard.appendChild(cardHead(t('ov.sourcesTitle'), null,
      h('span', { class: 'badge' + (srcEntries.length ? ' badge-accent' : ''), text: String(srcEntries.length) })));
    if (srcEntries.length) {
      srcCard.appendChild(h('ul', { class: 'source-list' }, srcEntries.map(function (item) {
        const st = String(item.state || 'idle');
        const stCls = STATE_IDS.indexOf(st) >= 0 ? ' s-' + st : '';
        return h('li', { class: 'source-item' },
          h('span', { class: 'source-dot' + stCls, 'aria-hidden': 'true' }),
          h('div', { class: 'source-main' },
            h('div', { class: 'source-name' }, h('span', { text: sourceLabel(item.key) }), h('span', { class: 'source-raw', text: item.key })),
            h('div', { class: 'source-detail', text: item.detail ? String(item.detail) : '—' })),
          h('div', { class: 'source-side' },
            h('span', { class: 'badge' + stateBadgeClass(st), text: stateName(st) }),
            h('span', { class: 'source-time', text: fmtAgo(item.ts) })));
      })));
    } else {
      srcCard.appendChild(h('p', { class: 'empty-state', text: t('ov.sourcesEmpty') }));
    }

    const focus = (health && health.webFocus) || {};
    const focusActive = !!focus.active;
    const focusCard = h('div', { class: 'card' });
    focusCard.appendChild(cardHead(t('ov.focusTitle'), null,
      h('span', { class: 'badge ' + (focusActive ? 'badge-ok' : ''), text: focusActive ? t('ov.focusActive') : t('ov.focusInactive') })));
    if (focusActive) {
      const siteId = focus.site ? String(focus.site) : '';
      const wc = WEB_SOURCES.find(function (s) { return s.id === siteId; });
      focusCard.appendChild(h('div', { class: 'kv-grid' },
        h('div', { class: 'kv' }, h('div', { class: 'kv-k', text: t('ov.focusSite') }), h('div', { class: 'kv-v', text: wc ? nm(wc) : (siteId || '—') })),
        h('div', { class: 'kv' }, h('div', { class: 'kv-k', text: t('ov.focusBrowser') }), h('div', { class: 'kv-v', text: focus.browser ? String(focus.browser) : '—' })),
        h('div', { class: 'kv' }, h('div', { class: 'kv-k', text: t('ov.focusTime') }), h('div', { class: 'kv-v', text: fmtAgo(focus.ts) }))));
    } else {
      focusCard.appendChild(h('p', { class: 'empty-state', text: t('ov.focusNone') }));
    }
    wrap.appendChild(h('div', { class: 'two-col' }, srcCard, focusCard));

    view.appendChild(wrap);
    lastOverviewSig = overviewSig();
  }

  async function forceState(sid, btn) {
    await busyRun('force:' + sid, btn, async function () {
      try {
        const res = await api('/force-state', { method: 'POST', body: { state: sid } });
        if (res && res.ok === false) {
          toast(t('ov.forceFail') + String(res.error || ''), 'error');
          return;
        }
        const mode = (state.hubConfig && state.hubConfig.linkageMode) || 'smart';
        if (sid !== 'idle' && (mode === 'web_only' || mode === 'paused')) {
          toast(t('ov.forceIgnored', { mode: modeName(mode) }), 'warn');
        } else {
          toast(t('ov.forceOk', { state: stateName(sid) }), 'success', { duration: 1700 });
        }
        await pollHealth();
      } catch (e) {
        toast(t('ov.forceFail') + errMsg(e), 'error');
      }
    });
  }

  async function releaseToFirmware(btn) {
    await busyRun('release', btn, async function () {
      try {
        const res = await api('/release', { method: 'POST', body: {} });
        if (res && res.ok === false) throw new Error(String(res.error || ''));
        toast(t('ov.releasedToast'), 'success');
        await pollHealth();
      } catch (e) {
        toast(t('ov.releaseFail') + errMsg(e), 'error');
      }
    });
  }

  async function setLinkageMode(modeId, btn) {
    if (!isOnline()) return;
    if (((state.hubConfig && state.hubConfig.linkageMode) || '') === modeId) return;
    await busyRun('linkage', btn, async function () {
      try {
        await postHubConfig({ linkageMode: modeId });
        toast(t('toast.linkageSaved', { mode: modeName(modeId) }), 'success', { duration: 1700 });
        await pollHealth();
        refreshOverview(true);
      } catch (e) {
        toast(t('toast.hubCfgFail') + errMsg(e), 'error');
      }
    });
  }

  /* ============================================================
   * 11. Lighting & custom page
   * ============================================================ */

  function switchLightingState(sid) {
    if (state.lightingState === sid) return;
    state.lightingState = sid;
    state.editorFrame = 0;
    renderPage();
  }

  function refreshDirtyUi() {
    if (state.tab !== 'lighting') return;
    const dirty = ledDirtyStates();
    const badgeHost = document.getElementById('ledDirtyBadge');
    if (badgeHost) {
      badgeHost.textContent = '';
      if (dirty.size) {
        badgeHost.className = 'badge badge-warn';
        badgeHost.appendChild(h('span', { class: 'dirty-dot', 'aria-hidden': 'true' }));
        badgeHost.appendChild(document.createTextNode(t('lt.unsaved')));
      } else {
        badgeHost.className = 'badge badge-ok';
        badgeHost.appendChild(icon('check'));
        badgeHost.appendChild(document.createTextNode(t('lt.saved')));
      }
    }
    document.querySelectorAll('.state-tab').forEach(function (btn) {
      const dot = btn.querySelector('.dirty-dot');
      if (!dot) return;
      const on = dirty.has(btn.getAttribute('data-state'));
      dot.classList.toggle('hidden', !on);
      dot.setAttribute('aria-hidden', on ? 'false' : 'true');
    });
    const saveDot = document.getElementById('ledSaveDot');
    if (saveDot) saveDot.classList.toggle('hidden', !dirty.has(state.lightingState));
  }

  function markLedChanged() {
    refreshDirtyUi();
  }

  function previewTitle(style) {
    switch (style.kind) {
      case 'static': return findName(STATICS, style.staticPattern);
      case 'preset': return presetName(style.presetMode);
      case 'custom': return t('lt.customStage');
      case 'random': {
        const pool = RANDOM_POOLS.find(function (p) { return p.id === style.randomPool; });
        return t('lt.randomStage', { pool: pool ? nm(pool) : String(style.randomPool) });
      }
      default: return findName(EFFECTS, style.effect);
    }
  }

  function sliderRow(opts) {
    const valEl = h('span', { class: 'slider-val', text: opts.format(opts.value) });
    const input = h('input', {
      type: 'range', class: 'range', min: opts.min, max: opts.max, step: opts.step,
      value: String(opts.value), 'aria-label': opts.label, disabled: !!opts.disabled
    });
    input.addEventListener('input', function () {
      const v = Number(input.value);
      valEl.textContent = opts.format(v);
      opts.onInput(v);
    });
    return h('div', { class: 'slider-row' },
      h('div', { class: 'slider-head' }, h('span', { class: 'slider-label', text: opts.label }), valEl),
      input);
  }

  function ensureFrames(style) {
    const src = Array.isArray(style.customFrames) && style.customFrames.length ? style.customFrames : [blankFrame()];
    style.customFrames = src.slice(0, 4).map(function (frame) {
      const arr = Array.isArray(frame) ? frame : [];
      const out = [];
      for (let i = 0; i < 36; i++) out.push(hexOk(arr[i]) ? arr[i].toUpperCase() : '#000000');
      return out;
    });
    return style.customFrames;
  }

  function changeKind(kindId) {
    const style = currentStyle();
    const prevKind = style.kind;
    if (prevKind === kindId) return;
    style.kind = kindId;
    if (kindId === 'custom') {
      const frames = ensureFrames(style);
      const allBlank = frames.every(function (f) {
        return f.every(function (hex) { return String(hex).toUpperCase() === '#000000'; });
      });
      if (prevKind !== 'custom' && allBlank) frames[0] = templateFrame('logo_gemini', style.primaryHex, style.secondaryHex);
      state.editorFrame = 0;
    }
    markLedChanged();
    renderPage();
  }

  function syncBrushUi() {
    document.querySelectorAll('.brush-swatch').forEach(function (b) {
      const on = !state.eraser && b.getAttribute('data-color') === String(state.brushColor).toUpperCase();
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    document.querySelectorAll('[data-eraser-btn]').forEach(function (b) {
      b.classList.toggle('active', !!state.eraser);
      b.setAttribute('aria-pressed', state.eraser ? 'true' : 'false');
    });
  }

  function addFrame(style, mode) {
    const frames = ensureFrames(style);
    if (frames.length >= 4) return;
    const idx = Math.round(clampNum(state.editorFrame, 0, frames.length - 1));
    if (mode === 'dup') {
      frames.splice(idx + 1, 0, frames[idx].slice());
      state.editorFrame = idx + 1;
    } else {
      frames.push(blankFrame());
      state.editorFrame = frames.length - 1;
    }
    markLedChanged();
    renderPage();
  }

  function deleteFrame(style) {
    const frames = ensureFrames(style);
    if (frames.length <= 1) return;
    const idx = Math.round(clampNum(state.editorFrame, 0, frames.length - 1));
    frames.splice(idx, 1);
    state.editorFrame = Math.max(0, Math.min(idx, frames.length - 1));
    markLedChanged();
    renderPage();
  }

  function clearFrame(style) {
    const frames = ensureFrames(style);
    frames[Math.round(clampNum(state.editorFrame, 0, frames.length - 1))] = blankFrame();
    markLedChanged();
    renderPage();
  }

  function renderCustomEditor(style) {
    const frames = ensureFrames(style);
    if (state.editorFrame >= frames.length) state.editorFrame = frames.length - 1;
    if (state.editorFrame < 0) state.editorFrame = 0;
    const idx = state.editorFrame;
    const wrap = h('div', { class: 'custom-editor' });

    wrap.appendChild(h('div', { class: 'editor-top' },
      h('div', { class: 'frame-tabs', role: 'tablist', 'aria-label': t('lt.frames') }, frames.map(function (_, i) {
        const active = i === idx;
        return h('button', {
          type: 'button', class: 'frame-tab' + (active ? ' active' : ''), role: 'tab',
          'aria-selected': active ? 'true' : 'false',
          onClick: function () { state.editorFrame = i; renderPage(); }
        }, t('lt.frameN', { n: i + 1 }));
      })),
      h('div', { class: 'editor-frame-actions' },
        makeButton(t('lt.addFrame'), { cls: 'btn-sm btn-ghost', iconName: 'plus', disabled: frames.length >= 4, onClick: function () { addFrame(style, 'new'); } }),
        makeButton(t('lt.dupFrame'), { cls: 'btn-sm btn-ghost', iconName: 'copy', disabled: frames.length >= 4, onClick: function () { addFrame(style, 'dup'); } }),
        makeButton(t('lt.delFrame'), { cls: 'btn-sm btn-ghost', iconName: 'trash', disabled: frames.length <= 1, onClick: function () { deleteFrame(style); } }))));

    const body = h('div', { class: 'editor-body' });
    const gridEl = h('div', { class: 'pixel-grid', role: 'group', 'aria-label': t('lt.frames') });
    for (let i = 0; i < 36; i++) {
      const color = frames[idx][i];
      gridEl.appendChild(h('button', {
        type: 'button', class: 'pixel-cell', dataset: { px: String(i) }, tabindex: '-1',
        'aria-label': 'R' + (Math.floor(i / 6) + 1) + ' C' + (i % 6 + 1),
        style: { backgroundColor: color }
      }));
    }

    let painting = false;
    function paintAt(clientX, clientY) {
      const el = document.elementFromPoint(clientX, clientY);
      const cell = el && el.closest ? el.closest('.pixel-cell') : null;
      if (!cell || !gridEl.contains(cell)) return;
      const i = Number(cell.getAttribute('data-px'));
      if (!(i >= 0 && i < 36)) return;
      const color = state.eraser ? '#000000' : (hexOk(state.brushColor) ? state.brushColor.toUpperCase() : '#8A5CFF');
      const frame = frames[state.editorFrame];
      if (!frame || frame[i] === color) return;
      frame[i] = color;
      cell.style.backgroundColor = color;
      markLedChanged();
    }
    gridEl.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      ev.preventDefault();
      painting = true;
      try { gridEl.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      paintAt(ev.clientX, ev.clientY);
    });
    gridEl.addEventListener('pointermove', function (ev) {
      if (!painting) return;
      ev.preventDefault();
      paintAt(ev.clientX, ev.clientY);
    });
    const stopPaint = function () { painting = false; };
    gridEl.addEventListener('pointerup', stopPaint);
    gridEl.addEventListener('pointercancel', stopPaint);
    gridEl.addEventListener('lostpointercapture', stopPaint);
    onPageCleanup(function () { painting = false; });
    body.appendChild(gridEl);

    const controls = h('div', { class: 'editor-controls' });
    const brushColor = hexOk(state.brushColor) ? state.brushColor : style.primaryHex;
    const colorInput = h('input', {
      type: 'color', class: 'color-input', value: String(brushColor).toLowerCase(), 'aria-label': t('lt.brushColor'),
      onInput: function (ev) {
        const v = String(ev.target.value);
        if (!hexOk(v)) return;
        state.brushColor = v.toUpperCase();
        state.eraser = false;
        syncBrushUi();
      }
    });
    const eraserBtn = h('button', {
      type: 'button', class: 'btn btn-sm btn-ghost' + (state.eraser ? ' active' : ''), 'data-eraser-btn': '',
      'aria-pressed': state.eraser ? 'true' : 'false', title: t('lt.eraser'),
      onClick: function () { state.eraser = !state.eraser; syncBrushUi(); }
    }, icon('eraser'), h('span', { text: t('lt.eraser') }));
    controls.appendChild(h('div', { class: 'brush-row' },
      h('span', { class: 'muted', style: { fontSize: '12px' }, text: t('lt.brushColor') }),
      colorInput,
      eraserBtn));

    const swatches = ['#8A5CFF', '#38BDF8', '#FFFFFF', '#000000', '#FF4D6D', '#FFB020', '#36D399', '#3B82F6', '#A855F7', '#F472B6']
      .concat([String(style.primaryHex || '').toUpperCase(), String(style.secondaryHex || '').toUpperCase()]);
    const uniq = swatches.filter(function (c, i, arr) { return hexOk(c) && arr.indexOf(c) === i; });
    controls.appendChild(h('div', { class: 'brush-swatches', role: 'group', 'aria-label': t('lt.brushColor') }, uniq.map(function (c) {
      const active = !state.eraser && String(state.brushColor).toUpperCase() === c;
      return h('button', {
        type: 'button', class: 'brush-swatch' + (active ? ' active' : ''), 'data-color': c, title: c, 'aria-label': c,
        'aria-pressed': active ? 'true' : 'false', style: { backgroundColor: c },
        onClick: function () { state.brushColor = c; state.eraser = false; syncBrushUi(); }
      });
    })));

    const templateSelect = h('select', {
      class: 'select', 'aria-label': t('lt.templatePick'),
      onChange: function (ev) {
        const id = ev.target.value;
        if (!id) return;
        const cur = ensureFrames(style);
        cur[Math.round(clampNum(state.editorFrame, 0, cur.length - 1))] = templateFrame(id, style.primaryHex, style.secondaryHex);
        markLedChanged();
        renderPage();
      }
    }, [h('option', { value: '', text: t('lt.templatePick') })].concat(STATICS.map(function (s) {
      return h('option', { value: s.id, text: nm(s) });
    })));
    templateSelect.value = '';
    controls.appendChild(h('div', { class: 'editor-actions' },
      makeButton(t('lt.clearFrame'), { cls: 'btn-sm btn-ghost', iconName: 'trash', onClick: function () { clearFrame(style); } }),
      templateSelect));
    controls.appendChild(h('p', { class: 'editor-hint', text: t('lt.editorHint') }));
    body.appendChild(controls);
    wrap.appendChild(body);
    return wrap;
  }

  function renderKindBrowser(style) {
    const box = h('div', { class: 'kind-browser' });
    if (style.kind === 'effect') {
      box.appendChild(h('div', { class: 'card-head-text' },
        h('span', { class: 'card-title', text: t('lt.patternTitle') }),
        h('span', { class: 'card-hint', text: t('lt.kind.effectSub') })));
      box.appendChild(h('div', { class: 'choice-grid' }, EFFECTS.map(function (e) {
        const active = style.effect === e.id;
        return h('button', {
          type: 'button', class: 'choice-btn' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false', title: nm(e),
          onClick: function () { style.effect = e.id; markLedChanged(); renderPage(); }
        }, makeThumb(effectThumbRows(e.id), style), h('span', { class: 'choice-name', text: nm(e) }));
      })));
      return box;
    }
    if (style.kind === 'static') {
      const cat = CATEGORIES.some(function (c) { return c.id === state.lightingCategory; }) ? state.lightingCategory : 'all';
      state.lightingCategory = cat;
      box.appendChild(h('div', { class: 'pattern-toolbar' },
        h('span', { class: 'card-title', text: t('lt.category') }),
        segmented(CATEGORIES.map(function (c) { return { value: c.id, label: nm(c) }; }), cat, function (v) { state.lightingCategory = String(v); renderPage(); }, t('lt.category'))));
      const list = STATICS.filter(function (s) { return cat === 'all' || s.cat === cat; });
      box.appendChild(h('div', { class: 'pattern-grid' }, list.map(function (s) {
        const active = style.staticPattern === s.id;
        return h('button', {
          type: 'button', class: 'pattern-tile' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false', title: nm(s),
          onClick: function () { style.staticPattern = s.id; markLedChanged(); renderPage(); }
        }, makeThumb(maskRowsForPattern(s.id) || hashMask('static:' + s.id), style), h('span', { class: 'choice-name', text: nm(s) }));
      })));
      return box;
    }
    if (style.kind === 'random') {
      box.appendChild(h('div', { class: 'card-head-text' }, h('span', { class: 'card-title', text: t('lt.randomTitle') })));
      box.appendChild(h('div', { class: 'pool-grid', role: 'radiogroup', 'aria-label': t('lt.randomTitle') }, RANDOM_POOLS.map(function (p) {
        const active = style.randomPool === p.id;
        return h('button', {
          type: 'button', class: 'pool-btn' + (active ? ' active' : ''), role: 'radio', 'aria-checked': active ? 'true' : 'false',
          onClick: function () { style.randomPool = p.id; markLedChanged(); renderPage(); }
        }, h('span', { text: nm(p) }), h('span', { class: 'pool-radio', 'aria-hidden': 'true' }));
      })));
      box.appendChild(sliderRow({
        label: t('lt.randomInterval'), min: 0, max: 60, step: 1, value: style.randomSwitchSec,
        format: function (v) { const n = Math.round(v); return n === 0 ? t('lt.randomOnce') : t('lt.randomEvery', { n: n }); },
        onInput: function (v) { style.randomSwitchSec = Math.round(v); markLedChanged(); }
      }));
      box.appendChild(h('p', { class: 'hint', style: { marginTop: '10px' }, text: t('lt.randomHint') }));
      return box;
    }
    if (style.kind === 'preset') {
      box.appendChild(h('div', { class: 'card-head-text' },
        h('span', { class: 'card-title', text: t('lt.presetTitle') }),
        h('span', { class: 'card-hint', text: t('lt.presetHint') })));
      const opts = presetOptions();
      if (!opts.some(function (p) { return p.mode === style.presetMode; })) {
        opts.push({ mode: style.presetMode, zh: t('lt.presetN', { n: style.presetMode }), en: t('lt.presetN', { n: style.presetMode }) });
      }
      box.appendChild(h('div', { class: 'preset-grid' }, opts.map(function (p) {
        const active = p.mode === style.presetMode;
        const rows = p.mode === 0 ? [] : (presetRows(p.mode) || hashMask('preset:' + p.mode));
        return h('button', {
          type: 'button', class: 'preset-btn' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false',
          onClick: function () { style.presetMode = p.mode; markLedChanged(); renderPage(); }
        }, makeThumb(rows, style), h('span', { class: 'choice-name', text: nm(p) }));
      })));
      box.appendChild(h('div', { class: 'divider' }));
      box.appendChild(h('div', { class: 'motion-row' },
        h('span', { class: 'motion-field' }, h('span', { text: t('lt.presetSpeed') })),
        segmented([1, 2, 3, 4, 5].map(function (n) { return { value: n, label: String(n) }; }), style.speed, function (v) { style.speed = Number(v); markLedChanged(); renderPage(); }, t('lt.presetSpeed'))));
      if (style.presetMode === 0) box.appendChild(h('p', { class: 'hint', style: { marginTop: '10px' }, text: t('lt.presetOff') }));
      return box;
    }
    if (style.kind === 'custom') {
      box.appendChild(renderCustomEditor(style));
      return box;
    }
    return box;
  }

  function paletteSwatchBg(modeId, style) {
    const p = hexOk(style.primaryHex) ? style.primaryHex : '#0078FF';
    const s = hexOk(style.secondaryHex) ? style.secondaryHex : '#5AD2FF';
    if (modeId === 'signature') return 'linear-gradient(135deg, ' + p + ', ' + s + ', ' + p + ')';
    if (modeId === 'rainbow') return 'linear-gradient(90deg, #ff4d4d, #ffb84d, #7bff6b, #4dd8ff, #7c5cff, #ff4dd8, #ff4d4d)';
    if (modeId === 'neon') return 'linear-gradient(135deg, #ff1cf7, #00f5ff, #8a2be2, #39ff14)';
    return 'linear-gradient(135deg, ' + p + ', ' + s + ')';
  }

  function colorRow(style, withSwap) {
    const makeColor = function (key, label) {
      const input = h('input', {
        type: 'color', class: 'color-input', value: String(style[key]).toLowerCase(), 'aria-label': label,
        onInput: function (ev) {
          const v = String(ev.target.value);
          if (hexOk(v)) { style[key] = v.toUpperCase(); markLedChanged(); }
        }
      });
      return h('label', { class: 'color-field' }, h('span', { text: label }), input);
    };
    const row = h('div', { class: 'color-row' }, makeColor('primaryHex', t('lt.primary')));
    if (withSwap) {
      row.appendChild(iconButton('swap', t('lt.swap'), function () {
        const a = style.primaryHex;
        style.primaryHex = style.secondaryHex;
        style.secondaryHex = a;
        markLedChanged();
        renderPage();
      }));
      row.appendChild(makeColor('secondaryHex', t('lt.secondary')));
    }
    return row;
  }

  function renderPaletteBlock(style) {
    if (style.kind === 'custom') return null;
    if (style.kind === 'preset') {
      if (style.presetMode === 0 || style.presetMode === 6) return null;
      const card = h('div', { class: 'card' });
      card.appendChild(cardHead(t('lt.presetColor'), t('lt.presetColorHint')));
      card.appendChild(colorRow(style, false));
      return card;
    }
    const card = h('div', { class: 'card' });
    card.appendChild(cardHead(t('lt.colorTitle'), null));
    card.appendChild(h('div', { class: 'palette-grid' }, COLOR_MODES.map(function (m) {
      const active = style.colorMode === m.id;
      return h('button', {
        type: 'button', class: 'palette-tile' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false',
        onClick: function () { style.colorMode = m.id; markLedChanged(); renderPage(); }
      }, h('span', { class: 'palette-swatch', style: { background: paletteSwatchBg(m.id, style) }, 'aria-hidden': 'true' }),
        h('span', { class: 'palette-name', text: nm(m) }));
    })));
    if (style.colorMode === 'custom') card.appendChild(colorRow(style, true));
    return card;
  }

  function renderLighting(view) {
    const wrap = h('div', { class: 'page-inner' });
    wrap.appendChild(pageHead(t('lt.title'), t('lt.sub'), []));

    if (state.ledError) {
      wrap.appendChild(h('div', { class: 'notice notice-bad' }, icon('alert'),
        h('div', null, h('strong', { text: t('lt.loadFail') }), h('div', { class: 'muted', text: state.ledError })),
        makeButton(t('lt.retry'), { cls: 'btn-sm', onClick: function (ev) { busyRun('led:retry', ev.currentTarget, function () { return loadLed(); }); } })));
      view.appendChild(wrap);
      return;
    }
    if (!state.ledLoaded) {
      wrap.appendChild(h('div', { class: 'card' },
        h('div', { class: 'loading-card' }, h('div', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: t('lt.loading') }))));
      view.appendChild(wrap);
      return;
    }

    const sid = state.lightingState;
    const style = currentStyle();
    const dirty = ledDirtyStates();
    const anyDirty = dirty.size > 0;

    const dirtyBadge = h('span', { id: 'ledDirtyBadge', class: anyDirty ? 'badge badge-warn' : 'badge badge-ok' });
    if (anyDirty) {
      dirtyBadge.appendChild(h('span', { class: 'dirty-dot', 'aria-hidden': 'true' }));
      dirtyBadge.appendChild(document.createTextNode(t('lt.unsaved')));
    } else {
      dirtyBadge.appendChild(icon('check'));
      dirtyBadge.appendChild(document.createTextNode(t('lt.saved')));
    }
    wrap.appendChild(h('div', { class: 'card state-bar' },
      h('div', { class: 'state-tabs', role: 'tablist', 'aria-label': t('lt.state') }, STATE_IDS.map(function (id) {
        const active = id === sid;
        return h('button', {
          type: 'button', class: 'state-tab' + (active ? ' active' : ''), role: 'tab',
          'aria-selected': active ? 'true' : 'false', 'data-state': id,
          onClick: function () { switchLightingState(id); }
        },
          h('span', { text: stateName(id) }),
          h('span', { class: 'dirty-dot' + (dirty.has(id) ? '' : ' hidden'), 'aria-hidden': 'true', title: t('lt.unsaved') }));
      })),
      h('div', { class: 'state-bar-right' }, dirtyBadge)));

    if (state.catalogError) {
      wrap.appendChild(h('div', { class: 'notice notice-warn' }, icon('alert'), h('div', { text: t('lt.catalogWarn') })));
    }

    /* ----- stage column ----- */
    const stageCol = h('div', { class: 'stage-col' });
    const stageCard = h('div', { class: 'card stage-card' });
    stageCard.appendChild(h('div', { class: 'stage-head' },
      h('span', { class: 'eyebrow', text: t('lt.previewTitle') }),
      h('span', { class: 'badge badge-accent', text: stateName(sid) })));
    const mx = createMatrixEl();
    stageCard.appendChild(h('div', { class: 'stage-matrix' },
      h('div', { class: 'mx-rot', style: { transform: 'rotate(' + style.rotation + 'deg)' } }, mx.el)));
    const badges = h('div', { class: 'badge-row' });
    if (style.kind === 'preset') {
      badges.appendChild(h('span', { class: 'badge' }, icon('cpu'), t('lt.firmwareBadge')));
    } else if (style.kind === 'custom') {
      badges.appendChild(h('span', { class: 'badge' }, icon('palette'), t('lt.customPalette')));
      badges.appendChild(h('span', { class: 'badge' }, icon('wave'), findName(MOTIONS, style.motionStyle)));
    } else {
      badges.appendChild(h('span', { class: 'badge' }, icon('palette'), findName(COLOR_MODES, style.colorMode)));
      badges.appendChild(h('span', { class: 'badge' }, icon('wave'), findName(MOTIONS, style.motionStyle)));
    }
    stageCard.appendChild(h('div', { class: 'stage-title', text: previewTitle(style) }));
    stageCard.appendChild(badges);
    stageCard.appendChild(h('p', { class: 'stage-hint', text: style.kind === 'preset' ? t('lt.presetHint') : t('lt.previewNote') }));
    stageCard.appendChild(h('div', { class: 'seg-row' },
      h('span', { class: 'seg-label', text: t('lt.duration') }),
      segmented([3, 6, 10].map(function (n) { return { value: n, label: t('lt.sec', { n: n }) }; }), state.previewDuration, function (v) {
        state.previewDuration = Number(v);
        renderPage();
      }, t('lt.duration'))));

    const saveBtn = makeButton(t('lt.save'), {
      cls: 'btn-primary', iconName: 'save',
      onClick: function (ev) { saveCurrentState(ev.currentTarget); }
    });
    const saveLabel = saveBtn.querySelector('span:not(.ico)');
    if (saveLabel) saveBtn.insertBefore(h('span', { id: 'ledSaveDot', class: 'dirty-dot' + (dirty.has(sid) ? '' : ' hidden'), 'aria-hidden': 'true' }), saveLabel);
    stageCard.appendChild(h('div', { class: 'actions-grid' },
      makeButton(t('lt.preview'), { iconName: 'play', onClick: function (ev) { previewCurrentState(ev.currentTarget); } }),
      saveBtn,
      makeButton(t('lt.random'), { cls: 'btn-ghost', iconName: 'shuffle', onClick: function (ev) { rollCurrentStyle(ev.currentTarget); } }),
      makeButton(t('lt.reset'), { cls: 'btn-ghost', iconName: 'undo', onClick: function (ev) { resetCurrentStyle(ev.currentTarget); } })));
    stageCol.appendChild(stageCard);

    const paramsCard = h('div', { class: 'card params-card' });
    paramsCard.appendChild(cardHead(t('lt.playTitle'), null));
    paramsCard.appendChild(sliderRow({
      label: t('lt.brightness'), min: 0, max: 100, step: 1, value: style.brightness,
      format: function (v) { return Math.round(v) + '%'; },
      onInput: function (v) { style.brightness = Math.round(v); markLedChanged(); }
    }));
    paramsCard.appendChild(sliderRow({
      label: t('lt.period'), min: 0.5, max: 12, step: 0.1, value: style.periodSec,
      format: function (v) { return t('lt.periodValue', { n: Number(v).toFixed(1) }); },
      onInput: function (v) { style.periodSec = Math.round(Number(v) * 10) / 10; markLedChanged(); }
    }));
    paramsCard.appendChild(sliderRow({
      label: t('lt.speedScale'), min: 0.15, max: 3.5, step: 0.05, value: style.speedScale,
      format: function (v) { return t('lt.speedValue', { n: Number(v).toFixed(2) }); },
      onInput: function (v) { style.speedScale = Math.round(Number(v) * 100) / 100; markLedChanged(); }
    }));
    paramsCard.appendChild(h('div', { class: 'divider' }));
    paramsCard.appendChild(h('div', { class: 'motion-row' },
      h('span', { class: 'motion-field' }, h('span', { text: t('lt.rotation') })),
      segmented(ROTATIONS.map(function (d) { return { value: d, label: d + '°' }; }), style.rotation, function (v) {
        style.rotation = Number(v);
        markLedChanged();
        renderPage();
      }, t('lt.rotation'))));
    stageCol.appendChild(paramsCard);

    /* ----- main column ----- */
    const mainCol = h('div', { class: 'studio-main' });
    const kindCard = h('div', { class: 'card' });
    kindCard.appendChild(cardHead(t('lt.kindTitle'), null));
    kindCard.appendChild(h('div', { class: 'kind-grid' }, KINDS.map(function (k) {
      const active = k.id === style.kind;
      return h('button', {
        type: 'button', class: 'kind-btn' + (active ? ' active' : ''), 'aria-pressed': active ? 'true' : 'false',
        onClick: function () { changeKind(k.id); }
      }, icon(k.icon), h('span', { class: 'kind-btn-name', text: nm(k) }),
        h('span', { class: 'kind-btn-sub', text: state.lang === 'zh' ? k.subZh : k.subEn }));
    })));
    kindCard.appendChild(h('div', { class: 'divider' }));
    kindCard.appendChild(renderKindBrowser(style));
    mainCol.appendChild(kindCard);

    const paletteBlock = renderPaletteBlock(style);
    if (paletteBlock) mainCol.appendChild(paletteBlock);

    if (style.kind !== 'preset') {
      const motionCard = h('div', { class: 'card motion-card' });
      motionCard.appendChild(cardHead(t('lt.motionTitle'), null));
      const motionSelect = h('select', {
        class: 'select inline-select', 'aria-label': t('lt.motion'),
        onChange: function (ev) { style.motionStyle = ev.target.value; markLedChanged(); renderPage(); }
      }, MOTIONS.map(function (m) { return h('option', { value: m.id, text: nm(m) }); }));
      motionSelect.value = style.motionStyle;
      motionCard.appendChild(h('div', { class: 'motion-row' },
        h('label', { class: 'motion-field' }, h('span', { text: t('lt.motion') }), motionSelect),
        h('span', { class: 'motion-field' }, h('span', { text: t('lt.direction') }),
          segmented(DIRECTIONS.map(function (d) { return { value: d.id, label: nm(d) }; }), style.direction, function (v) {
            style.direction = v;
            markLedChanged();
            renderPage();
          }, t('lt.direction')))));
      mainCol.appendChild(motionCard);
    }

    wrap.appendChild(h('div', { class: 'studio-grid' }, stageCol, mainCol));
    view.appendChild(wrap);

    const stop = startMatrixPlayer(mx.el, function () { return currentStyle(); });
    onPageCleanup(stop);
  }

  function previewCurrentState(btn) {
    return busyRun('led:preview', btn, async function () {
      const style = normalizeStyle(currentStyle());
      const body = { style: style, durationSec: state.previewDuration };
      if (style.kind === 'effect') body.candidateId = style.effect;
      else if (style.kind === 'static') body.candidateId = style.staticPattern;
      try {
        await api('/preview', { method: 'POST', body: body, timeout: 20000 });
        toast(t('lt.previewOk', { n: state.previewDuration }), 'success');
        await pollHealth();
      } catch (e) {
        toast(t('lt.previewFail') + errMsg(e), 'error');
      }
    });
  }

  function saveCurrentState(btn) {
    return busyRun('led:save', btn, async function () {
      const sid = state.lightingState;
      const payloadStyle = normalizeStyle(currentStyle());
      try {
        const res = await api('/led-config', { method: 'POST', body: { patch: { states: { [sid]: payloadStyle } }, baseRevision: state.ledRevision } });
        const hasRev = res && typeof res === 'object' && typeof res._revision === 'number' && isFinite(res._revision);
        if (hasRev) {
          state.ledRevision = Math.floor(res._revision);
          const remote = res.states && res.states[sid] && typeof res.states[sid] === 'object' ? res.states[sid] : payloadStyle;
          const saved = normalizeStyle(Object.assign({}, defaultStyleFor(sid), remote));
          state.ledBase[sid] = saved;
          state.ledStates[sid] = clone(saved);
        } else {
          await loadLed({ silent: true });
          if (state.ledError) throw new Error(state.ledError);
        }
        toast(t('lt.saveOk', { state: stateName(sid) }), 'success');
        if (state.tab === 'lighting') renderPage();
        pollHealth();
      } catch (e) {
        if (e && e.status === 409) {
          toast(t('lt.conflict'), 'error', { duration: 7200 });
          await loadLed({ silent: true });
          if (state.ledError) toast(t('toast.ledLoadFail') + state.ledError, 'error');
          if (state.tab === 'lighting') renderPage();
        } else {
          toast(t('lt.saveFail') + errMsg(e), 'error');
        }
      }
    });
  }

  function rollCurrentStyle(btn) {
    return busyRun('led:roll', btn, async function () {
      const style = currentStyle();
      let pickedName = '';
      if (style.kind === 'random') {
        const list = poolCandidates(style.randomPool);
        const pick = list[Math.floor(Math.random() * list.length)] || { kind: 'effect', id: 'ai_gemini_star' };
        style.kind = pick.kind;
        if (pick.kind === 'effect') style.effect = pick.id; else style.staticPattern = pick.id;
        pickedName = findName(pick.kind === 'effect' ? EFFECTS : STATICS, pick.id);
      } else if (style.kind === 'effect') {
        const others = EFFECTS.filter(function (e) { return e.id !== style.effect; });
        const pick = others[Math.floor(Math.random() * others.length)] || EFFECTS[0];
        style.effect = pick.id;
        pickedName = nm(pick);
      } else if (style.kind === 'static') {
        const others = STATICS.filter(function (s) { return s.id !== style.staticPattern; });
        const pick = others[Math.floor(Math.random() * others.length)] || STATICS[0];
        style.staticPattern = pick.id;
        pickedName = nm(pick);
        if (state.lightingCategory !== 'all' && state.lightingCategory !== pick.cat) state.lightingCategory = pick.cat;
      } else if (style.kind === 'preset') {
        const opts = presetOptions().filter(function (p) { return p.mode !== style.presetMode && p.mode !== 0; });
        const pick = opts.length ? opts[Math.floor(Math.random() * opts.length)] : null;
        if (pick) { style.presetMode = pick.mode; pickedName = nm(pick); }
      } else if (style.kind === 'custom') {
        const pick = STATICS[Math.floor(Math.random() * STATICS.length)];
        const frames = ensureFrames(style);
        frames[Math.round(clampNum(state.editorFrame, 0, frames.length - 1))] = templateFrame(pick.id, style.primaryHex, style.secondaryHex);
        pickedName = nm(pick);
      }
      markLedChanged();
      renderPage();
      if (pickedName) toast(t('lt.picked', { name: pickedName }), 'info', { duration: 1600 });
    });
  }

  function resetCurrentStyle(btn) {
    return busyRun('led:reset', btn, async function () {
      const sid = state.lightingState;
      state.ledStates[sid] = defaultStyleFor(sid);
      state.editorFrame = 0;
      state.lightingCategory = 'all';
      renderPage();
      toast(t('lt.resetToast', { state: stateName(sid) }), 'info', { duration: 2400 });
    });
  }

  /* ============================================================
   * 12. AI Sources page
   * ============================================================ */

  function sourceToggleGrid(defs, section, current, isWeb, liveSources) {
    return h('div', { class: 'toggle-grid' }, defs.map(function (d) {
      const enabled = !!(current && current[d.id] === true);
      const liveKey = isWeb ? 'web-' + d.id : d.id;
      const live = !!(liveSources && liveSources[liveKey]);
      const row = h('div', { class: 'source-toggle' },
        h('span', { class: 'status-dot' + (live ? ' live' : ''), title: live ? t('src.online') : t('src.idle'), 'aria-hidden': 'true' }),
        h('span', { class: 'source-toggle-name', text: nm(d) }),
        h('label', { class: 'switch' },
          h('input', {
            type: 'checkbox', checked: enabled, 'aria-label': nm(d),
            onChange: function (e) { setSourceToggle(section, d.id, e.target.checked, e.target, row); }
          }),
          h('span', { class: 'switch-track', 'aria-hidden': 'true' })));
      return row;
    }));
  }

  async function setSourceToggle(section, id, checked, input, row) {
    if (!state.hubConfig) { input.checked = !checked; return; }
    const key = 'cfg:' + section + ':' + id;
    if (busy.has(key)) { input.checked = !checked; return; }
    await busyRun(key, null, async function () {
      const prev = (state.hubConfig && state.hubConfig[section] && typeof state.hubConfig[section] === 'object') ? state.hubConfig[section] : {};
      const next = Object.assign({}, prev);
      next[id] = !!checked;
      try {
        await postHubConfig({ [section]: next });
        if (row) row.classList.toggle('on', !!checked);
        toast(t('toast.hubCfgSaved'), 'success', { duration: 1400 });
      } catch (e) {
        input.checked = !checked;
        toast(t('toast.hubCfgFail') + errMsg(e), 'error');
      }
    });
  }

  async function setHubFlag(key, checked, input) {
    if (!state.hubConfig) { input.checked = !checked; return; }
    const bk = 'flag:' + key;
    if (busy.has(bk)) { input.checked = !checked; return; }
    await busyRun(bk, null, async function () {
      try {
        await postHubConfig({ [key]: !!checked });
        toast(t('toast.hubCfgSaved'), 'success', { duration: 1400 });
      } catch (e) {
        input.checked = !checked;
        toast(t('toast.hubCfgFail') + errMsg(e), 'error');
      }
    });
  }

  function validHost(host) {
    if (!host || host.length > 253) return false;
    const labels = host.split('.');
    if (labels.length < 2) return false;
    return labels.every(function (label) {
      return /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label);
    });
  }

  async function addDomain(btn) {
    if (!state.hubConfig) return;
    const value = String(state.domainInput || '').trim().toLowerCase();
    const host = value.endsWith('.') ? value.slice(0, -1) : value;
    if (!validHost(host)) {
      toast(t('src.badDomain'), 'error');
      return;
    }
    const list = Array.isArray(state.hubConfig.customWebDomains) ? state.hubConfig.customWebDomains.slice() : [];
    if (list.some(function (d) { return String(d).toLowerCase() === host; })) {
      toast(t('src.domainExists'), 'info');
      return;
    }
    await busyRun('domain:add', btn, async function () {
      try {
        await postHubConfig({ customWebDomains: list.concat([host]) });
        state.domainInput = '';
        toast(t('toast.hubCfgSaved'), 'success', { duration: 1400 });
        renderPage();
      } catch (e) {
        toast(t('toast.hubCfgFail') + errMsg(e), 'error');
      }
    });
  }

  async function removeDomain(host, btn) {
    if (!state.hubConfig) return;
    await busyRun('domain:' + host, btn, async function () {
      try {
        const list = Array.isArray(state.hubConfig.customWebDomains) ? state.hubConfig.customWebDomains : [];
        const next = list.filter(function (d) { return String(d).toLowerCase() !== String(host).toLowerCase(); });
        await postHubConfig({ customWebDomains: next });
        toast(t('toast.hubCfgSaved'), 'success', { duration: 1400 });
        renderPage();
      } catch (e) {
        toast(t('toast.hubCfgFail') + errMsg(e), 'error');
      }
    });
  }

  function flagRow(key, title, hint, badgeText) {
    const checked = !!(state.hubConfig && state.hubConfig[key] === true);
    return h('div', { class: 'flag-row' },
      h('div', { class: 'flag-text' },
        h('div', { class: 'flag-title' }, h('span', { text: title }), badgeText ? h('span', { class: 'badge', text: badgeText }) : null),
        h('div', { class: 'flag-hint', text: hint })),
      h('label', { class: 'switch' },
        h('input', {
          type: 'checkbox', checked: checked, 'aria-label': title,
          onChange: function (e) { setHubFlag(key, e.target.checked, e.target); }
        }),
        h('span', { class: 'switch-track', 'aria-hidden': 'true' })));
  }

  function quoteArg(p) {
    return '"' + String(p).replace(/"/g, '\\"') + '"';
  }

  function hookCommand(which) {
    const info = state.setupInfo || {};
    const py = info.pythonExe ? String(info.pythonExe) : '<pythonExe>';
    let hook;
    if (which === 'claude') hook = info.claudeHook ? String(info.claudeHook) : '<claudeHook>';
    else hook = info.antigravityHook ? String(info.antigravityHook) : '<antigravityHook>';
    return quoteArg(py) + ' ' + quoteArg(hook);
  }

  function claudeHooksConfig() {
    const cmd = hookCommand('claude');
    const entry = function (withMatcher) {
      const hooks = [{ type: 'command', command: cmd, timeout: 5 }];
      return withMatcher ? { matcher: '*', hooks: hooks } : { hooks: hooks };
    };
    return {
      hooks: {
        UserPromptSubmit: [entry(false)],
        PreToolUse: [entry(true)],
        Notification: [entry(true)],
        PostToolUse: [entry(true)],
        PostToolUseFailure: [entry(true)],
        Stop: [entry(false)],
        SubagentStop: [entry(false)]
      }
    };
  }

  function antigravityHooksConfig() {
    const cmd = hookCommand('antigravity');
    const hooks = {};
    ['SessionStart', 'PreInvocation', 'PreToolUse', 'PostToolUse', 'Stop'].forEach(function (ev) {
      hooks[ev] = [{ matcher: '*', hooks: [{ name: 'yogo75-status-led', type: 'command', command: cmd, timeout: 5 }] }];
    });
    return { hooks: hooks };
  }

  function renderSources(view) {
    const wrap = h('div', { class: 'page-inner' });
    wrap.appendChild(pageHead(t('src.title'), t('src.sub'), []));
    const cfg = state.hubConfig;
    if (!cfg || typeof cfg !== 'object' || Array.isArray(cfg)) {
      wrap.appendChild(h('div', { class: 'notice notice-bad' }, icon('alert'),
        h('div', null, h('strong', { text: t('conn.offline') }), h('div', { class: 'muted', text: t('src.noConfig') })),
        makeButton(t('lt.retry'), {
          cls: 'btn-sm', onClick: function (ev) {
            busyRun('src:reload', ev.currentTarget, async function () {
              await loadHubConfig();
              if (state.hubConfig) renderPage(); else toast(t('toast.hubOffline'), 'error');
            });
          }
        })));
      view.appendChild(wrap);
      return;
    }
    const liveSources = (state.health && state.health.sources && typeof state.health.sources === 'object') ? state.health.sources : {};

    wrap.appendChild(h('div', { class: 'card' },
      cardHead(t('src.desktopTitle'), t('src.toggleHint')),
      sourceToggleGrid(DESKTOP_SOURCES, 'enabledDesktopSources', cfg.enabledDesktopSources || {}, false, liveSources)));
    wrap.appendChild(h('div', { class: 'card' },
      cardHead(t('src.webTitle'), t('src.toggleHint')),
      sourceToggleGrid(WEB_SOURCES, 'enabledWebSites', cfg.enabledWebSites || {}, true, liveSources)));

    /* ----- flags + custom domains ----- */
    const flagsCard = h('div', { class: 'card' });
    flagsCard.appendChild(cardHead(t('src.flagsTitle'), null));
    flagsCard.appendChild(h('div', { class: 'flag-list' },
      flagRow('webSideKeysEnabled', t('src.webSideKeys'), t('src.webSideKeysHint'), null),
      flagRow('axProbeEnabled', t('src.axProbe'), t('src.axProbeHint'), t('src.axBadge'))));

    const domainsCard = h('div', { class: 'card' });
    domainsCard.appendChild(cardHead(t('src.customTitle'), t('src.customHint')));
    const domainInput = h('input', {
      type: 'text', class: 'input', value: state.domainInput, placeholder: t('src.domainPlaceholder'),
      'aria-label': t('src.customTitle'), autocomplete: 'off', spellcheck: 'false',
      onInput: function (ev) { state.domainInput = ev.target.value; }
    });
    const domainForm = h('form', {
      class: 'domain-form', onSubmit: function (ev) {
        ev.preventDefault();
        const b = domainForm.querySelector('button[type="submit"]');
        addDomain(b);
      }
    },
      domainInput,
      h('button', { type: 'submit', class: 'btn btn-primary' }, icon('plus'), h('span', { text: t('src.add') })));
    domainsCard.appendChild(domainForm);
    const domains = Array.isArray(cfg.customWebDomains) ? cfg.customWebDomains : [];
    if (domains.length) {
      domainsCard.appendChild(h('ul', { class: 'domain-list' }, domains.map(function (d) {
        const host = String(d);
        return h('li', { class: 'domain-item' },
          h('span', { class: 'domain-name', text: host }),
          iconButton('trash', t('src.remove') + ' ' + host, function (ev) { removeDomain(host, ev.currentTarget); }));
      })));
    } else {
      domainsCard.appendChild(h('p', { class: 'empty-state', style: { marginTop: '12px' }, text: t('src.empty') }));
    }
    wrap.appendChild(h('div', { class: 'two-col' }, flagsCard, domainsCard));

    /* ----- integration guides ----- */
    wrap.appendChild(sectionHead(t('src.integrationTitle'), t('src.integrationSub')));
    if (!state.setupInfo) {
      wrap.appendChild(h('div', { class: 'notice notice-warn' }, icon('alert'), h('div', { text: t('src.setupMissing') })));
    }
    const claudeCode = JSON.stringify(claudeHooksConfig(), null, 2);
    const antiCode = JSON.stringify(antigravityHooksConfig(), null, 2);
    const integration = h('div', { class: 'integration-grid' });

    const claudeSettings = '%USERPROFILE%\\.claude\\settings.json';
    integration.appendChild(h('div', { class: 'card code-card' },
      cardHead(t('src.claudeTitle'), null,
        makeButton(t('src.copy'), {
          cls: 'btn-sm', iconName: 'copy',
          onClick: function (ev) { copyWithToast(claudeCode, ev.currentTarget, 'claude-hook', t('src.copied')); }
        })),
      h('p', { class: 'hint', text: t('src.claudeHint') }),
      h('p', { class: 'hint', text: t('src.claudeEvents') }),
      h('div', { class: 'path-line' },
        h('span', { class: 'muted', style: { fontSize: '11.5px' }, text: t('src.mergeInto') }),
        h('span', { class: 'path-text', text: claudeSettings }),
        iconButton('copy', t('src.copy') + ' ' + claudeSettings, function (ev) {
          copyWithToast(claudeSettings, ev.currentTarget, 'claude-settings', t('src.copied'));
        })),
      h('pre', { class: 'code-block', tabindex: '0', text: claudeCode })));

    integration.appendChild(h('div', { class: 'card code-card' },
      cardHead(t('src.antiTitle'), null,
        makeButton(t('src.copy'), {
          cls: 'btn-sm', iconName: 'copy',
          onClick: function (ev) { copyWithToast(antiCode, ev.currentTarget, 'anti-hook', t('src.copied')); }
        })),
      h('p', { class: 'hint', text: t('src.antiHint') }),
      h('p', { class: 'hint', text: t('src.antiEvents') }),
      h('div', { class: 'path-line' },
        h('span', { class: 'muted', style: { fontSize: '11.5px' }, text: t('src.mergeInto') }),
        h('span', { class: 'path-text', text: '%USERPROFILE%\\.gemini\\config\\hooks.json' })),
      h('pre', { class: 'code-block', tabindex: '0', text: antiCode })));

    integration.appendChild(h('div', { class: 'card code-card' },
      cardHead(t('src.codexTitle'), null, null),
      h('p', { class: 'hint', text: t('src.codexHint') }),
      h('div', { class: 'path-line' },
        h('span', { class: 'path-text', text: '%USERPROFILE%\\.codex\\sessions' }))));

    const extDir = state.setupInfo && state.setupInfo.extensionDir ? String(state.setupInfo.extensionDir) : '';
    integration.appendChild(h('div', { class: 'card code-card' },
      cardHead(t('src.extTitle'), null, null),
      h('p', { class: 'hint', text: t('src.extHint') }),
      h('div', { class: 'path-line' },
        h('span', { class: 'muted', style: { fontSize: '11.5px' }, text: t('src.extDir') }),
        h('span', { class: 'path-text', text: extDir || '—' }),
        iconButton('copy', t('src.copy') + ' ' + t('src.extDir'), function (ev) {
          copyWithToast(extDir, ev.currentTarget, 'ext-dir', t('src.copied'));
        }, { disabled: !extDir }),
        makeButton(t('src.openExt'), {
          cls: 'btn-sm', iconName: 'folder', disabled: !extDir,
          onClick: function (ev) { openFolder('extension', ev.currentTarget); }
        })),
      h('div', { class: 'hint', style: { marginTop: '4px', fontWeight: '650' }, text: t('src.extStepsTitle') }),
      h('ol', { class: 'steps' }, [t('src.extStep1'), t('src.extStep2'), t('src.extStep3'), t('src.extStep4')].map(function (s) {
        return h('li', { text: s });
      }))));

    wrap.appendChild(integration);
    view.appendChild(wrap);
  }

  /* ============================================================
   * 13. Key linkage page
   * ============================================================ */

  function validateRulesText(text) {
    try {
      const obj = JSON.parse(text);
      if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
        return { ok: false, error: t('keys.rulesNotObject'), value: null };
      }
      return { ok: true, error: '', value: obj };
    } catch (e) {
      return { ok: false, error: String(e && e.message ? e.message : e), value: null };
    }
  }

  function rulesUi() {
    return {
      textarea: document.querySelector('.code-textarea'),
      saveBtn: document.querySelector('[data-rules-save]'),
      errorBox: document.querySelector('.editor-error'),
      status: document.querySelector('.editor-status')
    };
  }

  function updateRulesStatus(res, dirtyNow, ui) {
    ui = ui || rulesUi();
    if (!ui.status) return;
    ui.status.textContent = '';
    ui.status.className = 'editor-status ' + (res.ok ? 'ok' : 'bad');
    ui.status.setAttribute('role', res.ok ? 'status' : 'alert');
    ui.status.appendChild(icon(res.ok ? 'check' : 'alert'));
    if (res.ok) {
      ui.status.appendChild(document.createTextNode(t('keys.rulesValid') + ' · ' + (dirtyNow ? t('keys.rulesDirty') : t('keys.rulesClean'))));
    } else {
      ui.status.appendChild(document.createTextNode(t('keys.rulesInvalid') + res.error));
    }
    if (ui.errorBox) {
      ui.errorBox.classList.toggle('hidden', res.ok);
      ui.errorBox.textContent = res.ok ? '' : (t('keys.rulesInvalid') + res.error);
    }
    if (ui.saveBtn) ui.saveBtn.disabled = !res.ok;
  }

  function formatRules(btn) {
    return busyRun('rules:format', btn, async function () {
      const res = validateRulesText(state.rulesText);
      if (!res.ok) { toast(t('keys.rulesInvalid') + res.error, 'error'); return; }
      state.rulesText = JSON.stringify(res.value, null, 2);
      const ui = rulesUi();
      if (ui.textarea) ui.textarea.value = state.rulesText;
      updateRulesStatus(validateRulesText(state.rulesText), state.rulesText !== state.rulesBaseText, ui);
    });
  }

  function reloadRules(btn) {
    return busyRun('rules:reload', btn, async function () {
      if (state.rulesText !== state.rulesBaseText) {
        let ok = true;
        try { ok = window.confirm(t('keys.reloadConfirm')); } catch (e) { ok = true; }
        if (!ok) return;
      }
      await loadRules();
      if (state.rulesError) toast(t('keys.rulesLoadFail') + state.rulesError, 'error');
    });
  }

  function saveRules(btn) {
    return busyRun('rules:save', btn, async function () {
      const res = validateRulesText(state.rulesText);
      if (!res.ok) { toast(t('keys.rulesInvalid') + res.error, 'error'); updateRulesStatus(res, true); return; }
      try {
        const saved = await api('/rules', { method: 'POST', body: res.value });
        if (saved && typeof saved === 'object' && !Array.isArray(saved)) state.rulesText = JSON.stringify(saved, null, 2);
        else state.rulesText = JSON.stringify(res.value, null, 2);
        state.rulesBaseText = state.rulesText;
        toast(t('keys.rulesSaved'), 'success');
        if (state.tab === 'keys') renderPage();
      } catch (e) {
        toast(t('keys.rulesSaveFail') + errMsg(e), 'error');
      }
    });
  }

  function renderKeys(view) {
    const wrap = h('div', { class: 'page-inner' });
    wrap.appendChild(pageHead(t('keys.title'), t('keys.sub'), []));

    /* ----- how it works ----- */
    const how = h('div', { class: 'card' });
    how.appendChild(cardHead(t('keys.howTitle'), null));
    how.appendChild(h('h3', { class: 'card-title', style: { marginBottom: '10px' }, text: t('keys.atkTitle') }));
    how.appendChild(h('ul', { class: 'atk-list' },
      h('li', null, icon('keyboard'), h('strong', { text: t('keys.atkTop') }), h('span', { text: '→ ' + t('keys.atkTopVal') })),
      h('li', null, icon('keyboard'), h('strong', { text: t('keys.atkBottom') }), h('span', { text: '→ ' + t('keys.atkBottomVal') })),
      h('li', null, icon('sliders'), h('strong', { text: t('keys.atkKnob') }), h('span', { text: '→ ' + t('keys.atkKnobVal') }))));
    how.appendChild(h('p', { class: 'hint', style: { marginTop: '10px' }, text: t('keys.atkHint') }));
    how.appendChild(h('div', { class: 'divider' }));
    how.appendChild(h('h3', { class: 'card-title', style: { marginBottom: '10px' }, text: t('keys.scopeTitle') }));
    how.appendChild(h('ul', { class: 'scope-list' }, [t('keys.scope1'), t('keys.scope2'), t('keys.scope3'), t('keys.scope4')].map(function (s) {
      return h('li', null, icon('check'), h('span', { text: s }));
    })));
    wrap.appendChild(how);

    /* ----- mapping table ----- */
    const tableCard = h('div', { class: 'card' });
    tableCard.appendChild(cardHead(t('keys.tableTitle'), null));
    const rows = [
      [t('keys.rowKnobTurn'), t('keys.cellKnobTurnAi'), t('keys.cellKnobTurn'), t('keys.cellKnobTurn')],
      [t('keys.rowKnobPress'), t('keys.cellKnobPressAi'), t('keys.cellKnobPress'), t('keys.cellKnobPress')],
      [t('keys.rowTop'), t('keys.cellTopAi'), t('keys.cellTopWeb'), t('keys.cellTopOther')],
      [t('keys.rowBottom'), t('keys.cellBottomAi'), t('keys.cellBottomWeb'), t('keys.cellBottomOther')]
    ];
    tableCard.appendChild(h('div', { class: 'key-table-wrap' },
      h('table', { class: 'key-table' },
        h('thead', null, h('tr', null,
          h('th', { scope: 'col', text: t('keys.colControl') }),
          h('th', { scope: 'col', text: t('keys.colAi') }),
          h('th', { scope: 'col', text: t('keys.colWeb') }),
          h('th', { scope: 'col', text: t('keys.colOther') }))),
        h('tbody', null, rows.map(function (r) {
          return h('tr', null, r.map(function (c) { return h('td', { text: c }); }));
        })))));
    tableCard.appendChild(h('p', { class: 'hint', style: { marginTop: '10px' }, text: t('keys.webFootnote') }));
    wrap.appendChild(tableCard);

    /* ----- rules editor ----- */
    const rulesCard = h('div', { class: 'card' });
    rulesCard.appendChild(cardHead(t('keys.rulesTitle'), t('keys.rulesHint')));
    if (!state.rulesLoaded) {
      if (state.rulesError) {
        rulesCard.appendChild(h('div', { class: 'notice notice-bad' }, icon('alert'),
          h('div', null, h('strong', { text: t('keys.rulesLoadFail') }), h('div', { class: 'muted', text: state.rulesError })),
          makeButton(t('lt.retry'), {
            cls: 'btn-sm', onClick: function (ev) {
              busyRun('rules:retry', ev.currentTarget, function () { return loadRules(); });
            }
          })));
      } else {
        rulesCard.appendChild(h('div', { class: 'loading-card' },
          h('div', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: t('keys.rulesLoading') })));
      }
      wrap.appendChild(rulesCard);
      view.appendChild(wrap);
      return;
    }

    const validation = validateRulesText(state.rulesText);
    const textarea = h('textarea', {
      class: 'textarea code-textarea', rows: '24', spellcheck: 'false', autocomplete: 'off', autocapitalize: 'off', wrap: 'off',
      'aria-label': t('keys.rulesTitle'),
      onInput: function (ev) {
        state.rulesText = ev.target.value;
        updateRulesStatus(validateRulesText(state.rulesText), state.rulesText !== state.rulesBaseText);
      }
    });
    textarea.value = state.rulesText;
    const errorBox = h('div', { class: 'editor-error' + (validation.ok ? ' hidden' : ''), role: 'alert' });
    const saveBtn = makeButton(t('keys.rulesSave'), {
      cls: 'btn-primary', iconName: 'save', disabled: !validation.ok,
      onClick: function (ev) { saveRules(ev.currentTarget); }
    });
    saveBtn.setAttribute('data-rules-save', '');
    const status = h('span', { class: 'editor-status' });
    rulesCard.appendChild(textarea);
    rulesCard.appendChild(errorBox);
    rulesCard.appendChild(h('div', { class: 'editor-bar' },
      status,
      makeButton(t('keys.rulesFormat'), { cls: 'btn-sm', iconName: 'sliders', onClick: function (ev) { formatRules(ev.currentTarget); } }),
      makeButton(t('keys.rulesReload'), { cls: 'btn-sm', iconName: 'refresh', onClick: function (ev) { reloadRules(ev.currentTarget); } }),
      saveBtn));
    rulesCard.appendChild(h('p', { class: 'hint', style: { marginTop: '10px' }, text: t('keys.rulesNote') }));
    wrap.appendChild(rulesCard);
    view.appendChild(wrap);
    updateRulesStatus(validation, state.rulesText !== state.rulesBaseText);
  }

  /* ============================================================
   * 14. Setup & integration page
   * ============================================================ */

  function updateSetupHealthPanel() {
    if (!healthPanel) return;
    const hp = healthPanel;
    if (!hp.badge || !hp.badge.isConnected) { healthPanel = null; return; }
    const online = isOnline();
    const offline = state.hubReachable === false;
    hp.badge.classList.toggle('online', online);
    hp.badge.classList.toggle('offline', offline);
    hp.badge.classList.toggle('checking', !online && !offline);
    hp.labelEl.textContent = online ? t('conn.online') : (offline ? t('conn.offline') : t('conn.checking'));
    hp.timeSpan.textContent = t('setup.lastCheck') + ': ' + (state.healthAt ? fmtClock(state.healthAt) : t('setup.never'));
    hp.pre.textContent = state.health ? JSON.stringify(state.health, null, 2) : (offline ? t('setup.healthOffline') : t('setup.checkingShort'));
  }

  async function openFolder(which, btn) {
    return busyRun('open:' + which, btn, async function () {
      try {
        const res = await api('/open-folder', { method: 'POST', body: { which: which } });
        if (res && res.ok === false) throw new Error(String(res.error || ''));
        toast(t('setup.opened'), 'success', { duration: 1600 });
      } catch (e) {
        toast(t('setup.openFail') + errMsg(e), 'error');
      }
    });
  }

  function pathRow(label, value, opts) {
    opts = opts || {};
    const actions = h('div', { class: 'path-actions' });
    if (opts.copyKey) {
      actions.appendChild(makeButton(t('setup.copy'), {
        cls: 'btn-sm', iconName: 'copy', disabled: !value,
        ariaLabel: t('setup.copy') + ' ' + label,
        onClick: function (ev) { copyWithToast(String(value || ''), ev.currentTarget, opts.copyKey, t('src.copied')); }
      }));
    }
    if (opts.open) {
      actions.appendChild(makeButton(t('setup.open'), {
        cls: 'btn-sm', iconName: 'folder',
        onClick: function (ev) { openFolder(opts.open, ev.currentTarget); }
      }));
    }
    return h('div', { class: 'path-row' },
      h('span', { class: 'path-label', text: label }),
      h('span', { class: 'path-value', text: value ? String(value) : '—' }),
      actions.childNodes.length ? actions : null);
  }

  async function retrySetupInfo(btn) {
    return busyRun('setup:retry', btn, async function () {
      await loadSetupInfo();
      if (state.setupError) toast(t('setup.infoMissing') + ' ' + state.setupError, 'error');
      if (state.tab === 'setup' || state.tab === 'sources') renderPage();
    });
  }

  function renderSetup(view) {
    const wrap = h('div', { class: 'page-inner' });
    wrap.appendChild(pageHead(t('setup.title'), t('setup.sub'), []));

    /* ----- paths card ----- */
    const pathsCard = h('div', { class: 'card' });
    pathsCard.appendChild(cardHead(t('setup.pathsTitle'), t('setup.pathsHint')));
    const info = state.setupInfo;
    if (!info) {
      pathsCard.appendChild(h('div', { class: 'notice ' + (state.setupError ? 'notice-bad' : 'notice-info') },
        icon(state.setupError ? 'alert' : 'info'),
        h('div', null, h('div', { text: t('setup.infoMissing') + (state.setupError ? ' ' + state.setupError : '') })),
        makeButton(t('lt.retry'), { cls: 'btn-sm', onClick: function (ev) { retrySetupInfo(ev.currentTarget); } })));
    } else {
      const rows = [
        { label: t('setup.installDir'), value: info.installDir, open: 'install', copyKey: 'install' },
        { label: t('setup.dataDir'), value: info.dataDir, open: 'data', copyKey: 'data' },
        { label: t('setup.hooksDir'), value: info.hooksDir, copyKey: 'hooks' },
        { label: t('setup.claudeHook'), value: info.claudeHook, copyKey: 'claudeHook' },
        { label: t('setup.antiHook'), value: info.antigravityHook, copyKey: 'antiHook' },
        { label: t('setup.extDir'), value: info.extensionDir, open: 'extension', copyKey: 'extensionDir' },
        { label: t('setup.pythonExe'), value: info.pythonExe, copyKey: 'pythonExe' }
      ];
      const table = h('div', { class: 'path-table' }, rows.map(function (r) {
        return pathRow(r.label, r.value, { open: r.open, copyKey: r.copyKey });
      }));
      table.appendChild(pathRow(t('setup.logsDir'), t('setup.logsValue'), { open: 'logs' }));
      pathsCard.appendChild(table);
      pathsCard.appendChild(h('div', { class: 'badge-row', style: { marginTop: '12px' } },
        h('span', { class: 'badge', text: t('setup.version') + ' ' + (info.version ? String(info.version) : '—') }),
        h('span', { class: 'badge', text: t('setup.platform') + ' ' + (info.platform ? String(info.platform) : '—') })));
    }
    wrap.appendChild(pathsCard);

    /* ----- health check card ----- */
    const healthCard = h('div', { class: 'card' });
    healthCard.appendChild(cardHead(t('setup.healthTitle'), t('setup.healthHint')));
    const dotEl = h('span', { class: 'dot', 'aria-hidden': 'true' });
    const labelEl = h('span', {});
    const badge = h('span', { class: 'conn-pill checking' }, dotEl, labelEl);
    const timeSpan = h('span', { class: 'health-meta' });
    const pre = h('pre', { class: 'code-block', tabindex: '0' });
    healthCard.appendChild(h('div', { class: 'health-status' },
      badge,
      timeSpan,
      makeButton(t('setup.refresh'), {
        cls: 'btn-sm', iconName: 'refresh',
        onClick: function (ev) {
          busyRun('setup:health', ev.currentTarget, async function () {
            await pollHealth();
            updateSetupHealthPanel();
          });
        }
      }),
      makeButton(t('setup.copyJson'), {
        cls: 'btn-sm', iconName: 'copy',
        onClick: function (ev) {
          copyWithToast(JSON.stringify(state.health || {}, null, 2), ev.currentTarget, 'health', t('src.copied'));
        }
      })));
    healthCard.appendChild(pre);
    wrap.appendChild(healthCard);
    healthPanel = { badge: badge, labelEl: labelEl, timeSpan: timeSpan, pre: pre };

    /* ----- start with Windows ----- */
    const autoCard = h('div', { class: 'card' });
    autoCard.appendChild(cardHead(t('setup.autostartTitle'), null));
    autoCard.appendChild(h('ol', { class: 'steps' }, [t('setup.autostart1'), t('setup.autostart2'), t('setup.autostart3')].map(function (s) {
      return h('li', { text: s });
    })));
    wrap.appendChild(autoCard);

    /* ----- FAQ ----- */
    const faqCard = h('div', { class: 'card' });
    faqCard.appendChild(cardHead(t('setup.faqTitle'), null));
    const faqItems = [
      ['setup.faq1q', ['setup.faq1a1', 'setup.faq1a2', 'setup.faq1a3']],
      ['setup.faq2q', ['setup.faq2a1', 'setup.faq2a2', 'setup.faq2a3']],
      ['setup.faq3q', ['setup.faq3a1', 'setup.faq3a2', 'setup.faq3a3']],
      ['setup.faq4q', ['setup.faq4a1']],
      ['setup.faq5q', ['setup.faq5a1']]
    ];
    faqCard.appendChild(h('div', { class: 'faq' }, faqItems.map(function (item, index) {
      return h('details', index === 0 ? { open: true } : null,
        h('summary', { text: t(item[0]) }),
        h('div', { class: 'faq-body' }, item[1].map(function (k) { return h('p', { text: t(k) }); })));
    })));
    wrap.appendChild(faqCard);

    view.appendChild(wrap);
    updateSetupHealthPanel();
  }

  /* ============================================================
   * 15. Boot
   * ============================================================ */

  async function init() {
    state.lang = loadLang();
    const hashTab = location.hash.replace(/^#/, '');
    state.tab = TABS.indexOf(hashTab) >= 0 ? hashTab : 'overview';
    applyStaticTexts();
    updateHeader();
    bindShell();

    // First health poll runs immediately; catalog/setup/config loads run in parallel.
    pollHealth();
    await Promise.allSettled([loadCatalog(), loadSetupInfo(), loadHubConfig()]);

    state.booted = true;
    renderPage();
    updateHeader();
    onEnterTab(state.tab);
    if (pollTimer === null) pollTimer = setInterval(pollHealth, 2000);
  }

  init().catch(function (e) {
    state.booted = true;
    try { updateHeader(); } catch (err) { /* ignore */ }
    const view = document.getElementById('view');
    if (view) {
      view.textContent = '';
      view.appendChild(h('div', { class: 'notice notice-bad', style: { marginTop: '20px' } }, icon('alert'),
        h('div', null, h('strong', { text: t('error.badResponse') }), h('div', { class: 'muted', text: errMsg(e) }))));
    }
  });
})();
