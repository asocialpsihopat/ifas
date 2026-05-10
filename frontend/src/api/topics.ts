import { apiFetch } from './client';
import type { ChunksByTopicResponse, GetChunksByTopicParams } from '../types/topics';

export async function getChunksByTopic(
  params: GetChunksByTopicParams
): Promise<ChunksByTopicResponse> {
  const { topics, type, ...rest } = params;
  return apiFetch<ChunksByTopicResponse>('/chunks/by-topic', {
    params: {
      ...rest,
      topics: topics.join(','),
      type: type?.join(','),
    },
  });
}
