/**
 * UQAC Projets — Hermes Desktop page of the uqac-project-management plugin (it replaces Projects Hub for UQAC projects).
 *
 * Sidebar « UQAC Projets » (/uqac-projets): the UQAC projects (AGENTS.md « Type : UQAC »). A project opens on one tab per
 * LGGRI phase (Fiche d'initiative … Clôture et bilan). Each tab shows the phase's status (done, current,
 * upcoming) and the cards of its kanban board.
 *
 * To show more in a phase tab, add a component to PHASE_SECTIONS: it receives { phase, project }.
 * Data: GET /projects and GET /workspace/{id}/phases (dashboard/plugin_api.py).
 *
 * Plain ESM, uncompiled — uses jsx()/jsxs() from react/jsx-runtime.
 */

import {
  Badge,
  Button,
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

const ID = 'uqac'
const ROUTE = '/uqac-projets'
let pluginCtx = null

async function backendFetch(path) {
  if (!pluginCtx?.rest) return null
  const res = await pluginCtx.rest(path, { timeoutMs: 12000 })
  if (res?.error) throw new Error(res.error.message || String(res.error))
  return res
}

const STATUS_LABEL = { done: 'Terminée', current: 'En cours', upcoming: 'À venir' }
const STATUS_MARK = { done: '✓', current: '●', upcoming: '○' }
const CARD_LABEL = { done: 'Terminé', ready: 'À faire', todo: 'À faire', blocked: 'Bloqué', running: 'En cours',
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
          jsx('h3', { className: 'text-sm font-semibold', children: 'Tableau kanban' }),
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
            children: cards.map((c) =>
              jsxs('div', {
                key: c.id,
                className: 'flex items-center justify-between gap-2 rounded-lg border border-(--ui-stroke-secondary) px-3 py-2 text-xs',
                children: [
                  jsx('span', {
                    className: c.status === 'done' ? 'min-w-0 flex-1 truncate text-(--ui-text-tertiary) line-through' : 'min-w-0 flex-1 truncate font-medium',
                    children: c.title
                  }),
                  jsx(Badge, { variant: c.status === 'done' ? 'secondary' : 'outline', className: 'text-[10px]', children: CARD_LABEL[c.status] || c.status })
                ]
              })
            )
          })
    ]
  })
}

const PHASE_SECTIONS = [StatusSection, CardsSection]

// ---------------------------------------------------------------------------
// Project with its phase tabs
// ---------------------------------------------------------------------------

function ProjectPhases({ project }) {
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
      jsx('div', {
        className: 'shrink-0 border-b border-(--ui-stroke-secondary) px-5 py-2',
        children: jsx(Tabs, {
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
        })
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
      isLoading
        ? jsx('div', { className: 'flex justify-center p-8', children: jsx(GlyphSpinner, {}) })
        : error
          ? jsx(ErrorState, { title: 'Projets indisponibles', description: String(error?.message || ''), onRetry: () => refetch() })
          : !project
            ? jsx(EmptyState, {
                title: 'Aucun projet UQAC',
                description: 'Tapez /uqac newProject dans une conversation avec l\u2019agent uqac.'
              })
            : jsx(ProjectPhases, { key: project.id, project })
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
