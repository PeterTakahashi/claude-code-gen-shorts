import {
  AbsoluteFill,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
  staticFile,
  Easing,
  Img,
} from "remotion";
import { Audio } from "@remotion/media";

/** One karaoke chunk: a short phrase plus the fraction of the segment's
 * narration during which it is "being spoken" (t0..t1, 0..1). */
export type Chunk = { text: string; t0: number; t1: number };

export type TriviaSegment = {
  image: string;
  narration_file: string;
  narration_duration: number;
  duration_sec: number;
  caption: string;
  chunks: Chunk[];
};

export type TriviaData = {
  id: string;
  fps: number;
  width: number;
  height: number;
  hook_caption: string;
  series_brand: string;
  emoji?: string;
  scene_change_sfx?: string | null;
  bgm?: string | null;
  bgm_volume?: number | null;
  total_duration_sec: number;
  segments: TriviaSegment[];
};

export type TriviaProps = { dataPath: string };

const FONT_STACK =
  "'Hiragino Sans', 'Hiragino Kaku Gothic ProN', 'Yu Gothic', 'Noto Sans JP', system-ui, sans-serif";

const STROKE = "#0b0b14";

/** Strong outlined text — readable over any busy background. */
const strokeStyle = (px: number): React.CSSProperties => ({
  WebkitTextStroke: `${px}px ${STROKE}`,
  paintOrder: "stroke fill",
  textShadow:
    "0 4px 14px rgba(0,0,0,0.75), 0 1px 2px rgba(0,0,0,0.9)",
});

/** Full-bleed image with a slow Ken Burns push so a static panel never feels frozen. */
const KenBurns: React.FC<{ src: string; index: number; durationSec: number }> = ({
  src,
  index,
  durationSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const total = durationSec * fps;
  // Alternate zoom-in / zoom-out and pan direction per panel for variety.
  const zoomIn = index % 2 === 0;
  const scale = interpolate(
    frame,
    [0, total],
    zoomIn ? [1.06, 1.2] : [1.2, 1.06],
    { extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) },
  );
  const panX = interpolate(frame, [0, total], index % 2 === 0 ? [-2, 2] : [2, -2], {
    extrapolateRight: "clamp",
  });
  const panY = interpolate(frame, [0, total], index % 3 === 0 ? [2, -2] : [-1.5, 1.5], {
    extrapolateRight: "clamp",
  });
  return (
    <Img
      src={staticFile(src)}
      style={{
        position: "absolute",
        inset: 0,
        width: "100%",
        height: "100%",
        objectFit: "cover",
        transform: `scale(${scale}) translate(${panX}%, ${panY}%)`,
      }}
    />
  );
};

// Max characters shown at once — keeps the caption to ~3 lines at the bottom.
const MAX_BLOCK_CHARS = 30;

/** Group chunks into phrase blocks small enough to stay within ~3 lines. */
function buildBlocks(chunks: Chunk[]): { chunks: Chunk[]; start: number }[] {
  const blocks: { chunks: Chunk[]; start: number }[] = [];
  let cur: Chunk[] = [];
  let chars = 0;
  let start = 0;
  chunks.forEach((c, i) => {
    const len = c.text.length;
    if (cur.length > 0 && chars + len > MAX_BLOCK_CHARS) {
      blocks.push({ chunks: cur, start });
      cur = [];
      chars = 0;
      start = i;
    }
    cur.push(c);
    chars += len;
  });
  if (cur.length) blocks.push({ chunks: cur, start });
  return blocks;
}

/** Karaoke captions: show one phrase block at a time (≤3 lines). Within the
 * active block, reveal each chunk as it is spoken and highlight the current one.
 * When speech moves past the block, it swaps to the next phrase. */
