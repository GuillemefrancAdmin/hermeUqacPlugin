/**
 * UQAC Projets — Hermes Desktop page of the uqac-project-management plugin (it replaces Projects Hub for UQAC projects).
 *
 * Sidebar « UQAC Projets » (/uqac-projets): the UQAC projects (AGENTS.md « Type : UQAC »). A project opens on one tab per
 * LGGRI phase (Fiche d'initiative … Clôture et bilan). Each tab shows the phase's status (done, current,
 * upcoming), for the current phase where the user stopped (the agent's resume note), and the cards of its kanban board.
 *
 * To show more in a phase tab, add a component to PHASE_SECTIONS: it receives { phase, project }.
 * Data: GET /projects and GET /workspace/{id}/phases (dashboard/plugin_api.py).
 * « Supprimer » (each project): GET /workspace/{id}/delete-plan, then POST /workspace/{id}/delete removes the project's
 * kanban boards, its entry in each agent's projects, the chats about it only, and its folder.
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

const STATUS_LABEL = { done: 'Terminée', current: 'En cours', upcoming: 'À venir' }
const STATUS_MARK = { done: '✓', current: '●', upcoming: '○' }
// The cards are the process's steps, chained: one current step (ready), or waiting for the user (blocked).
const CARD_LABEL = { done: 'Terminée', ready: 'Étape courante', todo: 'À venir', blocked: 'En attente de vous', running: 'En cours',
  scheduled: 'Planifié', triage: 'À trier', archived: 'Archivé' }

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

function CardsSection({ phase }) {
  const cards = phase.cards || []
  const done = cards.filter((c) => c.status === 'done').length
  return jsxs('section', {
    className: 'flex flex-col gap-2 rounded-lg border border-(--ui-stroke-secondary) p-4',
    children: [
      jsxs('div', {
        className: 'flex items-center justify-between',
        children: [
          jsx('h3', { className: 'text-sm font-semibold', children: 'Étapes (tableau kanban)' }),
          phase.board_exists && jsx(Badge, { variant: 'outline', className: 'text-[10px]', children: `${done} / ${cards.length}` })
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
            className: 'flex flex-col gap-1.5',
            children: cards.map((c, i) =>
              jsxs('div', {
                key: c.id,
                className: `flex flex-col gap-1 rounded-lg border px-3 py-2 text-xs ${c.current ? 'border-(--ui-stroke-primary) bg-(--ui-surface-secondary)' : 'border-(--ui-stroke-secondary)'}`,
                children: [
                  jsxs('div', {
                    className: 'flex items-center justify-between gap-2',
                    children: [
                      jsx('span', {
                        className: c.status === 'done' ? 'min-w-0 flex-1 truncate text-(--ui-text-tertiary) line-through'
                          : c.current ? 'min-w-0 flex-1 truncate font-semibold' : 'min-w-0 flex-1 truncate font-medium',
                        children: `${i + 1}. ${c.current ? '▶ ' : ''}${c.title}`
                      }),
                      jsx(Badge, { variant: c.current ? 'secondary' : 'outline', className: 'text-[10px]', children: CARD_LABEL[c.status] || c.status })
                    ]
                  }),
                  c.current && (c.comments || []).length > 0 && jsx('div', {
                    className: 'whitespace-pre-line text-[11px] text-(--ui-text-tertiary)',
                    children: c.comments[c.comments.length - 1]
                  })
                ]
              })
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
        children: 'Pour continuer : tapez /uqac resume dans un clavardage avec l\u2019agent uqac.'
      })
    ]
  })
}

const PHASE_SECTIONS = [StatusSection, ResumeSection, CardsSection]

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
    if (data?.phases && tab === null) setTab(String(data.current || 1))
  }, [data, tab])

  if (isLoading) return jsx('div', { className: 'flex justify-center p-8', children: jsx(GlyphSpinner, {}) })
  if (error || !data?.phases) {
    return jsx(ErrorState, { title: 'Phases indisponibles', description: String(error?.message || ''), onRetry: () => refetch() })
  }
  const phase = data.phases.find((p) => String(p.number) === tab) || data.phases[0]
  return jsxs('div', {
    className: 'flex min-h-0 flex-1 flex-col',
    children: [
      jsxs('div', {
        className: 'flex shrink-0 items-center justify-between gap-2 border-b border-(--ui-stroke-secondary) px-5 py-2',
        children: [jsx(Tabs, {
          value: String(phase.number),
          onValueChange: setTab,
          children: jsx(TabsList, {
            className: 'h-8 flex-wrap',
            children: data.phases.map((p) =>
              jsx(TabsTrigger, {
                key: p.number,
                value: String(p.number),
                className: 'h-7 px-2.5 text-xs',
                children: `${STATUS_MARK[p.status]} ${p.number} · ${p.name}`
              })
            )
          })
        }), jsx(DeleteProjectButton, { project: { ...project, name: data.project?.name || project.name }, onDeleted })]
      }),
      jsx(ScrollArea, {
        className: 'min-h-0 flex-1',
        children: jsx('div', {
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
                description: 'Tapez /uqac newProject dans une conversation avec l\u2019agent uqac.'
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
  description: 'Projets UQAC : un onglet par phase LGGRI, avec son statut et son tableau kanban.',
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
