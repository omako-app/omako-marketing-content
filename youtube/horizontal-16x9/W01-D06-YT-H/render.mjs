import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, relative, resolve } from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))
const output = join(root, 'output')
const asset = 'W01-D06-YT-H'
const width = 1920
const height = 1080
const fps = 30
const narration = process.argv[2]
assert(narration, 'Usage: node render.mjs /absolute/path/to/kore.wav')
const timing = join(root, 'timing.json')
const { tempo, rawDuration, shots: rawShots } = JSON.parse(await readFile(timing, 'utf8'))
const toFrame = seconds => Math.round(seconds / tempo * fps)
const endFrame = toFrame(rawDuration) + 2 * fps
const duration = endFrame / fps
const shots = rawShots.map(([start, shot, label]) => [toFrame(start), shot, label])
assert(shots.length && shots[0][0] === 0)
assert(shots.every(([frame], index) => frame < endFrame && (!index || frame > shots[index - 1][0])))

async function run(program, args) {
  const child = spawn(program, args, { stdio: ['ignore', 'pipe', 'pipe'] })
  let stdout = '', stderr = ''
  child.stdout.setEncoding('utf8').on('data', data => { stdout += data })
  child.stderr.setEncoding('utf8').on('data', data => { stderr += data })
  const [code, signal] = await once(child, 'close')
  assert.equal(code, 0, `${program} exited with ${code ?? signal}\n${stderr}`)
  return { stdout, stderr }
}

async function capture(work) {
  const profile = join(work, 'chrome')
  const chrome = spawn(process.env.CHROME_BIN || 'google-chrome', [
    '--headless', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
    '--disable-background-networking', '--force-color-profile=srgb',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    `--window-size=${width},${height}`, 'about:blank',
  ], { stdio: 'ignore' })
  const closed = once(chrome, 'close')
  closed.catch(() => {})
  let socket
  try {
    let address
    for (let n = 0; n < 100 && !address; n++) {
      address = await readFile(join(profile, 'DevToolsActivePort'), 'utf8').catch(error => {
        if (error.code !== 'ENOENT') throw error
      })
      if (!address) await Promise.race([closed, wait(100)])
    }
    assert(address, 'Chrome did not initialize')
    const tabs = await fetch(`http://127.0.0.1:${address.split('\n')[0]}/json/list`).then(r => r.json())
    socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl)
    await once(socket, 'open')
    let next = 0
    function cdp(method, params = {}) {
      const id = ++next
      return new Promise((resolve, reject) => {
        const cleanup = () => {
          clearTimeout(timeout)
          socket.removeEventListener('message', reply)
        }
        const reply = ({ data }) => {
          const message = JSON.parse(data)
          if (message.id !== id) return
          cleanup()
          if (message.error) reject(new Error(message.error.message))
          else resolve(message.result)
        }
        const timeout = setTimeout(() => {
          cleanup()
          reject(new Error(`Chrome timed out: ${method}`))
        }, 10000)
        socket.addEventListener('message', reply)
        socket.send(JSON.stringify({ id, method, params }))
      })
    }
    await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false })
    await cdp('Page.navigate', { url: pathToFileURL(join(root, 'scene.html')).href })
    let ready = false
    for (let i = 0; i < 100 && !ready; i++) {
      const state = await cdp('Runtime.evaluate', { expression: 'typeof window.setShot === "function"' })
      ready = state.result?.value === true
      if (!ready) await wait(50)
    }
    assert(ready, 'Scene did not initialize')

    for (const [, shot] of shots) {
      const state = await cdp('Runtime.evaluate', {
        expression: `(async () => {
          window.setShot(${JSON.stringify(shot)});
          await document.fonts.ready;
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          return [innerWidth, innerHeight];
        })()`,
        awaitPromise: true, returnByValue: true,
      })
      assert.deepEqual(state.result.value, [width, height], `Scene failed: ${shot}`)
      const { data } = await cdp('Page.captureScreenshot', { format: 'png', fromSurface: true })
      await writeFile(join(work, `${shot}.png`), Buffer.from(data, 'base64'))
    }
  } finally {
    socket?.close()
    chrome.kill()
    await closed
  }
}

const ff = ['-hide_banner', '-nostdin', '-y']
const media = (action, destination, args) => run('python3', [join(root, 'media.py'), action, destination, ...args])
const audio = `atempo=${tempo},aresample=48000,pan=stereo|c0=c0|c1=c0,apad=whole_dur=${duration}`
const loudness = 'loudnorm=I=-16:LRA=8:TP=-1.5'
const raw = resolve(narration)
const probe = await run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', raw])
assert(Math.abs(Number(probe.stdout) - rawDuration) < 0.02, 'Narration does not match the timing data')
await mkdir(output, { recursive: true })
const work = await mkdtemp(join(tmpdir(), 'omako-youtube-'))
try {
  const voice = join(work, 'voice.wav')
  const srt = join(output, 'captions.srt')
  const script = join(root, 'SCRIPT.md')
  await Promise.all([
    capture(work),
    media('captions', srt, [script, timing]),
    media('fix-kickoff', voice, [raw, timing]),
  ])

  const analysis = await run('ffmpeg', [...ff, '-i', voice, '-af', `${audio},${loudness}:print_format=json`, '-f', 'null', '-'])
  const measured = JSON.parse(analysis.stderr.match(/\{\s*"input_i"[\s\S]+?\}/)[0])
  const normalization = [
    loudness, `measured_I=${measured.input_i}`, `measured_LRA=${measured.input_lra}`,
    `measured_TP=${measured.input_tp}`, `measured_thresh=${measured.input_thresh}`,
    `offset=${measured.target_offset}`, 'linear=true',
  ].join(':')
  const timeline = join(work, 'timeline.ffconcat')
  const segments = ['ffconcat version 1.0']
  for (const [i, [start, shot]] of shots.entries()) {
    const frames = (shots[i + 1]?.[0] ?? endFrame) - start
    const segment = `${shot}.mp4`
    await run('ffmpeg', [...ff, '-v', 'error', '-loop', '1', '-framerate', String(fps),
      '-i', join(work, `${shot}.png`), '-frames:v', String(frames), '-vf', 'format=yuv420p',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-threads', '4', '-video_track_timescale', '30000',
      join(work, segment)])
    segments.push(`file ${segment}`, `duration ${(frames / fps).toFixed(6)}`)
  }
  await writeFile(timeline, segments.join('\n') + '\n')
  const mp4 = join(output, `${asset}.mp4`)
  await run('ffmpeg', [...ff, '-v', 'warning', '-f', 'concat', '-safe', '0', '-i', timeline,
    '-i', voice, '-af', `${audio},${normalization},aresample=48000`,
    '-map', '0:v', '-map', '1:a', '-t', String(duration), '-c:v', 'copy',
    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', mp4])

  const contact = []
  for (const [start, shot, label] of shots) {
    const time = start / fps + 0.5
    const frame = join(work, `final-${shot}.png`)
    await run('ffmpeg', [...ff, '-loglevel', 'error', '-ss', String(time), '-i', mp4,
      '-frames:v', '1', '-threads', '1', frame])
    contact.push(`${Math.floor(time / 60)}'${(time % 60).toFixed(1).padStart(4, '0')}  ${label}:${frame}`)
  }
  await media('contact', join(output, 'contact-sheet.png'), contact)
  console.log(`Rendered ${relative(root, mp4)} and ${relative(root, srt)} with a ${shots.length}-frame contact sheet.`)
} finally {
  await rm(work, { recursive: true, force: true })
}
