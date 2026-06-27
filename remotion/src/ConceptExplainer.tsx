import "katex/dist/katex.min.css";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
  staticFile,
  delayRender,
  continueRender,
  Easing,
} from "remotion";
import { Video } from "@remotion/media";
import { useAudioData, visualizeAudio } from "@remotion/media-utils";
import { useEffect, useState, createContext, useContext } from "react";
import { Icon } from "@iconify/react";
import { Lottie, LottieAnimationData } from "@remotion/lottie";
import { evolvePath } from "@remotion/paths";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import katex from "katex";

// Fully code-generated explainer short. Darkened stock-video backgrounds,
// kinetic opening, and audio-reactive icons/text so it never sits static.

export type Scene =
  | { kind: "title"; title: string; subtitle?: string; lottie?: string; icons?: string[]; background?: string; backgrounds?: string[]; text?: string; narr_sec?: number; narration_file?: string; caption?: string; duration_sec: number }
  | { kind: "diagram"; header?: string; nodes: { icon: string; label: string }[]; layout?: "vertical" | "horizontal"; background?: string; backgrounds?: string[]; text?: string; narr_sec?: number; narration_file?: string; caption?: string; duration_sec: number }
  | { kind: "formula"; header?: string; latex: string; note?: string; background?: string; backgrounds?: string[]; text?: string; narr_sec?: number; narration_file?: string; caption?: string; duration_sec: number }
  | { kind: "points"; header?: string; items: { icon: string; text: string }[]; background?: string; backgrounds?: string[]; text?: string; narr_sec?: number; narration_file?: string; caption?: string; duration_sec: number };

export interface ConceptData {
  id: string;
  fps?: number;
  width?: number;
  height?: number;
  total_duration_sec: number;
  scenes: Scene[];
  accent?: string;
  bgm?: string | null;
}
export interface ConceptProps {
  dataPath: string;
  data?: ConceptData;
}

const ACCENT_DEFAULT = "#ffd54a";
const INK = "#ffffff";
const AccentContext = createContext(ACCENT_DEFAULT);
const useAccent = () => useContext(AccentContext);

// 0..1 loudness of the scene's narration at the current frame.
const useAmplitude = (src?: string): number => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const audioData = useAudioData(src ? staticFile(src) : staticFile("lottie/concept.json"));
  if (!src || !audioData) return 0;
  try {
    const v = visualizeAudio({ audioData, frame, fps, numberOfSamples: 16, smoothing: true });
    const m = v.slice(0, 8).reduce((a, b) => a + b, 0) / 8;
    return Math.min(1, m * 3.2);
  } catch {
    return 0;
  }
};

// Plays a short sound effect starting at a given frame within the scene.
const Sfx: React.FC<{ src: string; at: number; volume?: number }> = ({ src, at, volume = 0.5 }) => {
  if (at < 0) return null;
  return (
    <Sequence from={at} durationInFrames={50} layout="none">
      <Audio src={staticFile(src)} volume={volume} />
    </Sequence>
  );
};

// Darkened stock-video background. With several clips it cross-cuts over the
// scene's duration so a long scene is never one held shot.
const SceneBg: React.FC<{ backgrounds?: string[] }> = ({ backgrounds }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const zoom = interpolate(frame, [0, durationInFrames], [1.06, 1.2], { extrapolateRight: "clamp" });
  const bgs = backgrounds && backgrounds.length ? backgrounds : [];
  const n = bgs.length;
  const slot = n > 0 ? durationInFrames / n : durationInFrames;
  return (
    <AbsoluteFill style={{ overflow: "hidden", background: "#06070d" }}>
      {n === 0 ? (
        <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 0%, #18244a 0%, #0b1020 60%)" }} />
      ) : (
        bgs.map((src, i) => {
          const op = n === 1 ? 1 : interpolate(
            frame,
            [i * slot - 9, i * slot + 9, (i + 1) * slot - 9, (i + 1) * slot + 9],
            [0, 1, 1, 0],
            { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
          );
          return (
            <AbsoluteFill key={i} style={{ opacity: op }}>
              <Video src={staticFile(src)} muted loop style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }} />
            </AbsoluteFill>
          );
        })
      )}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(4,6,12,0.78) 0%, rgba(4,6,12,0.5) 35%, rgba(4,6,12,0.62) 66%, rgba(4,6,12,0.9) 100%)" }} />
    </AbsoluteFill>
  );
};

