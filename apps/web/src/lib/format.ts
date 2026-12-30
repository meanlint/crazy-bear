import type { ColorMode } from "@/store/terminalStore";

export function getPalette(mode: ColorMode) {
  if (mode === "us") {
    return {
      upHex: "#10b981",
      downHex: "#f43f5e",
      upSoft: "rgba(16, 185, 129, 0.16)",
      downSoft: "rgba(244, 63, 94, 0.16)",
      upText: "text-emerald-400",
      downText: "text-rose-400",
      upBg: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
      downBg: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    };
  }
  // Chinese precision standard: Red Up / Green Down
  return {
    upHex: "#f43f5e",
    downHex: "#10b981",
    upSoft: "rgba(244, 63, 94, 0.16)",
    downSoft: "rgba(16, 185, 129, 0.16)",
    upText: "text-rose-400",
    downText: "text-emerald-400",
    upBg: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    downBg: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  };
}

export function signColorClass(val: number, mode: ColorMode): string {
  const p = getPalette(mode);
  if (val > 0) return p.upText;
  if (val < 0) return p.downText;
  return "text-slate-400";
}

export function signBadgeClass(val: number, mode: ColorMode): string {
  const p = getPalette(mode);
  if (val > 0) return p.upBg;
  if (val < 0) return p.downBg;
  return "bg-slate-800/70 text-slate-300 border-slate-700";
}

export function fmtUsd(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  const sign = v < 0 ? "-" : "";
  const abs = Math.abs(v);
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 10_000) return `${sign}$${abs.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
  return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function fmtSignedUsd(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  const sign = v > 0 ? "+" : v < 0 ? "-" : "";
  const abs = Math.abs(v);
  return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function fmtPct(v: number | null | undefined, signed = true): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  const prefix = signed && v > 0 ? "+" : "";
  return `${prefix}${v.toFixed(2)}%`;
}

export function fmtCompact(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  const abs = Math.abs(v);
  const sign = v < 0 ? "-" : "";
  if (abs >= 1e12) return `${sign}${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(1)}K`;
  return `${sign}${abs.toFixed(0)}`;
}
