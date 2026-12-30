export type ThemeId = "obsidian" | "midnight" | "daylight" | "paper";

export interface ThemeMeta {
  id: ThemeId;
  label: string;
  enLabel: string;
  mode: "dark" | "light";
  swatches: [string, string, string];
  desc: string;
}

export const THEMES: ThemeMeta[] = [
  {
    id: "obsidian",
    label: "精密暗黑",
    enLabel: "Obsidian",
    mode: "dark",
    swatches: ["#06090f", "#0b1019", "#38bdf8"],
    desc: "深邃蓝黑基底 · 冰蓝科技强调",
  },
  {
    id: "midnight",
    label: "炭黑金终端",
    enLabel: "Carbon Gold",
    mode: "dark",
    swatches: ["#09090b", "#141418", "#f59e0b"],
    desc: "经典纯炭黑 · 琥珀金彭博质感",
  },
  {
    id: "daylight",
    label: "清透亮白",
    enLabel: "Daylight",
    mode: "light",
    swatches: ["#f1f5f9", "#ffffff", "#0284c7"],
    desc: "日间高可读纯白 · 冷静科技蓝",
  },
  {
    id: "paper",
    label: "暖纸研报",
    enLabel: "FT Paper",
    mode: "light",
    swatches: ["#f5f0e6", "#fffdf9", "#c2410c"],
    desc: "金融时报暖纸护眼 · 适合长线深研",
  },
];

export interface ChartThemeTokens {
  isDark: boolean;
  canvasBg: string;
  textColor: string;
  mutedText: string;
  gridLine: string;
  axisLine: string;
  crosshairLabelBg: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  accentPrimary: string;
  accentSecondary: string;
  accentAmber: string;
}

export function getChartThemeTokens(theme: ThemeId): ChartThemeTokens {
  if (theme === "daylight") {
    return {
      isDark: false,
      canvasBg: "#ffffff",
      textColor: "#334155",
      mutedText: "#64748b",
      gridLine: "rgba(15, 23, 42, 0.07)",
      axisLine: "rgba(15, 23, 42, 0.18)",
      crosshairLabelBg: "#0f172a",
      tooltipBg: "#ffffff",
      tooltipBorder: "rgba(15, 23, 42, 0.15)",
      tooltipText: "#0f172a",
      accentPrimary: "#0284c7",
      accentSecondary: "#4f46e5",
      accentAmber: "#d97706",
    };
  }
  if (theme === "paper") {
    return {
      isDark: false,
      canvasBg: "#fffdf9",
      textColor: "#44403c",
      mutedText: "#78716c",
      gridLine: "rgba(68, 64, 60, 0.08)",
      axisLine: "rgba(68, 64, 60, 0.2)",
      crosshairLabelBg: "#292524",
      tooltipBg: "#fffdf9",
      tooltipBorder: "rgba(120, 113, 108, 0.28)",
      tooltipText: "#1c1917",
      accentPrimary: "#0369a1",
      accentSecondary: "#7c3aed",
      accentAmber: "#c2410c",
    };
  }
  if (theme === "midnight") {
    return {
      isDark: true,
      canvasBg: "#111114",
      textColor: "#a1a1aa",
      mutedText: "#71717a",
      gridLine: "rgba(255, 255, 255, 0.05)",
      axisLine: "rgba(255, 255, 255, 0.15)",
      crosshairLabelBg: "#18181b",
      tooltipBg: "#18181b",
      tooltipBorder: "rgba(245, 158, 11, 0.35)",
      tooltipText: "#f4f4f5",
      accentPrimary: "#f59e0b",
      accentSecondary: "#38bdf8",
      accentAmber: "#fbbf24",
    };
  }
  // Default: obsidian
  return {
    isDark: true,
    canvasBg: "#0b1019",
    textColor: "#8c9bb3",
    mutedText: "#64748b",
    gridLine: "rgba(148, 163, 184, 0.06)",
    axisLine: "rgba(148, 163, 184, 0.18)",
    crosshairLabelBg: "#0f172a",
    tooltipBg: "#0f172a",
    tooltipBorder: "rgba(148, 163, 184, 0.25)",
    tooltipText: "#e2e8f0",
    accentPrimary: "#38bdf8",
    accentSecondary: "#818cf8",
    accentAmber: "#f59e0b",
  };
}

export function isLightTheme(theme: ThemeId): boolean {
  return theme === "daylight" || theme === "paper";
}
