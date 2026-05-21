const CHUNK_TYPE_INFO: Record<string, { emoji: string; label: string }> = {
  praise: { emoji: '👏', label: 'Praise' },
  problem: { emoji: '😡', label: 'Problem' },
  solution: { emoji: '🛠️', label: 'Solution' },
  proposal: { emoji: '💡', label: 'Proposal' },
  personal: { emoji: '💖', label: 'Личное' },
};

export function getChunkTypeInfo(chunkType: string): { emoji: string; label: string } {
  return CHUNK_TYPE_INFO[chunkType] || { emoji: '📝', label: chunkType };
}
