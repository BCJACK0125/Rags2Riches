import React from "react";
import { Header, Panel, Subtitles, useSceneState, type SceneProps } from "../components/common";
import { C, SPEAKERS } from "../theme";

/** Placeholder for scene types that do not have their own picture yet: the narration as a list. */
export const GenericScene: React.FC<SceneProps> = ({ t }) => {
  const { idx } = useSceneState(t);
  return (
    <>
      <Header chapter="" title={t.scene.chapter} />
      <Panel style={{ position: "absolute", left: 120, right: 120, top: 190, display: "flex", flexDirection: "column", gap: 18 }}>
        {t.scene.lines.map((l, i) => (
          <div key={i} style={{ display: "flex", gap: 20, opacity: i === idx ? 1 : i < idx ? 0.5 : 0.18, fontSize: 38, lineHeight: 1.4 }}>
            <div style={{ color: SPEAKERS[l.speaker].color, fontWeight: 700, minWidth: 150 }}>{SPEAKERS[l.speaker].label}</div>
            <div style={{ color: C.text }}>{l.text}</div>
          </div>
        ))}
      </Panel>
      <Subtitles t={t} />
    </>
  );
};
