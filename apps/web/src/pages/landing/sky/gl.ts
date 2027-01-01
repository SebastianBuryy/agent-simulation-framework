type Value = number | readonly number[]

/** A compiled pair of shaders. `set` takes numbers, and lists of two to four numbers. */
export type Program = {
  program: WebGLProgram
  set: (values: Record<string, Value>) => void
}

function compile(gl: WebGL2RenderingContext, type: number, source: string) {
  const shader = gl.createShader(type)
  if (!shader) throw new Error('Could not create a shader')
  gl.shaderSource(shader, source)
  gl.compileShader(shader)
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    throw new Error(gl.getShaderInfoLog(shader) ?? 'A shader did not compile')
  }
  return shader
}

export function createProgram(
  gl: WebGL2RenderingContext,
  vertex: string,
  fragment: string,
): Program {
  const program = gl.createProgram()
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, vertex))
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragment))
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(program) ?? 'The shaders did not link')
  }
  const places = new Map<string, WebGLUniformLocation | null>()
  const placeOf = (name: string) => {
    if (!places.has(name)) places.set(name, gl.getUniformLocation(program, name))
    return places.get(name) ?? null
  }
  return {
    program,
    set(values) {
      gl.useProgram(program)
      for (const [name, value] of Object.entries(values)) {
        const at = placeOf(name)
        if (typeof value === 'number') gl.uniform1f(at, value)
        else if (value.length === 2) gl.uniform2fv(at, value)
        else if (value.length === 3) gl.uniform3fv(at, value)
        else gl.uniform4fv(at, value)
      }
    },
  }
}

export type Attribute = { name: string; size: number; data: Float32Array; isPerCopy?: boolean }

export function createMesh(
  gl: WebGL2RenderingContext,
  { program }: Program,
  attributes: Attribute[],
) {
  const mesh = gl.createVertexArray()
  gl.bindVertexArray(mesh)
  for (const { name, size, data, isPerCopy } of attributes) {
    const at = gl.getAttribLocation(program, name)
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW)
    gl.enableVertexAttribArray(at)
    gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0)
    gl.vertexAttribDivisor(at, isPerCopy ? 1 : 0)
  }
  return mesh
}
