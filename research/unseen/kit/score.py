"""Generate predictions from a decision-only stream, seal, then adjudicate independently."""
from bisect import bisect_left
from statistics import mean
import math
from run import RUN,KIT,GEOD,load,save,require,now,digest,inputs,SITES,N
from scripts.label_windowed import is_accepted

C=0.39735134508050096
REGIMES={'last20':(60,20),'all_history':(60,None),'lag0':(0,20),'lag5':(5,20)}
CONTROLS=('h','v','g')
RULES=('u','h','v','g','p')

def propose(stream,delay,cap):
    """Each record contains only a relative time, anonymous key, two priors and one bit."""
    past=[]; times=[]; out={}
    for t,key,p,q,bit in stream:
        require(not times or t>=times[-1],'bad order')
        require(key not in out and bit in (0,1) and 0<=p<=1 and 0<=q<=1,'stream')
        end=bisect_left(times,t-1-delay)
        first=0 if cap is None else max(0,end-cap)
        n=end-first
        s=sum(past[first:end])
        out[key]=dict(n=n,s=s,u=(2*p+s)/(2+n),h=(1+s)/(2+n),
                      v=(2*C+s)/(2+n),g=(2*q+s)/(2+n))
        times.append(t)
        past.append(bit)
    return out

def prepare(roster,maps,matches):
    keys={r['key'] for r in roster}
    require(len(keys)==len(roster)==N*len(SITES) and keys==maps.keys()==matches.keys(),'key set')
    combined={k:{} for k in keys}
    for site in SITES:
        group=[r for r in roster if r['site']==site]
        require([r['rank'] for r in group]==list(range(1,N+1)),'ranks')
        stream=[]
        for r in group:
            k=r['key']
            m=matches[k]
            require(m['geo_verify_status'] in ('patch_similarity','tile_center_fallback','empty_window'),'status')
            require(m['n_candidates']==min(20,m['n_window_tiles']) and m['n_window_tiles']==maps[k]['tiles'],'candidate count')
            stream.append((r['when'],k,maps[k]['p'],maps[k]['q'],int(is_accepted('patch_20',m))))
        for mode,(delay,cap) in REGIMES.items():
            for k,pred in propose(stream,delay,cap).items():combined[k][mode]=pred
    return combined

def seal():
    inputs()
    for phase,previous,output in [('forecast','input','forecasts'),('match','forecast','matches')]:
        record=load(phase+'-lock.json')
        require(record[previous+'_lock']==digest(RUN/(previous+'-lock.json')),'prior seal')
        require(record[output]==digest(RUN/('forecast.json' if phase=='forecast' else 'matches.json')),'phase seal')
    predictions=prepare(load('roster.json'),load('forecast.json'),load('matches.json'))
    save(RUN/'predictions.json',predictions)
    files={f+'.json':digest(RUN/(f+'.json')) for f in ['roster','forecast','matches','predictions']}
    h=save(RUN/'chain.json',files)
    if not (RUN/'prediction-lock.json').exists():
        save(RUN/'prediction-lock.json',dict(utc=now(),match_lock=digest(RUN/'match-lock.json'),chain=h))
    require(load('prediction-lock.json')['chain']==h and load('prediction-lock.json')['match_lock']==digest(RUN/'match-lock.json'),'prediction seal')
    print(now(),'Matched forecasts sealed',h,flush=True)

def adjudicate(roster,maps,matches,predictions,mode):
    rows={s:[] for s in SITES}
    for r in roster:
        k=r['key']
        m=matches[k]
        a=int(is_accepted('patch_20',m))
        d=math.inf
        if a:
            d=GEOD.inv(r['lon'],r['lat'],m['pred_lon'],m['pred_lat'])[2]
            require(math.isfinite(d) and d>=0,'accepted distance')
        rows[r['site']].append(dict(predictions[k][mode],rank=r['rank'],p=maps[k]['p'],
                                    accepted=a,y=int(d<=100),ambiguous=75<=d<=125))
    return rows

