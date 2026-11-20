"""A materials session as JSON, so callers can keep it on disk (the test app keeps it in memory).

Embeddings are numpy unit vectors in memory and plain lists in JSON.
"""

import json

import numpy as np


def new_state() -> dict:
    return {"zones": {}, "items": []}


def dumps(state: dict) -> str:
    items = [{**it, "emb": None if it.get("emb") is None else [round(float(v), 5) for v in it["emb"]]}
             for it in state["items"]]
    return json.dumps({"zones": state["zones"], "items": items})


def loads(text: str) -> dict:
    raw = json.loads(text)
    for it in raw.get("items", []):
        if it.get("emb") is not None:
            it["emb"] = np.asarray(it["emb"], dtype=np.float32)
    return {"zones": raw.get("zones", {}), "items": raw.get("items", [])}
