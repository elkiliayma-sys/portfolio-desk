import React from 'react';
import { PipelineResult } from '../types';

interface NavBarProps {
  route: string;
  isConnected: boolean;
  data: PipelineResult | null;
  heartbeatTime: string | null;   // time of the last heartbeat received (proves the feed is alive)
}

const LINKS = [
  { href: '#/', route: '/', label: 'Dashboard' },
];

/** Small geometric logo. */
const Logo: React.FC = () => (
  <svg width="30" height="30" viewBox="0 0 32 32" fill="none">
    <polygon points="16,2 28,9 28,23 16,30 4,23 4,9" fill="#e3f1f6" stroke="#0e7490" strokeWidth="1.6" />
    <polygon points="16,8 22,12 22,20 16,24 10,20 10,12" fill="#0e7490" opacity="0.9" />
    <polygon points="16,8 22,12 16,16 10,12" fill="#9fd0e2" />
  </svg>
);

/** Sticky top bar: brand, page links, data source and connection status. */
export const NavBar: React.FC<NavBarProps> = ({ route, isConnected, data, heartbeatTime }) => (
  <header className="sticky top-0 z-30 backdrop-blur-xl bg-white/55 border-b border-white/80">
    <div className="max-w-[1320px] mx-auto px-6 h-16 flex items-center gap-8">
      <a href="#/" className="flex items-center gap-3">
        <Logo />
        <span className="text-[16px] font-semibold tracking-wide text-ink">Portfolio Desk</span>
      </a>

      <nav className="flex gap-1">
        {LINKS.map((l) => (
          <a
            key={l.href}
            href={l.href}
            className={`px-3.5 py-2 rounded-lg text-sm font-medium transition-colors ${
              route === l.route ? 'bg-glacier-600 text-white' : 'text-ink-soft hover:bg-white/70'
            }`}
          >
            {l.label}
          </a>
        ))}
      </nav>

      <div className="ml-auto flex items-center gap-3 text-xs">
        {data && (
          <span
            className={`hidden md:inline px-2.5 py-1 rounded-full border ${
              data.data_source === 'synthetic'
                ? 'bg-amber-50 border-amber-200 text-warn'
                : 'bg-white/70 border-glacier-200 text-ink-soft'
            }`}
          >
            {data.data_source === 'synthetic' ? 'Simulated data' : `Market data as of ${data.as_of}`}
          </span>
        )}
        {data && (
          <span className="hidden lg:inline text-ink-mute num">
            Data updated {data.timestamp}{heartbeatTime ? ` · live ${heartbeatTime}` : ''}
          </span>
        )}
        <span className="flex items-center gap-2 text-ink-soft">
          <span className={`w-2.5 h-2.5 rounded-full ${isConnected ? 'bg-ok' : 'bg-danger'}`} />
          {isConnected ? 'Connected' : 'Disconnected'}
        </span>
      </div>
    </div>
  </header>
);

export default NavBar;
