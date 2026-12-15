import sys, random, math
import os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'jetson','overlay')); import alloc_modes as M
def orig(tx,tn,B=0.4,fm=100.0):
    fl=0.5*tx-tn/(2*B); fr=0.5*tx+tn/(2*B); pk=max(abs(fl),abs(fr))
    if pk>fm: s=fm/pk; fl*=s; fr*=s
    return max(-1,min(1,fl/fm)),max(-1,min(1,fr/fm))
A=M.Allocator('baseline'); random.seed(0); err=0
for _ in range(20000):
    tx=random.uniform(-200,200); tn=random.uniform(-150,150)
    r=A.allocate(tx,tn); o=orig(tx,tn); err=max(err,abs(r['c_L']-o[0]),abs(r['c_R']-o[1]))
print('baseline max diff vs original code',err)
r=A.allocate(-24.4,150); print('baseline pivot: cL %.3f cR %.3f X %.2f N %.2f'%(r['c_L'],r['c_R'],r['X'],r['N']))
print('full diff c=(-1,1):',A.wrench(A.thrust(-1),A.thrust(1)))
for m in M.MODES[1:]:
    a=M.Allocator(m); r=a.allocate(-24.4,150)
    print('%-15s pivot: cL %+.3f cR %+.3f X %+.2f N %+.2f resX %+.2f resN %+.2f'%(m,r['c_L'],r['c_R'],r['X'],r['N'],r['res_X'],r['res_N']))
# feasibility and optimality checks
for m in M.MODES[1:]:
    a=M.Allocator(m); bad=0
    for _ in range(5000):
        tx=random.uniform(-200,200); tn=random.uniform(-150,150); r=a.allocate(tx,tn)
        assert -1<=r['c_L']<=1 and -1<=r['c_R']<=1
        if r['X_d']<0 and r['X']>1e-9 and m!='weighted': bad+=1
    print(m,'braking requests that became forward thrust:',bad)
a=M.Allocator('weighted'); worst=0
grid=[ -3.2+i*(11.3/400) for i in range(401)]
for _ in range(300):
    tx=random.uniform(-200,200); tn=random.uniform(-150,150); r=a.allocate(tx,tn)
    J=a._cost(r['T_L'],r['T_R'],r['X_d'],r['N_d'])
    Jb=min(a._cost(l,rr,r['X_d'],r['N_d']) for l in grid for rr in grid)
    worst=max(worst,J-Jb)
print('weighted: worst (J - grid optimum)',worst)
print('pure yaw max (asym_scale, tau_x=0, tau_n=1000):',M.Allocator('asym_scale').allocate(0,1000)['N'])
