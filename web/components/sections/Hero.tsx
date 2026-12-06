"use client";

import { useEffect, useState } from "react";
import {
  motion,
  useMotionValue,
  useReducedMotion,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import { BRAND } from "@/lib/brand";
import { CATEGORIES, type CategoryDef } from "@/lib/categories";
import { beatsAverage, formatPercent } from "@/lib/elo";
import { fieldLabel } from "@/lib/fields";
import { categoryElo, placedFieldScore, placedOverall, previous, viewScore, viewStanding, viewTitle } from "@/lib/ratings";
import { useWindowFileDrop } from "@/lib/useWindowFileDrop";
import { cn } from "@/lib/cn";
import { Dropzone } from "../Dropzone";
import { useLadder } from "../LadderProvider";
import { useElementWidth } from "@/lib/useElementWidth";
import { Magnetic, buttonClass } from "../ui/Button";
import { CategoryGlyph } from "../ui/CategoryGlyph";
import { DeltaChip } from "../ui/DeltaChip";
import { Odometer } from "../ui/Odometer";
import { EASE } from "../ui/Reveal";
import { Sparkline } from "../ui/Sparkline";

const INNER = { rx: 31, ry: 37 };
const OUTER = { rx: 43, ry: 44 };
const CATEGORY_ANGLES = [-150, -90, -30, 30, 90, 150];
const TABLET_SIDE_COS = Math.cos((30 * Math.PI) / 180);
const ROLE_ANGLES = [-176, -8];

function ladderSentence(source: { company: string | null }, majorLabel: string, overall: boolean): string {
  const lead = source.company ? `${majorLabel} · ${source.company}` : majorLabel;
  return overall
    ? `${lead}. This number is the shared ladder, with no major in the comparison.`
    : `${lead}. This number is against everyone in ${majorLabel.toLowerCase()}.`;
}

function polar(ring: { rx: number; ry: number }, deg: number) {
  const a = (deg * Math.PI) / 180;
  return { left: 50 + ring.rx * Math.cos(a), top: 50 + ring.ry * Math.sin(a) };
}

type TickDirection = -1 | 0 | 1;

const MAX_DRIFT = 14;

function wanderDirection(offset: number): 1 | -1 {
  if (offset >= MAX_DRIFT) return -1;
  if (offset <= -MAX_DRIFT) return 1;
  if (offset === 0) return Math.random() < 0.5 ? 1 : -1;
  const toward: 1 | -1 = offset > 0 ? -1 : 1;
  const pull = Math.min(1, Math.abs(offset) / MAX_DRIFT);
  return Math.random() < 0.32 + pull * 0.58 ? toward : toward === 1 ? -1 : 1;
}

/** Steps a hero number a few points around its real score, then pulls it back. */
function useScoreTick(base: number | null, active: boolean, stagger: number) {
  const reduce = useReducedMotion();
  const ticking = active && reduce === false && base != null;
  const [state, setState] = useState<{ base: number | null; value: number | null; direction: TickDirection }>({
    base,
    value: base,
    direction: 0,
  });

  useEffect(() => {
    if (!ticking || base == null) return;
    let current = base;
    let timer = 0;
    const stepOnce = () => {
      const offset = current - base;
      let direction = wanderDirection(offset);
      const points = 2 + Math.floor(Math.random() * 4);
      let next = current + direction * points;
      const drifted = next - base;
      if (Math.abs(drifted) > MAX_DRIFT) {
        next = base + Math.sign(drifted) * MAX_DRIFT;
        const delta = next - current;
        if (delta === 0) {
          direction = offset > 0 ? -1 : 1;
          next = current + direction * Math.max(2, Math.min(points, Math.abs(offset) || 2));
        } else {
          direction = delta > 0 ? 1 : -1;
        }
      }
      current = next;
      setState({ base, value: current, direction });
      timer = window.setTimeout(stepOnce, 3400 + Math.random() * 1600);
    };
    timer = window.setTimeout(stepOnce, 700 + stagger * 640);
    return () => window.clearTimeout(timer);
  }, [ticking, base, stagger]);

  if (!ticking || state.base !== base) return { value: base, direction: 0 as TickDirection };
  return { value: state.value, direction: state.direction };
}

function StepArrow({ direction, size = 9 }: { direction: TickDirection; size?: number }) {
  if (direction === 0) return null;
  const up = direction > 0;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 8 8"
      aria-hidden
      className={up ? "shrink-0 text-[#2f8f4e]" : "shrink-0 rotate-180 text-[#c4453c]"}
    >
      <path d="M4 1 7.5 6.5h-7z" fill="currentColor" />
    </svg>
  );
}

