"""Same frozen model_call and endpoint, via the Windows host's normal TLS stack."""
import json
from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    payload=json.loads(sys.stdin.buffer.read())
    assert payload["model"]==cfg["LLM_MODEL"]
    method=runpy.run_path("outputs/officeval-full-20261123/whole-single-v3/frozen-solver.py")
    ans=method["model_call"](cfg,payload["history"])
    sys.stdout.buffer.write(json.dumps(ans).encode("ascii"))
