shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

uniform vec4 sea_color : source_color = vec4(.06,.25,.40,1.0);
uniform sampler2D shore_atlas : filter_linear, repeat_disable;
uniform bool foam_enabled = true;
uniform bool coast_rollout_enabled = false;
uniform sampler2D coast_rollout_atlas : filter_linear, repeat_disable;
uniform vec4 coast_rollout_bounds;
uniform bool covachos_coast_enabled = false;
uniform sampler2D covachos_coast_atlas : filter_linear, repeat_disable;
uniform vec4 covachos_coast_bounds;
uniform bool coast_pages_enabled = false;
uniform sampler2D coast_page_index : filter_nearest, repeat_disable;
uniform sampler2DArray coast_page_masks : filter_linear, repeat_disable;
uniform vec2 coast_page_origin;
uniform vec2 coast_page_size;
uniform float coast_page_m = 500.;

uniform bool ria_cubas_enabled = false;
uniform sampler2D ria_cubas_atlas : filter_linear, repeat_disable;
uniform vec4 ria_cubas_bounds;

// Tiny linear slope map, not a screen/depth/reflection texture.
uniform sampler2D water_slopes : filter_linear_mipmap, repeat_enable;
uniform bool use_water_slopes = false;
uniform bool water_lite = false;
uniform float frozen_phase = -1.0;
varying vec2 world_xz;

void vertex() {
	world_xz = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

float noise2(vec2 p) {
	vec2 i=floor(p), f=fract(p);
	f=f*f*(3.0-2.0*f);
	vec4 a=fract(sin(vec4(dot(i,vec2(79.3,163.7)),dot(i+vec2(1,0),vec2(79.3,163.7)),
		dot(i+vec2(0,1),vec2(79.3,163.7)),dot(i+vec2(1),vec2(79.3,163.7))))*43758.5453);
	return mix(mix(a.x,a.y,f.x),mix(a.z,a.w,f.x),f.y);
}

vec4 sample_coast_pages(vec2 pos) {
	if (!coast_pages_enabled) { return vec4(0.); }
	vec2 grid=(pos-coast_page_origin)/coast_page_m;
	vec2 cell=floor(grid);
	if (any(lessThan(cell,vec2(0.))) || any(greaterThanEqual(cell,coast_page_size))) { return vec4(0.); }
	vec2 encoded=floor(texture(coast_page_index,(cell+.5)/coast_page_size).rg*255.+.5);
	float id=encoded.r+256.*encoded.g;
	if (id<1.) { return vec4(0.); }
	float slot=(id-1.)-4.*floor((id-1.)*.25);
	float packed_side=coast_page_m+12.;
	vec2 offset=packed_side*vec2(mod(slot,2.),floor(slot*.5));
	vec2 uv=(offset+fract(grid)*coast_page_m+6.)/(2.*packed_side);
	return texture(coast_page_masks,vec3(uv,floor((id-1.)*.25)));
}

void fragment() {
	float phase = frozen_phase >= 0.0 ? frozen_phase : TIME;
	float foam=0.0;
	vec2 uv=(world_xz-vec2(2100.0,-1280.0))/vec2(990.0,950.0);
	vec2 ext=(world_xz-coast_rollout_bounds.xy)/max(vec2(1.),coast_rollout_bounds.zw);
	bool mag=min(uv.x,uv.y)>0.0 && max(uv.x,uv.y)<1.0;
	bool rollout=coast_rollout_enabled && min(ext.x,ext.y)>0.0 && max(ext.x,ext.y)<1.0;
	vec2 cov_uv=(world_xz-covachos_coast_bounds.xy)/max(vec2(1.),covachos_coast_bounds.zw);
	bool cov=covachos_coast_enabled && min(cov_uv.x,cov_uv.y)>0.0 && max(cov_uv.x,cov_uv.y)<1.0;
	vec4 coast_paged=(mag || rollout || cov) ? vec4(0.) : sample_coast_pages(world_xz);
	if (foam_enabled && (mag || rollout || cov || coast_paged.b>.004)) {
		vec2 shore=mag ? texture(shore_atlas,uv).rg : (rollout ? texture(coast_rollout_atlas,ext).rb : (cov ? texture(covachos_coast_atlas,cov_uv).rb : coast_paged.rb));
		if (shore.g>.004) {
			float d=10.0*shore.r;
			float width=.44+.38*noise2(world_xz*.31);
			float chop=noise2(world_xz*.63+vec2(.14,-.08)*phase);
			float crest=.62+.22*sin(phase*1.25+noise2(world_xz*.046)*6.28)+.51*chop;
			float lace=smoothstep(.38,.72,noise2(world_xz*1.36+vec2(.12,-.09)*phase));
			float inner=(1.0-smoothstep(.035,width,abs(d-crest)))*smoothstep(.26,.54,chop)*(.24+.60*lace);
			float spray=(1.0-smoothstep(.02,.48,abs(d-crest-1.22)))*lace*smoothstep(.56,.85,chop)*.68;
			foam=shore.g*max(inner,spray)*(1.0-smoothstep(.4,1.7,length(fwidth(world_xz))));
		}
	}
	vec3 base=sea_color.rgb;
	float estuary=0.;
	if (ria_cubas_enabled) {
		vec2 ruv=(world_xz-ria_cubas_bounds.xy)/ria_cubas_bounds.zw;
		if (min(ruv.x,ruv.y)>0. && max(ruv.x,ruv.y)<1.) {
			vec3 r=texture(ria_cubas_atlas,ruv).rgb;
			estuary=r.r;
			float grain=noise2(world_xz*.051)-.5;
			vec3 channel=vec3(.095,.255,.264)+grain*.045;
			vec3 banks=vec3(.32,.36,.264)+grain*.053;
			base=mix(base,mix(channel,banks,clamp(r.g*.81+r.b*.28,0.,.89)),estuary*.89);
			foam*=1.-estuary*.83;
		}
	}
	// One mipmapped slope read in the visible foreground. The texture already
	// contains the short ripples and the broad roll, so no second pass or map.
	vec2 view_delta = abs(CAMERA_POSITION_WORLD.xz - world_xz);
	float range_m = max(view_delta.x, view_delta.y);
	float reach = water_lite ? 190.0 : 370.0;
	float tone = 1.0;
	if (use_water_slopes && range_m < reach) {
		vec2 ripple_uv = world_xz * 0.072 + phase * vec2(-0.018, 0.009);
		// The grazing footprint grows with distance squared / camera height.
		// A conservative mip keeps the low, fast camera stable without derivatives.
		float lod = clamp(log2(max(range_m * range_m * 0.019 / max(CAMERA_POSITION_WORLD.y, 1.3), 1.0)), 0.0, 8.0);
		vec2 slope = textureLod(water_slopes, ripple_uv, lod).rg * 2.0 - 1.0;
		float range_fade = 1.0 - smoothstep(reach * 0.33, reach, range_m);
		slope *= range_fade * mix(0.22, 0.12, estuary) * (1.0 - 0.70 * foam);
		NORMAL = normalize(mat3(VIEW_MATRIX) * vec3(-slope.x, 1.0, -slope.y));
		tone += dot(slope, vec2(0.72, 0.35));
	}
	// Dielectric highlights use the existing sky. Far water stays at the
	// original flat normal, with no image reads or additional draw pass.
	ALBEDO = mix(base * vec3(0.86, 1.03, 0.90) * tone, vec3(0.76, 0.82, 0.82), foam * 0.82);
	ROUGHNESS = mix(mix(0.29, 0.37, estuary), 0.89, foam);
	METALLIC = 0.0;
	SPECULAR = 0.43;
}
