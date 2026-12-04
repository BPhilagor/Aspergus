import { motion, useReducedMotion } from 'motion/react';
import { useTranslation } from 'react-i18next';
import type { SkillStat } from '../../api/types';
import { LEVEL_BAR_CLASSES, toPercent } from './mastery';
import { ScoreHistory } from './ScoreHistory';

const FILL_DURATION_S = 0.6;
const PERCENT_MAX = 100;

/**
 * One horizontal mastery bar per skill, colored by band (STAT-01, STAT-04).
 *
 * @param props.skills - Results to show.
 */
export function MasteryBars({ skills }: { skills: SkillStat[] }) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  return (
    <ul className="flex flex-col gap-3">
      {skills.map((stat) => {
        const percent = toPercent(stat.mastery);
        return (
          <li key={stat.skill} className="flex flex-col gap-1">
            <div className="flex flex-wrap justify-between gap-x-2 text-sm">
              <span className="min-w-0 font-mono wrap-anywhere">{stat.skill}</span>
              <span className="flex items-end gap-2 text-slate-600">
                {stat.history.length > 0 && <ScoreHistory history={stat.history} />}
                <span>
                  {t(`stats.level.${stat.level}`)} ·{' '}
                  {t('stats.correctOf', { correct: stat.correct, attempts: stat.attempts })}
                </span>
              </span>
            </div>
            <div
              role="meter"
              aria-label={stat.skill}
              aria-valuemin={0}
              aria-valuemax={PERCENT_MAX}
              aria-valuenow={percent}
              aria-valuetext={t('stats.masteryValue', { percent })}
              className="h-3 w-full overflow-hidden rounded-full bg-slate-200"
            >
              <motion.div
                className={`h-full rounded-full ${LEVEL_BAR_CLASSES[stat.level]}`}
                initial={{ width: 0 }}
                animate={{ width: `${percent}%` }}
                transition={{ duration: reduceMotion ? 0 : FILL_DURATION_S }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
