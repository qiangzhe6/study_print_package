export const PUBLISH_STATES = ['draft', 'review', 'published', 'disabled'];
export function isPublished(state) {
    return state === 'published';
}
