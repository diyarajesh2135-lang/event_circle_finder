import { Card } from './ui/Card';
import { Loading, ErrorState, EmptyState } from './ui/States';
import { Terminal, Workflow, Database, Network, Zap, FileText } from 'lucide-react';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';

const SOURCE_COLOR = {
  NEO4J: 'text-blue-400',
  REDIS: 'text-red-400',
  DOCDB: 'text-purple-400',
  POSTGRES: 'text-green-400',
};

const BACKEND_LABEL = {
  relational: ['Relational', Database],
  documents: ['Documents', FileText],
  graph: ['Graph', Network],
  cache: ['Trending cache', Zap],
};

export function IntelligenceHub() {
  const { version } = useApp();
  const { data, error, loading, reload } = useAsync((signal) => api('/stats', { signal }), [version]);

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h2 className="text-3xl font-display font-medium tracking-tight text-white flex items-center gap-3">
          <Workflow className="w-8 h-8 text-gold" /> Intelligence Hub
        </h2>
        <p className="text-sm text-white/50 max-w-2xl mt-2">
          Live numbers and an activity log read straight from the data stores behind EventCircle.
        </p>
      </div>

      {loading && !data && <Loading />}
      {error && <ErrorState error={error} onRetry={reload} />}

      {data && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              ['Members', data.users],
              ['Events', data.events],
              ['Connections', data.connections],
              ['Distinct tags', data.tags],
            ].map(([label, value]) => (
              <Card key={label} hover={false} className="p-5">
                <p className="text-3xl font-display text-white">{value}</p>
                <p className="text-[10px] uppercase tracking-widest text-white/40 mt-1">{label}</p>
              </Card>
            ))}
          </div>

          <Card hover={false} className="p-5">
            <h3 className="text-sm font-medium text-white/60 mb-3">Active backends</h3>
            <ul className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {Object.entries(data.backends).map(([key, value]) => {
                const [label, Icon] = BACKEND_LABEL[key] || [key, Database];
                return (
                  <li key={key} className="flex items-center gap-3 rounded-lg bg-black/30 border border-white/5 p-3">
                    <Icon className="w-4 h-4 text-gold" />
                    <div>
                      <p className="text-xs text-white/40">{label}</p>
                      <p className="text-sm text-white">{value}</p>
                    </div>
                  </li>
                );
              })}
            </ul>
          </Card>

          <Card hover={false} className="p-0 bg-[#060608] overflow-hidden">
            <div className="h-10 border-b border-white/5 flex items-center px-4 gap-2">
              <Terminal className="w-4 h-4 text-white/40" />
              <span className="text-xs font-mono text-white/40 uppercase tracking-widest">Activity log</span>
            </div>
            <div className="p-4 max-h-80 overflow-y-auto space-y-2 font-mono text-[11px] leading-relaxed">
              {data.activity.length === 0 ? (
                <EmptyState title="No activity yet" hint="Sign up, host an event or RSVP and it will appear here." />
              ) : (
                data.activity.map((a) => (
                  <div key={a.id} className="flex gap-3">
                    <span className="text-white/30 shrink-0">{new Date(a.created_at).toLocaleTimeString([], { hour12: false })}</span>
                    <span className={`shrink-0 font-bold ${SOURCE_COLOR[a.source] || 'text-white/60'}`}>[{a.source}]</span>
                    <span className="text-white/80">{a.message}</span>
                  </div>
                ))
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
