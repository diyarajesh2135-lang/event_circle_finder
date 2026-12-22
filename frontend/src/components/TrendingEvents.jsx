import { useState } from 'react';
import { motion } from 'framer-motion';
import { Card } from './ui/Card';
import { Loading, ErrorState, EmptyState } from './ui/States';
import { MapPin, Users, Flame, Search } from 'lucide-react';
import { EventModal } from './EventModal';
import { StatusBadge } from './StatusBadge';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';
import { formatDate } from '../utils/format';
import { useDebounced } from '../utils/useDebounced';

const GRADIENTS = [
  'from-gold/30 to-navy-light',
  'from-navy-light to-gold-dark/40',
  'from-gold-dark/40 to-navy',
  'from-navy to-gold/20',
];

export function TrendingEvents({ onNeedLogin }) {
  const { version } = useApp();
  const [query, setQuery] = useState('');
  const debounced = useDebounced(query.trim(), 250);
  const [selectedId, setSelectedId] = useState(null);

  const { data: events, error, loading, reload } = useAsync(
    (signal) =>
      debounced
        ? api(`/events?q=${encodeURIComponent(debounced)}`, { signal })
        : api('/events/trending?limit=12', { signal }),
    [debounced, version],
  );
  const selected = events?.find((e) => e.id === selectedId) || null;

  return (
    <section id="events" className="py-14 relative">
      <div className="max-w-6xl mx-auto">
        <div className="mb-8 flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Flame className="w-5 h-5 text-gold" />
              <h2 className="text-2xl font-display font-medium tracking-tight">
                {debounced ? 'Search results' : 'Trending events'}
              </h2>
            </div>
            <p className="text-sm text-white/50 max-w-md">Ranked by recent RSVPs, then by total attendance.</p>
          </div>
          <div className="relative w-full md:w-72">
            <Search className="w-4 h-4 text-white/30 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              aria-label="Search events"
              placeholder="Search by title or city"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="glass-input text-sm pl-9"
            />
          </div>
        </div>

        {loading && !events && <Loading label="Loading events…" />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {events && events.length === 0 && (
          <EmptyState
            title={debounced ? `No events match “${debounced}”` : 'No events yet'}
            hint={debounced ? 'Try a different title or city.' : 'Host the first one from the Host Event tab.'}
          />
        )}

        {events && events.length > 0 && (
          <motion.div layout className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {events.map((evt, i) => (
              <Card
                key={evt.id}
                role="button"
                tabIndex={0}
                onClick={() => setSelectedId(evt.id)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), setSelectedId(evt.id))}
                className="flex flex-col"
              >
                <div className={`h-28 bg-gradient-to-br ${GRADIENTS[i % GRADIENTS.length]} flex items-end justify-between p-4`}>
                  <span className="text-xs text-white/80 bg-black/40 rounded px-2 py-1">{formatDate(evt.date)}</span>
                  {evt.my_status && <StatusBadge status={evt.my_status} />}
                  {evt.is_host && <span className="text-[11px] px-2 py-0.5 rounded border border-gold/40 text-gold bg-black/40">Hosting</span>}
                </div>
                <div className="p-5 flex flex-col gap-3 flex-1">
                  <h3 className="font-display text-lg font-medium text-white leading-snug">{evt.title}</h3>
                  <div className="flex items-center gap-4 text-xs text-white/50">
                    <span className="flex items-center gap-1.5"><MapPin className="w-3.5 h-3.5 text-gold" />{evt.location}</span>
                    <span className="flex items-center gap-1.5"><Users className="w-3.5 h-3.5" />{evt.attendees}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 mt-auto">
                    {evt.tags.slice(0, 3).map((t) => (
                      <span key={t} className="text-[11px] px-2 py-0.5 rounded bg-white/[0.04] border border-white/5 text-white/60">{t}</span>
                    ))}
                  </div>
                </div>
              </Card>
            ))}
          </motion.div>
        )}
      </div>
      {selected && <EventModal key={selected.id} event={selected} onClose={() => setSelectedId(null)} onNeedLogin={onNeedLogin} />}
    </section>
  );
}
