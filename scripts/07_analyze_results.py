"""Summarize measured results only, keeping failed and partial runs."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import t

ROOT = Path(__file__).resolve().parents[1]
STRATEGIES = ['no_backup','full','incremental','immutable']


def summarize(df, groups, metrics):
    records = []
    for key, g in df.groupby(groups, sort=True):
        row = dict(zip(groups, key if isinstance(key,tuple) else (key,)))
        row['runs'] = len(g)
        for metric in metrics:
            x = pd.to_numeric(g[metric], errors='coerce').dropna()
            n = len(x)
            row[metric+'_n'] = n
            row[metric+'_mean'] = x.mean() if n else np.nan
            row[metric+'_median'] = x.median() if n else np.nan
            row[metric+'_std'] = x.std(ddof=1) if n>1 else np.nan
            half = t.ppf(.975,n-1)*x.std(ddof=1)/np.sqrt(n) if n>1 else np.nan
            row[metric+'_ci95_low'] = x.mean()-half if n>1 else np.nan
            row[metric+'_ci95_high'] = x.mean()+half if n>1 else np.nan
        records.append(row)
    return pd.DataFrame(records)


def finish(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches='tight')
    plt.close(fig)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--run',type=Path)
    args=p.parse_args()
    candidates=sorted(x for x in (ROOT/'results/raw').glob('experiment_*') if (x/'completed.json').is_file())
    if args.run is None and not candidates:
        raise SystemExit('No completed official experiment. Run 06_experiment.py first.')
    run=args.run or candidates[-1]
    config=json.loads((run/'experiment_config.json').read_text())
    rec=pd.read_csv(run/'recovery_metrics.csv')
    back=pd.read_csv(run/'backup_metrics.csv')
    if len(rec)!=config['expected_rows'] or rec.duplicated(['seed','scenario','damage_pct','strategy']).any():
        raise SystemExit('Unexpected or duplicate experiment rows')
    out=run/'analysis'; out.mkdir(exist_ok=True)
    recovery_metrics=['snapshot_success_pct','preincident_success_pct','rpo_seconds','rto_snapshot_seconds','attempt_seconds','system_cpu_pct','process_peak_rss_mib']
    summary=summarize(rec,['scenario','damage_pct','strategy'],recovery_metrics)
    summary.to_csv(out/'recovery_summary.csv',index=False)
    back['storage_mib']=back['storage_bytes']/1024**2
    back['local_staging_mib']=back['local_staging_bytes']/1024**2
    bs=summarize(back,['stage','strategy'],['storage_mib','local_staging_mib','backup_seconds','pack_upload_seconds'])
    bs.to_csv(out/'backup_summary.csv',index=False)
    rec.groupby(['scenario','damage_pct','strategy','status']).size().rename('count').reset_index().to_csv(out/'status_counts.csv',index=False)
    rec[rec['status']!='PASS'].to_csv(out/'partial_and_error_runs.csv',index=False)
    t2=back[back.stage==2].pivot(index='seed',columns='strategy',values='storage_bytes')
    t2['incremental_saving_pct']=100*(1-t2['incremental']/t2['full'])
    t2.to_csv(out/'storage_comparison_t2.csv')
    print('RUN:',run)
    print('Recovery rows:',len(rec))
    print('Backup rows:',len(back))
    print('\nSTATUS COUNTS\n',rec.groupby(['strategy','status']).size().to_string())
    print('\nMEAN T2 STORAGE (MiB)\n',back[back.stage==2].groupby('strategy').storage_mib.mean().round(2).to_string())
    print('\nMean incremental storage saving (%):',round(t2.incremental_saving_pct.mean(),3))
    print('\nRECOVERY SUMMARY\n',summary[['scenario','damage_pct','strategy','runs','snapshot_success_pct_mean','preincident_success_pct_mean','rto_snapshot_seconds_mean']].round(3).to_string(index=False))
    # 1. Storage by stage (remote archive bytes vs local repo bytes; staging separate).
    fig,ax=plt.subplots(figsize=(8,5))
    for strategy,g in bs.groupby('strategy'):
        ax.plot(g.stage,g.storage_mib_mean,marker='o',label=strategy)
    ax.set(xticks=[0,1,2],xlabel='Backup stage',ylabel='Retained storage (MiB)',title='Mean retained backup storage')
    ax.legend(); ax.grid(alpha=.2); finish(fig,out/'01_storage.png')
    # 2. Backup time.
    fig,ax=plt.subplots(figsize=(8,5))
    for strategy,g in bs.groupby('strategy'):
        ax.plot(g.stage,g.backup_seconds_mean,marker='o',label=strategy)
    ax.set(xticks=[0,1,2],xlabel='Backup stage',ylabel='Seconds',title='Mean backup duration')
    ax.legend(); ax.grid(alpha=.2); finish(fig,out/'02_backup_time.png')
    # 3. Recovery against actual preincident data, all scenarios including partial/errors.
    grid=rec.groupby(['scenario','damage_pct','strategy']).preincident_success_pct.mean().unstack('strategy').reindex(columns=STRATEGIES)
    grid.index=[f'{s} {p}%' for s,p in grid.index]
    ax=grid.plot.bar(figsize=(12,6)); ax.set(ylabel='Correct preincident files (%)',ylim=(0,105),title='Mean recovery completeness')
    ax.legend(fontsize=9); finish(ax.figure,out/'03_recovery_success.png')
    # 4. Snapshot RTO among attained snapshot targets only; missing targets remain null in CSV.
    rto=rec.groupby(['scenario','damage_pct','strategy']).rto_snapshot_seconds.mean().unstack('strategy').drop(columns=['no_backup'],errors='ignore')
    if rto.notna().any().any():
        rto.index=[f'{s} {p}%' for s,p in rto.index]
        ax=rto.plot.bar(figsize=(12,6)); ax.set(ylabel='Seconds',title='Mean snapshot recovery time (attained targets only)')
        finish(ax.figure,out/'04_rto.png')
        fig,ax=plt.subplots(figsize=(8,5))
        groups=[rec.loc[rec.strategy==s,'rto_snapshot_seconds'].dropna().to_numpy() for s in STRATEGIES[1:]]
        ax.boxplot(groups, tick_labels=STRATEGIES[1:]); ax.set(ylabel='Seconds',title='Snapshot RTO variability (all attained drills)')
        finish(fig,out/'05_rto_boxplot.png')
    # 5. RPO replay age per independent seed, not per repeated recovery drill.
    rpo=rec.dropna(subset=['rpo_seconds']).groupby(['seed','strategy']).rpo_seconds.first().unstack('strategy')
    if not rpo.empty:
        ax=rpo.plot.bar(figsize=(8,5)); ax.set(ylabel='Seconds',title='Measured recovery-point age at reference incident')
        finish(ax.figure,out/'06_rpo.png')
    # 6. Resource usage in recovery phase.
    for metric,label,name in [('system_cpu_pct','Whole-system CPU (%)','07_cpu.png'),('process_peak_rss_mib','Python + child peak RSS (MiB)','08_ram.png')]:
        fig,ax=plt.subplots(figsize=(8,5)); values=rec.groupby('strategy')[metric].mean().reindex(STRATEGIES)
        values.plot.bar(ax=ax); ax.set(ylabel=label,title='Mean sampled recovery resource use'); finish(fig,out/name)
    # Separate ablation: completed 05 runs only; no conflation with primary trials.
    ablation=[]
    for d in sorted((ROOT/'results/raw').glob('immutable_*')):
        if not (d/'run_info.json').is_file() or not (d/'immutable_results.csv').is_file():
            continue
        a=pd.read_csv(d/'immutable_results.csv')
        if len(a)!=2 or set(a.strategy)!={'mutable','immutable'}:
            continue
        a.insert(0,'pilot',d.name); ablation.append(a)
    if ablation:
        a=pd.concat(ablation,ignore_index=True)
        a.to_csv(out/'object_lock_trials.csv',index=False)
        s=a.groupby('strategy').restore_success_pct.agg(['count','mean','std'])
        s.to_csv(out/'object_lock_summary.csv')
        fig,ax=plt.subplots(figsize=(7,5)); s['mean'].plot.bar(ax=ax); ax.set(ylim=(0,105),ylabel='Snapshot restore success (%)',title='Object Lock ablation (separate pilot trials)'); finish(fig,out/'09_object_lock.png')
    print('\nANALYSIS COMPLETED:',out)

if __name__=='__main__':
    main()
