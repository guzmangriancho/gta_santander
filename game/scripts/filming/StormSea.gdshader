shader_type spatial;
render_mode cull_disabled, diffuse_burley, shadows_disabled, depth_prepass_alpha;
uniform float tm = 0.0;
uniform float swell = 1.0;
uniform vec2 origin;
varying float foam;
varying float height;
varying vec2 coord;
float g(float a) {return exp(-a*a);}
float noise2(vec2 q){return .5*sin(q.x*2.9+q.y*1.9)+.3*sin(q.y*4.4-q.x*3.6)+.2*sin(q.x*7.9+q.y*6.4);}
void vertex(){
 vec2 p=(MODEL_MATRIX*vec4(VERTEX,1.0)).xz-origin;
 vec2 d=vec2(.64,-.768); vec2 w=vec2(.768,.64);
 float x=dot(p,d), z=dot(p,w);
 float jitter=sin(z*.23)*.8+sin(z*.77)*.25;
 float fade=1.-smoothstep(24.,41.,length(p));
 float y=.20+.17*sin(x*.72+tm*1.65+z*.17)+.12*sin(z*.84-tm*1.9+x*.56)+.07*sin(x*1.94-z*.59+tm*2.1);
 foam=.025;
 for (int i=0;i<3;i++){
  float birth=float(i)*4.65+2.15;
  float age=tm-birth;
  float center=5.3-age*5.3;
  float wi=11.5+float(i)*2.5;
  float strength=(3.6+float(i)*.85) * (1.-smoothstep(.05,1.43,age)) * smoothstep(-4.8,-2.6,age)*g(z/wi);
  float s=x-center-jitter;
  float shoulder=(s<0.?2.25:3.8);
  float lobe=g(s/shoulder); float lip=g((s+.85)/.66);
  y+=swell*strength*(lobe*.87 + lip*.16);
  VERTEX.xz-=d*lip*strength*.29*fade*swell;
  foam+=swell*(.73*lip + .19*g((s-1.6)/1.72))*strength*.27;
  float pool=(1.-smoothstep(.66,2.9,age))*smoothstep(-.05,.34,age)*g((x+.9+age*.5)/4.8)*g(z/(4.7+5.*max(age,0.)));
  foam+=swell*pool*.83;
 }
 float rough=noise2(vec2(x,z)*.75+vec2(tm*1.8,-tm*.42));
 height=y*fade; VERTEX.y+=height+.042*fade*rough;
 foam=foam*fade;
 coord=p;
}
void fragment(){
 float edge=1.-smoothstep(28.,40.,length(coord));
 vec3 new_normal=normalize(cross(dFdx(VERTEX),dFdy(VERTEX)));
 NORMAL=dot(NORMAL,new_normal)<0.?-new_normal:new_normal;
 float rip=noise2(coord*1.75+tm*.3);
 float lace=noise2(coord*4.1+vec2(tm*.8,-tm*1.65));
 float blend=smoothstep(.31,.81,foam+foam*(rip*.58+lace*.44));
 vec3 deep=vec3(.027,.170,.195);
 vec3 crest=vec3(.14,.43,.43);
 vec3 color=mix(deep,crest,clamp(height*.19+.10+rip*.055,0.,.86));
 color=mix(color,vec3(.87,.93,.90),blend);
 ALBEDO=color; ROUGHNESS=mix(.28,.87,blend); SPECULAR=.39;
 EMISSION=color*(.12+.14*blend); ALPHA=edge;
}
