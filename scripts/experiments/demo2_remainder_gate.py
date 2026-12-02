"""One real split on a frozen input, and a controlled model-response intervention; never dispatch."""
import argparse
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from services.api.app.application import minutes_splitter as ms
from services.api.app.config import get_settings
from services.api.app.main import create_app


def main(path):
    source = Path(__file__).with_name("demo2_delivery_groups.json")
    spec = json.loads(source.read_bytes())
    clauses = [c["text"] for c in spec["clauses"]]
    end = spec["grouped"]["closing"]
    text = "\n".join(["周会交接记录", *clauses, end])
    cfg = get_settings()
    if cfg.state_store_mode != "memory" or not cfg.llm_api_key or not cfg.llm_base_url:
        raise ValueError("requires memory state and configured provider")
    base = {"title":"周会交接摘要","instruction":"核对摘要的三项原文",
            "source_quote":end.split("；")[0],"member_quotes":clauses[:3]}
    extra = {"title":"招聘学历摘录","instruction":clauses[3],"source_quote":clauses[3]}
    record = dict(input_sha256=hashlib.sha256(text.encode()).hexdigest(),
                  splitter_sha256=hashlib.sha256(Path(ms.__file__).read_bytes()).hexdigest(),
                  model=cfg.llm_model, attempts=[])
    with path.open("x",encoding="utf8") as f, TestClient(create_app(),headers={"x-user-id":"qa-remainder"}) as client:
        def save(label):
            r=client.post("/v1/harness/minutes/split",json={"minutes":text})
            record["attempts"].append(dict(condition=label,http=r.status_code,public_response=r.json()))
        record["before"]=client.get("/v1/harness/runs").raise_for_status().json()
        save("configured provider, untouched source")
        original = httpx.AsyncClient
        for label, items in [("fixed complete proposal",[base,extra]),("same proposal minus independent item",[base])]:
            transport = httpx.MockTransport(lambda _:httpx.Response(200,json={"choices":[
                {"message":{"content":json.dumps({"todos":items},ensure_ascii=False)}}]}))
            with patch.object(ms.httpx,"AsyncClient",lambda **kw:original(transport=transport, **kw)):
                save(label)
        record["after"]=client.get("/v1/harness/runs").raise_for_status().json()
        json.dump(record,f,ensure_ascii=False,indent=2)
    print([(r["condition"],r["http"]) for r in record["attempts"]])
    assert record["before"]==record["after"]=={"runs":[]}
    live,good,bad=record["attempts"]
    assert live["http"]==200 and live["public_response"]["method"]=="model"
    tasks=live["public_response"]["todos"]
    assert len(tasks)==2 and any(t["member_quotes"]==clauses[:3] for t in tasks)
    assert any(t["source_quote"]==clauses[3] and not t["member_quotes"] for t in tasks)
    assert good["http"]==200 and [t["source_quote"] for t in good["public_response"]["todos"]]==[base["source_quote"],extra["source_quote"]]
    assert bad["http"]==422 and "另交" in bad["public_response"]["detail"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_output",type=Path)
    main(parser.parse_args().new_output)
