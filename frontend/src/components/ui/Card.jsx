
export function Card({ children, className = '', hover = true, ...props }) {
  return (
    <div 
      className={`glass-card relative overflow-hidden group ${hover ? 'cursor-pointer hover:-translate-y-0.5' : ''} ${className}`}
      {...props}
    >
      <div className="absolute inset-0 bg-gradient-to-br from-white/[0.02] to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />
      {children}
    </div>
  );
}
