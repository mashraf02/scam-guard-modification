"""JSON log formatter. Kept free of Django/DRF imports because logging is configured before apps load."""
import json
import logging
import time


class JsonFormatter(logging.Formatter):
    def format(self, record):
        base = {
            "ts": round(time.time(), 3), "level": record.levelname, "logger": record.name,
            "msg": record.getMessage(), "request_id": getattr(record, "request_id", None),
        }
        if record.exc_info:
            base["exc"] = self.formatException(record.exc_info)
        return json.dumps(base, ensure_ascii=False)
