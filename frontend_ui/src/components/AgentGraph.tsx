import React from 'react';
import { AgentNode, AgentType } from '../types';
import Card, { Empty } from './Card';

interface AgentGraphProps {
  agents: AgentNode[];
}

// Fixed display order of the pipeline stages and a one-line role for each
const ORDER: AgentType[] = ['macro', 'alpha', 'risk', 'execution'];
const ROLE: Record<AgentType, string> = {
  macro: 'Market regime',
  alpha: 'Signals and weights',
  risk: 'Limits and de-risking',
  execution: 'Orders and slicing',
};

const STATUS: Record<AgentNode['status'], { dot: string; label: string }> = {
  running: { dot: 'bg-ok', label: 'Active' },
  warning: { dot: 'bg-warn', label: 'Warning' },
  error: { dot: 'bg-danger', label: 'Alert' },
  idle: { dot: 'bg-ink-mute', label: 'Idle' },
};

const Chevron: React.FC = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#5fb3d0" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M9 6l6 6-6 6" />
  </svg>
);

/** The four processing stages, in execution order, with their latest output. */
export const AgentGraph: React.FC<AgentGraphProps> = ({ agents }) => {
  const sorted = ORDER.map((t) => agents.find((a) => a.type === t)).filter(
    (a): a is AgentNode => a !== undefined,
  );

  return (
    <Card title="Processing pipeline" subtitle="Each cycle runs these four stages in order.">
      {sorted.length === 0 ? (
        <Empty />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {sorted.map((agent, i) => (
            <div key={agent.id} className="relative">
              <div className="h-full rounded-xl bg-white/70 border border-glacier-200 p-4 flex flex-col">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-glacier-600 tracking-wider">STEP {i + 1}</span>
                  <span className="flex items-center gap-1.5 text-[11px] text-ink-mute">
                    <span className={`w-2 h-2 rounded-full ${STATUS[agent.status].dot}`} />
                    {STATUS[agent.status].label}
                  </span>
                </div>
                <div className="text-sm font-semibold text-ink mt-2">{agent.name}</div>
                <div className="text-xs text-ink-mute">{ROLE[agent.type]}</div>
                {agent.lastOutput && (
                  <p className="text-xs text-ink-soft mt-3 pt-3 border-t border-glacier-100 break-words">
                    {agent.lastOutput}
                  </p>
                )}
              </div>
              {i < sorted.length - 1 && (
                <span className="hidden md:block absolute -right-[17px] top-1/2 -translate-y-1/2 z-10">
                  <Chevron />
                </span>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};

export default AgentGraph;
