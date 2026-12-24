/**
 * UQAC Projets — Hermes Desktop page of the uqac-project-management plugin (it replaces Projects Hub for UQAC projects).
 *
 * Sidebar « UQAC Projets » (/uqac-projets), three views in one route (page state, kept in sessionStorage):
 *  - Home: one card per UQAC project (AGENTS.md « Type : UQAC ») with its current phase, a mini phase stepper, the
 *    steps done, « En attente de vous », the last activity and « Reprendre »; search (name or folder), filter (Tous,
 *    En attente de vous, En cours, Terminés) and sort (Activité récente, Nom, Phase), the last two kept in
 *    localStorage. Data: GET /projects.
 *  - Project: « ← Projets », name, phase badge, « Reprendre », a « ⋯ » menu (Ouvrir le dossier, Ouvrir the latest
 *    deliverable, Recommencer la phase, Supprimer), a phase stepper (0 · Installation, phases 1 to 6), « À faire
 *    maintenant », then the dashboard (key-figure tiles, Avancement, Activité récente, deliverables, figures,
 *    SourceBook, history). Data: GET /workspace/{id}/phases (its « summary », with « timeline »).
 *  - Phase (from the stepper): status, the agent's resume note, the kanban board drawn like Hermes's Kanban page,
 *    « SourceBook de la phase », « Recommencer cette phase à zéro » (each step's audio is in its box of the status). To show more in every phase view, add a
 *    component to PHASE_SECTIONS: it receives { phase, project, data }.
 * Phases after BUILT_PHASES (4 to 6) are marked « En construction »: badge in Avancement, mark in the stepper,
 * banner at the top of their phase view (ConstructionSection).
 * A done step with a spoken summary plays it in the page (« ▶ Écouter »: GET /workspace/{id}/audio, one at a time;
 * over 20 MB or on request it opens in Windows: POST /workspace/{id}/open, what « audio »).
 * « Nouveau projet » / « Reprendre »: open a chat with the uqac agent (host.newChat) and send /uqac newProject or
 * /uqac resume <dossier> in it (host.composer.submit); when the app cannot, the command is copied to the clipboard.
 * « Supprimer »: GET /workspace/{id}/delete-plan, the user types the project's name, then POST /workspace/{id}/delete.
 * Keyboard (outside fields and dialogs): / or Ctrl+K search, Esc back (stops the audio first), 0 dashboard,
 * 1–6 a phase, R resume.
 * Styles: one scoped stylesheet (.uqac-page) built from the app's CSS variables (--ui-*, --portal-*), so both
 * themes work; the app's Tailwind may lack classes used only here.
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
  useQuery
} from '@hermes/plugin-sdk'
import * as sdk from '@hermes/plugin-sdk'
import { useEffect, useRef, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

// The plugin's name: Hermes Desktop reaches the backend (dashboard/plugin_api.py) at /api/plugins/<id>, so it must match.
const ID = 'uqac-project-management'
const ROUTE = '/uqac-projets'
let pluginCtx = null

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** h(type, props, ...children): jsx/jsxs without the noise; falsy children are dropped, arrays flattened. */
function h(type, props, ...children) {
  const { key, ...rest } = props || {}
  const kids = children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false && c !== '')
  if (kids.length === 0) return jsx(type, rest, key)
  if (kids.length === 1) return jsx(type, { ...rest, children: kids[0] }, key)
  return jsxs(type, { ...rest, children: kids }, key)
}

const plural = (n, word, many = `${word}s`) => `${n} ${n > 1 ? many : word}`
const fold = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

function ago(value) {
  if (!value) return ''
  const t = typeof value === 'number' ? value * 1000 : Date.parse(value)
  if (!Number.isFinite(t)) return ''
  const min = Math.round((Date.now() - t) / 60000)
  if (min < 1) return 'à l\u2019instant'
  if (min < 60) return `il y a ${min} min`
  const hours = Math.round(min / 60)
  if (hours < 24) return `il y a ${hours} h`
  const days = Math.round(hours / 24)
  if (days === 1) return 'hier'
  if (days < 7) return `il y a ${days} jours`
  return new Date(t).toLocaleDateString('fr-CA', { day: 'numeric', month: 'short', year: days > 300 ? 'numeric' : undefined })
}

function readStore(storage, key, fallback) {
  try {
    const v = window[storage].getItem(key)
    return v == null ? fallback : JSON.parse(v)
  } catch {
    return fallback
  }
}
function writeStore(storage, key, value) {
  try {
    window[storage].setItem(key, JSON.stringify(value))
  } catch {
    /* private mode: not kept */
  }
}

/** The French message of a backend refusal: the rest helper throws « 404: {"error": {…, "message": …}} ». */
function backendMessage(error) {
  const text = String(error?.message || error || '')
  const start = text.indexOf('{')
  if (start >= 0) {
    try {
      const body = JSON.parse(text.slice(start))
      if (body?.error?.message) return body.error.message
      if (typeof body?.detail === 'string') return body.detail
    } catch {
      /* not JSON: keep the text */
    }
  }
  return text
}

