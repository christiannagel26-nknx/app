import { useEffect, useState } from "react";
import confetti from "canvas-confetti";
import { Trophy } from "@phosphor-icons/react";

export default function LevelUpModal() {
  const [data, setData] = useState(null);

  useEffect(() => {
    const handler = (e) => {
      setData(e.detail);
      confetti({
        particleCount: 140,
        spread: 100,
        origin: { y: 0.5 },
        colors: ["#ffb000", "#ffc541", "#f8fafc"],
      });
      setTimeout(() => setData(null), 4000);
    };
    window.addEventListener("spedition:levelup", handler);
    return () => window.removeEventListener("spedition:levelup", handler);
  }, []);

  if (!data) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={() => setData(null)}
      data-testid="level-up-modal"
    >
      <div className="panel p-8 max-w-md w-full mx-4 text-center" style={{ borderColor: "#ffb000" }}>
        <div className="flex justify-center mb-3">
          <Trophy size={56} weight="fill" color="#ffb000" />
        </div>
        <div className="uc-label">Aufstieg!</div>
        <div
          className="text-5xl font-bold my-2"
          style={{ fontFamily: "Space Grotesk", color: "#ffb000", letterSpacing: "-0.03em" }}
        >
          LEVEL {data.new_level}
        </div>
        <div className="text-slate-400 mb-4">Neue Fahrzeuge und Länder freigeschaltet</div>
        <div className="text-sm text-amber-500">+{data.levels_gained * 2} Gold Bonus</div>
      </div>
    </div>
  );
}