function OrbitChip({
  pos,
  depth,
  index,
  mx,
  my,
  className,
  children,
}: {
  pos: { left: number; top: number };
  depth: number;
  index: number;
  mx: MotionValue<number>;
  my: MotionValue<number>;
  className?: string;
  children: React.ReactNode;
}) {
  const x = useTransform(mx, [-1, 1], [-depth, depth]);
  const y = useTransform(my, [-1, 1], [-depth, depth]);
  return (
    <div
      className={cn("absolute z-10 -translate-x-1/2 -translate-y-1/2", className)}
      style={{ left: `${pos.left}%`, top: `${pos.top}%` }}
    >
      <motion.div style={{ x, y }}>
        <motion.div
          initial={{ opacity: 0, scale: 0.7 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.9, ease: EASE, delay: 0.9 + index * 0.09 }}
        >
          <motion.div
            animate={{ y: [0, -7, 0] }}
            transition={{
              duration: 5 + (index % 4) * 0.9,
              repeat: Infinity,
              ease: "easeInOut",
              delay: index * 0.37,
            }}
          >
            {children}
          </motion.div>
        </motion.div>
      </motion.div>
    </div>
  );
}

function CategoryChip({
  def,
  value,
  tick,
  stagger,
}: {
  def: CategoryDef;
  value: number | null;
  tick: boolean;
  stagger: number;
}) {
  const shown = useScoreTick(value, tick, stagger);
  return (
    <div className="glass flex items-center gap-2 whitespace-nowrap rounded-full py-1.5 pl-1.5 pr-3 text-[0.78rem] sm:gap-2.5 sm:pr-4 sm:text-[0.85rem]">
      <span
        className="grid h-6 w-6 place-items-center rounded-full text-cream sm:h-7 sm:w-7"
        style={{ background: def.color }}
      >
        <CategoryGlyph id={def.id} className="h-3.5 w-3.5" />
      </span>
      <span className="text-ink">{def.short}</span>
      <span className="inline-flex items-center gap-1 font-mono text-[0.72rem] text-olive">
        {shown.value == null ? "—" : Math.round(shown.value)}
        <StepArrow direction={shown.direction} />
      </span>
    </div>
  );
}

function DisciplineChip({
  label,
  value,
  tick,
  stagger,
}: {
  label: string;
  value: number | null;
  tick: boolean;
  stagger: number;
}) {
  const shown = useScoreTick(value, tick, stagger);
  return (
    <div className="flex items-center gap-2.5 whitespace-nowrap rounded-full border border-bark/15 bg-cream/60 py-1.5 pl-3 pr-4 text-[0.85rem] backdrop-blur-sm">
      <span className="h-1.5 w-1.5 rounded-full bg-clay" />
      <span className="text-ink">{label}</span>
      <span className="inline-flex items-center gap-1 font-mono text-[0.72rem] text-olive">
        {shown.value == null ? "—" : Math.round(shown.value)}
        <StepArrow direction={shown.direction} />
      </span>
    </div>
  );
}

function ScoreCard({ dragging, width }: { dragging: boolean; width?: number }) {
  const { history, current, user, demo, scoreView, major } = useLadder();
  const score = current ? viewScore(current, scoreView, major) : null;
  const tick = useScoreTick(score, demo && score != null, 0);
  const heading = scoreView === "overall" ? "Overall ELO" : `${viewTitle(scoreView, major)} ELO`;
  const run = current ? viewStanding(current, scoreView) : null;
  const rating = run?.status === "placing" || run?.status === "provisional";
  if (!current || score == null) {
    const empty = !current
      ? user
        ? "Upload a resume. It is rated overall and on your major."
        : "Create an account and upload a resume."
      : rating
        ? "Rating this ladder."
        : "Not rated on this ladder yet.";
    return (
      <motion.div
        className="glass relative z-20 w-[min(62vw,248px)] rounded-[30px] p-4 text-center sm:p-5"
        style={width ? { width } : undefined}
        initial={{ opacity: 0, y: 24, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: dragging ? 1.05 : 1 }}
        transition={{ duration: 1, ease: EASE, delay: 0.55 }}
      >
        <p className="text-[0.66rem] font-medium uppercase tracking-[0.2em] text-olive">
          {heading}
        </p>
        <p
          className={cn(
            "font-display mt-1 leading-none text-ink",
            width && width < 190 ? "text-[3.1rem]" : "text-[clamp(3.6rem,10vw,5.4rem)]",
          )}
        >
          —
        </p>
        <p className="mt-2 text-[0.74rem] leading-snug text-olive">{empty}</p>
      </motion.div>
    );
  }
  const prev = previous(history);
  const displayed = tick.value ?? score;
  const previousScore = prev ? viewScore(prev, scoreView, major) : null;
  const delta = previousScore == null ? null : score - previousScore;
  const series = history.flatMap((version) => {
    const point = viewScore(version, scoreView, major);
    return point == null ? [] : [point];
  });

  return (
    <motion.div
      className="glass relative z-20 w-[min(62vw,248px)] rounded-[30px] p-4 text-center sm:p-5"
      style={width ? { width } : undefined}
      initial={{ opacity: 0, y: 24, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: dragging ? 1.05 : 1 }}
      transition={{ duration: 1, ease: EASE, delay: 0.55 }}
    >
      <p className="text-[0.66rem] font-medium uppercase tracking-[0.2em] text-olive">
        {heading}
        {demo ? (
          <span className="ml-2 font-normal normal-case tracking-normal text-taupe">Sample</span>
        ) : null}
      </p>
      <div className="relative mt-1 inline-flex">
        <Odometer
          value={displayed}
          className={cn(
            "font-display leading-none text-ink",
            width && width < 190 ? "text-[3.1rem]" : "text-[clamp(3.6rem,10vw,5.4rem)]",
          )}
        />
        <span className="absolute top-1/2 left-full ml-2 -translate-y-1/2">
          <StepArrow direction={tick.direction} size={16} />
        </span>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
        {delta != null ? <DeltaChip delta={delta} /> : null}
        <span className="text-[0.74rem] text-olive">since {prev?.label ?? "start"}</span>
      </div>
      {series.length > 0 ? (
        <div className="mt-3 flex justify-center">
          <Sparkline values={series} width={150} height={34} />
        </div>
      ) : null}
      <p className="mt-2 hidden text-[0.74rem] leading-snug text-olive lg:block">
        Beats the average resume {formatPercent(beatsAverage(displayed))} of the time.
      </p>
    </motion.div>
  );
}

