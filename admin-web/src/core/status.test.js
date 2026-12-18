import { describe, expect, it } from 'vitest';
import { isPublished, PUBLISH_STATES } from './status';
describe('content publish state', () => {
    it('contains the documented states', () => {
        expect(PUBLISH_STATES).toEqual(['draft', 'review', 'published', 'disabled']);
    });
    it('only treats published as user-visible', () => {
        expect(isPublished('published')).toBe(true);
        expect(isPublished('draft')).toBe(false);
        expect(isPublished('review')).toBe(false);
    });
});