async function backendFetch(path, options = {}) {
  if (!pluginCtx?.rest) return null
  let res
  try {
    res = await pluginCtx.rest(path, { timeoutMs: 12000, ...options })
  } catch (e) {
    throw new Error(backendMessage(e))
  }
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

async function openInWindows(project, what, extra = {}) {
  try {
    await backendFetch(`/workspace/${encodeURIComponent(project.id)}/open`, { method: 'POST', body: { what, ...extra } })
  } catch (e) {
    host.notify?.({ kind: 'error', message: String(e?.message || e) })
  }
}

const resume = (project) => project?.folder && sendToUqacChat(`/uqac resume ${project.folder}`)

// ---------------------------------------------------------------------------
// Styles: one stylesheet, scoped to .uqac-page, from the app's CSS variables (both themes, both shells)
// ---------------------------------------------------------------------------

const CSS = `
.uqac-page{--uqac-done:var(--portal-status-online,var(--ui-green,#2da44e));--uqac-current:var(--portal-text-brand,#3d6bff);
 --uqac-attention:var(--portal-status-attention,var(--ui-status-warning,#d29922));--uqac-danger:var(--portal-text-danger,var(--dt-destructive,#d73a49));
 --uqac-line:var(--ui-stroke-tertiary,rgba(127,127,127,.22));--uqac-line-strong:var(--ui-stroke-secondary,rgba(127,127,127,.45));
 --uqac-ink-wash:color-mix(in srgb,var(--ui-text-primary,#888) 7%,transparent);
 color:var(--ui-text-primary);outline:none;font-size:13px}
.uqac-page *{box-sizing:border-box}
/* Radix ScrollArea lays its content out as a table, which lets a wide kanban widen the whole column */
.uqac-page [data-radix-scroll-area-viewport]>div{display:block!important;min-width:0!important}
.uqac-header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;padding:18px 24px 14px}
.uqac-h1{font-size:20px;font-weight:600;line-height:1.2;margin:0}
.uqac-sub{font-size:12px;color:var(--ui-text-tertiary);margin-top:4px}
.uqac-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:0 24px 14px}
.uqac-body{padding:0 24px 24px;display:flex;flex-direction:column;gap:14px}
.uqac-card{background:var(--ui-bg-card,var(--ui-bg-elevated,transparent));border:1px solid var(--uqac-line);border-radius:var(--portal-radius-card,8px)}
.uqac-grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr))}
.uqac-pcard{display:flex;flex-direction:column;gap:10px;padding:14px;cursor:pointer;text-align:left;transition:border-color .12s ease-out}
.uqac-pcard:hover{border-color:var(--uqac-line-strong)}
.uqac-pcard.is-waiting{border-left:3px solid var(--uqac-attention)}
.uqac-focus:focus-visible,.uqac-pcard:focus-visible,.uqac-step:focus-visible,.uqac-link:focus-visible{outline:2px solid var(--uqac-current);outline-offset:2px}
.uqac-pname{font-size:15px;font-weight:600;line-height:1.25;margin:0;word-break:break-word}
.uqac-row-between{display:flex;align-items:center;justify-content:space-between;gap:8px}
.uqac-tiles{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(min(100%,170px),1fr))}
.uqac-tile{padding:12px 14px;display:flex;flex-direction:column;gap:4px;min-width:0}
.uqac-tile-label{font-size:11px;color:var(--ui-text-tertiary);text-transform:uppercase;letter-spacing:.04em}
.uqac-tile-value{font-size:18px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.25;word-break:break-word}
.uqac-tile-value.is-waiting{color:var(--uqac-attention)}
.uqac-tile-note{font-size:11px;color:var(--ui-text-tertiary);overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.uqac-cols{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));align-items:start}
.uqac-span{grid-column:1/-1}
.uqac-aud-phase{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--ui-text-tertiary);padding:10px 0 2px}
.uqac-aud-row{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-top:1px solid var(--uqac-line)}
.uqac-aud-num{flex:0 0 28px;height:28px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;background:color-mix(in srgb,var(--uqac-done) 16%,transparent);color:var(--uqac-done)}
.uqac-aud-text{font-size:12px;line-height:1.45;color:var(--ui-text-secondary);white-space:pre-line}
.uqac-aud-text.is-short{overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
.uqac-aud-side{flex:0 0 auto;display:flex;flex-direction:column;align-items:flex-end;gap:4px;min-width:150px}
.uqac-section{padding:14px 16px;display:flex;flex-direction:column;gap:10px;min-width:0}
.uqac-section-title{font-size:13px;font-weight:600;margin:0}
.uqac-rows{display:flex;flex-direction:column}
.uqac-rows>*+*{border-top:1px solid var(--uqac-line)}
.uqac-row{display:flex;gap:10px;align-items:flex-start;padding:8px 0;font-size:12px;min-width:0}
.uqac-rows>.uqac-row:first-child{padding-top:0}
.uqac-rows>.uqac-row:last-child{padding-bottom:0}
.uqac-label{width:120px;flex-shrink:0;color:var(--ui-text-tertiary)}
.uqac-grow{flex:1;min-width:0;word-break:break-word}
.uqac-muted{color:var(--ui-text-tertiary)}
.uqac-soft{color:var(--ui-text-secondary)}
.uqac-small{font-size:11px}
.uqac-strong{font-weight:600}
.uqac-chip{display:inline-flex;align-items:center;gap:5px;font-size:11px;line-height:1;padding:3px 7px;border-radius:var(--portal-radius-chip,999px);border:1px solid var(--uqac-line);white-space:nowrap;color:var(--ui-text-secondary)}
.uqac-chip.is-waiting{color:var(--uqac-attention);border-color:color-mix(in srgb,var(--uqac-attention) 45%,transparent)}
.uqac-chip.is-done{color:var(--uqac-done);border-color:color-mix(in srgb,var(--uqac-done) 45%,transparent)}
.uqac-chip.is-current{color:var(--uqac-current);border-color:color-mix(in srgb,var(--uqac-current) 45%,transparent)}
.uqac-dot{width:7px;height:7px;border-radius:50%;display:inline-block;background:currentColor;flex-shrink:0}
.uqac-bar{height:5px;border-radius:999px;background:var(--uqac-line);overflow:hidden;width:100%}
.uqac-bar>span{display:block;height:100%;border-radius:999px;background:var(--uqac-current)}
.uqac-bar.is-done>span{background:var(--uqac-done)}
.uqac-mini{display:flex;align-items:center;gap:3px}
.uqac-mini>span{height:4px;flex:1;border-radius:2px;background:var(--uqac-line)}
.uqac-mini>span.is-done{background:var(--uqac-done)}
.uqac-mini>span.is-current{background:var(--uqac-current)}
.uqac-stepper{display:flex;align-items:center;gap:2px;overflow-x:auto;padding:2px 0}
.uqac-step{display:flex;align-items:center;gap:6px;background:none;border:0;padding:5px 8px;border-radius:6px;color:var(--ui-text-tertiary);font:inherit;font-size:12px;cursor:pointer;white-space:nowrap}
.uqac-step:hover{background:var(--uqac-ink-wash)}
.uqac-step[disabled]{cursor:default;background:none}
.uqac-step.is-selected{background:color-mix(in srgb,var(--uqac-current) 14%,transparent);color:var(--ui-text-primary)}
.uqac-step.is-done{color:var(--ui-text-secondary)}
.uqac-step.is-current{color:var(--ui-text-primary);font-weight:600}
.uqac-step-num{width:20px;height:20px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:600;border:1.5px solid var(--uqac-line-strong);flex-shrink:0}
.uqac-step.is-done .uqac-step-num{background:var(--uqac-done);border-color:var(--uqac-done);color:#fff}
.uqac-step.is-current .uqac-step-num{border-color:var(--uqac-current);color:var(--uqac-current);box-shadow:0 0 0 3px color-mix(in srgb,var(--uqac-current) 18%,transparent)}
.uqac-step-line{flex:1 1 10px;min-width:6px;max-width:40px;height:2px;background:var(--uqac-line)}
.uqac-step-line.is-done{background:var(--uqac-done)}
.uqac-wip{display:inline-flex;align-items:center;justify-content:center;gap:4px;padding:2px 8px;border-radius:5px;font-size:11px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;color:#1f1300;border:1.5px solid #b45309;background:repeating-linear-gradient(135deg,#fbbf24 0 10px,#fcd34d 10px 20px);white-space:nowrap}
.uqac-wip-mini{padding:0 4px;font-size:11px;line-height:16px}
.uqac-wip-banner{display:flex;align-items:flex-start;gap:12px;padding:14px 16px;border-radius:10px;border:2px solid #b45309;color:#1f1300;background:repeating-linear-gradient(135deg,#fde68a 0 18px,#fcd34d 18px 36px)}
.uqac-wip-banner b{font-size:15px}
.uqac-wip-banner .uqac-wip-icon{font-size:26px;line-height:1}
.uqac-view-tab{border:1px solid var(--uqac-line);background:none;border-radius:6px;padding:5px 10px;font:inherit;font-size:12px;color:var(--ui-text-secondary);cursor:pointer;white-space:nowrap}
.uqac-view-tab:hover{background:var(--uqac-ink-wash)}
.uqac-view-tab.is-selected{border-color:var(--uqac-current);color:var(--ui-text-primary);background:color-mix(in srgb,var(--uqac-current) 10%,transparent)}
.uqac-link{background:none;border:0;padding:0;font:inherit;font-size:12px;color:var(--ui-text-secondary);cursor:pointer}
.uqac-link:hover{color:var(--ui-text-primary);text-decoration:underline}
.uqac-menu-wrap{position:relative}
.uqac-menu{position:absolute;right:0;top:calc(100% + 4px);z-index:50;min-width:240px;padding:4px;background:var(--ui-bg-elevated,var(--ui-bg-card,#fff));border:1px solid var(--uqac-line-strong);border-radius:var(--portal-radius-floating,8px);box-shadow:0 8px 24px rgba(0,0,0,.18)}
.uqac-menu-item{display:block;width:100%;text-align:left;background:none;border:0;padding:7px 10px;border-radius:5px;font:inherit;font-size:12px;color:var(--ui-text-primary);cursor:pointer}
.uqac-menu-item:hover,.uqac-menu-item:focus-visible{background:var(--uqac-ink-wash);outline:none}
.uqac-menu-item.is-danger{color:var(--uqac-danger)}
.uqac-menu-sep{height:1px;background:var(--uqac-line);margin:4px 2px}
.uqac-now{display:flex;flex-direction:column;gap:4px;padding:12px 16px}
.uqac-now.is-waiting{border-left:3px solid var(--uqac-attention)}
.uqac-eyebrow{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--ui-text-tertiary)}
.uqac-tl-icon{width:22px;height:22px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;flex-shrink:0;background:var(--uqac-ink-wash);color:var(--ui-text-secondary)}
.uqac-tl-icon.is-step{color:var(--uqac-done)}
.uqac-tl-icon.is-version{color:var(--uqac-current)}
.uqac-skel{border-radius:6px;background:var(--uqac-ink-wash);animation:uqac-pulse 1.4s ease-in-out infinite}
@keyframes uqac-pulse{50%{opacity:.45}}
@media (prefers-reduced-motion:reduce){.uqac-skel{animation:none}.uqac-pcard{transition:none}}
.uqac-audio{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:11px}
.uqac-kcard:hover{background:color-mix(in srgb,var(--ui-bg-elevated) 94%,var(--dt-composer-ring,#60a5fa))}
.uqac-kcard:focus-visible{outline:2px solid var(--dt-composer-ring,#60a5fa);outline-offset:1px}
.uqac-doc h1{font-size:1.35rem;font-weight:700;margin:4px 0 12px}.uqac-doc h2{font-size:1.1rem;font-weight:650;margin:18px 0 8px;padding-bottom:4px;border-bottom:1px solid var(--ui-stroke-tertiary)}.uqac-doc h3{font-size:.95rem;font-weight:600;margin:14px 0 6px}.uqac-md.uqac-doc p{margin:0 0 8px}.uqac-doc table{border-collapse:collapse;margin:0 0 10px}.uqac-doc th,.uqac-doc td{border:1px solid var(--ui-stroke-tertiary);padding:4px 8px;text-align:left;vertical-align:top}.uqac-doc blockquote{border-left:3px solid var(--ui-stroke-secondary);padding-left:10px;color:var(--ui-text-secondary)}.uqac-doc code{font-size:.85em}
.uqac-md p{margin:0 0 6px}.uqac-md ul,.uqac-md ol{margin:0 0 6px;padding-left:18px}.uqac-md ul{list-style:disc}.uqac-md ol{list-style:decimal}
.uqac-audio .uqac-bar{width:70px}
.uqac-input{height:30px;padding:0 10px;border-radius:var(--portal-radius-control,6px);border:1px solid var(--uqac-line-strong);background:transparent;color:var(--ui-text-primary);font:inherit;font-size:12px;min-width:0}
.uqac-kbd{display:inline-block;min-width:18px;padding:1px 5px;border:1px solid var(--uqac-line-strong);border-radius:4px;font-size:10px;text-align:center;font-family:ui-monospace,monospace}
.uqac-table{width:100%;text-align:left;font-size:12px;border-collapse:collapse}
.uqac-table th{font-size:11px;font-weight:500;color:var(--ui-text-tertiary);padding:4px 8px}
.uqac-table td{padding:6px 8px;border-top:1px solid var(--uqac-line);vertical-align:top}
`

function useStyles() {
  useEffect(() => {
    if (document.getElementById('uqac-page-css')) return
    const style = document.createElement('style')
    style.id = 'uqac-page-css'
    style.textContent = CSS
    document.head.appendChild(style)
  }, [])
}

// ---------------------------------------------------------------------------
// SDK components, guarded: a component missing in an older app falls back to a plain one
// ---------------------------------------------------------------------------

function Skel({ height = 14, width = '100%', style }) {
  const S = sdk.Skeleton
  const box = { height, width, borderRadius: 6, ...style }
  return S ? jsx(S, { style: box }) : jsx('div', { className: 'uqac-skel', style: box })
}

function Search({ value, onChange, inputRef }) {
  const S = sdk.SearchField
  if (S) {
    return jsx(S, {
      placeholder: 'Rechercher un projet',
      value,
      onChange,
      inputRef,
      escapeClears: true,
      variant: 'box',
      containerClassName: 'w-72 max-w-full'
    })
  }
  return jsx('input', {
    ref: inputRef,
    className: 'uqac-input',
    style: { width: 288 },
    type: 'search',
    placeholder: 'Rechercher un projet',
    value,
    onChange: (e) => onChange(e.target.value)
  })
}

function Segmented({ options, value, onChange }) {
  const S = sdk.SegmentedControl
  if (S) return jsx(S, { options, value, onChange, sizing: 'content' })
  return h('div', { className: 'flex gap-1' },
    options.map((o) => h('button', {
      key: o.id, type: 'button', className: `uqac-view-tab ${o.id === value ? 'is-selected' : ''}`, onClick: () => onChange(o.id)
    }, o.label)))
}

function SortSelect({ options, value, onChange }) {
  const { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } = sdk
  if (Select && SelectContent && SelectItem && SelectTrigger && SelectValue) {
    return jsx(Select, {
      value,
      onValueChange: onChange,
      children: [
        jsx(SelectTrigger, { key: 't', className: 'h-8 w-48 text-xs', 'aria-label': 'Trier', children: jsx(SelectValue, {}) }),
        jsx(SelectContent, { key: 'c', children: options.map((o) => jsx(SelectItem, { value: o.id, children: o.label }, o.id)) })
      ]
    })
  }
  return h('select', { className: 'uqac-input', value, onChange: (e) => onChange(e.target.value), 'aria-label': 'Trier' },
    options.map((o) => h('option', { key: o.id, value: o.id }, o.label)))
}

function Hint({ label, children }) {
  const T = sdk.Tip
  return T ? jsx(T, { label, children }) : children
}

// ---------------------------------------------------------------------------
// Audio: one recording at a time, played in the page
// ---------------------------------------------------------------------------

const player = { key: null, audio: null, url: null, state: 'idle', progress: 0, listeners: new Set() }
const emit = () => player.listeners.forEach((l) => l())

function stopPlayer() {
  if (player.audio) {
    player.audio.onended = player.audio.ontimeupdate = player.audio.onplay = player.audio.onpause = null
    player.audio.pause()
  }
  if (player.url) URL.revokeObjectURL(player.url)
  Object.assign(player, { key: null, audio: null, url: null, state: 'idle', progress: 0 })
  emit()
}

async function playStep(project, phase, card) {
  const key = `${project.id}:${phase.number}:${card.number}:${card.key}`
  if (player.key === key && player.audio) {
    if (player.audio.paused) await player.audio.play().catch(() => {})
    else player.audio.pause()
    return
  }
  stopPlayer()
  Object.assign(player, { key, state: 'loading' })
  emit()
  const where = { phase: phase.number, number: card.number, card: card.key }
  let res
  try {
    res = await backendFetch(`/workspace/${encodeURIComponent(project.id)}/audio?phase=${where.phase}&number=${where.number}&card=${encodeURIComponent(where.card)}`,
      { timeoutMs: 60000 })
  } catch (e) {
    const message = String(e?.message || e)
    if (player.key === key) stopPlayer()
    if (/trop gros/i.test(message)) return openInWindows(project, 'audio', where)
    host.notify?.({ kind: 'error', message })
    return
  }
  if (player.key !== key || !res?.data) return
  const raw = atob(res.data)
  const bytes = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
  const url = URL.createObjectURL(new Blob([bytes], { type: res.mime || 'audio/mpeg' }))
  const audio = new Audio(url)
  Object.assign(player, { url, audio, where, project })
  audio.ontimeupdate = () => {
    player.progress = audio.duration ? audio.currentTime / audio.duration : 0
    emit()
  }
  audio.onplay = () => { player.state = 'playing'; emit() }
  audio.onpause = () => { if (player.audio === audio && !audio.ended) { player.state = 'paused'; emit() } }
  audio.onended = () => stopPlayer()
  try {
    await audio.play()
  } catch (e) {
    stopPlayer()
    host.notify?.({ kind: 'error', message: `Lecture impossible : ${e?.message || e}` })
  }
}

function usePlayer() {
  const [, tick] = useState(0)
  useEffect(() => {
    const listener = () => tick((n) => n + 1)
    player.listeners.add(listener)
    return () => player.listeners.delete(listener)
  }, [])
  return player
}

function AudioButton({ project, phase, card }) {
  const p = usePlayer()
  const key = `${project.id}:${phase.number}:${card.number}:${card.key}`
  const mine = p.key === key
  const label = !mine ? '▶ Écouter' : p.state === 'loading' ? 'Chargement…' : p.state === 'playing' ? '❚❚ Pause' : '▶ Reprendre'
  return h('div', { className: 'uqac-audio', onClick: (e) => e.stopPropagation() },
    h(Button, {
      size: 'sm',
      variant: mine ? 'secondary' : 'ghost',
      className: 'h-6 px-1.5 text-[11px]',
      title: 'Écouter le résumé de cette étape',
      onClick: () => playStep(project, phase, card),
      children: label
    }),
    mine && p.state !== 'loading' && h('div', { className: 'uqac-bar', role: 'progressbar', 'aria-valuenow': Math.round(p.progress * 100) },
      h('span', { style: { width: `${Math.round(p.progress * 100)}%` } })),
    mine && h('button', {
      type: 'button',
      className: 'uqac-link uqac-small',
      onClick: () => openInWindows(project, 'audio', { phase: phase.number, number: card.number, card: card.key })
    }, 'Ouvrir dans Windows'))
}

// ---------------------------------------------------------------------------
// Small pieces
// ---------------------------------------------------------------------------

const STATUS_LABEL = { done: 'Terminée', current: 'En cours', upcoming: 'À venir' }
const STATUS_CHIP = { done: 'is-done', current: 'is-current', upcoming: '' }

function Chip({ tone = '', dot, children, title }) {
  return h('span', { className: `uqac-chip ${tone}`, title }, dot && h('span', { className: 'uqac-dot' }), children)
}

function Bar({ done, total, finished }) {
  const pct = total ? Math.round((100 * done) / total) : 0
  return h('div', { className: `uqac-bar ${finished ? 'is-done' : ''}`, role: 'progressbar', 'aria-valuenow': pct, 'aria-valuemin': 0, 'aria-valuemax': 100 },
    h('span', { style: { width: `${pct}%` } }))
}

function Section({ title, aside, className = '', children }) {
  return h('section', { className: `uqac-card uqac-section ${className}` },
    h('div', { className: 'uqac-row-between' },
      h('h3', { className: 'uqac-section-title' }, title),
      aside && h('span', { className: 'uqac-muted uqac-small' }, aside)),
    children)
}

function Field({ label, value }) {
  if (!value) return null
  return h('div', { className: 'uqac-row' }, h('span', { className: 'uqac-label' }, label), h('span', { className: 'uqac-grow' }, value))
}

const PHASE_NAMES = ['Fiche d\u2019initiative', 'Dossier d\u2019opportunité', 'Dossier d\u2019affaires', 'Planification', 'Réalisation', 'Clôture et bilan']
/** Phases the uqac agent runs today; the later ones are shown « En construction ». */
const BUILT_PHASES = 3
const underConstruction = (n) => Number(n) > BUILT_PHASES
const WipBadge = () => h('span', { className: 'uqac-wip' }, '\u{1F6A7} En construction')

/** First section of a phase view not built yet: a banner nobody can miss. */
function ConstructionSection({ phase }) {
  if (!underConstruction(phase.number)) return null
  return h('div', { className: 'uqac-wip-banner', role: 'status' },
    h('span', { className: 'uqac-wip-icon', 'aria-hidden': true }, '\u{1F6A7}'),
    h('div', { className: 'flex flex-col gap-1' },
      h('b', {}, `Phase ${phase.number} · ${phase.name} : en construction`),
      h('span', {}, `L\u2019agent uqac ne fait pas encore cette phase. Les phases 1 à ${BUILT_PHASES} sont prêtes ; celle-ci arrivera dans une prochaine version du plugin.`)))
}

/** The mini stepper of a project card: 6 segments, done / current / to come. */
function MiniStepper({ current, done }) {
  return h('div', { className: 'uqac-mini', 'aria-label': `Phase ${current} sur 6` },
    PHASE_NAMES.map((name, i) => h('span', {
      key: i,
      title: `${i + 1} · ${name}`,
      className: i + 1 < current || (done && i + 1 === current) ? 'is-done' : i + 1 === current ? 'is-current' : ''
    })))
}

/** The project's phase stepper: 0 · Installation (done), then the six phases; a phase opens its view. */
function PhaseStepper({ phases, selected, onSelect }) {
  const items = [h('button', {
    key: 's0',
    type: 'button',
    className: `uqac-step is-done ${selected === 'install' ? 'is-selected' : ''}`,
    'aria-current': selected === 'install' ? 'page' : undefined,
    title: 'Versions de Hermes, des agents et des plugins ; mise à jour du plugin UQAC',
    onClick: () => onSelect('install')
  }, h('span', { className: 'uqac-step-num' }, '✓'), '0 · Installation')]
  for (const p of phases) {
    items.push(h('span', { key: `l${p.number}`, className: `uqac-step-line ${p.status !== 'upcoming' ? 'is-done' : ''}` }))
    const c = phaseCounts(p)
    items.push(h('button', {
      key: `s${p.number}`,
      type: 'button',
      className: `uqac-step is-${p.status} ${selected === String(p.number) ? 'is-selected' : ''}`,
      'aria-current': selected === String(p.number) ? 'page' : undefined,
      title: `${underConstruction(p.number) ? 'En construction · ' : ''}${STATUS_LABEL[p.status]} · ${c.done} / ${c.total} étapes${c.waiting ? ` · ${c.waiting} en attente de vous` : ''} (touche ${p.number})`,
      onClick: () => onSelect(String(p.number))
    }, h('span', { className: 'uqac-step-num' }, p.status === 'done' ? '✓' : p.number), p.name, underConstruction(p.number) && h('span', { className: 'uqac-wip uqac-wip-mini', 'aria-label': 'En construction' }, '\u{1F6A7}')))
  }
  return h('nav', { className: 'uqac-stepper', 'aria-label': 'Phases du projet' }, items)
}

function phaseCounts(phase) {
  const cards = phase.cards || []
  return {
    total: phase.board_exists ? cards.length : (phase.planned_cards || []).length,
    done: cards.filter((c) => c.status === 'done').length,
    waiting: cards.filter((c) => c.status === 'blocked').length
  }
}

function MoreMenu({ items, open, setOpen }) {
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const onDown = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', onDown)
    ref.current?.querySelector('.uqac-menu-item')?.focus()
    return () => document.removeEventListener('mousedown', onDown)
  }, [open, setOpen])
  return h('div', {
    className: 'uqac-menu-wrap',
    ref,
    onKeyDown: (e) => {
      if (e.key === 'Escape' && open) {
        e.stopPropagation()
        setOpen(false)
      }
    }
  },
  h(Button, { size: 'sm', variant: 'outline', 'aria-haspopup': 'menu', 'aria-expanded': open, title: 'Plus d\u2019actions', onClick: () => setOpen(!open), children: '⋯' }),
  open && h('div', { className: 'uqac-menu', role: 'menu' },
    items.filter(Boolean).map((it, i) => it === 'sep'
      ? h('div', { key: `sep${i}`, className: 'uqac-menu-sep' })
      : h('button', {
        key: it.label,
        type: 'button',
        role: 'menuitem',
        className: `uqac-menu-item ${it.danger ? 'is-danger' : ''}`,
        title: it.title,
        onClick: () => { setOpen(false); it.onClick() }
      }, it.label))))
}