function OrbitStage({ dragging }: { dragging: boolean }) {
  const { current, demo, major } = useLadder();
  const orbitScores = [
    { id: "overall", label: "Overall", value: current ? placedOverall(current) : null },
    { id: "major", label: fieldLabel(major), value: current ? placedFieldScore(current, major) : null },
  ];
  const reduce = useReducedMotion();
  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const mx = useSpring(rawX, { stiffness: 60, damping: 18 });
  const my = useSpring(rawY, { stiffness: 60, damping: 18 });
  const [stageRef, stageWidth] = useElementWidth<HTMLDivElement>(360);
  const crowded = stageWidth >= 520 && stageWidth < 900;
  const chipHalf = 84;
  const gap = 12;
  const edge = 8;
  const maxCenter = stageWidth - edge - chipHalf;
  let cardWidth = 200;
  let chipCenter = (stageWidth + cardWidth) / 2 + gap + chipHalf;
  if (chipCenter > maxCenter) {
    chipCenter = maxCenter;
    cardWidth = Math.max(148, 2 * (chipCenter - gap - chipHalf) - stageWidth);
  }
  const inner = crowded
    ? { rx: (chipCenter / stageWidth * 100 - 50) / TABLET_SIDE_COS, ry: 44 }
    : INNER;
  const categoryAngles = CATEGORY_ANGLES;

  return (
    <div
      ref={stageRef}
      className="relative mx-auto h-[670px] w-full max-w-[1020px] md:h-[780px] lg:h-[560px]"
      onPointerMove={(e) => {
        if (reduce || e.pointerType === "touch") return;
        const r = e.currentTarget.getBoundingClientRect();
        rawX.set(((e.clientX - r.left) / r.width) * 2 - 1);
        rawY.set(((e.clientY - r.top) / r.height) * 2 - 1);
      }}
      onPointerLeave={() => {
        rawX.set(0);
        rawY.set(0);
      }}
    >
      {[inner, OUTER].map((ring, i) => (
        <motion.div
          key={i}
          aria-hidden
          className="pointer-events-none absolute left-1/2 top-1/2 rounded-full border-[1.5px] border-dotted border-bark/30"
          style={{
            width: `${ring.rx * 2}%`,
            height: `${ring.ry * 2}%`,
            x: "-50%",
            y: "-50%",
          }}
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: dragging ? 1.04 : 1 }}
          transition={{ duration: 1.4, ease: EASE, delay: 0.3 + i * 0.2 }}
        />
      ))}
      {dragging ? (
        <span
          aria-hidden
          className="pointer-events-none absolute left-1/2 top-1/2 h-[46%] w-[46%] -translate-x-1/2 -translate-y-1/2 rounded-full border border-clay/60"
          style={{ animation: "pulse-ring 1.4s ease-out infinite" }}
        />
      ) : null}

      <div className="absolute inset-0 flex items-center justify-center">
        <ScoreCard dragging={dragging} width={crowded ? cardWidth : undefined} />
      </div>

      {CATEGORIES.map((def, i) => (
        <OrbitChip
          key={def.id}
          pos={polar(inner, categoryAngles[i])}
          depth={14 + (i % 3) * 6}
          index={i}
          mx={mx}
          my={my}
        >
          <CategoryChip
            def={def}
            value={current ? categoryElo(current, def.id) : null}
            tick={demo}
            stagger={i + 1}
          />
        </OrbitChip>
      ))}
      {orbitScores.map((item, i) => (
        <OrbitChip
          key={item.id}
          pos={polar(OUTER, ROLE_ANGLES[i])}
          depth={26 + i * 6}
          index={CATEGORIES.length + i}
          mx={mx}
          my={my}
          className="hidden md:block"
        >
          <DisciplineChip
            label={item.label}
            value={item.value}
            tick={demo}
            stagger={CATEGORIES.length + i + 1}
          />
        </OrbitChip>
      ))}
    </div>
  );
}

