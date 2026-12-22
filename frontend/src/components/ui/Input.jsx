import React from 'react';

export const Input = React.forwardRef(({ label, id, className = '', ...props }, ref) => {
  return (
    <div className="flex flex-col gap-1.5 w-full">
      {label && (
        <label htmlFor={id} className="text-xs font-medium text-white/50 ml-0.5">
          {label}
        </label>
      )}
      <input
        id={id}
        ref={ref}
        className={`glass-input text-sm ${className}`}
        {...props}
      />
    </div>
  );
});

Input.displayName = 'Input';
