"""offline_alloc.py - replays the recorded /gnc/surge_force and /gnc/yaw_moment of finished runs through
every allocation mode of jetson/overlay/alloc_modes.py (OPEN LOOP: the demands are those of the baseline
closed loop; a new mode would change them). Physical forces from the identified thruster model.

  python3 analysis/offline_alloc.py ~/usv_bags/<run1> ~/usv_bags/<run2> --names "Run 1,Run 2" --out <dir>
"""
import sys, os, json, argparse, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(os.path.dirname(HERE),'jetson','overlay'))
import analyze_run as A, alloc_modes as M
from pathlib import Path
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
plt.rcParams.update({"font.family":"serif","font.size":8,"axes.labelsize":8,"legend.fontsize":7,"xtick.labelsize":7,"ytick.labelsize":7,"axes.grid":True,"grid.alpha":0.3,"savefig.bbox":"tight","savefig.pad_inches":0.02})
ap=argparse.ArgumentParser(); ap.add_argument('runs',nargs='+'); ap.add_argument('--names',default=None); ap.add_argument('--out',default='alloc_offline')
a=ap.parse_args(); OUT=Path(a.out); OUT.mkdir(parents=True,exist_ok=True)
names=a.names.split(',') if a.names else [Path(r).name for r in a.runs]
RUNS=dict(zip(names,a.runs))
LAB={'baseline':'A baseline','asym_scale':'B asymmetric scaling','surge_priority':'C surge priority','weighted':'D weighted (w_x = 30)','brake_priority':'E brake priority'}
COL={'baseline':'#555555','asym_scale':'#1f77b4','surge_priority':'#2ca02c','weighted':'#d62728','brake_priority':'#9467bd'}
def save(fig,name): fig.savefig(OUT/(name+'.png'),dpi=300); fig.savefig(OUT/(name+'.pdf')); plt.close(fig)
res={}; data={}
for rn,v in RUNS.items():
    bag=A.Bag(Path(v).expanduser())
    st=[(float(bag.sim_time([tb])[0]), m.nav2_state) for tb,m in bag.iter('/mission_status')]
    t0=[s for s,x in st if x==1][0]; t1=[s for s,x in st if x==2][0]
    tc,cmd=A.read_scalar_series(bag,'/cmd_vel',lambda m:(m.linear.x,m.angular.z))
    tf,fx=A.read_scalar_series(bag,'/gnc/surge_force',lambda m:m.data); tm,mz=A.read_scalar_series(bag,'/gnc/yaw_moment',lambda m:m.data)
    tj=bag.sim_time([t for t,_ in bag.iter('/ap/joy')]); J=np.array([(m.axes[0],m.axes[2]) for _,m in bag.iter('/ap/joy')])
    s=(tj>=t0)&(tj<=t1); T=tj[s]; cLrec=-J[s,0]; cRrec=J[s,1]
    # zero-order hold of the latest command, as in the node
    Tl=T-0.02
    ix=np.clip(np.searchsorted(tf,Tl,side='right')-1,0,None); im=np.clip(np.searchsorted(tm,Tl,side='right')-1,0,None)
    TX=fx[ix]; TN=mz[im]; ud=cmd[np.clip(np.searchsorted(tc,T,side='right')-1,0,None),0]
    piv=ud<=1e-3; brake=TX<0
    out={}
    for m in M.MODES:
        al=M.Allocator(m); R=[al.allocate(a,b) for a,b in zip(TX,TN)]
        out[m]={k:np.array([r[k] for r in R]) for k in M.DEBUG_FIELDS}
    b=out['baseline']; ee=np.maximum(np.abs(b['c_L']-cLrec),np.abs(b['c_R']-cRrec)); rep={'median_abs_cmd_err':float(np.median(ee)),'frac_within_0.02':float(np.mean(ee<0.02)),'X_pivot_recorded':float(np.mean(np.where(cLrec>=0,8.1*cLrec,3.2*cLrec)[piv]+np.where(cRrec>=0,8.1*cRrec,3.2*cRrec)[piv]))}
    dt=np.median(np.diff(T))
    res[rn]={'replay_check':rep,'pivot_s':float(piv.sum()*dt),'mission_s':float(t1-t0),'brake_request_frac':float(brake.mean()),'brake_request_frac_pivot':float(brake[piv].mean())}
    for m,o in out.items():
        res[rn][m]={'X_pivot_mean':float(o['X'][piv].mean()),'N_pivot_mean_abs':float(np.abs(o['N'][piv]).mean()),
          'brake_to_forward_frac':float(np.mean(o['X'][brake]>0)),'X_res_rms':float(np.sqrt(np.mean(o['res_X']**2))),
          'N_res_rms':float(np.sqrt(np.mean(o['res_N']**2))),'sat_frac':float(o['sat'].mean()),
          'X_res_rms_pivot':float(np.sqrt(np.mean(o['res_X'][piv]**2))),'N_res_rms_pivot':float(np.sqrt(np.mean(o['res_N'][piv]**2)))}
    data[rn]=dict(T=T-t0,piv=piv,out=out)
