def _query_value(value):
    return None if value.__class__.__module__ == "fastapi.params" else value
