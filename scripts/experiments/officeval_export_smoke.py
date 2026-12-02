"""Live Docker acceptance test for benchmark artifact collection."""
import hashlib
from pathlib import Path
import tempfile
import uuid

from officeval_lab_suite import docker, collect

name = "ov-smoke-" + uuid.uuid4().hex
try:
    docker("run","-d","--name",name,"--network","none","--tmpfs","/out","officeval-lab:noble-v1","sleep","90").check_returncode()
    code = "from pathlib import Path; p=Path('/out'); (p/'sample.docx').write_bytes(b'probe'); (p/'link.pdf').symlink_to('/etc/passwd')"
    docker("exec","-i",name,"python3","-",data=code.encode()).check_returncode()
    with tempfile.TemporaryDirectory() as td:
        files = collect(name,Path(td))
        assert files == {"sample.docx":hashlib.sha256(b"probe").hexdigest()}
        assert (Path(td)/"sample.docx").read_bytes() == b"probe"
    print("tmpfs byte/hash round trip passed; symlink excluded")
finally:
    docker("rm","-f",name)
