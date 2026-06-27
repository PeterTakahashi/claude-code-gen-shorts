import "./index.css";
import {
  Composition,
  CalculateMetadataFunction,
  staticFile,
} from "remotion";
import { MyComposition } from "./Composition";
import { Toplist, ToplistData, ToplistProps } from "./Toplist";
import { TriviaShort, TriviaData, TriviaProps } from "./TriviaShort";
import { ConceptExplainer, ConceptData, ConceptProps } from "./ConceptExplainer";

const FPS = 30;

const calculateConceptMetadata: CalculateMetadataFunction<
  ConceptProps & { data?: ConceptData }
> = async ({ props }) => {
  const res = await fetch(staticFile(props.dataPath));
  const data = (await res.json()) as ConceptData;
  const fps = data.fps || FPS;
  const TRANS = 12;
  const frames =
    data.scenes.reduce((a, s) => a + Math.round(s.duration_sec * fps), 0) -
    Math.max(0, data.scenes.length - 1) * TRANS;
  return {
    durationInFrames: Math.max(1, frames),
    fps,
    width: data.width || 1080,
    height: data.height || 1920,
    props: { ...props, data },
  };
};

const calculateTriviaMetadata: CalculateMetadataFunction<
  TriviaProps & { data?: TriviaData }
> = async ({ props }) => {
  const res = await fetch(staticFile(props.dataPath));
  const data = (await res.json()) as TriviaData;
  return {
    durationInFrames: Math.round(data.total_duration_sec * (data.fps || FPS)),
    fps: data.fps || FPS,
    width: data.width || 1080,
    height: data.height || 1920,
    props: { ...props, data },
  };
};

const calculateToplistMetadata: CalculateMetadataFunction<
  ToplistProps & { data?: ToplistData }
> = async ({ props }) => {
  const res = await fetch(staticFile(props.dataPath));
  const data = (await res.json()) as ToplistData;
  return {
    durationInFrames: Math.round(data.total_duration_sec * (data.fps || FPS)),
    fps: data.fps || FPS,
    width: data.width || 1080,
    height: data.height || 1920,
    props: { ...props, data },
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="MyComp"
        component={MyComposition}
        durationInFrames={60}
        fps={30}
        width={1280}
        height={720}
      />
      <Composition
        id="Toplist"
        component={Toplist}
        durationInFrames={1}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ dataPath: "data/fastest-animals.json" }}
        calculateMetadata={calculateToplistMetadata}
      />
      <Composition
        id="TriviaShort"
        component={TriviaShort}
        durationInFrames={1}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ dataPath: "data/trivia-animals-octopus-3-hearts.json" }}
        calculateMetadata={calculateTriviaMetadata}
      />
      <Composition
        id="ConceptExplainer"
        component={ConceptExplainer}
        durationInFrames={1}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ dataPath: "data/money-compound-interest.json" }}
        calculateMetadata={calculateConceptMetadata}
      />
    </>
  );
};