const Karaoke: React.FC<{ seg: TriviaSegment }> = ({ seg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps / seg.narration_duration; // 0..1 over the spoken line

  const blocks = buildBlocks(seg.chunks);

  // Index of the chunk currently being spoken (last one whose t0 has passed).
  let activeIdx = 0;
  for (let i = 0; i < seg.chunks.length; i++) {
    if (t >= seg.chunks[i].t0) activeIdx = i;
  }
  // The block that contains the active chunk.
  let block = blocks[0];
  for (const b of blocks) {
    if (activeIdx >= b.start) block = b;
  }

  // Fade the block in on swap.
  const blockT0 = block.chunks[0].t0;
  const appear = interpolate(t, [blockT0, blockT0 + 0.05], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  return (
    <div
      style={{
        position: "absolute",
        left: 48,
        right: 48,
        bottom: 360,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        alignItems: "center",
        gap: "10px 14px",
        fontFamily: FONT_STACK,
        opacity: appear,
      }}
    >
      {block.chunks.map((c, j) => {
        const gi = block.start + j;
        const spoken = t >= c.t0;
        const active = gi === activeIdx;
        if (!spoken) return null;
        const local = interpolate(t, [c.t0, c.t0 + (c.t1 - c.t0) * 0.5], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.bezier(0.16, 1, 0.3, 1),
        });
        return (
          <span
            key={gi}
            style={{
              display: "inline-block",
              fontSize: 70,
              fontWeight: 900,
              lineHeight: 1.18,
              letterSpacing: 1,
              color: active ? "#FFE600" : "#FFFFFF",
              transform: `scale(${0.7 + local * (active ? 0.42 : 0.3)})`,
              transformOrigin: "center bottom",
              ...strokeStyle(active ? 9 : 7),
            }}
          >
            {c.text}
          </span>
        );
      })}
    </div>
  );
};

const PanelScene: React.FC<{
  seg: TriviaSegment;
  index: number;
  isFirst: boolean;
  hook: string;
  emoji: string;
  sceneChangeSfx?: string | null;
}> = ({ seg, index, isFirst, hook, emoji, sceneChangeSfx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const total = seg.duration_sec * fps;

  // Quick wipe-in at the start of every panel.
  const wipe = interpolate(frame, [0, 0.28 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const fadeOut = interpolate(frame, [total - 0.2 * fps, total], [1, 0.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Hook bounce on the very first panel.
  const hookPop = spring({ frame, fps, config: { damping: 11, stiffness: 110, mass: 0.5 } });
  const hookOut = interpolate(frame, [total - 0.6 * fps, total - 0.1 * fps], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={{ background: "#000", opacity: wipe * fadeOut }}>
      <AbsoluteFill style={{ transform: `translateX(${(1 - wipe) * 6}%)` }}>
        <KenBurns src={seg.image} index={index} durationSec={seg.duration_sec} />
      </AbsoluteFill>

      {/* Legibility gradients top + bottom */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(8,8,20,0.62) 0%, rgba(8,8,20,0.0) 22%, rgba(8,8,20,0.0) 46%, rgba(8,8,20,0.82) 100%)",
        }}
      />

      {/* Topic label chip — skipped on the first panel where the hook headline shows */}
      {!isFirst && seg.caption ? (
        <div
          style={{
            position: "absolute",
            top: 150,
            left: 44,
            right: 44,
            fontFamily: FONT_STACK,
            fontSize: 40,
            fontWeight: 800,
            color: "#fff",
            background: "rgba(0,0,0,0.45)",
            border: "2px solid rgba(255,255,255,0.5)",
            padding: "10px 26px",
            borderRadius: 999,
            letterSpacing: 1,
            textAlign: "center",
            transform: `translateY(${(1 - wipe) * -20}px)`,
          }}
        >
          {emoji} {seg.caption}
        </div>
      ) : null}

      {/* Hook headline — first panel only */}
      {isFirst ? (
        <div
          style={{
            position: "absolute",
            top: 250,
            left: 44,
            right: 44,
            textAlign: "center",
            fontFamily: FONT_STACK,
            fontSize: 96,
            fontWeight: 900,
            lineHeight: 1.12,
            color: "#FFE600",
            letterSpacing: 1,
            opacity: hookOut,
            transform: `scale(${0.82 + hookPop * 0.18})`,
            ...strokeStyle(11),
          }}
        >
          {hook}
        </div>
      ) : null}

      <Karaoke seg={seg} />

      <Audio src={staticFile(seg.narration_file)} />
      {sceneChangeSfx ? (
        <Audio src={staticFile(sceneChangeSfx)} volume={0.5} />
      ) : null}
    </AbsoluteFill>
  );
};

/** Thin top progress bar across the whole video (retention cue). */
const ProgressBar: React.FC<{ totalFrames: number }> = ({ totalFrames }) => {
  const frame = useCurrentFrame();
  const pct = interpolate(frame, [0, totalFrames], [0, 100], {
    extrapolateRight: "clamp",
  });
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        height: 10,
        width: `${pct}%`,
        background: "linear-gradient(90deg, #FF4D6D 0%, #FFE600 100%)",
        boxShadow: "0 0 12px rgba(255,230,0,0.6)",
      }}
    />
  );
};

export const TriviaShort: React.FC<TriviaProps & { data?: TriviaData }> = ({
  data,
}) => {
  const { fps } = useVideoConfig();
  if (!data) return <AbsoluteFill style={{ background: "#000" }} />;

  let cursor = 0;
  const seqs: React.ReactNode[] = [];
  const totalFrames = Math.round(data.total_duration_sec * fps);
  for (let i = 0; i < data.segments.length; i++) {
    const seg = data.segments[i];
    const frames = Math.round(seg.duration_sec * fps);
    seqs.push(
      <Sequence key={i} from={cursor} durationInFrames={frames} layout="none">
        <PanelScene
          seg={seg}
          index={i}
          isFirst={i === 0}
          hook={data.hook_caption}
          emoji={data.emoji ?? "🔎"}
          sceneChangeSfx={i > 0 ? data.scene_change_sfx ?? undefined : undefined}
        />
      </Sequence>,
    );
    cursor += frames;
  }

  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {seqs}
      <ProgressBar totalFrames={totalFrames} />
      {data.bgm ? (
        <Audio src={staticFile(data.bgm)} volume={data.bgm_volume ?? 0.1} loop />
      ) : null}
    </AbsoluteFill>
  );
};
