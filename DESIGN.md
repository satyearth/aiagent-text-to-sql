# Text-to-SQL design system

## Direction
A calm, editorial local SQL workspace derived from the finalized `AI-Agents-Design-System.figcraft` master file. Warm paper tones in light mode and warm obsidian in dark mode keep data, SQL, and results central without visual clutter.

- Desktop (`>1024px`): 272 px sidebar, 76 px header, centered 740 px welcome workspace, 880 px conversation and result column, 52 px footer.
- Tablet (`761–1024px`): off-canvas navigation drawer with toggle and `Text-to-SQL Agent` header.
- Mobile (`≤760px`): 64 px header, full-width navigation drawer, compact composer actions, stacked suggestion rows, and full-width text KPI cards.

## Tokens
| Role | Light | Dark |
|---|---|---|
| Canvas | `#FAF9F6` | `#1D1E1B` |
| Sidebar | `#F1F0EB` | `#171815` |
| Surface | `#FFFFFF` | `#272824` |
| Line | `#E2E1DA` | `#383934` |
| Outline | `#DADAD2` | `#494B44` |
| Field border | `#888980` | `#82867C` |
| Ink | `#242421` | `#F4F3ED` |
| Body | `#474942` | `#D4D5CC` |
| Secondary | `#565B51` | `#C3C6BA` |
| Muted | `#686A62` | `#ADAEA6` |
| Primary | `#416B59` | `#A3CEB6` |
| On primary | `#FFFFFF` | `#162D22` |
| Tint | `#E2EBE4` | `#303F35` |
| Selected | `#DFEBE1` | `#304339` |
| Focus | `#256556` | `#9BE4C3` |
| Danger | `#A23626` | `#FFAD98` |
| Success | `#27654B` | `#9DDAB8` |
| Warning | `#87501A` | `#F5BD81` |
| Data series | `#447862` | `#93CBA9` |
| Data muted | `#718F7E` | `#658976` |
| Code keyword | `#6F4A86` | `#D6B6F1` |

## Typography & Assets
All fonts are self-hosted under `web/fonts/` with zero external requests (SIL OFL 1.1 notices in `web/fonts/LICENSES.txt`):
- `Source Serif 4` (400) for the welcome heading (46 px / 56 px desktop, 34 px / 40 px mobile).
- `Inter` (400–600) for interface chrome, tables, and prose.
- `JetBrains Mono` (400–500) for numbered SQL blocks (14 px / 24 px).

Icons are 24 px Lucide outline SVGs with a 1.5 px stroke. Charts in `visualization.py` share the same warm palette and peak-bar highlighting.

## Interaction
- Native `<dialog>` elements for Datasets, Settings, Search (`Ctrl+K`), and confirmations.
- Keyboard shortcuts: `Alt+N` new chat, `Ctrl+K` search chats, `Ctrl+Enter` run pending SQL, `Enter` send, `Shift+Enter` newline, `Escape` dismiss.
- Theme and workspace preferences persist via the FastAPI service; API keys stay server-side in `.env`.
- Plain HTML/CSS/JavaScript under `web/` with no frontend build step.
