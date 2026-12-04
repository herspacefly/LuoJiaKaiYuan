/**
 * Motion primitives. Adapted from Aceternity UI (text-generate-effect, spotlight-new,
 * card-spotlight, hover-border-gradient, meteors, infinite-moving-cards, floating-navbar)
 * and React Bits (CountUp, ShinyText, BlurText, Magnet). Rewritten for our palette,
 * Chinese text (per-character animation) and reduced-motion support.
 */
import { useEffect, useRef, useState, type ReactNode, type PointerEvent as RPointerEvent } from 'react';
import { motion, useInView, useMotionValue, useSpring, useTransform, animate, type Variants } from 'motion/react';
import { cn, reduceMotion } from '@/lib/utils';

/* ---- Text: per-character blur-in (TextGenerate + BlurText) ---- */
export function BlurText({ text, className, delay = 0, step = 0.035, as: Tag = 'span' }:
  { text: string; className?: string; delay?: number; step?: number; as?: 'span' | 'h1' | 'h2' | 'p' }) {
  const ref = useRef<HTMLElement>(null);
  const inView = useInView(ref, { once: true, margin: '-10% 0px' });
  const chars = [...text];
  const variants: Variants = {
    hidden: { opacity: 0, filter: 'blur(10px)', y: 12 },
    show: (i: number) => ({ opacity: 1, filter: 'blur(0px)', y: 0, transition: { duration: 0.6, delay: delay + i * step, ease: [0.2, 0.8, 0.2, 1] } }),
  };
  const MotionTag = motion[Tag] as typeof motion.span;
  return (
    <MotionTag ref={ref as never} className={cn('inline-block', className)} aria-label={text}>
      {chars.map((c, i) => (
        <motion.span key={i} custom={i} variants={variants} initial={reduceMotion() ? 'show' : 'hidden'} animate={inView ? 'show' : undefined} className="inline-block whitespace-pre" aria-hidden="true">
          {c}
        </motion.span>
      ))}
    </MotionTag>
  );
}

