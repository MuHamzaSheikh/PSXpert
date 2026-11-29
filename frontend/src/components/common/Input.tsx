import React from 'react';
import { cn } from '@/utils/cn';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  icon?: React.ReactNode;
  rightElement?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type = 'text', icon, rightElement, ...props }, ref) => {
    return (
      <div className="relative flex items-center w-full">
        {icon && (
          <div className="absolute left-3.5 flex items-center pointer-events-none text-[#77736C] dark:text-[#9E988E]">
            {icon}
          </div>
        )}
        <input
          ref={ref}
          type={type}
          className={cn(
            "w-full rounded-xl bg-[#FFFCF6]/80 dark:bg-[#1C2022]/80 backdrop-blur-md border border-[#DDD5C9]/85 dark:border-[#DDD5C9]/20 text-xs sm:text-sm text-[#252A2B] dark:text-[#F4EFE6] placeholder:text-[#77736C] dark:placeholder:text-[#9E988E] transition-all duration-150 outline-none focus:border-[#2F7D68] focus:ring-2 focus:ring-[#2F7D68]/20 shadow-[0_2px_8px_-2px_rgba(37,42,43,0.03)] h-9 sm:h-10",
            icon ? "pl-9 sm:pl-10" : "pl-3.5",
            rightElement ? "pr-10" : "pr-3.5",
            className
          )}
          {...props}
        />
        {rightElement && (
          <div className="absolute right-3 flex items-center">
            {rightElement}
          </div>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';
