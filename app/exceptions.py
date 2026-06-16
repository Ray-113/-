"""
自定义异常体系 — 告别裸 try/except
"""
from fastapi import HTTPException, status


class AppException(Exception):
    """应用基础异常"""
    def __init__(self, message: str, code: int = 500, detail: str = ""):
        self.message = message
        self.code = code
        self.detail = detail
        super().__init__(message)


class RetrievalError(AppException):
    """检索失败"""
    def __init__(self, message: str = "知识库检索失败"):
        super().__init__(message, code=500)


class LLMError(AppException):
    """LLM 调用失败"""
    def __init__(self, message: str = "AI 服务暂时不可用"):
        super().__init__(message, code=503)


class ValidationError(AppException):
    """输入验证失败"""
    def __init__(self, message: str):
        super().__init__(message, code=400)


class AuthError(AppException):
    """认证失败"""
    def __init__(self, message: str = "用户名或密码错误"):
        super().__init__(message, code=401)


def app_exception_to_http(exc: AppException) -> HTTPException:
    """将自定义异常转为 HTTP 异常"""
    return HTTPException(
        status_code=exc.code,
        detail={"error": exc.message, "detail": exc.detail} if exc.detail else exc.message,
    )
