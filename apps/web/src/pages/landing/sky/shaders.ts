/** The sky: three colours, stars that fade at dawn, and a sun on the horizon. */
export const SKY_VERTEX = `#version 300 es
in vec2 corner;
out vec2 v;
void main() { v = corner * .5 + .5; gl_Position = vec4(corner, 0., 1.); }`

export const SKY_FRAGMENT = `#version 300 es
precision highp float;
in vec2 v;
out vec4 colour;
uniform vec3 uTop, uMiddle, uBottom;
uniform vec2 uSize;
uniform float uStars, uTime, uSun, uHorizon, uScroll;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }

void main() {
  vec3 c = v.y < .45 ? mix(uBottom, uMiddle, smoothstep(0., .45, v.y)) : mix(uMiddle, uTop, smoothstep(.45, 1., v.y));
  vec2 px = v * uSize;

  vec2 grid = vec2(px.x, px.y - uScroll * .12) / 46.;
  vec2 cell = floor(grid);
  float r = hash(cell);
  vec2 q = fract(grid) - .5 - (vec2(hash(cell + 7.), hash(cell + 13.)) - .5) * .7;
  float twinkle = .65 + .35 * sin(uTime * (.6 + r * 2.) + r * 40.);
  c += vec3(.8, .88, 1.) * uStars * step(.62, r) * smoothstep(.045 * (.5 + r * .7), 0., length(q)) * twinkle * smoothstep(.12, .7, v.y);

  vec2 d = vec2((v.x - .5) * uSize.x / uSize.y, v.y - uHorizon);
  c = mix(c, vec3(1., .80, .55), exp(-length(d * vec2(.75, 1.7)) * 3.1) * uSun * .95);
  c = mix(c, vec3(1., .97, .88), uSun * smoothstep(.115, .108, length(d)) * step(0., d.y));

  c += (hash(px + fract(uTime)) - .5) / 160.; // Hides banding.
  colour = vec4(c, 1.);
}`

/**
 * The strings: one ribbon per conversation. `uStage` says which shape they take. 0 is a fan, 1 a
 * single conversation, 2 three groups, 3 a ring, 4 slow currents and 5 the horizon.
 */
export const stringVertex = (runs: number, perGroup: number) => `#version 300 es
precision highp float;
in vec2 along;   // from 0 to 1, and the side of the ribbon
in vec4 run;     // index, met its goal, group, place in the group
in vec3 detail;  // messages, a number from 0 to 1, is the one that is played
uniform sampler2D uSwings;
uniform vec2 uSize, uFan, uMouse;
uniform vec3 uRing, uSolo;   // ring: centre and radius. solo: middle, height, messages played
uniform vec4 uGroups[3];     // left, top, width, height
uniform float uStage, uTime, uPicked, uPlayed, uScale, uHorizon, uSettle;
out float vAlong, vSide, vMet, vSeed, vStage, vPlayed, vPicked;
const float PI = 3.14159265;

float hash(float n) { return fract(sin(n * 91.17) * 43758.5453); }

// Each message is half a wave. Hers go one way and his the other, and long ones go further.
float swing(float u) {
  float k = clamp(u, 0., .9999) * detail.x;
  return texelFetch(uSwings, ivec2(int(k), int(run.x)), 0).r * pow(max(0., sin(PI * fract(k))), .75);
}

vec3 fan(float u) {
  float angle = (hash(run.x + 3.) - .5) * 2., depth = (hash(run.x + 11.) - .5) * 2.;
  float e = pow(u, 2.5) * .62 + pow(u, 1.2) * .07;
  float y = run.y > .5 ? e * (.42 + 1.5 * abs(angle)) : e * (.10 + angle * .42) - pow(u, 3.4) * .20;
  y += sin(u * 5. + detail.y * 6. + uTime * .35) * .035 * u;
  float x = u * 1.75, z = depth * e * .9, yaw = (uMouse.x - .5) * .22, pitch = (uMouse.y - .5) * .16;
  float x2 = x * cos(yaw) - z * sin(yaw), z2 = x * sin(yaw) + z * cos(yaw);
  float y2 = y * cos(pitch) - z2 * sin(pitch);
  z2 = y * sin(pitch) + z2 * cos(pitch);
  float scale = 1.7 / (1.7 + z2 * .75) * max(uSize.x * .64, uSize.y * .62);
  return vec3(uFan.x + x2 * scale, uFan.y - y2 * scale, z2);
}

vec3 solo(float u) {
  if (detail.z > .5) return vec3(u * uSize.x, uSolo.x - swing(u * uSolo.z / detail.x) * uSolo.y + sin(u * 9. + uTime) * 2., 0.);
  float off = (run.x - uPlayed) * .9, away = sign(off) * (130. + abs(off) * 26.);
  float wave = sin(u * (4. + detail.y * 5.) + uTime * .3 + detail.y * 9.) * (18. + detail.y * 26.);
  return vec3(u * uSize.x * 1.2 - uSize.x * .1, uSolo.x + away + wave, .5);
}

vec3 groups(float u) {
  vec4 g = uGroups[int(run.z)];
  float w = g.z / ${perGroup}.;
  return vec3(g.x + w * (run.w + .5) - swing(u) * w * .52, g.y + u * detail.x / 19. * g.w, 0.);
}

vec3 ring(float u) {
  float a = (u + detail.y) * 2. * PI, turn = run.x * 2.39996 + a * 3. + uTime * .35, r = .05 + .15 * hash(run.x + 5.);
  vec3 p = vec3((1. + r * cos(turn)) * cos(a), (1. + r * cos(turn)) * sin(a), r * sin(turn));
  float tilt = .95 + (uMouse.y - .5) * .25, yaw = (uMouse.x - .5) * .3;
  p = vec3(p.x, p.y * cos(tilt) - p.z * sin(tilt), p.y * sin(tilt) + p.z * cos(tilt));
  p = vec3(p.x * cos(yaw) + p.z * sin(yaw), p.y, p.z * cos(yaw) - p.x * sin(yaw));
  return vec3(uRing.xy + p.xy * 3.2 / (3.2 + p.z) * uRing.z, p.z);
}

vec3 currents(float u) {
  float k = run.x / ${runs}. - .5;
  float wave = sin(u * 3.2 + detail.y * 7. + uTime * .22) * .10 * (1. - abs(k));
  return vec3(u * uSize.x * 1.2 - uSize.x * .1, uSize.y * (.5 + k * 1.25 + wave), .4);
}

vec3 horizon(float u) {
  float k = hash(run.x) - .5;
  float wave = k * uSettle * uSize.y * .55 * sin(u * PI * 1.5 + detail.y * 5. + uTime * .2);
  return vec3(u * uSize.x * 1.2 - uSize.x * .1, uHorizon + wave + k * 3., 0.);
}

vec3 place(float u) {
  // Strings leave at slightly different times.
  float delay = (hash(run.x + 21.) - .5) * .34, s = clamp(uStage, 0., 5.), k = floor(min(s, 4.999));
  float t = smoothstep(0., 1., clamp((s - k - .17 - delay) / .66, 0., 1.));
  if (k < .5) return mix(fan(u), solo(u), t);
  if (k < 1.5) return mix(solo(u), groups(u), t);
  if (k < 2.5) return mix(groups(u), ring(u), t);
  if (k < 3.5) return mix(ring(u), currents(u), t);
  return mix(currents(u), horizon(u), t);
}

void main() {
  vec3 p = place(along.x);
  vec2 t = place(min(along.x + .004, 1.)).xy - place(max(along.x - .004, 0.)).xy;
  t = length(t) < .0001 ? vec2(1., 0.) : normalize(t);
  float inGroups = 1. - min(1., abs(uStage - 2.) * 1.4), inSolo = 1. - min(1., abs(uStage - 1.) * 1.4);
  float picked = step(abs(uPicked - run.x), .5) * inGroups;
  float w = mix(9., 7., inGroups) * (1. + picked * .9);
  if (detail.z > .5) w = mix(w, 22., inSolo);
  w *= uScale / max(.45, 1. + p.z * .5);
  vec2 xy = (p.xy + vec2(-t.y, t.x) * along.y * w) / uSize * 2. - 1.;
  gl_Position = vec4(xy.x, -xy.y, 0., 1.);
  vAlong = along.x; vSide = along.y; vMet = run.y; vSeed = detail.y; vStage = uStage; vPlayed = detail.z; vPicked = picked;
}`

