class_name OverviewTerrain
extends Node3D

## Manages the infinite sea plane at y=0 and the coarse 50m OverviewTerrain horizon mesh.
## Automatically discards any fragment covered by a currently streamed high-detail 500m chunk.

var _grid_nx: int = 44
var _grid_ny: int = 20
var _chunk_mask_img: Image
var _chunk_mask_tex: ImageTexture
var _overview_mi: MeshInstance3D
var _sea_mi: MeshInstance3D
var _mask_dirty: bool = false


const TERRAIN_SHADER_SRC := """shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

uniform bool use_chunk_mask = false;
uniform sampler2D chunk_mask_tex : filter_nearest, repeat_disable, hint_default_black;
uniform vec2 grid_origin_world_xz = vec2(-14692.0, 5940.0);
uniform float chunk_size_m = 500.0;
uniform ivec2 grid_size_xy = ivec2(44, 20);

// Local production material. Separate from the opt-in capture pilots, so
// neither the rest of Santander nor the accepted Mataleñas look is repainted.
uniform bool golf_matalenas_enabled = false;
uniform bool cafe_faro_paving_enabled = false;
uniform sampler2D cafe_faro_paving : filter_linear_mipmap, repeat_disable, hint_default_black;
uniform sampler2D golf_matalenas_atlas : filter_linear_mipmap, repeat_disable, hint_default_black;
uniform bool pereda_grass_enabled = false;
uniform sampler2D pereda_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool centro_paving = false;
uniform bool physical_sidewalks = false;
uniform sampler2D centro_paving_mask : filter_linear, repeat_disable;
uniform bool paving_pages_enabled = false;
uniform sampler2D paving_page_index : filter_nearest, repeat_disable;
uniform sampler2DArray paving_page_masks : filter_linear, repeat_disable;
uniform vec2 paving_grid_origin;
uniform ivec2 paving_grid_size;
uniform float paving_page_m;
uniform float paving_gutter_m;
uniform bool paving_rollout_enabled = false;
uniform sampler2D paving_rollout_index : filter_nearest, repeat_disable;
uniform sampler2DArray paving_rollout_atlas : filter_linear, repeat_disable;
uniform vec2 paving_rollout_origin;
uniform ivec2 paving_rollout_size;
uniform sampler2D paving_road_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 paving_road_tile_m = vec2(2.);
uniform bool paving_road_texture_enabled = false;
uniform bool paving_tiles_enabled = false;
uniform sampler2D paving_tiles : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 paving_tile_size_m = vec2(2.);
uniform vec4 paving_tint : source_color = vec4(.74,.71,.67,1.);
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

uniform bool magdalena_cliffs = false;
uniform bool magdalena_wet_toe = true;
uniform bool magdalena_grain = true;
uniform sampler2D magdalena_coast_mask : filter_linear, repeat_disable;
uniform sampler2D coast_grains : filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool liencres_valdearenas_enabled = false;
uniform sampler2D liencres_valdearenas : filter_linear, repeat_disable;
uniform bool liencres_canallave_enabled = false;
uniform sampler2D liencres_canallave : filter_linear, repeat_disable;
uniform bool ria_land_enabled = false;
uniform sampler2D ria_land_atlas : filter_linear, repeat_disable;
uniform bool pedrena_golf_enabled = false;
uniform sampler2D pedrena_golf_atlas : filter_linear, repeat_disable;

uniform bool puntal_sand_enabled = false;
uniform sampler2D puntal_sand : filter_linear, repeat_disable;
uniform bool somo_e_enabled = false;
uniform sampler2D somo_e : filter_linear, repeat_disable;
uniform bool somo_w_enabled = false;
uniform sampler2D somo_w : filter_linear, repeat_disable;
uniform bool madero_enabled = false;
uniform sampler2D madero_atlas : filter_linear, repeat_disable;
uniform bool virgen_rock_enabled = false;
uniform sampler2D virgen_rock : filter_linear, repeat_disable;
uniform bool sardinero_sand_enabled = false;
uniform sampler2D sardinero_sand : filter_linear, repeat_disable;
uniform bool pilot_enabled = false;
uniform bool pilot_coast = false;
uniform bool pilot_beach = false;
uniform sampler2D pilot_atlas : filter_linear, repeat_disable;
uniform sampler2D pilot_grains : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 pilot_bounds;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float coast_hash(vec2 p) {
	return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);
}

float coast_noise(vec2 p) {
	vec2 i=floor(p), f=fract(p);
	vec2 s=f*f*(3.0-2.0*f);
	return mix(mix(coast_hash(i),coast_hash(i+vec2(1,0)),s.x),
		mix(coast_hash(i+vec2(0,1)),coast_hash(i+vec2(1,1)),s.x),s.y);
}

// Broad bedding planes with unequal courses and offset transverse joints.
// Coordinates are world metres: both detail LODs keep the same lithology.
vec3 coast_limestone(vec3 p, vec2 grain, float detail) {
	float u=dot(p.xz,vec2(.82,-.57));
	float v=dot(p.xz,vec2(.57,.82));
	float layer=(p.y+v*.155+u*.024)/2.2;
	layer+=(coast_noise(vec2(u*.041,v*.025))-.5)*.70;
	layer+=(coast_noise(vec2(u*.137,v*.087))-.5)*.20;
	layer+=(coast_noise(vec2(u*.21,v*.18))-.5)*.15;
	float row=floor(layer);
	float first=coast_hash(vec2(row,17.0));
	float run=u/(9.0+first*16.0)+first*2.8+v*.024;
	run+=.15*fract(layer)+.35*(coast_noise(vec2(v*.11,u*.14))-.5);
	float block=coast_hash(vec2(floor(run),row));
	float fuzz=max(.012,max(fwidth(layer),fwidth(run))*.55);
	float broken=coast_noise(vec2(u*.064+row*1.71,v*.15));
	float joint=(1.0-smoothstep(.009,.036+fuzz,min(fract(layer),1.0-fract(layer))))*smoothstep(.28,.65,broken)*.51;
	joint=max(joint,(1.0-smoothstep(.012,.042+fuzz,min(fract(run),1.0-fract(run))))*(.10+block*.26)*smoothstep(.15,.64,broken));
	float ledge=1.0-smoothstep(.035,.135+fuzz,abs(fract(layer)-.13));
	float mid=coast_noise(vec2(u*.026,v*.041));
	vec2 micro=vec2(u*.32+v*.11,v*.56);
	float facet=coast_hash(floor(micro)+step(1.,fract(micro.x)+fract(micro.y))*.51)-.5;
	float base=.465+.074*(mid-.5)+.046*(coast_noise(micro)-.5);
	float rock=base+detail*((first-.5)*.075+(block-.5)*.071+facet*.038-joint*.16+ledge*.032);
	rock+=(grain.x-.5)*.034+(grain.y-.5)*.027;
	rock*=mix(.82,1.0,smoothstep(.20,3.1,p.y));
	return rock*vec3(1.038,1.017,.973);
}

// Metre scale projections keep steep cliff faces from stretching the
// texture. The terrain grain is deterministic and sampled with mipmaps.
vec2 limestone_triplanar(vec3 p, vec3 normal) {
	vec3 w=pow(abs(normal),vec3(4.0));
	w/=max(dot(w,vec3(1.0)),.0001);
	vec2 grain=texture(coast_grains,p.yz/1.4+vec2(.18,.61)).rg*w.x;
	grain+=texture(coast_grains,p.xz/1.4).rg*w.y;
	grain+=texture(coast_grains,p.xy/1.4+vec2(.55,.12)).rg*w.z;
	return grain;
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

// Each 125 m core includes a six-metre halo. Sixteen cores per array layer
// fit the world rollout on GPUs with the OpenGL minimum of 256 layers.
vec2 sample_paving_rollout(vec2 pos) {
	vec2 page=(pos-paving_rollout_origin)/125.;
	ivec2 cell=ivec2(floor(page));
	if (any(lessThan(cell,ivec2(0))) || any(greaterThanEqual(cell,paving_rollout_size))) { return vec2(0.); }
	vec2 encoded=texelFetch(paving_rollout_index,cell,0).rg;
	float id=round(255.*encoded.r)+256.*round(255.*encoded.g)-1.;
	if (id<0.) { return vec2(0.); }
	float slot=mod(id,16.);
	vec2 base=137.*vec2(mod(slot,4.),floor(slot/4.));
	vec2 uv=(base+125.*fract(page)+6.)/548.;
	return texture(paving_rollout_atlas,vec3(uv,floor(id/16.))).rg;
}

// Reuse the Pereda lawns' original albedo and 3.8 m UV scale. Larger
// continuous patches wash between two hues without tiled mowing bands.
vec3 sample_pereda_turf(vec2 p, float y) {
	vec2 uv_grass=p*vec2(1.,-1.)/3.8;
	// Fade the repeating micro pattern from aerial/oblique views while
	// retaining the park's measured mean and non-repeating macro colour.
	float detail=1.-smoothstep(.018,.100,max(length(dFdx(uv_grass)),length(dFdy(uv_grass))));
	vec3 turf=texture(pereda_grass,uv_grass,5.0*(1.-detail)).rgb;
	float patch=.69*coast_noise(p*.027+vec2(8.,3.))+.31*coast_noise(p*.081);
	vec3 variation=mix(vec3(.85,.91,.91),vec3(1.17,1.10,1.03),patch);
	float h=clamp((y-45.)/155.,0.,1.);
	turf*=variation*mix(vec3(1.),vec3(1.16,1.045,1.11),h);
	return turf;
}

void fragment() {
	if (use_chunk_mask) {
		int cx = int(floor((v_world_pos.x - grid_origin_world_xz.x) / chunk_size_m));
		int cy = int(floor((grid_origin_world_xz.y - v_world_pos.z) / chunk_size_m));
		if (cx >= 0 && cx < grid_size_xy.x && cy >= 0 && cy < grid_size_xy.y) {
			float loaded = texelFetch(chunk_mask_tex, ivec2(cx, cy), 0).r;
			if (loaded > 0.5) {
				discard;
			}
		}
	}

	float y = v_world_pos.y;
	float slope = 1.0 - clamp(v_world_nrm.y, 0.0, 1.0);

	vec3 col_seabed = vec3(0.11, 0.21, 0.27);
	vec3 col_sand = vec3(0.76, 0.71, 0.56);
	vec3 col_grass_low = vec3(0.28, 0.48, 0.24);
	vec3 col_grass_high = vec3(0.36, 0.50, 0.25);
	vec3 col_hill_top = vec3(0.42, 0.44, 0.30);
	vec3 col_cliff = vec3(0.46, 0.45, 0.42);

	float surface_roughness = 0.92;
	float micro_height = 0.0;
	vec3 col;
	if (y < -0.15) {
		col = col_seabed;
	} else if (y < 2.2) {
		float t = clamp((y + 0.15) / 2.35, 0.0, 1.0);
		col = mix(col_sand, col_grass_low, smoothstep(0.65, 1.0, t));
	} else if (y < 90.0) {
		col = mix(col_grass_low, col_grass_high, clamp((y - 2.2) / 88.0, 0.0, 1.0));
	} else {
		col = mix(col_grass_high, col_hill_top, clamp((y - 90.0) / 130.0, 0.0, 1.0));
	}

	vec3 pereda_turf = vec3(0.0);
	bool base_has_turf = pereda_grass_enabled && y > 2.2 && slope < .44;
	if (base_has_turf) {
		pereda_turf=sample_pereda_turf(v_world_pos.xz,y);
		float grass_cover=smoothstep(2.2,3.5,y);
		col=mix(col,pereda_turf,grass_cover);
	}

	// Cliffs & synthetic channel banks shaded with Cantabrian limestone rock
	float rock_t = smoothstep(0.20, 0.44, slope);
	if (y > -0.5) {
		col = mix(col, col_cliff, rock_t);
	}

	if (ria_land_enabled && y > -.2 && y < 4.5) {
		vec2 ruv=(v_world_pos.xz-vec2(2658.,1070.))/vec2(3640.,2840.);
		if (min(ruv.x,ruv.y)>0. && max(ruv.x,ruv.y)<1.) {
			vec3 est=texture(ria_land_atlas,ruv).rgb;
			float crisp=coast_noise(v_world_pos.xz*.31);
			vec3 silt=vec3(.38,.33,.235)*(.91+crisp*.17);
			vec3 marsh=vec3(.24,.37,.195)*(.86+crisp*.21);
			col=mix(col,mix(silt,marsh,smoothstep(.04,1.27,y+crisp*.45)),smoothstep(.13,.63,est.b)*(1.-smoothstep(2.4,4.5,y)));
		}
	}
	if (pedrena_golf_enabled) {
		vec2 guv=(v_world_pos.xz-vec2(2798.,1570.))/vec2(860.,970.);
		if (min(guv.x,guv.y)>0. && max(guv.x,guv.y)<1.) {
			vec4 g=texture(pedrena_golf_atlas,guv);
			float stripes=sin(dot(v_world_pos.xz,vec2(.25,.11)))*.014;
			float grain=coast_noise(v_world_pos.xz*.16)*.08;
			col=mix(col,vec3(.272,.48,.205)+stripes+grain,g.r*.85);
			col=mix(col,vec3(.33,.52,.23)+stripes*.44,g.g*.83);
			col=mix(col,vec3(.11,.21,.18)+grain*.29,smoothstep(.05,.40,g.b));
			col=mix(col,vec3(.70,.64,.48)*(.96+grain),smoothstep(.43,.90,g.b));
		}
	}

	// Primera del Sardinero beside Maremondo: this surveyed upper beach sits
	// above the generic 2.2 m altitude cutoff for sand. Color the native terrain
	// in a feathered strip, so both LODs follow the actual terrain without overlaps.
	if (v_world_pos.x > 1460.0 && v_world_pos.x < 1680.0 && v_world_pos.z > -1300.0 && v_world_pos.z < -1060.0) {
		vec2 p = v_world_pos.xz - vec2(1584.0, -1112.0);
		float u = dot(p, vec2(0.7141, 0.7001));
		float v = dot(p, vec2(0.7001, -0.7141));
		float inland = 9.6 + 0.095 * max(u - 38.0, 0.0) * max(u - 38.0, 0.0);
		float limits = smoothstep(-190.0, -106.0, u) * (1.0 - smoothstep(62.0, 72.0, u));
		float sand = limits * smoothstep(inland - 0.8, inland + 1.8, v);
		sand *= (1.0 - smoothstep(5.1, 6.8, y)) * (1.0 - smoothstep(0.38, 0.55, slope));
		float grain = fract(sin(dot(floor(v_world_pos.xz * 43.0), vec2(12.9898, 78.233))) * 43758.5453);
		col = mix(col, vec3(0.73, 0.65, 0.48) * mix(0.96, 1.03, grain), sand);
	}

	if (pilot_enabled && (y > 0.035 || (pilot_coast && y >= 0.0))) {
		vec2 uv_pilot = (v_world_pos.xz - pilot_bounds.xy) / pilot_bounds.zw;
		if (min(uv_pilot.x, uv_pilot.y) > 0.0 && max(uv_pilot.x, uv_pilot.y) < 1.0) {
			vec3 classes = texture(pilot_atlas, uv_pilot).rgb;
			if (pilot_beach) {
				// Beach paint must never wash onto the cliff top above the cove.
				classes.r *= 1.0 - smoothstep(4.2, 7.0, y);
			}
			vec3 grain = texture(pilot_grains, v_world_pos.xz / 8.0).rgb;
			vec3 broad = texture(pilot_grains, v_world_pos.xz / 33.0 + vec2(0.4,0.7)).rgb;
			float bed = smoothstep(0.16, 0.33, slope);
			vec3 sand_p = vec3(0.72,0.62,0.44) * (0.88 + grain.r*0.13 + broad.r*0.05);
			vec3 rock_p = mix(vec3(0.44,0.39,0.32), vec3(0.57,0.53,0.47), clamp(broad.g*0.54 + 0.27+bed*.14,0.,1.)) * (0.82+grain.g*.21);
			vec3 grass_p = vec3(0.30,0.37,0.20) * (0.78 + grain.b*.21 + broad.b*.10);
			col = mix(col, grass_p, classes.b * (0.9 - 0.30*bed));
			col = mix(col, sand_p, classes.r * (1.0 - smoothstep(0.18, 0.42, slope)));
			float rock_cover = classes.g * (0.88 + 0.12*bed);
			if (pilot_coast) {
				rock_cover = mix(rock_cover, classes.g, smoothstep(0.28,0.88,classes.g));
				rock_p *= mix(0.84, 1.0, smoothstep(0.1, 2.4, y));
			}
			col = mix(col, rock_p, rock_cover);
		}
	}
	if ((magdalena_cliffs || coast_rollout_enabled || covachos_coast_enabled || coast_pages_enabled) && !pilot_enabled && y >= -0.08) {
		vec2 uv = (v_world_pos.xz - vec2(2100.0,-1280.0)) / vec2(990.0,950.0);
		vec2 rollout_uv = (v_world_pos.xz - coast_rollout_bounds.xy) / max(vec2(1.),coast_rollout_bounds.zw);
		bool mag = magdalena_cliffs && min(uv.x,uv.y) > 0.0 && max(uv.x,uv.y) < 1.0;
		bool rollout = coast_rollout_enabled && min(rollout_uv.x,rollout_uv.y)>0.0 && max(rollout_uv.x,rollout_uv.y)<1.0;
		vec2 cov_uv=(v_world_pos.xz-covachos_coast_bounds.xy)/max(vec2(1.),covachos_coast_bounds.zw);
		bool cov=covachos_coast_enabled && min(cov_uv.x,cov_uv.y)>0.0 && max(cov_uv.x,cov_uv.y)<1.0;
		vec4 coast_paged=(mag || rollout || cov) ? vec4(0.) : sample_coast_pages(v_world_pos.xz);
		// R carries shore distance underwater. A high R on confirmed dry port
		// terrain means quay fill, leaving its geometry and roads untouched.
		float quay=smoothstep(.52,.84,coast_paged.r)*smoothstep(.06,.26,y)
			*(1.-smoothstep(2.2,3.9,y))*(1.-smoothstep(.13,.52,slope));
		if (quay>.001 && coast_paged.b<.008) {
			vec3 aggregate=texture(coast_grains,v_world_pos.xz/3.9).rgb;
			col=mix(col,vec3(.37,.37,.35)*(.93+.14*aggregate.r),quay);
		}
		if (mag || rollout || cov || max(coast_paged.g,coast_paged.a)>.002) {
			vec3 masks;
			if (mag) {
				masks=texture(magdalena_coast_mask,uv).rgb;
			} else if (rollout) {
				masks=vec3(0.,texture(coast_rollout_atlas,rollout_uv).g,0.);
			} else {
				vec4 c=cov ? texture(covachos_coast_atlas,cov_uv) : coast_paged;
				masks=vec3(c.a,c.g,0.);
			}
			vec2 p=v_world_pos.xz;
			vec3 grain=texture(coast_grains,p/8.0).rgb;
			vec3 broad=texture(coast_grains,p/37.0).rgb;
			float crisp = (coast_noise(p*.28)-.5)*.40 + (coast_noise(p*.093)-.5)*.28;
			float rock=smoothstep(.36,.62,masks.g+crisp);
			if (!mag) { rock *= smoothstep(.10,.45,masks.g); }
			float sand=smoothstep(.24,.69,masks.r+crisp*.36)
				*(1.0-smoothstep(5.1,8.0,y))*(1.0-smoothstep(.19,.50,slope));
			if (masks.b > .002 && y > 2.4 && slope < .51) {
				// Keep the coastal meadow mask, but use the same lawn as the base terrain.
				vec3 greens;
				if (pereda_grass_enabled) {
					greens=base_has_turf ? pereda_turf : sample_pereda_turf(p,y);
				} else {
					float meadow=.73*coast_noise(p*.009+vec2(5.1,.9))+.27*coast_noise(p*.024);
					float exposure=clamp(.48+.51*(meadow-.5)+.28*(v_world_nrm.x-v_world_nrm.z)+.12*(broad.b-.5),0.,1.);
					greens=mix(vec3(.275,.411,.246),vec3(.380,.477,.276),exposure);
					greens*=.94+grain.b*.10;
				}
				col=mix(col,greens,masks.b*(1.0-smoothstep(.16,.51,slope))*smoothstep(2.4,5.5,y));
			}
			col=mix(col,vec3(.73,.64,.47)*(.91+grain.r*.15),sand);
			if (rock > .001 || (masks.b > .62 && slope > .25)) {
				float face=smoothstep(.25,.48,slope)*masks.b*smoothstep(3.5,9.,y);
				float foot=max(rock,face);
				float detail=1.0-smoothstep(.24,.98,length(fwidth(p)));
				vec3 limestone=coast_limestone(v_world_pos,vec2(grain.g,broad.g),.30+.7*detail);
				if (magdalena_wet_toe && y < 2.9 && masks.g > .39 && masks.r < .23) {
					// World-space patches hug the splash zone, not the sand or the upper cliff.
					float fringe=1.0-smoothstep(.24,2.9,y);
					float shelter=.66*coast_noise(p*.40)+.34*coast_noise(p*1.31+vec2(8.13,2.17));
					float wet=fringe*(.45+.55*smoothstep(.18,.7,shelter));
					limestone*=mix(vec3(1.0),vec3(.71,.73,.72),wet);
					// Dark algae at the lowest exposed foot, olive growth in sheltered pockets above it.
					float growth=smoothstep(.51,.69,shelter)*(1.0-smoothstep(1.15,2.4,y));
					growth*=smoothstep(.43,.68,masks.g)*(1.0-smoothstep(.12,.46,slope));
					vec3 tint=mix(vec3(.175,.194,.142),vec3(.309,.338,.238),smoothstep(.24,.98,y));
					limestone=mix(limestone,tint,growth*.57);
					surface_roughness=mix(.92,.46,wet*foot*(1.0-.55*growth));
				}
				if (magdalena_grain) {
					float pixel=length(fwidth(v_world_pos));
					float near_grain=(1.0-smoothstep(.065,.28,pixel));
					if (near_grain>.002) {
						vec2 fine=limestone_triplanar(v_world_pos,v_world_nrm);
						limestone*=1.0+near_grain*(.21*(fine.r-.5)+.20*(fine.g-.5));
						micro_height=(fine.r*.37+fine.g*.63-.5)*.012*near_grain*foot;
					}
				}
				col=mix(col,limestone,foot);
			}
		}
	}
	// Photo-checked Piquío atlas on the existing dry beach at every terrain tier.
	// Paved surfaces apply afterwards. This never edits terrain or the sea shader.
	if (sardinero_sand_enabled && y > .15 && !pilot_enabled) {
		vec2 uv_sard = (v_world_pos.xz - vec2(928.,-2175.))/vec2(1272.,2025.);
		if (min(uv_sard.x,uv_sard.y)>0. && max(uv_sard.x,uv_sard.y)<1.) {
			float sand_cover = texture(sardinero_sand,uv_sard).r;
			sand_cover *= smoothstep(.15,.42,y)*(1.-smoothstep(7.,9.,y))*(1.-smoothstep(.19,.42,slope));
			vec3 grain = texture(coast_grains,v_world_pos.xz/8.).rgb;
			vec3 broad = texture(coast_grains,v_world_pos.xz/33.+vec2(.4,.7)).rgb;
			col = mix(col,vec3(.73,.64,.47)*(.87+grain.r*.13+broad.r*.06),sand_cover);
		}
	}
	// Mataleñas: three traced surface classes, on the same terrain at every LOD.
	// Atlas values are coverage, not orthophoto pixels or physical surface heights.
	if (golf_matalenas_enabled && !pilot_enabled && y > 8.5) {
		vec2 p = v_world_pos.xz;
		vec2 uv = (p - vec2(758., -3050.)) / 950.;
		if (min(uv.x, uv.y) > 0. && max(uv.x, uv.y) < 1.) {
			vec3 cover = texture(golf_matalenas_atlas, uv).rgb;
			if (max(cover.r, max(cover.g, cover.b)) > .009) {
				float low_slope = 1. - smoothstep(.14, .30, slope);
				float pixels = max(length(dFdx(p)), length(dFdy(p)));
				float mowing = .022 * sin(dot(p, vec2(.27, 1.06))) * (1. - smoothstep(.24, 1.1, pixels));
				float broad = coast_noise(p * .033);
				float grass_grain = texture(coast_grains, p / 3.8).b;
				float lawn = pereda_grass_enabled ? texture(pereda_grass, p * vec2(1.,-1.) / 3.8).g : .35;
				float fine = (lawn - .35) * .26 * (1. - smoothstep(.12, .8, pixels));
				vec3 fairway = mix(vec3(.247,.385,.176), vec3(.311,.444,.205), broad);
				vec3 green = mix(vec3(.293,.447,.188), vec3(.345,.488,.211), broad);
				fairway *= .96 + .085*grass_grain + fine + mowing;
				green *= .97 + .065*grass_grain + fine*.55 + mowing*.58;
				float sand_grain = texture(coast_grains, p / 1.45).r;
				vec3 sand = vec3(.57,.50,.37) * (.82 + .26*sand_grain + .075*broad);
				col = mix(col, fairway, cover.r*low_slope);
				col = mix(col, green, cover.g*low_slope);
				// A narrow warmer edge suggests the soil in the bunker lip.
				float lip = smoothstep(.17,.63,cover.b) - smoothstep(.70,.96,cover.b);
				col = mix(col, vec3(.31,.256,.161), lip*.65*low_slope);
				col = mix(col, sand, smoothstep(.36,.77,cover.b)*low_slope);
				surface_roughness = mix(surface_roughness,.97,cover.b*low_slope);
			}
		}
	}
	// Hand traced sand, exposed dune and limestone on the native triangles.
	if (y > .025) {
		vec3 beach = vec3(0.);
		vec2 v = (v_world_pos.xz - vec2(-14642.,890.))/1800.;
		vec2 c = (v_world_pos.xz - vec2(-13442.,385.))/950.;
		if (liencres_valdearenas_enabled && min(v.x,v.y)>0. && max(v.x,v.y)<1.) {
			beach = texture(liencres_valdearenas,v).rgb;
		}
		if (liencres_canallave_enabled && min(c.x,c.y)>0. && max(c.x,c.y)<1.) {
			beach = max(beach,texture(liencres_canallave,c).rgb);
		}
		if (max(max(beach.r,beach.g),beach.b)>.002) {
			vec2 p = v_world_pos.xz;
			float macro = coast_noise(p*.083)+.5*coast_noise(p*.263+vec2(3.,1.));
			float grit = texture(coast_grains,p/7.).r;
			float dry = smoothstep(.025,.49,y);
			vec3 sand = mix(vec3(.54,.48,.35),vec3(.77,.69,.53),dry);
			sand *= .89+.11*macro+.06*grit;
			float dry_dune = (1.-smoothstep(.57,.93,macro))*.81;
			vec3 dune = mix(sand,vec3(.51,.48,.30)*(.91+.18*grit),dry_dune);
			vec3 rock = vec3(.46,.435,.39)*(.88+.14*macro+.09*grit);
			col=mix(col,sand,beach.r*(1.-smoothstep(.36,.61,slope)));
			col=mix(col,dune,beach.g*smoothstep(1.9,4.,y)*(1.-smoothstep(.36,.65,slope)));
			col=mix(col,rock,beach.b*smoothstep(.025,.40,y));
		}
	}
	if (puntal_sand_enabled && y > .025) {
		vec2 p=v_world_pos.xz;
		vec2 uv=(p-vec2(1408.,40.))/vec2(3650.,1450.);
		if (min(uv.x,uv.y)>0. && max(uv.x,uv.y)<1.) {
			vec2 dune=texture(puntal_sand,uv).rg;
			if (dune.r>.002) {
				vec3 grains=texture(coast_grains,p/8.0).rgb;
				float dry=smoothstep(.025,.54,y);
				float m=.61*coast_noise(p*.088)+.39*coast_noise(p*.234);
				vec3 sand=mix(vec3(.51,.445,.327),vec3(.77,.69,.53),dry);
				sand*=.88+.15*grains.r+.045*m;
				vec3 tussock=mix(vec3(.48,.43,.29),vec3(.59,.54,.34),grains.g);
				float patches=1.-smoothstep(.49,.72,m);
				col=mix(col,sand,dune.r);
				col=mix(col,tussock,dune.g*patches*smoothstep(.75,2.5,y)*.71);
			}
		}
	}
	if (virgen_rock_enabled && y > -.04) {
		vec2 p=v_world_pos.xz;
		vec2 uv_virgen=(p-vec2(-6542.,-2250.))/800.;
		if (min(uv_virgen.x,uv_virgen.y)>0. && max(uv_virgen.x,uv_virgen.y)<1.) {
			vec2 coast=texture(virgen_rock,uv_virgen).rg;
			float bare=coast.r;
			float sand=coast.g;
			if (sand>.002 && y>.014) {
				float damp=smoothstep(.06,1.40,y);
				vec3 grain=texture(coast_grains,p/6.).rgb;
				vec3 arena=mix(vec3(.54,.465,.34),vec3(.76,.681,.515),damp);
				col=mix(col,arena*(.87+.20*grain.r+.055*coast_noise(p*.11)),sand);
			}
			if (bare>.002) {
				vec3 grit=texture(coast_grains,p/6.8).rgb;
				float bands=.75+.25*coast_noise(p*vec2(.10,.27));
				vec3 pale=vec3(.46,.435,.393)*(.88+.19*bands+.13*grit.g);
				vec3 wet=vec3(.30,.28,.26)*(.92+.16*grit.b);
				col=mix(col,mix(wet,pale,smoothstep(.01,1.2,y)),bare);
			}
		}
	}
	if (madero_enabled && y > -.02) {
		vec2 p=v_world_pos.xz;
		vec2 uv=(p-vec2(-12288.,-630.))/560.;
		if (min(uv.x,uv.y)>0. && max(uv.x,uv.y)<1.) {
			vec3 edge=texture(madero_atlas,uv).rgb;
			if (max(edge.r,edge.b)>.002) {
				vec3 grain=texture(coast_grains,p/8.).rgb;
				vec3 sand=mix(vec3(.49,.405,.295),vec3(.735,.62,.445),smoothstep(.04,1.35,y));
				float ribs=coast_noise(vec2(dot(p,vec2(.44,.95))*.23,y*.62));
				vec2 bed=vec2(dot(p,vec2(.84,.54)),dot(p,vec2(-.54,.84)));
				vec2 q=bed*vec2(.56,1.25);
				float pebble=1.-smoothstep(.13,.32,length(fract(q)-.5));
				pebble*=smoothstep(.38,.63,coast_hash(floor(q)))*smoothstep(0.,.59,edge.g);
				vec3 pebbles=mix(vec3(.61,.50,.364),vec3(.26,.225,.190),pebble*.85)*(.91+.13*grain.r+.12*ribs);
				micro_height+=pebble*.046;
				vec3 warm_cliff=coast_limestone(v_world_pos,grain.rg,1.)*vec3(1.04,.936,.839);
				col=mix(col,sand*(.93+.12*ribs+.08*grain.r),edge.r);
				col=mix(col,pebbles,edge.g*.87);
				col=mix(col,warm_cliff,edge.b);
			}
		}
	}
	if (somo_w_enabled && y > -.02) {
		vec2 p=v_world_pos.xz;
		vec2 uv=(p-vec2(-11913.,-1316.))/640.;
		if (min(uv.x,uv.y)>0. && max(uv.x,uv.y)<1.) {
			vec3 west=texture(somo_w,uv).rgb;
			if (max(west.r,max(west.g,west.b))>.002) {
				vec2 grain=limestone_triplanar(v_world_pos,v_world_nrm);
				vec3 rock=coast_limestone(v_world_pos,grain,1.)*vec3(.91,.933,.907);
				float lichen=coast_noise(p*.19)*coast_noise(p*.067);
				rock=mix(rock,rock*vec3(.70,.78,.59),smoothstep(.16,.44,lichen)*smoothstep(.33,.85,v_world_nrm.y)*.48);
				float wet=smoothstep(.03,1.61,y);
				vec3 sand=mix(vec3(.45,.38,.283),vec3(.73,.641,.485),wet);
				vec2 q=p*.88; vec2 c=floor(q);
				vec2 delta=fract(q)-vec2(.24+.52*coast_hash(c),.27+.44*coast_hash(c+9.));
				float cobble=(1.-smoothstep(.15,.32,length(delta)))*smoothstep(.15,.79,coast_hash(c+42.));
				vec3 toe=mix(vec3(.41,.385,.337),rock*.58,cobble*.91);
				col=mix(col,sand*(.94+.12*grain.x),west.r);
				col=mix(col,toe*(.82+.18*wet+.14*grain.y),west.g);
				float rock_edge=max(west.b,west.g*smoothstep(.13,.47,1.-v_world_nrm.y)*.75);
				col=mix(col,rock,rock_edge);
				micro_height+=west.g*cobble*.045;
			}
		}
	}

	if (somo_e_enabled && y > -.02) {
		vec2 p=v_world_pos.xz;
		vec2 uv=(p-vec2(-11913.,-1316.))/640.;
		if (min(uv.x,uv.y)>0. && max(uv.x,uv.y)<1.) {
			vec3 east=texture(somo_e,uv).rgb;
			if (max(east.r,max(east.g,east.b))>.002) {
				vec2 grain=limestone_triplanar(v_world_pos,v_world_nrm);
				vec3 rock=coast_limestone(v_world_pos,grain,1.)*vec3(.97,.95,.908);
				float cushion=smoothstep(.30,.66,coast_noise(p*.07))*.64;
				float moss=smoothstep(.53,.97,v_world_nrm.y)*smoothstep(4.,10.,y)*cushion;
				rock=mix(rock,vec3(.258,.294,.17)*(.86+.25*grain.x),moss);
				float wet=smoothstep(.06,1.67,y);
				vec3 sand=mix(vec3(.456,.393,.288),vec3(.743,.654,.493),wet);
				float drift=coast_noise(vec2(p.x*.22,p.y*.65));
				vec3 dune=mix(vec3(.56,.49,.329),vec3(.48,.455,.275),drift);
				float rest=smoothstep(1.65,4.40,y)*smoothstep(.50,.86,v_world_nrm.y)*east.r;
				col=mix(col,sand*(.92+.095*grain.x+.11*drift),east.r);
				col=mix(col,dune*(.94+.10*grain.y),rest*.68);
				col=mix(col,rock,east.g*smoothstep(.13,.52,1.-v_world_nrm.y)*.84);
				col=mix(col,rock,east.b);
				micro_height+=east.r*wet*(drift-.52)*.035;
			}
		}
	}

	// Surface gradient in view space. Assign NORMAL on every live fragment:
	// a conditional write can leave flat terrain black in Forward+ on llvmpipe.
	vec3 terrain_normal = NORMAL;
	vec3 px=dFdx(VERTEX), py=dFdy(VERTEX);
	vec3 cx=cross(py,terrain_normal), cy=cross(terrain_normal,px);
	float det=dot(px,cx);
	float hx=dFdx(micro_height), hy=dFdy(micro_height);
	if (micro_height!=0.0 && abs(det)>.00000001) {
		vec3 grad=(hx*cx+hy*cy)/det;
		grad*=min(1.0,.20/max(length(grad),.0001));
		terrain_normal=normalize(terrain_normal-grad);
	}
	NORMAL=terrain_normal;
	if ((centro_paving || paving_pages_enabled || paving_rollout_enabled) && y > 1.15) {
		vec2 uv_city=(v_world_pos.xz-vec2(-900.0,-350.0))/vec2(1530.0,610.0);
		bool in_centre=min(uv_city.x,uv_city.y)>0.0 && max(uv_city.x,uv_city.y)<1.0;
		float paved=0.0;
		if (centro_paving && in_centre) {
			paved=texture(centro_paving_mask,uv_city).r;
		} else if (paving_pages_enabled) {
			vec2 page=(v_world_pos.xz-paving_grid_origin)/paving_page_m;
			ivec2 id=ivec2(floor(page));
			if (id.x>=0 && id.y>=0 && id.x<paving_grid_size.x && id.y<paving_grid_size.y) {
				vec2 lut=texelFetch(paving_page_index,id,0).rg;
				float layer=round(lut.r*255.0)+256.0*round(lut.g*255.0)-1.0;
				if (layer>=0.0) {
					vec2 uv=(fract(page)*paving_page_m+paving_gutter_m)/(paving_page_m+2.0*paving_gutter_m);
					paved=texture(paving_page_masks,vec3(uv,layer)).r;
				}
			}
		}
		vec2 rollout=paving_rollout_enabled ? sample_paving_rollout(v_world_pos.xz) : vec2(0.);
		// Once the physical decks are baked, the terrain retains only distant road asphalt.
		if (!physical_sidewalks) { paved=max(paved,rollout.r); } else { paved=0.; }

		if (paved>0.0) {
			float cover=smoothstep(.14,.8,paved)*smoothstep(1.65,2.2,y);
			// Same shared albedo, world-space repeat and tint as the road sidewalk.
			// Hardware mip levels blend tile joints into their mean colour, so
			// there is no arbitrary distance that swaps the pavement pattern.
			vec2 tile_uv = v_world_pos.xz / paving_tile_size_m;
			vec3 slabs = paving_tiles_enabled ? texture(paving_tiles,tile_uv).rgb*paving_tint.rgb : vec3(.59,.565,.523);
			surface_roughness = mix(surface_roughness,.88,cover);
			col=mix(col,slabs,cover);
		}
		if (rollout.g>.0) {
			float finish=smoothstep(.22,.79,rollout.g)*smoothstep(1.15,2.,y);
			vec3 asphalt=paving_road_texture_enabled ? texture(paving_road_tex,v_world_pos.xz/paving_road_tile_m).rgb : vec3(.23,.24,.27);
			col=mix(col,asphalt,finish);
			surface_roughness=mix(surface_roughness,.84,finish);
		}

	}
	// Cabo Mayor: paint only the native terrain, never a second road/slab mesh.
	if (cafe_faro_paving_enabled) {
		vec2 uv_faro = (v_world_pos.xz - vec2(765., -3170.)) / vec2(135., 105.);
		if (min(uv_faro.x, uv_faro.y) > 0. && max(uv_faro.x, uv_faro.y) < 1.) {
			vec3 surfaces = texture(cafe_faro_paving, uv_faro).rgb;
			if (max(surfaces.r, surfaces.g) > .002) {
				vec2 p = v_world_pos.xz;
				vec3 parking = paving_road_texture_enabled ? texture(paving_road_tex,p/paving_road_tile_m).rgb : vec3(.245,.246,.239);
				vec2 d = vec2(dot(p-vec2(795.850,-3096.730),vec2(.81494,-.57955)),dot(p-vec2(795.850,-3096.730),vec2(.57955,.81494)));
				vec2 joints = min(fract(d * .25), 1.0-fract(d * .25));
				float seam = (1.0-smoothstep(.002,.013,min(joints.x,joints.y))) * (1.0-smoothstep(.12,.38,length(fwidth(d))));
				float grain = coast_noise(p*4.6)*.66 + coast_noise(p*.64)*.34;
				vec3 terrace = vec3(.48,.491,.410) * (.91 + .16 * grain - .14 * seam);
				col = mix(col,mix(parking,vec3(.57,.56,.50),surfaces.b*.72),surfaces.r);
				col = mix(col,terrace,surfaces.g);
				surface_roughness = mix(surface_roughness,.91,max(surfaces.r,surfaces.g));
			}
		}
	}
	ALBEDO = col;
	ROUGHNESS = surface_roughness;
	METALLIC = 0.0;
}
"""


