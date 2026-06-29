import {
  AbsoluteFill,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
  staticFile,
  Easing,
} from "remotion";
import { Audio, Video } from "@remotion/media";
import { Img } from "remotion";

export type ToplistSegment =
  | {
      kind: "heygen_opener";
      clip: string;
      duration_sec: number;
      narration: string;
      title_text?: string;
    }
  | {
      kind: "hook";
      narration: string;
      narration_file: string;
      narration_duration: number;
      duration_sec: number;
      title_text: string;
      clips: string[];
    }
  | {
      kind: "title";
      narration: string;
      narration_file: string;
      narration_duration: number;
      duration_sec: number;
      title_text: string;
      subtitle_text: string;
      clip: string;
    }
  | {
      kind: "rank";
      rank: number;
      ja_name: string;
      en_name: string;
      speed_kmh?: number;
      value?: number;
      value_unit?: string;
      caption: string;
      narration: string;
      narration_file: string;
      narration_duration: number;
      duration_sec: number;
      clip: string;
      clip_offset_sec?: number;
      clips?: string[];
      sfx_file?: string;
      sfx_duration?: number;
      portrait_file?: string;
      portrait_files?: string[];
    }
  | {
      kind: "outro";
      narration?: string;
      narration_file?: string;
      narration_duration?: number;
      duration_sec: number;
      ja_main: string;
      ja_sub: string;
      caption: string;
      clip?: string;
      clip_offset_sec?: number;
      sfx_file?: string;
    };

export type ToplistData = {
  id: string;
  fps: number;
  width: number;
  height: number;
  segments: ToplistSegment[];
  scene_change_sfx?: string | null;
  bgm?: string | null;
  bgm_volume?: number | null;
  total_duration_sec: number;
};

export type ToplistProps = {
  dataPath: string;
};

const FONT_STACK =
  "'Hiragino Sans', 'Hiragino Kaku Gothic ProN', 'Yu Gothic', 'Noto Sans JP', system-ui, sans-serif";

const CaptionBand: React.FC<{ text: string; y?: number }> = ({
  text,
  y = 1480,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fadeIn = interpolate(frame, [0.4 * fps, 0.9 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  return (
    <div
      style={{
        position: "absolute",
        top: y,
        left: 0,
        right: 0,
        textAlign: "center",
        opacity: fadeIn,
        padding: "0 40px",
      }}
    >
      <span
        style={{
          display: "inline-block",
          fontFamily: FONT_STACK,
          color: "#FFFFFF",
          fontSize: 56,
          fontWeight: 900,
          lineHeight: 1.15,
          background: "rgba(0,0,0,0.55)",
          padding: "12px 28px",
          borderRadius: 16,
          textShadow: "0 3px 12px rgba(0,0,0,0.9)",
        }}
      >
        {text}
      </span>
    </div>
  );
};

/** Compute which clip in a cycling array should be active at the current frame. */
function useClipCycle(clips: string[], totalDurationSec: number) {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const slotFrames = clips.length > 0 ? (totalDurationSec * fps) / clips.length : 0;
  const idx = clips.length > 0 ? Math.min(clips.length - 1, Math.floor(frame / slotFrames)) : 0;
  const local = clips.length > 0 ? frame - idx * slotFrames : frame;
  const fade = interpolate(local, [0, 0.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  return { idx, fade };
}

const HookScene: React.FC<{
  seg: Extract<ToplistSegment, { kind: "hook" }>;
  sceneChangeSfx?: string | null;
}> = ({ seg, sceneChangeSfx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const titlePop = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 100, mass: 0.55 },
  });
  const { idx, fade } = useClipCycle(seg.clips, seg.duration_sec);
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Video
        src={staticFile(seg.clips[idx])}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity: fade,
        }}
        muted
      />
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.7) 0%, rgba(0,0,0,0.25) 30%, rgba(0,0,0,0) 50%)",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 240,
          left: 40,
          right: 40,
          textAlign: "center",
          fontFamily: FONT_STACK,
          color: "#FFD400",
          fontSize: 88,
          fontWeight: 900,
          lineHeight: 1.15,
          letterSpacing: 2,
          textShadow: "0 6px 24px rgba(0,0,0,0.95)",
          transform: `scale(${0.85 + titlePop * 0.15})`,
        }}
      >
        {seg.title_text}
      </div>
      <Audio src={staticFile(seg.narration_file)} />
      {sceneChangeSfx ? (
        <Audio src={staticFile(sceneChangeSfx)} volume={0.55} />
      ) : null}
    </AbsoluteFill>
  );
};

