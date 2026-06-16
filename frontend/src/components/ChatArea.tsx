import { useEffect, useRef } from 'react';
import ChatMessage from './ChatMessage';
import type { ChatMessage as ChatMessageType } from '../types';

interface Props {
  messages: ChatMessageType[];
  isStreaming: boolean;
  onQuickPrompt: (query: string) => void;
}

export default function ChatArea({ messages, isStreaming, onQuickPrompt }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6">
      <div className="max-w-3xl mx-auto">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-400 mt-32">
            <div className="text-6xl mb-6">🏋️</div>
            <h2 className="text-xl font-semibold text-gray-600 mb-2">今天练什么？我来帮你！</h2>
            <p className="text-sm mb-8">专业健身知识库，覆盖动作要领、营养方案、训练计划</p>
            <div className="grid grid-cols-2 gap-3 w-full max-w-md">
              {['杠铃卧推的正确姿势？', '增肌期怎么安排饮食？', '新手一周练几次合适？', '深蹲膝盖痛怎么办？'].map((q) => (
                <button
                  key={q}
                  className="text-left text-sm px-4 py-3 rounded-xl border border-gray-200 hover:border-primary hover:bg-primary/5 transition-colors text-gray-600"
                  onClick={() => onQuickPrompt(q)}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg, i) => (
              <ChatMessage key={i} message={msg} />
            ))}
            {isStreaming && messages[messages.length - 1]?.content === '' && (
              <div className="flex items-center gap-2 text-gray-400 text-sm pl-10">
                <span className="animate-bounce">●</span>
                <span className="animate-bounce delay-100">●</span>
                <span className="animate-bounce delay-200">●</span>
              </div>
            )}
          </>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
