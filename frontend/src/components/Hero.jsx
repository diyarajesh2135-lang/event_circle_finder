import { motion } from 'framer-motion';
import { Button } from './ui/Button';
import { ArrowRight, Users, CalendarDays, Link2 } from 'lucide-react';
import { api } from '../utils/api';
import { useAsync } from '../utils/useAsync';
import { useApp } from '../context/AppContext';

export function Hero({ onJoin }) {
  const { version, user } = useApp();
  const { data: stats } = useAsync((signal) => api('/stats', { signal }), [version]);
  const tiles = [
    { label: 'Members', value: stats?.users, Icon: Users },
    { label: 'Events', value: stats?.events, Icon: CalendarDays },
    { label: 'Connections', value: stats?.connections, Icon: Link2 },
  ];

  return (
    <section className="relative flex flex-col pt-12 md:pt-20 pb-12 border-b border-gold/10">
      <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-gold/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="max-w-4xl mx-auto px-2 relative z-10 text-center flex flex-col items-center">
        <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
          <h1 className="font-display text-4xl md:text-6xl font-bold tracking-tighter mb-6 leading-[1.05] text-white">
            Find the circles <br />
            <span className="text-gradient">worth showing up for.</span>
          </h1>
          <p className="text-base md:text-lg text-white/50 mb-10 max-w-2xl mx-auto leading-relaxed font-light">
            Discover communities and events, RSVP in one click, and get recommendations from the people who attend
            the same things you do.
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Button onClick={() => document.getElementById('events')?.scrollIntoView({ behavior: 'smooth' })}>
              Explore events <ArrowRight className="w-4 h-4" />
            </Button>
            {!user && (
              <Button variant="outline" onClick={onJoin}>
                Join the network
              </Button>
            )}
          </div>
        </motion.div>

        <dl className="grid grid-cols-3 gap-3 w-full max-w-xl mt-12">
          {tiles.map(({ label, value, Icon }) => (
            <div key={label} className="rounded-xl bg-dark-card/60 border border-white/5 py-4">
              <Icon className="w-4 h-4 text-gold/70 mx-auto mb-2" />
              <dd className="text-2xl font-display font-medium text-white">{value ?? '–'}</dd>
              <dt className="text-[10px] uppercase tracking-widest text-white/40">{label}</dt>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
