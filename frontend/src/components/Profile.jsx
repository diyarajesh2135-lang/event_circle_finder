import { Card } from './ui/Card';
import { Button } from './ui/Button';
import { Loading, ErrorState, EmptyState } from './ui/States';
import { Sparkles, MapPin, Calendar } from 'lucide-react';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';
import { formatDate } from '../utils/format';

function EventList({ events, empty }) {
  if (!events.length) return <EmptyState title={empty.title} hint={empty.hint} />;
  return (
    <ul className="divide-y divide-white/5">
      {events.map((e) => (
        <li key={e.id} className="py-3 flex items-center justify-between gap-4">
          <div>
            <p className="text-sm text-white">{e.title}</p>
            <p className="text-xs text-white/40 flex items-center gap-3 mt-0.5">
              <span className="flex items-center gap-1"><MapPin className="w-3 h-3" />{e.location}</span>
              <span className="flex items-center gap-1"><Calendar className="w-3 h-3" />{formatDate(e.date)}</span>
            </p>
          </div>
          <span className="text-xs text-white/40">{e.attendees} going</span>
        </li>
      ))}
    </ul>
  );
}

export function Profile({ onJoin }) {
  const { user, booting, version } = useApp();
  const mine = useAsync((s) => (user ? api(`/users/${user.id}/events`, { signal: s }) : Promise.resolve([])), [user?.id, version]);
  const recs = useAsync((s) => (user ? api(`/users/${user.id}/recommendations`, { signal: s }) : Promise.resolve([])), [user?.id, version]);

  if (booting) return <Loading />;
  if (!user) {
    return (
      <EmptyState
        title="You’re not signed in"
        hint="Create a profile to track your events and get recommendations."
        action={<Button onClick={onJoin} className="mt-3">Join the network</Button>}
      />
    );
  }

  return (
    <div className="max-w-5xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-6">
      <Card hover={false} className="p-6 h-fit">
        <div className="w-16 h-16 rounded-full bg-gradient-to-br from-gold to-gold-dark flex items-center justify-center text-dark text-2xl font-display font-bold mb-4">
          {user.name.charAt(0).toUpperCase()}
        </div>
        <h2 className="text-2xl font-display text-white">{user.name}</h2>
        <p className="text-sm text-white/50 break-all">{user.email}</p>
        <dl className="mt-5 space-y-3 text-sm">
          {user.profession && <div><dt className="text-[10px] uppercase tracking-widest text-white/40">Profession</dt><dd className="text-white/80">{user.profession}</dd></div>}
          {user.interest && <div><dt className="text-[10px] uppercase tracking-widest text-white/40">Interest</dt><dd className="text-white/80">{user.interest}</dd></div>}
        </dl>
      </Card>

      <div className="md:col-span-2 space-y-6">
        <Card hover={false} className="p-6">
          <h3 className="text-lg font-display text-white mb-2">Your events</h3>
          {mine.loading && !mine.data ? <Loading /> : mine.error ? <ErrorState error={mine.error} onRetry={mine.reload} /> : (
            <EventList events={mine.data} empty={{ title: 'No RSVPs yet', hint: 'Open an event in Discover and RSVP.' }} />
          )}
        </Card>
        <Card hover={false} className="p-6">
          <h3 className="text-lg font-display text-white mb-1 flex items-center gap-2"><Sparkles className="w-4 h-4 text-gold" />Recommended for you</h3>
          <p className="text-xs text-white/40 mb-2">Events attended by people who share an event with you.</p>
          {recs.loading && !recs.data ? <Loading /> : recs.error ? <ErrorState error={recs.error} onRetry={recs.reload} /> : (
            <EventList events={recs.data} empty={{ title: 'Nothing to recommend yet', hint: 'RSVP to a few events and check back as others join.' }} />
          )}
        </Card>
      </div>
    </div>
  );
}
