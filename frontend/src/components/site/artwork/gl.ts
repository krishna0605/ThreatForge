/**
 * A small WebGL layer for drawing many round points in one call.
 *
 * The artwork on the public pages is made of 15,000 to 120,000 dots. Drawing
 * them one by one on a 2D canvas keeps the main thread busy; here the GPU does
 * the movement and the page only sends a few numbers per frame.
 */

const FRAGMENT = `
precision mediump float;
varying vec4 v_color;
void main() {
  vec2 p = gl_PointCoord - 0.5;
  float edge = v_color.a * smoothstep(0.5, 0.36, length(p));
  gl_FragColor = vec4(v_color.rgb * edge, edge);
}`;

function compile(gl: WebGLRenderingContext, type: number, source: string) {
  const shader = gl.createShader(type)!;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    throw new Error(gl.getShaderInfoLog(shader) ?? 'Shader failed to compile');
  }
  return shader;
}

export interface PointCloud {
  data: Float32Array;
  /** Floats per attribute, in the order they are packed. */
  layout: Record<string, number>;
}

export type Uniforms = Record<string, number | readonly number[]>;

export interface PointRenderer {
  add(cloud: PointCloud): number;
  resize(): boolean;
  clear(): void;
  draw(cloud: number, uniforms: Uniforms): void;
  dispose(): void;
}

/** Returns null where WebGL is unavailable, so callers can leave the art out. */
export function createPointRenderer(canvas: HTMLCanvasElement, vertex: string): PointRenderer | null {
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false });
  if (!gl) return null;

  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, vertex));
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, FRAGMENT));
  gl.bindAttribLocation(program, 0, 'a_pos');
  gl.linkProgram(program);
  gl.useProgram(program);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

  const clouds: { buffer: WebGLBuffer; count: number; stride: number; layout: Record<string, number> }[] = [];
  const locations = new Map<string, WebGLUniformLocation | null>();
  const enabled = new Set<number>();
  let bound = -1;

  return {
    add({ data, layout }) {
      const stride = Object.values(layout).reduce((sum, size) => sum + size, 0);
      const buffer = gl.createBuffer()!;
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      bound = -1;
      return clouds.push({ buffer, count: data.length / stride, stride, layout }) - 1;
    },
    resize() {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      const width = Math.round(canvas.clientWidth * ratio);
      const height = Math.round(canvas.clientHeight * ratio);
      if (!width || !height) return false;
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      gl.viewport(0, 0, width, height);
      return true;
    },
    clear() {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
    },
    draw(index, uniforms) {
      const cloud = clouds[index];
      if (bound !== index) {
        gl.bindBuffer(gl.ARRAY_BUFFER, cloud.buffer);
        // Clouds can carry different attributes; unused ones must not read
        // past the end of a shorter buffer.
        for (const location of enabled) gl.disableVertexAttribArray(location);
        enabled.clear();
        let offset = 0;
        for (const [name, size] of Object.entries(cloud.layout)) {
          const location = gl.getAttribLocation(program, name);
          if (location >= 0) {
            gl.enableVertexAttribArray(location);
            enabled.add(location);
            gl.vertexAttribPointer(location, size, gl.FLOAT, false, cloud.stride * 4, offset * 4);
          }
          offset += size;
        }
        bound = index;
      }
      for (const [name, value] of Object.entries(uniforms)) {
        if (!locations.has(name)) locations.set(name, gl.getUniformLocation(program, name));
        const location = locations.get(name)!;
        if (typeof value === 'number') gl.uniform1f(location, value);
        else if (value.length === 2) gl.uniform2f(location, value[0], value[1]);
        else gl.uniform3fv(location, value as number[]);
      }
      gl.drawArrays(gl.POINTS, 0, cloud.count);
    },
    dispose() {
      for (const { buffer } of clouds) gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
    },
  };
}

/** '#204fff' to the 0..1 triple the shaders expect. */
export const rgb = (hex: string) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16) / 255);

/** Shared shader code: places a point given in artwork units and sizes it. */
export const PLACE = `
uniform vec2 u_canvas;
uniform vec2 u_box;
varying vec4 v_color;
void place(vec2 at, float radius, vec3 color, float alpha) {
  float unit = u_canvas.x / u_box.x;
  float size = radius * unit * 2.3;
  // Dots thinner than a pixel fade instead of flickering.
  float drawn = max(size, 1.6);
  gl_Position = vec4(at.x / u_box.x * 2.0 - 1.0, 1.0 - at.y / u_box.y * 2.0, 0.0, 1.0);
  gl_PointSize = drawn;
  v_color = vec4(color, clamp(alpha, 0.0, 1.0) * (size * size) / (drawn * drawn));
}`;

/** The ThreatForge mark, in a 38 by 40 box. */
export const LOGO_PATH =
  'M1 2h36l-3 7H4ZM3 12h8.3l2.5 9.3L16 23V12h7.5v25L7.2 25.2ZM26.3 12h8.8l-3.5 12.5-5.3 4Z';