static func create_terrain_material(
	use_mask: bool,
	mask_tex: Texture2D,
	grid_origin_world_xz: Vector2,
	chunk_size_m: float,
	grid_size_xy: Vector2i,
	lite: bool = false,
) -> ShaderMaterial:
	var sh: Shader
	if lite:
		sh = preload("res://shaders/terrain_lite.gdshader")
	else:
		sh = Shader.new()
		sh.code = TERRAIN_SHADER_SRC
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("use_chunk_mask", use_mask)
	if mask_tex != null:
		mat.set_shader_parameter("chunk_mask_tex", mask_tex)
	mat.set_shader_parameter("grid_origin_world_xz", grid_origin_world_xz)
	mat.set_shader_parameter("chunk_size_m", chunk_size_m)
	mat.set_shader_parameter("grid_size_xy", grid_size_xy)
	return mat


func _load_tunnel_sea_mesh(path: String) -> ArrayMesh:
	if not FileAccess.file_exists(path):
		return null
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 36 or bytes.size() % 36 != 0:
		push_error("Invalid cut sea mesh: " + path)
		return null
	var vertices := bytes.to_vector3_array()
	var normals := PackedVector3Array()
	normals.resize(vertices.size())
	normals.fill(Vector3.UP)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	return mesh


# Selected low-detail native building silhouettes across the bay. Close
# streaming substitutes the actual building render, colliders and details.
var _bay_silhouettes: Dictionary = {}
var _bay_silhouettes_enabled: bool = true

