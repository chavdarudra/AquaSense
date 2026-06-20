import React, { useState } from 'react';
import { AlertTriangle, CheckCircle, BellOff, Hourglass } from 'lucide-react';

interface AlertItem {
  id: string;
  dma_zone_id: string;
  zone_name: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: string;
  score_at_trigger: number;
  triggered_at: string;
}

interface AlertsPanelProps {
  alerts: AlertItem[];
  onAction: (alertId: string, action: 'acknowledge' | 'snooze' | 'dismiss', note: string) => Promise<void>;
}

export const AlertsPanel: React.FC<AlertsPanelProps> = ({ alerts, onAction }) => {
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(null);
  const [actionType, setActionType] = useState<'acknowledge' | 'snooze' | 'dismiss' | null>(null);
  const [note, setNote] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const getSeverityBadgeClass = (severity: string) => {
    switch (severity) {
      case 'critical': return 'bg-fuchsia-950/60 text-fuchsia-400 border-fuchsia-800 fuchsia-glow';
      case 'high': return 'bg-red-950/60 text-red-400 border-red-800';
      case 'medium': return 'bg-amber-950/60 text-amber-400 border-amber-800';
      default: return 'bg-emerald-950/60 text-emerald-400 border-emerald-800';
    }
  };

  const handleActionClick = (alertId: string, type: 'acknowledge' | 'snooze' | 'dismiss') => {
    setSelectedAlertId(alertId);
    setActionType(type);
    setNote('');
  };

  const handleConfirmAction = async () => {
    if (!selectedAlertId || !actionType || !note.trim()) return;
    setIsSubmitting(true);
    try {
      await onAction(selectedAlertId, actionType, note);
      setSelectedAlertId(null);
      setActionType(null);
      setNote('');
    } catch (err) {
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="glass-card p-6 h-full flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-bold text-slate-100 flex items-center gap-2 font-display">
          <AlertTriangle className="w-5 h-5 text-rose-500 animate-pulse" />
          Active Triage Queue ({alerts.length})
        </h3>
      </div>

      <div className="flex-1 overflow-y-auto space-y-3 pr-1 max-h-[420px]">
        {alerts.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-48 text-slate-500 border border-dashed border-slate-800 rounded-lg">
            <CheckCircle className="w-8 h-8 text-emerald-500 mb-2" />
            <p className="text-sm">No active leak alerts. System normal.</p>
          </div>
        ) : (
          alerts.map((alert) => (
            <div 
              key={alert.id} 
              className={`p-4 rounded-lg bg-slate-900/60 border hover:border-slate-700 transition duration-200 ${
                alert.severity === 'critical' ? 'border-fuchsia-950/80 shadow-md shadow-fuchsia-950/10' : 'border-slate-800'
              }`}
            >
              <div className="flex justify-between items-start mb-2">
                <div>
                  <h4 className="font-bold text-slate-200">{alert.zone_name}</h4>
                  <p className="text-xs text-slate-500">Triggered: {new Date(alert.triggered_at).toLocaleTimeString()}</p>
                </div>
                <span className={`text-[10px] uppercase tracking-wider font-bold px-2 py-0.5 rounded-full border ${getSeverityBadgeClass(alert.severity)}`}>
                  {alert.severity}
                </span>
              </div>

              <div className="flex justify-between items-center mt-3 pt-2 border-t border-slate-800/60">
                <span className="text-xs text-slate-400">Score: <strong className="text-slate-200">{alert.score_at_trigger}%</strong></span>
                
                <div className="flex gap-1">
                  <button 
                    onClick={() => handleActionClick(alert.id, 'acknowledge')}
                    className="text-[10px] font-semibold bg-cyan-950 hover:bg-cyan-900 border border-cyan-800 hover:border-cyan-700 text-cyan-400 px-2 py-1 rounded transition duration-150"
                  >
                    Acknowledge
                  </button>
                  <button 
                    onClick={() => handleActionClick(alert.id, 'snooze')}
                    className="text-[10px] font-semibold bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 px-2 py-1 rounded transition duration-150"
                  >
                    Snooze
                  </button>
                  <button 
                    onClick={() => handleActionClick(alert.id, 'dismiss')}
                    className="text-[10px] font-semibold bg-rose-950/60 hover:bg-rose-900 border border-rose-900 text-rose-400 px-2 py-1 rounded transition duration-150"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Modal Dialog for notes */}
      {selectedAlertId && actionType && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-md w-full p-6 shadow-2xl animate-in fade-in zoom-in-95 duration-150">
            <h4 className="text-base font-bold text-slate-100 capitalize mb-3">
              Confirm Action: {actionType} Alert
            </h4>
            <p className="text-xs text-slate-400 mb-4">
              Please enter an action note. Dismissing an alert requires a mandatory reason.
            </p>
            
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="e.g. Dispatched field repair crew to zone..."
              className="w-full bg-slate-950 border border-slate-800 focus:border-cyan-500 rounded p-2.5 text-sm text-slate-100 placeholder-slate-600 focus:outline-none mb-4"
              rows={3}
            />

            <div className="flex justify-end gap-2 text-xs font-semibold">
              <button 
                onClick={() => { setSelectedAlertId(null); setActionType(null); }}
                className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition duration-150"
              >
                Cancel
              </button>
              <button 
                onClick={handleConfirmAction}
                disabled={isSubmitting || !note.trim()}
                className="px-4 py-2 rounded bg-cyan-600 hover:bg-cyan-500 text-white disabled:opacity-50 transition duration-150"
              >
                {isSubmitting ? 'Processing...' : 'Confirm'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