// Split Japanese text into tidy phrases at punctuation (and a soft length cap),
// so captions break at natural boundaries — never mid-word (which looks AI-made).
const chunkJa = (text: string): string[] => {
  // split ONLY at punctuation, so a phrase is never cut mid-word. Long phrases
  // simply wrap onto 2 lines (lineBreak: strict keeps Japanese kinsoku rules).
  return text
    .replace(/\s+/g, "")
    .split(/(?<=[、。！？])/)
    .filter(Boolean)
    .map((s) => s.replace(/[、。]$/, ""));
};

// Active (karaoke) caption: shows one phrase at a time synced to the narration,
// filling characters with the accent colour as they are "spoken".
const ActiveCaption: React.FC<{ text?: string; narrSec?: number }> = ({ text, narrSec }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const accent = useAccent();
  if (!text) return null;
  const chunks = chunkJa(text);
  if (chunks.length === 0) return null;
  const totalChars = chunks.reduce((a, c) => a + c.length, 0) || 1;
  const span = Math.min(durationInFrames, narrSec && narrSec > 0 ? narrSec * fps : durationInFrames);
  // assign each chunk a time window proportional to its length
  let acc = 0;
  const wins = chunks.map((c) => {
    const start = (acc / totalChars) * span;
    acc += c.length;
    const end = (acc / totalChars) * span;
    return { start, end };
  });
  let active = 0;
  for (let i = 0; i < wins.length; i++) if (frame >= wins[i].start) active = i;
  const w = wins[active];
  const cur = chunks[active];
  const prog = interpolate(frame, [w.start, w.end], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const filled = Math.round(prog * cur.length);
  const pop = spring({ frame: frame - w.start, fps, config: { damping: 18, stiffness: 200 } });
  const outline = "0 2px 0 #000, 0 -2px 0 #000, 2px 0 0 #000, -2px 0 0 #000, 0 6px 18px rgba(0,0,0,0.95)";
  return (
    <div style={{ position: "absolute", bottom: 240, left: 60, right: 60, textAlign: "center" }}>
      <span style={{
        display: "inline-block", maxWidth: 960, background: "rgba(0,0,0,0.55)", padding: "16px 34px",
        borderRadius: 24, borderBottom: `5px solid ${accent}`,
        fontSize: 54, fontWeight: 900, lineHeight: 1.42, transform: `translateY(${(1 - pop) * 16}px)`,
        wordBreak: "normal", lineBreak: "strict",
      }}>
        {Array.from(cur).map((ch, i) => {
          const on = i < filled;
          return (
            <span key={i} style={{
              color: on ? accent : "#fff",
              textShadow: outline,
              ...(i === filled - 1 ? { textShadow: `0 0 16px ${accent}, ${outline}` } : {}),
            }}>{ch}</span>
          );
        })}
      </span>
    </div>
  );
};

const Formula: React.FC<{ latex: string; fontSize: number }> = ({ latex, fontSize }) => {
  const [handle] = useState(() => delayRender("katex-fonts"));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const anyDoc = document as unknown as { fonts?: { ready?: Promise<unknown> } };
    const done = () => { setReady(true); continueRender(handle); };
    if (anyDoc.fonts?.ready) anyDoc.fonts.ready.then(done); else done();
  }, [handle]);
  const html = katex.renderToString(latex, { throwOnError: false, displayMode: true });
  return <div style={{ color: INK, fontSize, opacity: ready ? 1 : 0 }} dangerouslySetInnerHTML={{ __html: html }} />;
};

const Arrow: React.FC<{ d: string; delay: number }> = ({ d, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  const progress = interpolate(frame, [delay, delay + 0.5 * fps], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic),
  });
  const evolve = evolvePath(progress, d);
  return (
    <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }} viewBox="0 0 1080 1920">
      <defs>
        <marker id="ah" markerWidth="12" markerHeight="12" refX="8" refY="6" orient="auto">
          <path d="M0,0 L12,6 L0,12 Z" fill={accent} />
        </marker>
      </defs>
      <path d={d} fill="none" stroke={accent} strokeWidth={9} strokeLinecap="round"
        strokeDasharray={evolve.strokeDasharray} strokeDashoffset={evolve.strokeDashoffset}
        markerEnd={progress > 0.9 ? "url(#ah)" : undefined}
        style={{ filter: "drop-shadow(0 0 10px rgba(255,213,74,0.5))" }} />
    </svg>
  );
};

