import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdir, mkdtemp, readFile, rename, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as pause } from 'node:timers/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))
const output = join(root, 'output')
const width = 1080
const height = 1920
const fps = 30
const frames = 720
const samples = [
  [48, 'Chasing'], [101, 'Chasing'], [165, 'Billing chaos'], [231, 'Billing chaos'],
  [280, 'Sign-off'], [302, 'Sign-off'], [371, 'Draft invoice'], [417, 'UPI details'],
  [483, 'Overdue'], [548, 'Payment recorded'], [605, 'Omako'], [700, 'Omako'],
]

function start(program, args, options = {}) {
  const child = spawn(program, args, { stdio: ['ignore', 'inherit', 'inherit'], ...options })
  const done = once(child, 'exit').then(([code, signal]) => {
    assert.equal(code, 0, `${program} exited with ${code ?? signal}`)
  })
  done.catch(() => {})
  return { child, done }
}

async function connection(port) {
  const tabs = await fetch(`http://127.0.0.1:${port}/json/list`).then(response => response.json())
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
    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        pending.delete(id)
        reject(new Error(`Chrome timed out: ${method}`))
      }, 20000)
      pending.set(id, ({ result, error }) => {
        clearTimeout(timeout)
        pending.delete(id)
        if (error) reject(new Error(`${method}: ${error.message}`))
        else resolve(result)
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
    const fonts = ['800 80px "Plus Jakarta Sans"', '750 40px Inter', '600 24px "JetBrains Mono"']
    const fetched = await Promise.all(fonts.map(font => document.fonts.load(font, 'UPI payment details ₹53,100')))
    await document.fonts.ready
    return { fonts: fetched.map(faces => faces.map(face => [face.family, face.status])),
      width: window.innerWidth, height: window.innerHeight }
  })()`)
  assert.deepEqual([loaded.width, loaded.height], [width, height])
  assert.equal(loaded.fonts.length, 3)
  assert(loaded.fonts.every(faces => faces.length && faces.every(([, status]) => status === 'loaded')),
    `Required fonts failed to load: ${JSON.stringify(loaded.fonts)}`)

  await cdp.evaluate('window.setTime(18)')
  await cdp.send('DOM.enable')
  await cdp.send('CSS.enable')
  const { root: { nodeId } } = await cdp.send('DOM.getDocument')
  for (const [selector, family] of [
    ['.solution h1 span', 'Plus Jakarta Sans'],
    ['.solution .total .money', 'Inter'],
    ['.solution .upi strong', 'JetBrains Mono'],
  ]) {
    const { nodeId: id } = await cdp.send('DOM.querySelector', { nodeId, selector })
    const { fonts } = await cdp.send('CSS.getPlatformFontsForNode', { nodeId: id })
    assert(fonts.length && fonts.every(font => font.familyName === family && font.isCustomFont),
      `Unexpected glyph fallback for ${selector}: ${JSON.stringify(fonts)}`)
    console.log(`Font verified: ${family} (${fonts.reduce((count, font) => count + font.glyphCount, 0)} glyphs)`)
  }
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
      const lineOverhang = region.matches('h1') ? 16 : 2
      if (outside(bounds)) failures.push([frame, region.className, bounds.toJSON()])
      const walker = document.createTreeWalker(region, NodeFilter.SHOW_TEXT)
      while (walker.nextNode()) {
        const node = walker.currentNode
        if (!node.textContent.trim() || node.parentElement.closest('svg')) continue
        const range = document.createRange()
        range.selectNodeContents(node)
        for (const box of range.getClientRects()) {
          if (outside(box) || box.right > bounds.right + 2 || box.left < bounds.left - 2
            || box.top < bounds.top - lineOverhang || box.bottom > bounds.bottom + lineOverhang) {
            failures.push([frame, node.textContent, box.toJSON()])
          }
        }
      }
    }
  }
  return failures
}

async function render() {
  await mkdir(output, { recursive: true })
  const work = await mkdtemp(join(tmpdir(), 'omako-payment-reel-'))
  const audio = join(work, 'audio.wav')
  const movie = join(work, 'payment-chasing-reel.mp4')
  const sheet = join(work, 'contact-sheet.png')
  const helper = join(root, 'media.py')
  let chrome, encoder
  const audioJob = start('python3', [helper, 'audio', audio])
  try {
    chrome = await launchChrome(join(work, 'chrome'))
    const { cdp } = chrome
    await prepare(cdp)
    const failures = await cdp.evaluate(`(${clippingAt})(${JSON.stringify(samples.map(([frame]) => frame))})`)
    assert.deepEqual(failures, [], 'A contact-sheet frame overflows a region or the Reel safe zone')
    console.log(`Safe-zone and text bounds verified at ${samples.length} sample frames`)
    await audioJob.done
    encoder = start('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps),
      '-c:v', 'mjpeg', '-i', 'pipe:0', '-i', audio, '-map', '0:v', '-map', '1:a',
      '-c:v', 'libx264', '-threads', '3', '-preset', 'fast', '-crf', '17',
      '-vf', 'scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p',
      '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', movie,
    ], { stdio: ['pipe', 'inherit', 'inherit'] })
    const { stdin } = encoder.child
    stdin.on('error', () => {})
    for (let frame = 0; frame < frames; frame++) {
      await cdp.evaluate(`window.setTime(${frame / fps})`)
      const { data } = await cdp.send('Page.captureScreenshot', {
        format: 'jpeg', quality: 98, fromSurface: true, optimizeForSpeed: true,
      })
      await new Promise((resolve, reject) => stdin.write(Buffer.from(data, 'base64'),
        error => error ? reject(error) : resolve()))
      if ((frame + 1) % 120 === 0) console.log(`Captured ${frame + 1}/${frames} frames`)
    }
    stdin.end()
    await encoder.done
    await start('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-i', movie, '-map', '0:v', '-vf',
      `select=${samples.map(([frame]) => `eq(n\\,${frame})`).join('+')}`,
      '-vsync', 'vfr', '-threads', '2', join(work, 'frame-%02d.png'),
    ]).done
    await start('python3', [helper, 'contact', sheet, work, ...samples.map(sample => sample.join(':'))]).done
    await rename(movie, join(output, 'payment-chasing-reel.mp4'))
    await rename(sheet, join(output, 'contact-sheet.png'))
    console.log('Wrote output/payment-chasing-reel.mp4 and output/contact-sheet.png')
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
