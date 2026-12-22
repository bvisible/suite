// //// Neoffice — added file (no upstream equivalent): the door of the tasks between colleagues (neoffice_theme
// //// js/tasks/door.js, 22.12.2026). The Neoffice menu loads it for a desk account and nobody else, so an app offers « Give a
// //// task » only where it is there.
interface TasksDoor {
  hand: (about: { doctype: string; name: string }) => unknown
}

declare global {
  interface Window {
    neoTasks?: TasksDoor
  }
}

/** The drawer of the tasks, or undefined for an account that has none. */
export const tasksDoor = (): TasksDoor | undefined => window.neoTasks