func mount_bay_silhouettes(world_dir: String, world_idx: Dictionary, materials: Array[Material]) -> void:
	var picked: Array = world_idx.get("somo_bay_skyline_chunks", [])
	if picked.is_empty():
		return
	for data_v: Variant in world_idx.get("chunks", []):
		var data: Dictionary = data_v as Dictionary
		if not picked.has(data.get("id", "")) or not data.get("has_buildings_mesh", false):
			continue
		var path := world_dir.path_join(String(data["dir"])).path_join("buildings_mesh.bin")
		var far_mesh := WorldDataLoader.load_buildings_mesh(path, materials)
		if far_mesh == null:
			continue
		var center: Array = data["center_world_xz"]
		var piece := MeshInstance3D.new()
		piece.name = "BaySilhouette_" + String(data["id"])
		piece.position = Vector3(float(center[0]), 0., float(center[1]))
		piece.mesh = far_mesh
		piece.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		piece.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(piece)
		_bay_silhouettes[Vector2i(int(data["cx"]), int(data["cy"]))] = piece


func set_bay_silhouettes_enabled(enabled: bool) -> void:
	_bay_silhouettes_enabled = enabled
	for key_v: Variant in _bay_silhouettes:
		var key: Vector2i = key_v
		(_bay_silhouettes[key] as MeshInstance3D).visible = enabled and _chunk_mask_img.get_pixel(key.x, key.y).r < .5


