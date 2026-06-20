import React, { useState, useEffect } from 'react';
import { Droplet, AlertCircle, DollarSign, Activity, FileText, Settings, ShieldAlert, BarChart3 } from 'lucide-react';
import { GISMap } from '../maps/GISMap';
import { AlertsPanel } from '../components/AlertsPanel';
import { LossCalculator } from '../components/LossCalculator';
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';

// Mock Data representing state
const initialZones = [
  { id: 'zone-1', name: 'Sector 12 - North', boundary_geojson: { type: 'Polygon', coordinates: [[[72.5714, 23.0225], [72.5754, 23.0225], [72.5754, 23.0265], [72.5714, 23.0265], [72.5714, 23.0225]]] }, leak_score: 82.5, status: 'active' },
  { id: 'zone-2', name: 'Sector 12 - East', boundary_geojson: { type: 'Polygon', coordinates: [[[72.5754, 23.0225], [72.5794, 23.0225], [72.5794, 23.0265], [72.5754, 23.0265], [72.5754, 23.0225]]] }, leak_score: 45.0, status: 'active' },
  { id: 'zone-3', name: 'Sector 12 - South', boundary_geojson: { type: 'Polygon', coordinates: [[[72.5714, 23.0185], [72.5754, 23.0185], [72.5754, 23.0225], [72.5714, 23.0225], [72.5714, 23.0185]]] }, leak_score: 91.2, status: 'active' },
];

const initialPipes = [
  { id: 'pipe-1', geometry_geojson: { type: 'LineString', coordinates: [[72.5724, 23.0235], [72.5744, 23.0235]] }, material: 'Ductile Iron', diameter_mm: 150 },
  { id: 'pipe-2', geometry_geojson: { type: 'LineString', coordinates: [[72.5764, 23.0215], [72.5784, 23.0215]] }, material: 'PVC', diameter_mm: 100 }
];

const initialSensors = [
  { id: 'sensor-1', device_id: 'ACU-00123', sensor_type: 'acoustic', location_geojson: { type: 'Point', coordinates: [72.5734, 23.0245] }, status: 'active' },
  { id: 'sensor-2', device_id: 'PR-99882', sensor_type: 'pressure', location_geojson: { type: 'Point', coordinates: [72.5774, 23.0205] }, status: 'active' }
];

const initialAlerts = [
  { id: 'alert-1', dma_zone_id: 'zone-3', zone_name: 'Sector 12 - South', severity: 'critical' as const, status: 'open', score_at_trigger: 91.2, triggered_at: new Date().toISOString() },
  { id: 'alert-2', dma_zone_id: 'zone-1', zone_name: 'Sector 12 - North', severity: 'high' as const, status: 'open', score_at_trigger: 82.5, triggered_at: new Date().toISOString() }
];

const historyData = [
  { date: 'Jun 10', loss_m3: 120 },
  { date: 'Jun 11', loss_m3: 145 },
  { date: 'Jun 12', loss_m3: 130 },
  { date: 'Jun 13', loss_m3: 185 },
  { date: 'Jun 14', loss_m3: 210 },
  { date: 'Jun 15', loss_m3: 200 },
  { date: 'Jun 16', loss_m3: 220 },
  { date: 'Jun 17', loss_m3: 195 },
  { date: 'Jun 18', loss_m3: 180 },
  { date: 'Jun 19', loss_m3: 245 },
  { date: 'Jun 20', loss_m3: 225 },
];

