import type { Sprite2DLayerKey, Sprite2DSpec } from './wardrobeTypes';

export interface PlazaSprite2DFrameState {
  dt: number;
  catCenterX: number;
  catTopY: number;
  catBaseY: number;
  catHeight: number;
  kbCenterY: number;
  kbHeight: number;
  lookX: number;
  lookY: number;
  leftTapTarget: number;
  rightTapTarget: number;
  leftOffsetX: number;
  rightOffsetX: number;
  squash: number;
  headTilt: number;
  purrShift: number;
  scruffAmount: number;
  scruffSwing: number;
  petEnergy: number;
  boopAmount: number;
  sleepAmount: number;
  blinkProgress: number;
  privacyMode: boolean;
  /** True while user is actively moving or clicking the desk mouse/trackpad. */
  mouseActive?: boolean;
  mouseLeftDown?: boolean;
  mouseRightDown?: boolean;
  /** Current logical canvas position of the desk mouse top (viewer-left). */
  mouseTarget?: { x: number; y: number } | null;
  /** Resting logical canvas home position of the desk mouse (for delta tracking on custom leftPawMouse layers). */
  mouseHome?: { x: number; y: number } | null;
  /** Continuous AI-companion "Thinking (思考中)" pose weight [0, 1] and phase-accumulated clock. */
  thinkAmt?: number;
  thinkPhase?: number;
}

