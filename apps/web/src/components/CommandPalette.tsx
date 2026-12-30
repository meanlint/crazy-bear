"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Bell,
  Box,
  Calculator,
  Cpu,
  Flame,
  Gauge,
  LayoutGrid,
  Palette,
  Search,
  Swords,
  TrendingUp,
  Zap,
} from "lucide-react";
import { THEMES } from "@/lib/theme";
import { useTerminalStore } from "@/store/terminalStore";

interface PaletteItem {
  id: string;
  group: string;
  title: string;
  subtitle: string;
  icon: React.ReactNode;
  run: () => void;
}

const POPULAR_SYMBOLS = [
  { sym: "NVDA", desc: "英伟达 · AI 算力龙头 / 高 Gamma" },
  { sym: "SPY", desc: "标普 500 ETF · 0DTE GEX 锚" },
  { sym: "QQQ", desc: "纳斯达克 100 ETF" },
  { sym: "TSLA", desc: "特斯拉 · 高波动期权博弈" },
  { sym: "MSFT", desc: "微软 · 长线基本面复利" },
  { sym: "AAPL", desc: "苹果 · 现金流巨兽" },
  { sym: "META", desc: "Meta · AI 广告变现" },
  { sym: "AMZN", desc: "亚马逊 · AWS + 零售" },
  { sym: "GC=F", desc: "COMEX 黄金期货 (期权代理 GLD)" },
  { sym: "CL=F", desc: "WTI 原油期货 (期权代理 USO)" },
  { sym: "SI=F", desc: "COMEX 白银期货 (期权代理 SLV)" },
  { sym: "HG=F", desc: "COMEX 铜期货 (AI 电力周期)" },
  { sym: "NG=F", desc: "Henry Hub 天然气期货" },
  { sym: "BTC-USD", desc: "比特币现货 (期权代理 IBIT)" },
];

