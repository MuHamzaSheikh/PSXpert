import React from 'react';
import { cn } from '@/utils/cn';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'glass' | 'ghost' | 'outline' | 'danger';
  size?: 'sm' | 'md' | 'lg' | 'icon';
  isLoading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
    ({ className, variant = 'primary', size = 'md', isLoading = false, children, disabled, type = 'button', ...props }, ref) => {
      const base = "inline-flex items-center justify-center font-semibold rounded-xl transition-all duration-200 select-none cursor-pointer disabled:opacity-50 disabled:pointer-events-none active:scale-[0.98] outline-none focus-visible:ring-2 focus-visible:ring-[#2F7D68]/40";

      const sizes = {
        sm: "text-xs px-3 py-1.5 gap-1.5 h-8",
        md: "text-xs sm:text-sm px-4 py-2 gap-2 h-9 sm:h-10",
        lg: "text-sm sm:text-base px-5 py-2.5 gap-2.5 h-11",
        icon: "w-9 h-9 p-0 flex items-center justify-center rounded-xl",
      };

      const variants = {
        primary: "bg-gradient-to-r from-[#2F7D68] to-[#236353] hover:from-[#236353] hover:to-[#1a4d40] text-white shadow-md shadow-[#2F7D68]/20 border border-white/20",
        secondary: "bg-gradient-to-r from-[#694E7A] to-[#543B63] hover:from-[#543B63] hover:to-[#432d50] text-white shadow-md shadow-[#694E7A]/20 border border-white/20",
        glass: "bg-[#FFFCF6]/75 dark:bg-[#1C2022]/75 hover:bg-[#FFFCF6]/90 dark:hover:bg-[#1C2022]/90 backdrop-blur-md border border-[#DDD5C9]/85 dark:border-[#DDD5C9]/20 text-[#252A2B] dark:text-[#F4EFE6] shadow-[0_4px_12px_-2px_rgba(37,42,43,0.04)]",
        ghost: "hover:bg-[#E7E0D5]/50 dark:hover:bg-[#252A2C]/60 text-[#77736C] hover:text-[#252A2B] dark:text-[#9E988E] dark:hover:text-[#F4EFE6]",
        outline: "border border-[#DDD5C9] dark:border-[#DDD5C9]/30 bg-transparent hover:bg-[#E7E0D5]/30 text-[#252A2B] dark:text-[#F4EFE6]",
        danger: "bg-rose-600 hover:bg-rose-700 text-white shadow-sm border border-rose-500/30",
      };

      return (
        <button
          ref={ref}
          type={type}
          disabled={disabled || isLoading}
          className={cn(base, sizes[size], variants[variant], className)}
          {...props}
        >
          {isLoading && (
            <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-current" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
          )}
          {children}
        </button>
      );
    }
);

Button.displayName = 'Button';
