import { useState } from 'react';
import { Card } from './ui/Card';
import { Input } from './ui/Input';
import { Button } from './ui/Button';
import { FormError } from './ui/States';
import { api } from '../utils/api';
import { useApp } from '../context/AppContext';
import { CheckCircle2, Fingerprint } from 'lucide-react';

const EMPTY = { name: '', email: '', interest: '', profession: '' };

export function SignupForm({ onDone }) {
  const { user, signIn, invalidate } = useApp();
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      signIn(await api('/users', { method: 'POST', body: form }));
      invalidate();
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
        <h2 className="text-2xl font-medium font-display tracking-tight text-white mb-3">Join the network</h2>
        <p className="text-sm text-white/50 leading-relaxed">
          Tell us what you’re into. Once you’re in, you can RSVP to events and get recommendations based on who else
          attends the same ones.
        </p>
      </div>

      <div className="md:w-3/5 p-8">
        {user ? (
          <div className="flex flex-col items-center text-center py-8 gap-3">
            <CheckCircle2 className="w-10 h-10 text-gold" />
            <h3 className="text-xl font-display text-white">Welcome, {user.name}</h3>
            <p className="text-sm text-white/50">You’re signed in. Find something to attend.</p>
            <Button variant="outline" onClick={onDone}>Browse events</Button>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-5" noValidate={false}>
            <Input label="Full name" id="name" required maxLength={120} autoComplete="name" value={form.name} onChange={set('name')} />
            <Input label="Email" id="email" type="email" required maxLength={254} autoComplete="email" value={form.email} onChange={set('email')} />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
              <Input label="Main interest" id="interest" placeholder="e.g. AI, Finance" maxLength={120} value={form.interest} onChange={set('interest')} />
              <Input label="Profession" id="profession" maxLength={120} value={form.profession} onChange={set('profession')} />
            </div>
            <FormError>{error}</FormError>
            <Button type="submit" loading={loading} className="w-full">Create profile</Button>
          </form>
        )}
      </div>
    </Card>
  );
}
