"""Bounded-cost /proc sampling: cached tree discovery and one RSS read per PID."""
from pathlib import Path


def identity(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().split(') ',1)[1].split()[19]
    except (FileNotFoundError,ProcessLookupError,IndexError):
        return None


class ProcessTreeSampler:
    def __init__(self,pid,discovery_seconds=.5):
        self.pid=pid
        self.discovery_seconds=discovery_seconds
        self.next_discovery=float('-inf')
        self.pids={pid:None}
        self.tree_scans=0
        self.status_reads=0

    def discover(self,now):
        stack=[self.pid]
        found={}
        while stack:
            pid=stack.pop()
            if pid in found:
                continue
            start=identity(pid)
            if start is None:
                continue
            found[pid]=start
            for children in Path(f'/proc/{pid}/task').glob('*/children'):
                try:
                    stack.extend(map(int,children.read_text().split()))
                except (FileNotFoundError,ProcessLookupError):
                    pass
        self.pids=found
        self.next_discovery=now+self.discovery_seconds
        self.tree_scans+=1

    def sample(self,now):
        if now>=self.next_discovery:
            self.discover(now)
        rss,high=0,0
        for pid,start in list(self.pids.items()):
            # A cached descendant PID can be reused after its original process exits.
            if pid!=self.pid and identity(pid)!=start:
                self.pids.pop(pid,None)
                continue
            try:
                fields=Path(f'/proc/{pid}/status').read_text().splitlines()
                self.status_reads+=1
                for line in fields:
                    if line.startswith('VmRSS:'):
                        rss+=int(line.split()[1])*1024
                    elif line.startswith('VmHWM:'):
                        high+=int(line.split()[1])*1024
            except (FileNotFoundError,ProcessLookupError):
                self.pids.pop(pid,None)
        return rss,high
