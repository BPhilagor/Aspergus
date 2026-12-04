import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

/**
 * Centered card used by the login and register pages.
 *
 * @param props.title - Heading of the card.
 * @param props.children - Form content.
 */
export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <main className="mx-auto flex min-h-[80vh] max-w-md flex-col justify-center gap-6 px-4">
      <header className="text-center">
        <p className="text-2xl font-bold text-accent">{t('app.name')}</p>
        <p className="text-sm text-slate-500">{t('app.tagline')}</p>
      </header>
      <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h1 className="mb-4 text-xl font-semibold">{title}</h1>
        {children}
      </section>
    </main>
  );
}
