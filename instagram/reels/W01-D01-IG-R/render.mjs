import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { copyFile, mkdir, mkdtemp, readFile, rename, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { setTimeout as pause } from 'node:timers/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))
const output = join(root, 'output')
const reelId = 'W01-D01-IG-R'
const width = 1080
const height = 1920
const fps = 30
const duration = 28
const frames = 840
const tempo = 0.88
const leadIn = 0.45
const splitAt = 6.85
const pauseDur = 0.55
const samples = [
  [45, 'Chat search'],
  [125, 'Two threads'],
  [230, 'Inconclusive'],
  [275, 'Milestone'],
  [335, 'Nira Studio'],
  [385, 'Submission'],
  [445, 'Version v3'],
  [510, 'Approval'],
  [565, 'Omi helper'],
  [630, 'Verified'],
  [695, 'Closing'],
  [810, 'Omako CTA'],
]

const narrationArg = process.argv[2]
assert(narrationArg, `Usage: node render.mjs /path/to/${reelId}.wav`)
const narrationPath = resolve(narrationArg)

function start(program, args, options = {}) {
  const child = spawn(program, args, { stdio: ['ignore', 'inherit', 'inherit'], ...options })
  const done = once(child, 'exit').then(([code, signal]) => {
    assert.equal(code, 0, `${program} exited with ${code ?? signal}`)
  })
  done.catch(() => {})
  return { child, done }
}

async function runCapture(program, args) {
  const child = spawn(program, args, { stdio: ['ignore', 'pipe', 'pipe'] })
  let stdout = '', stderr = ''
  child.stdout.setEncoding('utf8').on('data', d => { stdout += d })
  child.stderr.setEncoding('utf8').on('data', d => { stderr += d })
  const [code, signal] = await once(child, 'close')
  assert.equal(code, 0, `${program} exited with ${code ?? signal}\n${stderr}`)
  return { stdout, stderr }
}

async function connection(port) {
  const tabs = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json())
  const socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl)
  await once(socket, 'open')
  let nextId = 0
  const pending = new Map()
  socket.addEventListener('message', ({ data }) => {
    const response = JSON.parse(data)
    pending.get(response.id)?.(response)
  })
  socket.addEventListener('close', () => {
    for (const finish of pending.values()) finish({ error: { message: 'Chrome disconnected' } })
  })

  async function send(method, params = {}) {
    const id = ++nextId
    return new Promise((resolvePromise, reject) => {
      const timeout = setTimeout(() => {
        pending.delete(id)
        reject(new Error(`Chrome timed out: ${method}`))
      }, 20000)
      pending.set(id, ({ result, error }) => {
        clearTimeout(timeout)
        pending.delete(id)
        if (error) reject(new Error(`${method}: ${error.message}`))
        else resolvePromise(result)
      })
      socket.send(JSON.stringify({ id, method, params }))
    })
  }
  async function evaluate(expression) {
    const { result, exceptionDetails } = await send('Runtime.evaluate', {
      expression, awaitPromise: true, returnByValue: true,
    })
    assert(!exceptionDetails, exceptionDetails && JSON.stringify(exceptionDetails))
    return result.value
  }
  return { send, evaluate, close: () => socket.close() }
}

async function launchChrome(profile) {
  const bin = process.env.CHROME_BIN || 'google-chrome'
  const { child, done } = start(bin, [
    '--headless', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
    '--disable-background-networking', '--disable-extensions', '--force-color-profile=srgb',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    `--window-size=${width},${height}`, 'about:blank',
  ], { stdio: 'ignore' })
  try {
    for (let attempt = 0; attempt < 100; attempt++) {
      const address = await readFile(join(profile, 'DevToolsActivePort'), 'utf8').catch(error => {
        if (error.code !== 'ENOENT') throw error
      })
      if (address) return { child, done, cdp: await connection(address.split('\n')[0]) }
      await Promise.race([done, pause(100)])
    }
    throw new Error('Chrome failed to open its debugging port')
  } catch (error) {
    child.kill()
    throw error
  }
}

