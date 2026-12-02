"""Single forced declarative chart-binding call; never executes returned data."""
import json
from pathlib import Path
import time
import urllib.error
import urllib.request


TOOL = "submit_chart_bindings"
FIELDS = ("id", "kind", "source_sheet", "categories", "values", "target_sheet", "anchor")


def ask_bind(model, history):
    cfg = dict(line.split("=", 1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
               if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")))
    cfg = {k:v.strip().strip("\"'") for k,v in cfg.items()}
    if model != cfg["LLM_MODEL"]:
        raise ValueError("requested model differs from office experiment configuration")
    action = dict(type="object", properties={k:{"type":"string"} for k in FIELDS},
                  required=list(FIELDS), additionalProperties=False)
    tool = dict(name=TOOL, description="Bind each assigned chart to worksheet data and placement. Return data only.",
                parameters=dict(type="object", properties={"actions":{"type":"array","items":action}},
                                required=["actions"], additionalProperties=False))
    body = dict(model=model, messages=history, stream=False, tools=[dict(type="function",function=tool)],
                tool_choice=dict(type="function",function=dict(name=TOOL)), max_tokens=12000,
                thinking={"type":"disabled"})
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/")+"/chat/completions",
                                 data=json.dumps(body).encode(), headers={"Content-Type":"application/json",
                                 "Authorization":"Bearer "+cfg["LLM_API_KEY"]})
    for i in range(3):
        try:
            with urllib.request.urlopen(req,timeout=240) as response:
                obj=json.load(response)
            break
        except urllib.error.HTTPError as exc:
            if i==2 or exc.code not in (408,429,500,502,503,504):
                raise
        except OSError:
            if i==2:
                raise
        time.sleep(5*(i+1))
    calls=obj["choices"][0]["message"].get("tool_calls") or []
    fn=calls[0].get("function",{}) if len(calls)==1 and calls[0].get("type")=="function" else {}
    raw=fn.get("arguments") if fn.get("name")==TOOL else None
    return (raw if isinstance(raw,str) else "{}"), obj.get("usage")
