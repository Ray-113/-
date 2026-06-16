import type { SessionInfo, UserInfo } from '../types';

interface Props {
  user: UserInfo | null;
  sessions: SessionInfo[];
  activeSession: string;
  onSessionChange: (name: string) => void;
  onNewChat: () => void;
  onLogout: () => void;
}

const SESSION_GROUPS = [
  { key: 'today', label: '今天', sessions: ['今天'] },
  { key: 'yesterday', label: '昨天', sessions: ['昨天'] },
  { key: 'week', label: '前七天', sessions: ['前七天'] },
  { key: 'earlier', label: '更早', sessions: ['更早'] },
];

export default function Sidebar({ user, sessions, activeSession, onSessionChange, onNewChat, onLogout }: Props) {
  return (
    <aside className="w-64 bg-sidebar border-r border-gray-200 h-screen flex flex-col flex-shrink-0">
      {/* Logo & 新对话 */}
      <div className="p-4 border-b border-gray-200">
        <h1 className="text-lg font-bold text-gray-800 flex items-center gap-2">
          <span className="text-xl">💪</span> ChatRay
        </h1>
        <button
          onClick={onNewChat}
          className="mt-3 w-full py-2 px-4 rounded-lg border border-gray-300 text-sm text-gray-600
                     hover:bg-gray-100 transition-colors text-left"
        >
          ＋ 新对话
        </button>
      </div>

      {/* 会话列表 */}
      <nav className="flex-1 overflow-y-auto p-3">
        {SESSION_GROUPS.map((group) => (
          <div key={group.key} className="mb-4">
            <p className="text-xs text-gray-400 font-medium px-3 mb-1.5 uppercase tracking-wider">
              {group.label}
            </p>
            {group.sessions.map((name) => (
              <button
                key={name}
                onClick={() => onSessionChange(name)}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm mb-0.5 transition-colors
                  ${activeSession === name
                    ? 'bg-primary/10 text-primary font-medium'
                    : 'text-gray-600 hover:bg-gray-200/60'
                  }`}
              >
                💬 {name === '今天' ? '今天的对话' : name === '昨天' ? '昨天的对话' : name === '前七天' ? '前七天的对话' : '更早的对话'}
              </button>
            ))}
          </div>
        ))}
      </nav>

      {/* 用户信息 & 退出 */}
      {user && (
        <div className="p-4 border-t border-gray-200">
          <div className="flex items-center gap-2 mb-2">
            <div className="w-7 h-7 rounded-full bg-gray-300 flex items-center justify-center text-xs">👤</div>
            <span className="text-sm text-gray-700 font-medium truncate">{user.username}</span>
          </div>
          <button
            onClick={onLogout}
            className="w-full py-1.5 text-xs text-gray-400 hover:text-red-500 transition-colors text-left"
          >
            退出登录
          </button>
        </div>
      )}
    </aside>
  );
}
