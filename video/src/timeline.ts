import type { AudioIndex, Scene, Storyboard } from "./schema";
import { FPS } from "./theme";

export const LINE_GAP = Math.round(0.3 * FPS); // pause after every line
export const SCENE_PAD_IN = Math.round(0.6 * FPS); // fade-in room before the first line
export const SCENE_PAD_OUT = Math.round(0.8 * FPS); // hold after the last line
const MIN_LINE = Math.round(2.2 * FPS); // a line must stay readable even when the speech is short
const CHARS_PER_SEC = 4.2; // Mandarin voice-over pace, used only when there is no audio yet

export type LineTime = { start: number; frames: number; file: string | null };
export type SceneTime = { scene: Scene; start: number; frames: number; lines: LineTime[] };

const speechFrames = (text: string, seconds?: number) =>
  Math.max(MIN_LINE, Math.ceil((seconds ?? text.length / CHARS_PER_SEC) * FPS));

export const buildTimeline = (sb: Storyboard, audio: AudioIndex | null): { scenes: SceneTime[]; total: number } => {
  let cursor = 0;
  const scenes: SceneTime[] = sb.scenes.map((scene) => {
    const known = audio?.scenes[scene.id];
    let t = SCENE_PAD_IN;
    const lines = scene.lines.map((line, i) => {
      const a = known?.[i];
      const frames = speechFrames(line.text, a?.seconds);
      const lt = { start: t, frames, file: a?.file ?? null };
      t += frames + LINE_GAP;
      return lt;
    });
    const frames = t + SCENE_PAD_OUT;
    const out = { scene, start: cursor, frames, lines };
    cursor += frames;
    return out;
  });
  return { scenes, total: cursor };
};

/** index of the line being spoken at `frame` (relative to the scene); -1 before the first, last line afterwards */
export const activeLine = (lines: LineTime[], frame: number): number => {
  let idx = -1;
  lines.forEach((l, i) => {
    if (frame >= l.start) idx = i;
  });
  return idx;
};
