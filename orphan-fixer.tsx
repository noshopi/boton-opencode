import type { TuiPlugin, TuiPluginApi } from "@opencode-ai/plugin/tui"
import { execFile } from "node:child_process"
import { existsSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"
import { createSignal, For, onMount, Show } from "solid-js"

const id = "orphan-fixer"
const scriptPath = fileURLToPath(new URL("./fix_orphans.py", import.meta.url))
const exePath = fileURLToPath(new URL("./fix_orphans.exe", import.meta.url))
const hasExe = () => existsSync(exePath)

type Killed = { id: string; title: string; dir: string }
type Reassigned = Killed & { to: string }
type Report = {
  checked: number
  killed: Killed[]
  reassigned: Reassigned[]
  kept: Killed[]
  errors: string[]
  backup: string | null
}

function runFix(api: TuiPluginApi): Promise<Report> {
  const stateDir = api.state.path.state
  const db = path.join(stateDir, "opencode.db")
  const cwd = api.state.path.directory || ""
  const route = api.route.current
  const active = route.name === "session" ? String(route.params?.sessionID ?? "") : ""
  return new Promise((resolve, reject) => {
    const cmd = hasExe() ? exePath : "python"
    const args = hasExe()
      ? [`--db=${db}`, `--cwd=${cwd}`, `--active=${active}`]
      : [scriptPath, `--db=${db}`, `--cwd=${cwd}`, `--active=${active}`]
    execFile(
      cmd,
      args,
      { timeout: 120_000, maxBuffer: 64 * 1024 * 1024, windowsHide: true },
      (err, stdout, stderr) => {
        if (err) {
          reject(new Error(stderr?.trim() || String(err)))
          return
        }
        try {
          resolve(JSON.parse(stdout) as Report)
        } catch {
          reject(new Error("Respuesta inválida del script: " + String(stdout).slice(0, 300)))
        }
      },
    )
  })
}

function openFix(api: TuiPluginApi) {
  api.ui.dialog.setSize("xlarge")
  api.ui.dialog.replace(() => <FixDialog api={api} />)
}

function FixDialog(props: { api: TuiPluginApi }) {
  const theme = () => props.api.theme.current
  const [phase, setPhase] = createSignal<"running" | "done" | "error">("running")
  const [report, setReport] = createSignal<Report | null>(null)
  const [error, setError] = createSignal("")

  onMount(async () => {
    try {
      const r = await runFix(props.api)
      setReport(r)
      setPhase("done")
    } catch (err) {
      setError(String(err))
      setPhase("error")
    }
  })

  return (
    <box paddingLeft={2} paddingRight={2} gap={1}>
      <box flexDirection="row" justifyContent="space-between">
        <text style={{ bold: true, fg: theme().text }}>🔍 Limpieza de sesiones huérfanas</text>
        <text fg={theme().textMuted} onMouseUp={() => props.api.ui.dialog.clear()}>
          esc
        </text>
      </box>

      <Show when={phase() === "running"}>
        <text fg={theme().textMuted}>Procesando…</text>
      </Show>

      <Show when={phase() === "error"}>
        <text fg={theme().error}>Error: {error()}</text>
      </Show>

      <Show when={phase() === "done" && report()}>
        {(r) => (
          <box gap={1}>
            <text fg={theme().text}>Sesiones revisadas: {r().checked}</text>
            <text fg={theme().text}>
              🗑 Matadas: {r().killed.length} · 🔀 Reasignadas: {r().reassigned.length} · ⏸ Sin acción: {r().kept.length}
            </text>

            <Show when={r().errors.length > 0}>
              <text fg={theme().error}>⚠ Errores: {r().errors.length}</text>
              <For each={r().errors.slice(0, 10)}>
                {(e) => <text fg={theme().error}> • {e}</text>}
              </For>
            </Show>

            <Show when={r().killed.length > 0}>
              <text style={{ bold: true, fg: theme().text }}>Matadas (sin proyecto ni ruta nueva):</text>
              <For each={r().killed.slice(0, 20)}>
                {(k) => (
                  <text fg={theme().textMuted}>
                    {" "}
                    • {k.title || k.id} ({k.dir})
                  </text>
                )}
              </For>
              <Show when={r().killed.length > 20}>
                <text fg={theme().textMuted}> … y {r().killed.length - 20} más</text>
              </Show>
            </Show>

            <Show when={r().reassigned.length > 0}>
              <text style={{ bold: true, fg: theme().text }}>Reasignadas a su ruta nueva:</text>
              <For each={r().reassigned.slice(0, 20)}>
                {(m) => (
                  <text fg={theme().textMuted}>
                    {" "}
                    • {m.title || m.id} → {m.to}
                  </text>
                )}
              </For>
              <Show when={r().reassigned.length > 20}>
                <text fg={theme().textMuted}> … y {r().reassigned.length - 20} más</text>
              </Show>
            </Show>

            <Show when={r().kept.length > 0}>
              <text style={{ bold: true, fg: theme().text }}>Sin acción (ligadas a un proyecto):</text>
              <For each={r().kept.slice(0, 20)}>
                {(k) => (
                  <text fg={theme().textMuted}>
                    {" "}
                    • {k.title || k.id} ({k.dir})
                  </text>
                )}
              </For>
              <Show when={r().kept.length > 20}>
                <text fg={theme().textMuted}> … y {r().kept.length - 20} más</text>
              </Show>
            </Show>

            <Show when={r().backup}>
              {(b) => (
                <text fg={theme().textMuted}>Copia de seguridad: {b()}</text>
              )}
            </Show>

            <box flexDirection="row" justifyContent="flex-end" paddingTop={1}>
              <box
                paddingLeft={3}
                paddingRight={3}
                backgroundColor={theme().primary}
                onMouseUp={() => props.api.ui.dialog.clear()}
              >
                <text fg={theme().selectedListItemText}>ok</text>
              </box>
            </box>
          </box>
        )}
      </Show>
    </box>
  )
}

function LupaButton(props: { api: TuiPluginApi }) {
  const theme = () => props.api.theme.current
  const [hover, setHover] = createSignal(false)

  return (
    <box width="100%" flexDirection="row" justifyContent="flex-end" paddingRight={2} gap={1}>
      <Show when={hover()}>
        <text fg={theme().textMuted}>huérfanas</text>
      </Show>
      <text
        style={{ fg: hover() ? theme().accent : theme().textMuted }}
        onMouseOver={() => setHover(true)}
        onMouseOut={() => setHover(false)}
        onMouseUp={(e: { stopPropagation(): void }) => {
          e.stopPropagation()
          openFix(props.api)
        }}
      >
        🔍
      </text>
    </box>
  )
}

const tui: TuiPlugin = async (api) => {
  api.slots.register({
    order: 1000,
    slots: {
      app_bottom() {
        return <LupaButton api={api} />
      },
    },
  })

  api.command?.register(() => [
    {
      title: "Lupa: limpiar sesiones huérfanas",
      value: "orphan-fixer.run",
      description: "Mata sesiones huérfanas sin proyecto y reasigna las movidas a su ruta nueva",
      category: "Lupa",
      keybind: "ctrl+l",
      onSelect: () => openFix(api),
    },
  ])
}

export { tui }
export default { id, tui }
