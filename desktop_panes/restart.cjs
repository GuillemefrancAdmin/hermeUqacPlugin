// Restart Hermes Desktop with plugin panes turned on. Started by /uqac init (uqac_agent.py), run by Hermes
// Desktop's own executable as Node (ELECTRON_RUN_AS_NODE=1), outside the app's process tree.
//
// Hermes Desktop keeps each plugin pane's on/off in its browser storage (localStorage key
// hermes.desktop.pluginDecisions.v2), locked while the app runs, and lets no plugin change it. So this:
//   1. waits a few seconds (the agent's reply ends), then closes Hermes Desktop;
//   2. turns the given panes on in that storage (other choices are kept);
//   3. starts Hermes Desktop again.
// Usage: restart.cjs --storage <leveldb dir> --app <AppUserModelID> --log <file> <pane id> [...]

const { execFileSync, spawn } = require('child_process')
const fs = require('fs')

const args = process.argv.slice(2)
const opt = name => {
  const i = args.indexOf(name)
  return i >= 0 ? args.splice(i, 2)[1] : undefined
}
const storage = opt('--storage')
const appId = opt('--app')
const logFile = opt('--log')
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

async function main() {
  log(`start: panes ${panes.join(', ') || '(none)'}`)
  await sleep(5000)
  const running = appPids()
  for (const pid of running) {
    try { execFileSync('taskkill', ['/PID', String(pid), '/T', '/F'], { stdio: 'ignore' }) } catch {}
  }
  for (let i = 0; i < 30 && appPids().length; i++) await sleep(500)
  log(`closed Hermes Desktop (${running.length} process(es))`)
  try {
    if (panes.length && storage) await turnOn(panes)
  } catch (e) {
    log(`error: ${e.message}`)
  }
  if (appId) {
    spawn('explorer.exe', [`shell:AppsFolder\\${appId}`], { detached: true, stdio: 'ignore' }).unref()
    log('started Hermes Desktop')
  }
}

main().catch(e => log(`error: ${e.message}`))
