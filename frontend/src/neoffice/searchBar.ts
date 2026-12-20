// //// Neoffice — added file (no upstream equivalent): the shell's search field opens the desk's own answering bar first
// //// (20.12.2026, « one bar »). The cockpit bundle (neoffice_theme) carries `window.NeoCockpit.openSearchBar`, which asks nora
// //// for the bar's files and opens it; it resolves false, and shows nothing, when nora gives this person no bar (a guest, a
// //// failed load). The area's own search (its command palette, the global search dialog) then answers, as it did before.
// //// A bundle older than the bar has no such function: the same fallback runs.
type CockpitWindow = Window & { NeoCockpit?: { openSearchBar?: () => Promise<boolean> } }

export function openSearchBarFirst(fallback: () => void): void {
  const openBar = (window as CockpitWindow).NeoCockpit?.openSearchBar
  if (!openBar) {
    fallback()
    return
  }
  openBar().then((opened) => {
    if (!opened) fallback()
  }, fallback)
}
