import { useEffect, useState } from 'react';
import type { TranslationStatus } from '../../api/types';

/** State of a course shown in the user's language. */
export interface CourseTranslation<T extends TranslationStatus> {
  /** Latest status or content; `null` until the first answer. */
  data: T | null;
  /** The model is translating now: the first opening of this course in this language. */
  translating: boolean;
  /** Error of the status request or of the translation; the original is then shown. */
  error: unknown;
}

/**
 * Whether a status asks for a translation: the user reads another language and
 * some texts have no stored translation yet.
 *
 * @param status - Translation status.
 * @returns `true` when the model must translate before showing the course.
 */
export function shouldTranslate(status: TranslationStatus): boolean {
  return status.needed && status.missing > 0;
}

/**
 * Loads a course and, on its first opening in the user's language, has Apertus
 * translate it (D-66). The status request needs no model, so `translating` is
 * only `true` while a translation really runs, to explain the wait.
 *
 * @param load - Reads the status (or content) with the stored translations.
 * @param translate - Translates and stores what is missing, then returns the same shape.
 * @param language - The user's stored language: when it changes, the course is reloaded
 *   (and translated if needed) in the new language.
 * @returns Data, whether a translation is running, and an error.
 */
export function useCourseTranslation<T extends TranslationStatus>(
  load: () => Promise<T>,
  translate: () => Promise<T>,
  language: string | null = null,
): CourseTranslation<T> {
  const [state, setState] = useState<CourseTranslation<T>>({
    data: null,
    translating: false,
    error: null,
  });

  useEffect(() => {
    let active = true;
    const update = (next: CourseTranslation<T>) => active && setState(next);
    void (async () => {
      try {
        const loaded = await load();
        if (!shouldTranslate(loaded))
          return update({ data: loaded, translating: false, error: null });
        update({ data: loaded, translating: true, error: null });
        update({ data: await translate(), translating: false, error: null });
      } catch (caught) {
        update({ data: null, translating: false, error: caught });
      }
    })();
    return () => {
      active = false;
    };
  }, [load, translate, language]);

  return state;
}
