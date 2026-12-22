import { useState } from 'react';
import { Card } from './ui/Card';
import { Input } from './ui/Input';
import { Button } from './ui/Button';
import { FormError } from './ui/States';
import { api } from '../utils/api';
import { useApp } from '../context/AppContext';
import { CheckCircle2, Fingerprint } from 'lucide-react';

const EMPTY = { name: '', email: '', password: '', interest: '', profession: '' };

export function AuthForm({ onDone }) {
  const { user, signIn, signOut } = useApp();
  const [mode, setMode] = useState('register');
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const register = mode === 'register';

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const body = register ? form : { email: form.email, password: form.password };
      signIn(await api(`/auth/${register ? 'register' : 'login'}`, { method: 'POST', body }));
      setForm(EMPTY);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card hover={false} className="w-full flex flex-col md:flex-row p-0">
      <div className="md:w-2/5 bg-navy-dark p-8 border-b md:border-b-0 md:border-r border-white/5">
        <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-gold to-gold-dark flex items-center justify-center mb-6 text-dark">
          <Fingerprint className="w-6 h-6" />
        </div>
        <h2 className="text-2xl font-medium font-display tracking-tight text-white mb-3">Your city’s inner circle</h2>
        <p className="text-sm text-white/50 leading-relaxed">
          Host hotspots, request invites, bring a +1, and see who’s going. Your interests decide which events are
          suggested to you.
        </p>
      </div>

      <div className="md:w-3/5 p-8">
        {user ? (
          <div className="flex flex-col items-center text-center py-8 gap-3">
            <CheckCircle2 className="w-10 h-10 text-gold" />
            <h3 className="text-xl font-display text-white">You’re in, {user.name}</h3>
            <p className="text-sm text-white/50">Find something to go to, or host your own.</p>
            <div className="flex gap-3">
              <Button variant="outline" onClick={onDone}>Browse events</Button>
              <Button variant="ghost" onClick={signOut}>Sign out</Button>
            </div>
          </div>
        ) : (
          <>
            <div role="tablist" className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-black/30 mb-6">
              {[['register', 'Create account'], ['login', 'Sign in']].map(([id, label]) => (
                <button
                  key={id}
                  role="tab"
                  aria-selected={mode === id}
                  onClick={() => { setMode(id); setError(''); }}
                  className={`py-2 text-sm rounded-lg transition-colors ${mode === id ? 'bg-navy-light text-gold' : 'text-white/50 hover:text-white'}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <form onSubmit={submit} className="space-y-5">
              {register && <Input label="Full name" id="name" required maxLength={120} autoComplete="name" value={form.name} onChange={set('name')} />}
              <Input label="Email" id="email" type="email" required maxLength={254} autoComplete="email" value={form.email} onChange={set('email')} />
              <Input
                label={register ? 'Password (min 8 characters)' : 'Password'}
                id="password" type="password" required minLength={register ? 8 : 1} maxLength={128}
                autoComplete={register ? 'new-password' : 'current-password'}
                value={form.password} onChange={set('password')}
              />
              {register && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <Input label="Main interest" id="interest" placeholder="e.g. running, AI" maxLength={120} value={form.interest} onChange={set('interest')} />
                  <Input label="Profession" id="profession" maxLength={120} value={form.profession} onChange={set('profession')} />
                </div>
              )}
              <FormError>{error}</FormError>
              <Button type="submit" loading={loading} className="w-full">{register ? 'Create account' : 'Sign in'}</Button>
            </form>
          </>
        )}
      </div>
    </Card>
  );
}
