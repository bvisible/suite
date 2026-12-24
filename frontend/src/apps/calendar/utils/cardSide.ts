//// Neoffice — added file (no upstream equivalent): the side the card of an event opens on, in the week and the month.
//// Upstream always takes the left. The menu of Neoffice is at the left of this page: the card of a Monday or of a
//// Tuesday lay over it (24.12.2026).

type Box = Pick<DOMRect, 'left' | 'right'>

/** The room a card asks beside its event: its 384 px, the gap and the edge. */
const CARD = 400

/** Left, unless the card would leave the page for the menu and the right has the room. */
export const besideTheMenu = (
  event: Box | undefined,
  page: Box | undefined,
  windowWidth: number,
): 'left' | 'right' =>
  event && page && event.left - page.left < CARD && windowWidth - event.right >= CARD
    ? 'right'
    : 'left'