export function Hero() {
  const { proposeFile, pickFile, demo, enterDemo, exitDemo, user, hasLiveVersion, current, scoreView, major } =
    useLadder();
  const dragging = useWindowFileDrop((file) => proposeFile(file));
  const signedIn = !!user && !demo;
  const showRating = signedIn && hasLiveVersion;

  return (
    <section id="top" className="grain relative overflow-hidden">
      <div aria-hidden className="hero-gradient absolute inset-0" />
      <div
        aria-hidden
        className="blob-a absolute -left-[12%] top-[8%] h-[46%] w-[46%] rounded-full bg-blush/80 blur-[90px]"
      />
      <div
        aria-hidden
        className="blob-b absolute -right-[10%] top-[34%] h-[50%] w-[44%] rounded-full bg-rose/70 blur-[100px]"
      />
      <div
        aria-hidden
        className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-b from-transparent to-cream"
      />

      <div className="relative z-10 mx-auto max-w-[1180px] px-5 pb-16 pt-32 text-center sm:px-8 md:pt-40">
        {demo ? (
          <motion.p
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, ease: EASE, delay: 0.15 }}
            className="mx-auto mb-7 inline-flex items-center gap-2.5 rounded-full border border-bark/15 bg-cream/60 px-4 py-1.5 text-[0.78rem] text-olive backdrop-blur-sm"
          >
            Sample history
          </motion.p>
        ) : null}
        <h1 className="font-display mx-auto max-w-[15ch] text-[clamp(3.2rem,10.5vw,8.6rem)] leading-[0.9] text-ink">
          {["Know", "where", "your", "resume"].map((w, i) => (
            <Word key={w} i={i}>{w}</Word>
          ))}
          <Word i={4}><em className="text-clay">really</em></Word>
          <Word i={5}>stands.</Word>
        </h1>

        <motion.p
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: EASE, delay: 0.7 }}
          className="mx-auto mt-7 max-w-[34rem] text-[1.05rem] leading-relaxed text-olive"
        >
          {signedIn && user
            ? ladderSentence(current ?? user, fieldLabel(major), scoreView === "overall")
            : `${BRAND.name} rates your resume the way a hiring panel would: against others, one matchup at a time. Watch your ELO move with every edit, then test the next change before you send it.`}
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: EASE, delay: 0.85 }}
          className="mt-8 flex flex-wrap items-center justify-center gap-3"
        >
          {showRating ? (
            <Magnetic>
              <a href="#rating" className={buttonClass("ink", "h-12 px-7")}>
                See your rating
              </a>
            </Magnetic>
          ) : (
            <Magnetic>
              <button type="button" onClick={pickFile} className={buttonClass("ink", "h-12 px-7")}>
                Upload resume
              </button>
            </Magnetic>
          )}
          {showRating ? (
            <button type="button" onClick={pickFile} className={buttonClass("glass", "h-12 px-7")}>
              Upload resume
            </button>
          ) : null}
          {demo ? (
            <button type="button" onClick={exitDemo} className={buttonClass("glass", "h-12 px-7")}>
              Leave sample history
            </button>
          ) : hasLiveVersion ? null : (
            <button type="button" onClick={enterDemo} className={buttonClass("glass", "h-12 px-7")}>
              View sample history
            </button>
          )}
          <a href="#how" className={buttonClass("glass", "h-12 px-7")}>
            How it works
          </a>
        </motion.div>

        <div className="mt-6 sm:mt-10">
          <OrbitStage dragging={dragging} />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, ease: EASE, delay: 1.3 }}
          className="mt-4"
        >
          <Dropzone dragging={dragging} />
        </motion.div>
      </div>
    </section>
  );
}

function Word({ children, i }: { children: React.ReactNode; i: number }) {
  return (
    <span className="mr-[0.22em] inline-block overflow-hidden pb-[0.08em] align-bottom last:mr-0">
      <motion.span
        className="inline-block"
        initial={{ y: "110%", rotate: 3 }}
        animate={{ y: 0, rotate: 0 }}
        transition={{ duration: 1.1, ease: EASE, delay: 0.25 + i * 0.07 }}
      >
        {children}
      </motion.span>
    </span>
  );
}
