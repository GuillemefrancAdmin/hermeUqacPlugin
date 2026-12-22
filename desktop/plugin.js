/**
 * UQAC Projets — Hermes Desktop page of the uqac-project-management plugin (it replaces Projects Hub for UQAC projects).
 *
 * Sidebar « UQAC Projets » (/uqac-projets): the UQAC projects (AGENTS.md « Type : UQAC »). A project opens on its
 * « Tableau de bord » tab (ProjectDashboard: who and what, progress of every phase, what waits for the user, the
 * deliverables and their versions, the dossier's key figures, questions and files per phase, the documents' history;
 * data: the « summary » of GET /workspace/{id}/phases), then one tab per LGGRI phase (Fiche d'initiative … Clôture
 * et bilan). Each phase tab shows the phase's status (done, current,
 * upcoming), for the current phase where the user stopped (the agent's resume note), and its kanban board, drawn like
 * Hermes's Kanban page (its board component is not part of the plugin SDK).
 *
 * To show more in a phase tab, add a component to PHASE_SECTIONS: it receives { phase, project }.
 * Data: GET /projects and GET /workspace/{id}/phases (dashboard/plugin_api.py).
 * « Supprimer » (each project): GET /workspace/{id}/delete-plan, then POST /workspace/{id}/delete removes the project's
 * kanban boards, its entry in each agent's projects, the chats about it only, and its folder.
 * « Nouveau projet » / « Reprendre »: open a chat with the uqac agent (host.newChat) and send /uqac newProject or
 * /uqac resume <dossier> in it (host.composer.submit); when the app cannot, the command is copied to the clipboard.
 * « Ouvrir la fiche » / « Ouvrir le dossier d'opportunité » / « Ouvrir le dossier d'affaires » / « Ouvrir le dossier »:
 *   POST /workspace/{id}/open
 *   (Word, Explorer, on this computer).
 * « À faire maintenant » (each project): the current card of the current phase, and the agent's next action.
 * « Recommencer cette phase à zéro » (each started phase): /uqac recommencer <n> <dossier> in a chat with the agent.
 *
 * Plain ESM, uncompiled — uses jsx()/jsxs() from react/jsx-runtime.
 */

