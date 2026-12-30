import { create } from "zustand";
import type { ThemeId } from "@/lib/theme";

export type ColorMode = "cn" | "us"; // cn = 红涨绿跌 (default), us = 绿涨红跌
export type WorkspacePreset = "short" | "medium" | "long";
export type CopilotMode = "flagship" | "balanced" | "debate" | "sentinel";
export type HorizonMode = "auto" | "short" | "medium" | "long";
export type CopilotSizeMode = "normal" | "wide" | "maximized";
export type { ThemeId };

export interface OptionLeg {
  type: "call" | "put";
  side: "long" | "short";
  strike: number;
  dte: number;
  iv: number;
  qty: number;
  premium?: number;
}

export interface GexLevelsOverlay {
  symbol: string;
  call_wall: number;
  put_wall: number;
  gamma_flip: number;
  max_pain: number;
}

export interface PendingCopilotPrompt {
  id: number;
  prompt: string;
  mode?: CopilotMode;
  horizon?: HorizonMode;
}

interface TerminalState {
  activeSymbol: string;
  activeCommodity: string;
  colorMode: ColorMode;
  theme: ThemeId;
  activePreset: WorkspacePreset;
  showGexOnChart: boolean;
  gexLevels: GexLevelsOverlay | null;

  // Bidirectional AI <-> UI state
  syncedOptionLegs: OptionLeg[] | null;
  activeOptionsTab: "gex" | "surface3d" | "payoff";
  focusPanelRequest: { id: number; panel: string } | null;
  pendingPrompt: PendingCopilotPrompt | null;

  // Portfolio live HUD
  portfolioTotals: {
    market_value_usd: number;
    unrealized_pnl_usd: number;
    beta_weighted_spy_delta: number;
    daily_theta_usd: number;
    net_vega_usd: number;
  } | null;
  portfolioVersion: number;

  // Modals & UI drawers
  isCommandPaletteOpen: boolean;
  isRouterModalOpen: boolean;
  isSentinelModalOpen: boolean;
  copilotCollapsed: boolean;
  copilotSizeMode: CopilotSizeMode;
  unreadAlertsCount: number;

  // Actions
  setActiveSymbol: (symbol: string) => void;
  setActiveCommodity: (commodity: string) => void;
  toggleColorMode: () => void;
  setTheme: (theme: ThemeId) => void;
  setActivePreset: (preset: WorkspacePreset) => void;
  setShowGexOnChart: (show: boolean) => void;
  setGexLevels: (levels: GexLevelsOverlay | null) => void;
  setSyncedOptionLegs: (legs: OptionLeg[] | null) => void;
  setActiveOptionsTab: (tab: "gex" | "surface3d" | "payoff") => void;
  requestFocusPanel: (panel: string) => void;
  dispatchCopilotPrompt: (prompt: string, mode?: CopilotMode, horizon?: HorizonMode) => void;
  clearPendingPrompt: () => void;
  setPortfolioTotals: (totals: TerminalState["portfolioTotals"]) => void;
  bumpPortfolioVersion: () => void;
  setCommandPaletteOpen: (open: boolean) => void;
  setRouterModalOpen: (open: boolean) => void;
  setSentinelModalOpen: (open: boolean) => void;
  setCopilotCollapsed: (collapsed: boolean) => void;
  setCopilotSizeMode: (sizeMode: CopilotSizeMode) => void;
  setUnreadAlertsCount: (n: number) => void;
}

const COMMODITY_FROM_SYMBOL: Record<string, string> = {
  "CL=F": "CL",
  USO: "CL",
  "GC=F": "GC",
  GLD: "GC",
  "SI=F": "SI",
  SLV: "SI",
  "HG=F": "HG",
  COPX: "HG",
  "NG=F": "NG",
  UNG: "NG",
};

export const useTerminalStore = create<TerminalState>((set) => ({
  activeSymbol: "NVDA",
  activeCommodity: "CL",
  colorMode: "cn",
  theme: "obsidian",
  activePreset: "short",
  showGexOnChart: true,
  gexLevels: null,

  syncedOptionLegs: null,
  activeOptionsTab: "gex",
  focusPanelRequest: null,
  pendingPrompt: null,

  portfolioTotals: null,
  portfolioVersion: 0,

  isCommandPaletteOpen: false,
  isRouterModalOpen: false,
  isSentinelModalOpen: false,
  copilotCollapsed: false,
  copilotSizeMode: "normal",
  unreadAlertsCount: 0,

  setActiveSymbol: (symbol) =>
    set((state) => {
      const sym = symbol.toUpperCase().trim() || "NVDA";
      const mappedComm = COMMODITY_FROM_SYMBOL[sym];
      return {
        activeSymbol: sym,
        activeCommodity: mappedComm ?? state.activeCommodity,
      };
    }),
  setActiveCommodity: (commodity) => set({ activeCommodity: commodity.toUpperCase() }),
  toggleColorMode: () =>
    set((state) => {
      const next: ColorMode = state.colorMode === "cn" ? "us" : "cn";
      if (typeof document !== "undefined") {
        document.documentElement.setAttribute("data-color-mode", next);
      }
      return { colorMode: next };
    }),
  setTheme: (theme) =>
    set(() => {
      if (typeof document !== "undefined") {
        document.documentElement.setAttribute("data-theme", theme);
        const isLight = theme === "daylight" || theme === "paper";
        document.documentElement.classList.toggle("dark", !isLight);
        document.documentElement.classList.toggle("light", isLight);
      }
      if (typeof window !== "undefined") {
        try {
          localStorage.setItem("crazybear_theme_v1", theme);
        } catch {
          // ignore storage errors
        }
      }
      return { theme };
    }),
  setActivePreset: (preset) => set({ activePreset: preset }),
  setShowGexOnChart: (show) => set({ showGexOnChart: show }),
  setGexLevels: (levels) => set({ gexLevels: levels }),
  setSyncedOptionLegs: (legs) => set({ syncedOptionLegs: legs }),
  setActiveOptionsTab: (tab) => set({ activeOptionsTab: tab }),
  requestFocusPanel: (panel) => set({ focusPanelRequest: { id: Date.now(), panel } }),
  dispatchCopilotPrompt: (prompt, mode, horizon) =>
    set({
      copilotCollapsed: false,
      pendingPrompt: { id: Date.now(), prompt, mode, horizon },
    }),
  clearPendingPrompt: () => set({ pendingPrompt: null }),
  setPortfolioTotals: (totals) => set({ portfolioTotals: totals }),
  bumpPortfolioVersion: () => set((s) => ({ portfolioVersion: s.portfolioVersion + 1 })),
  setCommandPaletteOpen: (open) => set({ isCommandPaletteOpen: open }),
  setRouterModalOpen: (open) => set({ isRouterModalOpen: open }),
  setSentinelModalOpen: (open) => set({ isSentinelModalOpen: open }),
  setCopilotCollapsed: (collapsed) => set({ copilotCollapsed: collapsed }),
  setCopilotSizeMode: (copilotSizeMode) => set({ copilotSizeMode, copilotCollapsed: false }),
  setUnreadAlertsCount: (n) => set({ unreadAlertsCount: n }),
}));