func build(world_dir: String, world_idx: Dictionary, sidewalk: StandardMaterial3D, road: StandardMaterial3D, lite: bool = false) -> ShaderMaterial:
	var gxy: Array = world_idx["grid_size_x_y"]
	_grid_nx = int(gxy[0])
	_grid_ny = int(gxy[1])
	var chunk_size := float(world_idx["chunk_size_m"])
	var wb: Array = world_idx["world_bounds_xz"]
	# South-West corner of the chunk grid in Godot world XZ: (xmin, zmax)
	var grid_origin_world_xz := Vector2(float(wb[0]), float(wb[3]))

	_chunk_mask_img = Image.create_empty(_grid_nx, _grid_ny, false, Image.FORMAT_R8)
	_chunk_mask_img.fill(Color(0.0, 0.0, 0.0, 1.0))
	_chunk_mask_tex = ImageTexture.create_from_image(_chunk_mask_img)

	# 1. Sea plane at y=0 spanning beyond the visible horizon
	var plane := PlaneMesh.new()
	plane.size = Vector2(52000.0, 42000.0)
	var sea_mat := StandardMaterial3D.new()
	sea_mat.albedo_color = Color(0.058, 0.24, 0.315)
	sea_mat.roughness = 0.22
	sea_mat.metallic = 0.08
	_sea_mi = MeshInstance3D.new()
	_sea_mi.name = "SeaSurface"
	_sea_mi.mesh = plane
	var sea_cut := _load_tunnel_sea_mesh(world_dir.path_join("tunnel_sea_mesh.bin"))
	if sea_cut != null:
		_sea_mi.mesh = sea_cut
	_sea_mi.position = Vector3(-3000.0, float(world_idx.get("sea_level_m", 0.0)), 1000.0)
	_sea_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sea_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_sea_mi.material_override = sea_mat
	add_child(_sea_mi)
	_mount_bahia_south_backdrop(world_dir)

	var foam_mat := ShaderMaterial.new()
	foam_mat.shader = preload("res://shaders/magdalena_foam.gdshader")
	foam_mat.set_shader_parameter("sea_color", sea_mat.albedo_color)
	foam_mat.set_shader_parameter("foam_enabled", false)
	foam_mat.set_shader_parameter("water_lite", lite)
	var slopes_path := "res://pilot_coastal_materials/santander-water-slopes.png"
	var slopes := load(slopes_path) as Texture2D if ResourceLoader.exists(slopes_path, "Texture2D") else null
	if slopes != null:
		foam_mat.set_shader_parameter("water_slopes", slopes)
		foam_mat.set_shader_parameter("use_water_slopes", true)
	_sea_mi.material_override = foam_mat

	if lite:
		return _build_lite_terrain(world_dir, world_idx, grid_origin_world_xz, Vector2(wb[0], wb[1]), chunk_size)

	var coast_pages := _load_coast_pages(Vector2(wb[0],wb[1]), Vector2i(_grid_nx,_grid_ny), chunk_size)
	var covachos_atlas := load("res://pilot_coastal_materials/atlas-costa-covachos.png") as Texture2D
	var covachos_bounds := Vector4(-9157.0, -1910.0, 700.0, 700.0)
	var rollout_atlas := load("res://pilot_coastal_materials/atlas-costa-cabo-mayor-oeste.png") as Texture2D
	var rollout_bounds := Vector4(50.0, -3540.0, 1040.0, 480.0)
	var foam_atlas := load("res://pilot_coastal_materials/atlas-mag-foam.png") as Texture2D
	var ria_path := "res://pilot_coastal_materials/atlas-ria-cubas.png"
	var ria_atlas: Texture2D = null
	if world_idx.has("somo_bay_skyline_chunks") and ResourceLoader.exists(ria_path, "Texture2D"):
		ria_atlas = load(ria_path) as Texture2D
	var pedrena_path := "res://pilot_coastal_materials/atlas-pedrena-golf.png"
	var pedrena_golf: Texture2D = null
	if world_idx.has("somo_bay_skyline_chunks") and ResourceLoader.exists(pedrena_path, "Texture2D"):
		pedrena_golf = load(pedrena_path) as Texture2D
	if foam_atlas != null:
		foam_mat.set_shader_parameter("shore_atlas", foam_atlas)
		foam_mat.set_shader_parameter("foam_enabled", true)
		if rollout_atlas != null:
			foam_mat.set_shader_parameter("coast_rollout_atlas", rollout_atlas)
			foam_mat.set_shader_parameter("coast_rollout_bounds", rollout_bounds)
			foam_mat.set_shader_parameter("coast_rollout_enabled", true)
		_set_covachos_coast(foam_mat, covachos_atlas, covachos_bounds)
		_set_coast_pages(foam_mat,coast_pages)
		if ria_atlas != null:
			foam_mat.set_shader_parameter("ria_cubas_atlas", ria_atlas)
			foam_mat.set_shader_parameter("ria_cubas_bounds", Vector4(2658, 1070, 3640, 2840))
			foam_mat.set_shader_parameter("ria_cubas_enabled", true)

	var liencres := {}
	for site: String in ["valdearenas", "canallave"]:
		var mask := "res://pilot_coastal_materials/atlas-%s.png" % site
		if ResourceLoader.exists(mask, "Texture2D"):
			liencres[site] = load(mask) as Texture2D
	var somo_e_mask := _load_somo("oriental")
	var somo_w_mask := _load_somo("occidental")
	var puntal_mask := load("res://pilot_coastal_materials/atlas-puntal.png") as Texture2D
	var madero_mask := load("res://pilot_coastal_materials/atlas-madero.png") as Texture2D
	var virgen_mask := load("res://pilot_coastal_materials/atlas-virgen-del-mar.png") as Texture2D
	var sardinero_mask := load("res://pilot_coastal_materials/atlas-sardinero-arena-seca.png") as Texture2D
	var magdalena_mask := load("res://pilot_coastal_materials/atlas-mag-cliffs.png") as Texture2D
	var grains := load("res://pilot_coastal_materials/pilot-grains.png") as Texture2D
	var grass := _load_pereda_grass()
	var cafe_faro_paving: Texture2D
	const CAFE_FARO_PAVING := "res://pilot_coastal_materials/atlas-cafe-faro-suelo.png"
	if ResourceLoader.exists(CAFE_FARO_PAVING, "Texture2D"):
		cafe_faro_paving = load(CAFE_FARO_PAVING) as Texture2D
	var golf := _load_golf_matalenas()
	var general := _load_paving_rollout(Vector2(wb[0], wb[1]), Vector2i(_grid_nx, _grid_ny), world_dir)
	var unified := not general.is_empty() and ResourceLoader.exists("res://pilot_coastal_materials/pavimento-mapa/unified.tres")
	var physical := (int(world_idx.get("sidewalk_geometry_version", 0)) == 1
		and ResourceLoader.exists("res://pilot_coastal_materials/pavimento-mapa/physical.tres"))
	var urban: Texture2D
	var urban_pages := {}
	if not unified:
		urban = load("res://pilot_coastal_materials/atlas-centro-manzanas.png") as Texture2D
		urban_pages = _load_urban_pages(Vector2(wb[0], wb[1]), Vector2i(_grid_nx, _grid_ny), chunk_size)
	# 2. Coarse OverviewTerrain mesh (50 m/cell)
	if FileAccess.file_exists(world_dir.path_join("overview_terrain_meta.json")):
		var ov_mat := create_terrain_material(
			true, _chunk_mask_tex, grid_origin_world_xz, chunk_size, Vector2i(_grid_nx, _grid_ny)
		)
		_set_sardinero_sand(ov_mat, sardinero_mask)
		_set_puntal(ov_mat, puntal_mask)
		_set_liencres(ov_mat, liencres)
		_set_somo(ov_mat, "w", somo_w_mask)
		_set_somo(ov_mat, "e", somo_e_mask)
		_set_madero(ov_mat, madero_mask)
		_set_virgen_rock(ov_mat, virgen_mask)
		_set_magdalena_material(ov_mat, magdalena_mask, grains)
		if not unified:
			_set_urban_material(ov_mat, urban)
			_set_urban_pages(ov_mat, urban_pages)
		ov_mat.set_shader_parameter("physical_sidewalks", physical)
		_set_paving_tiles(ov_mat, sidewalk)
		_set_paving_rollout(ov_mat, general, road)
		_set_pereda_grass(ov_mat, grass)
		if cafe_faro_paving != null:
			ov_mat.set_shader_parameter("cafe_faro_paving", cafe_faro_paving)
			ov_mat.set_shader_parameter("cafe_faro_paving_enabled", true)
		_set_golf_matalenas(ov_mat, golf)
		_set_coast_rollout(ov_mat, rollout_atlas, rollout_bounds)
		_set_covachos_coast(ov_mat, covachos_atlas, covachos_bounds)
		_set_coast_pages(ov_mat,coast_pages)
		_set_somo_landscape(ov_mat, ria_atlas, pedrena_golf)
		_mount_overview(world_dir, ov_mat)

	# 3. Return shared detail terrain material (without discard) for high-res chunks
	var detail := create_terrain_material(
		false, null, grid_origin_world_xz, chunk_size, Vector2i(_grid_nx, _grid_ny)
	)
	_set_sardinero_sand(detail, sardinero_mask)
	_set_puntal(detail, puntal_mask)
	_set_liencres(detail, liencres)
	_set_somo(detail, "w", somo_w_mask)
	_set_somo(detail, "e", somo_e_mask)
	_set_madero(detail, madero_mask)
	_set_virgen_rock(detail, virgen_mask)
	_set_magdalena_material(detail, magdalena_mask, grains)
	if not unified:
		_set_urban_material(detail, urban)
		_set_urban_pages(detail, urban_pages)
	detail.set_shader_parameter("physical_sidewalks", physical)
	_set_paving_tiles(detail, sidewalk)
	_set_paving_rollout(detail, general, road)
	_set_pereda_grass(detail, grass)
	if cafe_faro_paving != null:
		detail.set_shader_parameter("cafe_faro_paving", cafe_faro_paving)
		detail.set_shader_parameter("cafe_faro_paving_enabled", true)
	_set_golf_matalenas(detail, golf)
	_set_coast_rollout(detail, rollout_atlas, rollout_bounds)
	_set_covachos_coast(detail, covachos_atlas, covachos_bounds)
	_set_coast_pages(detail,coast_pages)
	_set_somo_landscape(detail, ria_atlas, pedrena_golf)
	return detail


