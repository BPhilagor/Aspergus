/** Maximum exercises per generation run, mirrors `MAX_GENERATED_EXERCISES`. */
export const MAX_GENERATED_EXERCISES = 10;

/** Default number of exercises requested, mirrors `DEFAULT_GENERATED_EXERCISES`. */
export const DEFAULT_GENERATED_EXERCISES = 5;

/** Difficulty range of the exercise format (`MIN_DIFFICULTY`, `MAX_DIFFICULTY`). */
export const MIN_DIFFICULTY = 1;
export const MAX_DIFFICULTY = 5;

/** Default target difficulty, mirrors `DEFAULT_GENERATED_DIFFICULTY`. */
export const DEFAULT_GENERATED_DIFFICULTY = 2;

/** Maximum skill tags per request, mirrors `MAX_TARGET_SKILLS`. */
export const MAX_TARGET_SKILLS = 5;

/** Separators accepted between skill tags in the form. */
export const SKILL_SEPARATOR = /[\s,;]+/;

/** Separator used to show a list of skills in the skill field. */
export const SKILL_LIST_SEPARATOR = ', ';
