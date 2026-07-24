import json
import logging
import re
from datetime import datetime, timezone


class RedactingFilter(logging.Filter):
    SENSITIVE_PATTERNS = [
        (re.compile(r"Authorization", re.I), "Authorization: [REDACTED]"),
        (re.compile(r"api_key", re.I), "api_key: [REDACTED]"),
        (re.compile(r"sk-or-v1-\w+"), "sk-or-v1-[REDACTED]"),
        (re.compile(r"AQ\.\w+"), "AQ.[REDACTED]"),
        (re.compile(r"eyJ\w+\.\w+\.\w+"), "[REDACTED_JWT]"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if hasattr(record, "msg") and isinstance(record.msg, str):
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                record.msg = pattern.sub(replacement, record.msg)
        if record.args and isinstance(record.args, dict):
            record.args = {
                k: self._redact_value(v) for k, v in record.args.items()
            }
        return True

    def _redact_value(self, value):
        if isinstance(value, str):
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                value = pattern.sub(replacement, value)
        return value


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.msg,
        }
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


def setup_logging():
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    handler.addFilter(RedactingFilter())
    root_logger.addHandler(handler)

    uvicorn_loggers = ["uvicorn", "uvicorn.access", "uvicorn.error"]
    for logger_name in uvicorn_loggers:
        logging.getLogger(logger_name).handlers = []
        logging.getLogger(logger_name).addHandler(handler)
        logging.getLogger(logger_name).addFilter(RedactingFilter())