const NodeBox: React.FC<{ icon: string; label: string; x: number; y: number; delay: number; amp: number }> = ({
  icon, label, x, y, delay, amp,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  const pop = spring({ frame: frame - delay, fps, config: { damping: 12, stiffness: 130 } });
  const pulse = 1 + amp * 0.12;
  return (
    <div style={{ position: "absolute", left: x - 130, top: y - 110, width: 260, display: "flex", flexDirection: "column", alignItems: "center", transform: `scale(${pop})`, opacity: pop }}>
      <div style={{
        width: 200, height: 200, borderRadius: 38, background: "rgba(12,16,30,0.66)",
        border: `3px solid ${accent}`, display: "flex", alignItems: "center", justifyContent: "center",
        transform: `scale(${pulse})`, boxShadow: `0 0 ${18 + amp * 40}px rgba(255,213,74,${0.25 + amp * 0.5})`,
      }}>
        <Icon icon={icon} width={110} color={INK} />
      </div>
      <div style={{ color: INK, fontSize: 44, fontWeight: 800, marginTop: 14, textShadow: "0 3px 14px rgba(0,0,0,0.8)", whiteSpace: "nowrap" }}>{label}</div>
    </div>
  );
};

const Header: React.FC<{ text?: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  if (!text) return null;
  const inn = spring({ frame, fps, config: { damping: 15 } });
  return (
    <div style={{
      position: "absolute", top: 150, width: "100%", textAlign: "center", color: accent,
      fontSize: 64, fontWeight: 900, transform: `translateY(${(1 - inn) * -30}px)`, opacity: inn,
      textShadow: "0 4px 20px rgba(0,0,0,0.8)",
    }}>{text}</div>
  );
};

// Cycles through a set of icons, swapping every ~0.6s with a pop, so the title
// keeps changing visuals instead of holding one image.
const CyclingIcon: React.FC<{ icons: string[]; start: number; amp: number }> = ({ icons, start, amp }) => {
  const frame = useCurrentFrame();
  const accent = useAccent();
  const local = frame - start;
  if (!icons || icons.length === 0 || local < 0) return null;
  const slot = 19;
  const idx = Math.floor(local / slot) % icons.length;
  const within = local % slot;
  const t = Math.min(1, within / 7);
  const intro = Math.min(1, local / 6);
  const pulse = 1 + amp * 0.16;
  return (
    <div style={{
      position: "absolute", top: 360, width: 256, height: 256, borderRadius: 56,
      background: "rgba(12,16,30,0.6)", border: `4px solid ${accent}`,
      display: "flex", alignItems: "center", justifyContent: "center",
      transform: `scale(${(0.7 + t * 0.3) * pulse})`, opacity: intro,
      boxShadow: `0 0 ${26 + amp * 54}px ${accent}66`,
    }}>
      <Icon key={idx} icon={icons[idx]} width={150} color={INK} />
    </div>
  );
};

// Kinetic opening: 1s lottie punch, then cycling icons + kinetic words keep it
// visually changing (never a single held image).
const TitleScene: React.FC<{ s: Extract<Scene, { kind: "title" }>; lottie: LottieAnimationData | null; lottieFrames: number; amp: number }> = ({ s, lottie, lottieFrames, amp }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  const words = s.title.split(/\s|　/).filter(Boolean).length > 1 ? s.title.split(/\s|　/) : Array.from(s.title);
  const pulse = 1 + amp * 0.1;
  // lottie plays once through its full length, then the cycling icons take over
  const lottieGone = frame >= lottieFrames;
  return (
    <AbsoluteFill style={{ alignItems: "center" }}>
      {lottie && !lottieGone ? (
        <div style={{
          position: "absolute", top: 380,
          opacity: interpolate(frame, [0, 6, lottieFrames - 8, lottieFrames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
          transform: `scale(${interpolate(frame, [0, 8], [0.4, 1], { extrapolateRight: "clamp" })})`,
        }}>
          <Lottie animationData={lottie} style={{ width: 300, height: 300 }} />
        </div>
      ) : null}
      {/* after the lottie finishes, cycle through topic icons so visuals keep changing */}
      <CyclingIcon icons={s.icons || []} start={lottieFrames - 6} amp={amp} />
      <div style={{ position: "absolute", top: 720, display: "flex", flexWrap: "wrap", justifyContent: "center", maxWidth: 980, transform: `scale(${pulse})` }}>
        {words.map((w, i) => {
          const d = i * 4;
          const sp = spring({ frame: frame - d, fps, config: { damping: 11, stiffness: 160, mass: 0.6 } });
          return (
            <span key={i} style={{
              color: INK, fontSize: 118, fontWeight: 900, lineHeight: 1.05, padding: "0 6px",
              display: "inline-block", transform: `translateY(${(1 - sp) * 80}px) scale(${0.6 + sp * 0.4})`,
              opacity: sp, textShadow: `0 6px 26px rgba(0,0,0,0.9), 0 0 ${20 + amp * 40}px rgba(255,213,74,${amp * 0.5})`,
            }}>{w}</span>
          );
        })}
      </div>
      {s.subtitle ? (
        <div style={{ position: "absolute", top: 960, width: "100%", textAlign: "center", color: accent, fontSize: 52, fontWeight: 800,
          opacity: interpolate(frame, [10, 24], [0, 1], { extrapolateRight: "clamp" }),
          transform: `translateY(${interpolate(frame, [10, 24], [20, 0], { extrapolateRight: "clamp" })}px)`,
          textShadow: "0 4px 18px rgba(0,0,0,0.8)" }}>{s.subtitle}</div>
      ) : null}
    </AbsoluteFill>
  );
};

const DiagramScene: React.FC<{ s: Extract<Scene, { kind: "diagram" }>; amp: number }> = ({ s, amp }) => {
  const n = s.nodes.length;
  const horizontal = s.layout === "horizontal";
  const arrows = [];
  let positions: { x: number; y: number }[] = [];
  if (horizontal) {
    // a row of nodes across the middle, arrows pointing right
    const yMid = 980;
    const margin = 200;
    const span = n > 1 ? (1080 - margin * 2) / (n - 1) : 0;
    positions = s.nodes.map((_, i) => ({ x: margin + i * span, y: yMid }));
    for (let i = 0; i < n - 1; i++) {
      const x1 = positions[i].x + 115, x2 = positions[i + 1].x - 115;
      arrows.push(<Arrow key={i} d={`M ${x1} ${yMid} L ${x2} ${yMid}`} delay={18 + i * 22} />);
    }
  } else {
    const top = 560;
    const gap = Math.min(360, (1500 - top) / Math.max(1, n - 1));
    positions = s.nodes.map((_, i) => ({ x: 540, y: top + i * gap }));
    for (let i = 0; i < n - 1; i++) {
      const y1 = positions[i].y + 105, y2 = positions[i + 1].y - 105;
      const bend = i % 2 === 0 ? 190 : -190;
      arrows.push(<Arrow key={i} d={`M 540 ${y1} C ${540 + bend} ${y1 + 60}, ${540 + bend} ${y2 - 60}, 540 ${y2}`} delay={18 + i * 22} />);
    }
  }
  return (
    <AbsoluteFill>
      <Header text={s.header} />
      {arrows}
      {s.nodes.map((nd, i) => (
        <NodeBox key={i} icon={nd.icon} label={nd.label} x={positions[i].x} y={positions[i].y} delay={i * 20} amp={amp} />
      ))}
      {s.nodes.map((_, i) => <Sfx key={`p${i}`} src="sfx/pop.wav" at={i * 20} volume={0.4} />)}
    </AbsoluteFill>
  );
};

const FormulaScene: React.FC<{ s: Extract<Scene, { kind: "formula" }>; amp: number }> = ({ s, amp }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const up = spring({ frame, fps, config: { damping: 14 } });
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: 60 }}>
      <Header text={s.header} />
      <div style={{
        transform: `scale(${(0.82 + up * 0.18) * (1 + amp * 0.06)})`, opacity: up,
        padding: "36px 48px", borderRadius: 28, background: "rgba(8,10,20,0.5)",
        boxShadow: `0 0 ${20 + amp * 40}px rgba(255,213,74,${0.15 + amp * 0.35})`,
      }}>
        <Formula latex={s.latex} fontSize={68} />
      </div>
      <Sfx src="sfx/pop.wav" at={5} volume={0.45} />
      {s.note ? (
        <div style={{ color: INK, fontSize: 40, marginTop: 50, textAlign: "center", lineHeight: 1.5, opacity: up, textShadow: "0 3px 14px rgba(0,0,0,0.8)", lineBreak: "strict", wordBreak: "normal", maxWidth: 900 }}>{s.note}</div>
      ) : null}
    </AbsoluteFill>
  );
};

