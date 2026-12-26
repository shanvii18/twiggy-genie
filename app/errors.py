"""One error shape for REST and, later, MCP: {code, message, details}."""
import json


class ServiceError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False)

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}
