import { useState } from 'react';
import { Card } from './ui/Card';
import { Input } from './ui/Input';
import { Button } from './ui/Button';
import { EmptyState, FormError } from './ui/States';
import { api } from '../utils/api';
import { useApp } from '../context/AppContext';
import { CheckCircle2, LayoutTemplate } from 'lucide-react';

const EMPTY = {
  title: '', location: '', date: '', visibility: 'public', description: '', tags: '',
  capacity: '', approval_required: true, plus_ones_max: 2,
};

export function CreateEventForm({ onJoin }) {
  const { user, invalidate } = useApp();
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [created, setCreated] = useState(null);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  if (!user) {
    return (
      <Card hover={false} className="p-6">
        <EmptyState
          title="Sign in to host"
          hint="Hosts manage their own guest list, so you need an account."
          action={<Button onClick={onJoin} className="mt-3">Sign in or create account</Button>}
        />
      </Card>
    );
  }

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const event = await api('/events', {
        method: 'POST',
        body: {
          title: form.title,
          location: form.location,
          date: form.date,
          visibility: form.visibility,
          description: form.description,
          tags: form.tags.split(',').map((t) => t.trim()).filter(Boolean),
          capacity: form.capacity ? Number(form.capacity) : null,
          approval_required: form.approval_required,
          plus_ones_max: Number(form.plus_ones_max),
        },
      });
      setCreated(event);
      setForm(EMPTY);
      invalidate();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card hover={false} className="w-full p-0">
      <div className="flex items-center gap-4 p-6 md:p-8 border-b border-white/5 bg-navy-dark/30">
        <div className="w-12 h-12 rounded-lg border border-gold/20 bg-dark-card flex items-center justify-center text-gold">
          <LayoutTemplate className="w-6 h-6" />
        </div>
        <div>
          <h2 className="text-xl font-medium font-display tracking-tight text-white">Host a hotspot</h2>
          <p className="text-xs text-white/50">Hosting as {user.name}. You approve who comes.</p>
        </div>
      </div>

      <div className="p-6 md:p-8">
        {created ? (
          <div className="flex flex-col items-center text-center py-8 gap-3">
            <CheckCircle2 className="w-10 h-10 text-gold" />
            <h3 className="text-2xl font-display text-white">“{created.title}” is live</h3>
            <p className="text-sm text-white/50">
              {created.visibility === 'private'
                ? 'It is private, so it will not be listed in Discover. Invite people by email from the event.'
                : 'It now appears in Discover. Open it there to manage requests and invites.'}
            </p>
            <Button variant="outline" onClick={() => setCreated(null)}>Create another</Button>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <Input label="Title" id="title" required maxLength={160} value={form.title} onChange={set('title')} />
              <Input label="Location" id="location" required maxLength={160} value={form.location} onChange={set('location')} />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              <Input label="Date" id="date" type="date" required value={form.date} onChange={set('date')} />
              <Input label="Capacity (optional)" id="capacity" type="number" min="1" value={form.capacity} onChange={set('capacity')} />
              <div className="flex flex-col gap-1.5">
                <label htmlFor="plus" className="text-xs font-medium text-white/50 ml-0.5">Guests per member (+1s)</label>
                <select id="plus" className="glass-input text-sm" value={form.plus_ones_max} onChange={set('plus_ones_max')}>
                  {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n === 0 ? 'No extra guests' : `Up to ${n}`}</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="visibility" className="text-xs font-medium text-white/50 ml-0.5">Listing</label>
                <select id="visibility" className="glass-input text-sm" value={form.visibility} onChange={set('visibility')}>
                  <option value="public">Public (listed in Discover)</option>
                  <option value="private">Private (invite by email only)</option>
                </select>
              </div>
              <label className="flex items-center gap-3 rounded-xl border border-gold/15 px-4 py-3 text-sm text-white/80 cursor-pointer self-end">
                <input
                  type="checkbox"
                  checked={form.approval_required}
                  onChange={(e) => setForm((f) => ({ ...f, approval_required: e.target.checked }))}
                  className="accent-[#D4AF37] w-4 h-4"
                />
                I approve each guest (request-to-join)
              </label>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="description" className="text-xs font-medium text-white/50 ml-0.5">Description</label>
              <textarea id="description" rows={4} maxLength={2000} className="glass-input text-sm" value={form.description} onChange={set('description')} />
            </div>
            <Input label="Tags (comma separated)" id="tags" placeholder="running, brunch, AI" value={form.tags} onChange={set('tags')} />
            <FormError>{error}</FormError>
            <div className="flex justify-end">
              <Button type="submit" loading={loading} className="px-8">Publish hotspot</Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}
