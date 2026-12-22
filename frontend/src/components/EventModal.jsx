import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { MapPin, Calendar, Users, X, Crown } from 'lucide-react';
import { Button } from './ui/Button';
import { Input } from './ui/Input';
import { FormError, Loading } from './ui/States';
import { StatusBadge } from './StatusBadge';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';
import { formatDate } from '../utils/format';

function GuestList({ eventId, version }) {
  const { data, error, loading } = useAsync((signal) => api(`/events/${eventId}/guests`, { signal }), [eventId, version]);
  if (loading && !data) return <Loading label="Loading guests…" />;
  if (error) return <p className="text-xs text-white/40">{error.message}</p>;
  if (!data.length) return <p className="text-xs text-white/40">No one yet. Be the first.</p>;
  return (
    <ul className="space-y-2">
      {data.map((g) => (
        <li key={g.id} className="flex items-center justify-between text-sm">
          <span className="text-white/80">{g.name}{g.guests > 0 && <span className="text-white/40"> +{g.guests}</span>}</span>
          <span className="text-xs text-white/40">{g.interest}</span>
        </li>
      ))}
    </ul>
  );
}

function HostPanel({ event, onChange }) {
  const [email, setEmail] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const { data, loading, error: loadError } = useAsync((signal) => api(`/events/${event.id}/requests`, { signal }), [event.id, tick]);

  const act = async (fn) => {
    setBusy(true);
    setError('');
    try {
      await fn();
      setTick((t) => t + 1);
      await onChange();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const decide = (id, decision) =>
    act(() => api(`/events/${event.id}/requests/${id}/decision`, { method: 'POST', body: { decision } }));
  const invite = (e) => {
    e.preventDefault();
    act(async () => {
      await api(`/events/${event.id}/invite`, { method: 'POST', body: { email } });
      setEmail('');
    });
  };

  return (
    <div className="mt-8 border-t border-white/5 pt-6">
      <h3 className="flex items-center gap-2 text-sm font-medium text-gold uppercase tracking-wider mb-4"><Crown className="w-4 h-4" />Host tools</h3>
      <form onSubmit={invite} className="flex gap-2 items-end mb-4">
        <Input label="Invite a member by email" id="invite-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <Button type="submit" disabled={busy} className="shrink-0">Invite</Button>
      </form>
      <FormError>{error || loadError?.message}</FormError>
      {loading && !data ? <Loading label="Loading requests…" /> : (
        <ul className="divide-y divide-white/5">
          {(data || []).map((r) => (
            <li key={r.id} className="py-3 flex items-center justify-between gap-3">
              <div>
                <p className="text-sm text-white">{r.name}{r.guests > 0 && <span className="text-white/40"> +{r.guests}</span>}</p>
                <p className="text-xs text-white/40">{[r.profession, r.interest].filter(Boolean).join(' · ') || 'Member'}</p>
              </div>
              {r.status === 'requested' ? (
                <div className="flex gap-2">
                  <Button disabled={busy} className="px-3 py-1.5" onClick={() => decide(r.id, 'approve')}>Approve</Button>
                  <Button variant="ghost" disabled={busy} className="px-3 py-1.5" onClick={() => decide(r.id, 'decline')}>Decline</Button>
                </div>
              ) : <StatusBadge status={r.status} />}
            </li>
          ))}
          {data && data.length === 0 && <li className="py-3 text-xs text-white/40">No requests or invites yet.</li>}
        </ul>
      )}
    </div>
  );
}

export function EventModal({ event: initial, onClose, onNeedLogin }) {
  const { user, invalidate, version } = useApp();
  const [event, setEvent] = useState(initial);
  const [guests, setGuests] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const refresh = async () => {
    setEvent(await api(`/events/${event.id}`));
    invalidate();
  };

  const act = async (path, body) => {
    setLoading(true);
    setError('');
    try {
      setEvent(await api(`/events/${event.id}/${path}`, { method: 'POST', body }));
      invalidate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const status = event.my_status;
  const left = event.capacity != null ? Math.max(event.capacity - event.attendees, 0) : null;
  const guestPicker = event.plus_ones_max > 0 && (
    <label className="flex items-center gap-2 text-sm text-white/60">
      Bring
      <select className="glass-input !w-auto !py-1.5 text-sm" value={guests} onChange={(e) => setGuests(Number(e.target.value))}>
        {Array.from({ length: event.plus_ones_max + 1 }, (_, n) => <option key={n} value={n}>{n === 0 ? 'no +1' : `${n} guest${n > 1 ? 's' : ''}`}</option>)}
      </select>
    </label>
  );

  let action;
  if (event.is_host) {
    action = <span className="text-sm text-gold">You’re hosting this</span>;
  } else if (!user) {
    action = <Button onClick={onNeedLogin}>Sign in to join</Button>;
  } else if (status === 'approved') {
    action = (
      <div className="flex items-center gap-3">
        <StatusBadge status="approved" /> <span className="text-sm text-white/60">{event.my_guests > 0 ? `with ${event.my_guests} guest(s)` : 'You’re on the list'}</span>
        <Button variant="ghost" loading={loading} onClick={() => act('cancel')}>Cancel</Button>
      </div>
    );
  } else if (status === 'requested') {
    action = (
      <div className="flex items-center gap-3">
        <StatusBadge status="requested" /> <span className="text-sm text-white/60">Waiting for the host</span>
        <Button variant="ghost" loading={loading} onClick={() => act('cancel')}>Withdraw</Button>
      </div>
    );
  } else if (status === 'invited') {
    action = (
      <div className="flex flex-wrap items-center gap-3">
        <StatusBadge status="invited" />{guestPicker}
        <Button loading={loading} onClick={() => act('respond', { accept: true, guests })}>Accept invite</Button>
        <Button variant="ghost" loading={loading} onClick={() => act('respond', { accept: false })}>Decline</Button>
      </div>
    );
  } else if (status === 'declined') {
    action = <StatusBadge status="declined" />;
  } else {
    action = (
      <div className="flex flex-wrap items-center gap-3">
        {guestPicker}
        <Button loading={loading} disabled={left === 0} onClick={() => act('request', { guests })}>
          {left === 0 ? 'Full' : event.approval_required ? 'Request invite' : 'Join'}
        </Button>
      </div>
    );
  }

  return (
    <div role="dialog" aria-modal="true" aria-label={event.title} className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-xl" onClick={onClose} />
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto bg-[#0a0a0c] border border-white/10 shadow-2xl rounded-2xl p-6 md:p-8"
      >
        <button onClick={onClose} aria-label="Close" className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full bg-white/5 text-white/60 hover:text-white">
          <X className="w-5 h-5" />
        </button>

        <h2 className="text-3xl font-display font-bold text-white mb-1 pr-8 tracking-tight">{event.title}</h2>
        {event.host_name && <p className="text-sm text-white/40 mb-3">Hosted by {event.host_name}</p>}
        <div className="flex flex-wrap items-center gap-4 text-sm text-white/60 mb-6">
          <span className="flex items-center gap-1.5"><MapPin className="w-4 h-4 text-gold" />{event.location}</span>
          <span className="flex items-center gap-1.5"><Calendar className="w-4 h-4" />{formatDate(event.date)}</span>
          <span className="flex items-center gap-1.5">
            <Users className="w-4 h-4" />{event.attendees}{event.capacity ? ` / ${event.capacity}` : ''} going
          </span>
        </div>

        {event.description && <p className="text-white/80 leading-relaxed text-[15px] mb-5">{event.description}</p>}
        <div className="flex flex-wrap gap-2 mb-6">
          <span className="text-xs px-2.5 py-1.5 rounded border border-gold/20 text-gold/80">
            {event.approval_required ? 'Host approves guests' : 'Open to join'}
          </span>
          {event.tags.map((t) => (
            <span key={t} className="text-xs px-2.5 py-1.5 rounded bg-white/[0.03] border border-white/5 text-white/60">{t}</span>
          ))}
        </div>

        <div className="space-y-3">
          <FormError>{error}</FormError>
          {action}
        </div>

        {(event.is_host || status === 'approved') && (
          <div className="mt-8 border-t border-white/5 pt-6">
            <h3 className="text-sm font-medium text-white/40 uppercase tracking-wider mb-3">Who’s going</h3>
            <GuestList eventId={event.id} version={version} />
          </div>
        )}
        {event.is_host && <HostPanel event={event} onChange={refresh} />}
      </motion.div>
    </div>
  );
}