const PointsScene: React.FC<{ s: Extract<Scene, { kind: "points" }>; amp: number }> = ({ s, amp }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const accent = useAccent();
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: "300px 80px 240px" }}>
      <Header text={s.header} />
      <div style={{ display: "flex", flexDirection: "column", gap: 44 }}>
        {s.items.map((it, i) => {
          const pop = spring({ frame: frame - i * 16, fps, config: { damping: 13 } });
          const active = (frame - i * 16) > 0 && (frame - i * 16) < 40;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 32, transform: `translateX(${(1 - pop) * 90}px)`, opacity: pop }}>
              <div style={{
                width: 124, height: 124, borderRadius: 28, background: "rgba(12,16,30,0.66)",
                border: `3px solid ${accent}`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
                transform: `scale(${1 + (active ? amp * 0.18 : 0)})`, boxShadow: `0 0 ${10 + amp * 26}px rgba(255,213,74,0.4)`,
              }}>
                <Icon icon={it.icon} width={72} color={accent} />
              </div>
              <div style={{ color: INK, fontSize: 50, fontWeight: 800, textShadow: "0 3px 14px rgba(0,0,0,0.85)", lineBreak: "strict", wordBreak: "normal" }}>{it.text}</div>
            </div>
          );
        })}
      </div>
      {s.items.map((_, i) => <Sfx key={`p${i}`} src="sfx/pop.wav" at={i * 16} volume={0.4} />)}
    </AbsoluteFill>
  );
};

