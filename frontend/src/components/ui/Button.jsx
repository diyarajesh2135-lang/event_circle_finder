import { Loader2 } from 'lucide-react';

export function Button({ 
  children, 
  variant = 'primary', 
  loading = false, 
  className = '', 
  disabled = false,
  ...props 
}) {
  const baseStyle = "relative inline-flex items-center justify-center px-5 py-2.5 text-sm font-medium rounded-xl transition-all duration-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-gold/60 disabled:opacity-50 disabled:cursor-not-allowed group overflow-hidden";
  
  const variants = {
    primary: "bg-gold text-dark hover:bg-gold-light shadow-sm shadow-gold/20 font-bold",
    outline: "bg-dark text-gold border border-gold hover:bg-gold/10",
    ghost: "text-white/80 bg-transparent hover:bg-white/[0.05] hover:text-white"
  };

  const selectedVariant = variants[variant] || variants.primary;

  return (
    <button 
      className={`${baseStyle} ${selectedVariant} ${className}`}
      {...props}
      disabled={loading || disabled}
    >
      {loading && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
      <span className="relative z-10 flex items-center gap-2">{children}</span>
    </button>
  );
}
