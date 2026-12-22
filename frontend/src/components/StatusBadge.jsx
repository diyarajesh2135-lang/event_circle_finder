const STYLES = {
  approved: ['Going', 'bg-green-500/10 text-green-400 border-green-500/30'],
  requested: ['Requested', 'bg-yellow-500/10 text-yellow-300 border-yellow-500/30'],
  invited: ['Invited', 'bg-blue-500/10 text-blue-300 border-blue-500/30'],
  declined: ['Declined', 'bg-red-500/10 text-red-300 border-red-500/30'],
  cancelled: ['Cancelled', 'bg-white/5 text-white/50 border-white/10'],
};

export function StatusBadge({ status }) {
  const [label, cls] = STYLES[status] || [status, STYLES.cancelled[1]];
  return <span className={`text-[11px] px-2 py-0.5 rounded border ${cls}`}>{label}</span>;
}
