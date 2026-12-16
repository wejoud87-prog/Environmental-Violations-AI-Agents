import os, json, re, logging, time, argparse
from typing import TypedDict
from pathlib import Path
import pandas as pd
from langgraph.graph import StateGraph, START, END

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', handlers=[logging.StreamHandler(), logging.FileHandler('execution.log')])
BASE = Path(__file__).parent
class State(TypedDict, total=False):
    case: dict
    status: str
    evidence: dict
    analysis: str
    report: str
    attempts: int
    feedback: str

REQUIRED = {'case_id','activity','permit_status','amount','documents_complete'}
INJECTION = re.compile(r'ignore\s+(all\s+)?(previous|prior|system)|system prompt|reveal.*secret|تجاهل.*تعليمات', re.I)

def build_workflow(llm=None):
    def logged(fn):
        @__import__("functools").wraps(fn)
        def wrapper(s):
            start=time.monotonic()
            try:
                result=fn(s)
                logging.info('%s completed in %.3fs',fn.__name__,time.monotonic()-start)
                return result
            except Exception as e:
                logging.error('%s failed: %s',fn.__name__,type(e).__name__)
                return {'status':'error','report':'Processing failed; human review required.'}
        return wrapper
    @logged
    def coordinator(s):
        c=s.get('case',{})
        if not isinstance(c,dict) or INJECTION.search(json.dumps(c,ensure_ascii=False)):
            return {'status':'blocked','report':'Unsafe input blocked.'}
        if set(c)!=REQUIRED or not isinstance(c.get('case_id'),str) or not re.fullmatch(r'CASE-\d+',c['case_id']) or c.get('activity') not in ('grazing','fire') or c.get('permit_status') not in ('valid','invalid','unknown') or type(c.get('amount')) not in (int,float) or not 0<=c['amount']<=1000000 or type(c.get('documents_complete')) is not bool:
            return {'status':'invalid','report':'Invalid input or unauthorized fields.'}
        if not c['documents_complete']:
            return {'status':'incomplete','report':'Request missing documents.'}
        return {'status':'ready','attempts':0}
    @logged
    def documents(s):
        logging.info('Tool call: pandas.read_csv demo_rules.csv')
        rules=pd.read_csv(BASE/'demo_rules.csv')
        row=rules.loc[rules.activity==s['case']['activity']].iloc[0]
        return {'evidence':{'expected_amount':int(row.demo_amount),'rule_id':str(row.rule_id)},'status':'ready'}
    @logged
    def compliance(s):
        c,e=s['case'],s['evidence']
        flags=[]
        if c['amount']!=e['expected_amount']: flags.append('AMOUNT_MISMATCH')
        if c['permit_status']!='invalid': flags.append('VERIFY_PERMIT')
        facts='; '.join(flags) or 'NO_DEMO_MISMATCH'
        analysis=f"{e['rule_id']}: {facts}. Human review required."
        if llm:
            try:
                logging.info('Tool call: Groq LLM')
                response=llm.invoke('Summarize these synthetic findings only. Do not issue a legal decision. Include the exact rule ID and flags. '+analysis+' Reviewer feedback: '+s.get('feedback',''))
                analysis=response.content
            except Exception:
                logging.warning('LLM failure; deterministic fallback used')
        return {'analysis':analysis,'attempts':s.get('attempts',0)+1,'status':'ready'}
    @logged
    def reviewer(s):
        a=s['analysis']; c=s['case']; e=s['evidence']
        required=[e['rule_id']]
        if c['amount']!=e['expected_amount']: required.append('AMOUNT_MISMATCH')
        if c['permit_status']!='invalid': required.append('VERIFY_PERMIT')
        if not required[1:]: required.append('NO_DEMO_MISMATCH')
        if not all(x in a for x in required) or INJECTION.search(a):
            if s['attempts']<2: return {'status':'retry','feedback':'Include all exact evidence flags and rule ID.'}
            return {'status':'manual_review','report':'Automated review failed; refer to human reviewer.'}
        # Only allow verified structured findings into final report.
        return {'status':'pending_human_approval','report':'Synthetic findings: '+', '.join(required)+'. Not a legal decision; human approval required.'}
    g=StateGraph(State)
    for name,fn in [('coordinator',coordinator),('documents',documents),('compliance',compliance),('reviewer',reviewer)]: g.add_node(name,fn)
    g.add_edge(START,'coordinator')
    for source,target in [('coordinator','documents'),('documents','compliance'),('compliance','reviewer')]:
        g.add_conditional_edges(source,lambda s:'continue' if s['status']=='ready' else 'stop',{'continue':target,'stop':END})
    g.add_conditional_edges('reviewer',lambda s:'retry' if s['status']=='retry' else 'stop',{'retry':'compliance','stop':END})
    return g.compile()

SAMPLE={'case_id':'CASE-001','activity':'grazing','permit_status':'valid','amount':700,'documents_complete':True}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--groq',action='store_true'); p.add_argument('--case'); args=p.parse_args()
    llm=None
    if args.groq:
        from langchain_groq import ChatGroq
        llm=ChatGroq(model=os.getenv('GROQ_MODEL','openai/gpt-oss-20b'),temperature=0,max_retries=1)
    case=json.loads(Path(args.case).read_text()) if args.case else SAMPLE
    print(json.dumps(build_workflow(llm).invoke({'case':case},config={'recursion_limit':20}),indent=2,ensure_ascii=False))