const HeyGenOpenerScene: React.FC<{
  seg: Extract<ToplistSegment, { kind: "heygen_opener" }>;
}> = ({ seg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const titlePop = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 100, mass: 0.55 },
  });
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Video
        src={staticFile(seg.clip)}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
        }}
      />
      {seg.title_text ? (
        <>
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(0,0,0,0.7) 0%, rgba(0,0,0,0.3) 25%, rgba(0,0,0,0) 45%)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 240,
              left: 40,
              right: 40,
              textAlign: "center",
              fontFamily: FONT_STACK,
              color: "#FFD400",
              fontSize: 88,
              fontWeight: 900,
              lineHeight: 1.15,
              letterSpacing: 2,
              textShadow: "0 6px 24px rgba(0,0,0,0.95)",
              transform: `scale(${0.85 + titlePop * 0.15})`,
            }}
          >
            {seg.title_text}
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};

const TitleScene: React.FC<{
  seg: Extract<ToplistSegment, { kind: "title" }>;
  sceneChangeSfx?: string | null;
}> = ({ seg, sceneChangeSfx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fadeIn = interpolate(frame, [0, 0.4 * fps], [0, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const scale = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 90, mass: 0.6 },
  });
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Video
        src={staticFile(seg.clip)}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
        }}
        muted
      />
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.15) 40%, rgba(0,0,0,0.78) 100%)",
        }}
      />
      <AbsoluteFill
        style={{
          alignItems: "center",
          justifyContent: "center",
          padding: 60,
          textAlign: "center",
          fontFamily: FONT_STACK,
          opacity: fadeIn,
          transform: `scale(${0.85 + scale * 0.15})`,
        }}
      >
        <div
          style={{
            color: "#FFD400",
            fontSize: 104,
            fontWeight: 900,
            lineHeight: 1.1,
            textShadow: "0 6px 24px rgba(0,0,0,0.85)",
            letterSpacing: 2,
          }}
        >
          {seg.title_text}
        </div>
        {seg.subtitle_text ? (
          <div
            style={{
              marginTop: 32,
              color: "#FFFFFF",
              fontSize: 48,
              fontWeight: 700,
              textShadow: "0 4px 18px rgba(0,0,0,0.85)",
            }}
          >
            {seg.subtitle_text}
          </div>
        ) : null}
      </AbsoluteFill>
      <Audio src={staticFile(seg.narration_file)} />
      {sceneChangeSfx ? (
        <Audio src={staticFile(sceneChangeSfx)} volume={0.6} />
      ) : null}
    </AbsoluteFill>
  );
};