export function CommandPalette() {
  const {
    isCommandPaletteOpen,
    setCommandPaletteOpen,
    activeSymbol,
    setActiveSymbol,
    setActivePreset,
    setActiveOptionsTab,
    requestFocusPanel,
    dispatchCopilotPrompt,
    setRouterModalOpen,
    setSentinelModalOpen,
    setTheme,
  } = useTerminalStore();

  const [query, setQuery] = useState("");
  const [selectedIdx, setSelectedIdx] = useState(0);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandPaletteOpen(!isCommandPaletteOpen);
      } else if (e.key === "Escape" && isCommandPaletteOpen) {
        setCommandPaletteOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isCommandPaletteOpen, setCommandPaletteOpen]);

  useEffect(() => {
    if (isCommandPaletteOpen) {
      setQuery("");
      setSelectedIdx(0);
    }
  }, [isCommandPaletteOpen]);

  const items = useMemo<PaletteItem[]>(() => {
    const q = query.trim();
    const qUpper = q.replace(/^\$/, "").toUpperCase();
    const list: PaletteItem[] = [];

    // Direct custom ticker jump if user typed a valid-looking symbol
    if (q && !q.startsWith("/") && /^[A-Z0-9^.=/-]{1,12}$/.test(qUpper)) {
      list.push({
        id: `jump-${qUpper}`,
        group: "直达标的",
        title: `切换全局焦点至 $${qUpper}`,
        subtitle: "同步刷新 K 线、期权 GEX、3D IV 曲面与 SEC 财报",
        icon: <TrendingUp className="w-4 h-4 text-sky-400" />,
        run: () => setActiveSymbol(qUpper),
      });
    }

    const actions: PaletteItem[] = [
      {
        id: "cmd-scan",
        group: "AI 主动选标",
        title: "/scan — 打开 AI 机会雷达（按需求推荐美股/期权/大宗）",
        subtitle: "短线突破 / 超卖反弹 / 期权收租 / 大宗错配 / 长线复利实时扫描",
        icon: <Search className="w-4 h-4 text-sky-400" />,
        run: () => requestFocusPanel("radar"),
      },
      {
        id: "cmd-debate",
        group: "AI 实战指令",
        title: `/debate — 对 ${activeSymbol} 发起旗舰红蓝军辩论`,
        subtitle: "调用 Tier 1 旗舰模型：多头 vs 空头杠精 vs 风控官 + Pre-Mortem",
        icon: <Swords className="w-4 h-4 text-indigo-400" />,
        run: () =>
          dispatchCopilotPrompt(
            `对 ${activeSymbol} 发起旗舰级红蓝军深度辩论，并结合我的持仓给出短/中/长线可执行剧本。`,
            "debate",
            "auto"
          ),
      },
      {
        id: "cmd-gex",
        group: "快捷面板",
        title: `/gex — 打开 ${activeSymbol} 做市商 GEX 雷达`,
        subtitle: "查看 Call Wall、Put Wall、Gamma Flip 与异动大单 UOA",
        icon: <Flame className="w-4 h-4 text-rose-400" />,
        run: () => {
          setActiveOptionsTab("gex");
          requestFocusPanel("options");
        },
      },
      {
        id: "cmd-3d",
        group: "快捷面板",
        title: `/3d — 打开 ${activeSymbol} 3D 隐含波动率曲面`,
        subtitle: "WebGL 360° 交互曲面 + 期限结构 + 25D Skew",
        icon: <Box className="w-4 h-4 text-indigo-400" />,
        run: () => {
          setActiveOptionsTab("surface3d");
          requestFocusPanel("options");
        },
      },
      {
        id: "cmd-payoff",
        group: "快捷面板",
        title: `/payoff — 打开期权多腿盈亏与 IV Crush 实验室`,
        subtitle: "调节 DTE 时间衰减与 IV 冲击滑块并模拟加入持仓",
        icon: <Calculator className="w-4 h-4 text-emerald-400" />,
        run: () => {
          setActiveOptionsTab("payoff");
          requestFocusPanel("options");
        },
      },
      {
        id: "cmd-cot",
        group: "快捷面板",
        title: "/cot — 打开大宗期限结构 / CFTC COT / Polymarket 面板",
        subtitle: "原油/黄金/铜/天然气升贴水、展期收益与基金拥挤度",
        icon: <Gauge className="w-4 h-4 text-amber-400" />,
        run: () => requestFocusPanel("commodities"),
      },
      {
        id: "cmd-stress",
        group: "AI 实战指令",
        title: "/stress — 对我的持仓组合做黑天鹅压力体检",
        subtitle: "评估 Beta-Weighted Delta、Theta、Vega 与对冲腿建议",
        icon: <Zap className="w-4 h-4 text-amber-400" />,
        run: () =>
          dispatchCopilotPrompt(
            "检查我当前持仓组合的实时 Greeks 与黑天鹅压力测试结果，并设计高性价比的对冲策略。",
            "balanced",
            "medium"
          ),
      },
      {
        id: "cmd-briefing",
        group: "哨兵与配置",
        title: "/briefing — 打开哨兵巡检与盘前作战简报",
        subtitle: "Tier 3 哨兵扫描 + 自动升级 Tier 1 旗舰",
        icon: <Bell className="w-4 h-4 text-amber-400" />,
        run: () => setSentinelModalOpen(true),
      },
      {
        id: "cmd-router",
        group: "哨兵与配置",
        title: "/router — 配置三级大模型路由与自有 API Key",
        subtitle: "绑定旗舰重推理 / 高速均衡 / 廉价哨兵模型与 MCP 服务器",
        icon: <Cpu className="w-4 h-4 text-indigo-400" />,
        run: () => setRouterModalOpen(true),
      },
      {
        id: "layout-short",
        group: "作战布局",
        title: "/layout short — 切换【短线微结构】布局",
        subtitle: "K线+GEX叠加 · 期权雷达 · 持仓风控",
        icon: <LayoutGrid className="w-4 h-4 text-sky-400" />,
        run: () => setActivePreset("short"),
      },
      {
        id: "layout-medium",
        group: "作战布局",
        title: "/layout medium — 切换【中线宏观大宗】布局",
        subtitle: "大宗期限结构/COT/Polymarket · K线 · 波动率曲面",
        icon: <LayoutGrid className="w-4 h-4 text-amber-400" />,
        run: () => setActivePreset("medium"),
      },
      {
        id: "layout-long",
        group: "作战布局",
        title: "/layout long — 切换【长线 SEC 深研】布局",
        subtitle: "SEC 财报溯源/Reverse-DCF/Thesis · 长周期 K 线",
        icon: <LayoutGrid className="w-4 h-4 text-indigo-400" />,
        run: () => setActivePreset("long"),
      },
      ...THEMES.map((t) => ({
        id: `theme-${t.id}`,
        group: "外观主题",
        title: `/theme ${t.id} — 切换【${t.label} · ${t.enLabel}】主题`,
        subtitle: t.desc,
        icon: <Palette className="w-4 h-4 text-sky-400" />,
        run: () => setTheme(t.id),
      })),
    ];

    const symbolItems: PaletteItem[] = POPULAR_SYMBOLS.map((s) => ({
      id: `sym-${s.sym}`,
      group: "热门美股 / 大宗标的",
      title: `$${s.sym}`,
      subtitle: s.desc,
      icon: <TrendingUp className="w-4 h-4 text-slate-400" />,
      run: () => setActiveSymbol(s.sym),
    }));

    const combined = [...actions, ...symbolItems];
    if (!q) return combined;

    const ql = q.toLowerCase();
    const filtered = combined.filter(
      (it) => it.title.toLowerCase().includes(ql) || it.subtitle.toLowerCase().includes(ql)
    );
    return [...list, ...filtered];
  }, [
    query,
    activeSymbol,
    setActiveSymbol,
    dispatchCopilotPrompt,
    setActiveOptionsTab,
    requestFocusPanel,
    setSentinelModalOpen,
    setRouterModalOpen,
    setActivePreset,
    setTheme,
  ]);

  if (!isCommandPaletteOpen) return null;

  const execute = (item: PaletteItem) => {
    item.run();
    setCommandPaletteOpen(false);
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-start justify-center pt-[12vh] px-4"
      onClick={() => setCommandPaletteOpen(false)}
    >
      <div
        className="w-full max-w-xl rounded-2xl bg-[#0c111d] border border-slate-700/80 shadow-[0_24px_80px_rgba(0,0,0,0.85)] overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Search Input */}
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-slate-800">
          <Search className="w-4 h-4 text-sky-400 shrink-0" />
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIdx(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelectedIdx((i) => Math.min(i + 1, items.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelectedIdx((i) => Math.max(i - 1, 0));
              } else if (e.key === "Enter" && items[selectedIdx]) {
                e.preventDefault();
                execute(items[selectedIdx]);
              }
            }}
            placeholder="输入美股/期货代码 (如 NVDA, GC=F, CL=F) 或指令 (/debate, /gex, /cot, /router)..."
            className="flex-1 bg-transparent text-[13.5px] text-white placeholder-slate-500 outline-none"
          />
          <kbd className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 text-[10px] font-mono-num text-slate-400">
            ESC
          </kbd>
        </div>

        {/* Results */}
        <div className="max-h-[420px] overflow-y-auto p-2 space-y-0.5">
          {items.map((item, idx) => {
            const active = idx === selectedIdx;
            return (
              <button
                key={item.id}
                onMouseEnter={() => setSelectedIdx(idx)}
                onClick={() => execute(item)}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-left transition-colors cursor-pointer ${
                  active ? "bg-sky-500/15 border border-sky-500/35" : "border border-transparent hover:bg-slate-800/50"
                }`}
              >
                <div className="shrink-0">{item.icon}</div>
                <div className="flex-1 min-w-0">
                  <div className="text-[12.5px] font-semibold text-slate-100 truncate">{item.title}</div>
                  <div className="text-[11px] text-slate-400 truncate">{item.subtitle}</div>
                </div>
                <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-slate-900 text-slate-500 shrink-0">
                  {item.group}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
