# ================账号系统==============
import sqlite3
from typing import List, Dict, Optional
import bcrypt
from app.config import settings
from app.logger import logger

DB_PATH = settings.DB_NAME

def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # 启用 WAL 模式
    return conn

def init_db():
    """初始化数据库表"""
    conn = get_db()
    try:
        # 用户表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 会话表
        conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(user_id, session_name)
        )
    """)
    
        # 消息表
        conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
        """)
        # 用户任务状态表
        conn.execute("""
        CREATE TABLE IF NOT EXISTS user_states (
            user_id INTEGER PRIMARY KEY,
            task_name TEXT,
            task_step INTEGER,
            collected_data TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
        # 用户文件表（存储最近上传的文件内容）
        conn.execute("""
        CREATE TABLE IF NOT EXISTS user_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            file_name TEXT NOT NULL,
            file_content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
        
        conn.commit()
        logger.info("数据库初始化完成")
    finally:
        conn.close()

# ========== 用户操作 ==========

def create_user(username: str, password: str) -> Optional[int]:
    try:
        conn = get_db()
        try:
            hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
            cursor = conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, hashed.decode("utf-8"))
            )
            user_id = cursor.lastrowid
            conn.commit()
            return user_id
        finally:
            conn.close()
    except sqlite3.IntegrityError:
        return None
    except Exception as e:
        logger.error(f"创建用户失败: {e}")
        return None

def get_user(username: str, password: str) -> Optional[Dict]:
    try:
        conn = get_db()
        try:
            cursor = conn.execute(
                "SELECT id, username, password, created_at FROM users WHERE username = ?",
                (username,)
            )
            user = cursor.fetchone()
            if user and bcrypt.checkpw(password.encode("utf-8"), user["password"].encode("utf-8")):
                return {"id": user["id"], "username": user["username"], "created_at": user["created_at"]}
            return None
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"获取用户失败: {e}")
        return None

def get_user_by_id(user_id: int) -> Optional[Dict]:
    try:
        conn = get_db()
        try:
            cursor = conn.execute(
                "SELECT id, username FROM users WHERE id = ?",
                (user_id,)
            )
            user = cursor.fetchone()
            return dict(user) if user else None
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"获取用户失败: {e}")
        return None

# ========== 消息操作 ==========

async def save_message(user_id: int, role: str, content: str):
    """保存消息到数据库"""
    try:
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)",
                (user_id, role, content)
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"保存消息失败: {e}")

def load_messages(user_id: int, limit: int = 50) -> List[Dict]:
    try:
        conn = get_db()
        try:
            cursor = conn.execute(
                """
                SELECT role, content, timestamp 
                FROM messages 
                WHERE user_id = ? 
                ORDER BY timestamp ASC
                LIMIT ?
                """,
                (user_id, limit)
            )
            messages = [dict(row) for row in cursor.fetchall()]
            return messages
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"加载消息失败: {e}")
        return []

def clear_user_messages(user_id: int):
    try:
        conn = get_db()
        try:
            conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"清空消息失败: {e}")

def get_or_create_session(user_id: int, session_name: str) -> int:
    """获取或创建会话，返回 session_id"""
    conn = get_db()
    try:
        # 先查是否存在
        cursor = conn.execute(
            "SELECT id FROM sessions WHERE user_id = ? AND session_name = ?",
            (user_id, session_name)
        )
        row = cursor.fetchone()
        
        if row:
            session_id = row["id"]
        else:
            # 不存在则创建
            cursor = conn.execute(
                "INSERT INTO sessions (user_id, session_name) VALUES (?, ?)",
                (user_id, session_name)
            )
            session_id = cursor.lastrowid
            conn.commit()
        
        return session_id
    finally:
        conn.close()

def load_session_messages(user_id: int, session_id: int) -> List[Dict]:
    """加载某个会话的消息"""
    conn = get_db()
    try:
        cursor = conn.execute(
            """
            SELECT role, content, timestamp 
            FROM messages 
            WHERE user_id = ? AND session_id = ? 
            ORDER BY timestamp ASC
            """,
            (user_id, session_id)
        )
        messages = [dict(row) for row in cursor.fetchall()]
        return messages
    finally:
        conn.close()

def save_message_to_session(user_id: int, session_id: int, role: str, content: str):
    """保存消息到指定会话"""
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO messages (user_id, session_id, role, content) VALUES (?, ?, ?, ?)",
            (user_id, session_id, role, content)
        )
        conn.commit()
    finally:
        conn.close()


def get_user_state(user_id: int) -> Optional[Dict]:
    """获取用户当前任务状态"""
    conn = get_db()
    cursor = conn.execute(
        "SELECT task_name, task_step, collected_data FROM user_states WHERE user_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def save_user_state(user_id: int, task_name: str, task_step: int, collected_data: str):
    """保存用户任务状态"""
    conn = get_db()
    conn.execute(
        """
        INSERT INTO user_states (user_id, task_name, task_step, collected_data)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            task_name = excluded.task_name,
            task_step = excluded.task_step,
            collected_data = excluded.collected_data,
            updated_at = CURRENT_TIMESTAMP
        """,
        (user_id, task_name, task_step, collected_data)
    )
    conn.commit()
    conn.close()

def clear_user_state(user_id: int):
    """清除用户任务状态"""
    conn = get_db()
    conn.execute("DELETE FROM user_states WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()        

def save_user_file(user_id: int, file_name: str, file_content: str):
    """保存用户上传的文件内容（覆盖旧的）"""
    conn = get_db()
    # 先删除该用户之前的文件
    conn.execute("DELETE FROM user_files WHERE user_id = ?", (user_id,))
    # 再插入新文件
    conn.execute(
        "INSERT INTO user_files (user_id, file_name, file_content) VALUES (?, ?, ?)",
        (user_id, file_name, file_content)
    )
    conn.commit()
    conn.close()

def get_user_file(user_id: int) -> Optional[Dict]:
    """获取用户最近上传的文件"""
    conn = get_db()
    cursor = conn.execute(
        "SELECT file_name, file_content, created_at FROM user_files WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def delete_user_file(user_id: int):
    """删除用户上传的文件"""
    conn = get_db()
    conn.execute("DELETE FROM user_files WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()    