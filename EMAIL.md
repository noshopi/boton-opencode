# Email — Offer to the OpenCode team

**To:** OpenCode team (hello@opencode.ai / GitHub: https://github.com/anomalyco/opencode)

**Subject:** A TUI plugin that fixes silently "blocked" sessions after moving project folders — offered to OpenCode

---

Dear OpenCode team,

I'm a daily OpenCode user and a huge fan of the TUI — it's the terminal AI coding tool I reach for first, every single day.

I kept running into a frustrating issue that looked like a billing problem: every now and then, a project would just stop working. I would send a message and nothing would ever come back, even though I had credit on my account. The only fix I found was renaming the project folder, which would make OpenCode treat it as a fresh project and start working again — a workaround that was both annoying and confusing.

While debugging my local setup I found the root cause: OpenCode stores each session with the directory it was started in, and when a folder is moved or renamed, resuming an old session fails silently with an `ENOENT` on `FileSystem.realPath`. The assistant message is created empty, no parts are ever emitted, and the session looks permanently stuck, with no visible error anywhere.

So I built a small TUI plugin that solves it, and I believe it genuinely improves OpenCode:

- A **magnifier button** (🔍) pinned to the bottom-right corner of the TUI — visible on every screen, clickable with the mouse, plus a `ctrl+l` shortcut and a command-palette entry.
- One click runs a **maintenance pass** over the local sessions database:
  - 🗑 **kills** orphaned sessions that aren't tied to any project (the `global` project) and have no detectable new path;
  - 🔀 **re-assigns** sessions whose folder was moved or renamed to their new location (known mapping plus a name heuristic, e.g. `C:\krrier` → `C:\proy\krrier1`);
  - ⏸ **keeps** sessions tied to git projects when no new path can be found.
- A **popup shows the full report** of the operation: sessions checked, killed, re-assigned, kept, plus any errors and the backup path.
- It's **safe by design**: it backs up the sessions database before touching anything, never touches the active session, and never touches the current working directory.

Why I think this belongs in OpenCode: the underlying behavior (a session that fails silently and stays dead) is a real UX bug, and the plugin turns it into something users can see and fix in one click. The same logic could easily be promoted into a built-in feature — e.g. an automatic cleanup when a session is resumed with a missing directory, or a maintenance action in the command palette.

The full source code is here: **https://github.com/noshopi/boton-opencode**

I'm putting it at your disposal for whatever value you'd like to assign to it. I'm also happy to adapt it in any way that helps: documentation, tests, a direct pull request into your repository, or rewriting it as a built-in TUI feature.

Thank you for building OpenCode — it's the best tool of its kind, and I'd love to contribute back to it.

Best regards,
Felipe
