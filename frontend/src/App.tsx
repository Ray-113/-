import { useState, useCallback, useRef } from 'react';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import ChatInput from './components/ChatInput';
import LoginForm from './components/LoginForm';
import { useSSE } from './hooks/useSSE';
import type { UserInfo, ChatMessage } from './types';

const API_BASE = '';  // Vite proxy 自动转发

export default function App() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [activeSession, setActiveSession] = useState('今天');
  const { messages, isStreaming, sendMessage, uploadFile, stopStreaming, clearMessages, setMessages, setUserId, setSession } = useSSE();

  // per-session 消息缓存
  const cacheRef = useRef<Map<string, ChatMessage[]>>(new Map());

  // ===== 登录/注册 =====

  // ===== 登录/注册 =====
  const handleLogin = useCallback(async (username: string, password: string): Promise<boolean> => {
    const res = await fetch('/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();
    if (data.success) {
      setUser({ user_id: data.user_id, username: data.username });
      setUserId(data.user_id);
      setSession('今天');
      loadSessionHistory(data.user_id, '今天');
      return true;
    }
    return false;
  }, [setUserId]);

  const handleRegister = useCallback(async (username: string, password: string): Promise<boolean> => {
    const res = await fetch('/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();
    return data.success;
  }, []);

  const loadSessionHistory = async (uid: number, sessionName: string) => {
    try {
      const res = await fetch(`/get_session_history?user_id=${uid}&session_name=${encodeURIComponent(sessionName)}`, {
        method: 'POST',
      });
      const data = await res.json();
      if (data.success && data.history) {
        setMessages(data.history.map((m: { role: string; content: string }) => ({
          role: m.role as 'user' | 'assistant',
          content: m.content,
        })));
      } else {
        setMessages([]);
      }
    } catch {
      setMessages([]);
    }
  };

  // ===== 会话切换 =====
  const handleSessionChange = useCallback((name: string) => {
    if (name === activeSession) return;  // 同会话不切换
    stopStreaming();                      // 先中断当前流
    // 缓存当前会话的消息
    cacheRef.current.set(activeSession, [...messages]);
    setActiveSession(name);
    setSession(name);

    // 优先从缓存恢复
    const cached = cacheRef.current.get(name);
    if (cached && cached.length > 0) {
      setMessages(cached);
    } else if (user) {
      setMessages([]);
      loadSessionHistory(user.user_id, name);
    } else {
      setMessages([]);
    }
  }, [user, activeSession, messages, setSession, setMessages, stopStreaming]);

  const handleNewChat = useCallback(() => {
    clearMessages();
    setActiveSession('今天');
  }, [clearMessages]);

  const handleLogout = useCallback(() => {
    setUser(null);
    setUserId(null);
    clearMessages();
  }, [clearMessages, setUserId]);

  // ===== 未登录 =====
  if (!user) {
    return <LoginForm onLogin={handleLogin} onRegister={handleRegister} />;
  }

  // ===== 已登录：主界面 =====
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar
        user={user}
        sessions={[]}
        activeSession={activeSession}
        onSessionChange={handleSessionChange}
        onNewChat={handleNewChat}
        onLogout={handleLogout}
      />
      <div className="flex-1 flex flex-col min-w-0">
        <ChatArea messages={messages} isStreaming={isStreaming} onQuickPrompt={sendMessage} />
        <ChatInput
          onSend={sendMessage}
          onStop={stopStreaming}
          onFileUpload={uploadFile}
          isStreaming={isStreaming}
        />
      </div>
    </div>
  );
}
