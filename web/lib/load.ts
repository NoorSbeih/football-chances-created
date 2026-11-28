import fs from "fs";
import path from "path";

import type { FramesFile, GridFile, PositionFile, Profile, StudyFile } from "./types";

const dataRoot = path.join(process.cwd(), "public", "data");

export function loadStudy(): StudyFile {
  return readJson<StudyFile>(path.join(dataRoot, "study.json"));
}

export function loadPosition(sample: string, group: string): PositionFile {
  return readJson<PositionFile>(path.join(dataRoot, "positions", sample, `${group}.json`));
}

export function loadProfile(sample: string, id: string): Profile {
  return readJson<Profile>(path.join(dataRoot, "players", sample, `${id}.json`));
}

export function loadFrames(): FramesFile | null {
  const file = path.join(dataRoot, "frames.json");
  if (!fs.existsSync(file)) return null;
  return readJson<FramesFile>(file);
}

export function loadGrid(sample: string): GridFile | null {
  const file = path.join(dataRoot, "xt", `${sample}.json`);
  if (!fs.existsSync(file)) return null;
  return readJson<GridFile>(file);
}

export function playerParams(): { sample: string; id: string }[] {
  const root = path.join(dataRoot, "players");
  if (!fs.existsSync(root)) return [];
  const params: { sample: string; id: string }[] = [];
  for (const sample of fs.readdirSync(root)) {
    const directory = path.join(root, sample);
    if (!fs.statSync(directory).isDirectory()) continue;
    for (const file of fs.readdirSync(directory)) {
      if (!file.endsWith(".json")) continue;
      params.push({ sample, id: file.slice(0, -5) });
    }
  }
  return params;
}

function readJson<T>(file: string): T {
  if (!fs.existsSync(file)) {
    throw new Error(`Missing ${path.relative(process.cwd(), file)}. Run chances-created export.`);
  }
  return JSON.parse(fs.readFileSync(file, "utf8")) as T;
}