const SHORTCUTS = [['/ ou Ctrl+K', 'rechercher'], ['Échap', 'revenir aux projets'], ['0', 'tableau de bord'], ['1 à 6', 'ouvrir une phase'], ['R', 'reprendre le projet']]

function ShortcutsHint() {
  const label = SHORTCUTS.map(([k, v]) => `${k} : ${v}`).join(' · ')
  return jsx(Hint, {
    label,
    children: jsx('button', { type: 'button', className: 'uqac-link uqac-small uqac-focus', title: label, 'aria-label': `Raccourcis clavier : ${label}`, children: '⌨ Raccourcis' })
  })
}

// ---------------------------------------------------------------------------
// Phase view: add a section here to show more in every phase
// ---------------------------------------------------------------------------

// « Avancement de la phase »: the phase view's counterpart of the dashboard's « Avancement » (its steps chained,
// each with its documents, questions and answers, summaries and audio).
function PhaseProgressSection({ phase, project }) {
  const c = phaseCounts(phase)
  return h(Section, { title: 'Avancement de la phase', aside: `Dossier : ${phase.folder}/ · ${c.done} / ${c.total} étapes terminées`, className: 'uqac-span' },
    h('div', { className: 'flex flex-wrap items-center gap-2' },
      h(Chip, { tone: STATUS_CHIP[phase.status], dot: true }, STATUS_LABEL[phase.status] || phase.status),
      h('span', { className: 'uqac-soft uqac-small' }, phase.board_exists ? `${c.done} / ${c.total} étapes terminées` : `${plural(c.total, 'étape prévue', 'étapes prévues')}`),
      c.waiting > 0 && h(Chip, { tone: 'is-waiting', dot: true }, `${c.waiting} en attente de vous`)),
    phase.board_exists && h(Bar, { done: c.done, total: c.total, finished: phase.status === 'done' }),
    h(StepFlow, { phase, project }))
}

// Open Hermes's SourceBook page on one notebook. SourceBook opens the notebook it last saved in its plugin storage
// (« activeNotebook::<connection>::<profile> », desktop-src/SourceBookWorkspace.jsx), so the page saves the id there
// first; a notebook SourceBook does not list in this profile falls back to its own choice.
function openNotebook(nbId) {
  if (nbId) {
    const profile = host.state?.profile?.get?.() || 'default'
    const connection = host.state?.connectionId?.get?.() || 'local'
    try {
      window.localStorage.setItem(`hermes.plugin.sourcebook.activeNotebook::${connection}::${profile}`, JSON.stringify(nbId))
    } catch { /* storage unavailable: SourceBook opens on its own choice */ }
  }
  host.navigate?.('/sourcebook')
}

function NotebookLink({ nb, children }) {
  return h('button', {
    type: 'button',
    className: 'uqac-link uqac-focus',
    title: `Ouvrir le notebook « ${nb.title || nb.id} » dans SourceBook`,
    style: { textAlign: 'left' },
    onClick: () => openNotebook(nb.id)
  }, children || `\u{1F4DA} ${nb.title || nb.id}${nb.sources != null ? ` · ${plural(nb.sources, 'source')}` : ''}`)
}

// « SourceBook de la phase », its own card: the phase's notebook (its documents, questions and answers, deliverable
// and web references), opened in SourceBook on a click, and its web references file (shown in Hermes when clicked).
function PhaseSourceBookSection({ phase, project }) {
  const nb = phase.notebook
  const refs = phase.web_refs
  const later = Number(phase.number) === 1 ? 'créé quand la première étape est acceptée' : 'créé au départ de la phase'
  return h(Section, { title: 'SourceBook de la phase', aside: nb?.sources != null ? plural(nb.sources, 'source') : '' },
    h('div', { className: 'uqac-rows' },
      h(Field, { label: 'Notebook', value: nb ? h(NotebookLink, { nb, children: `\u{1F4DA} ${nb.title || nb.id}` }) : `pas encore de notebook (${later})` }),
      h(Field, { label: 'Contenu', value: 'Les documents de la phase (userfileinput/, userreference/), son livrable et chaque page web consultée ; mis à jour après chaque étape acceptée.' }),
      h(Field, {
        label: 'Références web',
        value: refs
          ? h('button', {
            type: 'button',
            className: 'uqac-link uqac-focus',
            title: `Ouvrir ${refs.path}`,
            onClick: () => openDocument(project, { name: refs.name, path: refs.path })
          }, `\u{1F310} ${plural(refs.count, 'page')} · ${refs.name}`)
          : 'aucune page web inscrite pour l\u2019instant'
      })),
    nb && h('div', {},
      h(Button, { size: 'sm', variant: 'outline', onClick: () => openNotebook(nb.id), children: 'Ouvrir dans SourceBook' })))
}

// The phase's steps chained like the phases in « Avancement », each box coloured by the step's state; under each, the
// documents it works from (« inputs » in agents/phases.yaml), its questions-and-answers files (« questions »), a click
// opening them on this computer, and its spoken summary.
const STEP_TONE = { done: 'done', ready: 'current', running: 'current', review: 'current', blocked: 'waiting' }
const STEP_LABEL = { done: 'Terminée', ready: 'Étape courante', running: 'En cours', review: 'En revue', blocked: 'En attente de vous' }

function StepFlow({ phase, project }) {
  const steps = phase.board_exists
    ? (phase.cards || []).map((c) => ({ key: c.id, title: c.title, status: c.status, card: c }))
    : (phase.planned_cards || []).map((t, i) => ({ key: `p${i}`, title: t, status: 'todo' }))
  if (!steps.length) return null
  const items = []
  steps.forEach((s, i) => {
    const tone = STEP_TONE[s.status] || 'upcoming'
    const [name, ...rest] = String(s.title || '').split(' : ')
    if (i) items.push(h('div', { key: `a${i}`, style: { flex: '0 0 18px', height: 58, display: 'flex', alignItems: 'center', justifyContent: 'center' }, className: 'uqac-muted' }, '\u2192'))
    items.push(h('div', { key: s.key, style: { flex: '1 1 0', minWidth: 110, display: 'flex', flexDirection: 'column' } },
      h(FlowBox, { number: i + 1, name, status: tone, strong: tone === 'current' || tone === 'waiting', tip: s.title }),
      h('div', { className: 'flex flex-col gap-1 pt-2 text-[11px] leading-snug' },
        h('span', { style: { color: FLOW_TONE[tone].stroke, fontWeight: 600 } }, STEP_LABEL[s.status] || 'À venir'),
        rest.length > 0 && h('span', { className: 'uqac-soft line-clamp-3' }, rest.join(' : ')),
        s.card && project && h(StepFiles, { phase, project, card: s.card }))))
  })
  return h('div', { style: { display: 'flex', alignItems: 'flex-start', overflowX: 'auto', paddingTop: 8, paddingBottom: 4 } }, items)
}

// A Markdown document of the project is shown in Hermes, rendered (DocumentDialog, GET /workspace/{id}/document);
// any other file opens on this computer (POST /workspace/{id}/open, what « file »).
const isMarkdown = (name) => /\.(md|markdown|txt)$/i.test(String(name || ''))
const docViewer = { doc: null, listeners: new Set() }

function openDocument(project, file) {
  if (file.folder || !isMarkdown(file.name)) return openInWindows(project, 'file', { path: file.path })
  docViewer.doc = { project, path: file.path, name: file.name }
  docViewer.listeners.forEach((l) => l())
}

function closeDocument() {
  docViewer.doc = null
  docViewer.listeners.forEach((l) => l())
}

function DocumentHost() {
  const [, tick] = useState(0)
  useEffect(() => {
    const listener = () => tick((n) => n + 1)
    docViewer.listeners.add(listener)
    return () => { docViewer.listeners.delete(listener) }
  }, [])
  return docViewer.doc ? h(DocumentDialog, { key: docViewer.doc.path, ...docViewer.doc }) : null
}