const SceneView: React.FC<{ s: Scene; lottie: LottieAnimationData | null; lottieFrames: number }> = ({ s, lottie, lottieFrames }) => {
  const amp = useAmplitude(s.narration_file);
  const backgrounds = s.backgrounds || (s.background ? [s.background] : undefined);
  return (
    <AbsoluteFill>
      <SceneBg backgrounds={backgrounds} />
      <Sfx src="sfx/whoosh.wav" at={0} volume={0.35} />
      {s.kind === "title" ? <TitleScene s={s} lottie={lottie} lottieFrames={lottieFrames} amp={amp} /> : null}
      {s.kind === "diagram" ? <DiagramScene s={s} amp={amp} /> : null}
      {s.kind === "formula" ? <FormulaScene s={s} amp={amp} /> : null}
      {s.kind === "points" ? <PointsScene s={s} amp={amp} /> : null}
      <ActiveCaption text={s.text} narrSec={s.narr_sec} />
      {s.narration_file ? <Audio src={staticFile(s.narration_file)} /> : null}
    </AbsoluteFill>
  );
};

export const ConceptExplainer: React.FC<ConceptProps> = ({ data }) => {
  const { fps } = useVideoConfig();
  const [lottie, setLottie] = useState<LottieAnimationData | null>(null);
  const [handle] = useState(() => delayRender("lottie"));
  const lottieSrc =
    (data?.scenes.find((s) => s.kind === "title" && s.lottie) as { lottie?: string } | undefined)?.lottie ||
    "lottie/concept.json";
  useEffect(() => {
    fetch(staticFile(lottieSrc)).then((r) => r.json()).then((d) => { setLottie(d as LottieAnimationData); continueRender(handle); }).catch(() => continueRender(handle));
  }, [handle, lottieSrc]);

  if (!data) return <AbsoluteFill style={{ backgroundColor: "#06070d" }} />;
  const trans = 12;
  // how long the lottie plays once through (clamped so it doesn't dominate)
  const lj = lottie as unknown as { op?: number; ip?: number; fr?: number } | null;
  const lottieFrames = lj && lj.op && lj.fr
    ? Math.max(30, Math.min(120, Math.round(((lj.op - (lj.ip || 0)) / lj.fr) * fps)))
    : 50;
  return (
    <AccentContext.Provider value={data.accent || ACCENT_DEFAULT}>
    <AbsoluteFill style={{ backgroundColor: "#06070d", fontFamily: "Helvetica, Arial, sans-serif" }}>
      <Audio src={staticFile(data.bgm || "bgm/calm.mp3")} volume={0.07} loop />
      <TransitionSeries>
        {data.scenes.flatMap((s, i) => {
          const dur = Math.round(s.duration_sec * fps);
          const seq = (
            <TransitionSeries.Sequence key={`s${i}`} durationInFrames={dur}>
              <SceneView s={s} lottie={lottie} lottieFrames={lottieFrames} />
            </TransitionSeries.Sequence>
          );
          if (i === data.scenes.length - 1) return [seq];
          const presentation = i % 2 === 0 ? fade() : slide({ direction: "from-right" });
          return [seq, <TransitionSeries.Transition key={`t${i}`} presentation={presentation} timing={linearTiming({ durationInFrames: trans })} />];
        })}
      </TransitionSeries>
    </AbsoluteFill>
    </AccentContext.Provider>
  );
};
