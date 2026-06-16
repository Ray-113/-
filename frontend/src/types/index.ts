// ========== 消息类型 ==========
export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  sources?: SourceInfo[];
  isStreaming?: boolean;
}

export interface SourceInfo {
  title?: string;
  category: string;
  content: string;
  similarity: number;
}

// ========== SSE 事件 ==========
export interface SSEMetadata {
  type: 'metadata';
  sourses: SourceInfo[];
  has_safety_warning: boolean;
}

export interface SSEToken {
  type: 'token';
  data: string;
}

export type SSEEvent = SSEMetadata | SSEToken;

// ========== 账号 ==========
export interface UserInfo {
  user_id: number;
  username: string;
}

export interface SessionInfo {
  name: string;
  label: string;
}

// ========== API 响应 ==========
export interface ApiResponse<T = unknown> {
  success: boolean;
  error?: string;
  data?: T;
}
