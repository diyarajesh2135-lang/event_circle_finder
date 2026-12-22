import { Compass, UserPlus, PlaySquare, Workflow, UserCircle, LogOut } from 'lucide-react';
import { useApp } from '../context/AppContext';

const ITEMS = [
  { id: 'discover', label: 'Discover', short: 'Discover', Icon: Compass },
  { id: 'join', label: 'Join Network', short: 'Join', Icon: UserPlus },
  { id: 'host', label: 'Host Event', short: 'Host', Icon: PlaySquare },
  { id: 'intelligence', label: 'Intelligence Hub', short: 'Hub', Icon: Workflow },
  { id: 'profile', label: 'Profile', short: 'Profile', Icon: UserCircle },
];

export function Sidebar({ currentView, setCurrentView }) {
  const { user, signOut } = useApp();

  return (
    <>
      <aside className="w-64 h-screen bg-dark-card border-r border-gold/10 hidden md:flex flex-col shrink-0">
        <div className="h-20 flex items-center px-6 border-b border-gold/5 shrink-0">
          <div className="w-8 h-8 rounded bg-gradient-to-br from-gold to-gold-dark flex items-center justify-center mr-3 shadow-[0_0_15px_rgba(212,175,55,0.4)]">
            <span className="font-display font-bold text-dark text-lg">E</span>
          </div>
          <span className="font-display font-medium text-lg tracking-tight text-white">EventCircle</span>
        </div>

        <nav aria-label="Main" className="flex-1 px-4 py-8 space-y-2 overflow-y-auto">
          {ITEMS.map(({ id, label, Icon }) => {
            const active = currentView === id;
            return (
              <button
                key={id}
                onClick={() => setCurrentView(id)}
                aria-current={active ? 'page' : undefined}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium transition-colors relative ${
                  active
                    ? 'bg-navy-light text-gold border border-gold/20'
                    : 'text-white/60 hover:text-white hover:bg-white/[0.03]'
                }`}
              >
                {active && <span className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-gold-light to-gold-dark" />}
                <Icon className="w-5 h-5" />
                {label}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-gold/5 shrink-0">
          {user ? (
            <>
              <p className="px-4 pb-2 text-xs text-white/40 truncate">Signed in as {user.name}</p>
              <button
                onClick={signOut}
                className="w-full flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium text-white/50 hover:text-white hover:bg-white/[0.03] transition-colors"
              >
                <LogOut className="w-5 h-5" /> Sign out
              </button>
            </>
          ) : (
            <p className="px-4 text-xs text-white/40">Join the network to RSVP to events.</p>
          )}
        </div>
      </aside>

      <nav
        aria-label="Main"
        className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-dark-card/95 backdrop-blur border-t border-gold/10 grid grid-cols-5"
      >
        {ITEMS.map(({ id, short, Icon }) => {
          const active = currentView === id;
          return (
            <button
              key={id}
              onClick={() => setCurrentView(id)}
              aria-current={active ? 'page' : undefined}
              className={`flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium ${
                active ? 'text-gold' : 'text-white/50'
              }`}
            >
              <Icon className="w-5 h-5" />
              {short}
            </button>
          );
        })}
      </nav>
    </>
  );
}
