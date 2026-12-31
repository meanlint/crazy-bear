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
  showExtendedHours: boolean;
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
  hydratePreferences: () => void;
  setActiveSymbol: (symbol: string) => void;
  setActiveCommodity: (commodity: string) => void;
  toggleColorMode: () => void;
  setTheme: (theme: ThemeId) => void;
  setActivePreset: (preset: WorkspacePreset) => void;
  setShowGexOnChart: (show: boolean) => void;
  setShowExtendedHours: (show: boolean) => void;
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

const STORAGE_KEYS = {
  symbol: "crazybear_symbol_v1",
  commodity: "crazybear_commodity_v1",
  colorMode: "crazybear_color_mode_v1",
  preset: "crazybear_preset_v1",
  theme: "crazybear_theme_v1",
  extendedHours: "crazybear_ext_hours_v1",
} as const;

function safeSetStorage(key: string, value: string) {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(key, value);
  } catch {
    // ignore storage errors
  }
}

function safeGetStorage(key: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export const useTerminalStore = create<TerminalState>((set) => ({
  activeSymbol: "NVDA",
  activeCommodity: "CL",
  colorMode: "cn",
  theme: "obsidian",
  activePreset: "short",
  showGexOnChart: true,
  showExtendedHours: true,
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

  hydratePreferences: () =>
    set((state) => {
      const savedSym = safeGetStorage(STORAGE_KEYS.symbol)?.trim().toUpperCase();
      const savedComm = safeGetStorage(STORAGE_KEYS.commodity)?.trim().toUpperCase();
      const savedColor = safeGetStorage(STORAGE_KEYS.colorMode);
      const savedPreset = safeGetStorage(STORAGE_KEYS.preset);
      const savedTheme = safeGetStorage(STORAGE_KEYS.theme);
      const savedExt = safeGetStorage(STORAGE_KEYS.extendedHours);

      const nextSymbol = savedSym && /^[A-Z0-9.\-^=]{1,16}$/.test(savedSym) ? savedSym : state.activeSymbol;
      const nextCommodity = savedComm && /^[A-Z]{1,6}$/.test(savedComm) ? savedComm : state.activeCommodity;
      const nextColorMode: ColorMode = savedColor === "cn" || savedColor === "us" ? savedColor : state.colorMode;
      const nextPreset: WorkspacePreset =
        savedPreset === "short" || savedPreset === "medium" || savedPreset === "long"
          ? savedPreset
          : state.activePreset;
      const nextTheme: ThemeId =
        savedTheme === "obsidian" || savedTheme === "midnight" || savedTheme === "daylight" || savedTheme === "paper"
          ? savedTheme
          : state.theme;
      const nextShowExtendedHours = savedExt === "false" ? false : true;

      if (typeof document !== "undefined") {
        document.documentElement.setAttribute("data-color-mode", nextColorMode);
        document.documentElement.setAttribute("data-theme", nextTheme);
        const isLight = nextTheme === "daylight" || nextTheme === "paper";
        document.documentElement.classList.toggle("dark", !isLight);
        document.documentElement.classList.toggle("light", isLight);
      }

      return {
        activeSymbol: nextSymbol,
        activeCommodity: nextCommodity,
        colorMode: nextColorMode,
        activePreset: nextPreset,
        theme: nextTheme,
        showExtendedHours: nextShowExtendedHours,
      };
    }),

  setActiveSymbol: (symbol) =>
    set((state) => {
      const sym = symbol.toUpperCase().trim() || "NVDA";
      const mappedComm = COMMODITY_FROM_SYMBOL[sym];
      safeSetStorage(STORAGE_KEYS.symbol, sym);
      if (mappedComm) {
        safeSetStorage(STORAGE_KEYS.commodity, mappedComm);
      }
      return {
        activeSymbol: sym,
        activeCommodity: mappedComm ?? state.activeCommodity,
      };
    }),
  setActiveCommodity: (commodity) =>
    set(() => {
      const comm = commodity.toUpperCase().trim() || "CL";
      safeSetStorage(STORAGE_KEYS.commodity, comm);
      return { activeCommodity: comm };
    }),
  toggleColorMode: () =>
    set((state) => {
      const next: ColorMode = state.colorMode === "cn" ? "us" : "cn";
      if (typeof document !== "undefined") {
        document.documentElement.setAttribute("data-color-mode", next);
      }
      safeSetStorage(STORAGE_KEYS.colorMode, next);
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
      safeSetStorage(STORAGE_KEYS.theme, theme);
      return { theme };
    }),
  setActivePreset: (preset) =>
    set(() => {
      safeSetStorage(STORAGE_KEYS.preset, preset);
      return { activePreset: preset };
    }),
  setShowGexOnChart: (show) => set({ showGexOnChart: show }),
  setShowExtendedHours: (show) =>
    set(() => {
      safeSetStorage(STORAGE_KEYS.extendedHours, show ? "true" : "false");
      return { showExtendedHours: show };
    }),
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
