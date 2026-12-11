from pathlib import Path
import json,itertools,math
import pandas as pd
import numpy as np
import networkx as nx
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
ROOT=Path(__file__).resolve().parent; REF=ROOT.parent/'reference'
def load(n): return pd.read_csv(REF/(n+'.csv'),low_memory=False)
def records(d): return json.loads(d.to_json(orient='records'))
t=load('transaction_dataset'); c=load('customer_master'); a=load('account_master'); d=load('due_diligence_records'); r=load('expected_customer_risk_scores'); cases=load('investigation_cases'); screening=load('screening_demonstration'); alloc=load('resource_allocation_constraints'); exp=load('expected_financial_exposure'); gm=load('expected_graph_metrics'); f=load('financial_features'); stress=load('stress_scenario_assumptions'); expected=load('expected_stress_results'); metrics=json.loads((REF/'metrics.json').read_text()); profiles=c.merge(d,on='customer_id').merge(r,on='customer_id'); accounts=set(a.account_id); graph=nx.DiGraph(); graph.add_nodes_from(gm.node_id); graph.add_nodes_from(accounts); pairs=t.groupby(['originating_account_id','destination_account_id']).inr_equivalent.agg(['sum','size']).reset_index(); graph.add_weighted_edges_from(pairs[['originating_account_id','destination_account_id','sum']].itertuples(index=False,name=None));
def scenario(arrivals,opening_backlog,available_hours,hours_per_case,cost_per_case,documentation_queue,evidence_delay_days,assumed_exposure_per_pending_case):
    demand=arrivals+opening_backlog; served=min(demand,math.floor(available_hours/hours_per_case)); backlog=demand-served
    return dict(required_hours=demand*hours_per_case,served=served,closing_backlog=backlog,utilisation=served*hours_per_case/available_hours if available_hours else 0,operational_cost_inr=served*cost_per_case,unresolved_exposure_inr=backlog*assumed_exposure_per_pending_case,resolution_days_proxy=30*demand/max(served,1)+evidence_delay_days,overdue_review_proxy=min(backlog,documentation_queue))
class Scenario(BaseModel):
    arrivals:int=Field(ge=0,le=100000); opening_backlog:int=Field(ge=0,le=100000); available_hours:float=Field(ge=0,le=1000000); hours_per_case:float=Field(gt=0,le=1000); cost_per_case:float=Field(ge=0,le=1000000); documentation_queue:int=Field(ge=0,le=100000); evidence_delay_days:float=Field(ge=0,le=365); assumed_exposure_per_pending_case:float=Field(ge=0,le=100000000)
def allocate(hours):
    rows=records(alloc); feasible=[]
    for bits in itertools.product([0,1],repeat=len(rows)):
        if any(x['mandatory'] and not b for x,b in zip(rows,bits)):continue
        h=sum(x['hours']*b for x,b in zip(rows,bits)); p=sum(x['priority']*b for x,b in zip(rows,bits))
        if h<=hours: feasible.append((p,-h,bits))
    if not feasible:return {'feasible':False,'message':'Mandatory reviews exceed available capacity. Escalate staffing.'}
    p,nh,bits=max(feasible);return dict(feasible=True,priority=p,hours=-nh,rows=[dict(x,selected=b) for x,b in zip(rows,bits)])