const RankScene: React.FC<{
  seg: Extract<ToplistSegment, { kind: "rank" }>;
  sceneChangeSfx?: string | null;
}> = ({ seg, sceneChangeSfx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const value = seg.speed_kmh ?? seg.value ?? 0;
  const unit = seg.value_unit ?? (seg.speed_kmh != null ? "km/h" : "");

  const rankPop = spring({
    frame,
    fps,
    config: { damping: 11, stiffness: 110, mass: 0.5 },
  });
  const captionIn = interpolate(frame, [0.4 * fps, 0.9 * fps], [0, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const valueAnim = interpolate(frame, [0.6 * fps, 1.6 * fps], [0, value], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  const portraitPop = spring({
    frame,
    fps,
    config: { damping: 13, stiffness: 95, mass: 0.7 },
  });
  const portraits: string[] =
    seg.portrait_files && seg.portrait_files.length > 0
      ? seg.portrait_files
      : seg.portrait_file
        ? [seg.portrait_file]
        : [];
  const rankClips: string[] =
    seg.clips && seg.clips.length > 0 ? seg.clips : [seg.clip];
  const clipCycle = useClipCycle(rankClips, seg.duration_sec);
  const totalFrames = Math.round(seg.duration_sec * fps);
  const slotFrames = portraits.length > 0 ? totalFrames / portraits.length : totalFrames;
  const activeIdx = portraits.length > 0 ? Math.min(portraits.length - 1, Math.floor(frame / slotFrames)) : -1;
  const localFrame = portraits.length > 0 ? frame - activeIdx * slotFrames : frame;
  const switchFade = portraits.length > 1
    ? interpolate(localFrame, [0, 0.25 * fps], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.bezier(0.16, 1, 0.3, 1),
      })
    : 1;

  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <Video
        src={staticFile(rankClips[clipCycle.idx])}
        startFrom={Math.round((seg.clip_offset_sec ?? 0) * fps)}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity: clipCycle.fade,
        }}
        muted
      />
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.0) 30%, rgba(0,0,0,0.0) 55%, rgba(0,0,0,0.78) 100%)",
        }}
      />
      {portraits.length > 0 ? (
        <AbsoluteFill
          style={{
            alignItems: "center",
            justifyContent: "flex-start",
            paddingTop: 560,
          }}
        >
          <div
            style={{
              width: 720,
              height: 720,
              borderRadius: "50%",
              overflow: "hidden",
              border: "10px solid #FFD400",
              boxShadow: "0 16px 50px rgba(0,0,0,0.85)",
              transform: `scale(${0.7 + portraitPop * 0.3})`,
              opacity: switchFade,
            }}
          >
            <Img
              src={staticFile(portraits[activeIdx])}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          </div>
        </AbsoluteFill>
      ) : null}
      <AbsoluteFill style={{ fontFamily: FONT_STACK }}>
        <div
          style={{
            position: "absolute",
            top: 240,
            left: 60,
            color: "#FFD400",
            fontSize: 96,
            fontWeight: 900,
            textShadow: "0 6px 24px rgba(0,0,0,0.9)",
            transform: `scale(${0.6 + rankPop * 0.4})`,
            transformOrigin: "top left",
            lineHeight: 1,
          }}
        >
          第{seg.rank}位
        </div>
        <div
          style={{
            position: "absolute",
            top: portraits.length > 0 ? 1300 : 380,
            left: 60,
            right: 60,
            textAlign: portraits.length > 0 ? "center" : "left",
            color: "#FFFFFF",
            fontSize: 80,
            fontWeight: 900,
            textShadow: "0 6px 24px rgba(0,0,0,0.9)",
            opacity: captionIn,
            transform: `translateY(${(1 - captionIn) * 28}px)`,
            lineHeight: 1.1,
          }}
        >
          {seg.ja_name}
        </div>

        {value ? (
          <div
            style={{
              position: "absolute",
              bottom: 480,
              left: 60,
              right: 60,
              textAlign: "center",
              color: "#FFD400",
              fontSize: 132,
              fontWeight: 900,
              textShadow: "0 8px 30px rgba(0,0,0,0.9)",
              lineHeight: 1,
              letterSpacing: 2,
            }}
          >
            {Math.round(valueAnim)}
            <span style={{ fontSize: 56, color: "#FFFFFF" }}> {unit}</span>
          </div>
        ) : null}
      </AbsoluteFill>
      <CaptionBand text={seg.caption} y={value ? 1500 : 1380} />
      <Audio src={staticFile(seg.narration_file)} />
      {seg.sfx_file ? (
        <Audio src={staticFile(seg.sfx_file)} volume={0.45} />
      ) : null}
      {sceneChangeSfx ? (
        <Audio src={staticFile(sceneChangeSfx)} volume={0.55} />
      ) : null}
    </AbsoluteFill>
  );
};

