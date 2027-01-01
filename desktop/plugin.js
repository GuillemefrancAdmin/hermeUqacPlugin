/**
 * UQAC Projets — Hermes Desktop page of the uqac-project-management plugin (it replaces Projects Hub for UQAC projects).
 *
 * Sidebar « UQAC Projets » (/uqac-projets), three views in one route (page state, kept in sessionStorage):
 *  - Home: the UQAC projects (AGENTS.md « Type : UQAC ») as cards or as a table (« Cartes » / « Liste »), each with
 *    a ring of the steps done in its phase, its next action, « En attente de vous », how much is « À préciser », its
 *    deliverable, the last activity and « Reprendre »; above them « À faire aujourd'hui » (TodaySection); search (name or folder), filter (Tous, En attente de vous, En cours, Terminés) and
 *    sort (Activité récente, Nom, Phase; a table's column title sorts too), or on one time axis (« Portefeuille »), the filter, sort and layout kept in
 *    localStorage. Data: GET /projects.
 *  - « Versions et mises à jour » (button with a status dot at the top of the home, InstallationPage): what is about this Hermes and not
 *    about a project: versions, agents, plugins, updates. The home shows an alert when it needs the user. Data: GET /setup.
 *  - Project: « ← Projets », name, status badge, a line of facts (promoteur, created, last activity,
 *    latest deliverable), a « ⋯ » menu (Ouvrir le dossier, Ouvrir the latest deliverable, Recommencer
 *    la phase, Supprimer), « Tableau de bord » and the six phases, what the phase is for and what to do
 *    now, « Reprendre » (ProjectHero), then the dashboard: tiles, « Avancement » (full width), the main work on the left (2/3),
 *    the context on the right (1/3), and folded cards below (DASHBOARD). Data: GET /workspace/{id}/phases.
 *  - Phase (from the header): the same dashboard scoped to the phase, with « Avancement de la phase » (its steps as a
 *    checklist with their gate, files and audio, or its kanban board drawn like Hermes's Kanban page), the agent's
 *    resume note, « SourceBook de la phase » and « Recommencer cette phase à zéro » (folded). To show more, add a
 *    component to DASHBOARD.phase.
 * The « Tableau de bord » tab has five views (VIEWS): Résumé (what to do now, the phases, the deliverables), À préciser
 * (what the latest deliverable leaves unknown, to fill in), Relecture (its text, corrections, approval), Solutions
 * (the options side by side) and Détails (activity, audio, SourceBook, history).
 * Sidebar: the entry counts what waits for the user, with Windows notifications (watchProjects).
 * Every page of a project starts with one header (ProjectHero): the project, then the six phases on a wave (they are the
 * tabs), then the phase shown. It scrolls with the page.
 * Icons: one inline line-icon set (ICONS, Icon), no emoji. Colours: the states take the theme's (--uqac-done, -current,
 * -attention); a phase's colour tints the header, bars and buttons (uqac-tint); each phase has its own emblem: shape, colour and icon (PHASE_LOOK, PhaseBadge), each project a badge of its initials
 * (Avatar), each file a type badge (FileType), each section and tile a tinted icon badge.
 * A done step with a spoken summary plays it in the page (« Écouter »: GET /workspace/{id}/audio, one at a time;
 * over 20 MB or on request it opens in Windows: POST /workspace/{id}/open, what « audio »).
 * « Nouveau projet » / « Reprendre »: open a chat with the uqac agent (host.newChat) and send /uqac newProject or
 * /uqac resume <dossier> in it (host.composer.submit); when the app cannot, the command is copied to the clipboard.
 * « Supprimer »: GET /workspace/{id}/delete-plan, the user types the project's name, then POST /workspace/{id}/delete.
 * Keyboard (outside fields and dialogs): / or Ctrl+K search, Esc back (stops the audio first), 0 dashboard,
 * 1–6 a phase, R resume.
 * Celebration: a phase finished since the last visit, once (useApprovedPhase, kept in localStorage).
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
  const call = (where) => pluginCtx.rest(where, { timeoutMs: 12000, ...options })
  let res
  try {
    res = await call(path)
  } catch (e) {
    // Hermes 1.1.1 cannot start the plugins of an agent other than the default one: the request never reached
    // the plugin, so it is safe to send it again, to the default agent's copy, which reads every agent's projects.
    if (!backendMessage(e).includes("could not run in this profile's plugin host")) throw new Error(backendMessage(e))
    try {
      res = await call(`${path}${path.includes('?') ? '&' : '?'}profile=current`)
    } catch (again) {
      throw new Error(backendMessage(again))
    }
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
 --uqac-ink-wash:color-mix(in srgb,var(--ui-text-primary,#888) 6%,transparent);
 --uqac-card:var(--ui-bg-elevated,var(--ui-bg-card,Canvas));--uqac-radius:14px;
 --uqac-shadow:0 1px 2px rgba(15,20,35,.05),0 8px 24px -10px rgba(15,20,35,.14);--uqac-shadow-up:0 2px 4px rgba(15,20,35,.06),0 16px 34px -12px rgba(15,20,35,.24);
 position:relative;
 color:var(--ui-text-primary);outline:none;font-size:13px}
.uqac-page *{box-sizing:border-box}
/* A phase's colour on what is inside: --hue itself, darker under white text, and mixed with the ink for text */
.uqac-tint{--hue-deep:color-mix(in srgb,var(--hue) 74%,#000);--hue-ink:color-mix(in srgb,var(--hue) 68%,var(--ui-text-primary,#888));--uqac-fill:var(--hue)}
/* On a very wide window the page keeps a readable width */
.uqac-page>div>.uqac-header,.uqac-page>div>.uqac-toolbar,.uqac-body{width:100%;max-width:1640px;margin-left:auto;margin-right:auto}
/* Radix ScrollArea lays its content out as a table, which lets a wide kanban widen the whole column */
.uqac-page [data-radix-scroll-area-viewport]>div{display:block!important;min-width:0!important}
.uqac-header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;padding:20px 24px 16px}
.uqac-h1{font-size:22px;font-weight:650;letter-spacing:-.01em;line-height:1.2;margin:0}
.uqac-sub{font-size:12px;color:var(--ui-text-tertiary);margin-top:4px}
.uqac-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:0 24px 14px}
.uqac-body{padding:4px 24px 32px;display:flex;flex-direction:column;gap:18px;container-type:inline-size}
.uqac-card{background:var(--uqac-card);border:1px solid color-mix(in srgb,var(--uqac-line) 65%,transparent);border-radius:var(--uqac-radius);box-shadow:var(--uqac-shadow)}
.uqac-grid{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(min(100%,400px),1fr))}
.uqac-pcard{display:flex;flex-direction:column;gap:16px;padding:20px;cursor:pointer;text-align:left;position:relative;overflow:hidden;transition:box-shadow .18s ease-out,transform .18s ease-out}
.uqac-pcard::before{content:'';position:absolute;inset:0 0 auto;height:4px;background:linear-gradient(90deg,var(--hue),color-mix(in srgb,var(--hue) 45%,transparent))}
.uqac-pcard:hover{box-shadow:var(--uqac-shadow-up);transform:translateY(-2px)}
.uqac-focus:focus-visible,.uqac-pcard:focus-visible,.uqac-link:focus-visible{outline:2px solid var(--uqac-current);outline-offset:2px}
.uqac-pname{font-size:16px;font-weight:600;line-height:1.25;margin:0;word-break:break-word;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.uqac-row-between{display:flex;align-items:center;justify-content:space-between;gap:8px}
.uqac-tiles{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr))}
.uqac-tile{padding:16px;display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 14px;align-items:center;min-width:0;text-align:left;font:inherit;color:inherit}
.uqac-tile>div{display:flex;flex-direction:column;gap:2px;min-width:0}
button.uqac-tile{cursor:pointer;transition:box-shadow .18s ease-out,transform .18s ease-out}
button.uqac-tile:hover{box-shadow:var(--uqac-shadow-up);transform:translateY(-1px)}
.uqac-tile-label{display:flex;align-items:center;gap:6px;font-size:11px;font-weight:500;color:var(--ui-text-tertiary)}
.uqac-tile-value{font-size:20px;font-weight:650;font-variant-numeric:tabular-nums;line-height:1.25;word-break:break-word}
.uqac-tile-value.is-waiting{color:var(--uqac-attention)}
.uqac-tile-note{font-size:11px;color:var(--ui-text-tertiary);overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.uqac-aud-phase{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--ui-text-tertiary);padding:10px 0 2px}
.uqac-aud-row{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-top:1px solid var(--uqac-line)}
.uqac-aud-num{flex:0 0 28px;height:28px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;background:color-mix(in srgb,var(--uqac-done) 16%,transparent);color:var(--uqac-done)}
.uqac-aud-text{font-size:12px;line-height:1.45;color:var(--ui-text-secondary);white-space:pre-line}
.uqac-aud-text.is-short{overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
.uqac-aud-side{flex:0 0 auto;display:flex;flex-direction:column;align-items:flex-end;gap:4px;min-width:150px}
.uqac-section{padding:18px 20px;display:flex;flex-direction:column;gap:14px;min-width:0}
.uqac-section-head{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:20px;flex-wrap:wrap}
.uqac-section-title{display:inline-flex;align-items:center;gap:9px;font-size:14px;font-weight:650;margin:0}
.uqac-section-title>.uqac-ico{color:var(--ui-text-tertiary)}
.uqac-fold{display:inline-flex;align-items:center;gap:7px;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer}
.uqac-fold>.uqac-ico{color:var(--ui-text-tertiary)}
.uqac-fold .uqac-chev{transition:transform .15s ease-out}
.uqac-fold[aria-expanded="false"] .uqac-chev{transform:rotate(-90deg)}
.uqac-rows{display:flex;flex-direction:column}
.uqac-rows>*+*{border-top:1px solid color-mix(in srgb,var(--uqac-line) 65%,transparent)}
.uqac-row{display:flex;gap:10px;align-items:flex-start;padding:10px 0;font-size:12px;min-width:0}
.uqac-rows>.uqac-row:first-child{padding-top:0}
.uqac-rows>.uqac-row:last-child{padding-bottom:0}
.uqac-label{width:120px;flex-shrink:0;color:var(--ui-text-tertiary)}
.uqac-grow{flex:1;min-width:0;word-break:break-word}
.uqac-muted{color:var(--ui-text-tertiary)}
.uqac-soft{color:var(--ui-text-secondary)}
.uqac-small{font-size:11px}
.uqac-strong{font-weight:600}
.uqac-chip{display:inline-flex;align-items:center;gap:5px;font-size:11px;line-height:1;padding:4px 9px;border-radius:999px;border:1px solid transparent;background:var(--uqac-ink-wash);white-space:nowrap;color:var(--ui-text-secondary)}
.uqac-chip.is-waiting{color:var(--uqac-attention);background:color-mix(in srgb,#f59e0b 20%,transparent)}
.uqac-chip.is-done{color:var(--uqac-done);background:color-mix(in srgb,var(--uqac-done) 10%,transparent)}
.uqac-chip.is-current{color:var(--uqac-current);background:color-mix(in srgb,var(--uqac-current) 10%,transparent)}
.uqac-dot{width:7px;height:7px;border-radius:50%;display:inline-block;background:currentColor;flex-shrink:0}
.uqac-bar{height:6px;border-radius:999px;background:var(--uqac-line);overflow:hidden;width:100%}
.uqac-bar>span{display:block;height:100%;border-radius:999px;background:var(--uqac-fill,var(--uqac-current));transition:width .5s ease-out;animation:uqac-fill .7s ease-out}
.uqac-bar.is-done>span{background:var(--uqac-done)}
.uqac-mini{display:flex;align-items:center;gap:3px}
.uqac-mini>span{height:5px;flex:1;border-radius:3px;background:var(--uqac-line)}
.uqac-mini>span.is-done{background:var(--hue)}
.uqac-mini>span.is-current{background:linear-gradient(90deg,var(--hue) 50%,color-mix(in srgb,var(--hue) 30%,transparent) 50%)}
.uqac-stepper{display:flex;align-items:center;gap:2px;overflow-x:auto;padding:2px 0}
.uqac-view-tab{border:1px solid transparent;background:none;border-radius:999px;padding:6px 13px;font:inherit;font-size:12px;color:var(--ui-text-secondary);cursor:pointer;white-space:nowrap}
.uqac-view-tab:hover{background:var(--uqac-ink-wash)}
.uqac-view-tab.is-selected{color:var(--hue-ink,var(--ui-text-primary));font-weight:600;background:color-mix(in srgb,var(--hue,var(--uqac-current)) 14%,transparent)}
.uqac-link{background:none;border:0;padding:0;font:inherit;font-size:12px;color:var(--ui-text-secondary);cursor:pointer}
.uqac-link:hover{color:var(--ui-text-primary);text-decoration:underline}
.uqac-menu-wrap{position:relative}
.uqac-menu{position:absolute;right:0;top:calc(100% + 4px);z-index:50;min-width:240px;padding:4px;background:var(--ui-bg-elevated,var(--ui-bg-card,#fff));border:1px solid var(--uqac-line-strong);border-radius:var(--portal-radius-floating,8px);box-shadow:0 8px 24px rgba(0,0,0,.18)}
.uqac-menu-item{display:block;width:100%;text-align:left;background:none;border:0;padding:7px 10px;border-radius:5px;font:inherit;font-size:12px;color:var(--ui-text-primary);cursor:pointer}
.uqac-menu-item:hover,.uqac-menu-item:focus-visible{background:var(--uqac-ink-wash);outline:none}
.uqac-menu-item.is-danger{color:var(--uqac-danger)}
.uqac-menu-sep{height:1px;background:var(--uqac-line);margin:4px 2px}
.uqac-eyebrow{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--ui-text-tertiary)}
.uqac-tl-icon{width:22px;height:22px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;flex-shrink:0;background:var(--uqac-ink-wash);color:var(--ui-text-secondary)}
.uqac-tl-icon.is-step{color:var(--uqac-done)}
.uqac-tl-icon.is-version{color:var(--uqac-current)}
.uqac-skel{border-radius:6px;background:var(--uqac-ink-wash);animation:uqac-pulse 1.4s ease-in-out infinite}
@keyframes uqac-pulse{50%{opacity:.45}}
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
.uqac-people td{width:55%;padding:5px 8px;font-size:11.5px;line-height:1.4;overflow-wrap:anywhere}
.uqac-people td+td{width:45%}
.uqac-people .uqac-chip{font-size:10px;padding:2px 7px}
.uqac-person-duty{display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px}
.uqac-people .uqac-people-group{padding-top:8px;font-weight:600;color:var(--ui-text-secondary)}
.uqac-person{display:flex;gap:8px;align-items:flex-start;min-width:0}
.uqac-person-none{display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;width:20px;height:20px;border-radius:6px;border:1px dashed var(--uqac-line);color:var(--ui-text-tertiary)}
.uqac-ico{flex-shrink:0;display:inline-block}
.uqac-inl{display:inline-flex;align-items:center;gap:6px;min-width:0}
.uqac-stack{display:flex;flex-direction:column;gap:10px;min-width:0}
/* Project header: back link, name and badges, facts */
.uqac-back{display:inline-flex;align-items:center;gap:4px}
.uqac-header.is-project{flex-direction:column;align-items:stretch;flex-wrap:nowrap;gap:8px;padding:14px 24px 10px}
.uqac-facts{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:12px;color:var(--ui-text-secondary);margin-top:4px}
.uqac-fact{display:inline-flex;align-items:center;gap:6px;min-width:0;max-width:100%}
.uqac-fact>.uqac-ico{color:var(--ui-text-tertiary)}
.uqac-fact>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* The header of a project's pages: the project on a sky in the phase's colours, a wave that carries the six phases, the
   phase shown under it. --sky is the phase's colour there, --before and --after its neighbours'. */
.uqac-hero{position:relative;flex-shrink:0;border-radius:28px;background:var(--uqac-card);box-shadow:0 20px 48px -26px color-mix(in srgb,var(--hue) 70%,transparent)}
.uqac-hero-sky{position:relative;color:#fff;padding:26px 30px 0;border-radius:28px;background:radial-gradient(60% 90% at 62% 104%,rgba(255,255,255,.17),transparent 70%),linear-gradient(102deg in oklab,var(--before),var(--sky) 52%,var(--after))}
.uqac-hero:not(.is-compact)>.uqac-hero-sky{border-radius:28px 28px 0 0}.uqac-hero:not(.is-compact) .uqac-hero-sea>svg{border-radius:0}
.uqac-hero-top{position:relative;z-index:3;display:flex;align-items:flex-start;gap:16px}
.uqac-hero-id{flex:1;min-width:0;display:flex;flex-direction:column;gap:6px}
.uqac-hero-name{display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap}
.uqac-hero h1{margin:0;font-size:27px;font-weight:700;letter-spacing:-.022em;line-height:1.15;overflow-wrap:anywhere}
.uqac-hero-sky .uqac-avatar{border:1px solid rgba(255,255,255,.4)}
.uqac-hero-sky .uqac-facts,.uqac-hero-sky .uqac-fact>.uqac-ico{color:rgba(255,255,255,.9)}
.uqac-hero-sky .uqac-chip{background:rgba(255,255,255,.2);color:#fff}.uqac-hero-sky .uqac-chip.is-waiting{background:#ffe2ad;color:#7a3d00}
.uqac-hero-act{display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.uqac-hero-btn,.uqac-hero .uqac-goal-play{display:inline-flex;align-items:center;gap:6px;padding:6px 14px;border-radius:999px;border:1px solid var(--uqac-line-strong);background:transparent;color:var(--ui-text-primary);font:inherit;font-size:12px;font-weight:600;white-space:nowrap;cursor:pointer;transition:background-color .15s ease-out,transform .15s ease-out}
.uqac-hero-btn:hover{transform:translateY(-1px)}
.uqac-hero-btn:not(.is-main):hover{background:var(--uqac-ink-wash)}
.uqac-hero-btn.is-main{background:var(--hue-deep);border-color:transparent;color:#fff}
.uqac-hero-sky .uqac-hero-btn,.uqac-hero-sky .uqac-goal-play,.uqac-hero-sky .uqac-menu-wrap>button{background:rgba(255,255,255,.13)!important;border:1px solid rgba(255,255,255,.4)!important;color:#fff!important}
.uqac-hero-sky .uqac-hero-btn:hover,.uqac-hero-sky .uqac-goal-play:hover{background:rgba(255,255,255,.24)!important}
.uqac-hero-sky .uqac-hero-btn.is-main{background:#fff!important;color:#2b2466!important}
.uqac-hero-sea{position:relative;height:158px;margin:0 -30px}
.uqac-hero-sea>svg{position:absolute;inset:0;width:100%;height:100%;border-radius:0 0 28px 28px}
.uqac-hero-stop{position:absolute;z-index:1;transform:translate(-50%,-50%);display:flex;padding:0;background:none;border:0;border-radius:12px;color:var(--ui-text-secondary);font:inherit;font-size:12px;cursor:pointer}
.uqac-hero-stop>b{position:absolute;top:calc(100% + 6px);left:50%;transform:translateX(-50%);white-space:nowrap;font-weight:600}
.uqac-hero-stop:hover>b{color:var(--ui-text-primary)}
.uqac-hero-stop.is-on>b{font-size:13.5px;color:var(--hue-ink)}
.uqac-hero-em{position:relative;display:inline-flex}
.uqac-hero-em>svg{transition:width .35s cubic-bezier(.3,1.3,.5,1),height .35s cubic-bezier(.3,1.3,.5,1)}
.uqac-hero-em.is-later>svg{filter:saturate(.5) brightness(1.3) contrast(.85)}
.uqac-hero-mark{position:absolute;right:-6px;bottom:-5px;width:16px;height:16px;border-radius:50%;display:grid;place-items:center;background:#0f6b4a;color:#fff;border:1.5px solid #fff;font-size:10px;font-weight:800}
.uqac-hero-mark.is-waiting{background:#f5a524;color:#4a2600}
.uqac-hero-phase{display:flex;align-items:center;gap:14px 22px;flex-wrap:wrap;padding:8px 30px 24px}
.uqac-hero-text{flex:1;min-width:min(100%,320px);display:flex;flex-direction:column;gap:4px}
.uqac-hero-text h2{margin:0;font-size:20px;font-weight:680;letter-spacing:-.012em}
.uqac-hero-over{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;color:var(--ui-text-secondary)}
.uqac-hero-now{margin-top:4px}.uqac-hero-now>span,.uqac-hero-note{color:var(--ui-text-secondary)}
.uqac-hero-note{font-size:12.5px;line-height:1.5;max-width:90ch}
.uqac-hero-steps{width:190px;display:flex;flex-direction:column;gap:6px;font-size:12px;color:var(--ui-text-secondary);font-variant-numeric:tabular-nums}
@container (max-width:860px){.uqac-hero-stop:not(.is-on)>b{display:none}}
@container (max-width:560px){.uqac-hero-top{flex-wrap:wrap}.uqac-hero-stop:not(.is-on) .uqac-emblem{width:28px;height:28px}}
.uqac-goal{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;font-size:13px;line-height:1.5}
.uqac-goal p{margin:0;max-width:90ch}.uqac-goal strong{font-weight:650}
.uqac-goal-play{flex-shrink:0;padding:2px 10px;border-radius:999px;border:1px solid var(--ui-stroke-secondary);background:transparent;color:inherit;font:inherit;font-size:11.5px;font-weight:600;cursor:pointer}
.uqac-goal-play:hover{background:color-mix(in srgb,var(--ui-base) 7%,transparent)}
.uqac-where{font-size:11.5px;font-weight:600;color:var(--ui-text-tertiary)}
.uqac-hero-title{font-size:15px;font-weight:600;line-height:1.3}
/* Dashboard: main work on the left, context on the right; one column when narrow */
.uqac-layout{display:grid;gap:18px;grid-template-columns:minmax(0,2fr) minmax(280px,1fr);align-items:start}
@container (max-width:920px){.uqac-layout{grid-template-columns:minmax(0,1fr)}}
.uqac-col{display:flex;flex-direction:column;gap:18px;min-width:0}
.tone-done{--tone:var(--uqac-done)}.tone-current{--tone:var(--uqac-current)}.tone-upcoming{--tone:var(--uqac-line-strong)}.tone-waiting{--tone:var(--uqac-attention)}
/* « Versions et mises à jour »: the state of this Hermes on the home (tone-…) */
.uqac-setup-dot{width:8px;height:8px;border-radius:50%;background:var(--tone);flex-shrink:0}
.uqac-setup-alert{display:flex;align-items:center;gap:12px;padding:12px 16px;border-color:var(--uqac-attention)}
.uqac-setup-alert>svg{color:var(--uqac-attention);flex-shrink:0}
/* « Avancement »: the phases as stops on one line, each in its colour, the later ones faded */
.uqac-path{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));list-style:none;margin:0;padding:8px 0 2px}
.uqac-stop{position:relative;display:flex;flex-direction:column;align-items:center;gap:8px;padding:0 6px;text-align:center;font-size:11.5px;line-height:1.35;min-width:0}
.uqac-stop:not(:last-child)::after{content:'';position:absolute;left:50%;top:32px;width:100%;height:4px;background:var(--uqac-line)}
.uqac-stop.is-done:not(:last-child)::after{background:linear-gradient(90deg,var(--hue),var(--next))}
.uqac-stop-open{display:flex;flex-direction:column;align-items:center;gap:8px;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer;border-radius:10px;max-width:100%}
.uqac-stop-mark{position:relative;z-index:1;width:68px;height:68px;display:flex;align-items:center;justify-content:center}
.uqac-stop-mark::before{content:'';position:absolute;inset:7px;border-radius:50%;background:var(--uqac-card)}
.uqac-stop-mark>.uqac-emblem{position:relative;transition:transform .18s ease-out}
.uqac-stop-open:hover .uqac-emblem{transform:scale(1.08)}
.uqac-stop.is-current .uqac-stop-mark::before{inset:0;box-shadow:inset 0 0 0 3px var(--hue),0 0 0 5px color-mix(in srgb,var(--hue) 20%,transparent)}
.uqac-stop.is-upcoming .uqac-emblem{filter:grayscale(.85) opacity(.42)}
.uqac-stop-check{position:absolute;right:8px;bottom:8px;width:19px;height:19px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#fff;background:var(--uqac-done);box-shadow:0 0 0 2.5px var(--uqac-card)}
.uqac-stop-name{font-size:13px;font-weight:650;line-height:1.25}
.uqac-stop.is-upcoming .uqac-stop-name{color:var(--ui-text-tertiary);font-weight:550}
.uqac-stop.is-current .uqac-stop-name{color:var(--hue-ink)}
.uqac-stop .uqac-bar{max-width:120px}
.uqac-stop-text{display:flex;flex-direction:column;align-items:center;gap:4px;min-width:0;max-width:100%;color:var(--ui-text-secondary)}
@container (max-width:860px){.uqac-path{grid-template-columns:minmax(0,1fr);gap:14px}.uqac-stop{flex-direction:row;text-align:left;gap:14px;align-items:center;padding:0}
 .uqac-stop:not(:last-child)::after{left:32px;top:50%;width:4px;height:calc(100% + 14px)}.uqac-stop-open{flex-direction:row;gap:14px;text-align:left;flex:1;min-width:0}.uqac-stop-text{align-items:flex-end;text-align:right;flex:0 1 auto}}
.uqac-path.is-steps{grid-template-columns:repeat(var(--stops),minmax(0,1fr))}
.uqac-path.is-steps .uqac-stop-mark{width:56px;height:56px}
.uqac-path.is-steps .uqac-stop:not(:last-child)::after{top:26px}
.uqac-path.is-steps .uqac-stop-check{right:2px;bottom:2px;width:17px;height:17px}
.uqac-path.is-steps .uqac-stop-name{font-size:12px}
.uqac-path.is-steps .uqac-sum-actions{justify-content:center;max-width:100%;gap:2px 4px}
.uqac-path.is-steps .uqac-audio{justify-content:center}
.uqac-stop-open:disabled{cursor:default}
.uqac-stop-num{position:relative;width:38px;height:38px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:15px;font-weight:700;color:#fff;background:linear-gradient(145deg,color-mix(in srgb,var(--hue) 78%,#fff),var(--hue))}
.uqac-stop.is-upcoming .uqac-stop-num{color:var(--ui-text-tertiary);background:var(--uqac-ink-wash);box-shadow:inset 0 0 0 1.5px var(--uqac-line-strong)}
.uqac-stop-sums.is-open{border-color:var(--hue);color:var(--hue-ink);background:color-mix(in srgb,var(--hue) 10%,transparent)}
/* Under the line: the summaries of one phase, to read or to hear, step by step */
.uqac-sums{margin-top:12px;padding:12px 14px 6px;border:1px solid color-mix(in srgb,var(--hue) 34%,var(--uqac-line));border-radius:10px;background:color-mix(in srgb,var(--hue) 5%,transparent)}
.uqac-sums-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:6px}
.uqac-sums-title{margin:0;font-size:13px;font-weight:650;color:var(--hue-ink)}
.uqac-sums-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:28px;list-style:none;margin:0;padding:0}
.uqac-sum{display:flex;align-items:center;gap:10px;min-width:0;min-height:42px;padding:5px 0;border-top:1px solid var(--uqac-line)}
.uqac-sum.is-phase{grid-column:1/-1}
.uqac-sum>.uqac-stepicon{flex-shrink:0}
.uqac-stepicon.tone-phase{background:var(--hue);border-color:var(--hue);color:#fff}
.uqac-sum-title{flex:1;min-width:0;font-size:12.5px;line-height:1.35}
.uqac-sum.is-phase .uqac-sum-title{font-weight:650}
.uqac-sum-actions{display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:4px 8px;flex-shrink:0;max-width:75%}
@container (max-width:860px){.uqac-path.is-steps{grid-template-columns:minmax(0,1fr)}.uqac-path.is-steps .uqac-stop:not(:last-child)::after{left:26px;top:50%}.uqac-path.is-steps .uqac-sum-actions,.uqac-path.is-steps .uqac-audio{justify-content:flex-end}}
@container (max-width:860px){.uqac-sums-list{grid-template-columns:minmax(0,1fr)}}
/* The home: a ring per project, what to do today */
.uqac-ring{position:relative;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0}
.uqac-ring>svg:first-child{position:absolute;inset:0;transform:rotate(-90deg)}
.uqac-ring-track,.uqac-ring-fill{fill:none;stroke-width:7}
.uqac-ring-track{stroke:var(--uqac-line)}
.uqac-ring-fill{stroke:var(--hue);stroke-linecap:round;transition:stroke-dasharray .5s ease-out;animation:uqac-ring .8s ease-out}
.uqac-next{display:flex;flex-direction:column;gap:3px;padding:11px 14px;border-radius:10px;background:color-mix(in srgb,var(--hue) 8%,transparent)}
.uqac-next.is-waiting{background:color-mix(in srgb,#f59e0b 16%,transparent)}
.uqac-next>span:first-child{font-size:11px;font-weight:600;color:var(--hue-ink)}
.uqac-next.is-waiting>span:first-child{color:var(--uqac-attention)}
.uqac-next>span:last-child{font-size:13px;font-weight:550;line-height:1.35}
.uqac-today{padding:18px 20px;display:flex;flex-direction:column;gap:6px}
.uqac-today-row{display:flex;align-items:center;gap:14px;padding:9px 0;min-width:0}
.uqac-today-row+.uqac-today-row{border-top:1px solid color-mix(in srgb,var(--uqac-line) 65%,transparent)}
.uqac-today-open{display:flex;align-items:center;gap:14px;flex:1;min-width:0;background:none;border:0;padding:0;font:inherit;color:inherit;text-align:left;cursor:pointer;border-radius:8px}
.uqac-today-open>span:last-child{display:flex;flex-direction:column;gap:2px;min-width:0}
/* A phase approved: a card and paper pieces falling for a moment */
.uqac-party{position:absolute;inset:0;z-index:60;overflow:hidden;pointer-events:none;display:flex;justify-content:center;align-items:flex-start;padding-top:86px}
.uqac-party-card{pointer-events:auto;display:flex;align-items:center;gap:16px;padding:18px 22px;max-width:min(480px,90%);background:var(--uqac-card);border-radius:18px;border:1px solid color-mix(in srgb,var(--hue) 45%,transparent);box-shadow:0 24px 60px -18px rgba(10,14,30,.45);animation:uqac-pop .45s cubic-bezier(.2,1.3,.4,1)}
.uqac-party-card b{font-size:16px}
.uqac-paper-bit{position:absolute;top:-14px;width:8px;height:13px;border-radius:2px;opacity:0;animation:uqac-fall 2.6s cubic-bezier(.3,.2,.6,1) forwards}
@keyframes uqac-fall{0%{opacity:1;transform:translate3d(0,0,0) rotate(0)}80%{opacity:1}100%{opacity:0;transform:translate3d(var(--dx),78vh,0) rotate(var(--turn))}}
@keyframes uqac-pop{from{opacity:0;transform:translateY(-14px) scale(.94)}}
@keyframes uqac-fill{from{width:0}}
@keyframes uqac-ring{from{stroke-dasharray:0 100}}
/* Steps of a phase, as a checklist */
.uqac-steps{display:flex;flex-direction:column;list-style:none;margin:0;padding:0}
.uqac-steprow{display:grid;grid-template-columns:26px minmax(0,1fr) auto;gap:12px;padding:12px 8px;border-top:1px solid var(--uqac-line);align-items:start;border-radius:6px}
.uqac-steprow:first-child{border-top:0}
.uqac-steprow.is-active{background:color-mix(in srgb,var(--uqac-current) 6%,transparent)}
.uqac-steprow.is-active+.uqac-steprow{border-top-color:transparent}
.uqac-stepicon{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:600;border:1.5px solid var(--uqac-line-strong);color:var(--ui-text-tertiary);font-variant-numeric:tabular-nums}
.uqac-stepicon.tone-done{background:var(--uqac-done);border-color:var(--uqac-done);color:#fff}
.uqac-stepicon.tone-current{border-color:var(--uqac-current);color:var(--uqac-current);box-shadow:0 0 0 3px color-mix(in srgb,var(--uqac-current) 18%,transparent)}
.uqac-stepicon.tone-waiting{border-color:var(--uqac-attention);color:var(--uqac-attention);box-shadow:0 0 0 3px color-mix(in srgb,var(--uqac-attention) 18%,transparent)}
.uqac-step-title{font-size:13px;font-weight:600;line-height:1.3;word-break:break-word}
.uqac-steprow.is-todo .uqac-step-title{color:var(--ui-text-secondary);font-weight:500}
.uqac-step-side{display:flex;flex-direction:column;align-items:flex-end;gap:6px}
.uqac-files{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}
.uqac-file{display:inline-flex;align-items:center;gap:5px;max-width:100%;padding:3px 8px;border:1px solid var(--uqac-line);border-radius:6px;background:none;font:inherit;font-size:11px;color:var(--ui-text-secondary);cursor:pointer}
.uqac-file:hover{border-color:var(--uqac-line-strong);color:var(--ui-text-primary);background:var(--uqac-ink-wash)}
.uqac-file>.uqac-ico{color:var(--ui-text-tertiary)}
.uqac-file>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.uqac-gate{display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:2px}
.uqac-gate-item{display:inline-flex;align-items:center;gap:4px;font-size:11px;color:var(--ui-text-tertiary)}
.uqac-gate-item.is-ok{color:var(--uqac-done)}
/* Empty states, icon toggles, the projects table */
.uqac-empty{display:flex;align-items:center;gap:10px;padding:12px 14px;border:1px dashed var(--uqac-line);border-radius:8px;color:var(--ui-text-tertiary);font-size:12px;line-height:1.4}
.uqac-empty>.uqac-ico{opacity:.8}
.uqac-toggle{display:inline-flex;border:1px solid var(--uqac-line-strong);border-radius:var(--portal-radius-control,6px);overflow:hidden}
.uqac-toggle>button{display:inline-flex;align-items:center;gap:5px;background:none;border:0;padding:5px 9px;font:inherit;font-size:12px;color:var(--ui-text-tertiary);cursor:pointer}
.uqac-toggle>button+button{border-left:1px solid var(--uqac-line-strong)}
.uqac-toggle>button:hover{color:var(--ui-text-primary);background:var(--uqac-ink-wash)}
.uqac-toggle>button[aria-pressed="true"]{color:var(--ui-text-primary);background:color-mix(in srgb,var(--uqac-current) 12%,transparent)}
.uqac-toggle>button:focus-visible{outline:2px solid var(--uqac-current);outline-offset:-2px}
.uqac-ptable{overflow-x:auto;padding:0}
.uqac-ptable table{width:100%;border-collapse:collapse;font-size:12px;text-align:left}
.uqac-ptable th{font-size:11px;font-weight:500;color:var(--ui-text-tertiary);padding:10px 12px;white-space:nowrap;border-bottom:1px solid var(--uqac-line)}
.uqac-th{display:inline-flex;align-items:center;gap:4px;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer}
.uqac-th:hover,.uqac-th.is-sorted{color:var(--ui-text-primary)}
.uqac-ptable td{padding:10px 12px;border-top:1px solid var(--uqac-line);vertical-align:middle}
.uqac-ptable tbody tr:first-child td{border-top:0}
.uqac-ptable tbody tr{cursor:pointer}
.uqac-ptable tbody tr:hover td{background:var(--uqac-ink-wash)}
.uqac-ptable tbody tr:focus-visible{outline:2px solid var(--uqac-current);outline-offset:-2px}
.uqac-ptable tbody tr.is-waiting td:first-child{box-shadow:inset 3px 0 0 var(--uqac-attention)}
.uqac-cell-name{font-weight:600;max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* Colour badges: each phase its hue and icon, each project its initials, each file its type */
.uqac-badge{--hue:var(--uqac-current);display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;border-radius:7px;color:var(--hue);background:color-mix(in srgb,var(--hue) 15%,transparent);border:1px solid color-mix(in srgb,var(--hue) 30%,transparent)}
.uqac-badge.is-solid{color:#fff;background:linear-gradient(135deg,var(--hue),color-mix(in srgb,var(--hue) 68%,#000));border-color:transparent;box-shadow:0 1px 2px rgba(0,0,0,.18)}
.uqac-badge.is-dim{filter:saturate(.35);opacity:.75}
.uqac-avatar{--hue:#6366f1;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;border-radius:10px;color:#fff;font-weight:700;letter-spacing:.02em;background:linear-gradient(135deg,var(--hue),color-mix(in srgb,var(--hue) 62%,#000));box-shadow:inset 0 0 0 1px rgba(255,255,255,.14),0 1px 2px rgba(0,0,0,.2);user-select:none}
.uqac-ftype{--hue:#64748b;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;min-width:28px;height:15px;padding:0 4px;border-radius:3px;font-size:8.5px;font-weight:700;letter-spacing:.04em;line-height:1;color:#fff;background:var(--hue)}
.uqac-emblem{flex-shrink:0;display:inline-block;overflow:visible;filter:drop-shadow(0 1px 1.5px rgba(0,0,0,.25))}
.uqac-emblem.is-current{filter:drop-shadow(0 0 3px color-mix(in srgb,var(--uqac-current) 60%,transparent)) drop-shadow(0 1px 1.5px rgba(0,0,0,.25))}
.uqac-emblem.is-dim{filter:grayscale(.7) drop-shadow(0 1px 1.5px rgba(0,0,0,.2));opacity:.7}
/* Motion: tabs fade in, controls ease */
.uqac-fade{animation:uqac-fade .24s ease-out}
@keyframes uqac-fade{from{opacity:0;transform:translateY(8px)}}
.uqac-link,.uqac-view-tab,.uqac-file,.uqac-menu-item,.uqac-toggle>button{transition:background-color .12s ease-out,border-color .12s ease-out,color .12s ease-out}
/* The project's views: « À préciser », « Relecture », « Solutions » */
.uqac-views{display:flex;flex-wrap:wrap;gap:6px}
.uqac-viewbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px}
.uqac-ask{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 16px;align-items:start;padding:9px 0;font-size:12px}
.uqac-rows>.uqac-ask:first-child{padding-top:0}
.uqac-area{height:auto;min-height:32px;padding:7px 10px;line-height:1.45;width:100%;resize:vertical;field-sizing:content}
.uqac-input:focus-visible{outline:2px solid var(--uqac-current);outline-offset:-1px}
.uqac-sendbar{position:sticky;bottom:0;z-index:5;display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;padding:10px 14px;font-size:12px;background:var(--ui-bg-elevated,var(--ui-bg-card,Canvas));border:1px solid var(--uqac-line-strong);border-radius:var(--uqac-radius);box-shadow:var(--uqac-shadow)}
.uqac-review{display:grid;gap:14px;grid-template-columns:minmax(0,1fr) 290px;align-items:start}
.uqac-sticky{position:sticky;top:0;max-height:100vh;overflow-y:auto}
.uqac-paper{padding:22px 26px 28px 40px;font-size:13px;line-height:1.55}
.uqac-dh{margin:18px 0 6px;font-weight:650;line-height:1.3;font-size:13px}
.uqac-dh.is-1{font-size:19px;margin-top:0}.uqac-dh.is-2{font-size:16px;margin-top:26px}.uqac-dh.is-3{font-size:14px}.uqac-dh.is-4{color:var(--ui-text-secondary)}
.uqac-dp,.uqac-ditem{margin:0 0 7px;max-width:78ch}
.uqac-ditem{padding-left:16px;position:relative}
.uqac-ditem::before{content:'';position:absolute;left:4px;top:.65em;width:4px;height:4px;border-radius:50%;background:var(--ui-text-tertiary)}
.uqac-dtable{border-collapse:collapse;font-size:12px;margin:4px 0 12px;min-width:60%}
.uqac-dtable th,.uqac-dtable td{border:1px solid var(--uqac-line);padding:5px 8px;text-align:left;vertical-align:top;min-width:70px}
.uqac-dtable th{font-weight:600;background:var(--uqac-ink-wash)}
.uqac-mark{color:inherit;border-radius:3px;padding:0 3px;background:color-mix(in srgb,var(--uqac-attention) 22%,transparent)}
.uqac-block{position:relative;scroll-margin-top:8px}
.uqac-note-btn{position:absolute;left:-30px;top:0;width:24px;height:24px;display:inline-flex;align-items:center;justify-content:center;border:0;border-radius:6px;background:none;color:var(--ui-text-tertiary);cursor:pointer;opacity:0}
.uqac-block:hover>.uqac-note-btn,.uqac-note-btn:focus-visible,.uqac-block.has-note>.uqac-note-btn{opacity:1}
.uqac-note-btn:hover{background:var(--uqac-ink-wash);color:var(--ui-text-primary)}
@media (hover:none){.uqac-note-btn{opacity:1}}
.uqac-note{display:flex;flex-direction:column;gap:6px;margin:4px 0 12px;padding:8px 10px;border-radius:6px;background:color-mix(in srgb,var(--uqac-current) 8%,transparent)}
.uqac-note.is-kept{flex-direction:row;align-items:flex-start;width:100%;border:0;font:inherit;font-size:12px;text-align:left;color:var(--ui-text-primary);cursor:pointer;white-space:pre-wrap;overflow-wrap:anywhere}
.uqac-checkline{display:flex;align-items:flex-start;gap:7px;font-size:12px;color:var(--uqac-attention)}
.uqac-checkline>.uqac-ico{margin-top:2px}
.uqac-checkline>.uqac-grow{color:var(--ui-text-primary)}
.uqac-checkline.is-ok{color:var(--uqac-done)}
.uqac-outline{gap:5px}
.uqac-outline .uqac-link{text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex-shrink:0}
.uqac-compare{overflow-x:auto}
.uqac-compare table{border-collapse:separate;border-spacing:0;font-size:12px;line-height:1.45}
.uqac-compare th,.uqac-compare td{padding:10px 12px;text-align:left;vertical-align:top;min-width:200px;max-width:300px;border-bottom:1px solid var(--uqac-line);overflow-wrap:break-word}
.uqac-compare thead th{font-size:13px;font-weight:600}
.uqac-compare tr>:first-child{position:sticky;left:0;z-index:1;min-width:130px;max-width:150px;font-size:12px;font-weight:500;color:var(--ui-text-secondary);background:var(--ui-bg-elevated,var(--ui-bg-card,Canvas));border-right:1px solid var(--uqac-line)}
.uqac-compare .is-best{background:color-mix(in srgb,var(--uqac-done) 7%,transparent)}
.uqac-compare .is-second{background:color-mix(in srgb,var(--uqac-current) 5%,transparent)}
.uqac-compare tbody tr:last-child>*{border-bottom:0}
.uqac-level{display:flex;gap:3px;margin:3px 0 6px}
.uqac-level>span{width:20px;height:5px;border-radius:2px;background:var(--uqac-line)}
.uqac-level>.is-on{background:var(--uqac-current)}
/* The home's « Portefeuille »: one line per project on a shared time axis */
.uqac-folio{padding:18px 20px;overflow-x:auto}
.uqac-folio-grid{min-width:640px;display:grid;grid-template-columns:minmax(170px,240px) minmax(0,1fr) minmax(130px,190px);column-gap:16px}
.uqac-folio-axis{position:relative;height:22px;font-size:11px;color:var(--ui-text-tertiary)}
.uqac-folio-axis>span{position:absolute;white-space:nowrap;padding-left:4px;border-left:1px solid var(--uqac-line)}
.uqac-folio-row{display:contents;cursor:pointer}
.uqac-folio-row>*{border-top:1px solid var(--uqac-line);padding:12px 0;min-width:0}
.uqac-folio-name{background:none;border-width:1px 0 0;font:inherit;text-align:left;color:inherit;cursor:pointer;display:flex;align-items:center;gap:9px}
.uqac-folio-line{position:relative;min-height:46px}
.uqac-folio-bar{position:absolute;top:14px;height:18px;min-width:7px;border-radius:4px;background:var(--hue);box-shadow:0 0 0 1px var(--uqac-card)}
.uqac-folio-bar.is-now{background:repeating-linear-gradient(135deg,var(--hue) 0 6px,color-mix(in srgb,var(--hue) 70%,transparent) 6px 12px)}
.uqac-folio-today{position:absolute;top:0;bottom:0;width:0;border-left:1.5px dashed var(--uqac-current)}
.uqac-folio-due{position:absolute;top:17px;width:11px;height:11px;margin-left:-6px;transform:rotate(45deg);background:var(--uqac-attention);border-radius:2px}
@container (max-width:760px){.uqac-folio-grid{min-width:0;grid-template-columns:minmax(0,1fr) minmax(0,150px)}
 .uqac-folio-grid>span,.uqac-folio-axis{display:none}.uqac-folio-line{grid-column:1/-1}
 .uqac-folio-row{display:grid;grid-column:1/-1;grid-template-columns:subgrid;border-top:1px solid var(--uqac-line);padding:10px 0}
 .uqac-folio-row>*{border-top:0;padding:4px 0}.uqac-folio-line{order:3;min-height:30px}.uqac-folio-bar{top:6px}.uqac-folio-due{top:9px}}
@container (max-width:920px){.uqac-review{grid-template-columns:minmax(0,1fr)}.uqac-sticky{position:static;max-height:none;order:-1}.uqac-outline{display:none}}
@container (max-width:620px){.uqac-ask{grid-template-columns:minmax(0,1fr)}}
@media (prefers-reduced-motion:reduce){.uqac-page *,.uqac-page *::before,.uqac-page *::after{animation:none!important;transition:none!important}.uqac-pcard:hover,button.uqac-tile:hover{transform:none}.uqac-paper-bit{display:none}}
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

function playStep(project, phase, card) {
  const where = { phase: phase.number, number: card.number, card: card.key }
  return playSound(`${project.id}:${phase.number}:${card.number}:${card.key}`, project,
    `/audio?phase=${where.phase}&number=${where.number}&card=${encodeURIComponent(where.card)}`, where)
}

/** The goal of the project (no phase), of a phase or of a step, told aloud: the backend records it the first time. */
const goalKey = (project, phase, card) => `${project.id}:goal:${phase?.number || 0}:${card?.key || ''}`
function playGoal(project, phase, card) {
  return playSound(goalKey(project, phase, card), project, `/goal-audio?phase=${phase?.number || 0}&card=${encodeURIComponent(card?.key || '')}`, null, 300000)
}

async function playSound(key, project, path, where, timeoutMs = 60000) {
  if (player.key === key && player.audio) {
    if (player.audio.paused) await player.audio.play().catch((e) => host.notify?.({ kind: 'error', message: `Lecture impossible : ${e?.message || e}` }))
    else player.audio.pause()
    return
  }
  stopPlayer()
  Object.assign(player, { key, state: 'loading' })
  emit()
  let res
  try {
    res = await backendFetch(`/workspace/${encodeURIComponent(project.id)}${path}`, { timeoutMs })
  } catch (e) {
    const message = String(e?.message || e)
    if (player.key === key) stopPlayer()
    if (where && /trop gros/i.test(message)) return openInWindows(project, 'audio', where)
    host.notify?.({ kind: 'error', message })
    return
  }
  if (player.key !== key || !res?.data) return
  if (res.warning) host.notify?.({ kind: 'warning', message: res.warning })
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
  const label = !mine ? h(Inl, { icon: 'play', size: 12 }, 'Écouter') : p.state === 'loading' ? 'Chargement…'
    : p.state === 'playing' ? h(Inl, { icon: 'pause', size: 12 }, 'Pause') : h(Inl, { icon: 'play', size: 12 }, 'Reprendre')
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

/**
 * What a page is for: « But : … » and « Écouter le but », under the name of the project, the phase or the step it shows.
 * Nothing when no goal is written (a step the agent added).
 */
function GoalLine({ project, phase, card, goal }) {
  const p = usePlayer()
  if (!goal) return null
  const mine = p.key === goalKey(project, phase, card)
  const what = card ? 'de cette étape' : phase ? 'de cette phase' : 'du projet'
  return h('div', { className: 'uqac-goal' },
    h('p', {}, h('strong', {}, 'But : '), goal),
    h('button', {
      type: 'button', className: 'uqac-goal-play uqac-focus', 'aria-label': `Écouter le but ${what}`,
      title: `Écouter le but ${what} (la première fois, l\u2019enregistrement prend quelques secondes)`,
      onClick: (e) => { e.stopPropagation(); playGoal(project, phase, card) }
    }, mine && p.state === 'loading' ? 'Préparation…'
      : h(Inl, { icon: mine && p.state === 'playing' ? 'pause' : 'play', size: 12 }, mine && p.state === 'playing' ? 'Pause' : 'Écouter le but')))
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

// One set of line icons (24-px grid, drawn in currentColor, Lucide style) for the whole page: a path string, or
// ['c', cx, cy, r] for a circle, or ['r', x, y, width, height, rx] for a rectangle.
const FILE = 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'
const ICONS = {
  check: ['M20 6 9 17l-5-5'],
  x: ['M18 6 6 18', 'M6 6l12 12'],
  plus: ['M12 5v14', 'M5 12h14'],
  file: [FILE, 'M14 2v6h6'],
  'file-text': [FILE, 'M14 2v6h6', 'M16 13H8', 'M16 17H8', 'M10 9H8'],
  'file-check': [FILE, 'M14 2v6h6', 'm9 15 2 2 4-4'],
  notes: ['M12 20h9', 'M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z'],
  folder: ['M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z'],
  message: ['M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z'],
  book: ['M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20'],
  globe: [['c', 12, 12, 10], 'M2 12h20', 'M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z'],
  play: ['M7 4v16l13-8z'],
  pause: [['r', 6, 4, 4, 16, 1], ['r', 14, 4, 4, 16, 1]],
  headphones: ['M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3'],
  lock: [['r', 3, 11, 18, 11, 2], 'M7 11V7a5 5 0 0 1 10 0v4'],
  alert: [['c', 12, 12, 10], 'M12 8v4', 'M12 16h.01'],
  clock: [['c', 12, 12, 10], 'M12 6v6l4 2'],
  circle: [['c', 12, 12, 9]],
  dot: [['c', 12, 12, 9], ['c', 12, 12, 3]],
  'chevron-right': ['m9 18 6-6-6-6'],
  'chevron-down': ['m6 9 6 6 6-6'],
  'arrow-left': ['M19 12H5', 'M12 19l-7-7 7-7'],
  more: ['M5 12h.01', 'M12 12h.01', 'M19 12h.01'],
  keyboard: [['r', 2, 5, 20, 14, 2], 'M6 9h.01', 'M10 9h.01', 'M14 9h.01', 'M18 9h.01', 'M7 15h10'],
  grid: [['r', 3, 3, 7, 7, 1], ['r', 14, 3, 7, 7, 1], ['r', 14, 14, 7, 7, 1], ['r', 3, 14, 7, 7, 1]],
  list: ['M8 6h13', 'M8 12h13', 'M8 18h13', 'M3 6h.01', 'M3 12h.01', 'M3 18h.01'],
  kanban: [['r', 3, 3, 18, 18, 2], 'M8 7v7', 'M12 7v4', 'M16 7v9'],
  user: ['M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2', ['c', 12, 7, 4]],
  calendar: [['r', 3, 4, 18, 18, 2], 'M16 2v4', 'M8 2v4', 'M3 10h18'],
  activity: ['M22 12h-4l-3 9L9 3l-3 9H2'],
  chart: ['M3 3v18h18', 'M18 17V9', 'M13 17V5', 'M8 17v-3'],
  history: ['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8', 'M3 3v5h5', 'M12 7v5l4 2'],
  rotate: ['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8', 'M3 3v5h5'],
  download: ['M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4', 'M7 10l5 5 5-5', 'M12 15V3'],
  flag: ['M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z', 'M4 22v-7'],
  package: ['M16.5 9.4 7.55 4.24', 'M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z', 'M3.27 6.96 12 12.01l8.73-5.05', 'M12 22.08V12'],
  bulb: ['M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5', 'M9 18h6', 'M10 22h4'],
  compass: [['c', 12, 12, 10], 'm16.24 7.76-2.12 6.36-6.36 2.12 2.12-6.36 6.36-2.12z'],
  briefcase: [['r', 2, 7, 20, 14, 2], 'M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16'],
  rocket: ['M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z', 'm12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z', 'M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0', 'M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5'],
  award: [['c', 12, 8, 6], 'M15.477 12.89 17 22l-5-3-5 3 1.523-9.11'],
  inbox: ['M22 12h-6l-2 3h-4l-2-3H2', 'M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z']
}

function Icon({ name, size = 14, className = '', strokeWidth = 2 }) {
  const parts = ICONS[name]
  if (!parts) return null
  return h('svg', {
    className: `uqac-ico ${className}`, width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
    strokeWidth, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true, focusable: 'false'
  }, parts.map((p, i) => typeof p === 'string'
    ? h('path', { key: i, d: p })
    : p[0] === 'c'
      ? h('circle', { key: i, cx: p[1], cy: p[2], r: p[3] })
      : h('rect', { key: i, x: p[1], y: p[2], width: p[3], height: p[4], rx: p[5] || 0 })))
}

// Each phase's own emblem (its identity; the state keeps the theme's colours), phase 0 being the installation: a
// shape no other phase has, a gradient of its colour, a white icon and its number. The six colours follow one another
// smoothly, from indigo to gold: neighbours blend in the header without a muddy middle. The Word documents of phases 1
// to 3 take theirs (ACCENT in fiche_docx.py, dossier_docx.py, affaires_docx.py).
const PHASE_LOOK = {
  0: { hue: '#64748b', icon: 'package', shape: 'circle' },
  1: { hue: '#6366f1', sky: '#4b48cc', icon: 'bulb', shape: 'square' },
  2: { hue: '#8b5cf6', sky: '#6b3fd4', icon: 'compass', shape: 'hexagon' },
  3: { hue: '#b84fd3', sky: '#9638b8', icon: 'briefcase', shape: 'shield' },
  4: { hue: '#dc4f93', sky: '#bb367c', icon: 'calendar', shape: 'octagon' },
  5: { hue: '#ea6a57', sky: '#c2463c', icon: 'rocket', shape: 'diamond' },
  6: { hue: '#d98e2b', sky: '#a8611c', icon: 'award', shape: 'seal' }
}
// The colours of the header's sky, dark enough for white text: each phase's own (`sky`) and one on each side of the six
const phaseSky = (n) => n < 1 ? '#2c62cf' : n > 6 ? '#9a5418' : PHASE_LOOK[n].sky
const phaseHue = (n) => (PHASE_LOOK[Number(n)] || PHASE_LOOK[1]).hue

/** A seal (a 24-point rosette), for the closing phase. */
function sealPath() {
  const pts = []
  for (let i = 0; i < 24; i++) {
    const a = (Math.PI * 2 * i) / 24 - Math.PI / 2
    const r = i % 2 ? 9.9 : 11.4
    pts.push(`${(12 + r * Math.cos(a)).toFixed(2)} ${(12 + r * Math.sin(a)).toFixed(2)}`)
  }
  return `M${pts.join('L')}Z`
}
const EMBLEM_SHAPES = {
  circle: 'M12 1a11 11 0 1 1 0 22a11 11 0 1 1 0-22z',
  square: 'M6.2 1h11.6A5.2 5.2 0 0 1 23 6.2v11.6a5.2 5.2 0 0 1-5.2 5.2H6.2A5.2 5.2 0 0 1 1 17.8V6.2A5.2 5.2 0 0 1 6.2 1z',
  hexagon: 'M12 .6 21.9 6.3v11.4L12 23.4 2.1 17.7V6.3z',
  shield: 'M12 .7 21.6 4.5v7c0 5.5-4.1 9.9-9.6 11.8C6.5 21.4 2.4 17 2.4 11.5v-7z',
  octagon: 'M7.4.8h9.2l6.6 6.6v9.2l-6.6 6.6H7.4L.8 16.6V7.4z',
  diamond: 'M12 .4 23.6 12 12 23.6.4 12z',
  seal: sealPath()
}
// Where the icon sits in each shape, and how big (in the emblem's 24 units)
const EMBLEM_ICON = { circle: [12, 12, 0.5], square: [12, 12, 0.52], hexagon: [12, 12, 0.48], shield: [12, 11.4, 0.46], octagon: [12, 12, 0.5], diamond: [12, 12, 0.4], seal: [12, 12, 0.44] }

const shade = (hex, f) => {
  const n = parseInt(hex.slice(1), 16)
  const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(f < 0 ? v * (1 + f) : v + (255 - v) * f))
  return `#${c.map((v) => v.toString(16).padStart(2, '0')).join('')}`
}

/**
 * A phase's emblem: its shape, filled with a gradient of its colour, its white icon and, from 40 px, its number in a
 * pip; ringed for the current phase (« solid »), greyed when « dim ».
 */
function PhaseBadge({ number, size = 26, solid, dim, title }) {
  const n = Number(number)
  const look = PHASE_LOOK[n] || PHASE_LOOK[1]
  const d = EMBLEM_SHAPES[look.shape]
  const [cx, cy, k] = EMBLEM_ICON[look.shape]
  const id = `uqac-em-${n}`
  const pip = size >= 40
  return h('svg', {
    className: `uqac-emblem ${solid ? 'is-current' : ''} ${dim ? 'is-dim' : ''}`,
    width: size, height: size, viewBox: '0 0 24 24', role: title ? 'img' : undefined, 'aria-label': title, 'aria-hidden': title ? undefined : true, focusable: 'false'
  },
  h('defs', {},
    h('linearGradient', { id, x1: 0, y1: 0, x2: 1, y2: 1 },
      h('stop', { offset: '0', stopColor: shade(look.hue, 0.18) }), h('stop', { offset: '1', stopColor: shade(look.hue, -0.28) })),
    h('linearGradient', { id: `${id}-gloss`, x1: 0, y1: 0, x2: 0, y2: 1 },
      h('stop', { offset: '0', stopColor: '#fff', stopOpacity: 0.28 }), h('stop', { offset: '0.55', stopColor: '#fff', stopOpacity: 0 }))),
  h('path', { d, fill: `url(#${id})` }),
  h('path', { d, fill: `url(#${id}-gloss)`, stroke: 'rgba(255,255,255,.35)', strokeWidth: 0.6 }),
  h('g', { transform: `translate(${cx} ${cy}) scale(${k}) translate(-12 -12)`, fill: 'none', stroke: '#fff', strokeWidth: 2.3, strokeLinecap: 'round', strokeLinejoin: 'round' },
    (ICONS[look.icon] || []).map((q, i) => typeof q === 'string'
      ? h('path', { key: i, d: q })
      : q[0] === 'c' ? h('circle', { key: i, cx: q[1], cy: q[2], r: q[3] }) : h('rect', { key: i, x: q[1], y: q[2], width: q[3], height: q[4], rx: q[5] || 0 }))),
  pip && h('g', {},
    h('circle', { cx: 19.6, cy: 19.6, r: 4.1, fill: '#fff', stroke: shade(look.hue, -0.28), strokeWidth: 0.8 }),
    h('text', { x: 19.6, y: 21.7, textAnchor: 'middle', fontSize: 5.6, fontWeight: 800, fill: shade(look.hue, -0.28), fontFamily: 'system-ui, sans-serif' }, String(n))))
}

// Buttons in the phase's colour (inside « uqac-tint »)
const CTA = { background: 'var(--hue-deep)', color: '#fff', borderColor: 'transparent' }

/** A ring that fills with the steps done, the phase's emblem in its middle. */
function Ring({ number, done, total, finished, dim, size = 84 }) {
  const pct = finished ? 100 : total ? Math.round((100 * done) / total) : 0
  return h('span', { className: 'uqac-ring', style: { width: size, height: size }, role: 'img', 'aria-label': finished ? 'Projet terminé' : `${done} étapes sur ${total}` },
    h('svg', { width: size, height: size, viewBox: '0 0 84 84', 'aria-hidden': true },
      h('circle', { className: 'uqac-ring-track', cx: 42, cy: 42, r: 38 }),
      pct > 0 && h('circle', { className: 'uqac-ring-fill', cx: 42, cy: 42, r: 38, pathLength: 100, strokeDasharray: `${pct} 100` })),
    h(PhaseBadge, { number, size: Math.round(size * 0.48), dim }))
}

// A project's badge: its initials on a colour chosen from its name, the same everywhere.
const AVATAR_HUES = ['#4f46e5', '#0d9488', '#9333ea', '#0284c7', '#db2777', '#ca8a04', '#059669', '#dc2626', '#7c3aed', '#2563eb']
function Avatar({ name, size = 32 }) {
  const text = String(name || '?')
  let hash = 0
  for (const ch of text) hash = (hash * 31 + ch.codePointAt(0)) >>> 0
  const words = text.replace(/[_\-.]+/g, ' ').trim().split(/\s+/).filter(Boolean)
  const initials = (words.length > 1 ? words[0][0] + words[1][0] : text.slice(0, 2)).toUpperCase()
  return h('span', {
    className: 'uqac-avatar',
    'aria-hidden': true,
    style: { '--hue': AVATAR_HUES[hash % AVATAR_HUES.length], width: size, height: size, fontSize: Math.round(size * 0.38), borderRadius: Math.round(size / 3.2) }
  }, initials)
}

// A file's type, as file managers show it: DOCX blue, PDF red, XLSX green…
const FILE_TYPES = {
  docx: '#2563eb', doc: '#2563eb', pdf: '#dc2626', xlsx: '#16a34a', xls: '#16a34a', csv: '#16a34a', pptx: '#ea580c', ppt: '#ea580c',
  md: '#475569', txt: '#64748b', mp3: '#9333ea', wav: '#9333ea', png: '#0891b2', jpg: '#0891b2', jpeg: '#0891b2', zip: '#a16207', json: '#4d7c0f'
}
function FileType({ name }) {
  const ext = (String(name || '').match(/\.([a-z0-9]{1,5})$/i) || [])[1]?.toLowerCase() || ''
  if (!ext) return null
  return h('span', { className: 'uqac-ftype', style: { '--hue': FILE_TYPES[ext] || '#64748b' }, 'aria-hidden': true }, ext.toUpperCase())
}

// Each section's colour, from its icon
const SECTION_HUE = {
  activity: '#3b82f6', book: '#0d9488', alert: '#d97706', 'file-text': '#4f46e5', clock: '#0284c7', headphones: '#9333ea',
  chart: '#059669', user: '#64748b', history: '#64748b', rotate: '#e11d48', flag: '#7c3aed'
}

/** An icon and its text side by side. */
const Inl = ({ icon, size, children }) => h('span', { className: 'uqac-inl' }, h(Icon, { name: icon, size }), children)

/** What a section says when it has nothing to show: an icon, a sentence, maybe an action. */
function Empty({ icon = 'inbox', children, action }) {
  return h('div', { className: 'uqac-empty' }, h(Icon, { name: icon, size: 18 }), h('span', { className: 'uqac-grow' }, children), action)
}

/**
 * A card with its title (and an icon) and, at the right, an aside. « fold »: a key; the card can be folded, starts
 * folded, and remembers what the user chose (localStorage, every project).
 */
function Section({ title, icon, aside, className = '', children, fold }) {
  const [open, setOpenState] = useState(() => (fold ? readStore('localStorage', `uqac-fold-${fold}`, false) : true))
  const setOpen = (v) => { setOpenState(v); writeStore('localStorage', `uqac-fold-${fold}`, v) }
  const heading = [icon && h('span', { key: 'i', className: 'uqac-badge', style: { '--hue': SECTION_HUE[icon] || 'var(--uqac-current)', width: 22, height: 22, borderRadius: 6 } }, h(Icon, { name: icon, size: 12 })), title]
  return h('section', { className: `uqac-card uqac-section ${className}` },
    h('div', { className: 'uqac-section-head' },
      h('h3', { className: 'uqac-section-title' },
        fold
          ? h('button', { type: 'button', className: 'uqac-fold uqac-focus', 'aria-expanded': open, onClick: () => setOpen(!open) },
            h(Icon, { name: 'chevron-down', className: 'uqac-chev' }), heading)
          : heading),
      aside && (open || !fold) && h('span', { className: 'uqac-muted uqac-small' }, aside)),
    open && children)
}

function Field({ label, value }) {
  if (!value) return null
  return h('div', { className: 'uqac-row' }, h('span', { className: 'uqac-label' }, label), h('span', { className: 'uqac-grow' }, value))
}

const PHASE_NAMES = ['Fiche d\u2019initiative', 'Dossier d\u2019opportunité', 'Dossier d\u2019affaires', 'Planification', 'Réalisation', 'Clôture et bilan']

/** The mini stepper of a project card: 6 segments, done / current / to come. */
function MiniStepper({ current, done }) {
  return h('div', { className: 'uqac-mini', 'aria-label': `Phase ${current} sur 6` },
    PHASE_NAMES.map((name, i) => h('span', {
      key: i,
      title: `${i + 1} · ${name}`,
      style: { '--hue': phaseHue(i + 1) },
      className: i + 1 < current || (done && i + 1 === current) ? 'is-done' : i + 1 === current ? 'is-current' : ''
    })))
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
  h(Button, { size: 'sm', variant: 'outline', 'aria-haspopup': 'menu', 'aria-expanded': open, title: 'Plus d\u2019actions', 'aria-label': 'Plus d\u2019actions', onClick: () => setOpen(!open), children: h(Icon, { name: 'more', strokeWidth: 3 }) }),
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

const SHORTCUTS = [['/ ou Ctrl+K', 'rechercher'], ['Échap', 'revenir aux projets'], ['0', 'tableau de bord'], ['1 à 6', 'ouvrir une phase'], ['R', 'reprendre le projet'], ['I', 'versions et mises à jour (depuis les projets)']]

function ShortcutsHint() {
  const label = SHORTCUTS.map(([k, v]) => `${k} : ${v}`).join(' · ')
  return jsx(Hint, {
    label,
    children: jsx('button', { type: 'button', className: 'uqac-link uqac-small uqac-focus', title: label, 'aria-label': `Raccourcis clavier : ${label}`, children: h(Inl, { icon: 'keyboard' }, 'Raccourcis') })
  })
}

// ---------------------------------------------------------------------------
// Phase view: add a section here to show more in every phase
// ---------------------------------------------------------------------------

// « Avancement de la phase »: the phase view's counterpart of the dashboard's « Avancement » (its steps chained,
// each with its documents, questions and answers, summaries and audio).
// The steps show as a checklist (« Étapes ») or as the kanban board (« Tableau »), the user's choice kept in
// localStorage for every phase.
const PHASE_VIEW_KEY = 'uqac-phase-view'

function IconToggle({ options, value, onChange, label }) {
  return h('div', { className: 'uqac-toggle', role: 'group', 'aria-label': label },
    options.map((o) => h('button', { key: o.id, type: 'button', 'aria-pressed': o.id === value, title: o.title || o.label, onClick: () => onChange(o.id) },
      h(Icon, { name: o.icon }), o.label)))
}

function PhaseProgressSection({ phase, project }) {
  const c = phaseCounts(phase)
  const [view, setViewState] = useState(() => readStore('localStorage', PHASE_VIEW_KEY, 'steps'))
  const setView = (v) => { setViewState(v); writeStore('localStorage', PHASE_VIEW_KEY, v) }
  return h(Section, {
    title: 'Avancement de la phase',
    icon: 'activity',
    aside: h(IconToggle, {
      label: 'Affichage des étapes',
      value: view,
      onChange: setView,
      options: [
        { id: 'steps', icon: 'list', label: 'Étapes', title: 'Les étapes en liste, avec leurs fichiers et leur validation' },
        { id: 'board', icon: 'kanban', label: 'Tableau', title: 'Le tableau kanban de la phase' }
      ]
    })
  },
  h('div', { className: 'flex flex-wrap items-center gap-2' },
    h(Chip, { tone: STATUS_CHIP[phase.status], dot: true }, STATUS_LABEL[phase.status] || phase.status),
    h('span', { className: 'uqac-soft uqac-small' }, phase.board_exists ? `${c.done} / ${c.total} étapes terminées` : `${plural(c.total, 'étape prévue', 'étapes prévues')}`),
    c.waiting > 0 && h(Chip, { tone: 'is-waiting', dot: true }, `${c.waiting} en attente de vous`),
    h('span', { className: 'uqac-muted uqac-small', style: { marginLeft: 'auto' } }, h(Inl, { icon: 'folder', size: 12 }, `${phase.folder}/`))),
  phase.board_exists && h(Bar, { done: c.done, total: c.total, finished: phase.status === 'done' }),
  view === 'board' ? h(KanbanBoard, { phase, project }) : h(StepList, { phase, project }))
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
  }, h(Inl, { icon: 'book' }, children || `${nb.title || nb.id}${nb.sources != null ? ` · ${plural(nb.sources, 'source')}` : ''}`))
}

// « SourceBook de la phase », its own card: the phase's notebook (its documents, questions and answers, deliverable
// and web references), opened in SourceBook on a click, and its web references file (shown in Hermes when clicked).
function PhaseSourceBookSection({ phase, project }) {
  const nb = phase.notebook
  const refs = phase.web_refs
  const later = Number(phase.number) === 1 ? 'créé quand la première étape est acceptée' : 'créé au départ de la phase'
  return h(Section, { title: 'SourceBook de la phase', icon: 'book', aside: nb?.sources != null ? plural(nb.sources, 'source') : '' },
    h('div', { className: 'uqac-rows' },
      h(Field, { label: 'Notebook', value: nb ? h(NotebookLink, { nb, children: nb.title || nb.id }) : `pas encore de notebook (${later})` }),
      h(Field, { label: 'Contenu', value: 'Les documents de la phase (userfileinput/, userreference/), son livrable et chaque page web consultée ; mis à jour après chaque étape acceptée.' }),
      h(Field, {
        label: 'Références web',
        value: refs
          ? h('button', {
            type: 'button',
            className: 'uqac-link uqac-focus',
            title: `Ouvrir ${refs.path}`,
            onClick: () => openDocument(project, { name: refs.name, path: refs.path })
          }, h(Inl, { icon: 'globe' }, `${plural(refs.count, 'page')} · ${refs.name}`))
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

const TONE_CHIP = { done: 'is-done', current: 'is-current', waiting: 'is-waiting', upcoming: '' }

// The step change's gate, as far as the page can see it: the written summary (audio/<NN>-<key>-resume.md), the audio
// summary recorded (step_summary), and the go (the step done). A step not done shows the three, checked or not; a
// done step shows what it has, then « Go donné » (an approval step, or one closed before the gate existed, may lack
// the summaries).
function StepGate({ card }) {
  if (card.status === 'todo') return null
  const done = card.status === 'done'
  const item = (ok, label, title) => (ok || !done) && h('span', { key: label, className: `uqac-gate-item ${ok ? 'is-ok' : ''}`, title },
    h(Icon, { name: ok ? 'check' : 'circle', size: 12, strokeWidth: ok ? 3 : 2 }), label)
  return h('div', { className: 'uqac-gate', 'aria-label': 'Validation de l\u2019étape' },
    item(!!card.summary_file, 'Résumé écrit', card.summary_file ? 'Le résumé écrit de l\u2019étape est rédigé' : 'Pas encore de résumé écrit'),
    item(!!card.audio, 'Résumé audio', card.audio ? 'Le résumé audio de l\u2019étape est enregistré' : 'Pas encore de résumé audio'),
    item(done, 'Go donné', done ? 'Vous avez accepté de passer à l\u2019étape suivante' : 'En attente de votre go'))
}

// The phase's steps as a checklist, in process order: the state's circle (✓, ! or the number), the step's name and
// what it does, its gate, the documents it works from (« inputs » in agents/phases.yaml), its questions-and-answers
// files (« questions »), its written summary, each opening on a click, and its audio.
function StepList({ phase, project }) {
  const steps = phase.board_exists
    ? (phase.cards || []).map((c) => ({ key: c.id, title: c.title, status: c.status, card: c }))
    : (phase.planned_cards || []).map((t, i) => ({ key: `p${i}`, title: t, status: 'todo' }))
  if (!steps.length) return h(Empty, { icon: 'list' }, 'Aucune étape prévue pour cette phase.')
  return h('ol', { className: 'uqac-steps' },
    steps.map((s, i) => {
      const tone = STEP_TONE[s.status] || 'upcoming'
      const [name, ...rest] = String(s.title || '').split(' : ')
      const active = tone === 'current' || tone === 'waiting'
      return h('li', { key: s.key, className: `uqac-steprow ${active ? 'is-active' : ''} ${tone === 'upcoming' ? 'is-todo' : ''}` },
        h('span', { className: `uqac-stepicon tone-${tone}`, 'aria-hidden': true },
          tone === 'done' ? h(Icon, { name: 'check', size: 13, strokeWidth: 3 }) : tone === 'waiting' ? '!' : i + 1),
        h('div', { className: 'flex min-w-0 flex-col gap-1' },
          h('span', { className: 'uqac-step-title', title: s.title }, `${i + 1}. ${name}`),
          rest.length > 0 && h('span', { className: 'uqac-soft uqac-small line-clamp-2' }, rest.join(' : ')),
          s.card && h(StepGate, { card: s.card }),
          s.card && project && h(StepFiles, { phase, project, card: s.card })),
        h('div', { className: 'uqac-step-side' },
          h(Chip, { tone: TONE_CHIP[tone], dot: true }, STEP_LABEL[s.status] || 'À venir'),
          s.card?.audio && project && h(AudioButton, { project, phase, card: s.card })))
    }))
}

// A Markdown document of the project is shown in Hermes, rendered (DocumentDialog, GET /workspace/{id}/document);
// any other file opens on this computer (POST /workspace/{id}/open, what « file »).
const isMarkdown = (name) => /\.(md|markdown|txt)$/i.test(String(name || ''))
const docViewer = { doc: null, listeners: new Set() }

function openDocument(project, file) {
  if (file.folder || !isMarkdown(file.name)) return openInWindows(project, 'file', { path: file.path })
  docViewer.doc = { project, path: file.path, name: file.title || file.name }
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

/** The project, phase and step a document of the project belongs to, from its path (« 4-planification/audio/05-… »). */
function whereIs(project, path) {
  const n = Number((/^([1-6])-/.exec(path) || [])[1])
  const step = Number((/\/audio\/(\d\d)-/.exec(path) || [])[1])
  return [project.name, n && `Phase ${n} · ${PHASE_NAMES[n - 1]}`, step && `Étape ${step}`].filter(Boolean).join('  ›  ')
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
            h('span', { className: 'uqac-where truncate' }, whereIs(project, path)),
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
  if (!inputs.length && !questions.length && !summary.length) return null
  // One chip per file, its kind as an icon and in its tooltip
  const chips = (kind, list, icon) => list.map((f) => h('button', {
    key: `${kind}:${f.path}`,
    type: 'button',
    className: 'uqac-file uqac-focus',
    title: `${kind} · ${f.path}`,
    onClick: () => openDocument(project, f)
  }, f.folder ? h(Icon, { name: 'folder', size: 12 }) : h(FileType, { name: f.name }) || h(Icon, { name: icon, size: 12 }), h('span', {}, f.name)))
  return h('div', { className: 'uqac-files' },
    chips('Document', inputs, 'file'),
    chips('Questions et réponses', questions, 'message'),
    chips('Résumé de l\u2019étape', summary, 'notes'))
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
    const failed = () => host.notify?.({ kind: 'error', message: `Copie impossible. Texte à copier : ${text}` })
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => host.notify?.({ kind: 'info', message }), failed)
    else failed()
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
            h('span', { className: 'uqac-where' }, [project.name, `Phase ${phase.number} · ${phase.name}`, numbers.get(taskId) && `Étape ${numbers.get(taskId)} sur ${numbers.size}`].filter(Boolean).join('  ›  ')),
            jsx(DialogTitle, { className: 'leading-snug', children: task ? `${numbers.get(taskId) ? `${numbers.get(taskId)}. ` : ''}${task.title || task.id}` : 'Carte' }),
            h(GoalLine, { project, phase, card, goal: card?.goal })),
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

// « Tableau » of « Avancement de la phase »: the phase's kanban board.
function KanbanBoard({ phase, project }) {
  const [openId, setOpenId] = useState(null)
  const [size, setSizeState] = useState(() => readStore('localStorage', BOARD_SIZE_KEY, BOARD_SIZE_DEFAULT))
  const setSize = (v) => { setSizeState(v); writeStore('localStorage', BOARD_SIZE_KEY, v) }
  const cards = phase.cards || []
  const numbers = new Map(cards.map((c, i) => [c.id, i + 1]))
  const columns = COLUMNS.filter((col) => col.always || cards.some((c) => c.status === col.name))
  if (!phase.board_exists) {
    return h(Empty, { icon: 'kanban' }, phase.status === 'upcoming'
      ? `Pas encore de tableau : il sera créé au début de la phase, avec ${plural((phase.planned_cards || []).length, 'étape')}.`
      : 'Le tableau de cette phase n\u2019a pas été créé.')
  }
  return h('div', { className: 'uqac-stack' },
    h('div', { className: 'uqac-row-between', style: { flexWrap: 'wrap' } },
      h(BoardSizeSlider, { size, onChange: setSize }),
      h(Button, {
        size: 'sm',
        variant: 'ghost',
        title: `Ouvre la page Kanban de Hermes ; choisissez-y le tableau « ${phase.board} ».`,
        onClick: () => host.navigate('/kanban'),
        children: 'Ouvrir dans Kanban'
      })),
    h('div', { className: 'uqac-muted uqac-small' }, `${phase.board} · cliquez une carte pour l\u2019ouvrir, glissez-la vers une autre colonne pour changer son statut`),
    // Drawn at the size the user chose with the slider (60 % of Hermes's size by default)
    h('div', { className: 'flex gap-2 overflow-x-auto pb-1', style: { zoom: size / 100 } },
      columns.map((col) => h(BoardColumn, { key: col.name, column: col, numbers, phase, project, onOpen: setOpenId, cards: cards.filter((c) => c.status === col.name) }))),
    openId && project && h(CardDialog, { project, phase, taskId: openId, numbers, onClose: () => setOpenId(null), onOpen: setOpenId }))
}

// Where the user stopped (« ## Reprise » of AGENTS.md, written by the agent): current phase only.
function ResumeSection({ phase }) {
  const r = phase.resume
  if (!r) return null
  const rows = [['Étape', r.step], ['Où on en est', r.summary], ['Questions en attente', pendingText(r.pending)], ['Prochaine action', r.next]].filter(([, v]) => v)
  return h(Section, { title: 'Où on en est', icon: 'flag', aside: r.updated && `Mis à jour : ${r.updated}` },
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
  return h(Section, { title: 'Recommencer la phase', icon: 'rotate', fold: 'restart' },
    h('div', { className: 'uqac-row-between', style: { flexWrap: 'wrap' } },
      h('span', { className: 'uqac-muted uqac-small' }, 'Repartir de la première étape, avec un dossier de phase vide (les fichiers sont archivés, pas supprimés).'),
      h(Button, { size: 'sm', variant: 'outline', className: 'text-destructive', onClick: () => setOpen(true), children: 'Recommencer cette phase à zéro' })),
    h(RestartDialog, { phase, project, open, onClose: () => setOpen(false) }))
}

// ---------------------------------------------------------------------------
// Dashboard: the project at a glance
// ---------------------------------------------------------------------------

function latestDeliverable(summary) {
  return (summary?.deliverables || []).reduce((best, d) => (!best || d.phase >= best.phase ? d : best), null)
}

/** The main deliverable of a phase: the last one of the list, which follows the process. */
const phaseDeliverable = (summary, number) => (summary?.deliverables || []).filter((d) => d.phase === number).pop()

function totalCost(summary) {
  const figures = summary?.figures || []
  const found = figures.find(([label]) => /^Coût total/.test(label))
  return found ? found[1] : ''
}

const TILE_HUE = { 'À préciser': '#0284c7', 'En attente de vous': '#d97706', Livrable: '#4f46e5', 'Dernier livrable': '#4f46e5', SourceBook: '#0d9488', 'Coût total': '#059669' }
const TILE_ICON = { 'À préciser': 'notes', 'En attente de vous': 'alert', Livrable: 'file-text', 'Dernier livrable': 'file-text', SourceBook: 'book', 'Coût total': 'chart' }

// The key figures; the phase and its steps are in the header above.
function Tiles({ data, scope, onSection }) {
  const waiting = []
  for (const p of scope ? [scope] : data.phases) for (const card of p.cards || []) if (card.status === 'blocked') waiting.push(card)
  const doc = scope ? phaseDeliverable(data.summary, scope.number) : latestDeliverable(data.summary)
  const missing = doc && !scope ? data.summary?.missing?.[doc.kind] : null
  const cost = scope ? '' : totalCost(data.summary)
  const tile = (label, value, note, extra = {}) => h(extra.onClick ? 'button' : 'div', { key: label, type: extra.onClick ? 'button' : undefined, onClick: extra.onClick, title: extra.title, className: `uqac-card uqac-tile ${extra.onClick ? 'uqac-focus' : ''}` },
    h('span', { className: 'uqac-badge', style: { '--hue': TILE_HUE[label], width: 40, height: 40, borderRadius: 12 } }, h(Icon, { name: TILE_ICON[label] || 'dot', size: 19 })),
    h('div', {},
      h('span', { className: 'uqac-tile-label' }, label),
      h('span', { className: `uqac-tile-value ${extra.waiting ? 'is-waiting' : ''}` }, value),
      note && h('span', { className: 'uqac-tile-note', title: note }, note)))
  const waits = tile('En attente de vous', String(waiting.length), waiting.length ? waiting.map((w) => w.title).join(' · ') : 'Rien ne vous attend', { waiting: waiting.length > 0 })
  const about = doc ? `${doc.label}${doc.statut ? ` · ${doc.statut}` : ''}` : 'Aucun livrable rédigé'
  if (scope) {
    const nb = scope.notebook
    return h('div', { className: 'uqac-tiles' }, waits,
      tile('Livrable', doc ? doc.version : '—', about),
      tile('SourceBook', nb?.sources != null ? String(nb.sources) : '—', nb ? 'sources dans le notebook de la phase' : 'Pas encore de notebook'))
  }
  return h('div', { className: 'uqac-tiles' }, waits,
    missing != null && tile('À préciser', String(missing), missing ? 'à compléter dans le livrable' : 'Le livrable est complet', missing ? { onClick: () => onSection?.('missing'), title: 'Compléter ce que le livrable laisse « À préciser »' } : {}),
    tile('Dernier livrable', doc ? doc.version : '—', about),
    cost && tile('Coût total', cost, (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'Dossier d\u2019affaires' : 'Dossier d\u2019opportunité'))
}

/** A step's short name: its title before « : »; « Questions » alone says nothing, so it keeps its first subject. */
function stepName(title) {
  const [name, rest = ''] = String(title || '').split(' : ')
  const subject = rest.split(/[,(]/)[0].trim()
  return name === 'Questions' && subject ? `${name} : ${subject}` : name
}

/** Everything there is to read or hear about a phase's steps: the phase's own summary first, then each step begun. A
 * step without a written summary (closed before they existed) is read from what its recording says. */
function phaseSummaries(data, phase) {
  const recordings = (data.summary?.audio || []).filter((a) => a.phase === phase.number)
  const row = (number, key, title, src) => {
    const spoken = recordings.find((a) => a.number === number && a.key === key)
    const text = src.summary_file || (spoken?.text && { path: spoken.file.replace(/\.[^./]+$/, '.txt') })
    return { number, key, title, status: src.status, audio: !!src.audio, file: text ? { path: text.path, name: text.path.split('/').pop() } : null }
  }
  const steps = (phase.cards || []).filter((c) => c.status !== 'todo').map((c) => row(c.number, c.key, stepName(c.title), c))
  const whole = row(0, 'phase', 'Résumé de la phase', { ...phase, status: phase.status })
  return whole.audio || whole.file || (steps.length && phase.status === 'done') ? [whole, ...steps] : steps
}

/** The summaries of the phase chosen under « Avancement »: « Lire » and « Écouter » on each row. */
function SummariesPanel({ data, phase, rows, onClose }) {
  return h('section', { id: 'uqac-summaries', className: 'uqac-sums uqac-tint', style: { '--hue': phaseHue(phase.number) }, 'aria-label': `Résumés de la phase ${phase.number}` },
    h('div', { className: 'uqac-sums-head' },
      h('h4', { className: 'uqac-sums-title' }, `Résumés · Phase ${phase.number} · ${phase.name}`),
      h('button', { type: 'button', className: 'uqac-file uqac-focus', 'aria-label': 'Fermer les résumés', onClick: onClose }, h(Icon, { name: 'x', size: 12 }), h('span', {}, 'Fermer'))),
    h('ol', { className: 'uqac-sums-list' }, rows.map((r) => h('li', { key: `${r.number}:${r.key}`, className: `uqac-sum ${r.number ? '' : 'is-phase'}` },
      h('span', { className: `uqac-stepicon tone-${r.number ? STEP_TONE[r.status] || 'upcoming' : 'phase'}`, 'aria-hidden': true }, r.number || h(Icon, { name: 'notes', size: 13 })),
      h('span', { className: 'uqac-sum-title', title: r.title }, r.title),
      h(SummaryActions, { data, phase, row: r })))))
}

/** « Lire » and « Écouter » of one summary. */
function SummaryActions({ data, phase, row }) {
  return h('div', { className: 'uqac-sum-actions' },
    row.file && h('button', {
      type: 'button', className: 'uqac-file uqac-focus', 'aria-label': `Lire : ${row.title}`, title: `Lire le résumé écrit · ${row.file.path}`,
      onClick: () => openDocument(data.project, { ...row.file, title: row.number ? `Étape ${row.number} · ${row.title}` : `Phase ${phase.number} · ${row.title}` })
    }, h(Icon, { name: 'file-text', size: 12 }), h('span', {}, 'Lire')),
    row.audio && h(AudioButton, { project: data.project, phase, card: row }),
    !row.file && !row.audio && h('span', { className: 'uqac-muted uqac-small' }, 'Pas encore de résumé'))
}

/** « Étapes » of a phase's view: its steps as stops on one line, as « Avancement » shows the phases. A click on a
 * stop opens the step's card; under it, its state and its summaries; under the line, the summary of the whole phase. */
function StepsPanel({ data, phase }) {
  const [openId, setOpenId] = useState(null)
  const c = phaseCounts(phase)
  const cards = phase.cards || []
  const steps = phase.board_exists ? cards : (phase.planned_cards || []).map((title, i) => ({ id: `p${i}`, number: i + 1, title, status: 'todo', planned: true }))
  if (!steps.length) return null
  const rows = phaseSummaries(data, phase)
  const whole = rows.find((r) => r.number === 0)
  return h(Section, { title: 'Étapes', icon: 'activity', aside: phase.board_exists ? `${c.done} / ${c.total} étapes terminées` : plural(c.total, 'étape prévue', 'étapes prévues') },
    h('ol', { className: 'uqac-path is-steps', style: { '--stops': steps.length } }, steps.map((s) => {
      const tone = STEP_TONE[s.status] || 'upcoming'
      const active = tone === 'current' || tone === 'waiting'
      const row = rows.find((r) => r.number === s.number)
      const hue = tone === 'waiting' ? 'var(--uqac-attention)' : phaseHue(phase.number)
      return h('li', { key: s.id, className: `uqac-stop uqac-tint is-${tone === 'done' ? 'done' : active ? 'current' : 'upcoming'}`, style: { '--hue': hue, '--next': phaseHue(phase.number) }, 'aria-current': active ? 'step' : undefined },
        h('button', { type: 'button', className: 'uqac-stop-open uqac-focus', disabled: !!s.planned, title: s.planned ? s.title : `Ouvrir l\u2019étape : ${s.title}`, onClick: () => setOpenId(s.id) },
          h('span', { className: 'uqac-stop-mark' },
            h('span', { className: 'uqac-stop-num', 'aria-hidden': true }, tone === 'waiting' ? '!' : s.number),
            tone === 'done' && h('span', { className: 'uqac-stop-check' }, h(Icon, { name: 'check', size: 10, strokeWidth: 3.5 }))),
          h('span', { className: 'uqac-stop-name' }, `${s.number} · ${stepName(s.title)}`)),
        h('div', { className: 'uqac-stop-text' },
          h('span', { style: tone === 'waiting' ? { color: 'var(--uqac-attention)', fontWeight: 600 } : undefined }, STEP_LABEL[s.status] || 'À venir'),
          row && (row.file || row.audio) && h(SummaryActions, { data, phase, row })))
    })),
    whole && h('div', { className: 'uqac-sums uqac-tint', style: { '--hue': phaseHue(phase.number), paddingBottom: 12 } },
      h('div', { className: 'uqac-sum is-phase', style: { border: 0, minHeight: 0, padding: 0 } },
        h('span', { className: 'uqac-stepicon tone-phase', 'aria-hidden': true }, h(Icon, { name: 'notes', size: 13 })),
        h('span', { className: 'uqac-sum-title' }, whole.title),
        h(SummaryActions, { data, phase, row: whole }))),
    openId && data.project && h(CardDialog, { project: data.project, phase, taskId: openId, numbers: new Map(cards.map((x) => [x.id, x.number])), onClose: () => setOpenId(null), onOpen: setOpenId }))
}

/** The text of a phase's video: each slide and what is said, then the user's decision on exactly this text. */
function VideoText({ text, busy, onApprove, onCorrect, onClose }) {
  const [correcting, setCorrecting] = useState(false)
  const [wish, setWish] = useState('')
  return h('div', { className: 'flex flex-col', style: { gap: 12 } },
    text.outdated && h('span', { style: { color: 'var(--uqac-attention)' } }, 'Le livrable de la phase a changé depuis que ce texte a été écrit.'),
    h('ol', { className: 'uqac-rows', 'aria-label': 'Texte de la vidéo', style: { listStyle: 'none', margin: 0, padding: 0 } }, text.slides.map((s, i) => h('li', { key: i, className: 'uqac-row', style: { alignItems: 'flex-start' } },
      h('span', { className: 'uqac-muted', style: { minWidth: 20 } }, String(i + 1)),
      h('div', { className: 'uqac-grow flex flex-col gap-1' },
        h('span', { className: 'uqac-strong' }, s.lines[0]),
        s.lines.slice(1).map((l, n) => h('span', { key: n }, l)),
        h('span', { style: { marginTop: 4 } }, h('span', { className: 'uqac-muted' }, 'Voix : '), s.narration),
        s.image && h('span', { className: 'uqac-muted uqac-small' }, `Décor dessiné par IA : ${s.image}`),
        h('span', { className: 'uqac-muted uqac-small' }, `Sources : ${s.sources.join(', ')}`))))),
    h('span', { className: 'uqac-muted uqac-small' }, `Voix : ${text.voice}`),
    correcting && h('textarea', {
      className: 'uqac-input uqac-focus', rows: 3, maxLength: 2000, value: wish, 'aria-label': 'Ce qu\u2019il faut changer', style: { width: '100%', height: 'auto', padding: 10 },
      placeholder: 'Ce qu\u2019il faut changer, par exemple : « Diapositive 3 : enlever les prix ». L\u2019agent corrige, puis vous relisez.', onChange: (e) => setWish(e.target.value)
    }),
    h('div', { className: 'flex gap-2', style: { flexWrap: 'wrap' } },
      !correcting && !text.made && h(Button, { size: 'sm', disabled: busy, onClick: onApprove, children: text.waiting ? 'Approuver et créer la vidéo' : 'Lancer la vidéo' }),
      correcting
        ? h(Button, { size: 'sm', disabled: busy || wish.trim().length < 3, onClick: () => onCorrect(wish.trim()), children: 'Envoyer à l\u2019agent' })
        : h(Button, { size: 'sm', variant: 'outline', disabled: busy, onClick: () => setCorrecting(true), children: 'Demander une correction' }),
      h(Button, { size: 'sm', variant: 'ghost', onClick: correcting ? () => setCorrecting(false) : onClose, children: correcting ? 'Annuler' : 'Fermer le texte' })))
}

/** The presentation video of a finished phase, for the client and management. The agent writes its text; the user reads and
 * approves it here (or in the chat), which makes the video. The project is read again every 15 s. */
function VideoSection({ data, phase }) {
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)
  const v = phase.video
  if (!v || !data.project) return null
  const f = v.file
  const text = v.text
  const send = async (body) => {
    setBusy(true)
    try {
      await backendFetch(`/workspace/${encodeURIComponent(data.project.id)}/phase-video`, { method: 'POST', body: { phase: phase.number, ...body } })
      setReading(false)
      if (body.do !== 'approve') await resume(data.project)
      refreshProject(data.project)
    } catch (e) {
      host.notify?.({ kind: 'error', message: backendMessage(e) })
    } finally {
      setBusy(false)
    }
  }
  const length = f?.seconds ? `${Math.floor(f.seconds / 60)} min ${String(f.seconds % 60).padStart(2, '0')} s` : ''
  return h(Section, { title: 'Vidéo de présentation', icon: 'play', aside: 'Pour le client et la direction' },
    h('div', { className: 'uqac-row-between', style: { flexWrap: 'wrap', gap: 10 } },
      h('div', { className: 'flex flex-col gap-1' },
        f
          ? h('span', {}, h('span', { className: 'uqac-strong' }, `V${f.version}`), h('span', { className: 'uqac-muted' }, [length, ago(f.made)].filter(Boolean).map((t) => ` · ${t}`).join('')))
          : !v.running && h('span', { className: 'uqac-muted' }, 'Une vidéo de 2 à 3 minutes, faite seulement avec les documents de cette phase. Vous approuvez son texte avant.'),
        f?.outdated && h('span', {}, h(Chip, { tone: 'is-waiting', dot: true, title: 'Le livrable ou une étape de la phase a changé depuis' }, 'Pas à jour')),
        v.running && h('span', { role: 'status' }, h(Chip, { tone: 'is-current', dot: true }, `En cours : ${v.stage_label}`)),
        v.stage === 'echec' && h('span', { style: { color: 'var(--uqac-attention)' } }, `La dernière création a échoué : ${v.error}`),
        v.stage === 'interrompue' && h('span', { style: { color: 'var(--uqac-attention)' } }, 'Hermes s\u2019est arrêté pendant la création. Vous pouvez la relancer.'),
        text?.waiting && !v.running && v.offer !== 'correction' && h('span', {}, h(Chip, { tone: 'is-waiting', dot: true }, 'Texte à approuver')),
        v.offer === 'correction' && !v.running && h('span', { className: 'uqac-muted' }, 'Correction demandée : l\u2019agent corrige le texte, dans sa conversation.'),
        v.offer === 'demandée' && !v.running && h('span', { className: 'uqac-muted' }, 'Demandée : l\u2019agent prépare le scénario à approuver, dans sa conversation.'),
        v.warnings.map((w) => h('span', { key: w, className: 'uqac-muted uqac-small' }, `⚠ ${w}`)),
        !v.ready && h('span', { className: 'uqac-muted' }, 'Pour créer des vidéos, tapez ', h('code', {}, '/uqac init video'), ' dans une conversation.')),
      h('div', { className: 'flex gap-2', style: { flexWrap: 'wrap' } },
        f && h(Button, { size: 'sm', title: f.path, onClick: () => openInWindows(data.project, 'file', { path: f.path }), children: h(Inl, { icon: 'play', size: 13 }, 'Regarder') }),
        v.ready && !v.running && !v.reopened && v.stage === 'interrompue' && text && !text.waiting && h(Button, { size: 'sm', disabled: busy, onClick: () => send({ do: 'approve', sha: text.sha }), children: 'Relancer' }),
        text && !v.running && !reading && h(Button, { size: 'sm', variant: text.waiting && v.offer !== 'correction' ? undefined : 'outline', onClick: () => setReading(true), children: text.waiting ? 'Lire et approuver le texte' : 'Lire le texte' }),
        v.ready && !v.running && !v.reopened && !text?.waiting && h(Button, { size: 'sm', variant: f || text ? 'outline' : undefined, disabled: busy, onClick: () => send({ do: 'ask' }), children: f ? 'Refaire la vidéo' : 'Créer la vidéo' }))),
    reading && text && !v.running && h(VideoText, { text, busy, onApprove: () => send({ do: 'approve', sha: text.sha }), onCorrect: (correction) => send({ do: 'correct', correction }), onClose: () => setReading(false) }))
}

// « Avancement » : the LGGRI overview diagram (docs/diagrams/1. Vue d'ensemble LGGRI.drawio), the six
// phases, as stops on one line: the phases done in their colour, the current one ringed, the later ones faded.
function PhasesPanel({ data, onOpenPhase }) {
  const all = data.phases.map(phaseCounts)
  const done = all.reduce((n, c) => n + c.done, 0)
  const total = all.reduce((n, c) => n + c.total, 0)
  const solutions = data.summary?.solution_notebooks || []
  const notebook = data.summary?.notebook
  // The phase whose summaries are open: the user's choice (0: closed), else the furthest phase that has some
  const key = `uqac-summaries-${data.project?.id}`
  const [chosen, setChosen] = useState(() => readStore('sessionStorage', key, null))
  const choose = (n) => { setChosen(n); writeStore('sessionStorage', key, n) }
  const summaries = data.phases.map((p) => ({ phase: p, rows: phaseSummaries(data, p) })).filter((s) => s.rows.some((r) => r.file || r.audio))
  const opened = chosen === 0 ? null : summaries.find((s) => s.phase.number === chosen) || summaries[summaries.length - 1]
  const stop = (number, name, status, text) => h('li', { key: number, className: `uqac-stop uqac-tint is-${status}`, style: { '--hue': phaseHue(number), '--next': phaseHue(number + 1) }, 'aria-current': status === 'current' ? 'step' : undefined },
    h('button', { type: 'button', className: 'uqac-stop-open uqac-focus', title: `Ouvrir la phase ${number}`, onClick: () => onOpenPhase?.(String(number)) },
      h('span', { className: 'uqac-stop-mark' },
        h(PhaseBadge, { number, size: status === 'current' ? 46 : 42 }),
        status === 'done' && h('span', { className: 'uqac-stop-check' }, h(Icon, { name: 'check', size: 11, strokeWidth: 3.5 }))),
      h('span', { className: 'uqac-stop-name' }, `${number} · ${name}`)),
    h('div', { className: 'uqac-stop-text' }, text.filter(Boolean)))
  const items = data.phases.map((p, i) => {
    const c = all[i]
    const doc = phaseDeliverable(data.summary, p.number)
    const mine = opened?.phase.number === p.number
    return stop(p.number, p.name, p.status, [
      h('span', { key: 's' }, `${STATUS_LABEL[p.status]} · ${p.board_exists ? `${c.done} / ${c.total} étapes` : plural(c.total, 'étape prévue', 'étapes prévues')}`),
      p.status === 'current' && p.board_exists && h(Bar, { key: 'b', done: c.done, total: c.total }),
      c.waiting > 0 && h('span', { key: 'w', style: { color: 'var(--uqac-attention)', fontWeight: 600 } }, `${c.waiting} en attente de vous`),
      doc && h('button', { key: 'd', type: 'button', className: 'uqac-link uqac-small uqac-focus', style: { textDecoration: 'underline' }, title: `Ouvrir ${doc.label} ${doc.version} dans Word`, onClick: () => openInWindows(data.project, doc.kind) }, `Ouvrir la ${doc.version} dans Word`),
      p.video?.file && h('button', {
        key: 'v', type: 'button', className: 'uqac-file uqac-focus', title: `Regarder la vidéo de présentation V${p.video.file.version} de la phase ${p.number}${p.video.file.outdated ? ' (pas à jour)' : ''}`,
        onClick: () => openInWindows(data.project, 'file', { path: p.video.file.path })
      }, h(Icon, { name: 'play', size: 12 }), h('span', {}, 'Regarder la vidéo')),
      p.video?.file?.outdated && h('span', { key: 'vo', className: 'uqac-muted' }, 'Vidéo pas à jour'),
      p.number === 2 && (notebook || solutions.length > 0) && h('span', { key: 'n', className: 'uqac-muted' },
        [notebook && plural(notebook.sources ?? 0, 'source'), solutions.length > 0 && plural(solutions.length, 'solution')].filter(Boolean).join(' · ')),
      summaries.some((s) => s.phase === p) && h('button', {
        key: 'r', type: 'button', className: `uqac-file uqac-focus uqac-stop-sums ${mine ? 'is-open' : ''}`, 'aria-expanded': mine, 'aria-controls': mine ? 'uqac-summaries' : undefined,
        title: `Lire ou écouter les résumés de la phase ${p.number}, étape par étape`, onClick: () => choose(mine ? 0 : p.number)
      }, h(Icon, { name: 'headphones', size: 12 }), h('span', {}, 'Résumés'))
    ])
  })
  return h(Section, { title: 'Avancement', icon: 'activity', aside: `${done} / ${total} étapes terminées` },
    h('ol', { className: 'uqac-path' }, items),
    opened && h(SummariesPanel, { key: opened.phase.number, data, phase: opened.phase, rows: opened.rows, onClose: () => choose(0) }))
}

const TIMELINE_ICON = { step: 'check', version: 'file-text', round: 'message', file: 'download' }
const TIMELINE_KIND = { step: 'Étape terminée', version: 'Livrable', round: 'Questions', file: 'Fichier fourni' }

function TimelineSection({ data, scope }) {
  const events = (data.summary?.timeline || []).filter((e) => !scope || String(e.phase) === String(scope.number))
  const [shown, setShown] = useState(15)
  return h(Section, { title: 'Activité récente', icon: 'clock', aside: events.length ? plural(events.length, 'événement') : '' },
    !events.length
      ? h(Empty, { icon: 'clock' }, `Rien encore : l\u2019activité ${scope ? 'de la phase' : 'du projet'} apparaîtra ici.`)
      : h('div', { className: 'uqac-rows' },
        events.slice(0, shown).map((e, i) => h('div', { key: `${e.ts}-${i}`, className: 'uqac-row' },
          h('span', { className: `uqac-tl-icon is-${e.kind}`, 'aria-hidden': true }, h(Icon, { name: TIMELINE_ICON[e.kind] || 'dot', size: 12 })),
          h('div', { className: 'uqac-grow flex flex-col gap-0.5' },
            h('span', {}, h('span', { className: 'uqac-muted' }, `${TIMELINE_KIND[e.kind] || e.kind} · `), h('span', { className: 'uqac-strong' }, e.title)),
            e.detail && h('span', { className: 'uqac-muted uqac-small line-clamp-2' }, e.detail)),
          h('span', { className: 'uqac-muted uqac-small', style: { whiteSpace: 'nowrap', textAlign: 'right' }, title: e.when.replace('T', ' ') },
            ago(e.ts), h('br', {}), `Phase ${e.phase}`)))),
    events.length > shown && h('button', { type: 'button', className: 'uqac-link', onClick: () => setShown(shown + 15) }, `Afficher plus (${events.length - shown})`))
}

function WaitingSection({ data, scope }) {
  const items = []
  const shown = !scope || scope.number === data.current ? nextAction(data).card?.id : null  // in the header already
  for (const p of scope ? [scope] : data.phases) {
    for (const c of p.cards || []) {
      if (c.status === 'blocked' && c.id !== shown) items.push({ key: c.id, title: c.title, phase: p, note: (c.comments || []).slice(-1)[0] || '' })
    }
  }
  const pending = (!scope || scope.number === data.current) ? pendingText(data.phases.find((p) => p.number === data.current)?.resume?.pending) : ''
  if (!items.length && !pending) return null
  return h(Section, { title: 'En attente de vous', icon: 'alert' },
    h('div', { className: 'uqac-rows' },
      items.map((it) => h('div', { key: it.key, className: 'uqac-row' },
        h(Chip, { tone: 'is-waiting', dot: true }, `Phase ${it.phase.number}`),
        h('div', { className: 'uqac-grow flex flex-col gap-0.5' }, h('span', { className: 'uqac-strong' }, it.title), it.note && h('span', { className: 'uqac-soft line-clamp-3 whitespace-pre-line' }, it.note)))),
      pending && h(Field, { label: 'Questions en attente', value: pending })),
    h('div', { className: 'uqac-muted uqac-small' }, 'Pour répondre : le bouton en haut de la page, ou la touche R.'))
}

function IdentitySection({ data }) {
  const s = data.summary || {}
  const id = s.identity || {}
  const resumeNote = data.phases.find((p) => p.number === data.current)?.resume
  return h(Section, { title: 'Le projet', icon: 'user', fold: 'identity' },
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

const PEOPLE_GROUPS = [
  ['roles', 'Rôles de l\u2019initiative'],
  ['beneficiaries', 'Services et groupes qui en bénéficient'],
  ['execution', 'Réalisation du projet (dossier d\u2019affaires)']
]

/** « Personnes concernées », in the view of phase 1: everyone the fiche names, and who carries the project out once
 * the dossier d'affaires says it, each with what they do in the project. */
function PeopleSection({ data, scope }) {
  if (scope?.number !== 1) return null
  const people = data.summary?.people || []
  const row = (p, i) => h('tr', { key: i },
    h('td', null, h('div', { className: 'uqac-person' },
      p.unknown ? h('span', { className: 'uqac-person-none' }, h(Icon, { name: 'user', size: 11 })) : h(Avatar, { name: p.name, size: 20 }),
      h('div', { className: 'uqac-grow' },
        h('div', { className: 'uqac-strong' }, p.name || 'À préciser'),
        (p.roles.length > 0 || p.service || p.email) && h('div', { className: 'uqac-muted' }, [...p.roles, p.service, p.email].filter(Boolean).join(' · '))))),
    h('td', null,
      h('div', { className: 'uqac-person-duty' },
        h('span', { className: p.responsibilities.length ? '' : 'uqac-muted' }, p.responsibilities.join(' · ') || 'À préciser'),
        p.unknown && h(Chip, { tone: 'is-waiting' }, 'Nom à préciser'),
        p.to_confirm && h(Chip, { title: 'Hypothèse de l\u2019agent, pas encore confirmée par vous' }, 'À confirmer'))))
  return h(Section, { title: 'Personnes concernées', icon: 'user', aside: people.length ? String(people.length) : null },
    people.length
      ? h('table', { className: 'uqac-table uqac-people' },
        h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Personne ou groupe'), h('th', { scope: 'col' }, 'Responsabilité dans le projet'))),
        PEOPLE_GROUPS.map(([id, label]) => {
          const list = people.filter((p) => p.group === id)
          return list.length > 0 && h('tbody', { key: id },
            h('tr', null, h('th', { colSpan: 2, scope: 'rowgroup', className: 'uqac-people-group' }, label)), list.map(row))
        }))
      : h(Empty, { icon: 'user' }, 'Les personnes et leurs responsabilités viendront de la fiche d\u2019initiative, une fois rédigée.'))
}

/** Opens in Word a copy of the latest version where what changed since the one before is in tracked changes. */
function CompareButton({ project, kind, version, ...rest }) {
  return h(Button, {
    ...rest,
    title: `Ouvrir dans Word une copie où les changements depuis la ${version} sont en suivi des modifications`,
    onClick: () => openInWindows(project, 'comparison', { kind }),
    children: `Changements depuis ${version}`
  })
}

function DeliverablesSection({ data, scope }) {
  const list = (data.summary?.deliverables || []).filter((d) => !scope || d.phase === scope.number)
  // The (current) phase's deliverables not written yet
  const number = scope ? scope.number : data.current
  const expected = data.phases.find((p) => p.number === number)?.deliverables || []
  const notYet = scope?.status === 'upcoming' ? [] : expected.filter((e) => !list.some((d) => d.kind === e.kind)).map((e) => e.label)
  return h(Section, { title: scope ? (expected.length > 1 ? 'Livrables de la phase' : 'Livrable de la phase') : 'Livrables', icon: 'file-text' },
    !list.length && h(Empty, { icon: 'file' }, 'Aucun livrable rédigé pour l\u2019instant.'),
    list.length > 0 && h('div', { className: 'uqac-rows' },
      list.map((d) => h('div', { key: d.kind, className: 'uqac-row', style: { alignItems: 'center' } },
        h('div', { className: 'uqac-grow flex flex-col gap-1' },
          h('div', { className: 'flex flex-wrap items-center gap-1.5' },
            h(FileType, { name: d.file || 'x.docx' }),
            h('span', { className: 'uqac-strong' }, d.label),
            h(Chip, {}, d.version),
            d.statut && h(Chip, {}, d.statut),
            d.comments > 0 && h(Chip, { tone: 'is-waiting' }, `${plural(d.comments, 'commentaire')} dans Word`),
            d.comparison?.comments + d.comparison?.edits > 0 && h(Chip, { tone: 'is-waiting', title: 'Commentaires et textes changés dans la copie de comparaison : l\u2019agent les lit aussi' }, `${plural(d.comparison.comments + d.comparison.edits, 'remarque')} dans la comparaison`)),
          h('span', { className: 'uqac-muted uqac-small', style: { wordBreak: 'break-all' } }, d.file),
          h('span', { className: 'uqac-muted uqac-small' }, `Phase ${d.phase} · modifié le ${d.modified} · ${plural(d.versions, 'version')} dans le dossier`),
          d.open_in_word && h('span', { className: 'uqac-small', style: { color: 'var(--uqac-attention)' } }, 'Ouvert dans Word : enregistrez-le (Ctrl+S) pour que l\u2019agent voie vos changements.')),
        d.comparison?.with && h(CompareButton, { project: data.project, kind: d.kind, version: d.comparison.with, size: 'sm', variant: 'ghost' }),
        h(Button, { size: 'sm', variant: 'outline', onClick: () => openInWindows(data.project, d.kind), children: 'Ouvrir' })))),
    notYet.length > 0 && h('div', { className: 'uqac-muted uqac-small' }, `Pas encore rédigé : ${notYet.join(', ')}.`))
}

function FiguresSection({ data, scope }) {
  const figures = data.summary?.figures || []
  const affaires = (data.summary?.deliverables || []).some((d) => d.kind === 'affaires')
  if (!figures.length || (scope && scope.number !== (affaires ? 3 : 2))) return null
  // The dossier d'affaires' figures replace the dossier d'opportunité's once it is written
  return h(Section, { title: 'Chiffres clés', icon: 'chart', aside: (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'Dossier d\u2019affaires' : 'Dossier d\u2019opportunité' },
    h('div', { className: 'uqac-rows' }, figures.map(([label, value]) => h(Field, { key: label, label, value }))))
}

// « SourceBook du projet »: the project's notebook (the reference of the whole project, from phase 2 on), each
// solution's and each phase's, every one opened in SourceBook on a click, like the phase view's own card.
function SourceBookSection({ data }) {
  const s = data.summary || {}
  const nb = s.notebook
  const solutions = s.solution_notebooks || []
  const phases = (data.phases || []).filter((p) => p.notebook)
  return h(Section, { title: 'SourceBook du projet', icon: 'book', aside: nb?.sources != null ? plural(nb.sources, 'source') : 'La référence du projet' },
    h('div', { className: 'uqac-rows' },
      h(Field, {
        label: 'Notebook du projet',
        value: nb
          ? h(NotebookLink, { nb, children: nb.title || nb.id })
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
  return h(Section, { title: 'Historique', icon: 'history', fold: 'history', aside: 'Tiré des tableaux d\u2019historique des livrables' },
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
    h('span', { className: 'uqac-aud-num', 'aria-hidden': true }, item.number ? String(item.number).padStart(2, '0') : h(Icon, { name: 'headphones', size: 13 })),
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
  return h(Section, { title: 'Résumés audio', icon: 'headphones', aside: items.length ? plural(items.length, 'enregistrement') : '' },
    !items.length
      ? h(Empty, { icon: 'headphones' }, 'Aucun résumé audio pour l\u2019instant : chaque étape et chaque phase terminées en auront un, à écouter ici.')
      : groups.map((g) => h('div', { key: g.phase },
        h('div', { className: 'uqac-aud-phase' }, `Phase ${g.phase} · ${g.name} · ${plural(g.items.filter((it) => it.number).length, 'étape')}`),
        g.items.map((it) => h(AudioRow, { key: `${it.phase}-${it.number}-${it.key}`, item: it, project: data.project })))))
}

// ---------------------------------------------------------------------------
// The project's views « À préciser », « Relecture » and « Solutions »: the latest version of a deliverable, read by
// the plugin (GET /workspace/{id}/review). What the user writes there is kept as a draft in this app, then sent as one
// request bound to the version shown (POST /workspace/{id}/request): the plugin saves it in the project and the
// agent, opened by « Reprendre », does it. The page never changes a document itself.
// ---------------------------------------------------------------------------

const projectPath = (project, end) => `/workspace/${encodeURIComponent(project.id)}${end}`

function useReview(project, kind, enabled = true) {
  return useQuery({
    queryKey: [ID, 'review', project.id, kind || ''],
    queryFn: () => backendFetch(projectPath(project, `/review?kind=${encodeURIComponent(kind || '')}`)),
    refetchInterval: 20000,
    enabled
  })
}

/** What the user is writing, kept in this app until it is sent. */
function useDraft(key) {
  const [state, setState] = useState(() => ({ key, value: readStore('localStorage', key, {}) }))
  const value = state.key === key ? state.value : readStore('localStorage', key, {})
  const latest = useRef(null)
  latest.current = { key, value }
  // Written at once, not in a state updater: React drops an updater when the view closes first (sending opens a chat)
  const set = (change) => {
    const next = change(latest.current.key === key ? latest.current.value : readStore('localStorage', key, {}))
    latest.current = { key, value: next }
    writeStore('localStorage', key, next)
    setState({ key, value: next })
  }
  return [value, set]
}

async function sendRequest(project, doc, kind, items) {
  await backendFetch(projectPath(project, '/request'), {
    method: 'POST',
    body: { kind, document: doc.kind, file: doc.file, sha: doc.sha, items }
  })
}

function refreshReview(project) {
  queryClient.invalidateQueries({ queryKey: [ID, 'review', project.id] })
  refreshProject(project)
}

const sayError = (e) => host.notify?.({ kind: 'error', message: backendMessage(e) })

/** The tabs of the deliverables of the project; « counts »: what to show after each name. */
function DocumentTabs({ documents, value, onChange, counts }) {
  if ((documents || []).length < 2) return null
  return h(Segmented, {
    value,
    onChange,
    options: documents.map((d) => ({ id: d.kind, label: counts?.[d.kind] != null ? `${d.label} (${counts[d.kind]})` : d.label }))
  })
}

/** Loading, error and « no document » of the three views; else children(document, documents). */
function WithReview({ query, empty, children }) {
  const { data, isLoading, error, refetch } = query
  if (isLoading) return h('div', { className: 'uqac-card uqac-section' }, h(Skel, { height: 16, width: '40%' }), h(Skel, { height: 12 }), h(Skel, { height: 12, width: '80%' }))
  if (error || !data) return jsx(ErrorState, { title: 'Document indisponible', description: backendMessage(error), onRetry: () => refetch() })
  if (!data.document) return h(Empty, { icon: 'file' }, empty)
  return h('div', { className: 'uqac-stack uqac-fade' }, h(Warnings, { items: data.warnings }), children(data.document, data.documents))
}

/** The requests the agent has not done yet, with « Transmettre » (opens its chat) and « Retirer ». */
function RequestsSection({ data }) {
  const [busy, setBusy] = useState(null)
  const open = (data.summary?.requests || []).filter((r) => r.open)
  if (!open.length) return null
  const withdraw = async (r) => {
    setBusy(r.path)
    try {
      await backendFetch(projectPath(data.project, '/request/cancel'), { method: 'POST', body: { path: r.path } })
    } catch (e) {
      sayError(e)
    }
    setBusy(null)
    refreshReview(data.project)
  }
  return h(Section, { title: 'Vos demandes à l\u2019agent', icon: 'message', aside: `${plural(open.length, 'demande')} à traiter` },
    h('div', { className: 'uqac-rows' },
      open.map((r) => h('div', { key: r.path, className: 'uqac-row', style: { alignItems: 'center' } },
        h(Chip, { tone: 'is-current' }, r.label),
        h('div', { className: 'uqac-grow flex flex-col gap-0.5' },
          h('span', {}, r.kind === 'approval' ? r.document : `${plural(r.count, 'élément')} · ${r.document}`),
          h('span', { className: 'uqac-muted uqac-small' }, `Faite le ${r.made}`)),
        h(Button, { size: 'sm', variant: 'ghost', title: 'Lire la demande', onClick: () => openDocument(data.project, { name: r.name, path: r.path }), children: 'Lire' }),
        h(Button, { size: 'sm', variant: 'ghost', disabled: busy === r.path, title: 'L\u2019agent ne la fera pas', onClick: () => withdraw(r), children: 'Retirer' })))),
    h('div', { className: 'uqac-row-between', style: { flexWrap: 'wrap' } },
      h('span', { className: 'uqac-muted uqac-small' }, 'L\u2019agent les fait dès qu\u2019il reprend le projet.'),
      h(Button, { size: 'sm', style: CTA, onClick: () => resume(data.project), children: 'Transmettre à l\u2019agent' })))
}

// --- « À préciser » ---

const MISSING_KINDS = [['all', 'Tout'], ['people', 'Personnes'], ['dates', 'Dates et durées'], ['costs', 'Coûts'], ['efforts', 'Efforts'], ['other', 'Autres']]

/** The context only says the label again (« Approuvé par · À préciser »): not shown. */
const repeats = (m) => m.context.replace(/À préciser|À attribuer/gi, '').replace(/[\s·:.]+$/, '') === m.label

function MissingView({ data }) {
  const project = data.project
  const [kind, setKind] = useState('')
  const [only, setOnly] = useState('all')
  const [sending, setSending] = useState(false)
  const query = useReview(project, kind)
  const doc = query.data?.document
  const [draft, setDraft] = useDraft(`uqac-values-${project.id}-${doc?.kind || kind}`)
  return h(WithReview, { query, empty: 'Aucun livrable rédigé pour l\u2019instant : ce qui reste à préciser s\u2019affichera ici.' }, (document, documents) => {
    const list = document.missing
    const ready = list.filter((m) => (draft[m.id] || '').trim())
    const shown = list.filter((m) => only === 'all' || m.kind === only)
    const groups = []
    for (const m of shown) {
      if (groups[groups.length - 1]?.section === m.section) groups[groups.length - 1].items.push(m)
      else groups.push({ section: m.section, items: [m] })
    }
    const send = async () => {
      setSending(true)
      try {
        await sendRequest(project, document, 'values', ready.map((m) => ({
          section: m.section, label: m.fields.length ? `${m.label} — ${m.fields.join(', ')}` : m.label, value: draft[m.id]
        })))
        setDraft((old) => Object.fromEntries(Object.entries(old).filter(([id]) => !ready.some((m) => m.id === id))))
        refreshReview(project)
        await resume(project)
      } catch (e) {
        sayError(e)
      }
      setSending(false)
    }
    return [
      h('div', { key: 'bar', className: 'uqac-viewbar' },
        h(DocumentTabs, { documents, value: document.kind, onChange: (k) => { setKind(k); setOnly('all') }, counts: data.summary?.missing }),
        list.length > 0 && h('div', { className: 'flex flex-wrap gap-1.5', role: 'group', 'aria-label': 'Type de renseignement' },
          MISSING_KINDS.map(([id, label]) => {
            const n = id === 'all' ? list.length : list.filter((m) => m.kind === id).length
            return n > 0 && h('button', { key: id, type: 'button', 'aria-pressed': only === id, className: `uqac-view-tab uqac-focus ${only === id ? 'is-selected' : ''}`, onClick: () => setOnly(id) }, `${label} · ${n}`)
          }))),
      !list.length && h(Empty, { key: 'none', icon: 'check' }, `Rien n\u2019est « À préciser » dans ${document.file}.`),
      list.length > 0 && h('p', { key: 'how', className: 'uqac-muted uqac-small', style: { margin: 0 } },
        `Écrivez ce que vous savez, laissez le reste vide. L\u2019agent en fera la version suivante de ${document.label} (${document.version} est gardée). Les totaux sont calculés : ils ne sont pas demandés.`),
      groups.map((g, i) => h('section', { key: `${g.section}-${i}`, className: 'uqac-card uqac-section' },
        h('h3', { className: 'uqac-section-title' }, g.section, h('span', { className: 'uqac-muted uqac-small' }, String(g.items.length))),
        h('div', { className: 'uqac-rows' }, g.items.map((m) => h('div', { key: m.id, className: 'uqac-ask' },
          h('label', { htmlFor: `uqac-v-${m.id}`, className: 'flex min-w-0 flex-col gap-0.5' },
            h('span', { className: 'uqac-strong' }, m.label),
            m.fields.length > 0 && h('span', { className: 'uqac-soft uqac-small' }, m.fields.join(' · ')),
            !m.fields.length && !repeats(m) && h('span', { className: 'uqac-muted uqac-small line-clamp-2', title: m.context }, m.context)),
          h('textarea', {
            id: `uqac-v-${m.id}`,
            className: 'uqac-input uqac-area',
            rows: 1,
            maxLength: 4000,
            placeholder: m.fields.length > 1 ? `${m.fields[0]} : … ; ${m.fields[1]} : …` : 'À préciser',
            value: draft[m.id] || '',
            onChange: (e) => { const v = e.target.value; setDraft((old) => ({ ...old, [m.id]: v })) }
          })))))),
      list.length > 0 && h('div', { key: 'send', className: 'uqac-sendbar' },
        h('span', { className: ready.length ? 'uqac-strong' : 'uqac-muted' }, ready.length ? `${plural(ready.length, 'réponse')} sur ${list.length}` : 'Aucune réponse écrite'),
        h('span', { className: 'uqac-muted uqac-small uqac-grow' }, 'Gardé dans cette page tant que ce n\u2019est pas envoyé.'),
        h(Button, { size: 'sm', style: CTA, disabled: !ready.length || sending, onClick: send, children: sending ? 'Envoi…' : 'Envoyer à l\u2019agent' }))
    ]
  })
}

// --- « Relecture » ---

const UNKNOWN = /(À préciser|À attribuer)/gi

/** A text of the document, its « À préciser » highlighted. */
const marked = (text) => String(text).split(UNKNOWN).map((part, i) => (i % 2 ? h('mark', { key: i, className: 'uqac-mark' }, part) : part))

function DocBlock({ block }) {
  if (block.type === 'heading') return h(`h${Math.min(block.level + 1, 6)}`, { className: `uqac-dh is-${Math.min(block.level, 4)}` }, marked(block.text))
  if (block.type !== 'table') return h('p', { className: block.type === 'item' ? 'uqac-ditem' : 'uqac-dp' }, marked(block.text))
  const cell = (tag) => (c, i) => h(tag, { key: i }, c.split(' / ').map((line, j) => h('div', { key: j }, marked(line))))
  return h('div', { style: { overflowX: 'auto' } }, h('table', { className: 'uqac-dtable' },
    block.header && h('thead', {}, h('tr', {}, block.rows[0].map(cell('th')))),
    h('tbody', {}, block.rows.slice(block.header ? 1 : 0).map((r, i) => h('tr', { key: i }, r.map(cell('td')))))))
}

function CheckLine({ ok, children, action }) {
  return h('div', { className: `uqac-checkline ${ok ? 'is-ok' : ''}` }, h(Icon, { name: ok ? 'check' : 'alert', size: 14 }), h('span', { className: 'uqac-grow' }, children), action)
}

function ReviewView({ data, onSection }) {
  const project = data.project
  const [kind, setKind] = useState('')
  const [editing, setEditing] = useState(null)
  const [confirm, setConfirm] = useState(false)
  const [sending, setSending] = useState(false)
  const query = useReview(project, kind)
  const doc = query.data?.document
  // The corrections belong to the version read: block numbers mean nothing in another one
  const [draft, setDraft] = useDraft(`uqac-fixes-${project.id}-${doc?.sha || ''}`)
  return h(WithReview, { query, empty: 'Aucun livrable rédigé pour l\u2019instant : vous le relirez et l\u2019approuverez ici.' }, (document, documents) => {
    let section = ''
    const where = {}
    for (const b of document.blocks) {
      if (b.type === 'heading') section = b.text
      where[b.id] = section
    }
    const text = (b) => (b.text || b.rows[0].filter(Boolean).join(' · ')).slice(0, 160)
    const fixes = document.blocks.filter((b) => (draft[b.id] || '').trim())
    const outline = document.blocks.filter((b) => b.type === 'heading' && b.level <= 3)
    const { approval } = document
    const send = async (what) => {
      setSending(true)
      try {
        await sendRequest(project, document, what, what === 'approval' ? [] : fixes.map((b) => ({ section: where[b.id], label: `« ${text(b)} »`, value: draft[b.id] })))
        if (what === 'correction') setDraft(() => ({}))
        refreshReview(project)
        await resume(project)
      } catch (e) {
        sayError(e)
        refreshReview(project)
      }
      setSending(false)
    }
    const jump = (id) => window.document.getElementById(`uqac-b-${id}`)?.scrollIntoView({ block: 'start', behavior: 'smooth' })
    const blocked = document.open_in_word ? 'Le document est ouvert dans Word : enregistrez-le et fermez-le d\u2019abord.'
      : fixes.length ? 'Envoyez ou effacez vos corrections d\u2019abord.' : approval.why
    return [
      h(DocumentTabs, { key: 'tabs', documents, value: document.kind, onChange: (k) => { setKind(k); setEditing(null) } }),
      h('div', { key: 'body', className: 'uqac-review' },
        h('article', { className: 'uqac-card uqac-paper' },
          document.blocks.map((b) => h('div', { key: b.id, id: `uqac-b-${b.id}`, className: `uqac-block ${draft[b.id] ? 'has-note' : ''}` },
            h(DocBlock, { block: b }),
            editing !== b.id && h('button', { type: 'button', className: 'uqac-note-btn uqac-focus', title: 'Demander une correction ici', 'aria-label': `Demander une correction : ${text(b)}`, onClick: () => setEditing(b.id) }, h(Icon, { name: 'message', size: 13 })),
            editing === b.id
              ? h('div', { className: 'uqac-note' },
                h('textarea', { autoFocus: true, className: 'uqac-input uqac-area', rows: 2, maxLength: 4000, 'aria-label': 'Correction demandée', placeholder: 'Que faut-il changer ici ?', value: draft[b.id] || '', onChange: (e) => { const v = e.target.value; setDraft((old) => ({ ...old, [b.id]: v })) } }),
                h('div', { className: 'flex gap-2' },
                  h(Button, { size: 'sm', variant: 'outline', onClick: () => setEditing(null), children: 'Garder' }),
                  h(Button, { size: 'sm', variant: 'ghost', onClick: () => { setDraft((old) => { const { [b.id]: _gone, ...rest } = old; return rest }); setEditing(null) }, children: 'Effacer' })))
              : draft[b.id] && h('button', { type: 'button', className: 'uqac-note is-kept uqac-focus', onClick: () => setEditing(b.id) }, h(Icon, { name: 'message', size: 13 }), draft[b.id])))),
        h('aside', { className: 'uqac-col uqac-sticky' },
          h('section', { className: 'uqac-card uqac-section' },
            h('div', { className: 'flex flex-wrap items-center gap-2' },
              h('span', { className: 'uqac-hero-title' }, `${document.label} ${document.version}`),
              approval.approved && h(Chip, { tone: 'is-done', dot: true }, 'Approuvé')),
            h('span', { className: 'uqac-muted uqac-small', style: { overflowWrap: 'anywhere' } }, `${document.file} · modifié ${ago(document.modified)}`),
            h('div', { className: 'flex flex-col gap-1.5' },
              h(CheckLine, { ok: !document.missing.length, action: document.missing.length > 0 && h('button', { type: 'button', className: 'uqac-link uqac-focus', onClick: () => onSection('missing') }, 'Compléter') },
                document.missing.length ? `${plural(document.missing.length, 'élément')} « À préciser »` : 'Rien n\u2019est « À préciser »'),
              h(CheckLine, { ok: !document.hypotheses }, document.hypotheses ? `${plural(document.hypotheses, 'hypothèse ou estimation', 'hypothèses ou estimations')} à confirmer` : 'Aucune hypothèse à confirmer'),
              h(CheckLine, { ok: !document.unresolved }, document.unresolved ? `${plural(document.unresolved, 'commentaire')} Word non résolu${document.unresolved > 1 ? 's' : ''}` : 'Aucun commentaire Word en attente'),
              document.solutions && document.kind === 'affaires' && h(CheckLine, { ok: document.solutions.decided }, document.solutions.decided ? 'Une solution est recommandée' : 'Aucune solution recommandée')),
            document.comparison?.with && h(CompareButton, { project, kind: document.kind, version: document.comparison.with, variant: 'outline' }),
            h(Button, { style: CTA, disabled: !approval.can || !!blocked || sending, onClick: () => setConfirm(true), children: `Approuver ${document.version}` }),
            blocked && h('span', { className: 'uqac-muted uqac-small' }, blocked),
            h(Button, { variant: 'outline', disabled: !fixes.length || sending, onClick: () => send('correction'), children: fixes.length ? `Envoyer ${plural(fixes.length, 'correction')}` : 'Demander une correction' }),
            !fixes.length && h('span', { className: 'uqac-muted uqac-small' }, 'Passez sur un passage du document, puis cliquez sur la bulle pour écrire une correction.'),
            h(Button, { size: 'sm', variant: 'ghost', onClick: () => openInWindows(project, document.kind), children: 'Ouvrir dans Word' })),
          outline.length > 1 && h('nav', { className: 'uqac-card uqac-section uqac-outline', 'aria-label': 'Plan du document' },
            h('h3', { className: 'uqac-section-title' }, 'Plan'),
            outline.map((b) => h('button', { key: b.id, type: 'button', className: 'uqac-link uqac-focus', style: { paddingLeft: (b.level - 1) * 10 }, title: b.text, onClick: () => jump(b.id) }, b.text))))),
      jsx(ConfirmDialog, {
        open: confirm,
        onClose: () => setConfirm(false),
        onConfirm: async () => { setConfirm(false); await send('approval') },
        title: `Approuver ${document.label} ${document.version} ?`,
        description: `Votre décision porte sur ${document.file}, tel qu\u2019il est affiché.${document.missing.length ? ` Il contient encore ${plural(document.missing.length, 'élément')} « À préciser ».` : ''} L\u2019agent l\u2019enregistre et passe à la suite. Si le document change avant, l\u2019approbation ne vaut plus et l\u2019agent vous la redemande.`,
        confirmLabel: 'Approuver',
        busyLabel: 'En cours…',
        cancelLabel: 'Annuler'
      }, 'confirm')
    ]
  })
}

// --- « Solutions » ---

const LEVEL_LABEL = ['Faible', 'Partielle', 'Bonne', 'Élevée']

function SolutionsView({ data }) {
  const project = data.project
  const [excluded, setExcluded] = useState(false)
  // The dossier d'affaires compares the solutions, whatever is written after it; it may not yet: then the dossier
  // d'opportunité's scenarios
  const latest = useReview(project, (data.summary?.deliverables || []).some((d) => d.kind === 'affaires') ? 'affaires' : '')
  const older = !!latest.data?.document && !latest.data.document.solutions && latest.data.documents.some((d) => d.kind === 'dossier') && latest.data.document.kind !== 'dossier'
  const second = useReview(project, 'dossier', older)
  return h(WithReview, { query: older ? second : latest, empty: 'Les solutions comparées s\u2019afficheront ici, avec le dossier d\u2019opportunité.' }, (document) => {
    const found = document.solutions
    if (!found) return h(Empty, { icon: 'compass' }, `${document.label} ${document.version} ne compare pas encore de solutions.`)
    const order = (o) => (o.recommended ? 0 : o.fallback ? 1 : o.excluded ? 3 : 2)
    const options = [...found.options].sort((a, b) => order(a) - order(b))
    const shown = options.filter((o) => excluded || !o.excluded)
    const hidden = options.length - shown.length
    const tone = (o) => (o.recommended ? 'is-best' : o.fallback ? 'is-second' : '')
    return [
      h('div', { key: 'bar', className: 'uqac-row-between', style: { flexWrap: 'wrap' } },
        h('span', { className: 'uqac-muted uqac-small' }, `Tel qu\u2019écrit dans ${document.file}. Aucune note n\u2019est ajoutée par la page.`),
        (hidden > 0 || excluded) && h('button', { type: 'button', className: 'uqac-link uqac-focus', onClick: () => setExcluded(!excluded) }, excluded ? 'Masquer les solutions écartées' : `Afficher ${plural(hidden, 'solution écartée', 'solutions écartées')}`)),
      h('div', { key: 'table', className: 'uqac-card uqac-compare', tabIndex: 0, role: 'region', 'aria-label': 'Comparaison des solutions' },
        h('table', {},
          h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Critère'),
            shown.map((o) => h('th', { key: o.name, scope: 'col', className: tone(o) },
              h('div', { className: 'flex flex-col items-start gap-1.5' },
                o.recommended ? h(Chip, { tone: 'is-done', dot: true }, 'Recommandée') : o.fallback ? h(Chip, { tone: 'is-current', dot: true }, 'Rechange') : o.excluded ? h(Chip, {}, 'Écartée') : null,
                h('span', {}, o.name)))))),
          h('tbody', {}, found.criteria.map((c) => h('tr', { key: c }, h('th', { scope: 'row' }, c),
            shown.map((o) => h('td', { key: o.name, className: tone(o) },
              c.startsWith('Adéquation') && o.level != null && h('div', { className: 'uqac-level', role: 'img', 'aria-label': `Adéquation : ${LEVEL_LABEL[o.level]}` }, [1, 2, 3].map((n) => h('span', { key: n, className: n <= o.level ? 'is-on' : '' }))),
              h('div', { className: o.values[c] ? '' : 'uqac-muted' }, marked(o.values[c] || '—'))))))))),
      found.risks.length > 0 && h(Section, { key: 'risks', title: found.decided ? 'Risques de la solution recommandée' : 'Risques', icon: 'alert', aside: plural(found.risks.length, 'risque') },
        h('div', { style: { overflowX: 'auto' } }, h('table', { className: 'uqac-table' },
          h('thead', {}, h('tr', {}, ['Risque', 'Gravité initiale', 'Après mesures'].map((t) => h('th', { key: t }, t)))),
          h('tbody', {}, found.risks.map((r) => h('tr', { key: r.title }, h('td', {}, r.title), h('td', { style: { whiteSpace: 'nowrap' } }, h(Gravity, { value: r.before })), h('td', { style: { whiteSpace: 'nowrap' } }, h(Gravity, { value: r.after }))))))))
    ]
  })
}

function Gravity({ value }) {
  if (!value) return h('span', { className: 'uqac-muted' }, '—')
  const tone = /élevé/i.test(value) ? 'is-waiting' : /faible/i.test(value) ? 'is-done' : ''
  return h(Chip, { tone }, value)
}

// The project's dashboard and each phase's are one layout, for the whole project or scoped to one phase (« scope »):
// the tiles, the full-width cards (the six phases), then the main work on the left (2/3) and the context on the right
// (1/3), then the folded cards. A phase
// has its own « Étapes » (its steps as stops on one line), « Avancement de la phase » (its steps, or its kanban board) and « SourceBook de la phase », and the
// resume note of the current phase; it leaves out « Résumés audio » (each step plays its own) and « Le projet ».
// To show more, add a component to one of the lists: each receives { data, scope, phase, project, onOpenPhase }.
const DASHBOARD = {
  project: {
    top: [RequestsSection, PhasesPanel],
    main: [WaitingSection, DeliverablesSection],
    side: [FiguresSection],
    folded: []
  },
  details: {
    top: [],
    main: [TimelineSection, AudioSection],
    side: [SourceBookSection, IdentitySection],
    folded: [HistorySection]
  },
  phase: {
    top: [StepsPanel, VideoSection],
    main: [PeopleSection, PhaseProgressSection, WaitingSection, DeliverablesSection, TimelineSection],
    side: [ResumeSection, PhaseSourceBookSection, FiguresSection],
    folded: [HistorySection, RestartSection]
  }
}

// The project's views, in its « Tableau de bord » tab: the summary first, everything else one click away.
const VIEWS = [['summary', 'Résumé', 'flag'], ['missing', 'À préciser', 'notes'], ['review', 'Relecture', 'file-check'], ['solutions', 'Solutions', 'compass'], ['details', 'Détails', 'history']]

function ViewTabs({ data, value, onChange }) {
  const s = data.summary || {}
  const latest = latestDeliverable(s)
  const count = { missing: latest ? s.missing?.[latest.kind] : 0, review: nextAction(data).approve ? 1 : 0 }
  return h('div', { className: 'uqac-views', role: 'tablist', 'aria-label': 'Vues du projet' },
    VIEWS.map(([id, label, icon]) => h('button', { key: id, type: 'button', role: 'tab', 'aria-selected': id === value, className: `uqac-view-tab uqac-focus ${id === value ? 'is-selected' : ''}`, onClick: () => onChange(id) },
      h(Inl, { icon, size: 13 }, count[id] ? `${label} (${count[id]})` : label))))
}

function Dashboard({ data, scope, details, onOpenPhase, onSection }) {
  const props = { data, scope, phase: scope, project: data.project, onOpenPhase }
  const lists = DASHBOARD[scope ? 'phase' : details ? 'details' : 'project']
  const render = (list) => list.map((S, i) => h(S, { key: i, ...props }))
  return h('div', { className: 'flex flex-col uqac-fade', style: { gap: 18 } },
    !details && h(Tiles, { data, scope, onSection }),
    render(lists.top),
    h('div', { className: 'uqac-layout' },
      h('div', { className: 'uqac-col' }, render(lists.main)),
      h('div', { className: 'uqac-col' }, render(lists.side))),
    render(lists.folded))
}

function DashboardSkeleton() {
  return h('div', { className: 'flex flex-col', style: { gap: 18 } },
    h(Skel, { height: 140, style: { borderRadius: 18 } }),
    h('div', { className: 'uqac-tiles' }, [0, 1, 2, 3].map((i) => h('div', { key: i, className: 'uqac-card uqac-tile' }, h(Skel, { height: 40, width: 40 }), h('div', {}, h(Skel, { height: 10, width: '50%' }), h(Skel, { height: 20, width: '60%' }))))),
    h('div', { className: 'uqac-layout' }, [0, 1].map((i) => h('div', { key: i, className: 'uqac-card uqac-section' }, h(Skel, { height: 12, width: 140 }), h(Skel, { height: i ? 12 : 58 }), h(Skel, { height: 12, width: '80%' }), h(Skel, { height: 12, width: '70%' })))))
}

// ---------------------------------------------------------------------------
// « À faire maintenant » : the step waiting for the user, else the current step
// ---------------------------------------------------------------------------

/** The questions of the resume note, for the page: a lone one without its list dash. */
const pendingText = (text) => (text || '').replace(/^\s*-\s*/gm, (text || '').trim().split(/\n\s*-\s/).length > 1 ? '• ' : '')

export function nextAction(data) {
  const phase = (data?.phases || []).find((p) => p.number === data.current) || null
  const cards = phase?.cards || []
  const card = cards.find((c) => c.status === 'blocked') || cards.find((c) => c.current) ||
    cards.find((c) => c.status === 'ready') || null
  return {
    phase,
    card,
    waiting: card?.status === 'blocked',
    // its deliverable is to be read and approved, and the user has not decided yet
    approve: !!card?.approves &&
      !(data.summary?.requests || []).some((r) => r.open && r.phase === phase.number),
    next: phase?.resume?.next || '',
    asked: pendingText(phase?.resume?.pending),
    // the agent's resume note is also a comment of the card: its lines are for the agent, not for here
    note: (card?.comments || []).filter((c) => !/Mis à jour :/.test(c)).slice(-1)[0] || ''
  }
}

// ---------------------------------------------------------------------------
// A phase approved since the last visit: a short celebration, once (without motion when the system asks for less)
// ---------------------------------------------------------------------------

/** The phase just finished, compared with what this page last saw of the project; null once shown. */
function useApprovedPhase(projectId, phases) {
  const [phase, setPhase] = useState(null)
  const done = phases ? phases.filter((p) => p.status === 'done').length : null
  useEffect(() => {
    if (done == null) return
    const key = `uqac-phases-done-${projectId}`
    const before = readStore('localStorage', key, null)
    if (before === done) return
    writeStore('localStorage', key, done)
    if (before != null && done > before) setPhase(phases.filter((p) => p.status === 'done').pop())
  }, [projectId, done])
  return [phase, () => setPhase(null)]
}

function Celebration({ phase, next, onClose }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 7000)
    return () => clearTimeout(timer)
  }, [phase.number])
  const bits = Array.from({ length: 44 }, (_, i) => h('span', {
    key: i,
    className: 'uqac-paper-bit',
    'aria-hidden': true,
    style: { left: `${(i * 37) % 100}%`, background: phaseHue((i % 6) + 1), animationDelay: `${(i * 53) % 700}ms`, '--dx': `${((i * 29) % 120) - 60}px`, '--turn': `${240 + ((i * 71) % 480)}deg` }
  }))
  return h('div', { className: 'uqac-party uqac-tint', style: { '--hue': phaseHue(phase.number) } }, bits,
    h('div', { className: 'uqac-party-card', role: 'status' },
      h(PhaseBadge, { number: phase.number, size: 52 }),
      h('div', { className: 'flex min-w-0 flex-1 flex-col gap-1' },
        h('b', {}, `Phase ${phase.number} terminée !`),
        h('span', { className: 'uqac-soft' }, phase.name),
        next && h('span', { className: 'uqac-muted uqac-small' }, `La suite : ${next.number} · ${next.name}`)),
      h('button', { type: 'button', className: 'uqac-link uqac-focus', 'aria-label': 'Fermer', onClick: onClose }, h(Icon, { name: 'x', size: 16 }))))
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
    onDeleted([...(res?.report || []), ...(res?.warnings || []).map((w) => `✗ ${w}`)])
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

// Every error the plugin met and went on after (« warnings » of the routes): never hidden from the user.
function Warnings({ items }) {
  if (!items?.length) return null
  return h('div', { className: 'uqac-card uqac-section', role: 'status', style: { borderColor: 'var(--uqac-attention)' } },
    h('div', { className: 'flex items-center gap-2 uqac-strong', style: { color: 'var(--uqac-attention)' } },
      h(Icon, { name: 'alert', size: 15 }), items.length > 1 ? `${items.length} problèmes à signaler` : 'Un problème à signaler'),
    items.map((text, i) => h('div', { key: i, className: 'uqac-small', style: { overflowWrap: 'anywhere' } }, text)))
}

function DeleteReport({ lines, onClose }) {
  if (!lines?.length) return null
  return h('div', { className: 'uqac-card uqac-section' },
    h('div', { className: 'uqac-row-between' },
      h('span', { className: 'uqac-strong' }, 'Projet supprimé'),
      h(Button, { size: 'sm', variant: 'ghost', onClick: onClose, children: 'Fermer' })),
    lines.map((line, i) => h('div', { key: i, className: `uqac-small ${line.startsWith('✗') ? 'text-destructive' : ''}` }, line)))
}

// The wave of the header, on a drawing 1200 wide and 158 high that stretches with the page; the phases sit on it
const waveY = (x) => 66 + 25 * Math.sin((x / 1200) * Math.PI * 2.6 + 0.5)
const stopX = (n) => 100 + (n - 1) * 200
const wavePath = (to, y = waveY) => {
  const points = []
  for (let x = 0; x <= to; x += 10) points.push(`${x} ${y(x).toFixed(1)}`)
  return `M${points.join('L')}`
}

/**
 * The top of every page of a project: the project (name, status, goal, facts, « Tableau de bord », « ⋯ ») on the sky,
 * then the six phases on the wave, each opening its page, and, unless `compact`, the phase shown: what it is for, its
 * steps and, for the current one, what to do now. `phase` is missing until the phases are read.
 */
function ProjectHero({ data, project, home, status, phase, onDashboard, compact, onSelect, onReview, menu }) {
  const player = usePlayer()
  const name = project.name || home.slug
  const number = phase?.number || home.phase || 1
  const button = (label, icon, title, onClick, main) => h('button', { key: label, type: 'button', className: `uqac-hero-btn uqac-focus ${main ? 'is-main' : ''}`, title, onClick },
    icon && h(Icon, { name: icon, size: 12 }), label)
  const { card, waiting, next, note, asked, approve } = nextAction(data)
  const now = !!phase && phase.number === data.current
  const c = phase ? phaseCounts(phase) : { done: 0, total: 0 }
  const chat = (label, main) => button(label, null, 'Ouvrir une conversation avec l\u2019agent uqac sur ce projet (R)', () => resume(project), main)

  const stop = (p) => {
    const on = p === phase
    const n = phaseCounts(p)
    return h('button', {
      key: p.number, type: 'button', className: `uqac-hero-stop uqac-focus uqac-tint ${on ? 'is-on' : ''}`,
      style: { '--hue': phaseHue(p.number), left: `${stopX(p.number) / 12}%`, top: waveY(stopX(p.number)) },
      'aria-current': on && !onDashboard ? 'page' : undefined,
      title: `${p.name} · ${STATUS_LABEL[p.status]} · ${n.done} / ${n.total} étapes${n.waiting ? ` · ${n.waiting} en attente de vous` : ''} (touche ${p.number})`,
      onClick: () => onSelect(String(p.number))
    },
    h('span', { className: `uqac-hero-em ${p.status === 'upcoming' && !on ? 'is-later' : ''}` },
      h(PhaseBadge, { number: p.number, size: on ? 64 : 39 }),
      n.waiting ? h('span', { className: 'uqac-hero-mark is-waiting' }, '!') : p.status === 'done' && h('span', { className: 'uqac-hero-mark' }, h(Icon, { name: 'check', size: 9, strokeWidth: 4 }))),
    h('b', {}, p.name))
  }
  const line = (to, opacity) => h('path', { d: wavePath(to), fill: 'none', stroke: '#fff', strokeOpacity: opacity, strokeWidth: 4, strokeLinecap: 'round', vectorEffect: 'non-scaling-stroke' })

  const detail = () => {
    const finished = now && phase.board_exists && c.total > 0 && c.done === c.total
    const title = card ? card.title : !phase.board_exists ? 'La phase n\u2019a pas encore commencé' : finished ? 'Toutes les étapes sont terminées' : 'Rien en cours'
    const text = !now ? '' : waiting ? asked || note || next : next || note
    const told = player.key === `${project.id}:${phase.number}:0:phase` ? player.state : ''
    return h('div', { className: 'uqac-hero-phase' },
      h('div', { className: 'uqac-hero-text' },
        h('div', { className: 'uqac-hero-over' }, `Phase ${phase.number} sur ${data.phases.length}`,
          now && waiting ? h(Chip, { tone: 'is-waiting', dot: true }, 'En attente de vous') : h(Chip, { tone: STATUS_CHIP[phase.status] }, STATUS_LABEL[phase.status] || phase.status)),
        h('h2', {}, phase.name),
        h(GoalLine, { project, phase, goal: phase.goal }),
        now && h('div', { className: 'uqac-hero-now' }, card && h('span', {}, `À faire maintenant · étape ${card.number} sur ${c.total} : `), h('strong', {}, title)),
        text && h('div', { className: 'uqac-hero-note line-clamp-2 whitespace-pre-line', title: text }, text)),
      phase.board_exists && h('div', { className: 'uqac-hero-steps' }, `${c.done} / ${c.total} étapes`, h(Bar, { done: c.done, total: c.total })),
      h('div', { className: 'uqac-hero-act' },
        phase.audio && button(told === 'loading' ? 'Chargement…' : told === 'playing' ? 'Pause' : 'Écouter la phase', told === 'playing' ? 'pause' : 'play', 'Écouter le résumé de toute la phase', () => playStep(project, phase, { number: 0, key: 'phase' })),
        now && approve && button('Relire et approuver', null, 'Lire le document, demander des corrections ou l\u2019approuver', onReview, true),
        now && project.folder && chat(waiting ? 'Répondre à l\u2019agent' : 'Reprendre', !approve)))
  }

  return h('header', {
    className: `uqac-hero uqac-tint ${phase && !compact ? '' : 'is-compact'}`, 'aria-label': `Projet ${name}`,
    style: { '--hue': phaseHue(number), '--before': phaseSky(number - 1), '--sky': phaseSky(number), '--after': phaseSky(number + 1) }
  },
  h('div', { className: 'uqac-hero-sky' },
    h('div', { className: 'uqac-hero-top' },
      h(Avatar, { name, size: 52 }),
      h('div', { className: 'uqac-hero-id' },
        h('div', { className: 'uqac-hero-name' }, h('h1', { title: name }, name), status),
        h(GoalLine, { project, goal: data?.project?.goal }),
        h(ProjectFacts, { data, project: home })),
      h('div', { className: 'uqac-hero-act' },
        phase && (compact || !now) && project.folder && chat('Reprendre'),
        phase && button('Tableau de bord', 'grid', 'Tableau de bord du projet (0)', () => onSelect('dashboard'), onDashboard),
        menu)),
    h('nav', { className: 'uqac-hero-sea', 'aria-label': 'Phases du projet' },
      h('svg', { viewBox: '0 0 1200 158', preserveAspectRatio: 'none', 'aria-hidden': true },
        h('path', { d: `${wavePath(1200, (x) => waveY(x + 150) - 9)}L1200 158L0 158Z`, fill: '#fff', fillOpacity: 0.13 }),
        h('path', { d: `${wavePath(1200)}L1200 158L0 158Z`, fill: 'var(--uqac-card)' }),
        line(1200, 0.35), phase && line(stopX(data.current), 1)),
      (data?.phases || []).map(stop))),
  phase && !compact && detail())
}

// The header's line of facts: who the project is for (from the fiche), when it was created, its last activity and its
// latest deliverable. A fact the project does not have yet is left out.
function ProjectFacts({ data, project }) {
  const s = data?.summary || {}
  const id = s.identity || {}
  const doc = latestDeliverable(s)
  const facts = [
    ['user', 'Promoteur', [id.promoteur, id.service].filter(Boolean).join(' — ')],
    ['calendar', 'Créé le', s.created && `Créé le ${s.created}`],
    ['clock', 'Dernière activité', project.last_activity && `Activité ${ago(project.last_activity)}`],
    ['file-text', 'Dernier livrable', doc && `${doc.label} ${doc.version}${doc.statut ? ` · ${doc.statut}` : ''}`]
  ].filter(([, , v]) => v)
  if (!facts.length) return null
  return h('div', { className: 'uqac-facts' },
    facts.map(([icon, label, value]) => h('span', { key: label, className: 'uqac-fact', title: `${label} : ${value}` }, h(Icon, { name: icon, size: 13 }), h('span', {}, value))))
}

// « Versions et mises à jour » : this Hermes (version, Hermes Desktop, Python), each agent and its plugins (version, on or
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

const SETUP_NAME = 'Versions et mises à jour'
const useSetup = () => useQuery({
  queryKey: [ID, 'setup'],
  queryFn: () => backendFetch('/setup', { timeoutMs: 60000 }),
  refetchInterval: (q) => ((q?.state ? q.state.data : q)?.job?.running ? 1500 : 60000)  // react-query v5 passes the query, v4 the data
})

/** The installation in one word: what the home's button and alert say. */
function setupState({ data, error }) {
  const issues = [...(data?.issues || []), ...(data?.warnings || [])]
  if (data?.job?.running) return { tone: 'current', label: 'Mise à jour ou vérification en cours', issues: [] }
  if (issues.length) return { tone: 'waiting', label: issues.join(' '), issues: data.issues || [] }
  if (data) return { tone: 'done', label: `Plugin UQAC ${data.uqac?.version || '?'} · tout est en ordre`, issues }
  return { tone: 'upcoming', label: error ? 'État inconnu' : 'Vérification…', issues }
}

function InstallationButton({ onOpen }) {
  const { tone, label } = setupState(useSetup())
  return h(Button, {
    size: 'sm', variant: 'outline', onClick: onOpen,
    title: `${label} (I)`,
    'aria-label': `${SETUP_NAME} : ${label}`,
    children: h('span', { className: 'uqac-inl' }, h('span', { className: `uqac-setup-dot tone-${tone}`, 'aria-hidden': true }), SETUP_NAME)
  })
}

function InstallationAlert({ onOpen }) {
  const { issues } = setupState(useSetup())
  if (!issues.length) return null
  return h('div', { className: 'uqac-card uqac-setup-alert', role: 'status' },
    h(Icon, { name: 'alert', size: 16 }),
    h('div', { className: 'uqac-grow flex flex-col gap-1' }, issues.map((text) => h('span', { key: text }, text))),
    h(Button, { size: 'sm', variant: 'outline', onClick: onOpen, children: 'Voir les versions et mises à jour' }))
}

/** The installation has its own page, beside the projects: it is the same for all of them. */
function InstallationPage({ onBack }) {
  return h('div', { className: 'flex min-h-0 flex-1 flex-col' },
    h('div', { className: 'uqac-header', style: { alignItems: 'flex-start' } },
      h('div', { className: 'flex min-w-0 flex-col gap-1' },
        h('button', { type: 'button', className: 'uqac-link uqac-focus uqac-back', style: { textAlign: 'left' }, onClick: onBack, title: 'Revenir aux projets (Échap)' },
          h(Icon, { name: 'arrow-left', size: 13 }), 'Projets'),
        h('div', { className: 'flex flex-wrap items-center gap-2' },
          h(PhaseBadge, { number: 0, size: 34 }),
          h('h1', { className: 'uqac-h1' }, SETUP_NAME)),
        h('div', { className: 'uqac-sub' }, 'Hermes, les agents et les plugins, communs à tous vos projets')),
      h(ShortcutsHint, {})),
    h(ScrollArea, { className: 'min-h-0 flex-1' }, h('div', { className: 'uqac-body' }, h(InstallationView, {}))))
}

function InstallationView() {
  const query = useSetup()
  const [confirmRestart, setConfirmRestart] = useState(false)
  const data = query.data
  if (query.isLoading) return h(Section, { title: SETUP_NAME }, h('div', { className: 'flex justify-center p-4' }, jsx(GlyphSpinner, {})))
  if (query.error || !data) return jsx(ErrorState, { title: 'Versions et mises à jour indisponibles', description: String(query.error?.message || ''), onRetry: () => query.refetch() })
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
    h(Warnings, { items: data.warnings }),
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
  const [section, setSectionState] = useState(() => readStore('sessionStorage', `uqac-section-${project.id}`, 'summary'))
  const setSection = (v) => { setSectionState(v); writeStore('sessionStorage', `uqac-section-${project.id}`, v) }
  useEffect(() => () => stopPlayer(), [])  // leaving the project stops its recording

  const proj = data?.project || project
  const current = data?.current || project.phase || 1
  const currentPhase = data?.phases?.find((p) => p.number === current)
  const latest = latestDeliverable(data?.summary)
  const menu = [
    { label: 'Ouvrir le dossier du projet', title: proj.folder, onClick: () => openInWindows(proj, 'folder') },
    latest && { label: `Ouvrir « ${latest.label} » dans Word`, title: latest.file, onClick: () => openInWindows(proj, latest.kind) },
    'sep',
    currentPhase && currentPhase.status !== 'upcoming' && { label: `Recommencer la phase ${current} à zéro…`, danger: true, onClick: () => setRestartOpen(true) },
    { label: 'Supprimer le projet…', danger: true, onClick: () => setDeleteOpen(true) }
  ]
  const onDashboard = tab === 'dashboard'
  const phase = data?.phases?.find((p) => String(p.number) === tab)
  const [approved, closeApproved] = useApprovedPhase(project.id, data?.phases)
  const status = project.done
    ? h(Chip, { tone: 'is-done', dot: true }, 'Projet terminé')
    : project.waiting
      ? h(Chip, { tone: 'is-waiting', dot: true, title: project.waiting_step || '' }, 'En attente de vous')
      : h(Chip, { tone: 'is-current', dot: true }, 'En cours')

  return h('div', { className: 'flex min-h-0 flex-1 flex-col' },
    h('div', { className: 'uqac-header is-project' },
      h('div', { className: 'uqac-row-between' },
        h('button', { type: 'button', className: 'uqac-link uqac-focus uqac-back', style: { textAlign: 'left' }, onClick: onBack, title: 'Revenir aux projets (Échap)' },
          h(Icon, { name: 'arrow-left', size: 13 }), 'Projets'),
        h(ShortcutsHint, {}))),
    h(ScrollArea, { className: 'min-h-0 flex-1' },
      h('div', { className: 'uqac-body uqac-tint', style: { '--hue': phaseHue(phase && !onDashboard ? phase.number : current) } },
        h(ProjectHero, {
          data: data?.phases ? data : null, project: proj, home: project, status, phase: data?.phases ? phase || currentPhase : null,
          onDashboard: onDashboard || !phase, compact: (onDashboard || !phase) && section !== 'summary', onSelect: setTab,
          onReview: () => { setTab('dashboard'); setSection('review') },
          menu: h(MoreMenu, { items: menu, open: menuOpen, setOpen: setMenuOpen })
        }),
        isLoading
          ? h(DashboardSkeleton, {})
          : error || !data?.phases
            ? jsx(ErrorState, { title: 'Projet indisponible', description: String(error?.message || ''), onRetry: () => refetch() })
            : [
              h(Warnings, { key: 'warnings', items: data.warnings }),
              onDashboard && h(ViewTabs, { key: 'views', data, value: section, onChange: setSection }),
              onDashboard || !phase
                ? section === 'missing' && onDashboard
                  ? h(MissingView, { key: 'missing', data })
                  : section === 'review' && onDashboard
                    ? h(ReviewView, { key: 'review', data, onSection: setSection })
                    : section === 'solutions' && onDashboard
                      ? h(SolutionsView, { key: 'solutions', data })
                      : h(Dashboard, { key: `dash-${section}`, data, details: section === 'details' && onDashboard, onOpenPhase: setTab, onSection: setSection })
                : h(Dashboard, { key: `ph${phase.number}`, data, scope: phase, onSection: (v) => { setTab('dashboard'); setSection(v) } })
            ])),
    h(DocumentHost, {}),
    approved && h(Celebration, { phase: approved, next: data?.phases?.find((p) => p.number === approved.number + 1), onClose: closeApproved }),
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
  const number = p.phase || 1
  return h('div', {
    className: 'uqac-card uqac-pcard uqac-tint',
    style: { '--hue': phaseHue(number) },
    role: 'button',
    tabIndex: 0,
    'aria-label': `Ouvrir le projet ${p.name || p.slug}`,
    onClick: onOpen,
    onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen() } }
  },
  h('div', { className: 'uqac-row-between', style: { alignItems: 'flex-start' } },
    h('div', { className: 'flex min-w-0 items-center gap-3' }, h(Avatar, { name: p.name || p.slug, size: 38 }),
      h('div', { className: 'flex min-w-0 flex-col' }, h('h2', { className: 'uqac-pname' }, p.name || p.slug),
        h('span', { className: 'uqac-muted uqac-small', title: p.last_activity ? p.last_activity.replace('T', ' ') : '' }, p.last_activity ? `Activité ${ago(p.last_activity)}` : 'Aucune activité'))),
    p.done ? h(Chip, { tone: 'is-done', dot: true }, 'Terminé') : p.waiting && h(Chip, { tone: 'is-waiting', dot: true, title: p.waiting_step || '' }, 'En attente de vous')),
  h('div', { className: 'flex items-center', style: { gap: 18 } },
    h(Ring, { number, done: p.steps_done || 0, total: p.steps_total || 0, finished: p.done }),
    h('div', { className: 'flex min-w-0 flex-1 flex-col gap-1.5' },
      h('span', { className: 'uqac-strong', style: { fontSize: 14 } }, p.done ? 'Projet terminé' : `Phase ${number} · ${p.phase_name || PHASE_NAMES[number - 1]}`),
      p.steps_total > 0 && h('span', { className: 'uqac-soft uqac-small tabular-nums' }, `${p.steps_done || 0} / ${p.steps_total} étapes`),
      h(MiniStepper, { current: number, done: p.done }))),
  !p.done && h('div', { className: `uqac-next ${p.waiting ? 'is-waiting' : ''}` },
    h('span', {}, p.waiting ? 'Vous attend' : 'Prochaine action'),
    h('span', { className: 'line-clamp-2', title: p.next_step || '' }, p.waiting_step || p.next_step || 'La phase n\u2019a pas encore commencé')),
  h('div', { className: 'uqac-row-between', style: { marginTop: 'auto', alignItems: 'flex-end' } },
    h('div', { className: 'flex min-w-0 flex-wrap items-center gap-1.5' },
      p.missing > 0 && h(Chip, { title: 'Ce que le dernier livrable laisse à compléter' }, h(Icon, { name: 'notes', size: 11 }), `${p.missing} « À préciser »`),
      p.deliverable && h(Chip, {}, h(Icon, { name: 'file-text', size: 11 }), `${p.deliverable.label} ${p.deliverable.version}`)),
    h(Button, {
      size: 'sm',
      style: CTA,
      title: 'Ouvrir une conversation avec l\u2019agent uqac sur ce projet',
      onClick: (e) => { e.stopPropagation(); resume(p) },
      onKeyDown: (e) => e.stopPropagation(),
      children: 'Reprendre'
    })))
}

// « À faire aujourd'hui »: what waits for the user in every project, the most pressing first; when nothing does, the
// next step of the last active project.
const SOON_DAYS = 14

export function todayList(projects, now = Date.now()) {
  const out = []
  for (const p of projects) {
    if (p.done) continue
    const days = p.deadline ? Math.ceil((Date.parse(`${p.deadline}T12:00:00`) - now) / 86400000) : null
    if (p.approve) out.push({ rank: 0, project: p, text: `${p.deliverable?.label || 'Livrable'} ${p.deliverable?.version || ''} à relire et à approuver`.replace(/ +/g, ' '), action: 'review' })
    else if (p.waiting) out.push({ rank: 1, project: p, text: p.waiting_step || 'L\u2019agent attend votre réponse', action: 'answer' })
    else if (p.requests) out.push({ rank: 2, project: p, text: `${plural(p.requests, 'demande')} à transmettre à l\u2019agent`, action: 'resume' })
    else if (days != null && days >= 0 && days <= SOON_DAYS) out.push({ rank: 3, project: p, text: `Dernier jalon ${days ? `dans ${plural(days, 'jour')}` : 'aujourd\u2019hui'} : ${p.deadline}`, action: 'resume' })
  }
  return out.sort((a, b) => a.rank - b.rank || (b.project.last_activity_ts || 0) - (a.project.last_activity_ts || 0))
}

function TodaySection({ projects, onOpen }) {
  const [all, setAll] = useState(false)
  const list = todayList(projects)
  const active = projects.filter((p) => !p.done).sort((a, b) => (b.last_activity_ts || 0) - (a.last_activity_ts || 0))[0]
  if (!list.length && !active) return null
  const rows = list.length ? (all ? list : list.slice(0, 3)) : [{ project: active, text: active.next_step ? `Pour avancer : ${active.next_step}` : 'La phase n\u2019a pas encore commencé', action: 'resume' }]
  const review = (p) => { writeStore('sessionStorage', `uqac-section-${p.id}`, 'review'); onOpen(p) }
  return h('section', { className: 'uqac-card uqac-today', 'aria-label': 'À faire aujourd\u2019hui' },
    h('div', { className: 'uqac-section-head' },
      h('h2', { className: 'uqac-section-title' }, h('span', { className: 'uqac-badge', style: { '--hue': list.length ? '#d97706' : '#059669', width: 26, height: 26 } }, h(Icon, { name: list.length ? 'flag' : 'check', size: 14 })), 'À faire aujourd\u2019hui'),
      h('span', { className: 'uqac-muted uqac-small' }, list.length ? plural(list.length, 'chose') : 'Rien ne vous attend')),
    h('div', {}, rows.map(({ project: p, text, action }) => h('div', { key: p.id, className: 'uqac-today-row uqac-tint', style: { '--hue': phaseHue(p.phase || 1) } },
      h('button', { type: 'button', className: 'uqac-today-open uqac-focus', onClick: () => (action === 'review' ? review(p) : onOpen(p)) },
        h(PhaseBadge, { number: p.phase || 1, size: 32 }),
        h('span', {}, h('span', { className: 'uqac-strong line-clamp-2', style: { fontSize: 13.5 } }, text), h('span', { className: 'uqac-muted uqac-small' }, `${p.name || p.slug} · phase ${p.phase || 1}`))),
      h(Button, {
        size: 'sm', variant: 'outline',
        onClick: () => (action === 'review' ? review(p) : resume(p)),
        children: action === 'review' ? 'Relire' : action === 'answer' ? 'Répondre' : 'Reprendre'
      })))),
    list.length > 3 && h('button', { type: 'button', className: 'uqac-link uqac-focus', style: { alignSelf: 'flex-start' }, onClick: () => setAll(!all) }, all ? 'Afficher moins' : `Afficher les ${list.length}`))
}

// « Liste »: the projects as a table, one row per project; a column title sorts by it (the home's sorts).
const TABLE_SORT = { Projet: 'name', Phase: 'phase', 'Activité': 'recent' }

function ProjectTable({ projects, onOpen, sort, setSort }) {
  const th = (label) => {
    const id = TABLE_SORT[label]
    if (!id) return h('th', { key: label }, label)
    return h('th', { key: label, 'aria-sort': sort === id ? (id === 'name' ? 'ascending' : 'descending') : undefined },
      h('button', { type: 'button', className: `uqac-th uqac-focus ${sort === id ? 'is-sorted' : ''}`, title: `Trier par ${label.toLowerCase()}`, onClick: () => setSort(id) },
        label, sort === id && h(Icon, { name: 'chevron-down', size: 12 })))
  }
  return h('div', { className: 'uqac-card uqac-ptable' },
    h('table', {},
      h('thead', {}, h('tr', {}, ['Projet', 'Phase', 'Avancement', 'En attente', 'Livrable', 'Activité', ''].map(th))),
      h('tbody', {}, projects.map((p) => h('tr', {
        key: p.id,
        tabIndex: 0,
        className: p.waiting ? 'is-waiting' : '',
        'aria-label': `Ouvrir le projet ${p.name || p.slug}`,
        onClick: () => onOpen(p),
        onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(p) } }
      },
      h('td', {}, h('div', { className: 'uqac-inl', style: { gap: 10 } }, h(Avatar, { name: p.name || p.slug, size: 28 }), h('div', { className: 'uqac-cell-name', title: p.name || p.slug }, p.name || p.slug))),
      h('td', { style: { minWidth: 150 } },
        h('div', { className: 'flex flex-col gap-1' },
          h('span', { className: 'uqac-soft uqac-inl', style: { whiteSpace: 'nowrap' } }, h(PhaseBadge, { number: p.phase || 1, size: 18 }), p.done ? 'Projet terminé' : `${p.phase || 1} · ${p.phase_name || PHASE_NAMES[(p.phase || 1) - 1]}`),
          h(MiniStepper, { current: p.phase || 1, done: p.done }))),
      h('td', { className: 'uqac-tint', style: { minWidth: 120, '--hue': phaseHue(p.phase || 1) } },
        p.steps_total
          ? h('div', { className: 'flex flex-col gap-1' }, h('span', { className: 'uqac-soft tabular-nums' }, `${p.steps_done || 0} / ${p.steps_total} étapes`), h(Bar, { done: p.steps_done || 0, total: p.steps_total, finished: p.done }))
          : h('span', { className: 'uqac-muted' }, '—')),
      h('td', {}, p.waiting ? h(Chip, { tone: 'is-waiting', dot: true, title: p.waiting_step || '' }, 'Oui') : h('span', { className: 'uqac-muted' }, '—')),
      h('td', { className: 'uqac-soft', style: { whiteSpace: 'nowrap' } }, p.deliverable ? `${p.deliverable.label} ${p.deliverable.version}` : h('span', { className: 'uqac-muted' }, '—')),
      h('td', { className: 'uqac-muted', style: { whiteSpace: 'nowrap' }, title: p.last_activity ? p.last_activity.replace('T', ' ') : '' }, p.last_activity ? ago(p.last_activity) : '—'),
      h('td', { style: { textAlign: 'right' } }, h(Button, {
        size: 'sm',
        variant: 'ghost',
        title: 'Ouvrir une conversation avec l\u2019agent uqac sur ce projet',
        onClick: (e) => { e.stopPropagation(); resume(p) },
        onKeyDown: (e) => e.stopPropagation(),
        children: 'Reprendre'
      })))))))
}

// « Portefeuille »: the projects on one time axis, a bar for each phase from its first to its last activity, today,
// the last milestone date their dossier gives, and what holds each one up.
const DAY = 86400

function Portfolio({ projects, onOpen }) {
  const now = Date.now() / 1000
  const due = (p) => (p.deadline ? Date.parse(`${p.deadline}T12:00:00`) / 1000 : null)
  const starts = projects.flatMap((p) => (p.phase_spans || []).map((s) => s.start))
  const ends = projects.map(due).filter(Boolean)
  const from = Math.min(now - 14 * DAY, ...starts) - DAY
  const to = Math.max(now + 14 * DAY, ...ends) + 3 * DAY
  const at = (t) => `${((t - from) / (to - from)) * 100}%`
  const months = []
  const step = Math.max(1, Math.ceil((to - from) / (31 * DAY) / 10))  // at most about ten labels
  const d = new Date(from * 1000)
  for (let m = new Date(d.getFullYear(), d.getMonth() + 1, 1); m.getTime() / 1000 < to; m = new Date(m.getFullYear(), m.getMonth() + step, 1)) months.push(m)
  const bars = (p) => {
    let last = 0  // a phase's files may be touched again later: a bar starts where the one before it ends
    return (p.phase_spans || []).map((s) => {
      const isNow = s.phase === p.phase && !p.done
      const start = Math.max(s.start, last)
      const end = Math.max(isNow ? now : s.end, start)
      last = end
      return { ...s, start, end, isNow }
    })
  }
  const state = (p) => (p.done ? ['is-done', 'Terminé'] : p.waiting ? ['is-waiting', 'Vous attend'] : ['is-current', 'En cours'])
  const why = (p) => (p.done ? '' : p.waiting ? p.waiting_step : p.requests ? `${plural(p.requests, 'demande')} à transmettre à l\u2019agent` : p.missing ? `${plural(p.missing, 'élément')} « À préciser »` : '')
  return h('div', { className: 'uqac-card uqac-folio' },
    h('div', { className: 'uqac-folio-grid' },
      h('span', {}), h('div', { className: 'uqac-folio-axis', 'aria-hidden': true }, months.map((m) => h('span', { key: +m, style: { left: at(m.getTime() / 1000) } }, m.toLocaleDateString('fr-CA', { month: 'short', year: m.getMonth() === 0 || m === months[0] ? 'numeric' : undefined })))), h('span', {}),
      projects.map((p) => h('div', { key: p.id, className: 'uqac-folio-row', onClick: () => onOpen(p) },
        h('button', { type: 'button', className: 'uqac-folio-name uqac-focus', 'aria-label': `Ouvrir le projet ${p.name || p.slug}`, onClick: (e) => { e.stopPropagation(); onOpen(p) } },
          h(Avatar, { name: p.name || p.slug, size: 28 }),
          h('span', { className: 'flex min-w-0 flex-col' }, h('span', { className: 'uqac-cell-name', title: p.name || p.slug }, p.name || p.slug), h('span', { className: 'uqac-muted uqac-small' }, `Phase ${p.phase || 1} · ${p.phase_name || PHASE_NAMES[(p.phase || 1) - 1]}`))),
        h('div', { className: 'uqac-folio-line' },
          bars(p).map((b) => {
            const label = `Phase ${b.phase} · ${PHASE_NAMES[b.phase - 1]} : ${new Date(b.start * 1000).toLocaleDateString('fr-CA')} – ${b.isNow ? 'en cours' : new Date(b.end * 1000).toLocaleDateString('fr-CA')}`
            return h('span', { key: b.phase, role: 'img', 'aria-label': label, title: label, className: `uqac-folio-bar ${b.isNow ? 'is-now' : ''}`, style: { '--hue': phaseHue(b.phase), left: at(b.start), width: `${((b.end - b.start) / (to - from)) * 100}%` } })
          }),
          h('span', { className: 'uqac-folio-today', style: { left: at(now) }, title: 'Aujourd\u2019hui' }),
          due(p) && h('span', { className: 'uqac-folio-due', role: 'img', 'aria-label': `Dernier jalon : ${p.deadline}`, title: `Dernier jalon : ${p.deadline}`, style: { left: at(due(p)) } })),
        h('div', { className: 'flex flex-col items-start gap-1' },
          h(Chip, { tone: state(p)[0], dot: true }, state(p)[1]),
          why(p) && h('span', { className: 'uqac-muted uqac-small line-clamp-2', title: why(p) }, why(p)),
          h('span', { className: 'uqac-muted uqac-small' }, p.deadline ? `Dernier jalon : ${p.deadline}` : 'Échéance à préciser'))))),
    h('div', { className: 'uqac-muted uqac-small', style: { paddingTop: 10 } }, 'Chaque barre va de la première à la dernière activité de la phase ; pointillé : aujourd\u2019hui ; losange : le dernier jalon écrit dans le dossier.'))
}

function HomeSkeleton() {
  return h('div', { className: 'uqac-grid' }, [0, 1, 2].map((i) => h('div', { key: i, className: 'uqac-card uqac-pcard', style: { cursor: 'default' } },
    h(Skel, { height: 38, width: '60%' }), h(Skel, { height: 84, width: 84, style: { borderRadius: 42 } }), h(Skel, { height: 52 }), h(Skel, { height: 26, width: 90, style: { alignSelf: 'flex-end' } }))))
}

function Home({ query, onOpen, onInstall, search, setSearch, filter, setFilter, sort, setSort, searchRef, report, setReport }) {
  const { data, isLoading, error, refetch } = query
  const [layout, setLayoutState] = useState(() => readStore('localStorage', 'uqac-home-layout', 'cards'))
  const setLayout = (v) => { setLayoutState(v); writeStore('localStorage', 'uqac-home-layout', v) }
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
        h(InstallationButton, { onOpen: onInstall }),
        h(Button, { size: 'sm', onClick: () => sendToUqacChat('/uqac newProject'), children: h(Inl, { icon: 'plus', size: 13 }, 'Nouveau projet') }))),
    projects.length > 0 && h('div', { className: 'uqac-toolbar' },
      h(Search, { value: search, onChange: setSearch, inputRef: searchRef }),
      h(Segmented, { options, value: f.id, onChange: setFilter }),
      h('span', { style: { flex: 1 } }),
      h(SortSelect, { options: SORTS, value: s.id, onChange: setSort }),
      h(IconToggle, {
        label: 'Affichage des projets',
        value: layout,
        onChange: setLayout,
        options: [{ id: 'cards', icon: 'grid', label: 'Cartes' }, { id: 'list', icon: 'list', label: 'Liste' }, { id: 'timeline', icon: 'calendar', label: 'Portefeuille', title: 'Les projets sur une même ligne du temps' }]
      })),
    h(ScrollArea, { className: 'min-h-0 flex-1' },
      h('div', { className: 'uqac-body' },
        h(DeleteReport, { lines: report, onClose: () => setReport(null) }),
        h(Warnings, { items: data?.warnings }),
        h(InstallationAlert, { onOpen: onInstall }),
        projects.length > 0 && !needle && f.id === 'all' && h(TodaySection, { projects, onOpen }),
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
                : layout === 'list'
                  ? h('div', { key: 'list', className: 'uqac-fade' }, h(ProjectTable, { projects: shown, onOpen, sort: s.id, setSort }))
                  : layout === 'timeline'
                    ? h('div', { key: 'timeline', className: 'uqac-fade' }, h(Portfolio, { projects: shown, onOpen }))
                    : h('div', { key: 'cards', className: 'uqac-grid uqac-fade' }, shown.map((p) => h(ProjectCard, { key: p.id, project: p, onOpen: () => onOpen(p) }))))))
}

// ---------------------------------------------------------------------------
// The page: home or a project, keyboard shortcuts
// ---------------------------------------------------------------------------

const isTyping = (target) => !!target?.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"], [role="dialog"], [role="listbox"], [role="menu"]')

function UqacPage() {
  useStyles()
  const query = useQuery({ queryKey: [ID, 'projects'], queryFn: () => backendFetch('/projects'), refetchInterval: 30000 })
  const saved = readStore('sessionStorage', 'uqac-view', {})
  const [view, setView] = useState((saved.view === 'project' && saved.projectId) || saved.view === 'install' ? saved : { view: 'home', projectId: null, tab: 'dashboard' })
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
  const openInstall = () => go({ view: 'install', projectId: null, tab: 'dashboard' })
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
      if (view.view !== 'home') { e.preventDefault(); goHome() }
      return
    }
    if (view.view === 'home') {
      if (e.key === '/') {
        e.preventDefault()
        searchRef.current?.focus()
      } else if (e.key === 'i' || e.key === 'I') {
        e.preventDefault()
        openInstall()
      }
      return
    }
    if (view.view !== 'project') return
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
        : view.view === 'install'
          ? h(InstallationPage, { onBack: goHome })
          : h(Home, { query, onOpen: openProject, onInstall: openInstall, search, setSearch, filter, setFilter, sort, setSort, searchRef, report, setReport }))
}

// ---------------------------------------------------------------------------
// « Quelque chose vous attend »: the sidebar entry's bell (its number is that of the active projects), and Windows notifications (Hermes shows them only
// while the user is elsewhere). Runs while the plugin is on, whether the page is open or not.
// ---------------------------------------------------------------------------

const WATCH_MS = 60000
const QUESTION_LIFE_MS = 30 * 60000  // agent.clarify_timeout, set by /uqac init
const QUESTION_WARN_MS = 20 * 60000

function watchProjects(ctx) {
  let nav = null
  let shown = null
  let active = 0  // projects not finished
  let known = null  // what was already waiting: no notification for it
  let waiting = 0
  const questions = new Map()  // chat -> { ids of its open questions, timer }

  const showCount = () => {
    const bell = waiting > 0 || questions.size > 0
    if (`${active} ${bell}` === shown) return
    shown = `${active} ${bell}`
    nav?.()
    nav = ctx.register({
      id: 'nav', area: SIDEBAR_NAV_AREA, order: 45,
      data: { path: ROUTE, label: active ? `UQAC Projets (${active})` : 'UQAC Projets', codicon: bell ? 'bell-dot' : 'checklist' }
    })
  }
  const tell = (title, body, inApp) => {
    try {
      Promise.resolve(ctx.os?.notify?.({ title, body, activate: ROUTE })).catch((e) => console.warn('[uqac] notification', e))
    } catch (e) {
      console.warn('[uqac] notification', e)
    }
    if (inApp) host.notify?.({ kind: 'warning', title, message: body })
  }

  const look = async () => {
    let projects
    try {
      projects = (await queryClient.fetchQuery({ queryKey: [ID, 'projects'], queryFn: () => backendFetch('/projects'), staleTime: WATCH_MS / 2 }))?.projects
    } catch (e) {
      console.warn('[uqac] projects not read; the page tells why', e)  // tried again in a minute
    }
    if (!projects || pluginCtx !== ctx) return
    const now = new Map(projects.filter((p) => p.waiting).map((p) => [`${p.id}|${p.waiting_step || ''}`, p]))
    if (known) {
      for (const [key, p] of now) if (!known.has(key)) tell(`${p.name || p.slug} vous attend`, p.waiting_step || 'Une étape attend votre réponse.')
    }
    known = new Set(now.keys())
    waiting = now.size
    active = projects.filter((p) => !p.done).length
    showCount()
  }

  const asked = (event) => {
    const chat = event?.session_id
    const profile = event?.profile || host.state?.focusedSessionProfile?.get?.()
    if (!chat || profile !== 'uqac') return
    const q = questions.get(chat) || { ids: new Set(), timer: null }
    q.ids.add(event.payload?.prompt_id || event.payload?.request_id || '')
    if (!q.timer) {
      const life = Number(event.payload?.timeout_s) * 1000 || QUESTION_LIFE_MS
      const warnAt = life > QUESTION_WARN_MS ? life - (QUESTION_LIFE_MS - QUESTION_WARN_MS) : life / 2
      q.timer = setTimeout(() => tell('L\u2019agent uqac attend votre réponse',
        `Sa question expire dans environ ${Math.max(1, Math.round((life - warnAt) / 60000))} minutes.`, true), warnAt)
      q.end = setTimeout(() => forget(chat), life)
    }
    questions.set(chat, q)
    showCount()
  }
  const forget = (chat) => {
    const q = questions.get(chat)
    if (!q) return
    clearTimeout(q.timer)
    clearTimeout(q.end)
    questions.delete(chat)
    showCount()
  }
  const answered = (event) => {
    const q = questions.get(event?.session_id)
    if (!q) return
    q.ids.delete(event.payload?.prompt_id || event.payload?.request_id || '')
    if (!q.ids.size) forget(event.session_id)
  }

  showCount()
  ctx.onEvent?.('clarify.request', asked)
  ctx.onEvent?.('clarify.settled', answered)
  const timer = setInterval(look, WATCH_MS)
  look()
  return () => {
    clearInterval(timer)
    for (const chat of [...questions.keys()]) { clearTimeout(questions.get(chat).timer); clearTimeout(questions.get(chat).end) }
    questions.clear()
  }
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
    ctx.register({ id: 'page', area: ROUTES_AREA, data: { path: ROUTE }, render: () => jsx(UqacPage, {}) })
    const stopWatching = watchProjects(ctx)
    ctx.onDispose(() => {
      stopWatching()
      stopPlayer()
      pluginCtx = null
      queryClient.invalidateQueries({ queryKey: [ID] })
    })
  }
}
