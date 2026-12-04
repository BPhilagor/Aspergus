import { useCallback, useLayoutEffect, useRef, type RefObject, type UIEvent } from 'react';

/** Distance in pixels from the bottom under which the view counts as "at the bottom". */
export const STICK_THRESHOLD_PX = 48;

/**
 * Tells whether a scrollable element is scrolled to (nearly) its end.
 *
 * @param element - Scroll container.
 * @param threshold - Tolerance in pixels.
 * @returns `true` if less than `threshold` pixels remain below the visible area.
 */
export function isNearBottom(
  element: Pick<HTMLElement, 'scrollHeight' | 'scrollTop' | 'clientHeight'>,
  threshold: number = STICK_THRESHOLD_PX,
): boolean {
  return element.scrollHeight - element.scrollTop - element.clientHeight <= threshold;
}

/**
 * Keeps a scroll container at its bottom while new content arrives, like a chat.
 * If the user scrolls up to reread, the view stays where it is until they scroll
 * back down.
 *
 * @param content - Any value that changes when content is added (for example the
 *   text being streamed).
 * @returns A ref and a scroll handler to put on the scroll container, and `follow`
 *   to stick to the bottom again (for example when the user sends a message).
 */
export function useStickToBottom<T extends HTMLElement>(
  content: unknown,
): { ref: RefObject<T | null>; onScroll: (event: UIEvent<T>) => void; follow: () => void } {
  const ref = useRef<T | null>(null);
  const stick = useRef(true);

  const onScroll = useCallback((event: UIEvent<T>) => {
    stick.current = isNearBottom(event.currentTarget);
  }, []);

  const follow = useCallback(() => {
    stick.current = true;
  }, []);

  useLayoutEffect(() => {
    const element = ref.current;
    if (element && stick.current) element.scrollTop = element.scrollHeight;
  }, [content]);

  return { ref, onScroll, follow };
}