function DocumentDialog({ project, path, name }) {
  const { Dialog, DialogContent, DialogTitle, Codicon, Loader } = sdk
  const { data, error } = useQuery({
    queryKey: [ID, 'document', project.id, path],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/document?path=${encodeURIComponent(path)}`),
    refetchInterval: 15000
  })
  if (!Dialog) {
    openInWindows(project, 'file', { path })
    closeDocument()
    return null
  }
  const S = sdk.Streamdown
  const body = error
    ? jsx(ErrorState, { title: backendMessage(error) })
    : !data
      ? h('div', { className: 'grid h-32 place-items-center' }, Loader ? jsx(Loader, { type: 'lemniscate-bloom' }) : h(GlyphSpinner, {}))
      : S
        ? h('article', { className: 'uqac-md uqac-doc text-sm leading-relaxed' }, jsx(S, { children: data.text }))
        : h('pre', { className: 'whitespace-pre-wrap text-sm leading-relaxed' }, data.text)
  return jsx(Dialog, {
    open: true,
    onOpenChange: (open) => { if (!open) closeDocument() },
    children: jsx(DialogContent, {
      'aria-describedby': undefined,
      showCloseButton: false,
      className: 'w-[min(62rem,94vw)] max-w-none',
      bodyClassName: 'flex max-h-[min(86vh,60rem)] flex-col gap-0 overflow-hidden p-0',
      children: [
        h('header', { key: 'h', className: 'flex items-center gap-2 border-b border-(--ui-stroke-tertiary) px-5 pt-4 pb-3' },
          h('div', { className: 'flex min-w-0 flex-col gap-0.5' },
            jsx(DialogTitle, { className: 'truncate leading-snug', children: name }),
            h('span', { className: 'uqac-muted uqac-small truncate' }, `${path}${data?.when ? ` · modifié ${ago(data.when)}` : ''}`)),
          h('div', { className: 'ml-auto flex shrink-0 items-center gap-1' },
            h(Button, { size: 'sm', variant: 'ghost', title: 'Ouvrir ce fichier dans son programme, sur cet ordinateur', onClick: () => openInWindows(project, 'file', { path }), children: 'Ouvrir dans Windows' }),
            h(Button, { size: 'icon-xs', variant: 'ghost', 'aria-label': 'Fermer', onClick: closeDocument, children: Codicon ? jsx(Codicon, { name: 'close' }) : '×' }))),
        h('div', { key: 'b', className: 'min-h-0 flex-1 overflow-y-auto px-6 py-4' }, body)
      ]
    })
  })
}

function StepFiles({ phase, project, card }) {
  const inputs = card.inputs || []
  const questions = card.questions || []
  const summary = card.summary_file ? [card.summary_file] : []
  if (!inputs.length && !questions.length && !summary.length && !card.audio) return null
  const files = (label, list, icon) => list.length > 0 && h('div', { className: 'flex flex-col gap-0.5' },
    h('span', { className: 'uqac-muted' }, label),
    list.map((f) => h('button', {
      key: f.path,
      type: 'button',
      className: 'uqac-link uqac-focus',
      title: `Ouvrir ${f.path}`,
      style: { textAlign: 'left', wordBreak: 'break-word' },
      onClick: () => openDocument(project, f)
    }, `${f.folder ? '\u{1F4C1}' : icon} ${f.name}`)))
  return h('div', { className: 'flex flex-col gap-1 pt-1' },
    files('Documents', inputs, '\u{1F4C4}'),
    files('Questions et réponses', questions, '\u{1F4AC}'),
    files('Résumé de l\u2019étape', summary, '\u{1F4DD}'),
    card.audio && h('div', { className: 'flex flex-col gap-0.5' },
      h('span', { className: 'uqac-muted', title: card.audio_file || '' }, `Audio${card.audio_file ? ` · ${card.audio_file}` : ''}`),
      h(AudioButton, { project, phase, card })))
}

// The board as Hermes's Kanban page draws it: one column per status, in Hermes's order, with its colours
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

// The cards work as on Hermes's Kanban page: a click opens the card (CardDialog), a card is dragged to another
// column to change its status, a locked column (running, review, scheduled: Hermes's own) refuses the drop.
// Every change goes through this plugin's routes to Hermes's own kanban routes (dashboard/plugin_api.py), so
// Hermes applies its rules (a step whose previous step is not done cannot become ready, for example).
const LOCKED = new Set(['running', 'review', 'scheduled'])
const LOCKED_WHY = {
  running: '« En cours » : seul un agent qui travaille sur la carte la met là.',
  review: '« En revue » : la carte y va quand un agent demande une revue.',
  scheduled: '« Planifiée » : la carte y va par une planification.'
}
const columnOf = (name) => COLUMNS.find((c) => c.name === name) || { name, label: name, tone: 'var(--ui-text-tertiary)' }

function refreshProject(project) {
  queryClient.invalidateQueries({ queryKey: [ID, 'phases', project.id] })
  queryClient.invalidateQueries({ queryKey: [ID, 'card', project.id] })
}

async function cardRequest(project, path, body) {
  try {
    const res = await backendFetch(`/workspace/${encodeURIComponent(project.id)}/card${path}`, { method: 'POST', body })
    refreshProject(project)
    return res
  } catch (e) {
    host.notify?.({ kind: 'error', message: backendMessage(e) })
    refreshProject(project)
    return null
  }
}

function moveCard(project, phase, task, status) {
  if (LOCKED.has(status)) {
    host.notify?.({ kind: 'info', message: LOCKED_WHY[status] })
    return Promise.resolve(null)
  }
  return cardRequest(project, '', { phase: phase.number, task, status })
}

function BoardCard({ card, number, tone, phase, project, onOpen }) {
  const [dragging, setDragging] = useState(false)
  const note = card.current ? (card.comments || []).slice(-1)[0] : card.status === 'done' ? card.result : ''
  return h('div', {
    role: 'button',
    tabIndex: 0,
    draggable: true,
    className: `uqac-kcard flex cursor-grab flex-col gap-1.5 rounded-md border border-l-2 bg-(--ui-bg-elevated) p-2.5 text-xs transition-colors active:cursor-grabbing ${card.current ? 'border-(--dt-composer-ring)' : 'border-(--ui-stroke-tertiary)'} ${dragging ? 'opacity-40' : ''}`,
    style: { borderLeftColor: tone },
    title: `${card.title} — cliquer pour ouvrir, glisser vers une autre colonne pour changer son statut`,
    onClick: () => onOpen(card.id),
    onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(card.id) } },
    onDragStart: (e) => {
      e.dataTransfer.setData('text/plain', card.id)
      e.dataTransfer.effectAllowed = 'move'
      setDragging(true)
    },
    onDragEnd: () => setDragging(false)
  },
  h('div', { className: 'flex items-start gap-1.5' },
    h('span', { className: 'shrink-0 tabular-nums text-(--ui-text-tertiary)' }, `${number}.`),
    h('span', { className: card.status === 'done' ? 'min-w-0 flex-1 text-(--ui-text-tertiary)' : card.current ? 'min-w-0 flex-1 font-semibold' : 'min-w-0 flex-1 font-medium' }, card.title)),
  note && h('div', { className: 'line-clamp-3 whitespace-pre-line text-[11px] text-(--ui-text-tertiary)' }, note),
  card.status === 'done' && card.completed_at && h('div', { className: 'text-[10px] text-(--ui-text-quaternary)' }, `Terminée ${ago(card.completed_at)}`))
}

function BoardColumn({ column, cards, numbers, phase, project, onOpen }) {
  const [over, setOver] = useState(false)
  const locked = LOCKED.has(column.name)
  return h('div', {
    className: `flex w-56 shrink-0 flex-col gap-2 rounded-lg p-2 transition-colors ${over ? 'bg-(--ui-bg-quinary)' : 'bg-[color-mix(in_srgb,var(--ui-bg-quinary)_50%,transparent)]'}`,
    onDragOver: (e) => {
      if (locked) { e.dataTransfer.dropEffect = 'none'; return }  // no preventDefault: the drop never fires
      e.preventDefault()
      e.dataTransfer.dropEffect = 'move'
      setOver(true)
    },
    onDragLeave: () => setOver(false),
    onDrop: (e) => {
      e.preventDefault()
      setOver(false)
      const id = e.dataTransfer.getData('text/plain')
      if (id) moveCard(project, phase, id, column.name)
    }
  },
  h('header', { className: 'flex h-5 items-center gap-1.5 px-1', title: locked ? LOCKED_WHY[column.name] : undefined },
    h('span', { className: 'size-1.5 rounded-full', style: { backgroundColor: column.tone } }),
    h('span', { className: 'truncate text-[0.6875rem] font-medium uppercase tracking-wide text-(--ui-text-tertiary)' }, column.label),
    h('span', { className: 'text-[0.625rem] tabular-nums text-(--ui-text-quaternary)' }, String(cards.length))),
  cards.map((c) => h(BoardCard, { key: c.id, card: c, number: numbers.get(c.id), tone: column.tone, phase, project, onOpen })),
  cards.length === 0 && h('div', { className: 'px-1 py-2 text-center text-[11px] text-(--ui-text-quaternary)' }, '—'))
}

// --- The card window, as Hermes's Kanban drawer: status menu, ⋯ actions, description, result, comments, activity --

const EVENT_LABEL = {
  created: 'Carte créée', status: 'Statut changé', completed: 'Terminée', commented: 'Commentaire', edited: 'Modifiée',
  blocked: 'En attente', unblocked: 'Reprise', archived: 'Archivée', unarchived: 'Désarchivée', reopened: 'Rouverte',
  promoted: 'Devenue l\u2019étape courante', claimed: 'Prise par un agent', assigned: 'Assignée', linked: 'Liée',
  unlinked: 'Lien retiré', invalidated: 'Remise à faire'
}

function Markdown({ text }) {
  if (!text) return null
  const S = sdk.Streamdown
  return S ? h('div', { className: 'uqac-md text-xs leading-relaxed' }, jsx(S, { children: String(text) }))
    : h('div', { className: 'whitespace-pre-line text-xs leading-relaxed' }, text)
}

function DialogSection({ label, aside, children }) {
  return h('section', { className: 'flex flex-col gap-1.5' },
    h('div', { className: 'flex items-center justify-between gap-2' },
      h('span', { className: 'text-[0.6875rem] font-medium uppercase tracking-wide text-(--ui-text-tertiary)' }, label), aside),
    children)
}

function Meta({ label, children }) {
  if (children === null || children === undefined || children === '' || children === false) return null
  return h('div', { className: 'flex flex-col gap-0.5' },
    h('span', { className: 'text-[0.625rem] uppercase tracking-wide text-(--ui-text-quaternary)' }, label),
    h('div', { className: 'text-xs' }, children))
}

function StatusMenu({ status, onMove }) {
  const { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, Codicon } = sdk
  const meta = columnOf(status)
  const chip = h('button', {
    type: 'button',
    className: 'inline-flex items-center gap-1.5 rounded px-2 py-1 text-[0.6875rem] font-semibold uppercase tracking-wide',
    style: { backgroundColor: `color-mix(in srgb, ${meta.tone} 15%, transparent)`, color: meta.tone }
  }, h('span', { className: 'size-1.5 rounded-full', style: { backgroundColor: meta.tone } }), meta.label, Codicon && jsx(Codicon, { name: 'chevron-down', size: '0.7rem' }))
  if (!DropdownMenu) return chip
  return jsx(DropdownMenu, {
    children: [
      jsx(DropdownMenuTrigger, { asChild: true, children: chip }, 't'),
      jsx(DropdownMenuContent, {
        align: 'start',
        children: COLUMNS.filter((c) => c.name === status || !LOCKED.has(c.name)).map((c) => jsx(DropdownMenuItem, {
          onSelect: () => c.name !== status && onMove(c.name),
          children: [
            h('span', { key: 'd', className: 'size-2 rounded-full', style: { backgroundColor: c.tone } }),
            c.label,
            c.name === status && Codicon ? jsx(Codicon, { className: 'ml-auto', name: 'check', size: '0.8rem' }, 'c') : null
          ]
        }, c.name))
      }, 'c')
    ]
  })
}

function CardActions({ task, onArchive, onDelete }) {
  const { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, Codicon } = sdk
  if (!DropdownMenu) return null
  const copy = (text, message) => {
    navigator.clipboard?.writeText(text).then(() => host.notify?.({ kind: 'info', message }), () => {})
  }
  const item = (key, icon, label, onSelect, danger) => jsx(DropdownMenuItem, {
    className: danger ? 'text-destructive' : undefined,
    onSelect,
    children: [Codicon ? jsx(Codicon, { name: icon, size: '0.85rem' }, 'i') : null, label]
  }, key)
  return jsx(DropdownMenu, {
    children: [
      jsx(DropdownMenuTrigger, { asChild: true, children: jsx(Button, { size: 'icon-xs', variant: 'ghost', 'aria-label': 'Actions de la carte', children: Codicon ? jsx(Codicon, { name: 'ellipsis' }) : '⋯' }) }, 't'),
      jsx(DropdownMenuContent, {
        align: 'end',
        children: [
          item('id', 'copy', 'Copier l\u2019identifiant', () => copy(task.id, `Identifiant copié : ${task.id}`)),
          item('title', 'copy', 'Copier le titre', () => copy(task.title || task.id, 'Titre copié.')),
          DropdownMenuSeparator ? jsx(DropdownMenuSeparator, {}, 's') : null,
          item('archive', 'archive', 'Archiver', onArchive),
          item('delete', 'trash', 'Supprimer…', onDelete, true)
        ]
      }, 'c')
    ]
  })
}

function DescriptionEditor({ body, onSave }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(body || '')
  useEffect(() => { if (!editing) setDraft(body || '') }, [body, editing])
  const T = sdk.Textarea || 'textarea'
  return h(DialogSection, {
    label: 'Description',
    aside: !editing && h('button', { type: 'button', className: 'uqac-link uqac-small', onClick: () => setEditing(true) }, 'Modifier')
  },
  editing
    ? h('div', { className: 'flex flex-col gap-2' },
      jsx(T, { className: 'min-h-32 w-full text-xs', value: draft, autoFocus: true, onChange: (e) => setDraft(e.target.value) }),
      h('div', { className: 'flex justify-end gap-2' },
        h(Button, { size: 'sm', variant: 'ghost', onClick: () => setEditing(false), children: 'Annuler' }),
        h(Button, { size: 'sm', onClick: () => { setEditing(false); if (draft !== (body || '')) onSave(draft) }, children: 'Enregistrer' })))
    : body ? h(Markdown, { text: body }) : h('span', { className: 'uqac-muted uqac-small' }, 'Pas de description.'))
}

function CommentBox({ onSend }) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const T = sdk.Textarea || 'textarea'
  const send = async () => {
    if (!text.trim() || busy) return
    setBusy(true)
    const ok = await onSend(text.trim())
    setBusy(false)
    if (ok) setText('')
  }
  return h('div', { className: 'flex flex-col gap-2' },
    jsx(T, {
      className: 'min-h-16 w-full text-xs',
      placeholder: 'Ajouter un commentaire (l\u2019agent uqac le lit quand il reprend le projet)…',
      value: text,
      onChange: (e) => setText(e.target.value),
      onKeyDown: (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send() } }
    }),
    h('div', { className: 'flex items-center justify-between' },
      h('span', { className: 'uqac-muted uqac-small' }, 'Ctrl+Entrée pour envoyer'),
      h(Button, { size: 'sm', disabled: !text.trim() || busy, onClick: send, children: busy ? 'Envoi…' : 'Commenter' })))
}

function Feed({ detail, onComment }) {
  const [tab, setTab] = useState('comments')
  const comments = detail.comments || []
  const events = [...(detail.events || [])].reverse()
  const tabButton = (key, label) => h('button', {
    type: 'button',
    className: `rounded px-2 py-1 text-[0.6875rem] font-medium ${tab === key ? 'bg-(--ui-bg-quinary) text-(--ui-text-primary)' : 'text-(--ui-text-tertiary)'}`,
    onClick: () => setTab(key)
  }, label)
  return h('section', { className: 'flex flex-col gap-2' },
    h('div', { className: 'flex gap-1' }, tabButton('comments', `Commentaires (${comments.length})`), tabButton('events', `Activité (${events.length})`)),
    tab === 'comments'
      ? h('div', { className: 'flex flex-col gap-2' },
        comments.length === 0 && h('span', { className: 'uqac-muted uqac-small' }, 'Aucun commentaire.'),
        comments.map((c) => h('div', { key: c.id, className: 'flex flex-col gap-1 rounded-md border border-(--ui-stroke-tertiary) p-2' },
          h('div', { className: 'flex items-center gap-2 text-[0.625rem] text-(--ui-text-quaternary)' }, h('b', {}, c.author || '—'), ago(c.created_at)),
          h(Markdown, { text: c.body }))),
        h(CommentBox, { onSend: onComment }))
      : h('div', { className: 'flex flex-col gap-1' },
        events.length === 0 && h('span', { className: 'uqac-muted uqac-small' }, 'Aucune activité.'),
        events.map((e) => {
          const payload = e.payload && typeof e.payload === 'object' ? e.payload : {}
          const detailText = payload.status ? columnOf(payload.status).label : payload.reason || payload.summary || ''
          return h('div', { key: e.id, className: 'flex items-baseline gap-2 text-[11px]' },
            h('span', { className: 'w-24 shrink-0 text-(--ui-text-quaternary)' }, ago(e.created_at)),
            h('span', { className: 'font-medium' }, EVENT_LABEL[e.kind] || e.kind),
            detailText && h('span', { className: 'min-w-0 truncate text-(--ui-text-tertiary)', title: String(detailText) }, String(detailText)))
        })))
}

function CardDialog({ project, phase, taskId, numbers, onClose, onOpen }) {
  const { Dialog, DialogContent, DialogTitle, Codicon, Loader } = sdk
  const [confirmDelete, setConfirmDelete] = useState(false)
  const { data: detail, error } = useQuery({
    queryKey: [ID, 'card', project.id, phase.number, taskId],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/card?phase=${phase.number}&task=${encodeURIComponent(taskId)}`),
    enabled: !!taskId,
    refetchInterval: 15000
  })
  if (!taskId || !Dialog) return null
  const task = detail?.task
  const call = (path, body) => cardRequest(project, path, { phase: phase.number, task: taskId, ...body })
  const titles = new Map((detail?.link_tasks || []).map((t) => [t.id, t.title]))
  const chips = (ids) => h('div', { className: 'flex flex-wrap gap-1' }, ids.map((id) => h('button', {
    key: id, type: 'button', className: 'uqac-chip uqac-focus', style: { cursor: 'pointer' }, title: titles.get(id) || id, onClick: () => onOpen(id)
  }, `${numbers.get(id) ? `${numbers.get(id)}. ` : ''}${titles.get(id) || id}`)))
  const card = (phase.cards || []).find((c) => c.id === taskId)
  const body = error
    ? jsx(ErrorState, { title: backendMessage(error) })
    : !task
      ? h('div', { className: 'grid h-32 place-items-center' }, Loader ? jsx(Loader, { type: 'lemniscate-bloom' }) : h(GlyphSpinner, {}))
      : h('div', { className: 'flex min-h-0 flex-1' },
        h('div', { className: 'flex min-w-0 flex-1 flex-col gap-5 overflow-y-auto px-5 pb-5' },
          h(DescriptionEditor, { body: task.body, onSave: (text) => call('', { body: text }) }),
          task.result && h(DialogSection, { label: 'Résultat' }, h(Markdown, { text: task.result })),
          task.latest_summary && task.latest_summary !== task.result && h(DialogSection, { label: 'Dernier résumé' }, h(Markdown, { text: task.latest_summary })),
          card?.audio && h(DialogSection, { label: 'Résumé audio' }, h(AudioButton, { project, phase, card })),
          h(Feed, { detail, onComment: async (text) => !!(await call('/comment', { body: text })) })),
        h('aside', { className: 'flex w-60 shrink-0 flex-col gap-4 overflow-y-auto border-l border-(--ui-stroke-tertiary) px-4 pb-5' },
          h(Meta, { label: 'Étape' }, numbers.get(taskId) ? `${numbers.get(taskId)} sur ${numbers.size} · phase ${phase.number}` : `phase ${phase.number}`),
          h(Meta, { label: 'Tableau' }, phase.board),
          task.status === 'blocked' && h(Meta, { label: 'En attente' }, task.block_kind || 'de vous'),
          h(Meta, { label: 'Assignée à' }, task.assignee || 'personne (l\u2019agent uqac la mène dans la conversation)'),
          detail.links?.parents?.length > 0 && h(Meta, { label: 'Après' }, chips(detail.links.parents)),
          detail.links?.children?.length > 0 && h(Meta, { label: 'Avant' }, chips(detail.links.children)),
          h(Meta, { label: 'Créée' }, ago(task.created_at)),
          h(Meta, { label: 'Commencée' }, ago(task.started_at)),
          h(Meta, { label: 'Terminée' }, ago(task.completed_at)),
          h(Meta, { label: 'Identifiant' }, h('span', { className: 'font-mono text-[0.65rem]' }, task.id))))

  return h('div', {},
    jsx(Dialog, {
      open: true,
      onOpenChange: (open) => { if (!open) onClose() },
      children: jsx(DialogContent, {
        'aria-describedby': undefined,
        showCloseButton: false,
        className: 'w-[min(62rem,94vw)] max-w-none',
        bodyClassName: 'flex max-h-[min(84vh,54rem)] flex-col gap-0 overflow-hidden p-0',
        children: [
          h('header', { key: 'h', className: 'flex flex-col gap-2 px-5 pt-4 pb-3' },
            h('div', { className: 'flex items-center gap-2' },
              task ? h(StatusMenu, { status: task.status, onMove: (s) => moveCard(project, phase, taskId, s) }) : null,
              h('div', { className: 'ml-auto flex items-center gap-0.5' },
                task && h(CardActions, {
                  task,
                  onArchive: async () => { if (await call('', { status: 'archived' })) onClose() },
                  onDelete: () => setConfirmDelete(true)
                }),
                h(Button, { size: 'icon-xs', variant: 'ghost', 'aria-label': 'Fermer', onClick: onClose, children: Codicon ? jsx(Codicon, { name: 'close' }) : '×' }))),
            jsx(DialogTitle, { className: 'leading-snug', children: task ? `${numbers.get(taskId) ? `${numbers.get(taskId)}. ` : ''}${task.title || task.id}` : 'Carte' })),
          h('div', { key: 'b', className: 'flex min-h-0 flex-1 flex-col' }, body)
        ]
      })
    }),
    jsx(ConfirmDialog, {
      open: confirmDelete,
      onClose: () => setConfirmDelete(false),
      onConfirm: async () => {
        setConfirmDelete(false)
        if (await call('/delete', {})) onClose()
      },
      destructive: true,
      title: `Supprimer la carte « ${task?.title || taskId} » ?`,
      description: 'Elle disparaît du tableau de la phase, avec ses commentaires. L\u2019étape n\u2019est plus suivie ; pour la refaire plus tard, il faudra la recréer (l\u2019agent uqac le fait à la reprise du projet).',
      confirmLabel: 'Supprimer',
      busyLabel: 'Suppression…',
      cancelLabel: 'Annuler'
    }))
}

