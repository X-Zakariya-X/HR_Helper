import React, { useEffect, useRef, useState } from 'react';
import {
  MessageSquare,
  Send,
  X,
  Sparkles,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Bot,
} from 'lucide-react';
import { apiFetch } from '../api';

export default function OnboardingAssistant({ onNavigateTab, refreshKey = 0 }) {
  const [open, setOpen] = useState(false);
  const [summaryData, setSummaryData] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loadingInit, setLoadingInit] = useState(false);
  const [sending, setSending] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [error, setError] = useState('');
  const bottomRef = useRef(null);

  const loadAssistant = async () => {
    setLoadingInit(true);
    setError('');
    try {
      const [sumRes, histRes] = await Promise.all([
        apiFetch('/employee/assistant/summary'),
        apiFetch('/employee/assistant/history'),
      ]);
      setSummaryData(sumRes);
      const hist = histRes.messages || [];
      setMessages(hist);
      if (hist.length > 0) {
        setShowSuggestions(false);
      }
    } catch (err) {
      setError(err.message || 'Failed to load Onboarding Assistant');
    } finally {
      setLoadingInit(false);
    }
  };

  useEffect(() => {
    if (open) {
      loadAssistant();
    }
  }, [open, refreshKey]);

  useEffect(() => {
    if (open) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, open, sending]);

  const sendMessage = async (text) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setError('');
    setInput('');
    setShowSuggestions(false);
    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: trimmed,
      quick_actions: [],
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setSending(true);
    try {
      const res = await apiFetch('/employee/assistant/chat', {
        method: 'POST',
        body: JSON.stringify({ message: trimmed }),
      });
      setMessages((prev) => [...prev, res.message]);
    } catch (err) {
      setError(err.message || 'Failed to get response');
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(input);
  };

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open Onboarding Assistant"
          className="fixed bottom-6 right-6 z-40 flex items-center gap-2.5 px-4 py-3 bg-slate-900 text-white text-sm font-medium rounded-full shadow-lg hover:bg-slate-800 border border-slate-700"
        >
          <span className="relative flex h-2.5 w-2.5">
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-400"></span>
          </span>
          <MessageSquare className="w-4 h-4" />
          <span>Onboarding Assistant</span>
        </button>
      )}

      {open && (
        <div className="fixed bottom-5 right-5 z-50 w-[420px] max-w-[calc(100vw-1.5rem)] h-[600px] max-h-[calc(100vh-2.5rem)] bg-white border border-slate-200 rounded-xl shadow-2xl flex flex-col overflow-hidden">
          {/* Header */}
          <div className="px-4 py-3 bg-slate-900 text-white flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-sky-300" />
              </div>
              <div>
                <div className="text-sm font-semibold leading-tight flex items-center gap-1.5">
                  Onboarding Assistant
                  <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block" title="Online" />
                </div>
                <div className="text-[11px] text-slate-300">Live MongoDB &amp; AI Guide</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={loadAssistant}
                title="Refresh summary"
                className="p-1.5 text-slate-300 hover:text-white hover:bg-slate-800 rounded-md"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingInit ? 'animate-spin' : ''}`} />
              </button>
              <button
                onClick={() => setOpen(false)}
                className="p-1.5 text-slate-300 hover:text-white hover:bg-slate-800 rounded-md"
                aria-label="Close"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Conversation Body */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50">
            {error && (
              <div className="p-2.5 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg">
                {error}
              </div>
            )}

            {/* Personalized Summary Card */}
            {loadingInit && !summaryData ? (
              <div className="bg-white border border-slate-200 rounded-xl p-4 text-xs text-slate-500">
                Loading your personalized onboarding summary...
              </div>
            ) : (
              summaryData && (
                <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-xs space-y-2.5">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                    <span className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
                      <Bot className="w-3.5 h-3.5 text-slate-700" />
                      Your Onboarding Summary
                    </span>
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Live Status
                    </span>
                  </div>
                  <div className="text-xs text-slate-700 whitespace-pre-line leading-relaxed">
                    {summaryData.summary}
                  </div>
                  {summaryData.quick_actions?.length > 0 && (
                    <div className="pt-1 flex flex-wrap gap-1.5">
                      {summaryData.quick_actions.map((act, idx) => (
                        <button
                          key={idx}
                          onClick={() => onNavigateTab?.(act.tab)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800"
                        >
                          {act.label}
                          <ArrowRight className="w-3 h-3" />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )
            )}

            {/* Collapsible Predefined Questions */}
            {summaryData?.predefined_questions?.length > 0 && (
              <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setShowSuggestions((s) => !s)}
                  className="w-full px-3.5 py-2 flex items-center justify-between text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <span>Quick Questions ({summaryData.predefined_questions.length})</span>
                  {showSuggestions ? (
                    <ChevronUp className="w-3.5 h-3.5 text-slate-400" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
                  )}
                </button>
                {showSuggestions && (
                  <div className="px-3 pb-3 pt-1 flex flex-wrap gap-1.5 border-t border-slate-100">
                    {summaryData.predefined_questions.map((q) => (
                      <button
                        key={q}
                        disabled={sending}
                        onClick={() => sendMessage(q)}
                        className="text-left px-2.5 py-1 text-[11px] bg-slate-50 border border-slate-200 text-slate-700 rounded-full hover:bg-slate-900 hover:text-white hover:border-slate-900 transition-colors disabled:opacity-50"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Conversation History */}
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[88%] px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-line shadow-xs ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white rounded-2xl rounded-br-sm'
                      : 'bg-white border border-slate-200 text-slate-800 rounded-2xl rounded-bl-sm'
                  }`}
                >
                  {m.content}
                </div>
                {m.role === 'assistant' && m.quick_actions?.length > 0 && (
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {m.quick_actions.map((act, idx) => (
                      <button
                        key={idx}
                        onClick={() => onNavigateTab?.(act.tab)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium bg-sky-50 text-sky-800 border border-sky-200 rounded-md hover:bg-sky-100"
                      >
                        {act.label}
                        <ArrowRight className="w-3 h-3" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div className="flex items-start">
                <div className="bg-white border border-slate-200 rounded-2xl rounded-bl-sm px-3.5 py-2.5 text-xs text-slate-500">
                  Checking your onboarding records...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Input Bar */}
          <form onSubmit={handleSubmit} className="p-3 bg-white border-t border-slate-200 flex items-center gap-2 shrink-0">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about your documents, tasks, or schedule..."
              disabled={sending}
              className="flex-1 px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:bg-white focus:ring-2 focus:ring-slate-900"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="p-2 bg-slate-900 text-white rounded-lg hover:bg-slate-800 disabled:opacity-40"
              aria-label="Send"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