static func _set_somo_landscape(mat: ShaderMaterial, ria: Texture2D, golf: Texture2D) -> void:
	if ria != null:
		mat.set_shader_parameter("ria_land_atlas", ria)
		mat.set_shader_parameter("ria_land_enabled", true)
	if golf != null:
		mat.set_shader_parameter("pedrena_golf_atlas", golf)
		mat.set_shader_parameter("pedrena_golf_enabled", true)


func _mount_bahia_south_backdrop(world_dir: String) -> void:
	var path := world_dir.path_join("bahia_south_backdrop.bin")
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return
	if file.get_buffer(4).get_string_from_ascii() != "GTAT" or file.get_32() != 1:
		return
	var w := file.get_32()
	var h := file.get_32()
	if w < 2 or h < 2 or w > 1200 or h > 1200 or file.get_length() != 16 + 24 * w * h:
		return
	file.close()
	var terrain_material := StandardMaterial3D.new()
	var ortho_path := "res://pilot_coastal_materials/pena-cabarga-pnoa.jpg"
	var ortho := load(ortho_path) as Texture2D if ResourceLoader.exists(ortho_path, "Texture2D") else null
	terrain_material.albedo_color = Color(0.58, 0.69, 0.58) if ortho != null else Color(0.36, 0.43, 0.34)
	terrain_material.albedo_texture = ortho
	terrain_material.metallic_specular = 0.2
	terrain_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	terrain_material.roughness = 1.0
	var mesh := WorldDataLoader.load_terrain_mesh(path, WorldDataLoader.build_grid_indices(w, h), terrain_material, ortho != null)
	if mesh == null:
		return
	var backdrop := MeshInstance3D.new()
	backdrop.name = "BahiaSouthBackdropVisualOnly"
	backdrop.mesh = mesh
	backdrop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	backdrop.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(backdrop)


