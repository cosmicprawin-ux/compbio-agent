
"""Host-side file/effect policy for the isolated scientific assistant."""
from __future__ import annotations
import hashlib,json,os,uuid
from pathlib import Path
from dataclasses import dataclass,field

class PolicyError(ValueError): pass

@dataclass
class Policy:
    run_root: Path
    readable_roots: tuple[Path,...]
    allowed_actions: frozenset[str]=field(default_factory=lambda:frozenset({"inspect","prepare","status"}))
    network_hosts: frozenset[str]=field(default_factory=frozenset)
    authorized_plan_ids: frozenset[str]=field(default_factory=frozenset)
    max_read_bytes: int=262144

    def __post_init__(self):
        self.run_root=Path(self.run_root).resolve()
        self.run_root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.readable_roots=tuple(Path(p).resolve() for p in self.readable_roots)
        if self.max_read_bytes<1 or self.max_read_bytes>4_000_000: raise PolicyError("Read bound must be 1..4000000 bytes")

    def require(self,action):
        if action not in self.allowed_actions: raise PolicyError("Action is not authorized: "+action)

    def resolve_input(self,path):
        p=Path(path)
        if not p.is_absolute():
            if not self.readable_roots: raise PolicyError("No input root configured")
            p=self.readable_roots[0]/p
        p=p.resolve(strict=True)
        if not any(p.is_relative_to(r) for r in self.readable_roots):
            raise PolicyError("Input resolves outside configured read roots")
        if not p.is_file(): raise PolicyError("Input must be a regular file")
        return p

    def read_file(self,path):
        self.require("inspect")
        p=self.resolve_input(path)
        root=next(r for r in self.readable_roots if p.is_relative_to(r))
        parts=p.relative_to(root).parts
        if not parts: raise PolicyError("A file path is required")
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            for part in parts[:-1]:
                nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                os.close(fd);fd=nxt
            f=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                data=stream.read(self.max_read_bytes+1)
        finally: os.close(fd)
        truncated=len(data)>self.max_read_bytes
        data=data[:self.max_read_bytes]
        return p,data,{"bytes":info.st_size,"captured_bytes":len(data),"truncated":truncated,
                      "sha256":hashlib.sha256(data).hexdigest(),
                      "sha256_scope":"captured-prefix" if truncated else "complete-file"}

    def output(self,relative):
        q=Path(relative)
        if q.is_absolute() or ".." in q.parts: raise PolicyError("Output must be a relative path within the run")
        p=self.run_root/q
        parent=p.parent.resolve()
        if not parent.is_relative_to(self.run_root): raise PolicyError("Output parent escapes run root")
        if p.is_symlink(): raise PolicyError("Output symlink refused")
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.parent.resolve().is_relative_to(self.run_root): raise PolicyError("Output parent changed")
        return p

    def create_json(self,relative,value):
        p=self.output(relative)
        with p.open("x",encoding="utf-8") as f:json.dump(value,f,indent=2,ensure_ascii=False);f.write("\n")
        return p

def error_result(exc):
    return {"status":"error","error":str(exc),"error_type":type(exc).__name__,
            "native_status":"not-established","scientific_status":"unestablished"}
