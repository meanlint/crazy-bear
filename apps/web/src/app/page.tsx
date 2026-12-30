"use client";

import React, { useEffect, useRef, useState } from "react";
import { CommandPalette } from "@/components/CommandPalette";
import { CopilotDock } from "@/components/copilot/CopilotDock";
import { DockWorkspace } from "@/components/DockWorkspace";
import { ModelRouterModal } from "@/components/modals/ModelRouterModal";
import { SentinelModal } from "@/components/modals/SentinelModal";
import { TopPulseBar } from "@/components/TopPulseBar";
import { useTerminalStore } from "@/store/terminalStore";

export default function CrazyBearTerminalPage() {
  const { colorMode, theme, setTheme, copilotCollapsed, copilotSizeMode, setCopilotSizeMode } = useTerminalStore();
  const [copilotWidth, setCopilotWidth] = useState(420);
  const draggingRef = useRef(false);

  useEffect(() => {
    document.documentElement.setAttribute("data-color-mode", colorMode);
  }, [colorMode]);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("crazybear_theme_v1");
      if (saved === "obsidian" || saved === "midnight" || saved === "daylight" || saved === "paper") {
        setTheme(saved);
        return;
      }
    } catch {
      // ignore storage errors
    }
    setTheme(theme);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      const maxW = Math.floor(window.innerWidth * 0.78);
      const next = Math.min(Math.max(window.innerWidth - e.clientX, 340), maxW);
      setCopilotWidth(next);
      if (copilotSizeMode !== "normal") {
        setCopilotSizeMode("normal");
      }
    };
    const onUp = () => {
      draggingRef.current = false;
      document.body.style.cursor = "";
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [copilotSizeMode, setCopilotSizeMode]);

  const isMaximized = !copilotCollapsed && copilotSizeMode === "maximized";
  const isWide = !copilotCollapsed && copilotSizeMode === "wide";

  return (
    <div className="h-screen w-screen flex flex-col bg-[#06090f] text-[#edf2fa] overflow-hidden">
      {/* Top Global Macro Pulse + Preset + Controls Bar */}
      <TopPulseBar />

      {/* Main Split Area: Left Dockview Terminal + Draggable Sash + Right AI CIO Copilot */}
      <div className="flex-1 min-h-0 w-full flex overflow-hidden relative">
        <main className={`flex-1 min-w-0 h-full overflow-hidden ${isMaximized ? "hidden" : ""}`}>
          <DockWorkspace />
        </main>

        {!copilotCollapsed && (
          <>
            {!isMaximized && (
              <div
                onMouseDown={() => {
                  draggingRef.current = true;
                  document.body.style.cursor = "col-resize";
                }}
                className="w-1.5 shrink-0 bg-slate-900 hover:bg-sky-500/60 transition-colors cursor-col-resize z-20"
                title="左右拖拽调整 AI 副驾驶宽度（最高可拉至 78%）"
              />
            )}
            <div
              style={
                isMaximized
                  ? { width: "100%" }
                  : isWide
                    ? { width: "58%" }
                    : { width: copilotWidth }
              }
              className="shrink-0 h-full overflow-hidden transition-[width] duration-200 ease-out"
            >
              <CopilotDock />
            </div>
          </>
        )}
      </div>

      {/* Global Overlays */}
      <CommandPalette />
      <ModelRouterModal />
      <SentinelModal />
    </div>
  );
}
