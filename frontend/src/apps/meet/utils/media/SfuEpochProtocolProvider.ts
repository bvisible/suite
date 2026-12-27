//// Neoffice — added file (no upstream equivalent). Upstream dropped its own call server
//// (#2038) and, with it, the provider methods only that server's client used (#2104). Our
//// calls still run on that server: this class gives them back on top of ts-mls 2. Delete it
//// with the rest of the SFU client the day our calls move to Flock.
import type { ClientState, KeyPackage, MlsMessage, PrivateKeyPackage, Welcome } from 'ts-mls'

import {
  TsMlsEpochProtocolProvider,
  type EpochKeyPackage,
  type EpochMemberInput,
} from './EpochProtocolProvider'

type EpochStateResult = Awaited<ReturnType<TsMlsEpochProtocolProvider['processCommit']>>
type NumberedEpoch = EpochStateResult & { epochNumber: number }

function numbered(epoch: EpochStateResult): NumberedEpoch {
  return { ...epoch, epochNumber: Number(epoch.state.groupContext.epoch) + 1 }
}

export class SfuEpochProtocolProvider extends TsMlsEpochProtocolProvider {
  override async createGenesisEpoch(
    input: EpochMemberInput,
    offered?: EpochKeyPackage,
  ): Promise<NumberedEpoch> {
    return numbered(await super.createGenesisEpoch(input, offered))
  }

  override async joinFromWelcome(
    welcome: Welcome,
    keyPackage: KeyPackage,
    privateKeyPackage: PrivateKeyPackage,
  ): Promise<NumberedEpoch> {
    return numbered(await super.joinFromWelcome(welcome, keyPackage, privateKeyPackage))
  }

  override async processCommit(state: ClientState, commit: MlsMessage): Promise<NumberedEpoch> {
    return numbered(await super.processCommit(state, commit))
  }

  async addMultipleMembers(
    state: ClientState,
    joiningMembers: KeyPackage[],
  ): Promise<{ commit: MlsMessage; welcome: Welcome; epoch: NumberedEpoch }> {
    if (joiningMembers.length === 0)
      throw new Error('addMultipleMembers requires at least one joining member')
    const { commit, welcome, epoch } = await this.replaceMembers(state, joiningMembers, [])
    if (!welcome) throw new Error('Add-multiple-members commit did not produce a welcome')
    return { commit, welcome, epoch: numbered(epoch) }
  }

  async removeMember(
    state: ClientState,
    removedLeafIndex: number,
  ): Promise<{ commit: MlsMessage; epoch: NumberedEpoch }> {
    if (!Number.isInteger(removedLeafIndex) || removedLeafIndex < 0)
      throw new Error('removedLeafIndex must be a non-negative integer')
    const { commit, epoch } = await this.replaceMembers(state, [], [removedLeafIndex])
    return { commit, epoch: numbered(epoch) }
  }
}
