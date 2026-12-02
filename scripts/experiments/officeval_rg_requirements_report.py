"""Render all verified, contradicted and unresolved requirements, including unchanged ones."""
import json
from pathlib import Path
import sys


def read(p):
    return json.loads(p.read_bytes())


def cell(s):
    return str(s).replace("|","\\|").replace("\n"," ")


def main(root, dest):
    states = {"pass":"通过","fail":"缺项","unknown":"待核"}
    m = read(root/"manifest.json")
    out = ["# 20 题要求级验收清单", "",
           "每行是一项检查，不是一个任务分。待核不等于做错，也不等于做对。"
           "文件结构检查与内容检查分别列出。末列只列相对初稿改变的观测值。", ""]
    for k in m["tasks"]:
        rows = read(root/"audit"/(k+".json"))
        routes = {a:{x["id"]:x for x in read(root/a/k/"after.json")} for a in "BSD"}
        out += [f"## {k[-3:]} · {m['contracts'][k]['kind']}", "",
                "|要求（目标文件）|初稿|初稿实测|B / S / D|发生变化的实测|",
                "|---|---|---|---|---|"]
        for row in rows:
            same = {}
            for a, outcomes in routes.items():
                other = outcomes[row["id"]]["observed"]
                if other != row["observed"]:
                    same.setdefault(other,[]).append(a)
            final = " / ".join(states[outcomes[row["id"]]["state"]] for outcomes in routes.values())
            changes = "；".join("".join(arms)+": "+str(value) for value,arms in same.items()) or "同初稿"
            cols = [f"{row['goal']}（{row['target']}）", states[row["state"]],row["observed"],final,changes]
            out.append("|"+"|".join(cell(x) for x in cols)+"|")
        out.append("")
    with dest.open("x",encoding="utf8") as f:
        f.write("\n".join(out)+"\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
