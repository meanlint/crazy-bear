export const ENGINE_BASE = "/api/engine";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${ENGINE_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`API ${res.status}: ${txt.slice(0, 200)}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getMacroPulse: () => apiFetch<{ items: any[] }>("/market/macro-pulse"),
  getScreenerOpportunities: (params: {
    lens?: string;
    asset_filter?: string;
    sector_keyword?: string;
    limit?: number;
    enrich_options?: boolean;
  }) => {
    const q = new URLSearchParams();
    if (params.lens) q.set("lens", params.lens);
    if (params.asset_filter) q.set("asset_filter", params.asset_filter);
    if (params.sector_keyword) q.set("sector_keyword", params.sector_keyword);
    if (params.limit) q.set("limit", String(params.limit));
    if (params.enrich_options) q.set("enrich_options", "true");
    return apiFetch<any>(`/screener/opportunities?${q.toString()}`);
  },
  getCandles: (symbol: string, timeframe = "1D", includePrepost = true) =>
    apiFetch<any>(
      `/market/candles/${encodeURIComponent(symbol)}?timeframe=${timeframe}&include_prepost=${
        includePrepost ? "true" : "false"
      }`
    ),
  getNews: (symbol: string) => apiFetch<{ symbol: string; items: any[] }>(`/market/news/${encodeURIComponent(symbol)}`),

  getOptionsIntel: (symbol: string) => apiFetch<any>(`/options/intel/${encodeURIComponent(symbol)}`),
  simulateStrategy: (payload: {
    spot: number;
    legs: any[];
    dte_elapsed?: number;
    iv_shift_pct?: number;
    spot_range_pct?: number;
  }) =>
    apiFetch<any>("/options/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getCommoditiesDashboard: (commodity = "CL") =>
    apiFetch<any>(`/commodities/dashboard?commodity=${encodeURIComponent(commodity)}`),
  getPredictionMarkets: (query = "", limit = 10) =>
    apiFetch<any>(`/prediction-markets?query=${encodeURIComponent(query)}&limit=${limit}`),

  getFundamentals: (symbol: string, waccPct = 9.5, termGrowthPct = 3.0) =>
    apiFetch<any>(
      `/fundamentals/${encodeURIComponent(symbol)}?wacc_pct=${waccPct}&terminal_growth_pct=${termGrowthPct}`
    ),
  createThesis: (payload: any) => apiFetch<any>("/theses", { method: "POST", body: JSON.stringify(payload) }),
  deleteThesis: (id: number) => apiFetch<any>(`/theses/${id}`, { method: "DELETE" }),

  getPortfolio: () => apiFetch<any>("/portfolio"),
  addPosition: (payload: any) =>
    apiFetch<any>("/portfolio/positions", { method: "POST", body: JSON.stringify(payload) }),
  deletePosition: (id: number) => apiFetch<any>(`/portfolio/positions/${id}`, { method: "DELETE" }),
  clearSamplePositions: () => apiFetch<any>("/portfolio/clear-samples", { method: "POST" }),

  getRouterSettings: () => apiFetch<any>("/settings/router"),
  updateRouterSettings: (payload: any) =>
    apiFetch<any>("/settings/router", { method: "PUT", body: JSON.stringify(payload) }),
  testModelTier: (payload: any) =>
    apiFetch<any>("/settings/router/test", { method: "POST", body: JSON.stringify(payload) }),
  updateDataKeys: (payload: Record<string, string>) =>
    apiFetch<any>("/settings/data-keys", { method: "PUT", body: JSON.stringify(payload) }),
  updateMcpServers: (servers: any[]) =>
    apiFetch<any>("/settings/mcp-servers", { method: "PUT", body: JSON.stringify(servers) }),
  updateWatchlist: (watchlist: any[]) =>
    apiFetch<any>("/settings/watchlist", { method: "PUT", body: JSON.stringify(watchlist) }),

  getSentinelAlerts: () => apiFetch<any>("/sentinel/alerts"),
  runSentinelScan: () => apiFetch<any>("/sentinel/scan", { method: "POST" }),
  generateMorningBriefing: () => apiFetch<any>("/sentinel/morning-briefing", { method: "POST" }),
};

export interface StreamCallbacks {
  onStatus?: (data: any) => void;
  onPlan?: (data: any) => void;
  onReasoning?: (delta: string) => void;
  onUiAction?: (data: any) => void;
  onGenUi?: (data: any) => void;
  onToken?: (delta: string) => void;
  onUsage?: (data: any) => void;
  onDone?: (data: any) => void;
  onError?: (err: string) => void;
}

function getDirectSseUrl(): string {
  if (typeof window !== "undefined") {
    return `${window.location.protocol}//${window.location.hostname}:8765/api/copilot/stream`;
  }
  return `${ENGINE_BASE}/copilot/stream`;
}

export async function streamCopilot(
  payload: {
    message: string;
    history: { role: string; content: string }[];
    active_symbol: string;
    ui_context: Record<string, any>;
    mode: string;
    horizon: string;
  },
  cb: StreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  // Connect directly to local FastAPI engine for SSE so heavy reasoning models never hit Next.js rewrite timeout
  const res = await fetch(getDirectSseUrl(), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  if (!res.ok || !res.body) {
    cb.onError?.(`连接引擎失败 (${res.status})`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      if (!block.trim()) continue;
      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (!dataLines.length) continue;
      try {
        const parsed = JSON.parse(dataLines.join("\n"));
        if (eventName === "status") cb.onStatus?.(parsed);
        else if (eventName === "plan") cb.onPlan?.(parsed);
        else if (eventName === "reasoning") cb.onReasoning?.(parsed.delta || "");
        else if (eventName === "ui_action") cb.onUiAction?.(parsed);
        else if (eventName === "gen_ui") cb.onGenUi?.(parsed);
        else if (eventName === "token") cb.onToken?.(parsed.delta || "");
        else if (eventName === "usage") cb.onUsage?.(parsed);
        else if (eventName === "done") cb.onDone?.(parsed);
      } catch {
        // ignore partial chunk
      }
    }
  }
}
