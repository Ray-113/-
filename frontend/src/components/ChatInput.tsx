import { useState, useRef, useEffect } from 'react';

interface Props {
  onSend: (query: string) => void;
  onStop: () => void;
  onFileUpload: (file: File) => void;
  isStreaming: boolean;
  disabled?: boolean;
}

export default function ChatInput({ onSend, onStop, onFileUpload, isStreaming, disabled }: Props) {
  const [input, setInput] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + 'px';
    }
  }, [input]);

  const handleSend = () => {
    if (!input.trim() || isStreaming) return;
    onSend(input.trim());
    setInput('');
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onFileUpload(file);
    e.target.value = '';
  };

  return (
    <div className="border-t border-gray-200 bg-white p-4">
      <div className="max-w-3xl mx-auto flex items-end gap-2">
        <input ref={fileInputRef} type="file" accept=".pdf,.txt,.docx" onChange={handleFile} className="hidden" />
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={isStreaming || disabled}
          className="p-2.5 rounded-xl border border-gray-300 text-gray-400 hover:text-primary hover:border-primary transition-colors flex-shrink-0 disabled:opacity-50"
          title="上传文件 (PDF/TXT)"
        >
          📎
        </button>
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="输入你的健身问题..."
          rows={1}
          disabled={disabled}
          className="flex-1 resize-none rounded-xl border border-gray-300 bg-gray-50 px-4 py-2.5 text-sm
                     focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20
                     disabled:opacity-50 disabled:cursor-not-allowed
                     placeholder:text-gray-400"
        />
        {isStreaming ? (
          <button
            onClick={onStop}
            className="px-4 py-2.5 rounded-xl bg-red-500 text-white text-sm font-medium
                       hover:bg-red-600 transition-colors flex-shrink-0"
          >
            ⏹ 停止
          </button>
        ) : (
          <button
            onClick={handleSend}
            disabled={!input.trim() || disabled}
            className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-medium
                       hover:bg-primary-hover transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex-shrink-0"
          >
            ↑ 发送
          </button>
        )}
      </div>
      <p className="text-center text-xs text-gray-400 mt-2">
        ChatRay 可能产生不准确信息，健身建议仅供参考
      </p>
    </div>
  );
}
