export const PUBLISH_STATES = ['draft', 'review', 'published', 'disabled'] as const
export type PublishState = (typeof PUBLISH_STATES)[number]

export function isPublished(state: PublishState): boolean {
  return state === 'published'
}
