import React from "react";
import { AbsoluteFill, Audio, Composition, Folder, interpolate, Sequence, staticFile, Still, useCurrentFrame, type CalculateMetadataFunction } from "remotion";
import { Backdrop, TopBar } from "./components/ui";
import { DebateScene } from "./scenes/DebateScene";
import { MarketScene } from "./scenes/MarketScene";
import { OpenScene, OutroScene, Thumbnail } from "./scenes/OpenOutro";
import { PerformanceScene } from "./scenes/PerformanceScene";
import { CommitteeScene, DecisionScene, OthersScene, WatchScene } from "./scenes/PortfolioScenes";
import type { AudioIndex, DailyProps, Storyboard } from "./schema";
import { buildTimeline, type SceneTime } from "./timeline";
import { C, FPS, H, SANS, W } from "./theme";
import fixtureStoryboard from "../fixtures/storyboard.json";

const SCENES: Record<string, React.FC<{ t: SceneTime }>> = {
  open: OpenScene, market: MarketScene, debate: DebateScene, others: OthersScene, committee: CommitteeScene,
  decision: DecisionScene, watch: WatchScene, performance: PerformanceScene, outro: OutroScene,
};

const Scene: React.FC<{ t: SceneTime }> = ({ t }) => {
  const frame = useCurrentFrame();
  const Body = SCENES[t.scene.type];
  if (!Body) throw new Error(`no picture for scene type ${t.scene.type}`);
  const opacity = interpolate(frame, [0, 6, t.frames - 10, t.frames - 1], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity }}>
      <Body t={t} />
      {t.lines.map((l, i) =>
        l.file ? (
          <Sequence key={i} from={l.start} durationInFrames={l.frames} layout="none">
            <Audio src={staticFile(l.file)} />
          </Sequence>
        ) : null,
      )}
    </AbsoluteFill>
  );
};

const PAGE: React.CSSProperties = { fontFamily: SANS, color: C.text, background: C.bg };

export const Daily: React.FC<DailyProps> = ({ storyboard, audio }) => {
  const { scenes } = buildTimeline(storyboard, audio);
  return (
    <AbsoluteFill style={PAGE}>
      <Backdrop />
      <TopBar date={storyboard.date} scenes={scenes} />
      {scenes.map((t) => (
        <Sequence key={t.scene.id} from={t.start} durationInFrames={t.frames} premountFor={FPS}>
          <Scene t={t} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

const calculateMetadata: CalculateMetadataFunction<DailyProps> = ({ props }) => ({
  durationInFrames: Math.max(30, buildTimeline(props.storyboard, props.audio).total),
});

/** One scene on its own, for Studio previews and stills. */
const SingleScene: React.FC<DailyProps & { sceneId: string }> = ({ storyboard, audio, sceneId }) => {
  const all = buildTimeline(storyboard, audio).scenes;
  const t = all.find((s) => s.scene.id === sceneId) ?? all[0];
  return (
    <AbsoluteFill style={PAGE}>
      <Backdrop />
      <TopBar date={storyboard.date} scenes={[{ ...t, start: 0 }]} />
      <Scene t={t} />
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => {
  const sb = fixtureStoryboard as unknown as Storyboard;
  const audio: AudioIndex | null = null;
  const timeline = buildTimeline(sb, audio);
  return (
    <>
      <Composition id="Daily" component={Daily} width={W} height={H} fps={FPS} durationInFrames={timeline.total}
        defaultProps={{ storyboard: sb, audio }} calculateMetadata={calculateMetadata} />
      <Still id="Thumbnail" component={Thumbnail} width={W} height={H} defaultProps={{ storyboard: sb }} />
      <Folder name="Scenes">
        {timeline.scenes.map((s) => (
          <Composition key={s.scene.id} id={`scene-${s.scene.id}`} component={SingleScene} width={W} height={H} fps={FPS}
            durationInFrames={s.frames} defaultProps={{ storyboard: sb, audio, sceneId: s.scene.id }} />
        ))}
      </Folder>
    </>
  );
};
