"""Structured delivery-action counterpart to the frozen execute_python call."""
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request


def main():
    args=json.loads(sys.stdin.buffer.read())
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    assert cfg["LLM_MODEL"]==args["model"]
    tool=dict(name="submit_artifact_patch",description="Submit concrete executable changes to the owned Office files, one mutation per target.",
              parameters=dict(type="object",properties=dict(edits=dict(type="array",items=dict(type="object",
                  properties=dict(target=dict(type="string"),mutation=dict(type="string",description="Python function body for mutate(obj, source_dir, target); modify obj with an actual requested change.")),
                  required=["target","mutation"]))),required=["edits"]))
    body=json.dumps(dict(model=args["model"],messages=args["history"],stream=False,tools=[dict(type="function",function=tool)],
               tool_choice=dict(type="function",function=dict(name=tool["name"])),max_tokens=12000,thinking={"type":"disabled"})).encode()
    req=urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/")+"/chat/completions",data=body,headers={
        "Content-Type":"application/json","Authorization":"Bearer "+cfg["LLM_API_KEY"]})
    for i in range(3):
        try:
            with urllib.request.urlopen(req,timeout=240) as response:
                obj=json.load(response)
            break
        except urllib.error.HTTPError as exc:
            if i==2 or exc.code not in (408,429,500,502,503,504):raise
        except OSError:
            if i==2:raise
        time.sleep(5*(i+1))
    calls=obj["choices"][0]["message"].get("tool_calls") or []
    raw=calls[0]["function"]["arguments"] if calls and calls[0]["function"]["name"]==tool["name"] else "{}"
    sys.stdout.buffer.write(json.dumps([raw,obj.get("usage")]).encode("ascii"))


if __name__=="__main__":
    main()
