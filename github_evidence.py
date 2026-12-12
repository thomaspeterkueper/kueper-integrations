"""Read-only GitHub evidence collector. Never dispatches or merges."""
import json, os, re, urllib.request, urllib.parse
from dataclasses import dataclass

@dataclass(frozen=True)
class Policy:
    checks: tuple # (app_id, check name)
    statuses: tuple = () # (creator login, context)
    def __post_init__(self):
        if not self.checks: raise ValueError('explicit required check policy needed')
        if len(set(self.checks)) != len(self.checks): raise ValueError('duplicate checks')

class GitHub:
    def __init__(self, repo, token=None):
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo): raise ValueError('invalid repo')
        self.base='https://api.github.com/repos/'+repo
        self.token=token
    def get(self,path):
        headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'noxia-integration-readonly'}
        if self.token: headers['Authorization']='Bearer '+self.token
        with urllib.request.urlopen(urllib.request.Request(self.base+path,headers=headers),timeout=20) as r: return json.load(r)
    def pages(self,path,key=None):
        result=[]
        for page in range(1,101):
            raw=self.get(path+('&' if '?' in path else '?')+f'per_page=100&page={page}')
            rows=raw[key] if key else raw
            result.extend(rows)
            if len(rows)<100: return result
        raise RuntimeError('pagination limit; evidence incomplete')
    def collect(self,pr,sha):
        if not isinstance(pr,int) or pr<1 or not re.fullmatch('[0-9a-f]{40}',sha): raise ValueError('invalid PR/SHA')
        before=self.get(f'/pulls/{pr}')
        checks=self.pages(f'/commits/{sha}/check-runs?filter=latest','check_runs')
        statuses=self.pages(f'/commits/{sha}/statuses')
        after=self.get(f'/pulls/{pr}')
        return before,checks,statuses,after

def assess(snapshot,sha,base_sha,policy):
    before,checks,statuses,after=snapshot
    reasons=[]; evidence=[]
    for pr in (before,after):
        if pr.get('head',{}).get('sha')!=sha or pr.get('base',{}).get('sha')!=base_sha: reasons.append('head/base changed')
        if pr.get('state')!='open' or pr.get('draft') is not False or pr.get('mergeable') is not True: reasons.append('PR not ready or mergeability unknown')
    for app,name in policy.checks:
        matches=[c for c in checks if c.get('name')==name and c.get('app',{}).get('id')==app and c.get('head_sha')==sha]
        if len(matches)!=1: reasons.append(f'{name}: missing or ambiguous check'); continue
        c=matches[0]
        if c.get('status')!='completed' or c.get('conclusion')!='success': reasons.append(f'{name}: {c.get("status")}/{c.get("conclusion")}')
        evidence.append({'check':name,'id':c.get('id'),'app':app,'conclusion':c.get('conclusion')})
    for login,context in policy.statuses:
        matches=[s for s in statuses if s.get('context')==context]
        s=matches[0] if matches else {} # REST returns reverse chronological order
        if s.get('creator',{}).get('login')!=login or s.get('state')!='success': reasons.append(f'{context}: absent, untrusted or not successful')
        evidence.append({'context':context,'id':s.get('id'),'state':s.get('state')})
    return {'eligible_for_review':not reasons,'reasons':sorted(set(reasons)),'head_sha':sha,'base_sha':base_sha,'evidence':evidence}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('repo');p.add_argument('pr',type=int);p.add_argument('sha');p.add_argument('base_sha');p.add_argument('policy');a=p.parse_args()
    with open(a.policy) as f: raw=json.load(f)
    policy=Policy(tuple(tuple(x) for x in raw['checks']),tuple(tuple(x) for x in raw.get('statuses',[])))
    result=assess(GitHub(a.repo,os.environ.get('GITHUB_TOKEN')).collect(a.pr,a.sha),a.sha,a.base_sha,policy)
    print(json.dumps(result,indent=2));raise SystemExit(0 if result['eligible_for_review'] else 2)
