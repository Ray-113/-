import { useState } from 'react';

interface Props {
  onLogin: (username: string, password: string) => Promise<boolean>;
  onRegister: (username: string, password: string) => Promise<boolean>;
}

export default function LoginForm({ onLogin, onRegister }: Props) {
  const [isLogin, setIsLogin] = useState(true);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPwd, setConfirmPwd] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    setError('');
    if (!username || !password) {
      setError('用户名和密码不能为空');
      return;
    }
    if (!isLogin && password !== confirmPwd) {
      setError('两次密码不一致');
      return;
    }

    setLoading(true);
    try {
      const ok = isLogin
        ? await onLogin(username, password)
        : await onRegister(username, password);
      if (!ok) setError(isLogin ? '用户名或密码错误' : '注册失败，用户名可能已存在');
    } catch {
      setError('连接服务器失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="w-full max-w-sm bg-white rounded-2xl shadow-sm border border-gray-200 p-8">
        <div className="text-center mb-8">
          <div className="text-5xl mb-4">💪</div>
          <h1 className="text-2xl font-bold text-gray-800">ChatRay</h1>
          <p className="text-sm text-gray-400 mt-1">健身知识助手</p>
        </div>

        <div className="space-y-4">
          <input
            type="text"
            placeholder="用户名"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
            className="w-full px-4 py-2.5 rounded-xl border border-gray-300 text-sm
                       focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
          />
          <input
            type="password"
            placeholder="密码"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
            className="w-full px-4 py-2.5 rounded-xl border border-gray-300 text-sm
                       focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
          />
          {!isLogin && (
            <input
              type="password"
              placeholder="确认密码"
              value={confirmPwd}
              onChange={(e) => setConfirmPwd(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
              className="w-full px-4 py-2.5 rounded-xl border border-gray-300 text-sm
                         focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
            />
          )}

          {error && <p className="text-red-500 text-xs text-center">{error}</p>}

          <button
            onClick={handleSubmit}
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-primary text-white font-medium text-sm
                       hover:bg-primary-hover transition-colors disabled:opacity-50"
          >
            {loading ? '请稍候...' : isLogin ? '登录' : '注册'}
          </button>
        </div>

        <p className="text-center text-xs text-gray-400 mt-6">
          {isLogin ? '还没有账号？' : '已有账号？'}
          <button
            onClick={() => { setIsLogin(!isLogin); setError(''); }}
            className="text-primary hover:underline ml-1"
          >
            {isLogin ? '去注册' : '去登录'}
          </button>
        </p>
      </div>
    </div>
  );
}