import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  GlyphSpinner,
  host,
  queryClient,
  ROUTES_AREA,
  ScrollArea,
  SIDEBAR_NAV_AREA,
  Tabs,
  TabsList,
  TabsTrigger,
  useQuery
} from '@hermes/plugin-sdk'
import { useEffect, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

// The plugin's name: Hermes Desktop reaches the backend (dashboard/plugin_api.py) at /api/plugins/<id>, so it must match.
const ID = 'uqac-project-management'
const ROUTE = '/uqac-projets'
let pluginCtx = null

async function backendFetch(path, options = {}) {
  if (!pluginCtx?.rest) return null
  const res = await pluginCtx.rest(path, { timeoutMs: 12000, ...options })
  if (res?.error) throw new Error(res.error.message || String(res.error))
  return res
}

// Open a chat with the uqac agent and send a /uqac command in it, as if typed. Falls back to the clipboard.
async function sendToUqacChat(text) {
  try {
    if (typeof host.newChat === 'function' && typeof host.composer?.submit === 'function') {
      await host.newChat('uqac')
      // The uqac agent's backend connects after the draft shows: a prompt sent before that is refused
      // (« Submission destination changed »). Wait until the chat is the uqac agent's, connected, for 1 s.
      const ready = () => host.state?.profile?.get?.() === 'uqac' && host.state?.gateway?.get?.() === 'open'
      let steady = 0
      for (let i = 0; i < 60 && steady < 4; i++) {
        await new Promise((resolve) => setTimeout(resolve, 250))
        steady = ready() ? steady + 1 : 0
      }
      for (let i = 0; i < 20; i++) {  // the fresh draft's composer mounts a moment after newChat resolves
        if (host.composer.submit('new', text)) return true
        await new Promise((resolve) => setTimeout(resolve, 250))
      }
    }
  } catch (e) {
    console.warn('[uqac] could not start the chat', e)
  }
  try {
    await navigator.clipboard.writeText(text)
    host.notify?.({ kind: 'info', title: 'Commande copiée', message: `${text} — collez-la dans une conversation avec l\u2019agent uqac.` })
  } catch {
    host.notify?.({ kind: 'warning', message: `Tapez ${text} dans une conversation avec l\u2019agent uqac.` })
  }
  return false
}

async function openInWindows(project, what) {
  try {
    await backendFetch(`/workspace/${encodeURIComponent(project.id)}/open`, { method: 'POST', body: { what } })
  } catch (e) {
    host.notify?.({ kind: 'error', message: String(e?.message || e) })
  }
}

const DASHBOARD = 'dashboard'  // the « Tableau de bord » tab, first and shown on opening
const STATUS_LABEL = { done: 'Terminée', current: 'En cours', upcoming: 'À venir' }
const STATUS_MARK = { done: '✓', current: '●', upcoming: '○' }

// ---------------------------------------------------------------------------
// Sections of a phase tab: add one here to show more in every phase.
// ---------------------------------------------------------------------------

function StatusSection({ phase }) {
  return jsxs('section', {
    className: 'flex flex-col gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4',
    children: [
      jsx('h3', { className: 'text-sm font-semibold', children: 'Statut de la phase' }),
      jsxs('div', {
        className: 'flex items-center gap-2 text-sm',
        children: [
          jsx(Badge, {
            variant: phase.status === 'current' ? 'secondary' : 'outline',
            children: `${STATUS_MARK[phase.status]} ${STATUS_LABEL[phase.status] || phase.status}`
          }),
          jsx('span', { className: 'text-(--ui-text-tertiary) text-xs', children: `Dossier : ${phase.folder}/` })
        ]
      })
    ]
  })
}

// The board as Hermes's Kanban page draws it: one column per status, in Hermes's order, with its icons and colours
// (apps/desktop/src/plugins/kanban/types.ts COLUMN_META). The step numbers keep the process order.
const COLUMNS = [
  { name: 'todo', label: 'À venir', tone: 'var(--ui-text-secondary)', always: true },
  { name: 'triage', label: 'À trier', tone: 'var(--ui-text-tertiary)' },
  { name: 'scheduled', label: 'Planifiée', tone: '#a78bfa' },
  { name: 'ready', label: 'Étape courante', tone: '#60a5fa', always: true },
  { name: 'running', label: 'En cours', tone: '#34d399', always: true },
  { name: 'blocked', label: 'En attente de vous', tone: '#f87171', always: true },
  { name: 'review', label: 'En revue', tone: '#fbbf24' },
  { name: 'done', label: 'Terminée', tone: 'var(--ui-text-tertiary)', always: true }
]

function BoardCard({ card, number, tone }) {
  const note = card.current ? (card.comments || []).slice(-1)[0] : card.status === 'done' ? card.result : ''
  return jsxs('div', {
    className: `flex flex-col gap-1.5 rounded-md border border-l-2 bg-(--ui-bg-elevated) p-2.5 text-xs ${card.current ? 'border-(--dt-composer-ring)' : 'border-(--ui-stroke-tertiary)'}`,
    style: { borderLeftColor: tone },
    title: card.title,
    children: [
      jsxs('div', {
        className: 'flex items-start gap-1.5',
        children: [
          jsx('span', { className: 'shrink-0 tabular-nums text-(--ui-text-tertiary)', children: `${number}.` }),
          jsx('span', {
            className: card.status === 'done' ? 'min-w-0 flex-1 text-(--ui-text-tertiary)' : card.current ? 'min-w-0 flex-1 font-semibold' : 'min-w-0 flex-1 font-medium',
            children: card.title
          })
        ]
      }),
      note && jsx('div', { className: 'line-clamp-3 whitespace-pre-line text-[11px] text-(--ui-text-tertiary)', children: note })
    ]
  })
}

function BoardColumn({ column, cards, numbers }) {
  return jsxs('div', {
    className: 'flex w-56 shrink-0 flex-col gap-2 rounded-lg bg-[color-mix(in_srgb,var(--ui-bg-quinary)_50%,transparent)] p-2',
    children: [
      jsxs('header', {
        className: 'flex h-5 items-center gap-1.5 px-1',
        children: [
          jsx('span', { className: 'size-1.5 rounded-full', style: { backgroundColor: column.tone } }),
          jsx('span', { className: 'truncate text-[0.6875rem] font-medium uppercase tracking-wide text-(--ui-text-tertiary)', children: column.label }),
          jsx('span', { className: 'text-[0.625rem] tabular-nums text-(--ui-text-quaternary)', children: cards.length })
        ]
      }),
      ...cards.map((c) => jsx(BoardCard, { key: c.id, card: c, number: numbers.get(c.id), tone: column.tone })),
      cards.length === 0 && jsx('div', { className: 'px-1 py-2 text-center text-[11px] text-(--ui-text-quaternary)', children: '—' })
    ]
  })
}

function CardsSection({ phase }) {
  const cards = phase.cards || []
  const done = cards.filter((c) => c.status === 'done').length
  const numbers = new Map(cards.map((c, i) => [c.id, i + 1]))
  const columns = COLUMNS.filter((col) => col.always || cards.some((c) => c.status === col.name))
  return jsxs('section', {
    className: 'flex flex-col gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4',
    children: [
      jsxs('div', {
        className: 'flex items-center justify-between gap-2',
        children: [
          jsx('h3', { className: 'text-sm font-semibold', children: 'Tableau kanban' }),
          jsxs('div', {
            className: 'flex items-center gap-2',
            children: [
              phase.board_exists && jsx(Badge, { variant: 'outline', className: 'text-[10px]', children: `${done} / ${cards.length} terminées` }),
              phase.board_exists && jsx(Button, {
                size: 'sm',
                variant: 'ghost',
                title: `Ouvre la page Kanban de Hermes ; choisissez-y le tableau « ${phase.board} ».`,
                onClick: () => host.navigate('/kanban'),
                children: 'Ouvrir dans Kanban'
              })
            ]
          })
        ]
      }),
      jsx('div', { className: 'text-[11px] text-(--ui-text-tertiary)', children: phase.board }),
      !phase.board_exists
        ? jsx(EmptyState, {
            title: 'Pas encore de tableau',
            description: phase.status === 'upcoming'
              ? `Il sera créé au début de la phase, avec ${phase.planned_cards.length} cartes.`
              : 'Le tableau de cette phase n\u2019a pas été créé.'
          })
        : jsx('div', {
            className: 'flex gap-2 overflow-x-auto pb-1',
            children: columns.map((col) =>
              jsx(BoardColumn, { key: col.name, column: col, numbers, cards: cards.filter((c) => c.status === col.name) })
            )
          })
    ]
  })
}

// Where the user stopped (« ## Reprise » of AGENTS.md, written by the agent): current phase only.
function ResumeSection({ phase }) {
  const r = phase.resume
  if (!r) return null
  const rows = [['Étape', r.step], ['Où on en est', r.summary], ['Questions en attente', r.pending], ['Prochaine action', r.next]]
    .filter(([, v]) => v)
  return jsxs('section', {
    className: 'flex flex-col gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4',
    children: [
      jsxs('div', {
        className: 'flex items-center justify-between',
        children: [
          jsx('h3', { className: 'text-sm font-semibold', children: 'Où on en est' }),
          r.updated && jsx('span', { className: 'text-[11px] text-(--ui-text-tertiary)', children: `Mis à jour : ${r.updated}` })
        ]
      }),
      ...rows.map(([label, value]) =>
        jsxs('div', {
          key: label,
          className: 'flex flex-col gap-0.5 text-xs',
          children: [
            jsx('span', { className: 'text-(--ui-text-tertiary)', children: label }),
            jsx('span', { className: 'whitespace-pre-line', children: value })
          ]
        })
      ),
      jsx('div', {
        className: 'text-[11px] text-(--ui-text-tertiary)',
        children: 'Pour continuer : bouton « Reprendre » en haut, ou /uqac resume dans une conversation avec l\u2019agent uqac.'
      })
    ]
  })
}

// « Recommencer cette phase à zéro » (a started phase): confirm, then /uqac recommencer <n> <dossier> in a chat with
// the uqac agent, which archives the phase's files, empties its board and the later ones', and starts it again.
function RestartSection({ phase, project }) {
  const [open, setOpen] = useState(false)
  if (phase.status === 'upcoming' || !project?.folder) return null
  const later = phase.number < 6 ? ` et des phases ${phase.number + 1} à 6` : ''
  return jsxs('section', {
    className: 'flex flex-wrap items-center justify-between gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4',
    children: [
      jsxs('div', {
        className: 'flex flex-col gap-0.5',
        children: [
          jsx('h3', { className: 'text-sm font-semibold', children: 'Recommencer la phase' }),
          jsx('span', { className: 'text-xs text-(--ui-text-tertiary)', children: 'Repartir de la première étape, avec un dossier de phase vide (les fichiers sont archivés, pas supprimés).' })
        ]
      }),
      jsx(Button, { size: 'sm', variant: 'outline', className: 'text-destructive', onClick: () => setOpen(true), children: 'Recommencer cette phase à zéro' }),
      jsx(ConfirmDialog, {
        open,
        onClose: () => setOpen(false),
        onConfirm: async () => {
          setOpen(false)
          await sendToUqacChat(`/uqac recommencer ${phase.number} ${project.folder}`)
        },
        destructive: true,
        title: `Recommencer la phase ${phase.number} · ${phase.name} à zéro ?`,
        description: `Les fichiers produits dans cette phase${later} (livrables Word, questions et réponses, analyses) sont déplacés dans <phase>/_archive/<date>/. Vos documents fournis (userfileinput) et les notebooks SourceBook sont gardés. Le tableau kanban repart à la première étape${later ? ' et les phases suivantes redeviennent à venir' : ''}. Une conversation avec l\u2019agent uqac s\u2019ouvre pour recommencer.`,
        confirmLabel: 'Recommencer à zéro',
        busyLabel: 'En cours…',
        cancelLabel: 'Annuler'
      })
    ]
  })
}

const PHASE_SECTIONS = [StatusSection, ResumeSection, CardsSection, RestartSection]

// ---------------------------------------------------------------------------
// « Tableau de bord » : the project at a glance (first tab)
// ---------------------------------------------------------------------------

function Panel({ title, aside, children, className = '', style }) {
  return jsxs('section', {
    className: `flex flex-col gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4 ${className}`,
    style,
    children: [
      jsxs('div', {
        className: 'flex items-center justify-between gap-2',
        children: [
          jsx('h3', { className: 'text-sm font-semibold', children: title }),
          aside && jsx('span', { className: 'text-[11px] text-(--ui-text-tertiary)', children: aside })
        ]
      }),
      children
    ]
  })
}

function Field({ label, value }) {
  if (!value) return null
  return jsxs('div', {
    className: 'flex gap-2 text-xs',
    children: [
      jsx('span', { className: 'w-28 shrink-0 text-(--ui-text-tertiary)', children: label }),
      jsx('span', { className: 'min-w-0 flex-1 break-words', children: value })
    ]
  })
}

function ProgressBar({ done, total, tone }) {
  const pct = total ? Math.round((100 * done) / total) : 0
  return jsx('div', {
    style: { height: 6, width: '100%', overflow: 'hidden', borderRadius: 9999, background: 'var(--ui-bg-quinary)' },
    children: jsx('div', { style: { height: '100%', width: `${pct}%`, borderRadius: 9999, backgroundColor: tone } })
  })
}

function phaseCounts(phase) {
  const cards = phase.cards || []
  return {
    total: phase.board_exists ? cards.length : (phase.planned_cards || []).length,
    done: cards.filter((c) => c.status === 'done').length,
    waiting: cards.filter((c) => c.status === 'blocked').length
  }
}

// « Avancement » : the LGGRI overview diagram (docs/diagrams/1. Vue d'ensemble LGGRI.drawio) — 0 · Installation then
// the six phases, chained — with each box coloured by the phase's state, and under it what the user can use.
// A box opens its phase tab.
const FLOW_TONE = {
  done: { fill: '#d5e8d4', stroke: '#82b366', ink: '#1f3d1c', label: 'Terminée' },
  current: { fill: '#dae8fc', stroke: '#6c8ebf', ink: '#14305c', label: 'En cours' },
  upcoming: { fill: '#f5f5f5', stroke: '#c8c8c8', ink: '#8a8a8a', label: 'À venir' }
}

function FlowBox({ number, name, sub, status, onClick, strong }) {
  const t = FLOW_TONE[status]
  return jsx('button', {
    type: 'button',
    onClick,
    title: onClick ? `Ouvrir l\u2019onglet de la phase ${number}` : undefined,
    style: {
      width: '100%', minHeight: 58, borderRadius: 8, padding: '6px 8px', cursor: onClick ? 'pointer' : 'default',
      background: t.fill, border: `${strong ? 2.5 : 1}px solid ${t.stroke}`, color: t.ink,
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center',
      fontSize: 12, fontWeight: 600, lineHeight: 1.25
    },
    children: [`${number} · ${name}`, sub && jsx('span', { key: 's', style: { fontWeight: 400, fontSize: 11 }, children: sub })]
  })
}

function FlowInfo({ lines }) {
  return jsx('div', {
    className: 'flex flex-col gap-1 pt-2 text-[11px] leading-snug',
    children: lines.filter(Boolean).map((line, i) => (typeof line === 'string'
      ? jsx('span', { key: i, className: 'text-(--ui-text-secondary)', children: line })
      : jsx('div', { key: i, children: line })))
  })
}

function PhasesPanel({ data, onOpenPhase }) {
  const all = data.phases.map(phaseCounts)
  const done = all.reduce((n, c) => n + c.done, 0)
  const total = all.reduce((n, c) => n + c.total, 0)
  const deliverables = data.summary?.deliverables || []
  const solutions = data.summary?.solution_notebooks || []
  const notebook = data.summary?.notebook
  const arrow = jsx('div', {
    style: { flex: '0 0 18px', height: 58, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--ui-text-tertiary)' },
    children: '\u2192'
  })
  const column = (key, box, info) => jsx('div', {
    style: { flex: '1 1 0', minWidth: 118, display: 'flex', flexDirection: 'column' },
    children: [box, info]
  }, key)
  const items = [
    column('p0', jsx(FlowBox, { number: 0, name: 'Installation', sub: '/uqac init', status: 'done' }),
      jsx(FlowInfo, { lines: ['Plugin et agent uqac installés.'] }))
  ]
  data.phases.forEach((p, i) => {
    const c = all[i]
    const current = p.status === 'current'
    const card = current ? (p.cards || []).find((x) => x.current) || (p.cards || []).find((x) => x.status === 'blocked') : null
    const doc = deliverables.find((d) => d.phase === p.number)
    const lines = [
      jsx('span', { style: { color: FLOW_TONE[p.status].stroke, fontWeight: 600 }, children: FLOW_TONE[p.status].label }),
      p.board_exists
        ? jsxs('div', { className: 'flex flex-col gap-0.5', children: [
            jsx('span', { className: 'tabular-nums text-(--ui-text-secondary)', children: `${c.done} / ${c.total} étapes` }),
            jsx(ProgressBar, { done: c.done, total: c.total, tone: FLOW_TONE[p.status].stroke })
          ] })
        : `${c.total} étapes prévues`,
      c.waiting > 0 && jsx('span', { style: { color: '#f87171', fontWeight: 600 }, children: `${c.waiting} en attente de vous` }),
      card && jsx('span', { className: 'text-(--ui-text-secondary)', children: ['Étape : ', jsx('b', { key: 'b', children: card.title })] }),
      doc && jsxs('div', { className: 'flex flex-col gap-0.5', children: [
        jsx('span', { className: 'text-(--ui-text-secondary)', children: `${doc.label} ${doc.version}${doc.statut ? ` · ${doc.statut}` : ''}` }),
        jsx('button', {
          type: 'button',
          className: 'w-fit text-[11px] underline text-(--ui-text-secondary)',
          onClick: () => openInWindows(data.project, doc.kind),
          children: 'Ouvrir dans Word'
        })
      ] }),
      p.number === 2 && notebook && `SourceBook : ${notebook.sources ?? '?'} source${notebook.sources > 1 ? 's' : ''}`,
      p.number === 2 && solutions.length > 0 && `${solutions.length} solution${solutions.length > 1 ? 's' : ''} documentée${solutions.length > 1 ? 's' : ''}`
    ]
    items.push(arrow && jsx('div', { style: { flex: '0 0 18px' }, children: arrow }, `a${p.number}`))
    items.push(column(`p${p.number}`, jsx(FlowBox, {
      number: p.number, name: p.name, status: p.status, strong: current,
      sub: p.number === 1 ? '/uqac newProject' : '', onClick: () => onOpenPhase?.(String(p.number))
    }), jsx(FlowInfo, { lines })))
  })
  const legend = jsx('div', {
    className: 'flex flex-wrap items-center gap-3 text-[11px] text-(--ui-text-tertiary)',
    children: Object.values(FLOW_TONE).map((t) => jsxs('span', {
      key: t.label,
      className: 'flex items-center gap-1',
      children: [jsx('span', { style: { width: 14, height: 10, borderRadius: 3, background: t.fill, border: `1px solid ${t.stroke}`, display: 'inline-block' } }), t.label]
    }))
  })
  return jsx(Panel, {
    title: 'Avancement',
    aside: `Phase ${data.current} sur ${data.phases.length} · ${done} / ${total} étapes terminées`,
    style: { gridColumn: '1 / -1' },
    children: jsxs('div', {
      className: 'flex flex-col gap-3',
      children: [
        jsx('div', { style: { display: 'flex', alignItems: 'flex-start', gap: 0, overflowX: 'auto', paddingBottom: 4 }, children: items }),
        legend
      ]
    })
  })
}

function WaitingPanel({ data }) {
  const items = []
  for (const p of data.phases) {
    for (const c of p.cards || []) {
      if (c.status === 'blocked') items.push({ key: c.id, title: c.title, phase: p, note: (c.comments || []).slice(-1)[0] || '' })
    }
  }
  const pending = data.phases.find((p) => p.number === data.current)?.resume?.pending || ''
  return jsx(Panel, {
    title: 'En attente de vous',
    style: items.length || pending ? { borderColor: '#f87171' } : undefined,
    children: !items.length && !pending
      ? jsx('div', { className: 'text-xs text-(--ui-text-tertiary)', children: 'Rien ne vous attend : l\u2019agent a ce qu\u2019il lui faut.' })
      : jsxs('div', {
          className: 'flex flex-col gap-2',
          children: [
            ...items.map((it) =>
              jsxs('div', {
                key: it.key,
                className: 'flex flex-col gap-0.5 text-xs',
                children: [
                  jsxs('span', { className: 'font-medium', children: [it.title, jsx('span', { className: 'ml-2 text-[11px] font-normal text-(--ui-text-tertiary)', children: `Phase ${it.phase.number}` })] }),
                  it.note && jsx('span', { className: 'line-clamp-3 whitespace-pre-line text-(--ui-text-secondary)', children: it.note })
                ]
              })
            ),
            pending && jsxs('div', {
              className: 'flex flex-col gap-0.5 text-xs',
              children: [
                jsx('span', { className: 'text-(--ui-text-tertiary)', children: 'Questions en attente' }),
                jsx('span', { className: 'whitespace-pre-line', children: pending })
              ]
            }),
            jsx('div', { className: 'text-[11px] text-(--ui-text-tertiary)', children: 'Pour répondre : bouton « Reprendre » en haut.' })
          ]
        })
  })
}

function IdentityPanel({ data }) {
  const s = data.summary || {}
  const id = s.identity || {}
  const resume = data.phases.find((p) => p.number === data.current)?.resume
  return jsx(Panel, {
    title: 'Le projet',
    children: jsxs('div', {
      className: 'flex flex-col gap-1.5',
      children: [
        id.titre && jsx('div', { className: 'text-sm font-medium', children: id.titre }),
        jsx(Field, { label: 'Numéro', value: id.numero }),
        jsx(Field, { label: 'Promoteur', value: [id.promoteur, id.service].filter(Boolean).join(' — ') }),
        jsx(Field, { label: 'Mandataire', value: id.mandataire }),
        jsx(Field, { label: 'Initiateur', value: id.initiateur }),
        jsx(Field, { label: 'Créé le', value: s.created }),
        jsx(Field, { label: 'Mis à jour', value: resume?.updated }),
        jsx(Field, { label: 'Dossier', value: data.project.folder }),
        jsx(Field, {
          label: 'SourceBook',
          value: s.notebook
            ? `${s.notebook.title || s.notebook.id}${s.notebook.sources != null ? ` · ${s.notebook.sources} source${s.notebook.sources > 1 ? 's' : ''}` : ''} — la référence du projet`
            : data.current >= 2 ? 'pas encore constitué (première étape de la phase 2)' : 'constitué au début de la phase 2'
        }),
        !id.titre && jsx('div', { className: 'text-[11px] text-(--ui-text-tertiary)', children: 'Ces renseignements viendront de la fiche d\u2019initiative, une fois rédigée.' })
      ]
    })
  })
}

function DeliverablesPanel({ data }) {
  const s = data.summary || {}
  const list = s.deliverables || []
  // The current phase's deliverable, when it is not written yet (phases 2 and 3 have one in Word)
  const missing = { 2: ['dossier', 'Dossier d\u2019opportunité'], 3: ['affaires', 'Dossier d\u2019affaires'] }[data.current]
  const notYet = missing && !list.some((d) => d.kind === missing[0]) ? missing[1] : null
  return jsx(Panel, {
    title: 'Livrables',
    children: jsxs('div', {
      className: 'flex flex-col gap-2.5',
      children: [
        !list.length && jsx('div', { className: 'text-xs text-(--ui-text-tertiary)', children: 'Aucun livrable rédigé pour l\u2019instant.' }),
        ...list.map((d) =>
          jsxs('div', {
            key: d.kind,
            className: 'flex flex-col gap-1 rounded-md border border-(--ui-stroke-tertiary) p-2.5 text-xs',
            children: [
              jsxs('div', {
                className: 'flex flex-wrap items-center gap-2',
                children: [
                  jsx('span', { className: 'font-medium', children: `${d.label}` }),
                  jsx(Badge, { variant: 'secondary', className: 'text-[10px]', children: d.version }),
                  d.statut && jsx(Badge, { variant: 'outline', className: 'text-[10px]', children: d.statut }),
                  d.comments > 0 && jsx(Badge, { variant: 'outline', className: 'border-[#fbbf24] text-[10px] text-[#fbbf24]', children: `${d.comments} commentaire${d.comments > 1 ? 's' : ''} dans Word` }),
                  jsx('span', { className: 'flex-1' }),
                  jsx(Button, { size: 'sm', variant: 'outline', onClick: () => openInWindows(data.project, d.kind), children: 'Ouvrir' })
                ]
              }),
              jsx('span', { className: 'break-all text-(--ui-text-tertiary)', children: d.file }),
              jsx('span', {
                className: 'text-[11px] text-(--ui-text-tertiary)',
                children: `Phase ${d.phase} · modifié le ${d.modified} · ${d.versions} version${d.versions > 1 ? 's' : ''} dans le dossier`
              }),
              d.open_in_word && jsx('span', { className: 'text-[11px] text-[#fbbf24]', children: 'Ouvert dans Word : enregistrez-le (Ctrl+S) pour que l\u2019agent voie vos changements.' })
            ]
          })
        ),
        notYet && jsx('div', { className: 'text-xs text-(--ui-text-tertiary)', children: `${notYet} : pas encore rédigé.` })
      ]
    })
  })
}

function FiguresPanel({ data }) {
  const figures = data.summary?.figures || []
  if (!figures.length) return null
  return jsx(Panel, {
    title: 'Chiffres clés',
    // The dossier d'affaires' figures replace the dossier d'opportunité's once it is written
    aside: (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'Dossier d\u2019affaires' : 'Dossier d\u2019opportunité',
    children: jsx('div', { className: 'flex flex-col gap-1.5', children: figures.map(([label, value]) => jsx(Field, { key: label, label, value })) })
  })
}

function SolutionsPanel({ data }) {
  const list = data.summary?.solution_notebooks || []
  if (!list.length) return null
  return jsx(Panel, {
    title: 'Solutions proposées',
    aside: 'Un notebook SourceBook par solution',
    children: jsx('div', {
      className: 'flex flex-col gap-1.5',
      children: list.map((n) =>
        jsx(Field, {
          key: n.id,
          label: n.solution,
          value: `${n.id}${n.sources != null ? ` · ${n.sources} source${n.sources > 1 ? 's' : ''}` : ''}`
        })
      )
    })
  })
}

function ActivityPanel({ data }) {
  const activity = data.summary?.activity || []
  if (!activity.length) return null
  const names = new Map(data.phases.map((p) => [p.number, p.name]))
  return jsx(Panel, {
    title: 'Questions et documents',
    children: jsx('div', {
      className: 'flex flex-col gap-2',
      children: activity.map((a) =>
        jsxs('div', {
          key: a.phase,
          className: 'flex flex-col gap-0.5 text-xs',
          children: [
            jsx('span', { className: 'font-medium', children: `${a.phase} · ${names.get(a.phase) || ''}` }),
            jsx('span', {
              className: 'text-(--ui-text-secondary)',
              children: [
                `${a.rounds} série${a.rounds > 1 ? 's' : ''} de questions`,
                `${a.files} fichier${a.files > 1 ? 's' : ''} fourni${a.files > 1 ? 's' : ''}`,
                a.notes ? `${a.notes} note${a.notes > 1 ? 's' : ''} d\u2019analyse` : ''
              ].filter(Boolean).join(' · ')
            }),
            a.themes.length > 0 && jsx('span', { className: 'text-[11px] text-(--ui-text-tertiary)', children: `Thèmes : ${a.themes.join(', ')}` })
          ]
        })
      )
    })
  })
}

function HistoryPanel({ data }) {
  const rows = data.summary?.history || []
  if (!rows.length) return null
  return jsx(Panel, {
    title: 'Historique',
    aside: 'Tiré des tableaux d\u2019historique des livrables',
    style: { gridColumn: '1 / -1' },
    children: jsx('div', {
      className: 'overflow-x-auto',
      children: jsxs('table', {
        className: 'w-full text-left text-xs',
        children: [
          jsx('thead', {
            children: jsx('tr', {
              className: 'text-[11px] text-(--ui-text-tertiary)',
              children: ['Document', 'Version', 'Date', 'Acteur', 'Action'].map((h) => jsx('th', { className: 'px-2 py-1 font-medium', children: h }, h))
            })
          }),
          jsx('tbody', {
            children: rows.map((r, i) =>
              jsxs('tr', {
                key: i,
                className: 'border-t border-(--ui-stroke-tertiary) align-top',
                children: [
                  jsx('td', { className: 'whitespace-nowrap px-2 py-1 text-(--ui-text-tertiary)', children: r.document }),
                  jsx('td', { className: 'px-2 py-1', children: r.version }),
                  jsx('td', { className: 'whitespace-nowrap px-2 py-1', children: r.date }),
                  jsx('td', { className: 'px-2 py-1', children: r.actor }),
                  jsx('td', { className: 'px-2 py-1', children: r.action })
                ]
              })
            )
          })
        ]
      })
    })
  })
}

function ProjectDashboard({ data, onOpenPhase }) {
  return jsxs('div', {
    className: 'p-5',
    // two columns when the page is wide enough, one otherwise (inline: the app's CSS may lack these classes)
    style: { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 420px), 1fr))', alignItems: 'start' },
    children: [
      jsx(PhasesPanel, { data, onOpenPhase }),
      jsx(IdentityPanel, { data }),
      jsx(WaitingPanel, { data }),
      jsxs('div', { className: 'flex flex-col gap-3', children: [jsx(DeliverablesPanel, { data }), jsx(FiguresPanel, { data }), jsx(SolutionsPanel, { data })] }),
      jsx(ActivityPanel, { data }),
      jsx(HistoryPanel, { data })
    ]
  })
}