def slices(rows):
    return {'all':rows,'first5':rows[:5],'later':rows[5:],
            'first5_returned':[r for r in rows if r['n']>0][:5],
            'cold':[r for r in rows if r['n']==0],
            'n1_4':[r for r in rows if 1<=r['n']<=4],
            'n5_19':[r for r in rows if 5<=r['n']<=19],
            'n20':[r for r in rows if r['n']==20],
            'n_over20':[r for r in rows if r['n']>20]}

def loss(r,j,y):return (r[j]-y)**2
def delta(r,j,y):return loss(r,j,y)-loss(r,'u',y)

def summarize(rows):
    if not rows:return None
    out=dict(count=len(rows),accepted=sum(r['accepted'] for r in rows),correct=sum(r['y'] for r in rows),
             ambiguous=sum(r['ambiguous'] for r in rows),n_min=min(r['n'] for r in rows),
             n_max=max(r['n'] for r in rows),n_mean=mean(r['n'] for r in rows),
             rank_start=rows[0]['rank'],rank_end=rows[-1]['rank'])
    for j in RULES:out['loss_'+j]=mean(loss(r,j,r['y']) for r in rows)
    for j in CONTROLS:
        out['gain_'+j]=mean(delta(r,j,r['y']) for r in rows)
        pairs=[[delta(r,j,y) for y in ((0,1) if r['ambiguous'] else (r['y'],))] for r in rows]
        out['min_'+j]=mean(map(min,pairs))
        out['max_'+j]=mean(map(max,pairs))
    return out

def means(rows):
    if any(r is None for r in rows):return None
    return {k:mean(r[k] for r in rows) for k in rows[0] if k.startswith(('loss_','gain_','min_','max_')) or k=='n_mean'}

def gates(regions,complete=True):
    if not complete or any(r is None for r in regions.values()):return None
    out={}
    for metric in ['gain_','min_']:
        passed={j:all(r[metric+j]>0 for r in regions.values()) for j in CONTROLS}
        passed['all_controls']=all(passed.values())
        out[metric.rstrip('_')]=passed
    return out

def report(rows):
    groups={s:slices(rs) for s,rs in rows.items()}
    answer={}
    for name in groups[next(iter(SITES))]:
        per={s:summarize(sections[name]) for s,sections in groups.items()}
        complete=name!='first5_returned' or all(r and r['count']==5 for r in per.values())
        answer[name]=dict(sites=per,equal_region=means(list(per.values())) if complete else None,
             omit={s:means([v for t,v in per.items() if t!=s]) if complete else None for s in SITES},
             gates=gates(per,complete))
    early=answer['first5']
    later=answer['later']
    faster={s:early['sites'][s]['gain_h']>later['sites'][s]['gain_h'] for s in SITES}
    early['greater_than_later']=faster
    early['helps_most']=early['gates']['gain']['h'] and all(faster.values())
    early['by_rank']=[]
    for i in range(5):
        rs=[rows[s][i] for s in SITES]
        early['by_rank'].append(dict(rank=i+1,n={s:rows[s][i]['n'] for s in SITES},
            across_regions=means([summarize([r]) for r in rs])))
    return answer

def score():
    seal()
    records=[load(f+'.json') for f in ['roster','forecast','matches','predictions']]
    results={mode:report(adjudicate(*records,mode)) for mode in REGIMES}
    h=save(RUN/'results.json',results)
    if not (RUN/'score-lock.json').exists():
        save(RUN/'score-lock.json',dict(utc=now(),prediction_lock=digest(RUN/'prediction-lock.json'),results=h))
    require(load('score-lock.json')['results']==h and load('score-lock.json')['prediction_lock']==digest(RUN/'prediction-lock.json'),'score seal')
    print(now(),'All results sealed',h,flush=True)
    for n in ('all','first5','later','first5_returned'):
        g=results['last20'][n]
        print(n,g['equal_region'],g['gates'])

if __name__=='__main__':score()
