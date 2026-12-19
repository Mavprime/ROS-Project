"""Summarize only observations captured by the local ROS and Gazebo probes."""
from pathlib import Path
from math import dist, degrees
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np


folder = Path(__file__).resolve().parent
world = ET.parse(folder.parents[1] / 'src/robot_nav/worlds/me332_final_project_classic.world')
fig, (route, motion, grip) = plt.subplots(1,3,figsize=(13.4,5.5), constrained_layout=True,
                                         gridspec_kw={'width_ratios':[1.05,1.35,1]})
for wall in world.findall('.//world/model/link'):
    box = wall.findtext('collision/geometry/box/size')
    pose = wall.findtext('pose')
    if box and pose:
        x,y = map(float,pose.split()[:2])
        w,h = map(float,box.split()[:2])
        route.add_patch(Rectangle((x-w/2,y-h/2),w,h,color='#535d6c'))
for suffix,color in [('action','#177777'),('turn','#b95c14')]:
    lines = (folder/f'corner-arm2.{suffix}.log').read_text().splitlines()
    assert 'result 4 SUCCEEDED' in lines
    xy = np.array([list(map(float,line.split()[2:4])) for line in lines if line.startswith('truth ')])
    goal = next(list(map(float,line.split()[1:3])) for line in lines if line.startswith('goal '))
    route.plot(*xy.T, color=color, lw=2.4)
    route.scatter(*goal,marker='x',s=70,c=color,zorder=4)
    print(suffix,len(xy),'samples, last recorded action error (m)',dist(xy[-1],goal))
route.scatter(0,0,s=40,c='#177777')
route.text(.16,0,'Start',va='center')
route.text(-1.65,-3.95,'G2')
route.text(.14,-3.62,'G1')
route.set(xlim=(-2,1.5),ylim=(-4.45,.75),aspect='equal',xlabel='World x (m)',ylabel='World y (m)',
          title='Nav2 with arm')
route.set_xticks([-2,-1,0,1])
traces=[]
phase={}
for line in (folder/'motion-final.log').read_text().splitlines():
    if 'xyz,yaw truth' in line:
        fields=line.split()
        row=[float(fields[i]) for i in (1,4,5,7,9,10,12)]
        traces.append(row)
        phase[fields[0]]=row
arr=np.array(traces)
error=np.linalg.norm(arr[:,1:3]-arr[:,4:6],axis=1)
print('sampled pose disagreement, metres: RMS',np.sqrt(np.mean(error**2)),'maximum',max(error))
print('stand to stop, metres',dist(phase['stand'][1:3],phase['stop'][1:3]))
print('turn, degrees',degrees(phase['halt'][3]-phase['stop'][3]))
print('halt to hold, metres',dist(phase['hold'][1:3],phase['halt'][1:3]))
motion.plot(arr[:,0],-arr[:,2],label='Gazebo',lw=2.6,c='#177777')
motion.plot(arr[:,0],-arr[:,5],label='Odometry',lw=1.9,ls='--',c='#b95c14')
motion.set(title='Walk, stop and turn',xlabel='Simulation time (s)',ylabel='Displacement along −y (m)')
motion.legend(loc='lower right',frameon=False)
for filename,label,color in [('pick-1','Open ends','#8895a5'),('pick-final','End stops','#177777')]:
    heights=[]
    for line in (folder/(filename+'.log')).read_text().splitlines():
        try:
            fields=list(map(float,line.split()))
        except ValueError:
            continue
        if len(fields)==6 and fields[0]>0.2:
            heights.append(fields[2])
    print(filename,'sphere z (m)',heights[0],heights[-1],'lift',heights[-1]-heights[0])
    grip.plot(np.arange(len(heights))-len(heights)+1,heights,'o-',ms=4,lw=2,color=color,label=label)
grip.set(title='Red ball pickup',xlabel='Sample index relative to final hold',ylabel='Sphere centre height (m)',ylim=(0,.27))
grip.legend(loc='upper left',frameon=False)
for ax in (motion,grip):
    ax.grid(axis='y',alpha=.25)
    ax.spines[['top','right']].set_visible(False)
for ax in (route,motion,grip):
    ax.set_title(ax.get_title(),loc='center',weight='bold',pad=14)
fig.suptitle('ME332   /   Gazebo Classic measurements',fontsize=16,weight='bold')
fig.savefig(folder/'go2-evidence.png',dpi=160)
