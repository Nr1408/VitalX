import React, { useState } from 'react';
import { Send, Sparkles } from 'lucide-react';
import { api } from '../api';
import type { AIInsight } from '../types';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  provider?: string;
  highlights?: string[];
}

interface Props {
  insight: AIInsight;
  onRunAI: () => void;
  aiLoading: boolean;
}

const SUGGESTIONS = [
  'Should I lift heavy or do Zone 2 cardio today?',
  'How are my MyFitnessPal calories and protein matching my load?',
  'How is my sleep affecting my resting heart rate?',
  'Is my body weight dropping too fast for strength gains?',
];

export const CoachView: React.FC<Props> = ({ insight, onRunAI, aiLoading }) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: insight.summary,
      provider: insight.provider,
      highlights: insight.recommendations.slice(0, 3),
    },
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const ask = async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setSending(true);
    try {
      const res = await api.chatCoach(trimmed);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.answer, provider: res.provider, highlights: res.highlights },
      ]);
    } catch (err: any) {
      setMessages((prev) => [...prev, { role: 'assistant', text: `Error: ${err.message}` }]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">VitalX AI Coach</h2>
          <p className="text-xs text-slate-400">
            Ask questions grounded in your latest Hevy, Strava, Weight Tracker, MyFitnessPal, and Gadgetbridge (Health Connect) metrics
          </p>
        </div>
        <button onClick={onRunAI} disabled={aiLoading} className="vx-btn-primary">
          <Sparkles className="h-4 w-4" />
          {aiLoading ? 'Running Deep Analysis...' : 'Run Fresh Recovery Analysis'}
        </button>
      </div>

      <div className="vx-card flex h-[560px] flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto p-6">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[82%] rounded-2xl p-4 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-pulse text-obsidian font-medium'
                    : 'border border-borderSubtle bg-obsidian/70 text-slate-200'
                }`}
              >
                {m.role === 'assistant' && m.provider && (
                  <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-pulse">
                    VitalX AI • {m.provider}
                  </p>
                )}
                <p>{m.text}</p>
                {m.highlights && m.highlights.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {m.highlights.map((h, i) => (
                      <span key={i} className="rounded-lg border border-borderSubtle bg-surface px-2.5 py-1 text-[11px] text-slate-300">
                        {h}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {sending && (
            <div className="flex justify-start">
              <div className="rounded-2xl border border-borderSubtle bg-obsidian/70 px-4 py-3 text-xs text-slate-400">
                Thinking across your workouts, sleep, and heart rate...
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-borderSubtle bg-obsidian/40 p-4">
          <div className="mb-3 flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => ask(s)}
                disabled={sending}
                className="rounded-full border border-borderSubtle bg-surfaceElevated/80 px-3 py-1.5 text-xs text-slate-300 transition hover:border-pulse/50 hover:text-white"
              >
                {s}
              </button>
            ))}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(input);
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              placeholder="Ask about recovery, volume, cardio pace, sleep, or weight trend..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              className="vx-input"
            />
            <button type="submit" disabled={sending || !input.trim()} className="vx-btn-primary shrink-0">
              <Send className="h-4 w-4" /> Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
