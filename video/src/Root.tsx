import React from "react";
import { Audio, Composition, Folder, Sequence, staticFile, type CalculateMetadataFunction } from "remotion";
import { SceneFrame } from "./components/common";
import { DebateScene } from "./scenes/DebateScene";
import { CommitteeScene } from "./scenes/CommitteeScene";
import { GenericScene } from "./scenes/GenericScene";
import { DecisionScene, MemoryScene, OthersScene, OutroScene, PerformanceScene, QuantScene } from "./scenes/ListScenes";
import { MarketScene } from "./scenes/MarketScene";
import { OpenScene } from "./scenes/OpenScene";
import type { AudioIndex, DailyProps, Storyboard } from "./schema";
import { buildTimeline, type SceneTime } from "./timeline";
import { FPS, H, W } from "./theme";
import fixtureStoryboard from "../fixtures/storyboard.json";

const SCENES: Record<string, React.FC<{ t: SceneTime }>> = {
  open: OpenScene, market: MarketScene, quant: QuantScene, debate: DebateScene, others: OthersScene,
  committee: CommitteeScene, decision: DecisionScene, memory: MemoryScene, performance: PerformanceScene, outro: OutroScene,
};

const Scene: React.FC<{ t: SceneTime }> = ({ t }) => {
  const Body = SCENES[t.scene.type] ?? GenericScene;
  return (
    <SceneFrame frames={t.frames}>
      <Body t={t} />
      {t.lines.map((l, i) =>
        l.file ? (
          <Sequence key={i} from={l.start} durationInFrames={l.frames} layout="none">
            <Audio src={staticFile(l.file)} />
          </Sequence>
        ) : null,
      )}
    </SceneFrame>
  );
};

export const Daily: React.FC<DailyProps> = ({ storyboard, audio }) => {
  const { scenes } = buildTimeline(storyboard, audio);
  return (
    <>
      {scenes.map((t) => (
        <Sequence key={t.scene.id} from={t.start} durationInFrames={t.frames} premountFor={FPS}>
          <Scene t={{ ...t, start: 0 }} />
        </Sequence>
      ))}
    </>
  );
};

const calculateMetadata: CalculateMetadataFunction<DailyProps> = ({ props }) => ({
  durationInFrames: Math.max(30, buildTimeline(props.storyboard, props.audio).total),
});

/** One scene on its own, for Studio previews and stills. */
const SingleScene: React.FC<DailyProps & { sceneId: string }> = ({ storyboard, audio, sceneId }) => {
  const all = buildTimeline(storyboard, audio).scenes;
  const t = all.find((s) => s.scene.id === sceneId) ?? all[0];
  return <Scene t={{ ...t, start: 0 }} />;
};

export const RemotionRoot: React.FC = () => {
  const sb = fixtureStoryboard as unknown as Storyboard;
  const audio: AudioIndex | null = null;
  const timeline = buildTimeline(sb, audio);
  return (
    <>
      <Composition id="Daily" component={Daily} width={W} height={H} fps={FPS} durationInFrames={timeline.total}
        defaultProps={{ storyboard: sb, audio }} calculateMetadata={calculateMetadata} />
      <Folder name="Scenes">
        {timeline.scenes.map((s) => (
          <Composition key={s.scene.id} id={`scene-${s.scene.id}`} component={SingleScene} width={W} height={H} fps={FPS}
            durationInFrames={s.frames} defaultProps={{ storyboard: sb, audio, sceneId: s.scene.id }} />
        ))}
      </Folder>
    </>
  );
};
