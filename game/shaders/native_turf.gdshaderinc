// The ground and its baked park decks use the same albedo, phase and LOD
// curve. Blurring the micro pattern in aerial views leaves macro variation.
float turf_hash(vec2 p) {
	return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);
}

float turf_noise(vec2 p) {
	vec2 i=floor(p), f=fract(p);
	vec2 s=f*f*(3.0-2.0*f);
	return mix(mix(turf_hash(i),turf_hash(i+vec2(1,0)),s.x),
		mix(turf_hash(i+vec2(0,1)),turf_hash(i+vec2(1,1)),s.x),s.y);
}

vec3 sample_native_turf(sampler2D albedo, vec2 p, float y) {
	vec2 uv_grass=p*vec2(1.,-1.)/3.8;
	float detail=1.-smoothstep(.018,.100,max(length(dFdx(uv_grass)),length(dFdy(uv_grass))));
	vec3 turf=texture(albedo,uv_grass,5.0*(1.-detail)).rgb;
	float patch=.69*turf_noise(p*.027+vec2(8.,3.))+.31*turf_noise(p*.081);
	vec3 variation=mix(vec3(.85,.91,.91),vec3(1.17,1.10,1.03),patch);
	float h=clamp((y-45.)/155.,0.,1.);
	return turf*variation*mix(vec3(1.),vec3(1.16,1.045,1.11),h);
}
