import type { CEFRLevel } from "../api/types";

export const LEVELS: CEFRLevel[] = ["A1", "A2", "B1", "B2", "C1"];

export const LEVEL_LABEL: Record<CEFRLevel, string> = {
  A1: "A1 · Iniciante",
  A2: "A2 · Básico",
  B1: "B1 · Intermediário",
  B2: "B2 · Intermediário superior",
  C1: "C1 · Avançado",
};

export function groupByLevel<T extends { level: CEFRLevel }>(items: T[]): [CEFRLevel, T[]][] {
  return LEVELS.map(
    (level) => [level, items.filter((i) => i.level === level)] as [CEFRLevel, T[]],
  ).filter(([, group]) => group.length > 0);
}

export function seconds(ms: number | undefined): string | null {
  if (ms === undefined) return null;
  return `${(ms / 1000).toFixed(1)}s`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}
