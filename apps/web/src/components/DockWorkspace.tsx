"use client";

import React, { useEffect, useRef, useState } from "react";
import { DockviewReact, type DockviewApi, type DockviewReadyEvent, type IDockviewPanelProps } from "dockview";
import { ChartPanel } from "@/components/panels/ChartPanel";
import { CommoditiesMacroPanel } from "@/components/panels/CommoditiesMacroPanel";
import { FundamentalsPanel } from "@/components/panels/FundamentalsPanel";
import { OpportunityRadarPanel } from "@/components/panels/OpportunityRadarPanel";
import { OptionsLabPanel } from "@/components/panels/OptionsLabPanel";
import { PortfolioRiskPanel } from "@/components/panels/PortfolioRiskPanel";
import { useTerminalStore, type WorkspacePreset } from "@/store/terminalStore";

function usePanelVisible(props: IDockviewPanelProps): boolean {
  const [visible, setVisible] = useState<boolean>(() => Boolean(props.api.isVisible));
  useEffect(() => {
    setVisible(Boolean(props.api.isVisible));
    const disp = props.api.onDidVisibilityChange((e) => setVisible(Boolean(e.isVisible)));
    return () => disp.dispose();
  }, [props.api]);
  return visible;
}

const CommoditiesPanelHost: React.FunctionComponent<IDockviewPanelProps> = (props) => {
  const isVisible = usePanelVisible(props);
  return <CommoditiesMacroPanel isVisible={isVisible} />;
};

const FundamentalsPanelHost: React.FunctionComponent<IDockviewPanelProps> = (props) => {
  const isVisible = usePanelVisible(props);
  return <FundamentalsPanel isVisible={isVisible} />;
};

const RadarPanelHost: React.FunctionComponent<IDockviewPanelProps> = (props) => {
  const isVisible = usePanelVisible(props);
  return <OpportunityRadarPanel isVisible={isVisible} />;
};

const PANEL_COMPONENTS: Record<string, React.FunctionComponent<IDockviewPanelProps>> = {
  chart: () => <ChartPanel />,
  options: () => <OptionsLabPanel />,
  commodities: CommoditiesPanelHost,
  fundamentals: FundamentalsPanelHost,
  portfolio: () => <PortfolioRiskPanel />,
  radar: RadarPanelHost,
};

function applyPresetLayout(api: DockviewApi, preset: WorkspacePreset) {
  api.clear();

  if (preset === "short") {
    // Top-left: K-Line + GEX overlay | Top-right: Options GEX / 3D IV / Payoff Lab | Bottom: Portfolio Risk + Commodities + Fundamentals tabs
    api.addPanel({
      id: "chart",
      component: "chart",
      title: "📈 精密行情 & GEX 叠加",
    });
    api.addPanel({
      id: "options",
      component: "options",
      title: "🎯 期权 GEX / 3D 曲面 / Payoff",
      position: { referencePanel: "chart", direction: "right" },
    });
    api.addPanel({
      id: "portfolio",
      component: "portfolio",
      title: "🛡️ 持仓风控 & 压力测试",
      position: { referencePanel: "chart", direction: "below" },
    });
    api.addPanel({
      id: "radar",
      component: "radar",
      title: "🔎 AI 雷达选标",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.addPanel({
      id: "commodities",
      component: "commodities",
      title: "🛢️ 大宗期限结构 / COT / 宏观概率",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.addPanel({
      id: "fundamentals",
      component: "fundamentals",
      title: "📑 SEC 溯源 / Reverse-DCF",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.getPanel("radar")?.api.setActive();
    api.getPanel("chart")?.api.setActive();
  } else if (preset === "medium") {
    // Left: Commodities & Macro (Term Structure + COT + Polymarket) | Top-right: Chart | Bottom-right: Options 3D IV & Portfolio
    api.addPanel({
      id: "commodities",
      component: "commodities",
      title: "🛢️ 大宗期限结构 / COT / 宏观概率",
    });
    api.addPanel({
      id: "chart",
      component: "chart",
      title: "📈 精密行情 & GEX 叠加",
      position: { referencePanel: "commodities", direction: "right" },
    });
    api.addPanel({
      id: "options",
      component: "options",
      title: "🎯 期权 GEX / 3D 曲面 / Payoff",
      position: { referencePanel: "chart", direction: "below" },
    });
    api.addPanel({
      id: "portfolio",
      component: "portfolio",
      title: "🛡️ 持仓风控 & 压力测试",
      position: { referencePanel: "options", direction: "within" },
    });
    api.addPanel({
      id: "radar",
      component: "radar",
      title: "🔎 AI 雷达选标",
      position: { referencePanel: "options", direction: "within" },
    });
    api.addPanel({
      id: "fundamentals",
      component: "fundamentals",
      title: "📑 SEC 溯源 / Reverse-DCF",
      position: { referencePanel: "options", direction: "within" },
    });
    api.getPanel("options")?.api.setActive();
    api.getPanel("commodities")?.api.setActive();
  } else {
    // Long-term Deep Research: Left SEC/Reverse-DCF/Thesis | Top-right: Chart | Bottom-right: Portfolio + Options LEAPS + Commodities
    api.addPanel({
      id: "fundamentals",
      component: "fundamentals",
      title: "📑 SEC 溯源 / Reverse-DCF / Thesis",
    });
    api.addPanel({
      id: "chart",
      component: "chart",
      title: "📈 精密行情 & 长周期结构",
      position: { referencePanel: "fundamentals", direction: "right" },
    });
    api.addPanel({
      id: "portfolio",
      component: "portfolio",
      title: "🛡️ 持仓风控 & 压力测试",
      position: { referencePanel: "chart", direction: "below" },
    });
    api.addPanel({
      id: "options",
      component: "options",
      title: "🎯 期权 LEAPS / PMCC 实验室",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.addPanel({
      id: "radar",
      component: "radar",
      title: "🔎 AI 雷达选标",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.addPanel({
      id: "commodities",
      component: "commodities",
      title: "🛢️ 大宗周期 & 宏观锚",
      position: { referencePanel: "portfolio", direction: "within" },
    });
    api.getPanel("portfolio")?.api.setActive();
    api.getPanel("fundamentals")?.api.setActive();
  }
}

export function DockWorkspace() {
  const { activePreset, focusPanelRequest } = useTerminalStore();
  const apiRef = useRef<DockviewApi | null>(null);
  const initializedPresetRef = useRef<WorkspacePreset | null>(null);

  const onReady = (event: DockviewReadyEvent) => {
    apiRef.current = event.api;
    initializedPresetRef.current = activePreset;
    applyPresetLayout(event.api, activePreset);
  };

  useEffect(() => {
    if (apiRef.current && initializedPresetRef.current !== activePreset) {
      initializedPresetRef.current = activePreset;
      applyPresetLayout(apiRef.current, activePreset);
    }
  }, [activePreset]);

  useEffect(() => {
    if (!focusPanelRequest || !apiRef.current) return;
    const panel = apiRef.current.getPanel(focusPanelRequest.panel);
    if (panel) {
      panel.api.setActive();
    }
  }, [focusPanelRequest]);

  return (
    <div className="w-full h-full relative bg-[#06090f]">
      <DockviewReact
        className="dockview-theme-crazybear w-full h-full"
        components={PANEL_COMPONENTS}
        onReady={onReady}
      />
    </div>
  );
}
