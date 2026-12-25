# Text-to-SQL design system

## Direction
A quiet, distinctly data-oriented local SQL workspace. The interface makes the source, question, generated SQL, and returned result the primary objects. The desktop layout uses a 264 px sidebar, 64 px toolbar, and one 860 px conversation column shared by the empty state, answer stream, and composer. The sidebar becomes an off-canvas navigation panel at 760 px. Dialogs use the native browser top layer, with independent scrolling and consistent controls.

## Tokens
| Role | Light | Dark |
|---|---|---|
| Workspace | #F9FAF9 | #151B18 |
| Sidebar | #F0F3F1 | #101613 |
| Surface | #FFFFFF | #1C2520 |
| Text | #202A25 | #EDF3EE |
| Muted | #52625A | #B0BFB5 |
| Border | #DCE3DF | #34433A |
| Primary | #245E48 | #86C5A2 |

Use the local system UI font stack (Segoe UI Variable on Windows) and Cascadia Code or Consolas for SQL. Body text is 14 px; controls 12–14 px; the empty-state title is 37 px. Buttons use 8–9 px corner radii; result panels use 12 px; the composer uses 15 px. Color communicates action, selection, and status rather than decoration.

## Interaction
- The same composer stays in place when a conversation starts; only the scroll area changes.
- Data sources, provider configuration, and query modes are explicit. No external image, font, or script request is required.
- Results use Table / Chart / SQL tabs. Scalar values appear in the result panel; details and validation remain expandable.
- Use keyboard-native inputs, focus indicators, semantic tables, accessible icon buttons, and native dialogs.
- Long labels truncate with a full title; wide tables and SQL scroll inside their own containers.
- Show pending request status, recover interrupted turns, and preserve failed results for retry.
- Theme and settings are persisted by the Python service. API secrets never enter the browser state payload.

The frontend is plain HTML/CSS/JavaScript under `web/`; there are no framework-generated DOM overrides or frontend build steps.