// ---------------------------------------------------------------------------
// « À faire maintenant » : the current step of the project, with its buttons
// ---------------------------------------------------------------------------

export function nextAction(data) {
  const phase = (data?.phases || []).find((p) => p.number === data.current) || null
  const cards = phase?.cards || []
  const card = cards.find((c) => c.status === 'blocked') || cards.find((c) => c.current) ||
    cards.find((c) => c.status === 'ready') || null
  return {
    phase,
    card,
    waiting: card?.status === 'blocked',
    next: phase?.resume?.next || '',
    note: card ? (card.comments || []).slice(-1)[0] || '' : ''
  }
}

function NextActionBanner({ data }) {
  const project = data.project
  const { phase, card, waiting, next, note } = nextAction(data)
  const title = card ? card.title : phase && !phase.board_exists ? 'La phase n\u2019a pas encore commencé' : 'Rien en cours'
  return jsxs('section', {
    className: `mx-5 mt-3 flex flex-col gap-2 rounded-lg border p-3 ${waiting ? 'border-[#f87171]' : 'border-(--ui-stroke-secondary)'}`,
    children: [
      jsxs('div', {
        className: 'flex flex-wrap items-center gap-2',
        children: [
          jsx('span', { className: 'text-xs font-semibold uppercase tracking-wide text-(--ui-text-tertiary)', children: 'À faire maintenant' }),
          waiting && jsx(Badge, { variant: 'outline', className: 'border-[#f87171] text-[10px] text-[#f87171]', children: 'En attente de vous' }),
          phase && jsx('span', { className: 'text-[11px] text-(--ui-text-tertiary)', children: `Phase ${phase.number} · ${phase.name}` })
        ]
      }),
      jsx('div', { className: 'text-sm font-semibold', children: title }),
      (next || note) && jsx('div', { className: 'line-clamp-3 whitespace-pre-line text-xs text-(--ui-text-secondary)', children: next || note }),
      jsxs('div', {
        className: 'flex flex-wrap gap-2 pt-1',
        children: [
          jsx(Button, {
            size: 'sm',
            onClick: () => sendToUqacChat(`/uqac resume ${project.folder}`),
            children: 'Reprendre'
          }),
          project.fiche && jsx(Button, {
            size: 'sm',
            variant: 'outline',
            title: project.fiche,
            onClick: () => openInWindows(project, 'fiche'),
            children: 'Ouvrir la fiche'
          }),
          project.dossier && jsx(Button, {
            size: 'sm',
            variant: 'outline',
            title: project.dossier,
            onClick: () => openInWindows(project, 'dossier'),
            children: "Ouvrir le dossier d'opportunité"
          }),
          project.affaires && jsx(Button, {
            size: 'sm',
            variant: 'outline',
            title: project.affaires,
            onClick: () => openInWindows(project, 'affaires'),
            children: "Ouvrir le dossier d'affaires"
          }),
          jsx(Button, {
            size: 'sm',
            variant: 'outline',
            title: project.folder,
            onClick: () => openInWindows(project, 'folder'),
            children: 'Ouvrir le dossier'
          })
        ]
      })
    ]
  })
}

