"""Executed in the isolated scene material builder's namespace.

M_BeamGobo is the overhead show light's light function: seven soft shafts of
different strength, measured from the approved SHOWTIME reference (brightest
at the centre, fainter outward, with shallow shadow gaps between them).

The shafts are laid out by the angle around the lamp-to-camera line, so each
shaft is a plane through both the lamp and the camera. A line of sight then
stays inside one shaft or one gap and nothing averages out, and that angle is
what the viewer sees on screen around the lamp, measured from straight down.
RayStrength zero is a plain white light.
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
m=material('M_BeamGobo')
m.set_editor_property('material_domain',unreal.MaterialDomain.MD_LIGHT_FUNCTION)
try:m.set_editor_property('force_compatible_with_light_function_atlas',True)
except Exception as error:unreal.log_warning('Light function atlas flag unavailable: '+str(error))
gobo=custom(m,noise+'''
// Direction of this texel in the lamp's space (x is the lamp's forward axis).
float spread2=TanOuter*2;
// Engine convention (LightFunctionAtlasCommon.usf): UV.x follows the lamp's local Z, UV.y its local Y.
float3 d=normalize(float3(1,(UV.y-.5)*spread2,(UV.x-.5)*spread2));
float3 c=normalize(CamDir.xyz);
// Measure from true vertical, so leaning the lamp does not slide the pattern.
float3 dn=normalize(Down.xyz);
float3 e1=normalize(dn-c*dot(dn,c));
float3 e2=cross(c,e1);
// Screen angle around the lamp in degrees; 0 is straight down, negative is left.
float psi=atan2(dot(d,e2),dot(d,e1))*57.29578*Flip;
float x=(psi-Offset)/max(Spread,.1);
// Up to eight shafts, each (screen angle in degrees, width in degrees, strength), set at runtime from
// beam_shaft<i>_angle/_width/_amp so a reference's layout can be matched without rebuilding. The defaults
// are the first target's seven shafts. A calibration comb (RayComb) showed pattern angle and on-screen angle
// agree to within about 8 percent. The broad centre-to-edge falloff is the spotlight's own cone
// (spot_inner / spot_outer), not this pattern.
const float3 shafts[8]={S0.xyz,S1.xyz,S2.xyz,S3.xyz,S4.xyz,S5.xyz,S6.xyz,S7.xyz};
float v=Base;
[unroll] for(int i=0;i<8;++i){
 const float centers_i=shafts[i].x,widths_i=shafts[i].y,amps_i=shafts[i].z;
 // Each shaft breathes and sways a little, independently and slowly.
 // Nothing is ruler-made: each shaft has its own slowly changing strength and width.
 float amp=amps_i*(1.0+Irregular*1.4*(q.n(float2(T*.05+i*7.3,i*3.1))-.5));
 float wide=max(widths_i,.1)*max(Width,.1)*(1.0+Irregular*.8*(q.n(float2(i*5.7,T*.04+1.0))-.5));
 float dx=(x-centers_i-1.2*sin(T*.08+i*2.1))/wide;
 v+=amp*exp(-dx*dx);
}
// Uneven light across the lamp: broad and fine variation by angle, and along the
// depth of each shaft, as if the lens were dusty.
float alpha=acos(clamp(dot(d,c),-1.0,1.0))*57.29578;
float nb=q.n(float2(x*.21+T*.01,2.3));
float nf=q.n(float2(x*.9-T*.015,alpha*.06+5.1));
float na=q.n(float2(x*.33+9.0,alpha*.11+T*.02));
v*=1.0+Irregular*(.9*(nb-.5)+.22*(nf-.5)+.7*(na-.5));
// Calibration comb (RayComb 1): a thin shaft every 10 degrees, the centre one doubled.
if(Comb>.5){v=0;[unroll] for(int k=-5;k<=5;++k){float dk=(psi-10.0*k)/1.3;v+=(k==0?2.0:1.0)*exp(-dk*dk);}}
return lerp(1.0,v,saturate(Strength));
''',{'UV':node(m,unreal.MaterialExpressionTextureCoordinate),'T':node(m,unreal.MaterialExpressionTime),
 'Strength':scalar(m,0,'RayStrength'),'Base':scalar(m,.55,'RayBase'),'Spread':scalar(m,1,'RaySpread'),'Offset':scalar(m,0,'RayOffset'),'Flip':scalar(m,1,'RayFlip'),
 'TanOuter':scalar(m,1,'RayTanOuter'),'Irregular':scalar(m,.5,'RayIrregular'),'Comb':scalar(m,0,'RayComb'),'Width':scalar(m,1,'RayWidth'),
 'CamDir':node(m,unreal.MaterialExpressionVectorParameter,parameter_name='RayCamDir',default_value=unreal.LinearColor(.33,-.18,.93,0)),
 'Down':node(m,unreal.MaterialExpressionVectorParameter,parameter_name='RayDown',default_value=unreal.LinearColor(1,0,0,0)),
 **{f'S{i}':node(m,unreal.MaterialExpressionVectorParameter,parameter_name=f'Shaft{i}',default_value=unreal.LinearColor(*d,0))
    for i,d in enumerate(((-34,7,.5),(-24,6.5,.4),(-7.5,4.8,.2),(2.5,4.8,.35),(16.5,6.5,.4),(23,5,.25),(34.5,7,.45),(0,5,0)))}},unreal.CustomMaterialOutputType.CMOT_FLOAT1)
prop(gobo,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
save(m)
print('BEAM_GOBO_READY')
