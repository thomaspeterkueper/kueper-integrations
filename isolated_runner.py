"""Rootless Podman execution prototype. No fallback to host execution."""
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

IMAGE = re.compile(r'[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}')

def command(image, source, argv, name):
    if not isinstance(image,str) or not IMAGE.fullmatch(image):
        raise ValueError('digest-pinned image required')
    if not isinstance(argv,list) or not argv or not all(isinstance(a,str) and a and '\x00' not in a for a in argv):
        raise ValueError('operator command required')
    source=Path(source).resolve(strict=True)
    if not source.is_dir() or ',' in str(source):
        raise ValueError('invalid candidate directory')
    return ['podman','run','--rm','--name',name,'--pull=never',
        '--network=none','--read-only','--cap-drop=ALL',
        '--security-opt=no-new-privileges','--userns=keep-id',
        '--pid=private','--ipc=private','--pids-limit=128',
        '--memory=2g','--cpus=2','--ulimit=nofile=1024:1024',
        '--http-proxy=false','--env=HOME=/tmp',
        '--tmpfs=/tmp:rw,nosuid,nodev,size=512m',
        '--mount',f'type=bind,src={source},dst=/source,ro=true',
        '--workdir=/tmp','--entrypoint=/bin/sh',image,
        '-c','mkdir /tmp/work && cp -R /source/. /tmp/work/ && cd /tmp/work && exec "$@"','runner',*argv]

def run(image,source,argv,timeout=300):
    if os.geteuid()==0:
        raise RuntimeError('rootless service account required')
    if type(timeout)!=int or not 1<=timeout<=1800:
        raise ValueError('invalid timeout')
    # Never mount the live clone or ledger. Caller supplies a disposable export.
    name='kueper-test-'+uuid.uuid4().hex
    cmd=command(image,source,argv,name)
    info=subprocess.run(['podman','info','--format','{{.Host.Security.Rootless}}'],
        capture_output=True,text=True,check=True,timeout=15)
    if info.stdout.strip()!='true':
        raise RuntimeError('rootless Podman required')
    with tempfile.TemporaryFile() as output:
        try:
            p=subprocess.run(cmd,stdout=output,stderr=subprocess.STDOUT,timeout=timeout)
            code=p.returncode
        except subprocess.TimeoutExpired:
            code=124
        finally:
            # Cleanup must succeed or operator must reconcile before another run.
            cleanup=subprocess.run(['podman','rm','--force','--ignore',name],
                capture_output=True,timeout=30)
            if cleanup.returncode:
                raise RuntimeError('container cleanup failed')
        output.seek(0)
        log=output.read(1024*1024+1)
    return dict(exit_code=code,log=log[:1024*1024],
                log_truncated=len(log)>1024*1024,scope='rootless-container',
                publication_authorized=False)
