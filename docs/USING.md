# Using the Map

Every view, interaction and colour of the map. The [README](../README.md) shows how to
build and open it.

## Three views

| View | Shows | Use it to |
| --- | --- | --- |
| **Map** | Every repo as a card, grouped by category, with one tile per capability. Each tile shows its languages as text and as a colour bar. | Get the big picture; find where a piece of functionality lives and what language it is in. |
| **Focus** | One capability in the middle, everything that uses it on the left, everything it uses on the right. | Understand one part in depth and walk the system: click any side card to move the focus there. |
| **Repo flow** | All repos as a layered graph: repos that use others on the left, foundations (contracting, PostgreSQL, Solana) on the right. | See the dependency structure of the whole workspace and how a request travels. |

<table>
<tr>
<td><img src="focus.jpg" alt="Focus view" width="400"></td>
<td><img src="repo-flow.jpg" alt="Repo flow view" width="400"></td>
</tr>
<tr><td align="center">Focus</td><td align="center">Repo flow</td></tr>
</table>

## Interactions

| Where | Action | Result |
| --- | --- | --- |
| Map | Hover a tile | Its links are drawn, unrelated tiles fade. |
| Map | Click a tile | The details panel opens: what the capability does and **why it's here**, languages with line counts, every incoming and outgoing link with file:line evidence, the file list and its repository. **View source** opens its folder on GitHub; every file and every file:line evidence row links to that line on GitHub. |
| Map | Double-click a tile | Opens it in Focus. |
| Focus | Click a side card | That capability becomes the centre; **Back** and the breadcrumb return. |
| Focus | Hover a side card | Highlights its wire. |
| Focus, Repo flow | Drag the background, scroll, use the controls or the minimap | Pan and zoom. |
| Focus, Repo flow | Drag a card | Moves it; the wires that touch it re-route live. The browser remembers where you put it (see [Your own arrangement](#your-own-arrangement)). |
| Focus, Repo flow | **Reset** in the chip at the bottom | Puts every card of that view back in its automatic place. |
| Repo flow | Click a repo | Animates its links and fades everything else; click the background to clear. |
| Repo flow | Double-click a repo | Opens it in the Map. |
| Sidebar | Tick or untick a link kind | Shows or hides in-repo calls, cross-repo imports, or runtime protocols in every view. |
| Sidebar | Click a language or a functionality tag | Turns on a lens and shows what it found right away, whatever was selected before: the biggest match becomes the selection (the Map scrolls to it, Focus puts it in the centre, with **Back** to where you were), and Repo flow zooms to fit every repo with a match. Matching capabilities stay highlighted in every view, and a list at the top of the sidebar shows all of them, biggest first (for a language: by lines in that language), e.g. "Rust · 11 capabilities in 2 repos · 71k lines of Rust". Click an entry to go there. In Repo flow, each repo card shows how much of the language it holds. Language and tag combine; **Clear** resets. |
| Sidebar | Animate flow / Show all links / Wire style | Turns the moving dots on or off, draws every link in the Map, switches Focus wires between curved and orthogonal. |
| Sidebar | **Reset all** under Display | Forgets the arrangement of every view. |
| Top bar | Search (<kbd>/</kbd>) | Lists ranked matches as you type: repos, capabilities, and files (shown with the capability that holds them). <kbd>↑</kbd> <kbd>↓</kbd> and <kbd>Enter</kbd>, or click, takes you there in the current view: the Map scrolls to it and opens its details, Focus puts it in the centre, Repo flow selects its repo and zooms in. |
| Top bar | Theme button | Cycles system, light and dark. |

![Details panel and filters](details.jpg)

## One selection across views

There is always one selected capability, and every view shows it: the Map
outlines its card, Focus puts it in the centre, Repo flow highlights its repo.
Switching views keeps it in sight (the Map scrolls to it, Repo flow zooms to
its repo). Clicking a repo in Repo flow selects the capability that stands for
it (the one you had selected, if it lives there, otherwise its most connected
one), so switching to Focus right after shows that repo's centre piece.

Keyboard: <kbd>/</kbd> search, <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> switch
views, <kbd>Esc</kbd> clears the search or closes the panel or drawer. The URL
remembers the view and the selected capability
(`#mode=focus&cap=xian-abci/execution`), so you can bookmark or share a
position.

## Your own arrangement

Cards you drag in Focus or Repo flow stay where you drop them, also after a
reload. Each view is kept on its own: Repo flow, and Focus once per centre
capability (and per set of link kinds, since those change the layout). Only
this browser keeps them (`localStorage`). Nothing is sent anywhere.

- A chip at the bottom of the canvas shows when a view is not in its automatic
  layout. **Your layout** means you moved cards. **Restored your layout**
  (pulsing once) means the arrangement came back from an earlier visit.
  **Layout not saved** means the browser blocks storage, so the arrangement is
  lost on reload.
- **Reset** in the chip resets that view. **Reset all** in the sidebar's
  Display section resets every view. The sidebar also says how many views
  are saved.
- A card goes back to its saved place only while the automatic layout still
  puts it where it was when you moved it. After a rebuild that changes the
  layout around a card, that card starts from its new automatic place instead
  of landing on top of new neighbours.
- At most 50 views are kept. The ones arranged longest ago are dropped first.

## Reading the map

- **Colours of a tile** are languages (Python, Rust, TypeScript, Xian
  contract, …). The left border is the main language, the bar at the bottom
  the full mix.
- **Wire colours** are link kinds: grey for calls inside a repo, blue for
  imports between repos, orange (dashed) for runtime protocols. The moving
  dots run from caller to callee.
- **Wire thickness** grows with the number of underlying calls or imports.
- **Dashed tiles** are source files that no capability claims yet; the map
  groups them by folder so nothing is hidden.
- **Dashed repos** (such as PostgreSQL and Solana) are outside the workspace
  but part of the runtime picture.