function clampNum(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function approach(rate: number, dt: number): number {
  return 1 - Math.exp(-rate * dt);
}

interface ComputedSpriteTransform {
  cx: number;
  cy: number;
  boxSize: number;
  sx: number;
  sy: number;
  rot: number;
  mouseDxTotal: number;
  mouseDyTotal: number;
  bodyShiftRatio: number;
  mouseMoveDx: number;
  mouseMoveDy: number;
  thinkAmt: number;
  thinkPhase: number;
}

/**
 * Desktop Canvas 2D renderer for Skin Plaza `kind: "sprite_2d"` layered characters.
 * Integrates cleanly with WanZai's real 2D mechanical keyboard, mouse, Edge-Peek,
 * scruff drag, pet/boop/sleep/privacy modes, and strictly uses phase-accumulated timers.
 *
 * Mouse grip works in two automatic tiers:
 * 1. If the skin supplies an optional `leftPawMouse` pose layer, it switches smoothly to that
 *    layer while tracking live mouse displacement & clicks.
 * 2. Otherwise (all existing 12-slot skins), the engine automatically blends a natural body
 *    side-lean + leftPaw reach straight onto WanZai's left-side desk mouse!
 */
export class PlazaSprite2DRenderer {
  private spec: Sprite2DSpec | null = null;
  private specSig = '';
  private images = new Map<Sprite2DLayerKey, HTMLImageElement>();
  private onImageReady: (() => void) | null = null;

  // Strictly phase-accumulated animation clocks (no elapsed * dynamicFreq glitches)
  private breathPhase = 0;
  private tailPhase = 0;
  private leftTap = 0;
  private rightTap = 0;

  // Smooth mouse-grip blend & click depression states
  private mouseBlend = 0;
  private mousePress = 0;

  public setOnImageReady(cb: (() => void) | null): void {
    this.onImageReady = cb;
  }

  public isActive(): boolean {
    return this.spec !== null;
  }

  public shouldShowKeyboard(): boolean {
    return this.spec ? this.spec.showKuroKeyboard !== false : true;
  }

  public setSpec(spec: Sprite2DSpec | null): void {
    if (!spec || !spec.layers || Object.keys(spec.layers).length === 0) {
      if (this.spec !== null) {
        this.spec = null;
        this.specSig = '';
        this.images.clear();
        this.mouseBlend = 0;
        this.mousePress = 0;
      }
      return;
    }

    const sig = Object.entries(spec.layers)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([k, v]) => `${k}:${v?.assetId || ''}:${v?.dataUrl ? v.dataUrl.length : v?.url || ''}`)
      .join('|');
    if (sig === this.specSig && this.spec) {
      this.spec = spec;
      return;
    }

    this.spec = spec;
    this.specSig = sig;
    this.images.clear();

    const loadToken = sig;
    for (const [k, ref] of Object.entries(spec.layers)) {
      if (!ref) continue;
      const src = ref.dataUrl || ref.url;
      if (!src) continue;
      const img = new Image();
      if (!src.startsWith('data:')) {
        img.crossOrigin = 'anonymous';
      }
      img.onload = () => {
        if (this.specSig !== loadToken) return;
        this.images.set(k as Sprite2DLayerKey, img);
        this.onImageReady?.();
      };
      img.src = src;
    }
  }

  public clear(): void {
    this.setSpec(null);
  }

  private computeTransform(state: PlazaSprite2DFrameState): ComputedSpriteTransform {
    const dt = Math.min(0.05, Math.max(0.001, state.dt));
    const breathFreq = state.sleepAmount > 0.35 ? 1.35 : 2.35;
    const tailFreq = state.sleepAmount > 0.35 ? 1.1 : 3.0;
    this.breathPhase = (this.breathPhase + dt * breathFreq) % (Math.PI * 2);
    this.tailPhase = (this.tailPhase + dt * tailFreq) % (Math.PI * 2);

    const mouseWanted =
      Boolean(state.mouseActive) &&
      !state.privacyMode &&
      state.sleepAmount < 0.45 &&
      state.scruffAmount < 0.2;
    const clickWanted = mouseWanted && Boolean(state.mouseLeftDown || state.mouseRightDown);

    this.mouseBlend += ((mouseWanted ? 1 : 0) - this.mouseBlend) * approach(12, dt);
    if (this.mouseBlend < 0.003 && !mouseWanted) this.mouseBlend = 0;

    this.mousePress += ((clickWanted ? 1 : 0) - this.mousePress) * approach(28, dt);
    if (this.mousePress < 0.003 && !clickWanted) this.mousePress = 0;

    // Smooth snappy rise + natural spring decay for left & right paw strikes
    const riseRate = Math.min(1, dt * 36);
    const fallRate = Math.min(1, dt * 15);
    const effectiveLeftTap = mouseWanted ? 0 : state.leftTapTarget;
    this.leftTap +=
      (effectiveLeftTap - this.leftTap) * (effectiveLeftTap > this.leftTap ? riseRate : fallRate);
    this.rightTap +=
      (state.rightTapTarget - this.rightTap) * (state.rightTapTarget > this.rightTap ? riseRate : fallRate);

    const amp = this.spec?.breathAmp ?? 0.025;
    const breath = Math.sin(this.breathPhase) * amp * (1 + state.sleepAmount * 0.45);
    const typingSquash = Math.max(-0.08, Math.min(0.12, state.squash * 0.07));
    const scruffStretch = state.scruffAmount * 0.08;

    const sy = 1 + breath - typingSquash + scruffStretch - this.mousePress * 0.015;
    const sx = 1 - breath * 0.55 + typingSquash * 0.65 - scruffStretch * 0.55 + this.mousePress * 0.01;

    // Fit cleanly right above WanZai's 2D mechanical keyboard so the sprite rests naturally on the desk
    // (bottom 80%..100% tucks neatly behind the 316..390 keyboard deck with zero floating gap or bottom bleed)
    const kbTop = state.kbCenterY - state.kbHeight * 0.5;
    const boxSize = Math.max(216, Math.min(268, state.catHeight * 1.18));
    const petBob = state.petEnergy > 0.05 ? -Math.abs(Math.sin(this.breathPhase * 2.4)) * 5 * state.petEnergy : 0;
    const boopLift = state.boopAmount > 0.02 ? -state.boopAmount * 7 : 0;
    const scruffLift = -state.scruffAmount * 22;

    const showKb = this.shouldShowKeyboard();
    const mouseCfg = this.spec?.mouse;
    // How much of the reach is taken by leaning the whole body vs. sliding the
    // paw. Skins that bake a grip pose (leftPawMouse) draw their arm against the
    // leaned-in body, so they need the same lean a bare sprite gets; defaulting
    // them to a mostly-sliding pose leaves the hand short of the mouse.
    const bodyShiftRatio = clampNum(mouseCfg?.bodyShiftRatio ?? 0.72, 0, 0.72);

    // Where the left paw actually hangs at rest (the art's hand centre, not the
    // graphic's bounding box) - the reach maths measures from here.
    const restPawX = state.catCenterX - boxSize * 0.3;
    const restPawY = kbTop + 8;
    const mouseDxTotal = showKb
      ? state.mouseTarget
        ? clampNum(state.mouseTarget.x - restPawX, -boxSize * 0.34, boxSize * 0.14)
        : -boxSize * 0.218
      : 0;
    const mouseDyTotal = showKb
      ? state.mouseTarget
        ? clampNum(state.mouseTarget.y - restPawY, -boxSize * 0.14, boxSize * 0.18)
        : boxSize * 0.04
      : 0;

    const mouseMoveDx =
      state.mouseTarget && state.mouseHome
        ? clampNum(state.mouseTarget.x - state.mouseHome.x, -16, 16)
        : 0;
    const mouseMoveDy =
      state.mouseTarget && state.mouseHome
        ? clampNum(state.mouseTarget.y - state.mouseHome.y, -12, 12)
        : 0;

    const bodyShiftX = (showKb ? mouseDxTotal * bodyShiftRatio : mouseMoveDx * 0.32) * this.mouseBlend;
    const thinkAmt =
      !state.privacyMode && state.sleepAmount < 0.35 && state.scruffAmount < 0.15
        ? clampNum(state.thinkAmt ?? 0, 0, 1) * (1 - this.mouseBlend)
        : 0;
    const thinkPhase = state.thinkPhase ?? 0;

    const cx = state.catCenterX + state.purrShift + bodyShiftX;
    const cy =
      (this.shouldShowKeyboard() ? kbTop - boxSize * 0.26 : state.catTopY + state.catHeight * 0.52) +
      petBob +
      boopLift +
      scruffLift +
      this.mousePress * 1.5 -
      Math.sin(thinkPhase) * 1.6 * thinkAmt;
    const rot =
      state.headTilt * 0.28 +
      state.scruffSwing * 0.24 * Math.max(0.25, state.scruffAmount) +
      (this.rightTap - this.leftTap) * 0.028 -
      this.mouseBlend * 0.055 +
      (0.055 + Math.sin(thinkPhase) * 0.024) * thinkAmt;

    return {
      cx,
      cy,
      boxSize,
      sx,
      sy,
      rot,
      mouseDxTotal,
      mouseDyTotal,
      bodyShiftRatio,
      mouseMoveDx,
      mouseMoveDy,
      thinkAmt,
      thinkPhase,
    };
  }

  private drawLayer(
    ctx: CanvasRenderingContext2D,
    key: Sprite2DLayerKey,
    boxSize: number,
    extraRotDeg = 0,
    extraDx = 0,
    extraDy = 0,
  ): void {
    const img = this.images.get(key);
    const ref = this.spec?.layers[key];
    if (!img || !ref) return;
    const scale = ref.scale ?? 1;
    const px = ((ref.pivotX ?? 0.5) - 0.5) * boxSize;
    const py = ((ref.pivotY ?? 0.5) - 0.5) * boxSize;
    ctx.save();
    ctx.translate((ref.x ?? 0) * boxSize * 0.5 + extraDx + px, (ref.y ?? 0) * boxSize * 0.5 + extraDy + py);
    if (extraRotDeg) ctx.rotate((extraRotDeg * Math.PI) / 180);
    ctx.scale(scale, scale);
    ctx.drawImage(img, -boxSize / 2 - px, -boxSize / 2 - py, boxSize, boxSize);
    ctx.restore();
  }

  private lastTransform: ComputedSpriteTransform | null = null;

  /**
   * Soft blob under a paw so it reads as resting on the desk instead of pasted
   * over it. `cx/cy` is the paw's contact point in the current (transformed)
   * space; the gradient keeps it from looking like a stamped circle.
   */
  private pawShadow(ctx: CanvasRenderingContext2D, cx: number, cy: number, r: number): void {
    if (r <= 0.5) return;
    const g = ctx.createRadialGradient(cx, cy, r * 0.15, cx, cy, r);
    g.addColorStop(0, 'rgba(58, 34, 12, 0.34)');
    g.addColorStop(0.55, 'rgba(58, 34, 12, 0.16)');
    g.addColorStop(1, 'rgba(58, 34, 12, 0)');
    ctx.save();
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.ellipse(cx, cy, r, r * 0.55, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  /** Layer 1 (behind keyboard): tail, base body, cursor-tracking eyes, expressions & overlay. */
  public renderBody(ctx: CanvasRenderingContext2D, state: PlazaSprite2DFrameState): void {
    if (!this.spec) return;
    const tf = this.computeTransform(state);
    this.lastTransform = tf;

    ctx.save();
    ctx.translate(tf.cx, tf.cy);
    ctx.rotate(tf.rot);
    ctx.scale(tf.sx, tf.sy);

    this.drawLayer(ctx, 'tail', tf.boxSize, Math.sin(this.tailPhase) * (9 + state.petEnergy * 9 + state.squash * 4));
    this.drawLayer(ctx, 'base', tf.boxSize);
    // Gaze. Horizontal travel is free, vertical is not: the pupil sits flush
    // under the brow, so letting it slide down tears a light gap open along that
    // edge. Upward travel just tucks it under the brow (ink on ink), so the
    // vertical term is one-sided and deliberately small.
    // Travel is also kept inside the sclera: past ~4px the pupil starts to ride
    // over the lid crease and drags the repaired lid edge with it.
    const gazeX = Math.max(-1, Math.min(1, state.lookX)) * tf.boxSize * 0.014;
    const gazeY = Math.min(0, Math.max(-1, Math.min(1, state.lookY))) * tf.boxSize * 0.009;
    this.drawLayer(ctx, 'eyes', tf.boxSize, 0, gazeX, gazeY);

    if (state.privacyMode && this.images.has('privacy')) {
      this.drawLayer(ctx, 'privacy', tf.boxSize);
    } else if (state.sleepAmount > 0.45 && this.images.has('sleep')) {
      this.drawLayer(ctx, 'sleep', tf.boxSize);
    } else if (state.scruffAmount > 0.35 && this.images.has('startled')) {
      // Picked up by the scruff: eyes wide, mouth open.
      this.drawLayer(ctx, 'startled', tf.boxSize);
    } else if (state.boopAmount > 0.45 && this.images.has('pout')) {
      // Poked in the face: annoyed pout, brows down.
      this.drawLayer(ctx, 'pout', tf.boxSize);
    } else if (state.petEnergy > 0.25 && this.images.has('happy')) {
      this.drawLayer(ctx, 'happy', tf.boxSize);
    } else if (this.mousePress > 0.35 && this.images.has('happy')) {
      // Clicked the desk mouse: a pleased squint while the paw holds it down.
      this.drawLayer(ctx, 'happy', tf.boxSize);
    } else if (state.squash > 0.5 && this.images.has('pout')) {
      // Being typed over for a while: the brows come down. This is the grumpy
      // face he wears while the keyboard rattles under him.
      this.drawLayer(ctx, 'pout', tf.boxSize);
    } else if (state.blinkProgress > 0.45 && this.images.has('blink')) {
      this.drawLayer(ctx, 'blink', tf.boxSize);
    }

    this.drawLayer(ctx, 'overlay', tf.boxSize);
    ctx.restore();
  }

  /** Layer 3 (in front of keyboard): left & right paws slapping real pressed keys or gripping the desk mouse. */
  public renderPaws(ctx: CanvasRenderingContext2D, state: PlazaSprite2DFrameState): void {
    if (!this.spec) return;
    const tf = this.lastTransform ?? this.computeTransform(state);

    ctx.save();
    ctx.translate(tf.cx, tf.cy);
    ctx.rotate(tf.rot);
    ctx.scale(tf.sx, tf.sy);

    const showKb = this.shouldShowKeyboard();
    const strikeDrop = tf.boxSize * 0.055;
    const safeLeftKeyOx = clampNum(state.leftOffsetX, -tf.boxSize * 0.036, tf.boxSize * 0.036);
    const safeRightKeyOx = clampNum(state.rightOffsetX, -tf.boxSize * 0.036, tf.boxSize * 0.036);
    const mb = this.mouseBlend;
    const mouseCfg = this.spec.mouse;
    const extraReachX = clampNum(mouseCfg?.reachX ?? 0, -0.35, 0.35) * tf.boxSize * 0.35;
    const extraReachY = clampNum(mouseCfg?.reachY ?? 0, -0.25, 0.25) * tf.boxSize * 0.35;
    const clickDrop = this.mousePress * tf.boxSize * 0.024;
    // Hanging by the scruff: both arms flail out of sync with the tail swing.
    // Small angles only - these arms are long enough to reach the keys now, so
    // a big swing throws the paw clean across the desk.
    const flail = Math.max(0, Math.min(1, state.scruffAmount));
    const flailDeg = flail * (6 + 5 * Math.sin(this.tailPhase * 3));
    const flailY = -flail * tf.boxSize * 0.02;
    // Boop: both paws jump up and outward for a beat, like he flinched.
    const boopPawY = -Math.min(1, state.boopAmount) * tf.boxSize * 0.035;
    const boopPawDeg = Math.min(1, state.boopAmount) * 7;
    // Petting: the paws sway with the purr instead of hanging dead still.
    const petSway = Math.min(1, state.petEnergy) * Math.sin(this.tailPhase * 1.6) * 3.2;
    const petSwayY = Math.min(1, state.petEnergy) * Math.cos(this.tailPhase * 2.7) * tf.boxSize * 0.006;

    const lpRef = this.spec.layers.leftPaw;
    // Contact shadow: where each paw's palm lands. The offsets are taken from the
// paw art in the 512px layer (palm centre x 93.5 / mirrored, palm bottom y 421)
// and rotated about the layer's own pivot, so the blob follows the arm.
    const palmArtX = 93.5 / 512;
    const palmArtY = 421 / 512;
    const shadowR = tf.boxSize * 0.078 * (1 - flail * 0.55);
    const shadowAt = (sign: number, ref: { pivotX?: number; pivotY?: number } | undefined, deg: number, dx: number, dy: number) => {
      const pvx = ref?.pivotX ?? 0.5;
      const pvy = ref?.pivotY ?? 0.5;
      const rad = (deg * Math.PI) / 180;
      // palm offset measured from the pivot, which is what the layer rotates
      // about; the right arm's art is the mirrored copy, so its palm x flips too
      const palmX = sign < 0 ? palmArtX : 1 - palmArtX;
      const armX = (palmX - pvx) * tf.boxSize;
      const armY = (palmArtY - pvy) * tf.boxSize;
      const rx = armX * Math.cos(rad) - armY * Math.sin(rad);
      const ry = armX * Math.sin(rad) + armY * Math.cos(rad);
      this.pawShadow(
        ctx,
        dx + (pvx - 0.5) * tf.boxSize + rx,
        dy + (pvy - 0.5) * tf.boxSize + ry,
        shadowR,
      );
    };

    if (mb > 0.5 && this.images.has('leftPawMouse')) {
      // Baked grip pose. The art is pre-bent so the paw sits on the desk mouse
      // once the body has leaned in, which means the shoulder never rotates and
      // no gap can open at the joint. Only a hair of tracking is layered on top
      // for when the pointer pulls the body further than the bake assumes.
      const bakedAt = tf.boxSize * 0.0653;
      const track = clampNum(tf.mouseDxTotal * (1 - tf.bodyShiftRatio) + bakedAt, -6, 6);
      // The grip pose still has to answer the face-level interactions, or the
      // left arm hangs dead while the right one flinches when he is booped or
      // petted mid-click.
      const deg = -this.mousePress * 4 - flailDeg - boopPawDeg + petSway * 0.6;
      const dx = (track + extraReachX) * mb + petSway;
      const dy = this.mousePress * tf.boxSize * 0.02 + flailY + boopPawY + petSwayY;
      shadowAt(-1, this.spec.layers.leftPaw, deg, dx, dy);
      this.drawLayer(ctx, 'leftPawMouse', tf.boxSize, deg, dx, dy);
    } else if (mb > 0.01) {
      // The paw reaches the desk mouse by sliding along the flank, not by
      // rotating: this arm pivots at the shoulder, so any real angle swings the
      // shoulder clean out of the torso and opens a gap. The split below keeps
      // the whole cat leaning most of the way (bodyShiftRatio) and only slides
      // the paw over the remainder, which the widened shoulder absorbs.
      const restDeg = lpRef?.restDeg ?? 0;
      const tapDeg = lpRef?.tapDeg ?? -16;
      const keyDeg = restDeg + (tapDeg - restDeg) * this.leftTap;
      const mouseTilt = showKb
        ? clampNum(mouseCfg?.tiltDeg ?? 0, -45, 45)
        : clampNum(tf.mouseMoveDx * 0.35, -8, 8);
      const mouseDeg = restDeg + mouseTilt - this.mousePress * 5;

      const rawPawX = showKb ? tf.mouseDxTotal * (1 - tf.bodyShiftRatio) + extraReachX : tf.mouseMoveDx * 0.45;
      const rawPawY = showKb ? tf.mouseDyTotal * 0.38 + extraReachY : tf.mouseMoveDy * 0.45;
      const pawReachX = clampNum(rawPawX, -tf.boxSize * 0.22, tf.boxSize * 0.10);
      const pawReachY = clampNum(rawPawY, -tf.boxSize * 0.05, tf.boxSize * 0.10) + clickDrop;
      const deg = keyDeg * (1 - mb) + mouseDeg * mb;
      const dx = safeLeftKeyOx * (1 - mb) + pawReachX * mb + petSway;
      const dy = this.leftTap * strikeDrop * (1 - mb) + pawReachY * mb + flailY
        + boopPawY + petSwayY;
      const drawDeg = deg - flailDeg - boopPawDeg + petSway * 0.6;
      shadowAt(-1, lpRef, drawDeg, dx, dy);
      this.drawLayer(ctx, 'leftPaw', tf.boxSize, drawDeg, dx, dy);
    } else if (this.leftTap > 0.35 && this.images.has('leftPawDown')) {
      this.drawLayer(ctx, 'leftPawDown', tf.boxSize, 0, safeLeftKeyOx, this.leftTap * tf.boxSize * 0.02);
    } else {
      const restDeg = lpRef?.restDeg ?? 0;
      const tapDeg = lpRef?.tapDeg ?? -16;
      const deg = restDeg + (tapDeg - restDeg) * this.leftTap;
      const drawDeg = deg - flailDeg - boopPawDeg + petSway * 0.6;
      const dy = this.leftTap * strikeDrop + flailY + boopPawY + petSwayY;
      shadowAt(-1, lpRef, drawDeg, safeLeftKeyOx + petSway, dy);
      this.drawLayer(ctx, 'leftPaw', tf.boxSize, drawDeg, safeLeftKeyOx + petSway, dy);
    }

    const rpRef = this.spec.layers.rightPaw;
    if (this.rightTap > 0.35 && this.images.has('rightPawDown')) {
      this.drawLayer(ctx, 'rightPawDown', tf.boxSize, 0, safeRightKeyOx, this.rightTap * tf.boxSize * 0.02);
    } else {
      const restDeg = rpRef?.restDeg ?? 0;
      const tapDeg = rpRef?.tapDeg ?? 16;
      const baseDeg = restDeg + (tapDeg - restDeg) * this.rightTap;
      const ta = tf.thinkAmt * (1 - Math.min(1, this.rightTap * 5));
      const thinkDx = -tf.boxSize * 0.032 * ta;
      const thinkDy = (-tf.boxSize * 0.075 + Math.sin(tf.thinkPhase * 2.0) * 1.6) * ta;
      const deg = baseDeg - 22 * ta;
      const dx = safeRightKeyOx * (1 - ta) + thinkDx - petSway;
      const dy = this.rightTap * strikeDrop * (1 - ta) + thinkDy + flailY
        + boopPawY + petSwayY;
      const drawDeg = deg + flailDeg + boopPawDeg - petSway * 0.6;
      shadowAt(1, rpRef, drawDeg, dx, dy);
      this.drawLayer(ctx, 'rightPaw', tf.boxSize, drawDeg, dx, dy);
    }

    ctx.restore();
  }

  public getCrownAnchor(): { x: number; y: number; tilt: number } {
    const tf = this.lastTransform;
    if (!tf) return { x: 196, y: 92, tilt: 0 };
    return {
      x: tf.cx,
      y: tf.cy - tf.boxSize * 0.44,
      tilt: tf.rot,
    };
  }
}

