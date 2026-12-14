"""Diagnostic: frozen gameplay angular-speed ceiling at the integration boundary.

Project generalized velocities through the articulation tree, keeping hinge
axes/anchors and root COM velocity consistent. This is a velocity ceiling, not
an added motor, damping force, inertia or extra physics substep.
"""
import warp as wp

@wp.kernel
def project(nbody:int,nv:int,dt:wp.array(dtype=float),limit:float,
 parent:wp.array(dtype=int),jadr:wp.array(dtype=int),jnum:wp.array(dtype=int),
 jtype:wp.array(dtype=int),dadr:wp.array(dtype=int),axes:wp.array2d(dtype=wp.spatial_vector),
 xpos:wp.array2d(dtype=wp.vec3),xipos:wp.array2d(dtype=wp.vec3),
 velocity:wp.array2d(dtype=float),accel:wp.array2d(dtype=float),
 candidate:wp.array2d(dtype=float),omega:wp.array2d(dtype=wp.vec3),
 result:wp.array2d(dtype=float),stats:wp.array2d(dtype=float)):
 w=wp.tid();h=dt[w%dt.shape[0]];hits=int(0);peak=float(0.)
 for j in range(nv):candidate[w,j]=velocity[w,j]+h*accel[w,j]
 omega[w,0]=wp.vec3(0.)
 for b in range(1,nbody):
  spin=omega[w,parent[b]]
  for joint in range(jadr[b],jadr[b]+jnum[b]):
   a=dadr[joint];kind=jtype[joint];free=kind==0
   if free:a+=3;kind=1
   if kind==1:
    ax0=wp.spatial_top(axes[w,a]);ax1=wp.spatial_top(axes[w,a+1]);ax2=wp.spatial_top(axes[w,a+2])
    angular=spin+ax0*candidate[w,a]+ax1*candidate[w,a+1]+ax2*candidate[w,a+2]
    speed=wp.length(angular);peak=wp.max(peak,speed)
    if speed>limit:
     target=angular*(limit/speed);relative=target-spin
     candidate[w,a]=wp.dot(ax0,relative);candidate[w,a+1]=wp.dot(ax1,relative);candidate[w,a+2]=wp.dot(ax2,relative)
     if free:
      correction=wp.cross(angular-target,xipos[w,b]-xpos[w,b])
      for k in range(3):candidate[w,dadr[joint]+k]+=correction[k]
     angular=target;hits+=1
    spin=angular
   elif kind==3:
    axis=wp.spatial_top(axes[w,a]);dot=wp.dot(axis,spin)
    radius=wp.sqrt(wp.max(0.,dot*dot+limit*limit-wp.dot(spin,spin)))
    before=candidate[w,a];peak=wp.max(peak,wp.length(spin+axis*before))
    candidate[w,a]=wp.clamp(before,-dot-radius,-dot+radius)
    if before!=candidate[w,a]:hits+=1
    spin+=axis*candidate[w,a]
  omega[w,b]=spin
 for j in range(nv):
  if hits==0:result[w,j]=accel[w,j]
  else:result[w,j]=(candidate[w,j]-velocity[w,j])/h
 stats[w,0]=wp.max(stats[w,0],peak);stats[w,1]+=float(hits)

class BodySpeedCap:
 def __init__(self,m,d,cpu,limit=62.831851959228516):
  self.m=m;self.d=d;self.limit=limit
  self.velocity=wp.zeros_like(d.qvel);self.acc=wp.zeros_like(d.qacc)
  self.omega=wp.zeros((d.nworld,cpu.nbody),dtype=wp.vec3,device=d.qvel.device)
  self.stats=wp.zeros((d.nworld,2),dtype=float,device=d.qvel.device)
 def acceleration(self):
  m=self.m;d=self.d
  wp.launch(project,dim=d.nworld,inputs=[m.nbody,m.nv,m.opt.timestep,self.limit,m.body_parentid,m.body_jntadr,m.body_jntnum,m.jnt_type,m.jnt_dofadr,d.cdof,d.xpos,d.xipos,d.qvel,d.qacc,self.velocity,self.omega,self.acc,self.stats],device=d.qvel.device)
  return self.acc