export const Dashboard: React.FC = () => {
  const [alerts, setAlerts] = useState(initialAlerts);
  const [selectedZone, setSelectedZone] = useState<string | null>(null);

  const handleAlertAction = async (alertId: string, action: string, note: string) => {
    // In production, triggers API request
    console.log(`Alert Action: ${action} on alert ${alertId} with note: ${note}`);
    setAlerts(prev => prev.filter(a => a.id !== alertId));
  };

  const selectedZoneDetails = initialZones.find(z => z.id === selectedZone);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      {/* Sidebar Navigation */}
      <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col justify-between p-6">
        <div className="space-y-8">
          <div className="flex items-center gap-2.5">
            <Droplet className="w-8 h-8 text-cyan-400 cyan-glow" />
            <h1 className="text-xl font-extrabold tracking-tight bg-gradient-to-r from-cyan-400 to-indigo-500 bg-clip-text text-transparent font-display">
              AquaSense
            </h1>
          </div>

          <nav className="space-y-1">
            <a href="#" className="flex items-center gap-3 px-4 py-2.5 rounded-lg bg-cyan-950/60 border border-cyan-900/60 text-cyan-400 font-semibold transition duration-150">
              <Activity className="w-4.5 h-4.5" /> Operations GIS
            </a>
            <a href="#" className="flex items-center gap-3 px-4 py-2.5 rounded-lg text-slate-400 hover:bg-slate-850 hover:text-slate-200 transition duration-150">
              <BarChart3 className="w-4.5 h-4.5" /> Analytics Trends
            </a>
            <a href="#" className="flex items-center gap-3 px-4 py-2.5 rounded-lg text-slate-400 hover:bg-slate-850 hover:text-slate-200 transition duration-150">
              <FileText className="w-4.5 h-4.5" /> Export Reports
            </a>
            <a href="#" className="flex items-center gap-3 px-4 py-2.5 rounded-lg text-slate-400 hover:bg-slate-850 hover:text-slate-200 transition duration-150">
              <Settings className="w-4.5 h-4.5" /> Platform Config
            </a>
          </nav>
        </div>

        <div className="p-4 bg-slate-950/40 border border-slate-800/80 rounded-lg flex items-center gap-3">
          <div className="w-9 h-9 rounded-full bg-cyan-950 border border-cyan-800 flex items-center justify-center font-bold text-cyan-400 text-xs">
            OP
          </div>
          <div>
            <p className="text-xs font-bold text-slate-200">Municipal Operator</p>
            <p className="text-[10px] text-slate-500">Ahmedabad Corp</p>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 p-8 overflow-y-auto space-y-6">
        <header className="flex justify-between items-center">
          <div>
            <h2 className="text-2xl font-bold font-display text-slate-100">GIS Operations Room</h2>
            <p className="text-sm text-slate-400">Real-time water leakage audit and sensor monitoring node</p>
          </div>
          <div className="flex gap-2">
            <span className="text-xs bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-slate-300 font-semibold flex items-center gap-1.5">
              <span className="w-2 h-2 bg-emerald-500 rounded-full animate-ping"></span> Live Pub/Sub Active
            </span>
          </div>
        </header>

        {/* Aggregated Counters Grid */}
        <section className="grid grid-cols-4 gap-4">
          <div className="glass-card p-4 hover-scale cursor-pointer">
            <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1">DMA Zone Status</p>
            <p className="text-2xl font-bold font-display text-slate-100">3 / 3 <span className="text-xs text-slate-400 font-normal">Active</span></p>
          </div>
          <div className="glass-card p-4 hover-scale cursor-pointer border-rose-950/40">
            <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1">Triage Incidents</p>
            <p className="text-2xl font-bold font-display text-rose-400">{alerts.length} <span className="text-xs text-slate-500 font-normal">Unresolved</span></p>
          </div>
          <div className="glass-card p-4 hover-scale cursor-pointer">
            <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1">Water Loss (30d)</p>
            <p className="text-2xl font-bold font-display text-slate-100">2,640 <span className="text-xs text-slate-400 font-normal">m³</span></p>
          </div>
          <div className="glass-card p-4 hover-scale cursor-pointer border-cyan-950/40">
            <p className="text-[10px] text-slate-500 uppercase tracking-wider font-bold mb-1">Recovered Cost</p>
            <p className="text-2xl font-bold font-display text-cyan-400">$3,960</p>
          </div>
        </section>

        {/* Core Workspace GIS and Triage Panels */}
        <section className="grid grid-cols-3 gap-6">
          <div className="col-span-2 space-y-6">
            {/* GIS Map */}
            <GISMap 
              zones={initialZones} 
              pipes={initialPipes} 
              sensors={initialSensors} 
              onSelectZone={setSelectedZone} 
            />

            {/* Aggregated NRW Trend Chart */}
            <div className="glass-card p-6">
              <h3 className="text-lg font-bold text-slate-100 mb-4 font-display flex items-center gap-2">
                <BarChart3 className="w-5 h-5 text-cyan-400" />
                Aggregated Non-Revenue Water Loss Trend (Daily)
              </h3>
              <div className="w-full h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={historyData}>
                    <defs>
                      <linearGradient id="colorLoss" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.3}/>
                        <stop offset="95%" stopColor="#06b6d4" stopOpacity={0}/>
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
                    <YAxis stroke="#64748b" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                    <Area type="monotone" dataKey="loss_m3" stroke="#06b6d4" fillOpacity={1} fill="url(#colorLoss)" strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Sidebar Panels (Alerts Queue & Loss Calculator) */}
          <div className="col-span-1 space-y-6 flex flex-col justify-between">
            <AlertsPanel 
              alerts={alerts} 
              onAction={handleAlertAction} 
            />
            
            <LossCalculator />
          </div>
        </section>
      </main>
    </div>
  );
};