def validate():
    out=[]
    def check(name,actual,expected,tol=0.01):
        actual=np.asarray(actual);expected=np.asarray(expected); ok=np.isclose(actual,expected,atol=tol,rtol=0,equal_nan=True);out.append(dict(check=name,passed=int(ok.sum()),total=int(ok.size)))
    cents=np.rint(t.inr_equivalent*100).astype('int64'); infl=t.assign(cents=cents).groupby('destination_account_id').cents.sum(); outfl=t.assign(cents=cents).groupby('originating_account_id').cents.sum(); inc=a.account_id.map(infl).fillna(0).to_numpy()/100; outc=a.account_id.map(outfl).fillna(0).to_numpy()/100
    check('Account inflows',inc,a.gross_inflows_inr);check('Account outflows',outc,a.gross_outflows_inr);check('Account closing balance',a.opening_balance_inr+inc-outc,a.closing_balance_inr);check('Customer documentation score',20*d.missing_items+20*d.periodic_review_overdue,r.heuristic_score,0);check('Missing evidence count',4-d[['identity_complete','ownership_complete','funds_complete','wealth_complete']].sum(axis=1),d.missing_items,0);check('Unique transaction value',cents.sum()/100,metrics['monitored_value_inr']);check('Net external movement',sum(inc)-sum(outc),metrics['net_external_movement_inr']);check('Unique transaction IDs',t.transaction_id.nunique(),len(t),0);check('Graph directed edge count',graph.number_of_edges(),metrics['graph_financial_edges'],0);check('Graph node count',graph.number_of_nodes(),metrics['graph_financial_nodes'],0);check('Graph weak components',nx.number_weakly_connected_components(graph),metrics['weak_components'],0)
    for row in records(stress):
        name=row.pop('scenario'); actual=scenario(**row); ref=expected[expected.scenario==name].iloc[0];check('Stress: '+name,list(actual.values()),[ref[k] for k in actual],0.0001)
    check('Allocation selection', [x['selected'] for x in allocate(14)['rows']],load('expected_resource_allocation').selected,0)
    return out
validation=validate(); app=FastAPI(title='AML NEXUS');app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/')
def home():return FileResponse(ROOT/'static/index.html')
@app.get('/api/overview')
def overview():return dict(metrics=metrics,monthly=records(load('monthly_compliance_summary')),stress=records(expected),assumptions=records(stress),validation=validation,cdd=records(d.assessment.value_counts().rename_axis('assessment').reset_index(name='count')),reviewers=records(cases.groupby(['assigned_reviewer','investigation_status']).size().reset_index(name='count')))
@app.get('/api/accounts')
def search(q:str='',status:str='',limit:int=100):
    x=profiles; q=q.upper();x=x[x.account_id.str.contains(q,regex=False)|x.customer_id.str.contains(q,regex=False)];
    if status:x=x[x.assessment==status]
    return records(x[['account_id','customer_id','customer_type','assessment','heuristic_score']].head(min(max(limit,1),500)))
@app.get('/api/account/{id}')
def account(id:str,cutoff:str='2026-04-30',limit:int=12):
    p=profiles[profiles.account_id==id]
    if p.empty:raise HTTPException(404,'Unknown account')
    sub=t[((t.originating_account_id==id)|(t.destination_account_id==id))&(t.transaction_timestamp.str[:10]<=cutoff)].copy(); sub['other']=np.where(sub.originating_account_id==id,sub.destination_account_id,sub.originating_account_id); sub['incoming']=sub.destination_account_id==id; group=sub.groupby('other').inr_equivalent.agg(['sum','size']).sort_values('sum',ascending=False); edges=records(group.head(max(1,min(limit,30))).reset_index()); incoming=float(sub.loc[sub.incoming,'inr_equivalent'].sum()); outgoing=float(sub.loc[~sub.incoming,'inr_equivalent'].sum());return dict(profile=records(p)[0],balance=records(a[a.account_id==id])[0],graph=edges,transactions=records(sub.sort_values('transaction_timestamp',ascending=False).head(100)),count=len(sub),incoming=incoming,outgoing=outgoing,concentration=float(group['sum'].max()/(incoming+outgoing)) if len(sub) else None,metrics=records(gm[gm.node_id==id]),cases=records(cases[cases.related_account_ids==id]),features=records(f[f.account_id==id].tail(20)))
@app.get('/api/cases')
def case_list(status:str=''):return records(cases if not status else cases[cases.investigation_status==status])
@app.get('/api/screening')
def screen():return records(screening)
@app.get('/api/allocate')
def allocation(hours:float=14):return allocate(hours)
@app.post('/api/stress')
def run_stress(s:Scenario):return scenario(**s.model_dump())
@app.get('/api/export/{name}')
def export(name:str):
    if name not in ['expected_financial_exposure','investigation_cases','monthly_compliance_summary','expected_stress_results','due_diligence_records']:raise HTTPException(404)
    return FileResponse(REF/(name+'.csv'),filename=name+'.csv')
