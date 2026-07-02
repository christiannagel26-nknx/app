import { useEffect, useState } from "react";
import { useGame } from "@/context/GameContext";
import { motion, AnimatePresence } from "framer-motion";

export default function WorldPhaseBanner() {
  const { state } = useGame();
  const phase = state?.world_phase;
  const [remaining, setRemaining] = useState(0);

  useEffect(() => {
    if (!phase) return;
    const tick = () => {
      const rem = Math.max(0, Math.floor(phase.ends_at - Date.now() / 1000));
      setRemaining(rem);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [phase]);

  if (!phase) return null;

  const mm = Math.floor(remaining / 60);
  const ss = String(remaining % 60).padStart(2, "0");

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={phase.id}
        initial={{ opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0 }}
        className="flex items-center gap-2 px-3 py-1 rounded-sm"
        style={{
          background: `${phase.color}18`,
          border: `1px solid ${phase.color}55`,
        }}
        data-testid="world-phase-banner"
      >
        <div
          className="w-2 h-2 rounded-full animate-pulse"
          style={{ background: phase.color, boxShadow: `0 0 8px ${phase.color}` }}
        />
        <div className="text-xs">
          <div className="uc-label" style={{ color: phase.color, letterSpacing: "0.15em" }}>
            Weltlage
          </div>
          <div className="font-bold" style={{ fontFamily: "Space Grotesk", color: phase.color }}>
            {phase.name}
          </div>
        </div>
        <div className="text-xs text-slate-400 border-l border-slate-700 pl-2 ml-1 hidden md:block">
          {phase.desc}
        </div>
        <div className="text-xs text-slate-500 ml-2 tabular-nums">
          {mm}:{ss}
        </div>
      </motion.div>
    </AnimatePresence>
  );
}