// Board size in the phase view, in % of Hermes's Kanban page; the user's choice is kept in localStorage for every
// project and phase.
const BOARD_SIZE_KEY = 'uqac-board-size'
const BOARD_SIZE_DEFAULT = 60
const BOARD_SIZE_MIN = 40
const BOARD_SIZE_MAX = 100

function BoardSizeSlider({ size, onChange }) {
  return h('label', { className: 'flex items-center gap-2 uqac-muted uqac-small' },
    'Taille du tableau',
    h('input', {
      type: 'range',
      min: BOARD_SIZE_MIN,
      max: BOARD_SIZE_MAX,
      step: 5,
      value: size,
      'aria-label': 'Taille du tableau kanban',
      style: { width: '10rem' },
      onChange: (e) => onChange(Number(e.target.value))
    }),
    h('span', { style: { minWidth: '3rem' } }, `${size} %`),
    size !== BOARD_SIZE_DEFAULT && h(Button, {
      size: 'sm',
      variant: 'ghost',
      title: `Revenir à ${BOARD_SIZE_DEFAULT} %`,
      onClick: () => onChange(BOARD_SIZE_DEFAULT),
      children: 'Réinitialiser'
    }))
}

function CardsSection({ phase, project }) {
  const [openId, setOpenId] = useState(null)
  const [size, setSizeState] = useState(() => readStore('localStorage', BOARD_SIZE_KEY, BOARD_SIZE_DEFAULT))
  const setSize = (v) => { setSizeState(v); writeStore('localStorage', BOARD_SIZE_KEY, v) }
  const cards = phase.cards || []
  const done = cards.filter((c) => c.status === 'done').length
  const numbers = new Map(cards.map((c, i) => [c.id, i + 1]))
  const columns = COLUMNS.filter((col) => col.always || cards.some((c) => c.status === col.name))
  return h(Section, {
    title: 'Tableau kanban',
    aside: h('span', { className: 'flex items-center gap-2' },
      phase.board_exists && h(Chip, {}, `${done} / ${cards.length} terminées`),
      phase.board_exists && h(Button, {
        size: 'sm',
        variant: 'ghost',
        title: `Ouvre la page Kanban de Hermes ; choisissez-y le tableau « ${phase.board} ».`,
        onClick: () => host.navigate('/kanban'),
        children: 'Ouvrir dans Kanban'
      }))
  },
  phase.board_exists && h(BoardSizeSlider, { size, onChange: setSize }),
  h('div', { className: 'uqac-muted uqac-small' }, phase.board, phase.board_exists && ' · cliquez une carte pour l\u2019ouvrir, glissez-la vers une autre colonne pour changer son statut'),
  !phase.board_exists
    ? jsx(EmptyState, {
      title: 'Pas encore de tableau',
      description: phase.status === 'upcoming'
        ? `Il sera créé au début de la phase, avec ${plural((phase.planned_cards || []).length, 'étape')}.`
        : 'Le tableau de cette phase n\u2019a pas été créé.'
    })
    // Drawn at the size the user chose with the slider (60 % of Hermes's size by default)
    : h('div', { className: 'flex gap-2 overflow-x-auto pb-1', style: { zoom: size / 100 } },
      columns.map((col) => h(BoardColumn, { key: col.name, column: col, numbers, phase, project, onOpen: setOpenId, cards: cards.filter((c) => c.status === col.name) }))),
  openId && project && h(CardDialog, { project, phase, taskId: openId, numbers, onClose: () => setOpenId(null), onOpen: setOpenId }))
}

// Where the user stopped (« ## Reprise » of AGENTS.md, written by the agent): current phase only.
function ResumeSection({ phase }) {
  const r = phase.resume
  if (!r) return null
  const rows = [['Étape', r.step], ['Où on en est', r.summary], ['Questions en attente', r.pending], ['Prochaine action', r.next]].filter(([, v]) => v)
  return h(Section, { title: 'Où on en est', aside: r.updated && `Mis à jour : ${r.updated}` },
    h('div', { className: 'uqac-rows' },
      rows.map(([label, value]) => h('div', { key: label, className: 'uqac-row' },
        h('span', { className: 'uqac-label' }, label), h('span', { className: 'uqac-grow whitespace-pre-line' }, value)))),
    h('div', { className: 'uqac-muted uqac-small' }, 'Pour continuer : « Reprendre » en haut (touche R), ou /uqac resume dans une conversation avec l\u2019agent uqac.'))
}

// « Recommencer … à zéro » (a started phase): confirm, then /uqac recommencer <n> <dossier> in a chat with the uqac
// agent, which archives the phase's files, empties its board and the later ones', and starts it again.
function RestartDialog({ phase, project, open, onClose }) {
  if (!phase) return null
  const later = phase.number < 6 ? ` et des phases ${phase.number + 1} à 6` : ''
  return jsx(ConfirmDialog, {
    open,
    onClose,
    onConfirm: async () => {
      onClose()
      await sendToUqacChat(`/uqac recommencer ${phase.number} ${project.folder}`)
    },
    destructive: true,
    title: `Recommencer la phase ${phase.number} · ${phase.name} à zéro ?`,
    description: `Les fichiers produits dans cette phase${later} (livrables Word, questions et réponses, analyses, résumés audio) sont déplacés dans <phase>/_archive/<date>/. Vos documents fournis (userfileinput) et les notebooks SourceBook sont gardés. Le tableau kanban repart à la première étape${later ? ' et les phases suivantes redeviennent à venir' : ''}. Une conversation avec l\u2019agent uqac s\u2019ouvre pour recommencer.`,
    confirmLabel: 'Recommencer à zéro',
    busyLabel: 'En cours…',
    cancelLabel: 'Annuler'
  })
}

function RestartSection({ phase, project }) {
  const [open, setOpen] = useState(false)
  if (phase.status === 'upcoming' || !project?.folder) return null
  return h('section', { className: 'uqac-card uqac-section' },
    h('div', { className: 'uqac-row-between', style: { flexWrap: 'wrap' } },
      h('div', { className: 'flex flex-col gap-0.5' },
        h('h3', { className: 'uqac-section-title' }, 'Recommencer la phase'),
        h('span', { className: 'uqac-muted uqac-small' }, 'Repartir de la première étape, avec un dossier de phase vide (les fichiers sont archivés, pas supprimés).')),
      h(Button, { size: 'sm', variant: 'outline', className: 'text-destructive', onClick: () => setOpen(true), children: 'Recommencer cette phase à zéro' })),
    h(RestartDialog, { phase, project, open, onClose: () => setOpen(false) }))
}

// The phase view's own cards, under the dashboard's sections scoped to the phase (see Dashboard). To show more in
// every phase view, add a component here: it receives { phase, project, data }.
const PHASE_SECTIONS = [ResumeSection, CardsSection, RestartSection]

// ---------------------------------------------------------------------------
// Dashboard: the project at a glance
// ---------------------------------------------------------------------------

function latestDeliverable(summary) {
  const list = summary?.deliverables || []
  return list.reduce((best, d) => (!best || d.phase > best.phase ? d : best), null)
}

function totalCost(summary) {
  const figures = summary?.figures || []
  const found = figures.find(([label]) => /^Coût total/.test(label))
  return found ? found[1] : ''
}