// ---------------------------------------------------------------------------
// « Supprimer » : delete a project everywhere in this Hermes
// ---------------------------------------------------------------------------

function DeletePlan({ plan }) {
  if (!plan) return jsx('div', { className: 'flex justify-center p-4', children: jsx(GlyphSpinner, {}) })
  const rows = [
    ['Dossier', plan.folder_deletable ? `${plan.folder} (${plan.files} fichier${plan.files > 1 ? 's' : ''})` : `${plan.folder} — conservé`],
    ['Tableaux kanban', plan.boards.length ? plan.boards.join(', ') : 'aucun'],
    ['Projet Hermes', plan.entries.length ? plan.entries.map((e) => `agent ${e.agent}`).join(', ') : 'aucun'],
    ['Conversations', plan.chats.length
      ? plan.chats.map((c) => `${c.title || 'Sans titre'} (${c.messages} messages, agent ${c.agent})`).join(' · ')
      : 'aucune']
  ]
  return jsx('div', {
    className: 'flex flex-col gap-1.5 rounded-md border border-(--ui-stroke-secondary) px-3 py-2 text-xs',
    children: rows.map(([label, value]) =>
      jsxs('div', {
        key: label,
        className: 'flex gap-2',
        children: [
          jsx('span', { className: 'w-28 shrink-0 text-(--ui-text-tertiary)', children: label }),
          jsx('span', { className: 'min-w-0 flex-1 break-words', children: value })
        ]
      })
    )
  })
}