const OutroScene: React.FC<{
  seg: Extract<ToplistSegment, { kind: "outro" }>;
}> = ({ seg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const mainPop = spring({
    frame,
    fps,
    config: { damping: 11, stiffness: 105, mass: 0.55 },
  });
  const subIn = interpolate(frame, [0.35 * fps, 0.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const slowZoom = interpolate(frame, [0, fps * 2.5], [1.0, 1.08], {
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {seg.clip ? (
        <Video
          src={staticFile(seg.clip)}
          startFrom={Math.round((seg.clip_offset_sec ?? 0) * fps)}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            filter: "brightness(0.42) blur(1.5px)",
            transform: `scale(${slowZoom})`,
          }}
          muted
        />
      ) : (
        <AbsoluteFill
          style={{
            background: "linear-gradient(180deg, #0a0a0a 0%, #1a1a2e 100%)",
          }}
        />
      )}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.25) 50%, rgba(0,0,0,0.7) 100%)",
        }}
      />
      <AbsoluteFill
        style={{
          alignItems: "center",
          justifyContent: "center",
          fontFamily: FONT_STACK,
          textAlign: "center",
          padding: 60,
        }}
      >
        <div
          style={{
            color: "#FFD400",
            fontSize: 104,
            fontWeight: 900,
            lineHeight: 1.1,
            textShadow: "0 8px 28px rgba(0,0,0,0.95)",
            transform: `scale(${0.75 + mainPop * 0.25})`,
            letterSpacing: 2,
          }}
        >
          {seg.ja_main}
        </div>
        {seg.ja_sub ? (
          <div
            style={{
              marginTop: 28,
              color: "#FFFFFF",
              fontSize: 56,
              fontWeight: 800,
              textShadow: "0 6px 22px rgba(0,0,0,0.9)",
              opacity: subIn,
              transform: `translateY(${(1 - subIn) * 22}px)`,
            }}
          >
            {seg.ja_sub}
          </div>
        ) : null}
      </AbsoluteFill>
      {seg.narration_file ? <Audio src={staticFile(seg.narration_file)} /> : null}
      {seg.sfx_file ? <Audio src={staticFile(seg.sfx_file)} volume={0.8} /> : null}
    </AbsoluteFill>
  );
};

export const Toplist: React.FC<ToplistProps & { data?: ToplistData }> = ({
  data,
}) => {
  const { fps } = useVideoConfig();
  if (!data) {
    return <AbsoluteFill style={{ background: "#000" }} />;
  }
  let cursor = 0;
  const seqs: React.ReactNode[] = [];
  for (let i = 0; i < data.segments.length; i++) {
    const seg = data.segments[i];
    const frames = Math.round(seg.duration_sec * fps);
    const sceneSfx = i > 0 ? data.scene_change_sfx ?? undefined : undefined;
    seqs.push(
      <Sequence
        key={i}
        from={cursor}
        durationInFrames={frames}
        layout="none"
      >
        {seg.kind === "heygen_opener" ? (
          <HeyGenOpenerScene seg={seg} />
        ) : seg.kind === "hook" ? (
          <HookScene seg={seg} sceneChangeSfx={sceneSfx} />
        ) : seg.kind === "title" ? (
          <TitleScene seg={seg} sceneChangeSfx={sceneSfx} />
        ) : seg.kind === "rank" ? (
          <RankScene seg={seg} sceneChangeSfx={sceneSfx} />
        ) : (
          <OutroScene seg={seg} />
        )}
      </Sequence>,
    );
    cursor += frames;
  }
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {seqs}
      {data.bgm ? (
        <Audio
          src={staticFile(data.bgm)}
          volume={data.bgm_volume ?? 0.12}
          loop
        />
      ) : null}
    </AbsoluteFill>
  );
};