func _mount_overview(world_dir: String, material: ShaderMaterial) -> void:
	var meta: Variant = WorldDataLoader.load_json(world_dir.path_join("overview_terrain_meta.json"))
	if not meta is Dictionary:
		return
	var indices := WorldDataLoader.build_grid_indices(int(meta["grid_w"]), int(meta["grid_h"]))
	var mesh := WorldDataLoader.load_terrain_mesh(world_dir.path_join("overview_terrain.bin"), indices, material)
	if mesh == null:
		return
	_overview_mi = MeshInstance3D.new()
	_overview_mi.name = "OverviewTerrainMesh"
	_overview_mi.mesh = mesh
	_overview_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_overview_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(_overview_mi)


func _build_lite_terrain(world_dir: String, world_idx: Dictionary, grid_origin: Vector2, atlas_origin: Vector2, chunk_size: float) -> ShaderMaterial:
	var size := Vector2i(_grid_nx, _grid_ny)
	var paving := _load_paving_rollout(atlas_origin, size, world_dir)
	var physical := (int(world_idx.get("sidewalk_geometry_version", 0)) == 1
		and ResourceLoader.exists("res://pilot_coastal_materials/pavimento-mapa/physical.tres"))
	var overview := create_terrain_material(true, _chunk_mask_tex, grid_origin, chunk_size, size, true)
	var detail := create_terrain_material(false, null, grid_origin, chunk_size, size, true)
	for material in [overview, detail]:
		material.set_shader_parameter("physical_sidewalks", physical)
		_set_paving_rollout(material, paving, null)
	_mount_overview(world_dir, overview)
	return detail


