// Forget Hermes Desktop's saved plugin pane choices (localStorage key hermes.desktop.pluginDecisions.v2), so every
// pane is back to its default: off for a package's pane. Used by scripts/reset-hermes.ps1 to test /uqac init from
// scratch. Run only while Hermes Desktop is closed, with the app's executable as Node (ELECTRON_RUN_AS_NODE=1).
// Usage: clear-panes.cjs <leveldb dir>

const { ClassicLevel } = require('./node_modules/classic-level')

const KEY = Buffer.concat([Buffer.from('_file://'), Buffer.from([0x00, 0x01]), Buffer.from('hermes.desktop.pluginDecisions.v2')])

async function main() {
  const storage = process.argv[2]
  if (!storage) throw new Error('usage: clear-panes.cjs <leveldb dir>')
  const db = new ClassicLevel(storage, { keyEncoding: 'buffer', valueEncoding: 'buffer', createIfMissing: false })
  try {
    await db.open()
  } catch (e) {
    throw new Error('cannot open the app storage (is Hermes Desktop still running?): ' + (e.cause?.message || e.message))
  }
  await db.del(KEY)
  await db.close()
  console.log('Plugin pane choices cleared.')
}

main().catch(e => { console.error('error: ' + e.message); process.exit(1) })
