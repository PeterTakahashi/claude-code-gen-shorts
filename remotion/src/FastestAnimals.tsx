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
import { Video } from "@remotion/media";

type AnimalEntry = {
  rank: number;
  jaName: string;
  enName: string;
  speedKmh: number;
  caption: string;
  clip: string;
  clipOffsetSec?: number;
};

const ENTRIES: AnimalEntry[] = [
  {
    rank: 5,
    jaName: "プロングホーン",
    enName: "Pronghorn",
    speedKmh: 88,
    caption: "持久力で100km走り続ける",
    clip: "stock/pronghorn/v_00_pexels_4743987.mp4",
  },
  {
    rank: 4,
    jaName: "セイルフィッシュ",
    enName: "Sailfish",
    speedKmh: 110,
    caption: "海の最速、背びれを畳んで突進",
    clip: "stock/sailfish/v_00_pexels_10301578.mp4",
    clipOffsetSec: 5,
  },
  {
    rank: 3,
    jaName: "チーター",
    enName: "Cheetah",
    speedKmh: 112,
    caption: "陸の最速、3秒で時速100km",
    clip: "stock/cheetah/v_00_pexels_4962246.mp4",
  },
  {
    rank: 2,
    jaName: "イヌワシ",
    enName: "Golden Eagle",
    speedKmh: 322,
    caption: "急降下時、新幹線並みの速さ",
    clip: "stock/eagle/v_01_pexels_4438485.mp4",
  },
  {
    rank: 1,
    jaName: "ハヤブサ",
    enName: "Peregrine Falcon",
    speedKmh: 389,
    caption: "全生物で最速、F1マシンより速い",
    clip: "stock/peregrine/v_00_pexels_12634259.mp4",
  },
];

const TITLE_SEC = 2.5;
const SEGMENT_SEC = 5;
const OUTRO_SEC = 2;

const FONT_STACK =
  "'Hiragino Sans', 'Hiragino Kaku Gothic ProN', 'Yu Gothic', 'Noto Sans JP', system-ui, sans-serif";

const Title: React.FC = () => {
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
    <AbsoluteFill style={{ background: "transparent" }}>
      <Video
        src={staticFile("stock/intro/v_00_pexels_7638388.mp4")}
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
            "linear-gradient(180deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.15) 40%, rgba(0,0,0,0.75) 100%)",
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
            fontSize: 96,
            fontWeight: 900,
            lineHeight: 1.1,
            textShadow: "0 6px 24px rgba(0,0,0,0.85)",
            letterSpacing: 2,
          }}
        >
          世界最速の
          <br />
          動物 TOP5
        </div>
        <div
          style={{
            marginTop: 32,
            color: "#FFFFFF",
            fontSize: 44,
            fontWeight: 700,
            textShadow: "0 4px 18px rgba(0,0,0,0.85)",
          }}
        >
          5位から発表
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const RankSegment: React.FC<{ entry: AnimalEntry }> = ({ entry }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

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
  const speedNumber = interpolate(
    frame,
    [0.6 * fps, 1.6 * fps],
    [0, entry.speedKmh],
    {
      extrapolateRight: "clamp",
      extrapolateLeft: "clamp",
      easing: Easing.out(Easing.cubic),
    },
  );

  return (
    <AbsoluteFill>
      <Video
        src={staticFile(entry.clip)}
        startFrom={Math.round((entry.clipOffsetSec ?? 0) * fps)}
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
            "linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.0) 35%, rgba(0,0,0,0.0) 60%, rgba(0,0,0,0.78) 100%)",
        }}
      />
      <AbsoluteFill
        style={{
          fontFamily: FONT_STACK,
          padding: 60,
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 80,
            left: 60,
            color: "#FFD400",
            fontSize: 96,
            fontWeight: 900,
            textShadow: "0 6px 24px rgba(0,0,0,0.85)",
            transform: `scale(${0.6 + rankPop * 0.4})`,
            transformOrigin: "top left",
            lineHeight: 1,
          }}
        >
          第{entry.rank}位
        </div>
        <div
          style={{
            position: "absolute",
            top: 220,
            left: 60,
            right: 60,
            color: "#FFFFFF",
            fontSize: 72,
            fontWeight: 900,
            textShadow: "0 6px 24px rgba(0,0,0,0.85)",
            opacity: captionIn,
            transform: `translateY(${(1 - captionIn) * 24}px)`,
          }}
        >
          {entry.jaName}
        </div>

        <div
          style={{
            position: "absolute",
            bottom: 360,
            left: 60,
            right: 60,
            color: "#FFFFFF",
            fontSize: 44,
            fontWeight: 700,
            textShadow: "0 4px 18px rgba(0,0,0,0.85)",
            opacity: captionIn,
          }}
        >
          {entry.caption}
        </div>

        <div
          style={{
            position: "absolute",
            bottom: 160,
            left: 60,
            right: 60,
            textAlign: "center",
            color: "#FFD400",
            fontSize: 128,
            fontWeight: 900,
            textShadow: "0 8px 30px rgba(0,0,0,0.9)",
            lineHeight: 1,
            letterSpacing: 2,
          }}
        >
          {Math.round(speedNumber)}
          <span style={{ fontSize: 56, color: "#FFFFFF" }}> km/h</span>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Outro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fadeIn = interpolate(frame, [0, 0.5 * fps], [0, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
  });
  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #0a0a0a 0%, #1a1a2e 100%)",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: FONT_STACK,
        textAlign: "center",
        opacity: fadeIn,
        padding: 60,
      }}
    >
      <div
        style={{
          color: "#FFD400",
          fontSize: 88,
          fontWeight: 900,
          lineHeight: 1.15,
          textShadow: "0 6px 24px rgba(0,0,0,0.9)",
        }}
      >
        1位はハヤブサ
        <br />
        時速389km
      </div>
      <div
        style={{
          marginTop: 32,
          color: "#FFFFFF",
          fontSize: 36,
          fontWeight: 600,
          opacity: 0.9,
        }}
      >
        F1マシンよりも速い
      </div>
    </AbsoluteFill>
  );
};

export const FastestAnimals: React.FC = () => {
  const { fps } = useVideoConfig();
  let cursor = 0;
  const seqs: React.ReactNode[] = [];

  seqs.push(
    <Sequence
      key="title"
      from={cursor}
      durationInFrames={Math.round(TITLE_SEC * fps)}
      layout="none"
    >
      <Title />
    </Sequence>,
  );
  cursor += Math.round(TITLE_SEC * fps);

  for (const e of ENTRIES) {
    seqs.push(
      <Sequence
        key={`rank-${e.rank}`}
        from={cursor}
        durationInFrames={Math.round(SEGMENT_SEC * fps)}
        layout="none"
      >
        <RankSegment entry={e} />
      </Sequence>,
    );
    cursor += Math.round(SEGMENT_SEC * fps);
  }

  seqs.push(
    <Sequence
      key="outro"
      from={cursor}
      durationInFrames={Math.round(OUTRO_SEC * fps)}
      layout="none"
    >
      <Outro />
    </Sequence>,
  );

  return <AbsoluteFill style={{ background: "#000" }}>{seqs}</AbsoluteFill>;
};

export const FASTEST_ANIMALS_DURATION_SEC =
  TITLE_SEC + SEGMENT_SEC * ENTRIES.length + OUTRO_SEC;
