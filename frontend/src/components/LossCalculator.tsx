import React, { useState } from 'react';
import { Droplet, DollarSign, Clock } from 'lucide-react';

export const LossCalculator: React.FC = () => {
  const [leakRate, setLeakRate] = useState<number>(5.0); // flow rate in L/s
  const [durationDays, setDurationDays] = useState<number>(7); // leak duration in days
  const [waterPrice, setWaterPrice] = useState<number>(1.50); // municipal water cost per m3

  // Conversion: L/s * 3.6 = m3/h
  const flowRateM3H = leakRate * 3.6;
  const totalVolumeLostM3 = flowRateM3H * 24 * durationDays;
  const totalFinancialCost = totalVolumeLostM3 * waterPrice;

  return (
    <div className="glass-card p-6 h-full flex flex-col justify-between">
      <div>
        <h3 className="text-lg font-bold text-slate-100 flex items-center gap-2 mb-4 font-display">
          <Droplet className="w-5 h-5 text-cyan-500" />
          Interactive NRW Loss Calculator
        </h3>
        
        <div className="space-y-4">
          {/* Slider 1: Leak Rate */}
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span className="text-slate-400">Leak Flow Rate:</span>
              <span className="text-cyan-400 font-bold">{leakRate} L/s ({flowRateM3H.toFixed(1)} m³/h)</span>
            </div>
            <input 
              type="range" 
              min="0.5" 
              max="50" 
              step="0.5"
              value={leakRate} 
              onChange={(e) => setLeakRate(parseFloat(e.target.value))}
              className="w-full h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-cyan-500 focus:outline-none"
            />
          </div>

          {/* Slider 2: Duration */}
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span className="text-slate-400">Detection Delay:</span>
              <span className="text-cyan-400 font-bold">{durationDays} days</span>
            </div>
            <input 
              type="range" 
              min="1" 
              max="90" 
              step="1"
              value={durationDays} 
              onChange={(e) => setDurationDays(parseInt(e.target.value))}
              className="w-full h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-cyan-500 focus:outline-none"
            />
          </div>

          {/* Slider 3: Water cost */}
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span className="text-slate-400">Water Rate Cost:</span>
              <span className="text-cyan-400 font-bold">${waterPrice.toFixed(2)} per m³</span>
            </div>
            <input 
              type="range" 
              min="0.50" 
              max="5.00" 
              step="0.10"
              value={waterPrice} 
              onChange={(e) => setWaterPrice(parseFloat(e.target.value))}
              className="w-full h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-cyan-500 focus:outline-none"
            />
          </div>
        </div>
      </div>

      {/* Result Metrics */}
      <div className="mt-6 pt-4 border-t border-slate-800 flex gap-4">
        {/* Metric 1: Total Volume */}
        <div className="flex-1 p-3 bg-slate-950/50 rounded-lg border border-slate-800/80">
          <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-slate-500" /> Total Waste
          </p>
          <p className="text-xl font-bold text-slate-100 font-display">
            {totalVolumeLostM3.toLocaleString(undefined, { maximumFractionDigits: 0 })} <span className="text-xs text-slate-400 font-normal">m³</span>
          </p>
        </div>

        {/* Metric 2: Financial Impact */}
        <div className="flex-1 p-3 bg-slate-950/50 rounded-lg border border-slate-800/80">
          <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1 flex items-center gap-1">
            <DollarSign className="w-3.5 h-3.5 text-cyan-500" /> Revenue Loss
          </p>
          <p className="text-xl font-bold text-cyan-400 font-display">
            ${totalFinancialCost.toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </p>
        </div>
      </div>
    </div>
  );
};
