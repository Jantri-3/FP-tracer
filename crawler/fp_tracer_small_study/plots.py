"""Optional standard Matplotlib figures. CSV analysis itself has no dependencies."""
import csv
from pathlib import Path
from collections import defaultdict


def read(path):
    with Path(path).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))


def plot_all(directory):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError as e:
        raise RuntimeError('Install optional requirements-analysis.txt in a Python 3.11+ environment for figures.') from e
    directory=Path(directory);out=directory/'figures';out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
    def save(fig,name):
        fig.tight_layout()
        for ext in ('png','pdf','svg'):fig.savefig(out/(name+'.'+ext),dpi=180)
        plt.close(fig)
    p=directory/'reference_threshold_sensitivity.csv'
    if p.exists():
        rs=read(p);fig,ax=plt.subplots(figsize=(7,4))
        for unit in ('CSV rows','Unique sets'):
            rows=sorted([r for r in rs if r['setting']=='all' and r['unit']==unit],key=lambda r:float(r['shift']))
            ax.plot([float(r['shift']) for r in rows],[100*float(r['changed_fraction']) for r in rows],marker='o',label=unit)
        ax.set(xlabel='Shift applied to internal normalized-entropy cutpoints',ylabel='Reclassified reference entries (%)',title='Classification sensitivity in the released reference table');ax.legend();save(fig,'reference_threshold_sensitivity')
    p=directory/'attribute_removal_summary.csv'
    if p.exists():
        rows=[r for r in read(p) if int(r['matched_pairs'])>=20]
        rows=sorted(rows,key=lambda r:float(r['median_delta_bits']),reverse=True)[:12]
        fig,ax=plt.subplots(figsize=(9,5))
        labels=[r['attribute']+' (n='+r['matched_pairs']+', '+str(round(100*float(r['coverage'])))+'% coverage)' for r in rows]
        ax.barh(labels[::-1],[float(r['median_delta_bits']) for r in rows][::-1],color='#2d638d')
        ax.set(xlabel='Median raw entropy difference (bits)',title='Observed matched attribute removals; context-dependent');save(fig,'matched_attribute_removals')
    p=directory/'profiles.csv'
    if p.exists():
        rows=[r for r in read(p) if r['structurally_complete']=='True' and r['raw_findings']!='']
        if rows:
            groups=defaultdict(list)
            for r in rows:groups[(r['site_id'],r['mode'])].append(float(r['raw_findings']))
            sites=sorted(set(r['site_id'] for r in rows));fig,ax=plt.subplots(figsize=(10,5))
            colors={'acceptAll':'#2d638d','rejectAll':'#4b8560','doNothing':'#ba752d'}
            for j,mode in enumerate(('acceptAll','rejectAll','doNothing')):
                xs=[];ys=[]
                for i,site in enumerate(sites):
                    vals=groups.get((site,mode),[])
                    xs.extend([i+(j-1)*.22+(k-(len(vals)-1)/2)*.035 for k in range(len(vals))]);ys.extend(vals)
                ax.scatter(xs,ys,label=mode,color=colors[mode],s=38)
            ax.set_xticks(range(len(sites)),sites,rotation=25,ha='right')
            ax.set(ylabel='Raw finding messages per completed profile',title='Repeated measurements by website and consent mode (provisional)');ax.legend();save(fig,'repeated_findings')
    p=directory/'site_threshold_sensitivity.csv'
    if p.exists():
        rows=[r for r in read(p) if r['policy']=='exact' and r['setting']=='all' and float(r['shift'])==0]
        if rows:
            groups=defaultdict(lambda:[0,0])
            for r in rows:
                g=groups[(r['site_id'],r['mode'])];g[0]+=int(r['known_entropy_pairs']);g[1]+=int(r['unknown_entropy_pairs'])
            labels=[s+' / '+m for s,m in sorted(groups)];known=[groups[k][0] for k in sorted(groups)];unknown=[groups[k][1] for k in sorted(groups)]
            fig,ax=plt.subplots(figsize=(10,max(4,len(labels)*.3)))
            ax.barh(labels,known,label='Known reference entropy',color='#2d638d');ax.barh(labels,unknown,left=known,label='Unknown reference entropy',color='#b6bec7')
            ax.set(xlabel='Observed resolved receiver pairs across repetitions',title='Lookup coverage; repeated pairs are not independent websites');ax.legend();save(fig,'entropy_lookup_coverage')
    (out/'plot_environment.txt').write_text('Matplotlib '+matplotlib.__version__+'\n')
    print('Figures: '+str(out))
