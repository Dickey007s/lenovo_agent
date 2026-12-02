"""Choose which authorized facts to read before considering another judgment agent."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from . import demo2_evidence_certainty as cert

ROLE="岗位"
ROW="整行原文"
REPEAT="同资料再读"
FIELDS=("软件权限空间","独立工位")


class Experiment:
    def __init__(self,worlds,actions,fields):
        self.worlds=worlds
        self.actions=tuple(actions)
        self.fields=tuple(fields)
        self.start=tuple(range(len(worlds)))
        if not worlds or not fields or len(set(actions))!=len(actions):
            raise ValueError("empty model or duplicate observation")

    def determined(self,ids):
        first=self.worlds[ids[0]]["out"]
        return {f:first[f] for f in self.fields if all(self.worlds[i]["out"][f]==first[f] for i in ids)}

    @lru_cache(maxsize=None)
    def split(self,ids,action):
        result={}
        for i in ids:
            v=self.worlds[i]["observations"][action]
            result.setdefault(v,[]).append(i)
        return {o:tuple(s) for o,s in result.items()}

    @lru_cache(maxsize=None)
    def optimal(self,ids,b):
        stop=len(self.determined(ids))
        best=(stop,None)
        if b>0 and stop<len(self.fields):
            for a in self.actions:
                parts=self.split(ids,a)
                if len(parts)==1: continue
                v=min(self.optimal(s,b-1)[0] for s in parts.values())
                if v>best[0]: best=(v,a)
        return best

    def edges(self,ids):
        # Unit prior on the declared finite worlds, identical hypotheses are not merged.
        multiplicities=Counter(tuple(str(self.worlds[i]["out"][f]) for f in self.fields) for i in ids)
        return (len(ids)**2-sum(m*m for m in multiplicities.values()))//2

    def choose(self,mode,ids,b):
        if not b or len(self.determined(ids))==len(self.fields): return None
        if mode=="lookahead":
            v,_=self.optimal(ids,b)
            return next(self.optimal(ids,h)[1] for h in range(b+1) if self.optimal(ids,h)[0]==v)
        best,action=0,None
        for a in self.actions:
            parts=self.split(ids,a)
            if len(parts)==1: continue
            if mode=="immediate":
                score=min(len(self.determined(s)) for s in parts.values())-len(self.determined(ids))
            elif mode=="ec2":
                # Expected reduction of cross-class edge mass. Common constant factors cancel.
                score=self.edges(ids)*len(ids)-sum(len(s)*self.edges(s) for s in parts.values())
            else: raise ValueError(mode)
            if score>best: best,action=score,a
        return action

    def follow(self,mode,b,i):
        ids=self.start
        path=[]
        while b>len(path):
            a=self.choose(mode,ids,b-len(path))
            if a is None: break
            o=self.worlds[i]["observations"][a]
            ids=self.split(ids,a)[o]
            path.append((a,o))
        return path,self.determined(ids)

    def fixed(self,b):
        best=(-1,())
        for k in range(min(b,len(self.actions))+1):
            for seq in combinations(self.actions,k):
                groups=[self.start]
                for a in seq: groups=[s for g in groups for s in self.split(g,a).values()]
                v=min(len(self.determined(g)) for g in groups)
                if v>best[0]: best=(v,seq)
        return best

    def frontier(self,b):
        v,seq=self.fixed(b)
        arms={"固定查项":{"guaranteed":v,"worst_reads":len(seq),"order":seq}}
        for mode in ("immediate","ec2","lookahead"):
            all_paths=[self.follow(mode,b,i) for i in self.start]
            for i,(_,certified) in enumerate(all_paths):
                assert all(v==self.worlds[i]["out"][f] for f,v in certified.items())
            arms[mode]={"guaranteed":min(len(c) for _,c in all_paths),"worst_reads":max(len(p) for p,_ in all_paths),
                        "first":self.choose(mode,self.start,b)}
        assert arms["lookahead"]["guaranteed"]==self.optimal(self.start,b)[0]
        return arms

    def advice(self,b,*,verified_domain,ids=None):
        if type(b) is not int or b<0: raise ValueError("invalid observation budget")
        if not verified_domain: return {"status":"域未核实","certified":{},"next":None}
        ids=self.start if ids is None else tuple(ids)
        if not ids: return {"status":"证据不一致","certified":{},"next":None}
        known=self.determined(ids)
        nxt=self.choose("lookahead",ids,b)
        return {"status":"已确定" if len(known)==len(self.fields) else "可继续查证" if nxt else "本预算无法保证新增",
                "certified":known,"next":nxt}


def model(bulk=False):
    ws=[]
    for role in cert.study.ROLES.values():
        for w in cert.worlds(role):
            obs={ROLE:role,**w["facts"],REPEAT:"原证据无变化"}
            obs[ROW]=(role,*(w["facts"][k] for k in cert.FLAGS))
            ws.append({"observations":obs,"out":w["out"]})
    return Experiment(ws,([ROW] if bulk else [])+[ROLE,*cert.FLAGS,REPEAT],FIELDS)


def run():
    hashes,cases=cert.study.inputs()
    c=cases["roster_original"]
    out={}
    for bulk,label in ((False,"individual"),(True,"whole_row_allowed")):
        e=model(bulk)
        paths={}
        for n,role in cert.study.ROLES.items():
            note=set(c["sources"][f"R{n}"]["特殊备注"].split("、"))-{""}
            assert note<=set(cert.PHRASES)
            key=(role,*(p in note for p in cert.PHRASES))
            i=next(i for i in e.start if e.worlds[i]["observations"][ROW]==key)
            visits,fields=e.follow("lookahead",3,i)
            assert all(cert.study.equivalent(fields[f],c["gold"][f"R{n}.{f}"]) for f in FIELDS)
            paths[f"R{n}"]={"visits":visits,"fields":fields}
        out[label]={"frontier":{b:e.frontier(b) for b in range(5)},"archived_rows":paths}
    return {"scope":"Finite research replay; one read is one authorized observation, not a model call or human time. Individual observations require explicit authority; do not split an unauthorized row. Open domains cannot certify values.", "source_hashes":hashes,"results":out}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    args=p.parse_args()
    cert.study.save(args.output,run())