async function prepare(cdp) {
  await cdp.send('Page.enable')
  await cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false })
  await cdp.send('Page.navigate', { url: pathToFileURL(join(root, 'scene.html')).href })
  let ready = false
  for (let attempt = 0; attempt < 100 && !ready; attempt++) {
    ready = await cdp.evaluate('typeof window.setTime === "function"').catch(() => false)
    if (!ready) await pause(50)
  }
  assert(ready, 'Scene did not expose window.setTime')
  const loaded = await cdp.evaluate(`(async () => {
    const fonts = ['800 76px "Plus Jakarta Sans"', '700 32px Inter', '600 22px "JetBrains Mono"']
    const fetched = await Promise.all(fonts.map(font => document.fonts.load(font, 'Omako ₹28,000')))
    await document.fonts.ready
    return { fonts: fetched.map(faces => faces.map(face => [face.family, face.status])),
      width: window.innerWidth, height: window.innerHeight }
  })()`)
  assert.deepEqual([loaded.width, loaded.height], [width, height])
  assert(loaded.fonts.every(faces => faces.length && faces.every(([, status]) => status === 'loaded')),
    `Required fonts failed to load: ${JSON.stringify(loaded.fonts)}`)
}

function clippingAt(times) {
  const failures = []
  const outside = box => box.left < 72 || box.right > 940 || box.top < 200 || box.bottom > 1580
  for (const frame of times) {
    window.setTime(frame / 30)
    const beat = document.querySelector('.beat:not([hidden])')
    for (const region of beat.querySelectorAll('[data-safe]')) {
      if (getComputedStyle(region).opacity < 0.05) continue
      const bounds = region.getBoundingClientRect()
      const lineOverhang = region.matches('h1') ? 16 : 4
      if (outside(bounds)) failures.push([frame, region.className, bounds.toJSON()])
      const walker = document.createTreeWalker(region, NodeFilter.SHOW_TEXT)
      while (walker.nextNode()) {
        const node = walker.currentNode
        if (!node.textContent.trim() || node.parentElement.closest('svg')) continue
        const range = document.createRange()
        range.selectNodeContents(node)
        for (const box of range.getClientRects()) {
          if (outside(box) || box.right > bounds.right + 3 || box.left < bounds.left - 3
            || box.top < bounds.top - lineOverhang || box.bottom > bounds.bottom + lineOverhang) {
            failures.push([frame, node.textContent.trim(), box.toJSON()])
          }
        }
      }
    }
  }
  return failures
}

async function buildMixedAudio(bedPath, mixedPath) {
  const chain = [
    `[0:a]asplit=2[v1][v2]`,
    `[v1]atrim=0:${splitAt},asetpts=PTS-STARTPTS,atempo=${tempo},aresample=48000[p1]`,
    `[v2]atrim=${splitAt},asetpts=PTS-STARTPTS,atempo=${tempo},aresample=48000[p2]`,
    `aevalsrc=0:d=${leadIn}:s=48000[s0]`,
    `aevalsrc=0:d=${pauseDur}:s=48000[s1]`,
    `[s0][p1][s1][p2]concat=n=4:v=0:a=1,pan=stereo|c0=c0|c1=c0,apad=whole_dur=${duration},atrim=0:${duration},asplit=2[voice][trigger]`,
    `[1:a][trigger]sidechaincompress=threshold=0.025:ratio=3.5:attack=25:release=340[bed]`,
    `[voice][bed]amix=inputs=2:duration=first:normalize=0`,
  ].join(';')
  const loudness = 'loudnorm=I=-16:LRA=8:TP=-1.5'
  const analysis = await runCapture('ffmpeg', [
    '-hide_banner', '-nostdin', '-y', '-i', narrationPath, '-i', bedPath,
    '-filter_complex', `${chain},${loudness}:print_format=json`, '-f', 'null', '-',
  ])
  const measured = JSON.parse(analysis.stderr.match(/\{\s*"input_i"[\s\S]+?\}/)[0])
  const norm = [
    loudness,
    `measured_I=${measured.input_i}`,
    `measured_LRA=${measured.input_lra}`,
    `measured_TP=${measured.input_tp}`,
    `measured_thresh=${measured.input_thresh}`,
    `offset=${measured.target_offset}`,
    'linear=true',
  ].join(':')
  await runCapture('ffmpeg', [
    '-hide_banner', '-nostdin', '-y', '-i', narrationPath, '-i', bedPath,
    '-filter_complex', `${chain},${norm},aresample=48000[mix]`,
    '-map', '[mix]', '-t', String(duration), '-c:a', 'pcm_s16le', mixedPath,
  ])
}

