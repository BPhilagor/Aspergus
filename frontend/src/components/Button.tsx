import type { ButtonHTMLAttributes } from 'react';

/**
 * Primary action button.
 *
 * @param props - Native button attributes.
 */
export function Button({ className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={`rounded-lg bg-accent px-4 py-2 font-medium text-white transition-colors hover:bg-accent-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50 ${className}`}
      {...props}
    />
  );
}