function Tiles({ data, scope }) {
  const phase = scope || data.phases.find((p) => p.number === data.current) || data.phases[0]
  const c = phaseCounts(phase)
  const waiting = []
  for (const p of scope ? [scope] : data.phases) for (const card of p.cards || []) if (card.status === 'blocked') waiting.push(card)
  const doc = scope ? (data.summary?.deliverables || []).find((d) => d.phase === scope.number) : latestDeliverable(data.summary)
  const cost = scope ? '' : totalCost(data.summary)
  const tile = (label, value, note, extra = {}) => h('div', { key: label, className: 'uqac-card uqac-tile' },
    h('span', { className: 'uqac-tile-label' }, label),
    h('span', { className: `uqac-tile-value ${extra.waiting ? 'is-waiting' : ''}` }, value),
    extra.bar, note && h('span', { className: 'uqac-tile-note', title: note }, note))
  if (scope) {
    const nb = scope.notebook
    return h('div', { className: 'uqac-tiles' },
      tile('Phase', `${scope.number} / ${data.phases.length}`, `${scope.name} · ${STATUS_LABEL[scope.status] || scope.status}`),
      tile('Étapes', `${c.done} / ${c.total}`, 'de cette phase', { bar: h(Bar, { done: c.done, total: c.total, finished: scope.status === 'done' }) }),
      tile('En attente de vous', String(waiting.length), waiting.length ? waiting.map((w) => w.title).join(' · ') : 'Rien ne vous attend', { waiting: waiting.length > 0 }),
      tile('Livrable', doc ? `${doc.version}` : '—', doc ? `${doc.label}${doc.statut ? ` · ${doc.statut}` : ''}` : 'Aucun livrable rédigé'),
      tile('SourceBook', nb?.sources != null ? String(nb.sources) : '—', nb ? 'sources dans le notebook de la phase' : 'Pas encore de notebook'))
  }
  return h('div', { className: 'uqac-tiles' },
    tile('Phase', `${data.current} / ${data.phases.length}`, phase.name),
    tile('Étapes', `${c.done} / ${c.total}`, `de la phase ${phase.number}`, { bar: h(Bar, { done: c.done, total: c.total }) }),
    tile('En attente de vous', String(waiting.length), waiting.length ? waiting.map((w) => w.title).join(' · ') : 'Rien ne vous attend', { waiting: waiting.length > 0 }),
    tile('Dernier livrable', doc ? `${doc.version}` : '—', doc ? `${doc.label}${doc.statut ? ` · ${doc.statut}` : ''}` : 'Aucun livrable rédigé'),
    cost && tile('Coût total', cost, (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'Dossier d\u2019affaires' : 'Dossier d\u2019opportunité'))
}

// « Avancement » : the LGGRI overview diagram (docs/diagrams/1. Vue d'ensemble LGGRI.drawio) — 0 · Installation then
// the six phases, chained — with each box coloured by the phase's state, and under it what the user can use.
const FLOW_TONE = {
  done: { fill: '#d5e8d4', stroke: '#82b366', ink: '#1f3d1c', label: 'Terminée' },
  current: { fill: '#dae8fc', stroke: '#6c8ebf', ink: '#14305c', label: 'En cours' },
  upcoming: { fill: '#f5f5f5', stroke: '#c8c8c8', ink: '#8a8a8a', label: 'À venir' },
  waiting: { fill: '#f8cecc', stroke: '#b85450', ink: '#5c1f1c', label: 'En attente de vous' }
}

function FlowBox({ number, name, sub, status, onClick, strong, wip, tip }) {
  const t = FLOW_TONE[status]
  return h('button', {
    type: 'button',
    className: 'uqac-focus',
    onClick,
    title: tip || (onClick ? `Ouvrir la phase ${number}` : undefined),
    style: {
      width: '100%', minHeight: 58, borderRadius: 8, padding: '6px 8px', cursor: onClick ? 'pointer' : 'default',
      background: t.fill, border: `${strong ? 2.5 : 1}px solid ${t.stroke}`, color: t.ink,
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center',
      fontSize: 12, fontWeight: 600, lineHeight: 1.25
    }
  }, wip && h('span', { style: { marginBottom: 4 } }, h(WipBadge, {})), `${number} · ${name}`, sub && h('span', { style: { fontWeight: 400, fontSize: 11 } }, sub))
}

function PhasesPanel({ data, onOpenPhase }) {
  const all = data.phases.map(phaseCounts)
  const done = all.reduce((n, c) => n + c.done, 0)
  const total = all.reduce((n, c) => n + c.total, 0)
  const deliverables = data.summary?.deliverables || []
  const solutions = data.summary?.solution_notebooks || []
  const notebook = data.summary?.notebook
  const column = (key, box, lines) => h('div', { key, style: { flex: '1 1 0', minWidth: 118, display: 'flex', flexDirection: 'column' } },
    box, h('div', { className: 'flex flex-col gap-1 pt-2 text-[11px] leading-snug' }, lines.filter(Boolean)))
  const arrow = (key) => h('div', { key, style: { flex: '0 0 18px', height: 58, display: 'flex', alignItems: 'center', justifyContent: 'center' }, className: 'uqac-muted' }, '\u2192')
  const items = [column('p0', h(FlowBox, { number: 0, name: 'Installation', sub: '/uqac init', status: 'done' }),
    [h('span', { key: 'i', className: 'uqac-soft' }, 'Plugin et agent uqac installés.')])]
  data.phases.forEach((p, i) => {
    const c = all[i]
    const current = p.status === 'current'
    const card = current ? (p.cards || []).find((x) => x.current) || (p.cards || []).find((x) => x.status === 'blocked') : null
    const doc = deliverables.find((d) => d.phase === p.number)
    items.push(arrow(`a${p.number}`))
    items.push(column(`p${p.number}`, h(FlowBox, {
      number: p.number, name: p.name, status: p.status, strong: current, wip: underConstruction(p.number),
      sub: p.number === 1 ? '/uqac newProject' : '', onClick: () => onOpenPhase?.(String(p.number))
    }), [
      h('span', { key: 's', style: { color: FLOW_TONE[p.status].stroke, fontWeight: 600 } }, FLOW_TONE[p.status].label),
      underConstruction(p.number) && h('span', { key: 'wip', style: { color: '#b45309', fontWeight: 700 } }, 'Pas encore offerte par l\u2019agent uqac.'),
      p.board_exists
        ? h('div', { key: 'b', className: 'flex flex-col gap-0.5' }, h('span', { className: 'tabular-nums uqac-soft' }, `${c.done} / ${c.total} étapes`), h(Bar, { done: c.done, total: c.total, finished: p.status === 'done' }))
        : h('span', { key: 'b', className: 'uqac-soft' }, plural(c.total, 'étape prévue', 'étapes prévues')),
      c.waiting > 0 && h('span', { key: 'w', style: { color: 'var(--uqac-attention)', fontWeight: 600 } }, `${c.waiting} en attente de vous`),
      card && h('span', { key: 'c', className: 'uqac-soft' }, 'Étape : ', h('b', {}, card.title)),
      doc && h('div', { key: 'd', className: 'flex flex-col gap-0.5' },
        h('span', { className: 'uqac-soft' }, `${doc.label} ${doc.version}${doc.statut ? ` · ${doc.statut}` : ''}`),
        h('button', { type: 'button', className: 'uqac-link uqac-small', style: { textAlign: 'left', textDecoration: 'underline' }, onClick: () => openInWindows(data.project, doc.kind) }, 'Ouvrir dans Word')),
      p.number === 2 && notebook && h('span', { key: 'n', className: 'uqac-soft' }, `SourceBook : ${plural(notebook.sources ?? 0, 'source')}`),
      p.number === 2 && solutions.length > 0 && h('span', { key: 'o', className: 'uqac-soft' }, plural(solutions.length, 'solution documentée', 'solutions documentées'))
    ]))
  })
  return h(Section, { title: 'Avancement', aside: `Phase ${data.current} sur ${data.phases.length} · ${done} / ${total} étapes terminées`, className: 'uqac-span' },
    h('div', { style: { display: 'flex', alignItems: 'flex-start', overflowX: 'auto', paddingBottom: 4 } }, items))
}

const TIMELINE_ICON = { step: '✓', version: '▤', round: '?', file: '⤓' }
const TIMELINE_KIND = { step: 'Étape terminée', version: 'Livrable', round: 'Questions', file: 'Fichier fourni' }

function TimelineSection({ data, scope }) {
  const events = (data.summary?.timeline || []).filter((e) => !scope || String(e.phase) === String(scope.number))
  const [shown, setShown] = useState(15)
  return h(Section, { title: 'Activité récente', aside: events.length ? plural(events.length, 'événement') : '' },
    !events.length
      ? h('div', { className: 'uqac-muted uqac-small' }, `Rien encore : l\u2019activité ${scope ? 'de la phase' : 'du projet'} apparaîtra ici.`)
      : h('div', { className: 'uqac-rows' },
        events.slice(0, shown).map((e, i) => h('div', { key: `${e.ts}-${i}`, className: 'uqac-row' },
          h('span', { className: `uqac-tl-icon is-${e.kind}`, 'aria-hidden': true }, TIMELINE_ICON[e.kind] || '•'),
          h('div', { className: 'uqac-grow flex flex-col gap-0.5' },
            h('span', {}, h('span', { className: 'uqac-muted' }, `${TIMELINE_KIND[e.kind] || e.kind} · `), h('span', { className: 'uqac-strong' }, e.title)),
            e.detail && h('span', { className: 'uqac-muted uqac-small line-clamp-2' }, e.detail)),
          h('span', { className: 'uqac-muted uqac-small', style: { whiteSpace: 'nowrap', textAlign: 'right' }, title: e.when.replace('T', ' ') },
            ago(e.ts), h('br', {}), `Phase ${e.phase}`)))),
    events.length > shown && h('button', { type: 'button', className: 'uqac-link', onClick: () => setShown(shown + 15) }, `Afficher plus (${events.length - shown})`))
}

function WaitingSection({ data, scope }) {
  const items = []
  for (const p of scope ? [scope] : data.phases) {
    for (const c of p.cards || []) {
      if (c.status === 'blocked') items.push({ key: c.id, title: c.title, phase: p, note: (c.comments || []).slice(-1)[0] || '' })
    }
  }
  const pending = (!scope || scope.number === data.current) ? data.phases.find((p) => p.number === data.current)?.resume?.pending || '' : ''
  if (!items.length && !pending) return null
  return h(Section, { title: 'En attente de vous' },
    h('div', { className: 'uqac-rows' },
      items.map((it) => h('div', { key: it.key, className: 'uqac-row' },
        h(Chip, { tone: 'is-waiting', dot: true }, `Phase ${it.phase.number}`),
        h('div', { className: 'uqac-grow flex flex-col gap-0.5' }, h('span', { className: 'uqac-strong' }, it.title), it.note && h('span', { className: 'uqac-soft line-clamp-3 whitespace-pre-line' }, it.note)))),
      pending && h(Field, { label: 'Questions en attente', value: pending })),
    h('div', { className: 'uqac-muted uqac-small' }, 'Pour répondre : « Reprendre » en haut.'))
}

function IdentitySection({ data }) {
  const s = data.summary || {}
  const id = s.identity || {}
  const resumeNote = data.phases.find((p) => p.number === data.current)?.resume
  return h(Section, { title: 'Le projet' },
    id.titre && h('div', { className: 'uqac-strong' }, id.titre),
    h('div', { className: 'uqac-rows' },
      h(Field, { label: 'Numéro', value: id.numero }),
      h(Field, { label: 'Promoteur', value: [id.promoteur, id.service].filter(Boolean).join(' — ') }),
      h(Field, { label: 'Mandataire', value: id.mandataire }),
      h(Field, { label: 'Initiateur', value: id.initiateur }),
      h(Field, { label: 'Créé le', value: s.created }),
      h(Field, { label: 'Mis à jour', value: resumeNote?.updated }),
      h(Field, { label: 'Dossier', value: data.project.folder })),
    !id.titre && h('div', { className: 'uqac-muted uqac-small' }, 'Ces renseignements viendront de la fiche d\u2019initiative, une fois rédigée.'))
}

function DeliverablesSection({ data, scope }) {
  const list = (data.summary?.deliverables || []).filter((d) => !scope || d.phase === scope.number)
  // The (current) phase's deliverable, when it is not written yet (phases 1 to 3 have one in Word)
  const number = scope ? scope.number : data.current
  const missing = scope?.status === 'upcoming' ? null
    : { 1: ['fiche', 'Fiche d\u2019initiative'], 2: ['dossier', 'Dossier d\u2019opportunité'], 3: ['affaires', 'Dossier d\u2019affaires'] }[number]
  const notYet = missing && !list.some((d) => d.kind === missing[0]) ? missing[1] : null
  return h(Section, { title: scope ? 'Livrable de la phase' : 'Livrables' },
    !list.length && h('div', { className: 'uqac-muted uqac-small' }, 'Aucun livrable rédigé pour l\u2019instant.'),
    list.length > 0 && h('div', { className: 'uqac-rows' },
      list.map((d) => h('div', { key: d.kind, className: 'uqac-row', style: { alignItems: 'center' } },
        h('div', { className: 'uqac-grow flex flex-col gap-1' },
          h('div', { className: 'flex flex-wrap items-center gap-1.5' },
            h('span', { className: 'uqac-strong' }, d.label),
            h(Chip, {}, d.version),
            d.statut && h(Chip, {}, d.statut),
            d.comments > 0 && h(Chip, { tone: 'is-waiting' }, `${plural(d.comments, 'commentaire')} dans Word`)),
          h('span', { className: 'uqac-muted uqac-small', style: { wordBreak: 'break-all' } }, d.file),
          h('span', { className: 'uqac-muted uqac-small' }, `Phase ${d.phase} · modifié le ${d.modified} · ${plural(d.versions, 'version')} dans le dossier`),
          d.open_in_word && h('span', { className: 'uqac-small', style: { color: 'var(--uqac-attention)' } }, 'Ouvert dans Word : enregistrez-le (Ctrl+S) pour que l\u2019agent voie vos changements.')),
        h(Button, { size: 'sm', variant: 'outline', onClick: () => openInWindows(data.project, d.kind), children: 'Ouvrir' })))),
    notYet && h('div', { className: 'uqac-muted uqac-small' }, `${notYet} : pas encore rédigé.`))
}

function FiguresSection({ data, scope }) {
  const figures = data.summary?.figures || []
  const affaires = (data.summary?.deliverables || []).some((d) => d.kind === 'affaires')
  if (!figures.length || (scope && scope.number !== (affaires ? 3 : 2))) return null
  // The dossier d'affaires' figures replace the dossier d'opportunité's once it is written
  return h(Section, { title: 'Chiffres clés', aside: (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'Dossier d\u2019affaires' : 'Dossier d\u2019opportunité' },
    h('div', { className: 'uqac-rows' }, figures.map(([label, value]) => h(Field, { key: label, label, value }))))
}

// « SourceBook du projet »: the project's notebook (the reference of the whole project, from phase 2 on), each
// solution's and each phase's, every one opened in SourceBook on a click, like the phase view's own card.
function SourceBookSection({ data }) {
  const s = data.summary || {}
  const nb = s.notebook
  const solutions = s.solution_notebooks || []
  const phases = (data.phases || []).filter((p) => p.notebook)
  return h(Section, { title: 'SourceBook du projet', aside: nb?.sources != null ? plural(nb.sources, 'source') : 'La référence du projet' },
    h('div', { className: 'uqac-rows' },
      h(Field, {
        label: 'Notebook du projet',
        value: nb
          ? h(NotebookLink, { nb, children: `\u{1F4DA} ${nb.title || nb.id}` })
          : data.current >= 2 ? 'pas encore constitué (première étape de la phase 2)' : 'constitué au début de la phase 2'
      }),
      h(Field, { label: 'Contenu', value: 'Les documents du projet, les recherches approfondies sur les meilleures solutions et la note « État de l\u2019art » : la référence du projet jusqu\u2019à la clôture.' }),
      solutions.map((n) => h(Field, { key: n.id, label: `Solution · ${n.solution}`, value: h(NotebookLink, { nb: { id: n.id, title: n.solution, sources: n.sources } }) })),
      phases.map((p) => h(Field, { key: `phase-${p.number}`, label: `Phase ${p.number}`, value: h(NotebookLink, { nb: p.notebook }) }))),
    nb && h('div', {},
      h(Button, { size: 'sm', variant: 'outline', onClick: () => openNotebook(nb.id), children: 'Ouvrir dans SourceBook' })))
}

function HistorySection({ data, scope }) {
  const rows = (data.summary?.history || []).filter((r) => !scope || r.phase === scope.number)
  if (!rows.length) return null
  return h(Section, { title: 'Historique', aside: 'Tiré des tableaux d\u2019historique des livrables', className: 'uqac-span' },
    h('div', { style: { overflowX: 'auto' } },
      h('table', { className: 'uqac-table' },
        h('thead', {}, h('tr', {}, ['Document', 'Version', 'Date', 'Acteur', 'Action'].map((t) => h('th', { key: t }, t)))),
        h('tbody', {}, rows.map((r, i) => h('tr', { key: i },
          h('td', { className: 'uqac-muted', style: { whiteSpace: 'nowrap' } }, r.document),
          h('td', {}, r.version), h('td', { style: { whiteSpace: 'nowrap' } }, r.date), h('td', {}, r.actor), h('td', {}, r.action)))))))
}

/** « Résumés audio » : every spoken summary of the project, phase by phase, with what the step was and what it says. */
function AudioRow({ item, project }) {
  const [open, setOpen] = useState(false)
  const long = (item.text || '').length > 420
  return h('div', { className: 'uqac-aud-row' },
    h('span', { className: 'uqac-aud-num', 'aria-hidden': true }, String(item.number).padStart(2, '0')),
    h('div', { className: 'uqac-grow flex flex-col gap-1', style: { minWidth: 0 } },
      h('span', { className: 'uqac-strong' }, item.title),
      item.result && h('span', { className: 'uqac-soft uqac-small' }, h('b', {}, 'Étape : '), item.result),
      item.text
        ? h('div', { className: `uqac-aud-text ${open ? '' : 'is-short'}` }, h('b', {}, 'Résumé : '), item.text)
        : h('span', { className: 'uqac-muted uqac-small' }, 'Pas de transcription.'),
      long && h('button', { type: 'button', className: 'uqac-link uqac-small', style: { alignSelf: 'flex-start', textDecoration: 'underline' }, onClick: () => setOpen(!open) }, open ? 'Réduire' : 'Lire tout')),
    h('div', { className: 'uqac-aud-side' },
      h(AudioButton, { project, phase: { number: item.phase }, card: { number: item.number, key: item.key } }),
      h('span', { className: 'uqac-muted uqac-small', title: `${item.file} · ${item.when.replace('T', ' ')}` }, ago(item.when))))
}

function AudioSection({ data }) {
  const items = data.summary?.audio || []
  const groups = []
  for (const it of items) {
    const g = groups[groups.length - 1]
    if (g && g.phase === it.phase) g.items.push(it)
    else groups.push({ phase: it.phase, name: it.phase_name, items: [it] })
  }
  return h(Section, { title: 'Résumés audio', aside: items.length ? plural(items.length, 'enregistrement') : '', className: 'uqac-span' },
    !items.length
      ? h('div', { className: 'uqac-muted uqac-small' }, 'Aucun résumé audio pour l\u2019instant : chaque étape terminée en aura un, à écouter ici.')
      : groups.map((g) => h('div', { key: g.phase },
        h('div', { className: 'uqac-aud-phase' }, `Phase ${g.phase} · ${g.name} · ${plural(g.items.length, 'étape')}`),
        g.items.map((it) => h(AudioRow, { key: `${it.phase}-${it.number}-${it.key}`, item: it, project: data.project })))))
}

// The project's dashboard and each phase's are one layout: the same sections in the same grid, for the whole project
// or scoped to one phase (« scope »). A phase has its own « Avancement de la phase » (its steps) and « SourceBook de la
// phase »; it leaves out « Résumés audio » (each step plays its own) and « Le projet », and adds its own cards below
// (PHASE_SECTIONS: reprise, kanban board, recommencer).
function Dashboard({ data, scope, onOpenPhase }) {
  const project = data.project
  return h('div', { className: 'flex flex-col gap-3.5' },
    scope && h(ConstructionSection, { phase: scope }),
    h(Tiles, { data, scope }),
    h('div', { className: 'uqac-cols' },
      scope ? h(PhaseProgressSection, { phase: scope, project }) : h(PhasesPanel, { data, onOpenPhase }),
      scope ? h(PhaseSourceBookSection, { phase: scope, project }) : h(SourceBookSection, { data }),
      h(WaitingSection, { data, scope }),
      h(TimelineSection, { data, scope }),
      !scope && h(AudioSection, { data }),
      h('div', { className: 'flex flex-col gap-3.5' }, h(DeliverablesSection, { data, scope }), h(FiguresSection, { data, scope })),
      !scope && h(IdentitySection, { data }),
      h(HistorySection, { data, scope })),
    scope && PHASE_SECTIONS.map((S, i) => h(S, { key: i, phase: scope, project, data })))
}

function DashboardSkeleton() {
  return h('div', { className: 'flex flex-col gap-3.5' },
    h('div', { className: 'uqac-tiles' }, [0, 1, 2, 3].map((i) => h('div', { key: i, className: 'uqac-card uqac-tile' }, h(Skel, { height: 10, width: '50%' }), h(Skel, { height: 22, width: '60%' }), h(Skel, { height: 10 })))),
    h('div', { className: 'uqac-card uqac-section' }, h(Skel, { height: 12, width: 120 }), h(Skel, { height: 58 })),
    h('div', { className: 'uqac-cols' }, [0, 1].map((i) => h('div', { key: i, className: 'uqac-card uqac-section' }, h(Skel, { height: 12, width: 140 }), h(Skel, { height: 12 }), h(Skel, { height: 12, width: '80%' }), h(Skel, { height: 12, width: '70%' })))))
}

// ---------------------------------------------------------------------------
// « À faire maintenant » : the step waiting for the user, else the current step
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

function NowSection({ data }) {
  const { phase, card, waiting, next, note } = nextAction(data)
  const title = card ? card.title : phase && !phase.board_exists ? 'La phase n\u2019a pas encore commencé' : 'Rien en cours'
  return h('section', { className: `uqac-card uqac-now ${waiting ? 'is-waiting' : ''}` },
    h('div', { className: 'flex flex-wrap items-center gap-2' },
      h('span', { className: 'uqac-eyebrow' }, 'À faire maintenant'),
      waiting && h(Chip, { tone: 'is-waiting', dot: true }, 'En attente de vous'),
      phase && h('span', { className: 'uqac-muted uqac-small' }, `Phase ${phase.number} · ${phase.name}`)),
    h('div', { className: 'uqac-strong', style: { fontSize: 14 } }, title),
    (note || next) && h('div', { className: 'uqac-soft uqac-small line-clamp-3 whitespace-pre-line' }, waiting ? note || next : next || note))
}

// ---------------------------------------------------------------------------
// « Supprimer » : delete a project everywhere in this Hermes, after typing its name
// ---------------------------------------------------------------------------

function DeletePlan({ plan }) {
  if (!plan) return h('div', { className: 'flex justify-center p-4' }, jsx(GlyphSpinner, {}))
  const rows = [
    ['Dossier', plan.folder_deletable ? `${plan.folder} (${plural(plan.files, 'fichier')})` : `${plan.folder} — conservé`],
    ['Tableaux kanban', plan.boards.length ? plan.boards.join(', ') : 'aucun'],
    ['Projet Hermes', plan.entries.length ? plan.entries.map((e) => `agent ${e.agent}`).join(', ') : 'aucun'],
    ['Conversations', plan.chats.length ? plan.chats.map((c) => `${c.title || 'Sans titre'} (${c.messages} messages, agent ${c.agent})`).join(' · ') : 'aucune']
  ]
  return h('div', { className: 'flex flex-col gap-1.5 rounded-md border border-(--ui-stroke-secondary) px-3 py-2 text-xs' },
    rows.map(([label, value]) => h('div', { key: label, className: 'flex gap-2' },
      h('span', { className: 'w-28 shrink-0 text-(--ui-text-tertiary)' }, label), h('span', { className: 'min-w-0 flex-1 break-words' }, value))))
}

function DeleteDialog({ project, open, onClose, onDeleted }) {
  const [typed, setTyped] = useState('')
  const { data: plan, error } = useQuery({
    queryKey: [ID, 'delete-plan', project.id],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/delete-plan`),
    enabled: open,
    staleTime: 0
  })
  const name = plan?.name || project.name || project.slug
  useEffect(() => { if (!open) setTyped('') }, [open])
  async function confirm() {
    if (typed.trim() !== name) throw new Error(`Tapez exactement « ${name} » pour confirmer.`)
    const res = await backendFetch(`/workspace/${encodeURIComponent(project.id)}/delete`, { method: 'POST', body: { confirm: name }, timeoutMs: 180000 })
    onDeleted(res?.report || [])
    queryClient.invalidateQueries({ queryKey: [ID] })
    if (res && !res.ok) throw new Error('Suppression incomplète : voir le rapport sur la page.')
  }
  return jsx(ConfirmDialog, {
    open,
    onClose,
    onConfirm: confirm,
    destructive: true,
    title: `Supprimer « ${name} » ?`,
    description: 'Tout ce que Hermes garde de ce projet sera supprimé, sans retour possible :',
    confirmLabel: 'Supprimer définitivement',
    busyLabel: 'Suppression…',
    cancelLabel: 'Annuler',
    children: error
      ? h('div', { className: 'text-xs text-destructive' }, String(error.message || error))
      : h('div', { className: 'flex flex-col gap-2' },
        h(DeletePlan, { plan }),
        h('label', { className: 'flex flex-col gap-1 text-xs' },
          h('span', {}, 'Pour confirmer, tapez le nom du projet : ', h('b', {}, name)),
          h('input', { className: 'uqac-input', value: typed, onChange: (e) => setTyped(e.target.value), 'aria-label': 'Nom du projet', autoComplete: 'off' })))
  })
}

function DeleteReport({ lines, onClose }) {
  if (!lines?.length) return null
  return h('div', { className: 'uqac-card uqac-section' },
    h('div', { className: 'uqac-row-between' },
      h('span', { className: 'uqac-strong' }, 'Projet supprimé'),
      h(Button, { size: 'sm', variant: 'ghost', onClick: onClose, children: 'Fermer' })),
    lines.map((line, i) => h('div', { key: i, className: `uqac-small ${line.startsWith('✗') ? 'text-destructive' : ''}` }, line)))
}

// ---------------------------------------------------------------------------
// Project view: header, stepper, « À faire maintenant », then the dashboard or a phase
// ---------------------------------------------------------------------------

const DOC_OPEN = { affaires: 'Ouvrir le dossier d\u2019affaires', dossier: 'Ouvrir le dossier d\u2019opportunité', fiche: 'Ouvrir la fiche d\u2019initiative' }

// « 0 · Installation » : this Hermes (version, Hermes Desktop, Python), each agent and its plugins (version, on or
// off, when installed or updated, whether an update waits), « Vérifier les mises à jour », « Mettre à jour le
// plugin UQAC » (/uqac update, run by the backend; its steps show while it runs) and « Redémarrer Hermes Desktop ».
// Data: GET /setup; POST /setup/check, /setup/update, /setup/restart.
const dateTime = (value) => {
  if (!value) return ''
  const t = Date.parse(value)
  return Number.isFinite(t) ? new Date(t).toLocaleString('fr-CA', { dateStyle: 'medium', timeStyle: 'short' }) : String(value)
}
const When = ({ value }) => value ? h('span', { title: dateTime(value) }, `${dateTime(value)} · ${ago(value)}`) : h('span', { className: 'uqac-muted' }, '—')
const shortSource = (url) => String(url || '').replace(/^https?:\/\/(www\.)?github\.com\//, '').replace(/\.git$/, '')

function UpdateState({ plugin }) {
  if (plugin.update_available) return h(Chip, { tone: 'is-waiting', dot: true, title: `${plugin.revision || '?'} → ${plugin.latest || '?'}` }, 'Mise à jour disponible')
  if (plugin.update_available === false) return h(Chip, { tone: 'is-done', title: plugin.revision || '' }, 'À jour')
  return h('span', { className: 'uqac-muted' }, 'Non vérifié')
}

function AgentPlugins({ agent }) {
  const title = `Plugins de l\u2019agent « ${agent.name} »`
  if (agent.missing) {
    return h(Section, { title }, h('div', { className: 'uqac-muted' }, 'Agent non installé : tapez /uqac init dans une conversation.'))
  }
  return h(Section, { title, aside: agent.checked_at ? `Dernière vérification par Hermes : ${dateTime(agent.checked_at)}` : 'Jamais vérifié par Hermes' },
    agent.uqac && h('div', { className: 'flex flex-wrap items-center gap-2' },
      h('span', {}, `Agent UQAC « ${agent.name} », version ${agent.version || '?'}`),
      agent.shipped_version && agent.version !== agent.shipped_version
        ? h(Chip, { tone: 'is-waiting', dot: true }, `Version ${agent.shipped_version} fournie avec le plugin : elle s\u2019installe au prochain démarrage`)
        : h(Chip, { tone: 'is-done' }, 'À jour avec le plugin')),
    h('div', { style: { overflowX: 'auto' } },
      h('table', { className: 'uqac-table' },
        h('thead', {}, h('tr', {}, ['Plugin', 'Version', 'État', 'Installé ou mis à jour', 'Mise à jour', 'Source'].map((t) => h('th', { key: t }, t)))),
        h('tbody', {}, agent.plugins.map((p) => h('tr', { key: p.name },
          h('td', {}, h('span', { className: p.uqac ? 'uqac-strong' : '' }, p.label), p.label !== p.name && h('div', { className: 'uqac-muted uqac-small' }, p.name)),
          h('td', { style: { whiteSpace: 'nowrap' } }, p.version || '—', p.revision && h('div', { className: 'uqac-muted uqac-small' }, p.revision)),
          h('td', {}, p.enabled ? h(Chip, { tone: 'is-done' }, 'Activé') : h(Chip, {}, 'Désactivé')),
          h('td', { style: { whiteSpace: 'nowrap' } }, h(When, { value: p.updated_at })),
          h('td', {}, h(UpdateState, { plugin: p })),
          h('td', { className: 'uqac-muted uqac-small' }, p.source ? h('span', { title: p.source }, shortSource(p.source)) : '—'))))))
  )
}

function InstallationView() {
  const query = useQuery({
    queryKey: [ID, 'setup'],
    queryFn: () => backendFetch('/setup', { timeoutMs: 60000 }),
    refetchInterval: (q) => ((q?.state ? q.state.data : q)?.job?.running ? 1500 : 60000)  // react-query v5 passes the query, v4 the data
  })
  const [confirmRestart, setConfirmRestart] = useState(false)
  const data = query.data
  if (query.isLoading) return h(Section, { title: '0 · Installation' }, h('div', { className: 'flex justify-center p-4' }, jsx(GlyphSpinner, {})))
  if (query.error || !data) return jsx(ErrorState, { title: 'Installation indisponible', description: String(query.error?.message || ''), onRetry: () => query.refetch() })
  const job = data.job || {}
  const hermes = data.hermes || {}
  const start = async (path) => {
    try {
      await backendFetch(path, { method: 'POST', body: {} })
    } catch (e) {
      host.notify?.({ kind: 'error', message: backendMessage(e) })
    }
    queryClient.invalidateQueries({ queryKey: [ID, 'setup'] })
  }
  const restart = async () => {
    setConfirmRestart(false)
    try {
      const res = await backendFetch('/setup/restart', { method: 'POST', body: {}, timeoutMs: 90000 })
      host.notify?.({ kind: 'info', message: res?.message || 'Hermes Desktop redémarre.' })
    } catch (e) {
      host.notify?.({ kind: 'error', message: backendMessage(e) })
    }
  }
  const uqacPlugins = (data.agents || []).flatMap((a) => (a.plugins || []).filter((p) => p.uqac).map((p) => ({ agent: a.name, ...p })))
  const waiting = uqacPlugins.some((p) => p.update_available)
  const rows = [
    ['Hermes', [hermes.version || '?', hermes.commit && `commit ${hermes.commit}`].filter(Boolean).join(' · ')],
    ['Code de Hermes daté du', hermes.commit_date && h(When, { value: hermes.commit_date })],
    ['Date de la version', hermes.release_date],
    ['Hermes Desktop', hermes.desktop_version],
    ['Python', hermes.python],
    ['Dossier de Hermes', hermes.home]
  ].filter(([, v]) => v)
  return h('div', { className: 'flex flex-col gap-3.5' },
    h(Section, { title: 'Hermes', aside: 'Ce qui est installé sur cet ordinateur' },
      h('div', { className: 'uqac-rows' }, rows.map(([label, value]) => h('div', { key: label, className: 'uqac-row' },
        h('span', { className: 'uqac-label' }, label), h('span', { className: 'uqac-grow' }, value))))),
    h(Section, {
      title: 'Plugin UQAC',
      aside: h('span', { className: 'flex items-center gap-2' },
        h(Button, { size: 'sm', variant: 'ghost', disabled: job.running, title: 'Demande à GitHub s\u2019il y a une nouvelle version de chaque plugin, dans chaque agent', onClick: () => start('/setup/check'), children: 'Vérifier les mises à jour' }),
        h(Button, { size: 'sm', disabled: job.running, title: 'Comme /uqac update : télécharge la dernière version depuis GitHub dans chaque agent qui a le plugin, puis met les agents UQAC à jour', onClick: () => start('/setup/update'), children: 'Mettre à jour le plugin UQAC' }))
    },
    h('div', { className: 'uqac-rows' },
      h('div', { className: 'uqac-row' }, h('span', { className: 'uqac-label' }, 'Version chargée dans cette page'), h('span', { className: 'uqac-grow' }, data.uqac?.version || '?')),
      uqacPlugins.map((p) => h('div', { key: p.agent, className: 'uqac-row' },
        h('span', { className: 'uqac-label' }, `Agent « ${p.agent} »`),
        h('span', { className: 'uqac-grow flex flex-wrap items-center gap-2' },
          `version ${p.version || '?'}${p.revision ? ` (${p.revision})` : ''} · mis à jour ${p.updated_at ? dateTime(p.updated_at) : '?'}`,
          h(UpdateState, { plugin: p }))))),
    waiting && !job.running && h('div', { className: 'uqac-small', style: { color: 'var(--uqac-attention)' } }, 'Une nouvelle version du plugin UQAC est disponible : « Mettre à jour le plugin UQAC ».'),
    (job.running || job.result) && h('div', { className: 'uqac-card', style: { padding: '10px 12px' } },
      h('div', { className: 'flex items-center gap-2 uqac-strong' },
        job.running && jsx(GlyphSpinner, {}),
        job.kind === 'update' ? 'Mise à jour du plugin UQAC' : 'Vérification des mises à jour',
        h('span', { className: 'uqac-muted uqac-small' }, job.running ? `commencée ${ago(job.started)}` : `terminée ${ago(job.finished)}`)),
      (job.running ? job.steps.slice(-6) : []).map((line, i) => h('div', { key: i, className: 'uqac-muted uqac-small' }, line)),
      job.result && h('div', { className: 'whitespace-pre-line uqac-small', style: { marginTop: 6 } }, job.result)),
    job.updated && !job.running && data.uqac?.desktop_app && h('div', { className: 'flex flex-wrap items-center gap-2' },
      h('span', {}, 'Redémarrez Hermes Desktop pour charger la nouvelle version.'),
      h(Button, { size: 'sm', onClick: () => setConfirmRestart(true), children: 'Redémarrer Hermes Desktop' }))),
    (data.agents || []).map((a) => h(AgentPlugins, { key: a.name, agent: a })),
    jsx(ConfirmDialog, {
      open: confirmRestart,
      onClose: () => setConfirmRestart(false),
      onConfirm: restart,
      title: 'Redémarrer Hermes Desktop ?',
      description: 'L\u2019application se ferme, son service d\u2019arrière-plan redémarre pour charger le nouveau plugin, puis elle se rouvre. Une conversation en cours est interrompue.',
      confirmLabel: 'Redémarrer'
    }))
}

function ProjectView({ project, tab, setTab, onBack, onDeleted, menuOpen, setMenuOpen }) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [ID, 'phases', project.id],
    queryFn: () => backendFetch(`/workspace/${encodeURIComponent(project.id)}/phases`),
    refetchInterval: 15000
  })
  const [restartOpen, setRestartOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  useEffect(() => () => stopPlayer(), [])  // leaving the project stops its recording

  const proj = data?.project || project
  const current = data?.current || project.phase || 1
  const currentPhase = data?.phases?.find((p) => p.number === current)
  const latest = proj.affaires ? 'affaires' : proj.dossier ? 'dossier' : proj.fiche ? 'fiche' : null
  const menu = [
    { label: 'Ouvrir le dossier du projet', title: proj.folder, onClick: () => openInWindows(proj, 'folder') },
    latest && { label: DOC_OPEN[latest], title: proj[latest], onClick: () => openInWindows(proj, latest) },
    'sep',
    currentPhase && currentPhase.status !== 'upcoming' && { label: `Recommencer la phase ${current} à zéro…`, danger: true, onClick: () => setRestartOpen(true) },
    { label: 'Supprimer le projet…', danger: true, onClick: () => setDeleteOpen(true) }
  ]
  const onDashboard = tab === 'dashboard'
  const phase = data?.phases?.find((p) => String(p.number) === tab)

  return h('div', { className: 'flex min-h-0 flex-1 flex-col' },
    h('div', { className: 'uqac-header', style: { alignItems: 'flex-start' } },
      h('div', { className: 'flex min-w-0 flex-col gap-1' },
        h('button', { type: 'button', className: 'uqac-link uqac-focus', style: { textAlign: 'left' }, onClick: onBack, title: 'Revenir aux projets (Échap)' }, '← Projets'),
        h('div', { className: 'flex flex-wrap items-center gap-2' },
          h('h1', { className: 'uqac-h1' }, proj.name || project.slug),
          h(Chip, { tone: 'is-current', dot: true }, `Phase ${current} · ${PHASE_NAMES[current - 1] || ''}`),
          project.waiting && h(Chip, { tone: 'is-waiting', dot: true }, 'En attente de vous'))),
      h('div', { className: 'flex items-center gap-2' },
        h(ShortcutsHint, {}),
        h(Button, { size: 'sm', title: 'Ouvrir une conversation avec l\u2019agent uqac sur ce projet (R)', onClick: () => resume(proj), children: 'Reprendre' }),
        h(MoreMenu, { items: menu, open: menuOpen, setOpen: setMenuOpen }))),
    h('div', { className: 'flex flex-wrap items-center gap-2', style: { padding: '0 24px 12px' } },
      h('button', { type: 'button', className: `uqac-view-tab uqac-focus ${onDashboard ? 'is-selected' : ''}`, onClick: () => setTab('dashboard'), title: 'Tableau de bord (0)' }, 'Tableau de bord'),
      data?.phases && h(PhaseStepper, { phases: data.phases, selected: tab, onSelect: setTab })),
    h(ScrollArea, { className: 'min-h-0 flex-1' },
      h('div', { className: 'uqac-body' },
        isLoading
          ? h(DashboardSkeleton, {})
          : error || !data?.phases
            ? jsx(ErrorState, { title: 'Projet indisponible', description: String(error?.message || ''), onRetry: () => refetch() })
            : [
              h(NowSection, { key: 'now', data }),
              tab === 'install'
                ? h(InstallationView, { key: 'install' })
                : onDashboard || !phase
                ? h(Dashboard, { key: 'dash', data, onOpenPhase: setTab })
                : h(Dashboard, { key: `ph${phase.number}`, data, scope: phase })
            ])),
    h(DocumentHost, {}),
    currentPhase && h(RestartDialog, { phase: currentPhase, project: proj, open: restartOpen, onClose: () => setRestartOpen(false) }),
    h(DeleteDialog, { project: { ...project, name: proj.name || project.name }, open: deleteOpen, onClose: () => setDeleteOpen(false), onDeleted }))
}

// ---------------------------------------------------------------------------
// Projects home
// ---------------------------------------------------------------------------

const FILTERS = [
  { id: 'all', label: 'Tous', test: () => true },
  { id: 'waiting', label: 'En attente de vous', test: (p) => p.waiting },
  { id: 'active', label: 'En cours', test: (p) => !p.done },
  { id: 'done', label: 'Terminés', test: (p) => p.done }
]
const SORTS = [
  { id: 'recent', label: 'Activité récente', cmp: (a, b) => (b.last_activity_ts || 0) - (a.last_activity_ts || 0) },
  { id: 'name', label: 'Nom', cmp: (a, b) => String(a.name || a.slug).localeCompare(String(b.name || b.slug), 'fr', { sensitivity: 'base' }) },
  { id: 'phase', label: 'Phase', cmp: (a, b) => (b.phase || 0) - (a.phase || 0) || String(a.name).localeCompare(String(b.name), 'fr') }
]

function ProjectCard({ project: p, onOpen }) {
  const steps = p.steps_total ? `${p.steps_done || 0} / ${p.steps_total} étapes` : ''
  return h('div', {
    className: `uqac-card uqac-pcard ${p.waiting ? 'is-waiting' : ''}`,
    role: 'button',
    tabIndex: 0,
    'aria-label': `Ouvrir le projet ${p.name || p.slug}`,
    onClick: onOpen,
    onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen() } }
  },
  h('div', { className: 'uqac-row-between', style: { alignItems: 'flex-start' } },
    h('h2', { className: 'uqac-pname' }, p.name || p.slug),
    p.waiting && h(Chip, { tone: 'is-waiting', dot: true, title: p.waiting_step || '' }, 'En attente de vous')),
  h('div', { className: 'flex flex-col gap-1.5' },
    h('span', { className: 'uqac-soft uqac-small' }, p.done ? 'Projet terminé' : `Phase ${p.phase || 1} · ${p.phase_name || PHASE_NAMES[(p.phase || 1) - 1]}`),
    h(MiniStepper, { current: p.phase || 1, done: p.done })),
  steps && h('div', { className: 'flex flex-col gap-1' },
    h('div', { className: 'uqac-row-between uqac-small' }, h('span', { className: 'uqac-soft' }, steps),
      p.waiting_step && h('span', { className: 'uqac-small', style: { color: 'var(--uqac-attention)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '60%' }, title: p.waiting_step }, p.waiting_step)),
    h(Bar, { done: p.steps_done || 0, total: p.steps_total, finished: p.done })),
  h('div', { className: 'uqac-row-between', style: { marginTop: 'auto' } },
    h('div', { className: 'flex min-w-0 flex-col' },
      h('span', { className: 'uqac-muted uqac-small', title: p.last_activity ? p.last_activity.replace('T', ' ') : '' }, p.last_activity ? `Activité ${ago(p.last_activity)}` : 'Aucune activité'),
      p.deliverable && h('span', { className: 'uqac-muted uqac-small' }, `${p.deliverable.label} ${p.deliverable.version}`)),
    h(Button, {
      size: 'sm',
      variant: 'outline',
      title: 'Ouvrir une conversation avec l\u2019agent uqac sur ce projet',
      onClick: (e) => { e.stopPropagation(); resume(p) },
      onKeyDown: (e) => e.stopPropagation(),
      children: 'Reprendre'
    })))
}

function HomeSkeleton() {
  return h('div', { className: 'uqac-grid' }, [0, 1, 2].map((i) => h('div', { key: i, className: 'uqac-card uqac-pcard', style: { cursor: 'default' } },
    h(Skel, { height: 16, width: '60%' }), h(Skel, { height: 10, width: '45%' }), h(Skel, { height: 4 }), h(Skel, { height: 5 }), h(Skel, { height: 26, width: 90, style: { alignSelf: 'flex-end' } }))))
}

function Home({ query, onOpen, search, setSearch, filter, setFilter, sort, setSort, searchRef, report, setReport }) {
  const { data, isLoading, error, refetch } = query
  const projects = data?.projects || []
  const waiting = projects.filter((p) => p.waiting).length
  const needle = fold(search.trim())
  const matches = projects.filter((p) => !needle || fold(p.name).includes(needle) || fold(p.slug).includes(needle) || fold(p.folder).includes(needle))
  const f = FILTERS.find((x) => x.id === filter) || FILTERS[0]
  const s = SORTS.find((x) => x.id === sort) || SORTS[0]
  const shown = matches.filter(f.test).sort(s.cmp)
  const options = FILTERS.map((x) => ({ id: x.id, label: `${x.label} (${matches.filter(x.test).length})` }))

  return h('div', { className: 'flex min-h-0 flex-1 flex-col' },
    h('div', { className: 'uqac-header' },
      h('div', {},
        h('h1', { className: 'uqac-h1' }, 'UQAC Projets'),
        h('div', { className: 'uqac-sub' }, isLoading ? 'Chargement…' : `${plural(projects.length, 'projet')} · ${waiting} en attente de vous`)),
      h('div', { className: 'flex items-center gap-3' },
        h(ShortcutsHint, {}),
        h(Button, { size: 'sm', onClick: () => sendToUqacChat('/uqac newProject'), children: '+ Nouveau projet' }))),
    projects.length > 0 && h('div', { className: 'uqac-toolbar' },
      h(Search, { value: search, onChange: setSearch, inputRef: searchRef }),
      h(Segmented, { options, value: f.id, onChange: setFilter }),
      h('span', { style: { flex: 1 } }),
      h(SortSelect, { options: SORTS, value: s.id, onChange: setSort })),
    h(ScrollArea, { className: 'min-h-0 flex-1' },
      h('div', { className: 'uqac-body' },
        h(DeleteReport, { lines: report, onClose: () => setReport(null) }),
        isLoading
          ? h(HomeSkeleton, {})
          : error
            ? jsx(ErrorState, { title: 'Projets indisponibles', description: String(error?.message || ''), onRetry: () => refetch() })
            : !projects.length
              ? jsx(EmptyState, {
                title: 'Aucun projet UQAC',
                description: '« + Nouveau projet » ouvre une conversation avec l\u2019agent uqac, qui vous demande le nom et le dossier du projet. Vous pouvez aussi taper /uqac newProject dans une conversation avec lui.'
              })
              : !shown.length
                ? h('div', { className: 'uqac-card uqac-section', style: { alignItems: 'center', textAlign: 'center' } },
                  h('span', { className: 'uqac-strong' }, f.id === 'waiting' && !needle ? 'Aucun projet ne vous attend.' : 'Aucun projet ne correspond.'),
                  h('span', { className: 'uqac-muted uqac-small' }, needle ? `Recherche : « ${search.trim()} » · filtre : ${f.label}` : `Filtre : ${f.label}`),
                  h(Button, { size: 'sm', variant: 'outline', onClick: () => { setSearch(''); setFilter('all') }, children: 'Afficher tous les projets' }))
                : h('div', { className: 'uqac-grid' }, shown.map((p) => h(ProjectCard, { key: p.id, project: p, onOpen: () => onOpen(p) }))))))
}

// ---------------------------------------------------------------------------
// The page: home or a project, keyboard shortcuts
// ---------------------------------------------------------------------------

const isTyping = (target) => !!target?.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"], [role="dialog"], [role="listbox"], [role="menu"]')

function UqacPage() {
  useStyles()
  const query = useQuery({ queryKey: [ID, 'projects'], queryFn: () => backendFetch('/projects'), refetchInterval: 30000 })
  const saved = readStore('sessionStorage', 'uqac-view', {})
  const [view, setView] = useState(saved.view === 'project' && saved.projectId ? saved : { view: 'home', projectId: null, tab: 'dashboard' })
  const [search, setSearch] = useState('')
  const [filter, setFilterState] = useState(() => readStore('localStorage', 'uqac-home-filter', 'all'))
  const [sort, setSortState] = useState(() => readStore('localStorage', 'uqac-home-sort', 'recent'))
  const [report, setReport] = useState(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const rootRef = useRef(null)
  const searchRef = useRef(null)
  const setFilter = (v) => { setFilterState(v); writeStore('localStorage', 'uqac-home-filter', v) }
  const setSort = (v) => { setSortState(v); writeStore('localStorage', 'uqac-home-sort', v) }
  const go = (next) => {
    setView(next)
    setMenuOpen(false)
    writeStore('sessionStorage', 'uqac-view', next)
  }
  const projects = query.data?.projects || []
  const project = view.view === 'project' ? projects.find((p) => p.id === view.projectId) : null
  // A project that is gone (deleted elsewhere) sends the page back home once the list is loaded
  useEffect(() => {
    if (view.view === 'project' && query.data && !project) go({ view: 'home', projectId: null, tab: 'dashboard' })
  }, [view.view, query.data, project])
  useEffect(() => {
    if (!document.activeElement || document.activeElement === document.body) rootRef.current?.focus({ preventScroll: true })
  }, [view.view, view.projectId])

  const openProject = (p) => go({ view: 'project', projectId: p.id, tab: 'dashboard' })
  const goHome = () => {
    stopPlayer()
    go({ view: 'home', projectId: null, tab: 'dashboard' })
    setTimeout(() => rootRef.current?.focus({ preventScroll: true }), 0)
  }

  function onKeyDown(e) {
    if (e.defaultPrevented || e.altKey || e.metaKey) return
    const typing = isTyping(e.target)
    if (e.ctrlKey) {
      if ((e.key === 'k' || e.key === 'K') && view.view === 'home') {
        e.preventDefault()
        searchRef.current?.focus()
      }
      return
    }
    if (typing) return
    if (e.key === 'Escape') {
      if (menuOpen) return setMenuOpen(false)
      if (player.key) return stopPlayer()
      if (view.view === 'project') { e.preventDefault(); goHome() }
      return
    }
    if (view.view === 'home') {
      if (e.key === '/') {
        e.preventDefault()
        searchRef.current?.focus()
      }
      return
    }
    if (/^[0-6]$/.test(e.key)) {
      e.preventDefault()
      go({ ...view, tab: e.key === '0' ? 'dashboard' : e.key })
    } else if ((e.key === 'r' || e.key === 'R') && project) {
      e.preventDefault()
      resume(project)
    }
  }

  return h('div', { ref: rootRef, tabIndex: -1, className: 'uqac-page flex h-full min-h-0 flex-col', onKeyDown },
    view.view === 'project' && project
      ? h(ProjectView, {
        key: project.id,
        project,
        tab: view.tab || 'dashboard',
        setTab: (tab) => go({ ...view, tab }),
        onBack: goHome,
        menuOpen,
        setMenuOpen,
        onDeleted: (lines) => {
          setReport(lines)
          goHome()
        }
      })
      : view.view === 'project' && query.isLoading
        ? h('div', { className: 'flex justify-center p-8' }, jsx(GlyphSpinner, {}))
        : h(Home, { query, onOpen: openProject, search, setSearch, filter, setFilter, sort, setSort, searchRef, report, setReport }))
}

// ---------------------------------------------------------------------------
// Plugin Registration
// ---------------------------------------------------------------------------

export default {
  id: ID,
  name: 'UQAC Projets',
  description: 'Projets UQAC : l\u2019accueil de vos projets, puis pour chacun un tableau de bord et ses phases LGGRI, avec leurs tableaux kanban.',
  register(ctx) {
    pluginCtx = ctx
    ctx.registerMany([
      { id: 'page', area: ROUTES_AREA, data: { path: ROUTE }, render: () => jsx(UqacPage, {}) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, order: 45, data: { path: ROUTE, label: 'UQAC Projets', codicon: 'checklist' } }
    ])
    ctx.onDispose(() => {
      stopPlayer()
      pluginCtx = null
      queryClient.invalidateQueries({ queryKey: [ID] })
    })
  }
}
