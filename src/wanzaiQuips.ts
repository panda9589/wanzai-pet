/**
 * WanZai quips — the "walking danmaku machine".
 *
 * WanZai (顽顽崽) is an unofficial, high-sensitivity (HSP) little gremlin with a
 * sharp tongue and a soft heart: it heckles your typing speed, complains that
 * the desk is too crowded, tells you to drink water, and pretends it was not
 * waiting for you when you come back after a break.
 *
 * Design notes:
 * - Pure timing / counters, no timers inside the engine except one housekeeping
 *   interval, so it can be driven from the existing input paths of main.ts.
 * - Every trigger has its own cooldown, plus a global cooldown so that quips
 *   never turn into spam and never fight an AI session bubble for the same line.
 * - Lines are short on purpose: they have to read at 100% on a 420px window.
 */

export type QuipLang = 'zh' | 'en';

export interface WanZaiQuipOptions {
  /** Emit one line. Wired to the pet's bubble stack. */
  say: (text: string, ttlMs: number) => void;
  /** Current UI language, resolved lazily so a language switch is picked up. */
  getLang: () => QuipLang;
  /** Privacy (password field) mode: stay quiet, no heckling while typing secrets. */
  isMuted?: () => boolean;
}

type Trigger = 'streak' | 'comeback' | 'nightOwl' | 'breakNudge' | 'petTap' | 'privacyOn' | 'privacyOff' | 'greeting';

const LINES: Record<Trigger, { zh: string[]; en: string[] }> = {
  greeting: {
    zh: [
      '我来了。桌面这么乱，先别管我。',
      '顽崽到岗。今天也是非官方的那种。',
      '开机了？我正好睡醒。',
      '我在这儿，键盘借我一半。',
    ],
    en: [
      'I am here. The desktop is a mess, deal with that later.',
      'WanZai reporting for duty. Unofficial, as always.',
      'You booted up? I just woke up.',
      'I am here. Sharing the keyboard with you.',
    ],
  },
  streak: {
    zh: [
      '手速这么快，是在写 bug 还是删 bug？',
      '键盘要冒烟了，我给你扶着点。',
      '这么快……行吧，我承认你比我打字快。',
      '我数着呢，你刚才一口气敲了六十下。',
      '别急着赶稿，字又不会跑。',
    ],
    en: [
      'That fast — writing bugs or deleting them?',
      'The keyboard is smoking. I am holding it down for you.',
      'Fine, you type faster than me. I admit it.',
      'I counted. Sixty keys in one breath.',
      'Slow down, the words are not running away.',
    ],
  },
  comeback: {
    zh: [
      '回来了？我刚好在发呆，不是在等你。',
      '哦，你还知道回来。',
      '你走的这几分钟我把桌面重新巡视了一遍。',
      '欢迎回来，键盘还是温的。',
    ],
    en: [
      'You are back. I was staring into space, not waiting. Obviously.',
      'Oh. You remembered this desk exists.',
      'While you were gone I inspected the entire desktop. Twice.',
      'Welcome back. The keyboard is still warm.',
    ],
  },
  nightOwl: {
    zh: [
      '凌晨了。你眼睛不困，我替你困。',
      '这个点还在敲键盘的人，我一般都劝不动。',
      '夜里的字容易写得又长又丧，你确定要发吗？',
      '我可以陪你熬，但我不负责你的黑眼圈。',
    ],
    en: [
      'It is the middle of the night. Your eyes are fine, mine are tired for you.',
      'People who type at this hour never listen to me.',
      'Night writing always comes out long and sad. Sure you want to send it?',
      'I will stay up with you. Your dark circles are your own problem.',
    ],
  },
  breakNudge: {
    zh: [
      '你已经坐了快一小时了，起来走两步，我数着。',
      '喝口水。这不是关心，是我怕你手抖。',
      '颈椎在报警，你听得见吗？',
      '歇五分钟，桌面有我看着。',
    ],
    en: [
      'You have been sitting for an hour. Stand up. I am counting.',
      'Drink water. Not because I care — because shaky hands are bad for typing.',
      'Your neck is filing a complaint. Can you hear it?',
      'Take five. I will watch the desk.',
    ],
  },
  petTap: {
    zh: [
      '摸头可以，别摸我天线。',
      '哼，这次算你有眼光。',
      '再摸一下……我是说，够了。',
      '我高敏感，摸之前说一声。',
      '毛会被你摸乱的，我好不容易理顺的。',
    ],
    en: [
      'Head pats are allowed. The antenna is not.',
      'Hmph. Good taste, at least.',
      'One more… I mean, that is enough.',
      'I am highly sensitive. Warn me before petting.',
      'You are messing up the fur. It took me ages.',
    ],
  },
  privacyOn: {
    zh: ['眼罩戴好了，我什么都没看见。', '密码时间，我装睡。'],
    en: ['Blindfold on. I saw nothing.', 'Password time. Pretending to sleep.'],
  },
  privacyOff: {
    zh: ['摘了。刚才那段我确实没看。', '眼罩有点闷，你继续。'],
    en: ['Off. I genuinely did not look.', 'That blindfold is stuffy. Carry on.'],
  },
};

