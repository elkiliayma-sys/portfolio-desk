import React from 'react';

interface CardProps {
  title: string;
  subtitle?: string;
  right?: React.ReactNode;   // optional content aligned to the right of the header
  className?: string;
  children: React.ReactNode;
}

/** Glass-style container with a small uppercase title, used by every dashboard panel. */
export const Card: React.FC<CardProps> = ({ title, subtitle, right, className = '', children }) => (
  <section className={`glass p-5 ${className}`}>
    <header className="flex items-start justify-between gap-3 mb-4">
      <div>
        <h3 className="card-title">{title}</h3>
        {subtitle && <p className="text-xs text-ink-mute mt-1">{subtitle}</p>}
      </div>
      {right && <div className="text-xs text-ink-soft text-right">{right}</div>}
    </header>
    {children}
  </section>
);

/** Placeholder shown while a panel has no data yet. */
export const Empty: React.FC<{ text?: string }> = ({ text = 'Waiting for data...' }) => (
  <div className="text-sm text-ink-mute py-6 text-center">{text}</div>
);

export default Card;
