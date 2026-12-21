// Restart Hermes Desktop with plugin panes turned on. Started by /uqac init (uqac_agent.py), run by Hermes
// Desktop's own executable as Node (ELECTRON_RUN_AS_NODE=1), outside the app's process tree.
//
// Hermes Desktop keeps each plugin pane's on/off in its browser storage (localStorage key
// hermes.desktop.pluginDecisions.v2), locked while the app runs, and lets no plugin change it. So this:
//   1. waits a few seconds (the agent's reply ends), then asks Hermes Desktop to quit normally (close-app.ps1),
//      stopping it by force only if it is still running 20 s later;
//   2. turns the given panes on in that storage (other choices are kept);
//   3. restarts Hermes's background service (`hermes gateway restart`): it outlives the app, and only a new one
//      loads the plugins' new code (after /uqac update);
//   4. starts Hermes Desktop again.
// Usage: restart.cjs --storage <leveldb dir> --app <AppUserModelID> --log <file>
//          [--python <exe> --pythonpath <paths>] <pane id> [...]

const { execFileSync, spawn } = require('child_process')
const fs = require('fs')
const path = require('path')

const args = process.argv.slice(2)
const opt = name => {
  const i = args.indexOf(name)
  return i >= 0 ? args.splice(i, 2)[1] : undefined
}
const storage = opt('--storage')
const appId = opt('--app')
const logFile = opt('--log')
const python = opt('--python')
const pythonPath = opt('--pythonpath')
const panes = args

const log = text => {
  const line = `${new Date().toISOString()} ${text}\n`
  if (logFile) {
    try { fs.appendFileSync(logFile, line) } catch {}
  }
}
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

const EXE = 'Hermes Agent.exe'
const KEY = Buffer.concat([Buffer.from('_file://'), Buffer.from([0x00, 0x01]), Buffer.from('hermes.desktop.pluginDecisions.v2')])

function appPids() {
  // Every Hermes Desktop process but this one (this helper runs the same executable).
  const out = execFileSync('tasklist', ['/FO', 'CSV', '/NH', '/FI', `IMAGENAME eq ${EXE}`], { encoding: 'utf8' })
  return out.split(/\r?\n/).map(l => l.split('","')).filter(c => c.length > 1)
    .map(c => Number(c[1])).filter(pid => pid && pid !== process.pid)
}

function decode(buf) {
  // Chromium localStorage values: 0x01 + Latin-1 bytes, or 0x00 + UTF-16LE.
  if (buf[0] === 0x01) return buf.subarray(1).toString('latin1')
  if (buf[0] === 0x00) return buf.subarray(1).toString('utf16le')
  throw new Error('unknown value encoding')
}

async function turnOn(ids) {
  const { ClassicLevel } = require('./node_modules/classic-level')
  let db
  for (let attempt = 0; ; attempt++) { // the app releases its lock a moment after it exits
    db = new ClassicLevel(storage, { keyEncoding: 'buffer', valueEncoding: 'buffer', createIfMissing: false })
    try {
      await db.open()
      break
    } catch (e) {
      if (attempt >= 30) throw new Error('the app storage stayed locked: ' + (e.cause?.message || e.message))
      await sleep(1000)
    }
  }
  try {
    let decisions = {}
    try {
      decisions = JSON.parse(decode(await db.get(KEY)))
    } catch (e) {
      if (e.code !== 'LEVEL_NOT_FOUND') throw e
    }
    for (const id of ids) decisions[id] = true
    const json = JSON.stringify(decisions)
    if (!/^[\x00-\xff]*$/.test(json)) throw new Error('unexpected characters in the saved choices')
    await db.put(KEY, Buffer.concat([Buffer.from([0x01]), Buffer.from(json, 'latin1')]))
    log(`panes on: ${ids.join(', ')}`)
  } finally {
    await db.close()
  }
}

function restartGateway() {
  // Drains the turns in flight (the agent's reply is over by now), stops the gateway and starts a new one.
  const env = { ...process.env, PYTHONPATH: pythonPath || '', PYTHONIOENCODING: 'utf-8' }
  delete env.HERMES_HOME
  delete env.ELECTRON_RUN_AS_NODE
  try {
    const out = execFileSync(python, ['-m', 'hermes_cli.main', '--profile', 'default', 'gateway', 'restart'],
      { encoding: 'utf8', env, timeout: 180000, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] })
    log(`gateway restarted: ${out.trim().split(/\r?\n/).slice(-2).join(' | ')}`)
  } catch (e) {
    log(`gateway not restarted: ${(e.stderr || e.message || '').toString().trim().split(/\r?\n/).slice(-2).join(' | ')}`)
  }
}

async function main() {
  log(`start: panes ${panes.join(', ') || '(none)'}`)
  await sleep(5000)
  const running = appPids()
  // First a normal quit (close-app.ps1), so Hermes records a clean exit and shows no « didn't close
  // normally » notice on its next start. Only an app still running after 20 s is stopped by force.
  try {
    const asked = execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
      '-File', path.join(__dirname, 'close-app.ps1'), '-ProcessIds', running.join(',')],
    { encoding: 'utf8', timeout: 60000, windowsHide: true }).trim()
    log(`asked Hermes Desktop to quit (${asked} window(s))`)
  } catch (e) {
    log(`normal quit not asked: ${e.message}`)
  }
  for (let i = 0; i < 40 && appPids().length; i++) await sleep(500)
  const left = appPids()
  if (left.length) {
    for (const pid of left) {
      try { execFileSync('taskkill', ['/PID', String(pid), '/T', '/F'], { stdio: 'ignore' }) } catch {}
    }
    for (let i = 0; i < 30 && appPids().length; i++) await sleep(500)
    log(`Hermes Desktop did not quit within 20 s: stopped by force (${left.length} process(es))`)
  } else {
    log(`Hermes Desktop quit normally (${running.length} process(es))`)
  }
  try {
    if (panes.length && storage) await turnOn(panes)
  } catch (e) {
    log(`error: ${e.message}`)
  }
  if (python) restartGateway()
  if (appId) {
    spawn('explorer.exe', [`shell:AppsFolder\\${appId}`], { detached: true, stdio: 'ignore' }).unref()
    log('started Hermes Desktop')
  }
}

main().catch(e => log(`error: ${e.message}`))