export const STRING_FRAGMENT = `#version 300 es
precision highp float;
in float vAlong, vSide, vMet, vSeed, vStage, vPlayed, vPicked;
out vec4 colour;
uniform float uTime, uBirth, uSpoken, uPicking, uTurn, uFade;

float near(float stage) { return 1. - min(1., abs(vStage - stage) * 1.35); }

void main() {
  vec3 warm = mix(vec3(1., .55, .33), vec3(1., .80, .50), vAlong), cool = vec3(.42, .52, 1.);
  float core = exp(-vSide * vSide * 26.);
  float halo = exp(-vSide * vSide * 3.6) * .30 * (1. - smoothstep(.75, 1., abs(vSide)));
  float fan = near(0.), solo = near(1.), groups = near(2.), ring = near(3.), currents = near(4.), horizon = smoothstep(4.3, 5., vStage);

  float born = smoothstep(vAlong, vAlong + .12, uBirth * 1.15);
  float a = fan * born * mix(.62, .95, vMet) * (.16 + .84 * smoothstep(.05, .62, vAlong)) * (vMet > .5 ? 1. : 1. - smoothstep(.45, .95, vAlong));
  a += solo * (vPlayed > .5 ? smoothstep(uSpoken + .004, uSpoken - .03, vAlong) * 1.25 + .10 : .13);
  a += groups * mix(.62, 1., vMet) * (1. + vPicked * .9) * mix(1., .45 + .55 * vPicked, uPicking);
  a += ring * (.13 + .12 * vMet) * (.6 + .8 * vSeed) + currents * .075 + horizon * .34;

  // Small lights travel along the strings, and one goes round the ring to the current step.
  float travelled = fract(vAlong - uTime * (.08 + .05 * vSeed) - vSeed * 7.);
  float pulse = exp(-pow((travelled - .5) * 34., 2.)) * (fan * 1.5 * step(.35, vSeed) + currents * .5 + horizon * .5);
  float behind = abs(fract(vAlong + vSeed - uTurn + .5) - .5);
  float comet = exp(-behind * behind * 300.) * ring;

  vec3 c = mix(cool, warm, vMet) * (core + halo) * a;
  c += vec3(1., .93, .82) * core * pulse * a * 1.6 + vec3(1., .82, .55) * (core + halo) * comet * .62;
  if (vPlayed > .5) c += solo * vec3(1., .9, .7) * (core * 1.5 + halo * 2.) * exp(-pow((vAlong - uSpoken) * 70., 2.));
  colour = vec4(c * uFade, 1.);
}`