function DeleteProjectButton({ project, onDeleted }) {
  const [open, setOpen] = useState(false)
  const { data: plan, error } = useQuery({
    queryKey: [ID, 'delete-plan', project.id],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/delete-plan`),
    enabled: open,
    staleTime: 0
  })
  async function confirm() {
    const res = await backendFetch(`/workspace/${encodeURIComponent(project.id)}/delete`, {
      method: 'POST',
      body: { confirm: plan?.name || project.name },
      timeoutMs: 180000
    })
    onDeleted(res?.report || [])
    queryClient.invalidateQueries({ queryKey: [ID] })
    if (res && !res.ok) throw new Error('Suppression incomplète : voir le rapport sur la page.')
  }
  return jsxs('div', {
    children: [
      jsx(Button, {
        size: 'sm',
        variant: 'ghost',
        className: 'text-destructive',
        onClick: () => setOpen(true),
        children: 'Supprimer'
      }),
      jsx(ConfirmDialog, {
        open,
        onClose: () => setOpen(false),
        onConfirm: confirm,
        destructive: true,
        title: `Supprimer « ${project.name || project.slug} » ?`,
        description: 'Tout ce que Hermes garde de ce projet sera supprimé, sans retour possible :',
        confirmLabel: 'Supprimer définitivement',
        busyLabel: 'Suppression…',
        cancelLabel: 'Annuler',
        children: error
          ? jsx('div', { className: 'text-xs text-destructive', children: String(error.message || error) })
          : jsx(DeletePlan, { plan })
      })
    ]
  })
}

function DeleteReport({ lines, onClose }) {
  if (!lines?.length) return null
  return jsxs('div', {
    className: 'mx-5 mt-3 flex flex-col gap-1 rounded-lg border border-(--ui-stroke-secondary) p-3 text-xs',
    children: [
      jsxs('div', {
        className: 'flex items-center justify-between',
        children: [
          jsx('span', { className: 'font-semibold', children: 'Projet supprimé' }),
          jsx(Button, { size: 'sm', variant: 'ghost', onClick: onClose, children: 'Fermer' })
        ]
      }),
      ...lines.map((line, i) => jsx('div', { key: i, className: line.startsWith('✗') ? 'text-destructive' : '', children: line }))
    ]
  })
}

// ---------------------------------------------------------------------------
// Project with its phase tabs
// ---------------------------------------------------------------------------

function ProjectPhases({ project, onDeleted }) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [ID, 'phases', project.id],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/phases`),
    refetchInterval: 15000
  })
  const [tab, setTab] = useState(null)
  useEffect(() => {
    if (data?.phases && tab === null) setTab(DASHBOARD)
  }, [data, tab])

  if (isLoading) return jsx('div', { className: 'flex justify-center p-8', children: jsx(GlyphSpinner, {}) })
  if (error || !data?.phases) {
    return jsx(ErrorState, { title: 'Phases indisponibles', description: String(error?.message || ''), onRetry: () => refetch() })
  }
  const onDashboard = tab === DASHBOARD || tab === null
  const phase = data.phases.find((p) => String(p.number) === tab) || data.phases[0]
  return jsxs('div', {
    className: 'flex min-h-0 flex-1 flex-col',
    children: [
      jsxs('div', {
        className: 'flex shrink-0 items-center justify-between gap-2 border-b border-(--ui-stroke-secondary) px-5 py-2',
        children: [jsx(Tabs, {
          value: onDashboard ? DASHBOARD : String(phase.number),
          onValueChange: setTab,
          children: jsx(TabsList, {
            className: 'h-8 flex-wrap',
            children: [
              jsx(TabsTrigger, { key: DASHBOARD, value: DASHBOARD, className: 'h-7 px-2.5 text-xs', children: 'Tableau de bord' }),
              ...data.phases.map((p) =>
                jsx(TabsTrigger, {
                  key: p.number,
                  value: String(p.number),
                  className: 'h-7 px-2.5 text-xs',
                  children: `${STATUS_MARK[p.status]} ${p.number} · ${p.name}`
                })
              )
            ]
          })
        }), jsx(DeleteProjectButton, { project: { ...project, name: data.project?.name || project.name }, onDeleted })]
      }),
      jsx(NextActionBanner, { data }),
      jsx(ScrollArea, {
        className: 'min-h-0 flex-1',
        children: onDashboard
          ? jsx(ProjectDashboard, { data, onOpenPhase: setTab })
          : jsx('div', {
              className: 'flex flex-col gap-3 p-5',
              children: PHASE_SECTIONS.map((Section, i) => jsx(Section, { key: i, phase, project: data.project }))
            })
      })
    ]
  })
}

function UqacPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [ID, 'projects'],
    queryFn: () => backendFetch('/projects'),
    refetchInterval: 30000
  })
  const [selected, setSelected] = useState(null)
  const [report, setReport] = useState(null)
  const projects = data?.projects || []
  const project = projects.find((p) => p.id === selected) || projects[0]

  return jsxs('div', {
    className: 'flex h-full min-h-0 flex-col',
    children: [
      jsxs('div', {
        className: 'flex shrink-0 flex-wrap items-center gap-2 border-b border-(--ui-stroke-secondary) px-5 py-3',
        children: [
          jsx('h2', { className: 'mr-2 text-base font-semibold', children: 'UQAC Projets' }),
          jsx(Button, {
            size: 'sm',
            variant: 'outline',
            onClick: () => sendToUqacChat('/uqac newProject'),
            children: '+ Nouveau projet'
          }),
          ...projects.map((p) =>
            jsx(Button, {
              key: p.id,
              size: 'sm',
              variant: project && p.id === project.id ? 'secondary' : 'ghost',
              onClick: () => setSelected(p.id),
              children: p.name || p.slug
            })
          )
        ]
      }),
      jsx(DeleteReport, { lines: report, onClose: () => setReport(null) }),
      isLoading
        ? jsx('div', { className: 'flex justify-center p-8', children: jsx(GlyphSpinner, {}) })
        : error
          ? jsx(ErrorState, { title: 'Projets indisponibles', description: String(error?.message || ''), onRetry: () => refetch() })
          : !project
            ? jsx(EmptyState, {
                title: 'Aucun projet UQAC',
                description: 'Bouton « + Nouveau projet » en haut, ou /uqac newProject dans une conversation avec l\u2019agent uqac.'
              })
            : jsx(ProjectPhases, {
                key: project.id,
                project,
                onDeleted: (lines) => {
                  setReport(lines)
                  setSelected(null)
                }
              })
    ]
  })
}

// ---------------------------------------------------------------------------
// Plugin Registration
// ---------------------------------------------------------------------------

export default {
  id: ID,
  name: 'UQAC Projets',
  description: 'Projets UQAC : un tableau de bord, puis un onglet par phase LGGRI, avec son statut et son tableau kanban.',
  register(ctx) {
    pluginCtx = ctx
    ctx.registerMany([
      { id: 'page', area: ROUTES_AREA, data: { path: ROUTE }, render: () => jsx(UqacPage, {}) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, order: 45, data: { path: ROUTE, label: 'UQAC Projets', codicon: 'checklist' } }
    ])
    ctx.onDispose(() => {
      pluginCtx = null
      queryClient.invalidateQueries({ queryKey: [ID] })
    })
  }
}
