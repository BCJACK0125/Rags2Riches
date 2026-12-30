// Mirrors reports/<date>/video/storyboard.json (see src/rags2riches/video/storyboard.py) and audio.json.

export type Speaker = "host" | "bull" | "bear" | "manager" | "cio";

export type Line = {
  speaker: Speaker;
  text: string;
  subtitle: string;
  /** which part of the scene's picture this line talks about; scenes reveal items when their cue first plays */
  cue?: string;
};

export type Scene = {
  id: string;
  type: string;
  chapter: string;
  /** the scene's conclusion, shown as its title */
  headline: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  visual: any;
  lines: Line[];
};

export type Storyboard = {
  version: number;
  date: string;
  significant: { flag: boolean; reasons: string[] };
  headline: string;
  scenes: Scene[];
};

/** seconds per line, per scene id; written by the speech step. Missing → estimated from text length. */
export type AudioIndex = {
  voice: string;
  scenes: Record<string, { file: string | null; seconds: number | null }[]>;
};

export type DailyProps = {
  storyboard: Storyboard;
  audio: AudioIndex | null;
};
