import { useState, useCallback, useRef } from 'react';
import type { ChatMessage, SourceInfo } from '../types';

const API_BASE = '';

// ===== 辅助：保存消息到后端 =====
async function saveMsg(userId: number | null, sessionName: string, role: string, content: string) {
  if (!userId || !content) return;
  try {
    await fetch(`/save_session_message?user_id=${userId}&session_name=${encodeURIComponent(sessionName)}&role=${role}&content=${encodeURIComponent(content)}`, {
      method: 'POST',
    });
  } catch { /* 静默失败 */ }
}

export function useSSE() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const userIdRef = useRef<number | null>(null);
  const sessionRef = useRef<string>('今天');

  const setUserId = useCallback((id: number | null) => {
    userIdRef.current = id;
  }, []);

  const setSession = useCallback((name: string) => {
    sessionRef.current = name;
  }, []);

  const sendMessage = useCallback(async (query: string) => {
    if (!query.trim()) return;

    const sessionName = sessionRef.current;
    const uid = userIdRef.current;

    // 添加用户消息
    const userMsg: ChatMessage = { role: 'user', content: query };
    const assistantMsg: ChatMessage = { role: 'assistant', content: '', isStreaming: true, sources: [] };
    setMessages(prev => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const response = await fetch('/stream_ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query,
          k: 3,
          user_id: userIdRef.current,
          history: [],
        }),
        signal: controller.signal,
      });

      if (!response.ok) throw new Error(`HTTP ${response.status}`);

      const reader = response.body?.getReader();
      if (!reader) throw new Error('No response body');

      const decoder = new TextDecoder();
      let buffer = '';
      let fullContent = '';
      let sources: SourceInfo[] = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const event = JSON.parse(line);

            if (event.type === 'metadata') {
              sources = event.sourses || [];
            } else if (event.type === 'token') {
              fullContent += event.data;
              setMessages(prev => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last && last.role === 'assistant') {
                  updated[updated.length - 1] = { ...last, content: fullContent };
                }
                return updated;
              });
            }
          } catch {
            // 忽略非 JSON 行
          }
        }
      }

      // 流结束，追加来源
      if (sources.length > 0) {
        const sourceText = '\n\n📕**参考来源：**\n' + sources.slice(0, 3).map(
          s => s.title ? `- [${s.category}] ${s.title}` : `- [${s.category}] 相关知识`
        ).join('\n');
        fullContent += sourceText;
      }

      setMessages(prev => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last && last.role === 'assistant') {
          updated[updated.length - 1] = { ...last, content: fullContent, isStreaming: false, sources };
        }
        return updated;
      });

      // 🔑 持久化：保存到后端
      await saveMsg(uid, sessionName, 'user', query);
      await saveMsg(uid, sessionName, 'assistant', fullContent);

    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return;
      setMessages(prev => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last && last.role === 'assistant') {
          updated[updated.length - 1] = {
            ...last,
            content: `❌ 请求失败: ${err instanceof Error ? err.message : '未知错误'}`,
            isStreaming: false,
          };
        }
        return updated;
      });
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
    }
  }, []);

  // ===== 文件上传 + 流式生成计划 =====
  const uploadFile = useCallback(async (file: File) => {
    const userMsg: ChatMessage = { role: 'user', content: `📎 上传文件: ${file.name}` };
    const assistantMsg: ChatMessage = { role: 'assistant', content: '', isStreaming: true };
    setMessages(prev => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('user_id', String(userIdRef.current ?? ''));
      formData.append('user_goal', '');

      const response = await fetch('/generate_plan', {
        method: 'POST',
        body: formData,
        signal: controller.signal,
      });

      if (!response.ok) throw new Error(`HTTP ${response.status}`);

      const reader = response.body?.getReader();
      if (!reader) throw new Error('No response body');

      const decoder = new TextDecoder();
      let buffer = '';
      let fullContent = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const event = JSON.parse(line);
            if (event.type === 'token') {
              fullContent += event.data;
              setMessages(prev => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last && last.role === 'assistant') {
                  updated[updated.length - 1] = { ...last, content: fullContent };
                }
                return updated;
              });
            } else if (event.type === 'error') {
              fullContent = `❌ ${event.data}`;
            }
          } catch { /* skip */ }
        }
      }

      setMessages(prev => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last && last.role === 'assistant') {
          updated[updated.length - 1] = { ...last, content: fullContent || '(未收到回答)', isStreaming: false };
        }
        return updated;
      });
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return;
      setMessages(prev => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last && last.role === 'assistant') {
          updated[updated.length - 1] = { ...last, content: `❌ 上传失败: ${err instanceof Error ? err.message : '未知错误'}`, isStreaming: false };
        }
        return updated;
      });
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
    }
  }, []);

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  return {
    messages,
    isStreaming,
    sendMessage,
    uploadFile,
    stopStreaming,
    clearMessages,
    setMessages,
    setUserId,
    setSession,
  };
}
