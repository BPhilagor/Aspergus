import { useTranslation } from 'react-i18next';
import type { SkillStat, StudentStats } from '../../api/types';
import { EMPTY_CELL_CLASSES, LEVEL_CLASSES, LEVELS, cellFor, toPercent } from './mastery';
import { ScoreHistory } from './ScoreHistory';

/** Props of `Heatmap`. */
export interface HeatmapProps {
  skills: SkillStat[];
  students: StudentStats[];
}

/**
 * Student × skill mastery table (STAT-01). Every cell shows its value as
 * text, so the colors are never the only carrier of information.
 *
 * @param props - Class skills (columns) and students (rows).
 */
export function Heatmap({ skills, students }: HeatmapProps) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      <div className="overflow-x-auto">
        <table className="w-full border-separate border-spacing-1 text-sm">
          <caption className="sr-only">{t('stats.heatmapCaption')}</caption>
          <thead>
            <tr>
              <th scope="col" className="text-left font-medium text-slate-600">
                {t('stats.student')}
              </th>
              {skills.map((stat) => (
                <th key={stat.skill} scope="col" className="font-mono text-xs font-medium">
                  {stat.skill}
                  <span className="block font-sans font-normal text-slate-500">
                    {t('stats.requiredAttempts', { count: stat.required })}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {students.map((student) => (
              <tr key={student.student_id}>
                <th scope="row" className="pr-2 text-left font-normal whitespace-nowrap">
                  {student.display_name}
                </th>
                {skills.map(({ skill }) => {
                  const cell = cellFor(student, skill);
                  return (
                    <td
                      key={skill}
                      className={`rounded px-2 py-1 text-center ${
                        cell ? LEVEL_CLASSES[cell.level] : EMPTY_CELL_CLASSES
                      }`}
                    >
                      {cell ? (
                        <span className="flex items-end justify-center gap-2">
                          <ScoreHistory history={cell.history} required={cell.required} />
                          <span
                            title={t('stats.correctOf', {
                              correct: cell.correct,
                              attempts: cell.attempts,
                            })}
                          >
                            {`${toPercent(cell.mastery)} %`}
                          </span>
                        </span>
                      ) : (
                        '–'
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="flex flex-wrap gap-2 text-xs">
        {LEVELS.map((level) => (
          <span key={level} className={`rounded px-2 py-0.5 ${LEVEL_CLASSES[level]}`}>
            {t(`stats.level.${level}`)}
          </span>
        ))}
        <span className={`rounded px-2 py-0.5 ${EMPTY_CELL_CLASSES}`}>
          – {t('stats.noAttempt')}
        </span>
      </p>
      <p className="text-xs text-slate-500">{t('stats.historyLegend')}</p>
    </div>
  );
}
