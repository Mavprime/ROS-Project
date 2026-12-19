set -e
PYTHONNOUSERSITE=1 python3 - <<'PY'
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
records=[]
for line in Path('docs/experiments/wheel-navigation.log').read_text().splitlines():
 try: pose=list(map(float,line.split()))
 except ValueError: continue
 if len(pose)==6: records.append(pose[:2])
assert records
x,y=zip(*records)
clearance=min(math.hypot(a-2,b+1.5)-0.3 for a,b in records)
miss=math.hypot(x[-1]-2.8,y[-1]+2.1)
print(f'{len(x)} sampled poses; minimum sampled center-to-pillar-surface distance {clearance:.3f} m; final world-frame goal error {miss:.3f} m')
fig,ax=plt.subplots(figsize=(6,5))
ax.add_patch(Circle((2,-1.5),.3,color='0.4',label='Pillar'))
ax.add_patch(Rectangle((-1.1,-.75),.2,3.5,color='0.4'))
ax.plot(x,y,'o-',ms=3,label='Gazebo model poses')
ax.plot(2.8,-2.1,'x',ms=9,label='Requested map goal')
ax.set(xlabel='World x (m)',ylabel='World y (m)',title='Wheeled baseline in my_world',aspect='equal',xlim=(-1.3,3.5),ylim=(-2.8,1))
ax.grid(alpha=.2)
ax.legend()
fig.tight_layout()
fig.savefig('docs/experiments/wheel-navigation.png',dpi=150)
PY
cp log/wheel-test-map.pgm log/wheel-test-map.yaml docs/experiments/
grep -E 'Map saved|Setting pose|Goal succeeded' log/wheel-nav-launch.log | tail -4
