import { useEffect, useState } from "react";

export default function App() {
  const [speed, setSpeed] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setSpeed((prev) => {
        if (prev >= 120) return 40;
        return prev + Math.floor(Math.random() * 4);
      });
    }, 800);

    return () => clearInterval(interval);
  }, []);

  const speedColor =
    speed < 60 ? "text-green-400" : speed < 90 ? "text-yellow-400" : "text-red-500";

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-black text-white">
      {/* HEADER */}
      <div className="flex justify-between items-center px-8 py-4 border-b border-slate-700">
        <h1 className="text-xl font-semibold tracking-wide">
          SMART ADAS INFOTAINMENT
        </h1>
        <div className="space-x-6 text-sm">
          <span>Camera: <b className="text-green-400">ON</b></span>
          <span>ADAS: <b className="text-green-400">ACTIVE</b></span>
          <span className="text-green-400 font-semibold">SAFE MODE</span>
        </div>
      </div>

      {/* MAIN GRID */}
      <div className="grid grid-cols-3 gap-6 p-8">
        
        {/* SPEED CARD */}
        <div className="bg-slate-800/60 rounded-2xl p-6 shadow-lg">
          <h2 className="text-sm text-slate-300 mb-3">Vehicle Speed</h2>
          <div className={`text-6xl font-bold ${speedColor}`}>
            {speed}
            <span className="text-xl ml-2">km/h</span>
          </div>
          <p className="text-slate-400 mt-3">
            {speed < 90 ? "Speed within safe limit" : "Reduce Speed"}
          </p>
        </div>

        {/* CAMERA PLACEHOLDER */}
        <div className="col-span-1 bg-black rounded-2xl p-4 shadow-inner border border-slate-700">
          <h2 className="text-sm mb-2">Front Camera</h2>
          <div className="flex items-center justify-center h-56 bg-slate-900 rounded-xl text-slate-500">
            Camera Feed Placeholder
          </div>
        </div>

        {/* ALERTS */}
        <div className="bg-slate-800/60 rounded-2xl p-6 shadow-lg space-y-3">
          <h2 className="text-sm text-slate-300 mb-2">System Alerts</h2>

          <div className="bg-green-700/30 p-3 rounded-lg">
            ✅ Safe Driving
          </div>

          <div className="bg-yellow-600/30 p-3 rounded-lg">
            ⚠ Maintain Distance
          </div>

          <div className="bg-red-700/30 p-3 rounded-lg animate-pulse">
            🚨 Collision Risk
          </div>
        </div>
      </div>
    </div>
  );
}
