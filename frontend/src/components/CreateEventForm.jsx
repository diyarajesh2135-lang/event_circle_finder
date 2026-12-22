import { useState } from 'react';
import { Card } from './ui/Card';
import { Input } from './ui/Input';
import { Button } from './ui/Button';
import { FormError } from './ui/States';
import { api } from '../utils/api';
import { useApp } from '../context/AppContext';
import { CheckCircle2, LayoutTemplate } from 'lucide-react';

const EMPTY = { title: '', location: '', date: '', visibility: 'public', description: '', tags: '', capacity: '' };

export function CreateEventForm() {
  const { user, invalidate } = useApp();
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [created, setCreated] = useState(null);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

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
          organizer_id: user?.id ?? null,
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
          <h2 className="text-xl font-medium font-display tracking-tight text-white">Host an event</h2>
          <p className="text-xs text-white/50">
            {user ? `Hosting as ${user.name}` : 'Join the network first to be listed as the organizer (optional).'}
          </p>
        </div>
      </div>

      <div className="p-6 md:p-8">
        {created ? (
          <div className="flex flex-col items-center text-center py-8 gap-3">
            <CheckCircle2 className="w-10 h-10 text-gold" />
            <h3 className="text-2xl font-display text-white">“{created.title}” is live</h3>
            <p className="text-sm text-white/50">{created.visibility === 'private' ? 'It is private, so it will not be listed in Discover.' : 'It now appears in Discover.'}</p>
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
                <label htmlFor="visibility" className="text-xs font-medium text-white/50 ml-0.5">Visibility</label>
                <select id="visibility" className="glass-input text-sm" value={form.visibility} onChange={set('visibility')}>
                  <option value="public">Public</option>
                  <option value="private">Private (unlisted)</option>
                </select>
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="description" className="text-xs font-medium text-white/50 ml-0.5">Description</label>
              <textarea id="description" rows={4} maxLength={2000} className="glass-input text-sm" value={form.description} onChange={set('description')} />
            </div>
            <Input label="Tags (comma separated)" id="tags" placeholder="AI, Startups, Networking" value={form.tags} onChange={set('tags')} />
            <FormError>{error}</FormError>
            <div className="flex justify-end">
              <Button type="submit" loading={loading} className="px-8">Publish event</Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}