static func _set_liencres(mat: ShaderMaterial, atlases: Dictionary) -> void:
	for site: String in atlases:
		if atlases[site] != null:
			mat.set_shader_parameter("liencres_" + site, atlases[site])
			mat.set_shader_parameter("liencres_" + site + "_enabled", true)


static func _set_puntal(mat: ShaderMaterial, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("puntal_sand", atlas)
		mat.set_shader_parameter("puntal_sand_enabled", true)


static func _load_somo(site: String) -> Texture2D:
	var path := "res://pilot_coastal_materials/atlas-somocuevas-%s.png" % site
	return load(path) as Texture2D if ResourceLoader.exists(path, "Texture2D") else null


static func _set_somo(mat: ShaderMaterial, side: String, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("somo_%s" % side, atlas)
		mat.set_shader_parameter("somo_%s_enabled" % side, true)


static func _set_madero(mat: ShaderMaterial, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("madero_atlas", atlas)
		mat.set_shader_parameter("madero_enabled", true)


static func _set_virgen_rock(mat: ShaderMaterial, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("virgen_rock", atlas)
		mat.set_shader_parameter("virgen_rock_enabled", true)


static func _set_sardinero_sand(mat: ShaderMaterial, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("sardinero_sand", atlas)
		mat.set_shader_parameter("sardinero_sand_enabled", true)


static func _set_coast_rollout(mat: ShaderMaterial, atlas: Texture2D, bounds: Vector4) -> void:
	if atlas != null:
		mat.set_shader_parameter("coast_rollout_atlas", atlas)
		mat.set_shader_parameter("coast_rollout_bounds", bounds)
		mat.set_shader_parameter("coast_rollout_enabled", true)


static func _set_covachos_coast(mat: ShaderMaterial, atlas: Texture2D, bounds: Vector4) -> void:
	if atlas != null:
		mat.set_shader_parameter("covachos_coast_atlas", atlas)
		mat.set_shader_parameter("covachos_coast_bounds", bounds)
		mat.set_shader_parameter("covachos_coast_enabled", true)


static func _load_golf_matalenas() -> ImageTexture:
	const SOURCE := "assets/biblioteca/local/sardinero/golf_matalenas/texturas/terreno/mascara/golf_matalenas_mascara.png"
	var img := Image.new()
	var data := FileAccess.get_file_as_bytes(AssetCatalog.resolve_asset_path(SOURCE))
	if data.is_empty() or img.load_png_from_buffer(data) != OK:
		return null
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


static func _set_golf_matalenas(mat: ShaderMaterial, atlas: Texture2D) -> void:
	if atlas != null:
		mat.set_shader_parameter("golf_matalenas_atlas", atlas)
		mat.set_shader_parameter("golf_matalenas_enabled", true)


static func _load_pereda_grass() -> ImageTexture:
	const SOURCE := "assets/biblioteca/local/centro/pereda/texturas/jardines_geometria/cesped/cesped_albedo.png"
	var path := AssetCatalog.resolve_asset_path(SOURCE)
	var data := FileAccess.get_file_as_bytes(path)
	var img := Image.new()
	if data.is_empty() or img.load_png_from_buffer(data) != OK:
		push_warning("OverviewTerrain: no se pudo cargar la textura de césped de Pereda; usando el color base.")
		return null
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


static func _set_pereda_grass(mat: ShaderMaterial, grass: Texture2D) -> void:
	if grass != null:
		mat.set_shader_parameter("pereda_grass", grass)
		mat.set_shader_parameter("pereda_grass_enabled", true)


static func _set_magdalena_material(mat: ShaderMaterial, mask: Texture2D, grains: Texture2D) -> void:
	if mask != null and grains != null:
		mat.set_shader_parameter("magdalena_coast_mask", mask)
		mat.set_shader_parameter("coast_grains", grains)
		mat.set_shader_parameter("magdalena_cliffs", true)


static func _set_urban_material(mat: ShaderMaterial, tex: Texture2D) -> void:
	if tex != null:
		mat.set_shader_parameter("centro_paving_mask", tex)
		mat.set_shader_parameter("centro_paving", true)


# Pages stay sparse, in one GPU texture array. Empty cells need only the index
# lookup. The same array feeds near, mid and overview, independent of streaming.
static func _load_urban_pages(origin: Vector2, size: Vector2i, cell_m: float) -> Dictionary:
	return _load_terrain_pages("manzanas-mapa", Image.FORMAT_R8, origin, size, cell_m)


static func _load_terrain_pages(name: String, format: Image.Format, origin: Vector2, size: Vector2i, cell_m: float) -> Dictionary:
	var folder := "res://pilot_coastal_materials/%s/" % name
	var index := Image.create_empty(size.x, size.y, false, Image.FORMAT_RG8)
	var layers: Array[Image] = []
	for iz in range(size.y):
		for ix in range(size.x):
			var path := folder + "%02d_%02d.png" % [ix, iz]
			if not ResourceLoader.exists(path, "Texture2D"):
				continue
			var tex := load(path) as Texture2D
			if tex == null:
				continue
			var mask := tex.get_image()
			if mask.get_size() != Vector2i(512, 512):
				push_warning("Unexpected terrain page size: " + path)
				continue
			mask.convert(format)
			layers.append(mask)
			var id := layers.size()
			index.set_pixel(ix, iz, Color(float(id & 255)/255.0,float(id >> 8)/255.0,0.0))
	if layers.is_empty():
		return {}
	var atlas := Texture2DArray.new()
	if atlas.create_from_images(layers) != OK:
		push_warning("Could not build terrain pages: " + name)
		return {}
	return {"index": ImageTexture.create_from_image(index), "atlas": atlas,
		"origin": origin, "size": size, "cell_m": cell_m}


# Keep the same 1 m texels and 6 m halo as the source PNGs. Pack only
# nonempty 125 m squares into one atlas; the water and both ground LODs
# share it. Four squares per layer keep the array under 256 layers.
static func _load_coast_pages(origin: Vector2, size: Vector2i, cell_m: float) -> Dictionary:
	const PARTS := 4
	const STEP := 125
	const PADDED := 137
	const SQUARE := 274
	if cell_m != 500.0:
		return {}
	var grid := size * PARTS
	var index := Image.create_empty(grid.x, grid.y, false, Image.FORMAT_RG8)
	var layers: Array[Image] = []
	var parts := 0
	for iz in range(size.y):
		for ix in range(size.x):
			var path := "res://pilot_coastal_materials/costa-mapa/%02d_%02d.png" % [ix, iz]
			if not ResourceLoader.exists(path, "Texture2D"):
				continue
			var tex := load(path) as Texture2D
			if tex == null:
				continue
			var source := tex.get_image()
			if source.get_size() != Vector2i(512, 512):
				push_warning("Unexpected coast page size: " + path)
				continue
			source.convert(Image.FORMAT_RGBA8)
			for z in range(PARTS):
				for x in range(PARTS):
					var region := Rect2i(x * STEP, z * STEP, PADDED, PADDED)
					var sample := source.get_region(region)
					# Unlike the usual opacity test, dry quay and rock data can
					# have zero alpha. Only an entirely zero square is absent.
					if sample.get_data().count(0) == PADDED * PADDED * 4:
						continue
					var slot := parts % 4
					if slot == 0:
						layers.append(Image.create_empty(SQUARE, SQUARE, false, Image.FORMAT_RGBA8))
					var dest := Vector2i(slot % 2, slot / 2) * PADDED
					layers.back().blit_rect(sample, Rect2i(0, 0, PADDED, PADDED), dest)
					parts += 1
					index.set_pixel(ix * PARTS + x, iz * PARTS + z,
						Color(float(parts & 255) / 255.0, float(parts >> 8) / 255.0, 0.0))
	if layers.is_empty() or layers.size() > 256:
		return {}
	var atlas := Texture2DArray.new()
	if atlas.create_from_images(layers) != OK:
		push_warning("Could not build the sparse coast atlas")
		return {}
	return {"index": ImageTexture.create_from_image(index), "atlas": atlas,
		"origin": origin, "size": grid, "cell_m": float(STEP)}


static func _set_coast_pages(mat: ShaderMaterial, pages: Dictionary) -> void:
	if pages.is_empty():
		return
	mat.set_shader_parameter("coast_page_index", pages.index)
	mat.set_shader_parameter("coast_page_masks", pages.atlas)
	mat.set_shader_parameter("coast_page_origin", pages.origin)
	mat.set_shader_parameter("coast_page_size", Vector2(pages.size))
	mat.set_shader_parameter("coast_page_m", pages.cell_m)
	mat.set_shader_parameter("coast_pages_enabled", true)


# Apply road-cut ground masks into the existing paving pages on load. This
# needs no extra sampler slots in the compatibility terrain shader and keeps
# the default atlases reusable with saves/worlds without these closures.
static func _load_road_erasure_pages(world_dir: String, grid: Vector2i) -> Dictionary:
	var f := FileAccess.open(world_dir.path_join("road_end_erasure.bin"), FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "GTPX" or f.get_32() != 1:
		return {}
	var side := f.get_32()
	var count := f.get_32()
	if side != 256 or count < 1 or count > grid.x*grid.y or f.get_length() != 16 + count*(8+side*side):
		push_warning("Invalid road-end terrain mask")
		return {}
	var pages: Dictionary = {}
	for i in range(count):
		var x := f.get_32()
		var z := f.get_32()
		if x >= grid.x or z >= grid.y:
			return {}
		var im := Image.create_from_data(side,side,false,Image.FORMAT_R8,f.get_buffer(side*side))
		im.resize(512,512,Image.INTERPOLATE_BILINEAR)
		pages[Vector2i(x,z)] = im.get_data()
	return pages


static func _load_paving_rollout(origin: Vector2, size: Vector2i, world_dir: String) -> Dictionary:
	const SIDE := 4
	const CORE := 125
	const PADDED := 137
	const SLOT_COUNT := SIDE * SIDE
	var erasure := _load_road_erasure_pages(world_dir,size)
	var folder := "res://pilot_coastal_materials/pavimento-mapa/"
	var index := Image.create_empty(size.x * SIDE, size.y * SIDE, false, Image.FORMAT_RG8)
	var layers: Array[Image] = []
	var parts := 0
	for iz in range(size.y):
		for ix in range(size.x):
			var path := folder + "%02d_%02d.png" % [ix,iz]
			if not ResourceLoader.exists(path, "Texture2D"):
				continue
			var tex := load(path) as Texture2D
			if tex == null:
				continue
			var source := tex.get_image()
			if source.get_size() != Vector2i(512,512):
				push_warning("Invalid urban rollout page: " + path)
				continue
			source.convert(Image.FORMAT_RG8)
			var page_key := Vector2i(ix,iz)
			if erasure.has(page_key):
				var pixels := source.get_data()
				var mask: PackedByteArray = erasure[page_key]
				for i in range(mask.size()):
					if mask[i] == 0:
						continue
					var factor := 1. - float(mask[i])/255.
					pixels[i*2] = roundi(float(pixels[i*2])*factor)
					pixels[i*2+1] = roundi(float(pixels[i*2+1])*factor)
				source = Image.create_from_data(512,512,false,Image.FORMAT_RG8,pixels)
			for z in range(SIDE):
				for x in range(SIDE):
					var crop := source.get_region(Rect2i(x * CORE,z * CORE,PADDED,PADDED))
					if crop.get_data().count(0) == PADDED * PADDED * 2:
						continue
					var slot := parts % SLOT_COUNT
					if slot == 0:
						layers.append(Image.create_empty(SIDE * PADDED,SIDE * PADDED,false,Image.FORMAT_RG8))
					layers.back().blit_rect(crop,Rect2i(0,0,PADDED,PADDED),Vector2i(slot % SIDE,slot / SIDE) * PADDED)
					parts += 1
					index.set_pixel(ix * SIDE + x,iz * SIDE + z,Color(float(parts & 255)/255.,float(parts >> 8)/255.,0.))
	if layers.is_empty() or layers.size() > 256:
		return {}
	var atlas := Texture2DArray.new()
	if atlas.create_from_images(layers) != OK:
		push_warning("Could not build the sparse urban atlas")
		return {}
	return {"index":ImageTexture.create_from_image(index),"atlas":atlas,"origin":origin,"size":size * SIDE}


static func _set_paving_rollout(mat: ShaderMaterial, pages: Dictionary, road: StandardMaterial3D) -> void:
	if pages.is_empty():
		return
	mat.set_shader_parameter("paving_rollout_index",pages.index)
	mat.set_shader_parameter("paving_rollout_atlas",pages.atlas)
	mat.set_shader_parameter("paving_rollout_origin",pages.origin)
	mat.set_shader_parameter("paving_rollout_size",pages.size)
	mat.set_shader_parameter("paving_rollout_enabled",true)
	if road != null and road.albedo_texture != null:
		mat.set_shader_parameter("paving_road_tex",road.albedo_texture)
		mat.set_shader_parameter("paving_road_tile_m",Vector2(1./road.uv1_scale.x,1./road.uv1_scale.z))
		mat.set_shader_parameter("paving_road_texture_enabled",true)


static func _set_paving_tiles(mat: ShaderMaterial, sidewalk: StandardMaterial3D) -> void:
	if sidewalk == null or sidewalk.albedo_texture == null:
		return
	mat.set_shader_parameter("paving_tiles", sidewalk.albedo_texture)
	mat.set_shader_parameter("paving_tile_size_m", Vector2(1. / sidewalk.uv1_scale.x, 1. / sidewalk.uv1_scale.y))
	mat.set_shader_parameter("paving_tint", sidewalk.albedo_color)
	mat.set_shader_parameter("paving_tiles_enabled", true)


static func _set_urban_pages(mat: ShaderMaterial, pages: Dictionary) -> void:
	if pages.is_empty():
		return
	mat.set_shader_parameter("paving_page_index", pages.index)
	mat.set_shader_parameter("paving_page_masks", pages.atlas)
	mat.set_shader_parameter("paving_grid_origin", pages.origin)
	mat.set_shader_parameter("paving_grid_size", pages.size)
	mat.set_shader_parameter("paving_page_m", pages.cell_m)
	mat.set_shader_parameter("paving_gutter_m", 6.0)
	mat.set_shader_parameter("paving_pages_enabled", true)


func set_overview_visible(vis: bool) -> void:
	if _overview_mi != null:
		_overview_mi.visible = vis


func set_chunk_loaded(cx: int, cy: int, loaded: bool) -> void:
	if _chunk_mask_img == null:
		return
	if cx < 0 or cx >= _grid_nx or cy < 0 or cy >= _grid_ny:
		return
	var v := 1.0 if loaded else 0.0
	_chunk_mask_img.set_pixel(cx, cy, Color(v, 0.0, 0.0, 1.0))
	var silhouette := _bay_silhouettes.get(Vector2i(cx, cy)) as MeshInstance3D
	if silhouette != null:
		silhouette.visible = _bay_silhouettes_enabled and not loaded
	_mask_dirty = true


func flush_mask_texture() -> void:
	if _mask_dirty and _chunk_mask_tex != null:
		_chunk_mask_tex.update(_chunk_mask_img)
		_mask_dirty = false