/* ---- Scroll reveal wrapper ---- */
export function Reveal({ children, className, delay = 0, y = 24 }: { children: ReactNode; className?: string; delay?: number; y?: number }) {
  return (
    <motion.div
      className={className}
      initial={reduceMotion() ? false : { opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-8% 0px' }}
      transition={{ duration: 0.7, delay, ease: [0.2, 0.8, 0.2, 1] }}
    >
      {children}
    </motion.div>
  );
}

/* ---- Card with pointer-following glow (CardSpotlight / MagicBento) + 3D tilt ---- */
export function SpotlightCard({ children, className, tilt = 6 }: { children: ReactNode; className?: string; tilt?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const mx = useMotionValue(0.5), my = useMotionValue(0.5);
  const rx = useSpring(useTransform(my, [0, 1], [tilt, -tilt]), { stiffness: 200, damping: 20 });
  const ry = useSpring(useTransform(mx, [0, 1], [-tilt, tilt]), { stiffness: 200, damping: 20 });
  const [hover, setHover] = useState(false);
  const onMove = (e: RPointerEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    mx.set(x); my.set(y);
    e.currentTarget.style.setProperty('--mx', `${x * 100}%`);
    e.currentTarget.style.setProperty('--my', `${y * 100}%`);
  };
  const motionOk = !reduceMotion();
  return (
    <motion.div
      ref={ref}
      onPointerMove={onMove}
      onPointerEnter={() => setHover(true)}
      onPointerLeave={() => { setHover(false); mx.set(0.5); my.set(0.5); }}
      style={motionOk ? { rotateX: rx, rotateY: ry, transformPerspective: 1200 } : undefined}
      className={cn('group relative overflow-hidden rounded-3xl bg-white/[.04] ring-1 ring-white/10 backdrop-blur-sm transition-shadow duration-300', hover && 'shadow-[0_30px_80px_-30px_rgba(65,182,230,.45)] ring-white/20', className)}
    >
      <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
        style={{ background: 'radial-gradient(420px circle at var(--mx,50%) var(--my,0%), rgba(65,182,230,.18), rgba(31,157,116,.08) 40%, transparent 70%)' }} />
      <div className="pointer-events-none absolute inset-0 rounded-3xl opacity-0 transition-opacity duration-300 group-hover:opacity-100"
        style={{ background: 'radial-gradient(300px circle at var(--mx,50%) var(--my,0%), rgba(255,255,255,.35), transparent 60%)', WebkitMask: 'linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0)', WebkitMaskComposite: 'xor', maskComposite: 'exclude', padding: 1 }} />
      <div className="relative" style={{ transform: 'translateZ(0)' }}>{children}</div>
    </motion.div>
  );
}

/* ---- Button with rotating gradient border (HoverBorderGradient) ---- */
export function GradientBorderButton({ children, href, className, primary = false }: { children: ReactNode; href: string; className?: string; primary?: boolean }) {
  return (
    <a href={href} className={cn('group relative inline-flex h-12 items-center justify-center overflow-hidden rounded-full p-px font-semibold transition-transform duration-300 hover:-translate-y-0.5 active:translate-y-0', className)}>
      <span className="absolute inset-[-100%] animate-[lj-spin-rot_4s_linear_infinite] opacity-80 group-hover:opacity-100"
        style={{ background: 'conic-gradient(from 90deg at 50% 50%, #1f9d74 0%, #41b6e6 35%, #f8a3bc 55%, #1f9d74 100%)' }} />
      <span className={cn('relative inline-flex h-full w-full items-center gap-2 rounded-full px-6 text-[15px] backdrop-blur-3xl', primary ? 'bg-gradient-to-br from-mint to-green text-white' : 'bg-ink/90 text-white')}>
        {children}
      </span>
    </a>
  );
}

/* ---- Meteors (Aceternity) ---- */
export function Meteors({ count = 14 }: { count?: number }) {
  if (reduceMotion()) return null;
  return (
    <>
      {Array.from({ length: count }, (_, i) => (
        <span key={i} aria-hidden="true"
          className="pointer-events-none absolute top-1/2 h-0.5 w-0.5 rotate-[215deg] rounded-full bg-lake/80 shadow-[0_0_0_1px_#ffffff20] before:absolute before:top-1/2 before:h-px before:w-[60px] before:-translate-y-1/2 before:bg-gradient-to-r before:from-lake/70 before:to-transparent"
          style={{ left: `${Math.random() * 100}%`, top: `${Math.random() * 60 - 20}%`, animation: `lj-meteor ${4 + Math.random() * 6}s linear ${Math.random() * 6}s infinite` }} />
      ))}
    </>
  );
}

/* ---- Count up (React Bits) ---- */
export function CountUp({ to, className, duration = 1.4 }: { to: number; className?: string; duration?: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  useEffect(() => {
    const el = ref.current;
    if (!el || !inView) return;
    if (reduceMotion() || to < 2) { el.textContent = to.toLocaleString('zh-CN'); return; }
    const c = animate(0, to, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: (v) => { el.textContent = Math.round(v).toLocaleString('zh-CN'); } });
    return () => c.stop();
  }, [inView, to, duration]);
  return <span ref={ref} className={cn('tabular-nums', className)}>0</span>;
}

/* ---- Infinite marquee (InfiniteMovingCards) ---- */
export function Marquee({ children, speed = 40, className, pauseOnHover = true }: { children: ReactNode[]; speed?: number; className?: string; pauseOnHover?: boolean }) {
  const loop = children.length >= 3 && !reduceMotion();
  return (
    <div className={cn('relative overflow-hidden [mask-image:linear-gradient(90deg,transparent,#000_10%,#000_90%,transparent)]', className)}>
      <div className={cn('flex w-max gap-4', loop && 'animate-[lj-marquee_var(--d)_linear_infinite]', loop && pauseOnHover && 'hover:[animation-play-state:paused]', !loop && 'mx-auto')}
        style={{ '--d': `${speed}s` } as never}>
        {children}
        {loop && children.map((c, i) => <div key={`dup-${i}`} aria-hidden="true" className="contents">{c}</div>)}
      </div>
    </div>
  );
}

/* ---- Magnetic hover (React Bits Magnet) ---- */
export function Magnet({ children, strength = 0.25, className }: { children: ReactNode; strength?: number; className?: string }) {
  const x = useSpring(0, { stiffness: 150, damping: 15 }), y = useSpring(0, { stiffness: 150, damping: 15 });
  const onMove = (e: RPointerEvent<HTMLDivElement>) => {
    if (reduceMotion()) return;
    const r = e.currentTarget.getBoundingClientRect();
    x.set((e.clientX - r.left - r.width / 2) * strength);
    y.set((e.clientY - r.top - r.height / 2) * strength);
  };
  return <motion.div className={cn('inline-block', className)} style={{ x, y }} onPointerMove={onMove} onPointerLeave={() => { x.set(0); y.set(0); }}>{children}</motion.div>;
}

/* ---- Typewriter terminal ---- */
export function Terminal({ lines, className }: { lines: Array<[kind: 'cmd' | 'out' | 'ok', text: string]>; className?: string }) {
  const [shown, setShown] = useState<Array<[string, string]>>(reduceMotion() ? lines : []);
  useEffect(() => {
    if (reduceMotion()) return;
    let li = 0, ci = 0, timer = 0;
    const step = () => {
      if (li >= lines.length) { timer = window.setTimeout(() => { li = 0; ci = 0; setShown([]); step(); }, 5000); return; }
      const [kind, text] = lines[li];
      if (kind !== 'cmd') { li++; setShown(lines.slice(0, li)); timer = window.setTimeout(step, 420); return; }
      ci++;
      setShown([...lines.slice(0, li), [kind, text.slice(0, ci)]]);
      if (ci >= text.length) { li++; ci = 0; timer = window.setTimeout(step, 560); } else timer = window.setTimeout(step, 24 + Math.random() * 40);
    };
    timer = window.setTimeout(step, 700);
    return () => clearTimeout(timer);
  }, [lines]);
  return (
    <div className={cn('lj-beam-border relative overflow-hidden rounded-2xl bg-gradient-to-b from-[#0d1932]/95 to-[#060e20]/95 shadow-[0_0_0_1px_rgba(255,255,255,.08),0_40px_90px_-30px_rgba(0,0,0,.8),0_0_90px_-30px_rgba(65,182,230,.45)]', className)} aria-hidden="true">
      <div className="flex items-center gap-2 border-b border-white/[.07] px-4 py-3">
        <i className="h-[11px] w-[11px] rounded-full bg-[#ff5f57]" /><i className="h-[11px] w-[11px] rounded-full bg-[#febc2e]" /><i className="h-[11px] w-[11px] rounded-full bg-[#28c840]" />
        <span className="ml-3 font-mono text-xs text-white/40">~/luojia</span>
      </div>
      <pre className="m-0 min-h-[236px] whitespace-pre-wrap break-all px-5 pb-6 pt-4 font-mono text-[13.5px] leading-[1.9] text-[#dce4f0]">
        {shown.map(([k, t], i) => (
          <div key={i} className={cn(k === 'out' && 'text-white/50', k === 'ok' && 'text-[#3ddc97]')}>
            {k === 'cmd' && <span className="text-[#8be0c3]">$ </span>}{t}
          </div>
        ))}
        <span className="inline-block h-4 w-2 translate-y-[3px] animate-pulse bg-[#8be0c3]" />
      </pre>
    </div>
  );
}