async function moveFile(src, dest) {
  try {
    await rename(src, dest)
  } catch (error) {
    if (error.code !== 'EXDEV') throw error
    const tmpDest = `${dest}.${process.pid}.tmp`
    try {
      await copyFile(src, tmpDest)
      await rename(tmpDest, dest)
      await rm(src, { force: true })
    } catch (copyError) {
      await rm(tmpDest, { force: true }).catch(() => {})
      throw copyError
    }
  }
}

async function render() {
  await mkdir(output, { recursive: true })
  const work = await mkdtemp(join(tmpdir(), `omako-${reelId}-`))
  const bed = join(work, 'bed.wav')
  const mixed = join(work, 'mixed.wav')
  const movie = join(work, `${reelId}.mp4`)
  const sheet = join(work, 'contact-sheet.png')
  const helper = join(root, 'media.py')
  let chrome, encoder
  const audioJob = start('python3', [helper, 'audio', bed])
  try {
    chrome = await launchChrome(join(work, 'chrome'))
    const { cdp } = chrome
    await prepare(cdp)
    const failures = await cdp.evaluate(`(${clippingAt})(${JSON.stringify(samples.map(([f]) => f))})`)
    assert.deepEqual(failures, [], `Safe-zone/clipping check failed: ${JSON.stringify(failures)}`)
    console.log(`[${reelId}] Safe-zone and text bounds verified at ${samples.length} sample frames`)
    await audioJob.done
    await buildMixedAudio(bed, mixed)
    console.log(`[${reelId}] Mixed voiced audio (tempo=${tempo}, duration=${duration}s)`)
    encoder = start('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps),
      '-c:v', 'mjpeg', '-i', 'pipe:0', '-i', mixed, '-map', '0:v', '-map', '1:a',
      '-c:v', 'libx264', '-threads', '3', '-preset', 'fast', '-crf', '17',
      '-vf', 'scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p',
      '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      '-c:a', 'aac', '-b:a', '192k', '-t', String(duration), '-movflags', '+faststart', movie,
    ], { stdio: ['pipe', 'inherit', 'inherit'] })
    const { stdin } = encoder.child
    stdin.on('error', () => {})
    for (let frame = 0; frame < frames; frame++) {
      await cdp.evaluate(`window.setTime(${frame / fps})`)
      const { data } = await cdp.send('Page.captureScreenshot', {
        format: 'jpeg', quality: 98, fromSurface: true, optimizeForSpeed: true,
      })
      await new Promise((res, rej) => stdin.write(Buffer.from(data, 'base64'),
        error => error ? rej(error) : res()))
      if ((frame + 1) % 150 === 0) console.log(`[${reelId}] Captured ${frame + 1}/${frames} frames`)
    }
    stdin.end()
    await encoder.done
    await start('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-i', movie, '-map', '0:v', '-vf',
      `select=${samples.map(([f]) => `eq(n\\,${f})`).join('+')}`,
      '-vsync', 'vfr', '-threads', '2', join(work, 'frame-%02d.png'),
    ]).done
    await start('python3', [helper, 'contact', sheet, work, ...samples.map(s => s.join(':'))]).done
    await moveFile(movie, join(output, `${reelId}.mp4`))
    await moveFile(sheet, join(output, 'contact-sheet.png'))
    console.log(`[${reelId}] Wrote output/${reelId}.mp4 and output/contact-sheet.png`)
  } finally {
    chrome?.cdp.close()
    chrome?.child.kill()
    encoder?.child.kill()
    audioJob.child.kill()
    await Promise.allSettled([chrome?.done, encoder?.done, audioJob.done])
    await rm(work, { recursive: true, force: true })
  }
}

await render()
