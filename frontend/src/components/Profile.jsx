import { useState } from 'react';
import { Card } from './ui/Card';
import { Button } from './ui/Button';
import { Loading, ErrorState, EmptyState, FormError } from './ui/States';
import { StatusBadge } from './StatusBadge';
import { Sparkles, MapPin, Calendar } from 'lucide-react';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';
import { formatDate } from '../utils/format';

function Row({ e, children }) {
  return (
    <li className="py-3 flex items-center justify-between gap-4">
      <div>
        <p className="text-sm text-white">{e.title}</p>
        <p className="text-xs text-white/40 flex items-center gap-3 mt-0.5">
          <span className="flex items-center gap-1"><MapPin className="w-3 h-3" />{e.location}</span>
          <span className="flex items-center gap-1"><Calendar className="w-3 h-3" />{formatDate(e.date)}</span>
        </p>
      </div>
      <div className="flex items-center gap-2 shrink-0">{children}</div>
    </li>
  );
}

function Section({ title, hint, query, empty, render }) {
  return (
    <Card hover={false} className="p-6">
      <h3 className="text-lg font-display text-white mb-1">{title}</h3>
      {hint && <p className="text-xs text-white/40 mb-2">{hint}</p>}
      {query.loading && !query.data ? <Loading /> : query.error ? <ErrorState error={query.error} onRetry={query.reload} /> :
        query.data.length === 0 ? <EmptyState title={empty.title} hint={empty.hint} /> :
        <ul className="divide-y divide-white/5">{query.data.map(render)}</ul>}
    </Card>
  );
}

export function Profile({ onJoin }) {
  const { user, booting, version, invalidate } = useApp();
  const [error, setError] = useState('');
  const mine = useAsync((s) => (user ? api('/me/events', { signal: s }) : Promise.resolve([])), [user?.id, version]);
  const recs = useAsync((s) => (user ? api('/me/recommendations', { signal: s }) : Promise.resolve([])), [user?.id, version]);

  if (booting) return <Loading />;
  if (!user) {
    return (
      <EmptyState
        title="You’re not signed in"
        hint="Sign in to see your invites, events and recommendations."
        action={<Button onClick={onJoin} className="mt-3">Sign in or create account</Button>}
      />
    );
  }

  const respond = async (id, accept) => {
    setError('');
    try {
      await api(`/events/${id}/respond`, { method: 'POST', body: { accept } });
      invalidate();
    } catch (e) {
      setError(e.message);
    }
  };
  const by = (pred) => ({ ...mine, data: mine.data && mine.data.filter(pred) });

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
        <FormError>{error}</FormError>
        {mine.data?.some((e) => e.my_status === 'invited') && (
          <Section
            title="Invites for you" query={by((e) => e.my_status === 'invited')}
            empty={{ title: 'No invites' }}
            render={(e) => (
              <Row key={e.id} e={e}>
                <Button className="px-3 py-1.5" onClick={() => respond(e.id, true)}>Accept</Button>
                <Button variant="ghost" className="px-3 py-1.5" onClick={() => respond(e.id, false)}>Decline</Button>
              </Row>
            )}
          />
        )}
        <Section
          title="Your plans" query={by((e) => e.my_status !== 'invited')}
          empty={{ title: 'No plans yet', hint: 'Open an event in Discover and request an invite.' }}
          render={(e) => (
            <Row key={e.id} e={e}>
              {e.is_host ? <span className="text-[11px] px-2 py-0.5 rounded border border-gold/40 text-gold">Hosting</span> : <StatusBadge status={e.my_status} />}
              <span className="text-xs text-white/40">{e.attendees} going</span>
            </Row>
          )}
        />
        <Card hover={false} className="p-6">
          <h3 className="text-lg font-display text-white mb-1 flex items-center gap-2"><Sparkles className="w-4 h-4 text-gold" />Recommended for you</h3>
          <p className="text-xs text-white/40 mb-2">Events that people who go to the same things as you are going to.</p>
          {recs.loading && !recs.data ? <Loading /> : recs.error ? <ErrorState error={recs.error} onRetry={recs.reload} /> :
            recs.data.length === 0 ? <EmptyState title="Nothing to recommend yet" hint="Go to a few events and check back as others join." /> :
            <ul className="divide-y divide-white/5">{recs.data.map((e) => <Row key={e.id} e={e}><span className="text-xs text-white/40">{e.attendees} going</span></Row>)}</ul>}
        </Card>
      </div>
    </div>
  );
}
