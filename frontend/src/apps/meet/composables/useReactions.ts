import { isUnknownRecord } from '../types'
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import type { SFUClient } from '../utils/SFUClient'
import type { CurrentUser } from './useCurrentUser'
import type { ReactionStore } from './useReactionStore'

interface ReactionsAPI {
  setupReactionEvents: () => void
  onSendReaction: (reactionType: string) => void
  showReactionForUser: (userId: string, emoji: string, duration?: number) => void
}

export function useReactions(deps: {
  reactionStore: ReactionStore
  currentUser: Pick<CurrentUser, 'currentUser'>
  //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
  sfuClient: Pick<SFUClient, 'on' | 'isConnected' | 'sendReaction'>
}): ReactionsAPI {
  const { reactionStore, currentUser, sfuClient } = deps

  const setupReactionEvents = () => {
    //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
    sfuClient.on('reaction:message', (value: unknown) => {
      if (!isUnknownRecord(value) || typeof value.fromUser !== 'string') return
      const userId = value.fromUser
      const emoji =
        typeof value.message === 'string'
          ? value.message
          : typeof value.reaction === 'string'
            ? value.reaction
            : ''
      const duration =
        typeof value.duration === 'number' && value.duration > 0 ? value.duration : 5000

      if (userId && emoji) {
        reactionStore.showReactionForUser(userId, emoji, duration)
      }
    })
  }

  const onSendReaction = (reactionType: string) => {
    try {
      const userId = currentUser.currentUser.value?.user_id
      if (userId) {
        reactionStore.showReactionForUser(userId, reactionType, 5000)
      }

      //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
      if (sfuClient.isConnected()) {
        sfuClient.sendReaction(reactionType)
      }
    } catch (error) {
      console.error('Failed to send reaction message:', error)
    }
  }

  return {
    setupReactionEvents,
    onSendReaction,
    showReactionForUser: reactionStore.showReactionForUser,
  }
}