json.dump(res,open(OUT/'offline_alloc.json','w'),indent=1)
print(json.dumps(res,indent=1))
# ---- Figure: feasible wrench region ----
al=M.Allocator('asym_scale'); fig,ax=plt.subplots(figsize=(3.5,3.0))
ax.add_patch(Polygon(np.array(al.limits()),closed=True,fc='#cce3fd',ec='#1f77b4',lw=1.0,label='Feasible (asymmetric thrusters)'))
sym=[(-16.2,0),(0,-6.48),(16.2,0),(0,6.48)]
ax.add_patch(Polygon(np.array(sym),closed=True,fill=False,ec='#555555',ls='--',lw=0.9,label='Assumed by baseline (symmetric)'))
d=data[names[-1]]; b=d['out']['baseline']; p=d['piv']
ax.scatter(np.clip(b['X_d'][p],-8,18),np.clip(b['N_d'][p],-8,8),s=6,c='#ff8c00',alpha=0.4,label='Demand during pivot (clipped)')
ax.scatter(b['X'][p],b['N'][p],s=4,c='#555555',label='Baseline result during pivot')
for m,mk,sz in (('brake_priority','D',12),('weighted','o',10),('surge_priority','s',6),('asym_scale','^',5)):
    o=d['out'][m]; ax.scatter(o['X'][p],o['N'][p],s=sz,marker=mk,c=COL[m],label=LAB[m]+' result',zorder=3)
ax.axvline(0,c='k',lw=0.6); ax.axhline(0,c='k',lw=0.6)
ax.set_xlabel('Net surge force X [N]'); ax.set_ylabel('Net yaw moment N [N m]'); ax.set_xlim(-8,18); ax.set_ylim(-8.6,8.6)
ax.legend(fontsize=5.5,loc='upper right',framealpha=0.9); save(fig,'fig_wrench_region')
# ---- Figure: time series X and N, Run 2 ----
fig,axs=plt.subplots(2,1,figsize=(7.16,3.6),sharex=True)
T=d['T']
for a in axs: a.fill_between(T,0,1,where=d['piv'],transform=a.get_xaxis_transform(),color='#e0e0e0',lw=0)
axs[0].plot(T,np.clip(d['out']['baseline']['X_d'],-10,20),c='k',ls='--',lw=0.8,label='Demand $X_d$')
axs[1].plot(T,np.clip(d['out']['baseline']['N_d'],-8,8),c='k',ls='--',lw=0.8,label='Demand $N_d$ (clipped)')
for m in M.MODES:
    o=d['out'][m]; axs[0].plot(T,o['X'],c=COL[m],lw=0.7,label=LAB[m]); axs[1].plot(T,o['N'],c=COL[m],lw=0.7)
axs[0].set_ylabel('Surge force X [N]'); axs[1].set_ylabel('Yaw moment N [N m]'); axs[1].set_xlabel('Time since mission start [s]'); axs[1].set_xlim(0,T[-1])
axs[0].legend(ncol=3,loc='upper center',bbox_to_anchor=(0.5,1.42),frameon=False); fig.align_ylabels(axs); save(fig,'fig_offline_XN_'+names[-1].replace(' ','_'))
# ---- Figure: residuals during pivot ----
fig,axs=plt.subplots(1,2,figsize=(7.16,2.3))
for k,(key,lab) in enumerate([('res_X','Surge residual $X_d - X$ [N]'),('res_N','Yaw residual $|N_d| - |N|$ [N m]')]):
    vals=[np.concatenate([(data[r]['out'][m][key] if key=='res_X' else np.abs(data[r]['out'][m]['N_d'])-np.abs(data[r]['out'][m]['N']))[data[r]['piv']] for r in data]) for m in M.MODES]
    axs[k].boxplot(vals,showfliers=False,medianprops=dict(color='#d62728')); axs[k].set_xticks(range(1,6)); axs[k].set_xticklabels(['A','B','C','D','E'])
    axs[k].axhline(0,c='k',lw=0.6); axs[k].set_ylabel(lab); axs[k].set_xlabel('Allocation mode (pivot samples, both runs)')
fig.tight_layout(); save(fig,'fig_offline_residuals')
