import { motion, useReducedMotion } from 'motion/react';
import { useTranslation } from 'react-i18next';
import type { Classroom } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { JOIN_CODE_LENGTH } from '../../lib/constants';
import { useAuth } from '../auth/authContext';
import { SingleFieldForm } from './SingleFieldForm';
import { StudentList } from './StudentList';
import { useClasses } from './useClasses';

const CARD_ENTER_OFFSET_PX = 8;

/**
 * One class card. Teachers see the join code and the student list.
 *
 * @param props.classroom - Class to show.
 * @param props.isTeacher - Whether the viewer is the teacher.
 */
function ClassCard({ classroom, isTeacher }: { classroom: Classroom; isTeacher: boolean }) {
  const { t } = useTranslation();
  const reduceMotion = useReducedMotion();
  return (
    <motion.li
      initial={reduceMotion ? false : { opacity: 0, y: CARD_ENTER_OFFSET_PX }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-col gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
    >
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-lg font-semibold">{classroom.name}</h2>
        {classroom.join_code && (
          <span className="rounded-md bg-accent/10 px-2 py-1 font-mono text-sm text-accent-dark">
            {t('classes.joinCode', { code: classroom.join_code })}
          </span>
        )}
      </div>
      {isTeacher && (
        <section>
          <h3 className="mb-2 text-sm font-medium text-slate-600">{t('classes.students')}</h3>
          <StudentList classId={classroom.id} />
        </section>
      )}
    </motion.li>
  );
}

/** Lists the user's classes, with the create (teacher) or join (student) form. */
export function ClassesPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { classes, loading, error, create, join } = useClasses();
  const isTeacher = user?.role === 'teacher';

  return (
    <div className="grid gap-6 md:grid-cols-[1fr_20rem]">
      <section>
        <h1 className="mb-4 text-2xl font-bold">{t('classes.title')}</h1>
        <ErrorMessage error={error} />
        {loading && <p className="text-slate-500">{t('common.loading')}</p>}
        {!loading && classes.length === 0 && <p className="text-slate-500">{t('classes.empty')}</p>}
        <ul className="flex flex-col gap-4">
          {classes.map((classroom) => (
            <ClassCard key={classroom.id} classroom={classroom} isTeacher={isTeacher} />
          ))}
        </ul>
      </section>
      <aside>
        {isTeacher ? (
          <SingleFieldForm
            title={t('classes.createTitle')}
            label={t('classes.nameLabel')}
            submitLabel={t('classes.create')}
            onSubmit={create}
          />
        ) : (
          <SingleFieldForm
            title={t('classes.joinTitle')}
            label={t('classes.codeLabel')}
            submitLabel={t('classes.join')}
            onSubmit={join}
            inputProps={{
              minLength: JOIN_CODE_LENGTH,
              maxLength: JOIN_CODE_LENGTH,
              autoCapitalize: 'characters',
            }}
          />
        )}
      </aside>
    </div>
  );
}
