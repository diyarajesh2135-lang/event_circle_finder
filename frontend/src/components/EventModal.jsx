import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { MapPin, Calendar, Users, X, CheckCircle2 } from 'lucide-react';
import { Button } from './ui/Button';
import { FormError } from './ui/States';
import { api } from '../utils/api';
import { useApp } from '../context/AppContext';
import { formatDate } from '../utils/format';

export function EventModal({ event, onClose }) {
  const { user, invalidate } = useApp();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [joined, setJoined] = useState(false);

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    if (!user) return;
    const c = new AbortController();
    api(`/users/${user.id}/events`, { signal: c.signal })
      .then((list) => setJoined(list.some((e) => e.id === event.id)))
      .catch(() => {});
    return () => c.abort();
  }, [user, event.id]);

  const handleJoin = async () => {
    setLoading(true);
    setError('');
    try {
      await api(`/events/${event.id}/join`, { method: 'POST', body: { user_id: user.id } });
      setJoined(true);
      invalidate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const full = event.capacity != null && event.attendees >= event.capacity && !joined;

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

        <h2 className="text-3xl font-display font-bold text-white mb-3 pr-8 tracking-tight">{event.title}</h2>
        <div className="flex flex-wrap items-center gap-4 text-sm text-white/60 mb-6">
          <span className="flex items-center gap-1.5"><MapPin className="w-4 h-4 text-gold" />{event.location}</span>
          <span className="flex items-center gap-1.5"><Calendar className="w-4 h-4" />{formatDate(event.date)}</span>
          <span className="flex items-center gap-1.5">
            <Users className="w-4 h-4" />
            {event.attendees}{event.capacity ? ` / ${event.capacity}` : ''} attending
          </span>
        </div>

        {event.description && <p className="text-white/80 leading-relaxed text-[15px] mb-6">{event.description}</p>}
        {event.tags.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-8">
            {event.tags.map((t) => (
              <span key={t} className="text-xs px-2.5 py-1.5 rounded bg-white/[0.03] border border-white/5 text-white/60">{t}</span>
            ))}
          </div>
        )}

        <div className="space-y-3">
          <FormError>{error}</FormError>
          {joined ? (
            <div className="px-6 py-2.5 bg-green-500/10 border border-green-500/30 text-green-400 rounded-xl inline-flex items-center gap-2 font-medium">
              <CheckCircle2 className="w-5 h-5" /> You’re attending
            </div>
          ) : !user ? (
            <p className="text-sm text-white/60">Join the network (Join Network tab) to RSVP to this event.</p>
          ) : (
            <Button loading={loading} disabled={full} onClick={handleJoin}>
              {full ? 'Event is full' : 'RSVP'}
            </Button>
          )}
        </div>
      </motion.div>
    </div>
  );
}
