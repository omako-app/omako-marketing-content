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
const asset = 'W01-D02-YT-D'
const width = 1920
const height = 1080
const fps = 30
const duration = 76
const shots = [
  [0, 'opening', 'Email, chat and files'],
  [8.9, 'workspace', 'Fictional workspace'],
  [13, 'overview', 'Project overview'],
  [18.6, 'complete', 'Brand direction complete'],
  [20.95, 'progress', 'Label concepts in progress'],
  [29, 'approvals', 'No approval recorded'],
  [35.5, 'revision', 'Version two and decision owner'],
  [42, 'recap', 'Separate draft note'],
  [46.2, 'done', 'Done'],
  [48.7, 'waiting', 'Waiting'],
  [53, 'next', 'Next'],
  [62, 'end', 'Client kickoff checklist'],
]
const narration = process.argv[2]
assert(narration, 'Usage: node render.mjs /absolute/path/to/kore.wav')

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
      assert.deepEqual(state.result.value, [width, height])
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
const audio = `[0:a]atempo=0.87,aresample=48000,pan=stereo|c0=c0|c1=c0,apad=whole_dur=${duration},asplit=2[voice][trigger];[1:a][trigger]sidechaincompress=threshold=0.026:ratio=3:attack=30:release=360[bed];[voice][bed]amix=inputs=2:duration=first:normalize=0`
const loudness = 'loudnorm=I=-16:LRA=8:TP=-1.5'
await mkdir(output, { recursive: true })
const work = await mkdtemp(join(tmpdir(), 'omako-youtube-'))
try {
  const bed = join(work, 'bed.wav')
  const srt = join(output, `${asset}.srt`)
  const script = join(root, 'SCRIPT.md')
  await Promise.all([capture(work), media('audio', bed, [String(duration)]), media('captions', srt, [script])])

  const audioInputs = ['-i', resolve(narration), '-i', bed]
  const analysis = await run('ffmpeg', [...ff, ...audioInputs, '-filter_complex', `${audio},${loudness}:print_format=json`, '-f', 'null', '-'])
  const measured = JSON.parse(analysis.stderr.match(/\{\s*"input_i"[\s\S]+?\}/)[0])
  const normalization = [
    loudness, `measured_I=${measured.input_i}`, `measured_LRA=${measured.input_lra}`,
    `measured_TP=${measured.input_tp}`, `measured_thresh=${measured.input_thresh}`,
    `offset=${measured.target_offset}`, 'linear=true',
  ].join(':')
  const timeline = join(work, 'timeline.ffconcat')
  await writeFile(timeline, [
    'ffconcat version 1.0',
    ...shots.flatMap(([start, shot], i) => [
      `file ${shot}.png`,
      `duration ${((shots[i + 1]?.[0] ?? duration) - start).toFixed(4)}`,
    ]),
    'file end.png',
  ].join('\n') + '\n')
  const mp4 = join(output, `${asset}.mp4`)
  await run('ffmpeg', [...ff, '-v', 'warning', '-f', 'concat', '-safe', '0', '-i', timeline,
    ...audioInputs, '-filter_complex',
    `${audio.replaceAll('[1:a]', '[2:a]').replaceAll('[0:a]', '[1:a]')},${normalization},aresample=48000[mix]`,
    '-map', '0:v', '-map', '[mix]', '-vf', `fps=${fps},format=yuv420p`,
    '-t', String(duration), '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-threads', '4',
    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', mp4])

  const contact = []
  for (const [start, shot, label] of shots) {
    const time = start + 0.5
    const frame = join(work, `final-${shot}.png`)
    await run('ffmpeg', [...ff, '-loglevel', 'error', '-ss', String(time), '-i', mp4,
      '-frames:v', '1', '-threads', '1', frame])
    contact.push(`${Math.floor(time / 60)}'${(time % 60).toFixed(1).padStart(4, '0')}  ${label}:${frame}`)
  }
  await media('contact', join(output, 'contact-sheet.png'), contact)
  console.log(`Rendered ${relative(root, mp4)} and ${relative(root, srt)} with a 12-frame contact sheet.`)
} finally {
  await rm(work, { recursive: true, force: true })
}
