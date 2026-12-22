import { useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { Hero } from './components/Hero';
import { TrendingEvents } from './components/TrendingEvents';
import { AuthForm } from './components/AuthForm';
import { CreateEventForm } from './components/CreateEventForm';
import { IntelligenceHub } from './components/IntelligenceHub';
import { Profile } from './components/Profile';
import { AppProvider } from './context/AppContext';
import { motion, AnimatePresence } from 'framer-motion';

function PageWrapper({ children }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0, transition: { duration: 0.3 } }}
      exit={{ opacity: 0, transition: { duration: 0.15 } }}
      className="w-full"
    >
      {children}
    </motion.div>
  );
}

function AppContent() {
  const [view, setView] = useState('discover');
  const go = (v) => () => setView(v);

  return (
    <div className="bg-particles min-h-screen text-white font-sans selection:bg-gold/20 selection:text-gold flex">
      <Sidebar currentView={view} setCurrentView={setView} />
      <main className="flex-1 h-screen overflow-y-auto px-4 md:px-12 pb-24 md:pb-8">
        <header className="h-16 flex items-center md:hidden shrink-0">
          <span className="font-display font-medium text-gold tracking-widest uppercase text-xs">EventCircle</span>
        </header>
        <div className="py-6">
          <AnimatePresence mode="wait">
            {view === 'discover' && (
              <PageWrapper key="discover">
                <Hero onJoin={go('join')} />
                <TrendingEvents onNeedLogin={go('join')} />
              </PageWrapper>
            )}
            {view === 'join' && (
              <PageWrapper key="join">
                <div className="max-w-5xl mx-auto pt-4"><AuthForm onDone={go('discover')} /></div>
              </PageWrapper>
            )}
            {view === 'host' && (
              <PageWrapper key="host">
                <div className="max-w-3xl mx-auto pt-4"><CreateEventForm onJoin={go('join')} /></div>
              </PageWrapper>
            )}
            {view === 'intelligence' && <PageWrapper key="intelligence"><IntelligenceHub /></PageWrapper>}
            {view === 'profile' && <PageWrapper key="profile"><Profile onJoin={go('join')} /></PageWrapper>}
          </AnimatePresence>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <AppContent />
    </AppProvider>
  );
}