const GLOBAL_COOLDOWN_MS = 75_000;
const TRIGGER_COOLDOWN_MS: Record<Trigger, number> = {
  greeting: 4 * 60 * 60_000,
  streak: 6 * 60_000,
  comeback: 8 * 60_000,
  nightOwl: 3 * 60 * 60_000,
  breakNudge: 80 * 60_000,
  petTap: 90_000,
  privacyOn: 20 * 60_000,
  privacyOff: 20 * 60_000,
};

const STREAK_WINDOW_MS = 20_000;
const STREAK_KEYS = 55;
const IDLE_COMEBACK_MS = 11 * 60_000;
const BREAK_NUDGE_MS = 55 * 60_000;

export class WanZaiQuips {
  private readonly opts: WanZaiQuipOptions;
  private lastSaidAt = 0;
  private lastKeyAt = 0;
  private sessionStartAt = 0;
  private lastBreakNudgeAt = 0;
  private readonly lastTriggerAt = new Map<Trigger, number>();
  private recentKeys: number[] = [];
  private petTaps: number[] = [];
  private privacy = false;
  private housekeeping: number | null = null;

  constructor(opts: WanZaiQuipOptions) {
    this.opts = opts;
    this.sessionStartAt = Date.now();
    this.lastBreakNudgeAt = Date.now();
    this.housekeeping = window.setInterval(() => this.tick(), 20_000);
  }

  /** One line shortly after launch, so a fresh start is not silent. */
  public greet(): void {
    const now = Date.now();
    if (!this.canSay('greeting', now)) return;
    this.say('greeting', now, 6500);
  }

  /** Called for every real (non-repeat) physical key press. */
  public notifyKey(): void {
    const now = Date.now();
    const cameBackFromIdle = this.lastKeyAt > 0 && now - this.lastKeyAt > IDLE_COMEBACK_MS;
    this.lastKeyAt = now;

    this.recentKeys.push(now);
    if (this.recentKeys.length > 400) this.recentKeys.splice(0, this.recentKeys.length - 400);
    const windowStart = now - STREAK_WINDOW_MS;
    while (this.recentKeys.length > 0 && this.recentKeys[0] < windowStart) this.recentKeys.shift();

    if (cameBackFromIdle && this.canSay('comeback', now)) {
      this.say('comeback', now, 7000);
      return;
    }
    if (this.recentKeys.length >= STREAK_KEYS && this.canSay('streak', now)) {
      this.say('streak', now, 6500);
      this.recentKeys.length = 0;
      return;
    }
    const hour = new Date().getHours();
    if ((hour >= 0 && hour < 5) && this.canSay('nightOwl', now)) {
      this.say('nightOwl', now, 7500);
      return;
    }
    if (now - this.lastBreakNudgeAt > BREAK_NUDGE_MS && this.canSay('breakNudge', now)) {
      this.lastBreakNudgeAt = now;
      this.say('breakNudge', now, 8000);
    }
  }

  /** Called when the user pets / taps the character. */
  public notifyPetTap(): void {
    const now = Date.now();
    this.petTaps.push(now);
    if (this.petTaps.length > 24) this.petTaps.shift();
    // Only react to a deliberate burst of pats, not a single accidental click.
    if (this.petTaps.filter((t) => now - t < 5000).length < 4) return;
    if (!this.canSay('petTap', now)) return;
    this.petTaps.length = 0;
    this.say('petTap', now, 6000);
  }

  /** Privacy mode (password boxes) toggles the blindfold; comment on the edges only. */
  public notifyPrivacyMode(active: boolean): void {
    if (active === this.privacy) return;
    this.privacy = active;
    const now = Date.now();
    const trigger: Trigger = active ? 'privacyOn' : 'privacyOff';
    if (!this.canSay(trigger, now)) return;
    this.say(trigger, now, 5500);
  }

  public dispose(): void {
    if (this.housekeeping !== null) {
      window.clearInterval(this.housekeeping);
      this.housekeeping = null;
    }
  }

  /** Periodic nudge so a long silent stretch still gets one caring line. */
  private tick(): void {
    const now = Date.now();
    if (this.lastKeyAt === 0) return;
    if (now - this.lastKeyAt > 3 * 60_000) return;
    if (now - this.lastBreakNudgeAt <= BREAK_NUDGE_MS) return;
    if (!this.canSay('breakNudge', now)) return;
    this.lastBreakNudgeAt = now;
    this.say('breakNudge', now, 8000);
  }

  private canSay(trigger: Trigger, now: number): boolean {
    if (this.opts.isMuted?.()) return false;
    if (this.privacy) return false;
    if (now - this.lastSaidAt < GLOBAL_COOLDOWN_MS) return false;
    const last = this.lastTriggerAt.get(trigger) ?? 0;
    return now - last >= TRIGGER_COOLDOWN_MS[trigger];
  }

  private say(trigger: Trigger, now: number, ttlMs: number): void {
    const lang = this.opts.getLang();
    const pool = LINES[trigger][lang];
    if (!pool || pool.length === 0) return;
    const text = pool[Math.floor(Math.random() * pool.length)];
    this.lastSaidAt = now;
    this.lastTriggerAt.set(trigger, now);
    this.opts.say(text, ttlMs);
  }
}