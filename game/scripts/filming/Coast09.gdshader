shader_type spatial;
render_mode diffuse_burley;
uniform sampler2D pereda_grass : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D cliffs : filter_linear_mipmap, repeat_disable;
uniform sampler2D grains : filter_linear_mipmap, repeat_enable;
uniform sampler2D mask : filter_nearest, repeat_disable;
uniform bool use_mask=false;
varying vec3 p;
varying vec3 n;
void vertex(){p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;n=normalize(MODEL_NORMAL_MATRIX*NORMAL);}
void fragment(){
 vec2 grid=vec2((p.x+14692.)/500.,(5940.-p.z)/500.);
 if(p.y<.03) discard;
 if(use_mask && min(grid.x,grid.y)>=0. && grid.x<44. && grid.y<20. && texelFetch(mask,ivec2(floor(grid)),0).r>.5) discard;
 float sl=1.-max(n.y,0.);
 vec2 xy=p.xz; float a=.5+.11*sin(xy.x*.031+xy.y*.021)+.072*sin(xy.x*.079-xy.y*.051);
 vec3 grass=mix(vec3(.136,.233,.10),vec3(.290,.357,.169),a);
 vec3 g=texture(pereda_grass,xy*vec2(1.,-1.)/3.8).rgb;
 grass*=.94+g.g*.24;
 vec3 gravel=texture(grains,xy/3.9).rgb;
 vec3 sand=vec3(.67,.56,.38)*(.76+.44*gravel.r);
 float seam=.5+.5*sin(p.y*7.1+xy.x*.19-xy.y*.27+a*.9);
 vec3 rock=vec3(.45,.433,.385)*(.74+.16*seam+.20*gravel.g);
 rock*=mix(.72,1.,smoothstep(.3,3.,p.y));
 vec3 color=mix(sand,grass,smoothstep(.1,4.3,p.y));
 vec2 uv=(xy-vec2(2100.,-1280.))/vec2(990.,950.);
 vec3 m=vec3(0.);
 if(min(uv.x,uv.y)>0. && max(uv.x,uv.y)<1.)m=texture(cliffs,uv).rgb;
 color=mix(color,sand,smoothstep(.24,.69,m.r)*(1.-smoothstep(5.1,8.,p.y))*(1.-smoothstep(.19,.50,sl)));
 color=mix(color,rock,max(smoothstep(.19,.48,sl)*smoothstep(-.33,2.1,p.y),smoothstep(.31,.67,m.g)));
 ALBEDO=color; ROUGHNESS=.93;
}
